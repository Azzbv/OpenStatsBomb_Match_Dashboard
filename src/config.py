"""Central runtime configuration.

The data source and API location are defined here in ONE place so the app can
be pointed at a different backend (e.g. when the Football Data Platform API
moves from localhost to a deployed server) without touching any other module.

Resolution order for each setting (first hit wins):
  1. Environment variable
  2. Streamlit secrets (.streamlit/secrets.toml) when running under Streamlit
  3. Built-in default
"""
import os


def _from_secrets(key):
    try:
        import streamlit as st
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return None


def _get(key, default):
    val = os.environ.get(key)
    if val is not None and val != "":
        return val
    val = _from_secrets(key)
    if val is not None and val != "":
        return val
    return default


# "statsbomb" -> statsbombpy open data; "api" -> Football Data Platform REST API.
DATA_SOURCE = _get("FDP_DATA_SOURCE", "statsbomb").strip().lower()
API_BASE_URL = _get("FDP_API_BASE_URL", "http://localhost:8000").rstrip("/")
API_TIMEOUT = float(_get("FDP_API_TIMEOUT", "30"))


def use_api():
    return DATA_SOURCE == "api"
