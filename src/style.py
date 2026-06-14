import html

import streamlit as st

# Design tokens shared by HTML chrome and charts (see src/visuals.py).
ACCENT = "#2563eb"
ACCENT_SOFT = "#eff4ff"
INK = "#0f172a"
MUTED = "#64748b"
HAIRLINE = "#e9edf3"
SURFACE = "#ffffff"
CANVAS = "#fbfcfe"


def apply_custom_style():
    st.markdown(
        f"""
        <style>
        /* ---- Typography & base canvas ---- */
        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI',
                         Roboto, Helvetica, Arial, sans-serif;
            color: {INK};
        }}
        .stApp {{ background: {CANVAS}; }}

        /* Slim the default Streamlit page padding for a tighter, modern frame. */
        .block-container {{
            padding-top: 2.2rem;
            padding-bottom: 3rem;
            max-width: 1400px;
        }}

        /* ---- Headings: lighter weight, tighter tracking ---- */
        h1, h2, h3 {{ font-weight: 650; letter-spacing: -0.015em; color: {INK}; }}
        h4, h5, h6 {{ font-weight: 600; letter-spacing: -0.01em; }}

        /* '#### ...' sub-headers rendered as small uppercase caption labels. */
        [data-testid="stMarkdownContainer"] h4 {{
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: {MUTED};
            margin: 1.4rem 0 0.6rem 0;
        }}

        /* ---- Hairline dividers instead of heavy rules ---- */
        hr, [data-testid="stDivider"] {{
            border: none;
            border-top: 1px solid {HAIRLINE};
            margin: 1rem 0;
        }}

        /* ---- Match header card ---- */
        .match-header {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem 1rem;
            padding: 0.1rem 0 0.9rem 0;
            border-bottom: 1px solid {HAIRLINE};
            margin-bottom: 1.2rem;
        }}
        .match-header .mh-title {{
            font-size: 1.55rem;
            font-weight: 650;
            letter-spacing: -0.02em;
            color: {INK};
        }}
        .match-header .mh-title .vs {{
            color: {MUTED};
            font-weight: 400;
            margin: 0 0.5rem;
        }}
        .match-header .mh-meta {{
            font-size: 0.8rem;
            color: {MUTED};
            font-variant-numeric: tabular-nums;
        }}

        /* ---- Insight chips: flatter, slimmer ---- */
        .insight-item {{
            font-size: 0.86rem;
            line-height: 1.45;
            margin-bottom: 0.4rem;
            padding: 0.5rem 0.7rem;
            background: {SURFACE};
            border: 1px solid {HAIRLINE};
            border-left: 2px solid {ACCENT};
            border-radius: 7px;
            color: #334155;
        }}
        .insight-item b {{ color: {INK}; font-weight: 600; }}

        /* ---- Tabs: minimal underline style ---- */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 1.4rem;
            border-bottom: 1px solid {HAIRLINE};
        }}
        .stTabs [data-baseweb="tab"] {{
            height: 2.2rem;
            padding: 0 0.1rem;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            color: {MUTED};
            background: transparent;
        }}
        .stTabs [aria-selected="true"] {{ color: {ACCENT} !important; }}
        .stTabs [data-baseweb="tab-highlight"] {{ background-color: {ACCENT}; height: 2px; }}

        /* Force Plotly charts in tabs to render full width immediately
           (prevents the "small on load" bug). */
        .stTabs [data-testid="stPlotlyChart"],
        .stTabs [data-testid="stPlotlyChart"] iframe {{ width: 100%; }}

        /* ---- Tables: airy, hairline rules, tabular numerals ---- */
        [data-testid="stTable"] table {{
            font-size: 0.84rem;
            border: 1px solid {HAIRLINE};
            border-radius: 8px;
            overflow: hidden;
            border-collapse: separate;
            border-spacing: 0;
        }}
        [data-testid="stTable"] thead th {{
            background: {CANVAS};
            color: {MUTED};
            font-weight: 600;
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            border-bottom: 1px solid {HAIRLINE} !important;
        }}
        [data-testid="stTable"] tbody td,
        [data-testid="stTable"] tbody th {{
            border-bottom: 1px solid {HAIRLINE} !important;
            padding: 0.4rem 0.7rem;
            font-variant-numeric: tabular-nums;
        }}
        [data-testid="stTable"] tbody tr:last-child td,
        [data-testid="stTable"] tbody tr:last-child th {{ border-bottom: none !important; }}

        /* ---- Metrics (st.metric): card-like, compact ---- */
        [data-testid="stMetric"] {{
            background: {SURFACE};
            border: 1px solid {HAIRLINE};
            border-radius: 10px;
            padding: 0.7rem 0.9rem;
        }}
        [data-testid="stMetricLabel"] p {{
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {MUTED};
        }}
        [data-testid="stMetricValue"] {{
            font-size: 1.6rem;
            font-weight: 650;
            letter-spacing: -0.02em;
        }}

        /* ---- Inputs: slimmer, softer ---- */
        [data-baseweb="select"] > div,
        .stTextInput input {{
            border-radius: 8px !important;
            border-color: {HAIRLINE} !important;
            font-size: 0.86rem;
        }}
        .stRadio label, .stSelectbox label, .stSlider label, .stToggle label {{
            font-size: 0.78rem !important;
            font-weight: 600 !important;
            color: {MUTED} !important;
        }}

        /* ---- Sidebar: tighter, hairline-separated ---- */
        [data-testid="stSidebar"] {{
            background: {SURFACE};
            border-right: 1px solid {HAIRLINE};
        }}
        [data-testid="stSidebar"] .block-container {{ padding-top: 1.4rem; }}
        [data-testid="stSidebar"] h2 {{ font-size: 0.95rem; }}

        /* ---- Expander: flat ---- */
        [data-testid="stExpander"] {{
            border: 1px solid {HAIRLINE};
            border-radius: 10px;
            box-shadow: none;
        }}

        /* Hide Streamlit chrome for a cleaner canvas. */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        [data-testid="stDecoration"] {{ display: none; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_match_header(home_team, away_team, meta_text):
    """Slim match header card. Inputs are HTML-escaped here (rendered with
    unsafe_allow_html), so callers pass raw strings."""
    home = html.escape(str(home_team))
    away = html.escape(str(away_team))
    meta = html.escape(str(meta_text))
    st.markdown(
        f"""
        <div class="match-header">
            <div class="mh-title">{home}<span class="vs">vs</span>{away}</div>
            <div class="mh-meta">{meta}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
