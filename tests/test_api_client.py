"""Tests for the FDP API client and StatsBomb payload flattener.

All HTTP is mocked — these tests never touch a live API.
"""
import json

import numpy as np
import pandas as pd
import pytest

from src import api_client
from src.transforms import clean_events_data
from src.metrics import calculate_team_metrics


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


def _install_fake_get(monkeypatch, handler):
    """Patch requests.get used inside api_client with a handler(url, params)."""
    def fake_get(url, params=None, timeout=None):
        return handler(url, params or {})
    monkeypatch.setattr(api_client.requests, "get", fake_get)


# --------------------------------------------------------------------------- #
# Flattener
# --------------------------------------------------------------------------- #

def _sample_payloads():
    return [
        {"id": "e1", "type": {"name": "Starting XI"}, "team": {"name": "Home"},
         "period": 1, "minute": 0, "second": 0,
         "tactics": {"lineup": [{"player": {"id": 1, "name": "P1"}}]}},
        {"id": "e2", "type": {"name": "Shot"}, "team": {"name": "Home"},
         "player": {"name": "P1"}, "position": {"name": "Center Forward"},
         "period": 1, "minute": 10, "second": 5, "location": [110.0, 40.0],
         "shot": {"statsbomb_xg": 0.42, "outcome": {"name": "Goal"},
                  "type": {"name": "Open Play"}}},
        {"id": "e3", "type": {"name": "Pass"}, "team": {"name": "Home"},
         "player": {"name": "P1"}, "position": {"name": "Center Forward"},
         "period": 1, "minute": 11, "second": 0, "location": [50.0, 40.0],
         "pass": {"outcome": {"name": "Incomplete"}, "end_location": [80.0, 42.0],
                  "recipient": {"name": "P2"}, "shot_assist": True}},
        {"id": "e4", "type": {"name": "Substitution"}, "team": {"name": "Home"},
         "player": {"name": "P1"}, "period": 2, "minute": 60, "second": 0,
         "substitution": {"replacement": {"name": "Sub1"}}},
    ]


def test_flatten_events_columns_and_values():
    df = api_client.flatten_events(_sample_payloads())
    # Columns the downstream app relies on.
    for col in ["type", "team", "player", "position", "period", "minute",
                "second", "location", "tactics", "shot_statsbomb_xg",
                "shot_outcome", "shot_type", "pass_outcome", "pass_end_location",
                "pass_recipient", "pass_shot_assist_id", "substitution_replacement"]:
        assert col in df.columns, f"missing {col}"

    shot = df[df["type"] == "Shot"].iloc[0]
    assert shot["shot_statsbomb_xg"] == 0.42
    assert shot["shot_outcome"] == "Goal"
    assert shot["location"] == [110.0, 40.0]

    pas = df[df["type"] == "Pass"].iloc[0]
    assert pas["pass_outcome"] == "Incomplete"
    assert pas["pass_end_location"] == [80.0, 42.0]
    assert pas["pass_recipient"] == "P2"

    sub = df[df["type"] == "Substitution"].iloc[0]
    assert sub["substitution_replacement"] == "Sub1"


def test_flatten_events_sorted_kickoff_first():
    # Provide out-of-order payloads; expect period/minute/second ordering.
    payloads = list(reversed(_sample_payloads()))
    df = api_client.flatten_events(payloads)
    assert df.iloc[0]["type"] == "Starting XI"
    assert list(df["minute"]) == sorted(df["minute"])


def test_flatten_events_empty():
    df = api_client.flatten_events([])
    assert df.empty


def test_flattened_events_roundtrip_through_pipeline():
    """The flattened frame must work with clean_events_data + a metric."""
    df = api_client.flatten_events(_sample_payloads())
    cleaned = clean_events_data(df)
    assert "x" in cleaned.columns and "y" in cleaned.columns
    # The Shot at location [110, 40] -> x=110.
    shot = cleaned[cleaned["type"] == "Shot"].iloc[0]
    assert shot["x"] == 110.0
    metrics = calculate_team_metrics(cleaned[cleaned["team"] == "Home"])
    assert metrics["total_shots"] == 1
    assert metrics["total_goals"] == 1
    assert round(metrics["total_xg"], 2) == 0.42


