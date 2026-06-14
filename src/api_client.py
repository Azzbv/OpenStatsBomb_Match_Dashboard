"""Football Data Platform (FDP) REST API client + StatsBomb payload adapter.

This module is an alternative data backend to ``statsbombpy``. It talks to the
API documented in ``api.md`` and returns DataFrames shaped IDENTICALLY to what
``statsbombpy`` produces, so the rest of the app (transforms, metrics, visuals)
needs no changes.

Why the raw endpoint? The unified ``/api/events`` DTO is intentionally slim
(no xG, pass outcomes, end-locations, positions, tactics). Those rich fields
the analytics depend on survive only in the verbatim StatsBomb payloads under
``/api/raw/statsbomb`` (entity ``events``). We fetch those and flatten the
nested JSON the same way ``statsbombpy`` does.
"""
import pandas as pd
import requests

from src.config import API_BASE_URL, API_TIMEOUT


class ApiError(RuntimeError):
    """Raised when the API returns an error or is unreachable."""


def _url(path):
    return f"{API_BASE_URL}{path}"


def _get(path, params=None):
    try:
        resp = requests.get(_url(path), params=params, timeout=API_TIMEOUT)
    except requests.RequestException as exc:
        raise ApiError(f"could not reach API at {API_BASE_URL}: {exc}") from exc

    if resp.status_code >= 400:
        # RFC 9457 application/problem+json.
        detail = ""
        try:
            problem = resp.json()
            detail = problem.get("detail") or problem.get("title") or ""
        except ValueError:
            detail = resp.text[:200]
        raise ApiError(f"API {resp.status_code} for {path}: {detail}")

    try:
        return resp.json()
    except ValueError as exc:
        raise ApiError(f"API returned non-JSON for {path}") from exc


def _iter_pages(path, params=None, page_size=200, max_pages=10000):
    """Yield items across all pages of a PageResponse/DocPage envelope."""
    params = dict(params or {})
    params["size"] = page_size
    page = 1
    while page <= max_pages:
        params["page"] = page
        body = _get(path, params)
        items = body.get("items", [])
        for it in items:
            yield it
        total_pages = body.get("pages")
        if not items or (total_pages is not None and page >= total_pages):
            break
        page += 1


def fetch_matches_raw(competition=None, season_id=None):
    params = {"sort": "match_date:desc"}
    if competition is not None:
        params["competition"] = competition
    if season_id is not None:
        params["season_id"] = season_id
    return list(_iter_pages("/api/matches", params))


def get_competitions():
    """Distinct (competition, season) pairs, statsbombpy-shaped. The Match DTO
    has no competition_id, so the competition name doubles as the id."""
    matches = fetch_matches_raw()
    seen = {}
    for m in matches:
        comp = m.get("competition") or "Unknown"
        season = m.get("season_id") or "Unknown"
        seen[(comp, season)] = True

    rows = []
    for comp, season in seen:
        rows.append({
            "competition_id": comp,
            "competition_name": comp,
            "season_id": season,
            "season_name": season,
        })
    df = pd.DataFrame(rows, columns=["competition_id", "competition_name",
                                     "season_id", "season_name"])
    return df.sort_values(["competition_name", "season_name"]).reset_index(drop=True)


def get_matches(competition_id, season_id):
    """Matches for a competition/season, statsbombpy-shaped. Teams are
    flattened to names (the app keys off names)."""
    matches = fetch_matches_raw(competition=competition_id, season_id=season_id)
    rows = []
    for m in matches:
        home = m.get("home_team") or {}
        away = m.get("away_team") or {}
        match_date = m.get("match_date")
        if isinstance(match_date, str) and "T" in match_date:
            match_date = match_date.split("T", 1)[0]
        rows.append({
            "match_id": m.get("match_id"),
            "match_date": match_date,
            "home_team": home.get("name"),
            "away_team": away.get("name"),
            "home_score": m.get("home_score"),
            "away_score": m.get("away_score"),
            "competition": m.get("competition"),
            "season_id": m.get("season_id"),
            "stadium": m.get("stadium") or "N/A",
        })
    return pd.DataFrame(rows)


def _raw_match_ref(match_id):
    # Raw docs are keyed by the bare source_ref, not the unified '{source}:{ref}'.
    return str(match_id).split(":", 1)[-1]


def fetch_raw_events(match_id):
    ref = _raw_match_ref(match_id)
    filt = '{"entity": "events", "match_id": "%s"}' % ref
    items = list(_iter_pages("/api/raw/statsbomb", {"filter": filt}))
    return [it.get("payload", {}) for it in items if it.get("payload")]


def _name(obj):
    if isinstance(obj, dict):
        return obj.get("name")
    return obj


def flatten_events(payloads):
    """Flatten raw StatsBomb event payloads into the flat DataFrame layout
    statsbombpy.sb.events() yields and the rest of the app expects."""
    rows = []
    for p in payloads:
        shot = p.get("shot") or {}
        pass_ = p.get("pass") or {}
        duel = p.get("duel") or {}
        sub = p.get("substitution") or {}
        foul = p.get("foul_committed") or {}
        bad = p.get("bad_behaviour") or {}

        rows.append({
            "id": p.get("id"),
            "type": _name(p.get("type")),
            "team": _name(p.get("team")),
            "player": _name(p.get("player")),
            "position": _name(p.get("position")),
            "period": p.get("period"),
            "minute": p.get("minute"),
            "second": p.get("second"),
            "location": p.get("location"),
            "tactics": p.get("tactics"),
            "shot_statsbomb_xg": shot.get("statsbomb_xg"),
            "shot_outcome": _name(shot.get("outcome")),
            "shot_type": _name(shot.get("type")),
            "pass_outcome": _name(pass_.get("outcome")),
            "pass_end_location": pass_.get("end_location"),
            "pass_recipient": _name(pass_.get("recipient")),
            "pass_shot_assist_id": pass_.get("shot_assist"),
            "duel_type": _name(duel.get("type")),
            "substitution_replacement": _name(sub.get("replacement")),
            "foul_committed_card": _name(foul.get("card")),
            "bad_behaviour_card": _name(bad.get("card")),
        })
    df = pd.DataFrame(rows)
    if not df.empty and {"period", "minute", "second"}.issubset(df.columns):
        df = df.sort_values(["period", "minute", "second"], kind="stable").reset_index(drop=True)
    return df


def get_match_events(match_id):
    payloads = fetch_raw_events(match_id)
    return flatten_events(payloads)


def get_match_lineups(match_id):
    # Lineups are reconstructed from Starting XI events in the metrics layer.
    return {}
