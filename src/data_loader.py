"""Data access layer with a stable interface over either backend, selected by
config (src/config.py): statsbombpy open data, or the FDP REST API. Caching is
applied here so it wraps whichever source is active; event-frame caches are
capped to bound memory on a public deployment."""
import streamlit as st

from src.config import use_api


@st.cache_data(ttl=24 * 3600)
def get_competitions():
    if use_api():
        from src import api_client
        return api_client.get_competitions()
    from statsbombpy import sb
    return sb.competitions()


@st.cache_data(ttl=24 * 3600, max_entries=64)
def get_matches(competition_id, season_id):
    if use_api():
        from src import api_client
        return api_client.get_matches(competition_id, season_id)
    from statsbombpy import sb
    return sb.matches(competition_id=competition_id, season_id=season_id)


@st.cache_data(ttl=24 * 3600, max_entries=32)
def get_match_events(match_id):
    if use_api():
        from src import api_client
        return api_client.get_match_events(match_id)
    from statsbombpy import sb
    return sb.events(match_id=match_id)


@st.cache_data(ttl=24 * 3600, max_entries=32)
def get_match_lineups(match_id):
    if use_api():
        from src import api_client
        return api_client.get_match_lineups(match_id)
    from statsbombpy import sb
    return sb.lineups(match_id=match_id)