# --------------------------------------------------------------------------- #
# Pagination & errors
# --------------------------------------------------------------------------- #

def test_iter_pages_walks_all_pages(monkeypatch):
    pages = {
        1: {"items": [{"n": 1}, {"n": 2}], "page": 1, "pages": 2},
        2: {"items": [{"n": 3}], "page": 2, "pages": 2},
    }

    def handler(url, params):
        return _FakeResponse(pages[params["page"]])

    _install_fake_get(monkeypatch, handler)
    out = list(api_client._iter_pages("/api/matches", page_size=2))
    assert [o["n"] for o in out] == [1, 2, 3]


def test_iter_pages_stops_on_empty(monkeypatch):
    def handler(url, params):
        return _FakeResponse({"items": [], "page": params["page"], "pages": 5})

    _install_fake_get(monkeypatch, handler)
    out = list(api_client._iter_pages("/api/matches"))
    assert out == []


def test_problem_json_error_raises_apierror(monkeypatch):
    def handler(url, params):
        return _FakeResponse(
            {"title": "Unprocessable", "status": 422,
             "detail": "unknown source 'x'"}, status_code=422)

    _install_fake_get(monkeypatch, handler)
    with pytest.raises(api_client.ApiError) as exc:
        api_client._get("/api/raw/x")
    assert "422" in str(exc.value)
    assert "unknown source" in str(exc.value)


def test_unreachable_api_raises_apierror(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        raise api_client.requests.ConnectionError("refused")
    monkeypatch.setattr(api_client.requests, "get", fake_get)
    with pytest.raises(api_client.ApiError):
        api_client._get("/health")


# --------------------------------------------------------------------------- #
# Match / competition shaping
# --------------------------------------------------------------------------- #

def _match_doc(mid, comp, season, home, away):
    return {"match_id": mid, "competition": comp, "season_id": season,
            "match_date": "2015-09-19T00:00:00",
            "home_team": {"team_id": "1", "name": home},
            "away_team": {"team_id": "2", "name": away},
            "home_score": 2, "away_score": 0}


def test_get_matches_shape(monkeypatch):
    docs = [_match_doc("statsbomb:1", "PL", "2015/2016", "Chelsea", "Arsenal")]

    def handler(url, params):
        return _FakeResponse({"items": docs, "page": 1, "pages": 1})

    _install_fake_get(monkeypatch, handler)
    df = api_client.get_matches("PL", "2015/2016")
    row = df.iloc[0]
    assert row["match_id"] == "statsbomb:1"
    assert row["home_team"] == "Chelsea"   # flattened to name
    assert row["away_team"] == "Arsenal"
    assert row["match_date"] == "2015-09-19"  # date-only
    assert row["stadium"] == "N/A"


def test_get_competitions_distinct(monkeypatch):
    docs = [
        _match_doc("statsbomb:1", "PL", "2015/2016", "A", "B"),
        _match_doc("statsbomb:2", "PL", "2015/2016", "C", "D"),
        _match_doc("statsbomb:3", "Bundesliga", "2023/2024", "E", "F"),
    ]

    def handler(url, params):
        return _FakeResponse({"items": docs, "page": 1, "pages": 1})

    _install_fake_get(monkeypatch, handler)
    df = api_client.get_competitions()
    assert set(df.columns) == {"competition_id", "competition_name",
                               "season_id", "season_name"}
    # Two distinct (competition, season) pairs.
    assert len(df) == 2
    assert "PL" in df["competition_name"].tolist()


def test_raw_match_ref_strips_source_prefix():
    assert api_client._raw_match_ref("statsbomb:3754217") == "3754217"
    assert api_client._raw_match_ref("3754217") == "3754217"
