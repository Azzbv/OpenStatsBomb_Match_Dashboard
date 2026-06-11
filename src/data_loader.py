from statsbombpy import sb
import pandas as pd
import streamlit as st

@st.cache_data
def get_competitions():
    return sb.competitions()

@st.cache_data
def get_matches(competition_id, season_id):
    return sb.matches(competition_id=competition_id, season_id=season_id)

@st.cache_data
def get_match_events(match_id):
    return sb.events(match_id=match_id)

@st.cache_data
def get_match_lineups(match_id):
    return sb.lineups(match_id=match_id)
