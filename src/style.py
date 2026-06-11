import streamlit as st

def apply_custom_style():
    st.markdown("""
        <style>
        .insight-item { margin-bottom: 0.5rem; padding: 0.5rem; background: #f8fafc; border-radius: 4px; border-left: 4px solid #2563eb; }
        
        /* Force Plotly charts in tabs to render full width immediately to prevent the "small on load" bug */
        .stTabs [data-testid="stPlotlyChart"] {
            width: 100%;
        }
        .stTabs [data-testid="stPlotlyChart"] iframe {
            width: 100%;
        }
        </style>
    """, unsafe_allow_html=True)
