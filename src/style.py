import streamlit as st

def apply_custom_style():
    st.markdown("""
        <style>
        .insight-item { margin-bottom: 0.5rem; padding: 0.5rem; background: #f8fafc; border-radius: 4px; border-left: 4px solid #2563eb; }
        </style>
    """, unsafe_allow_html=True)
