import streamlit as st
import pandas as pd
import re
from src.data_loader import get_competitions, get_matches, get_match_events
from src.transforms import clean_events_data, extract_team_events
from src.metrics import (
    calculate_team_metrics, 
    calculate_field_tilt, 
    calculate_ppda_proxy, 
    calculate_final_third_metrics,
    calculate_defensive_actions,
    identify_progressive_passes,
    calculate_player_metrics,
    calculate_sector_metrics
)
from src.visuals import (
    plot_shot_map, 
    plot_team_stats, 
    plot_xg_timeline, 
    plot_field_tilt_bar, 
    plot_pass_network,
    plot_sector_heatmap,
    plot_sector_comparison_heatmap,
    plot_event_flow,
    plot_player_heatmap
)
from src.insights import generate_coaching_insights, generate_player_insights, generate_post_match_review, generate_player_comparison_insights, format_insight
from src.translations import TRANSLATIONS
from src.style import apply_custom_style
import plotly.graph_objects as go

st.set_page_config(page_title="Match Analysis", layout="wide")
apply_custom_style()

with st.sidebar:
    lang = st.selectbox("Language / Język", ["EN", "PL"], index=0)
    t = TRANSLATIONS[lang]
    st.header(t["sidebar_header"])

competitions_df = get_competitions()

with st.sidebar:
    comp_options = competitions_df[['competition_id', 'competition_name']].drop_duplicates()
    selected_comp_name = st.selectbox(
        t["select_comp"], 
        options=comp_options['competition_name'].tolist(),
        index=comp_options['competition_name'].tolist().index("1. Bundesliga") if "1. Bundesliga" in comp_options['competition_name'].tolist() else 0
    )
    selected_comp_id = comp_options[comp_options['competition_name'] == selected_comp_name]['competition_id'].values[0]

    season_options = competitions_df[competitions_df['competition_id'] == selected_comp_id][['season_id', 'season_name']]
    selected_season_name = st.selectbox(t["select_season"], options=season_options['season_name'].tolist())
    selected_season_id = season_options[season_options['season_name'] == selected_season_name]['season_id'].values[0]

    matches_df = get_matches(selected_comp_id, selected_season_id)
    if not matches_df.empty:
        matches_df['match_display'] = matches_df.apply(lambda x: f"{x['match_date']} - {x['home_team']} vs {x['away_team']}", axis=1)
        selected_match_display = st.selectbox(t["select_match"], options=matches_df['match_display'].tolist())
        selected_match_id = matches_df[matches_df['match_display'] == selected_match_display]['match_id'].values[0]
        match_info = matches_df[matches_df['match_id'] == selected_match_id].iloc[0]
    else:
        st.warning(t["no_matches"])
        st.stop()
        
    st.divider()
    view_mode = st.radio("Mode", [
        t.get("team_overview", "Team Analysis"), 
        t.get("player_analysis", "Player Analysis"),
        t.get("player_comparison", "Player Comparison"),
        t.get("sector_analysis", "Sector Analysis"),
        t.get("post_match_review", "Post-Match Review"),
        t.get("event_playback", "Event Flow Playback")
    ])

with st.spinner(t["loading"]):
    raw_events = get_match_events(selected_match_id)
    events = clean_events_data(raw_events)
    team_home = match_info['home_team']
    team_away = match_info['away_team']
    home_events = extract_team_events(events, team_home)
    away_events = extract_team_events(events, team_away)

st.markdown(f"### {team_home} vs {team_away}")
st.markdown(f"<p style='color: #64748b; margin-top: -1rem;'>{match_info['match_date']} | {match_info.get('stadium', 'N/A')}</p>", unsafe_allow_html=True)
st.divider()

if view_mode == t.get("team_overview", "Team Analysis"):
    home_metrics = calculate_team_metrics(home_events)
    away_metrics = calculate_team_metrics(away_events)
    tilt_home, tilt_away = calculate_field_tilt(home_events, away_events)
    ppda_home = calculate_ppda_proxy(home_events, away_events[away_events['type'] == 'Pass'])
    ppda_away = calculate_ppda_proxy(away_events, home_events[home_events['type'] == 'Pass'])
    home_prog_passes = len(identify_progressive_passes(home_events))
    away_prog_passes = len(identify_progressive_passes(away_events))

    col_viz, col_data = st.columns([2.2, 1], gap="large")
    with col_viz:
        tab1, tab2, tab3 = st.tabs(["MATCH FLOW", "SPATIAL TOPOLOGY", "PASS NETWORK"])
        with tab1:
            xg_timeline = plot_xg_timeline(events, team_home, team_away, lang=lang, translations=TRANSLATIONS)
            if xg_timeline: st.plotly_chart(xg_timeline, use_container_width=True)
            st.plotly_chart(plot_team_stats(team_home, home_metrics, team_away, away_metrics), use_container_width=True)
        with tab2:
            st.plotly_chart(plot_shot_map(events, team_home, team_away, lang=lang, translations=TRANSLATIONS), use_container_width=True)
        with tab3:
            net_team = st.radio(t["pass_net_team"], options=[team_home, team_away], horizontal=True)
            fig_net = plot_pass_network(events, net_team)
            if fig_net: st.pyplot(fig_net)
    
    with col_data:
        st.markdown(f"#### 01 | {t['team_overview'].upper()}")
        st.table(pd.DataFrame({
            "Metric": [t["metric_goals"], t["metric_shots"], t["metric_xg"], t["metric_passes"], t["metric_accuracy"]],
            team_home: [home_metrics['total_goals'], home_metrics['total_shots'], f"{home_metrics['total_xg']:.2f}", home_metrics['total_passes'], f"{home_metrics['pass_accuracy']:.1f}%"],
            team_away: [away_metrics['total_goals'], away_metrics['total_shots'], f"{away_metrics['total_xg']:.2f}", away_metrics['total_passes'], f"{away_metrics['pass_accuracy']:.1f}%"]
        }).set_index("Metric"))
        
        st.markdown(f"#### 02 | {t['tactical_metrics'].upper()}")
        st.plotly_chart(plot_field_tilt_bar(team_home, tilt_home, team_away, tilt_away, lang=lang, translations=TRANSLATIONS), use_container_width=True)
        st.table(pd.DataFrame({
            "Metric": [t["metric_tilt"], t["metric_ppda"], t["metric_prog"]],
            team_home: [f"{tilt_home*100:.1f}%", f"{ppda_home:.1f}", home_prog_passes],
            team_away: [f"{tilt_away*100:.1f}%", f"{ppda_away:.1f}", away_prog_passes]
        }).set_index("Metric"))

        player_impact_full = events[events['type'] == 'Shot'].groupby(['team', 'player']).agg({'shot_statsbomb_xg': 'sum', 'shot_outcome': lambda x: (x == 'Goal').sum()}).rename(columns={'shot_statsbomb_xg': 'xG', 'shot_outcome': 'Goals'}).sort_values('xG', ascending=False)
        insights = generate_coaching_insights(team_home, home_metrics, team_away, away_metrics, tilt_home, ppda_home, ppda_away, home_prog_passes, away_prog_passes, player_impact_full, lang=lang, translations=TRANSLATIONS)
        for i in insights: st.markdown(f"<div class='insight-item'>• {format_insight(i)}</div>", unsafe_allow_html=True)

elif view_mode == t.get("player_analysis", "Player Analysis"):
    col_t, col_p = st.columns([1, 2])
    with col_t: sel_team = st.radio(t.get("select_team_review", "Team"), options=[team_home, team_away], horizontal=True)
    with col_p: 
        p_list = sorted([p for p in events[events['team'] == sel_team]['player'].dropna().unique() if p])
        sel_player = st.selectbox(t["select_player"], options=p_list)
    
    if sel_player:
        p_stats = calculate_player_metrics(events, sel_player)
        if p_stats:
            c1, c2 = st.columns([1, 1], gap="large")
            with c1:
                st.metric(t["impact_score"], p_stats['impact_score'])
                st.metric(t["minutes_played"], f"{p_stats['minutes_played']}'")
                st.table(pd.DataFrame(list(p_stats['metrics'].items())[:9], columns=["Metric", "Value"]).set_index("Metric"))
            with c2:
                for ins in generate_player_insights(p_stats, lang=lang, translations=TRANSLATIONS):
                    st.markdown(f"<div class='insight-item'>• {format_insight(ins)}</div>", unsafe_allow_html=True)
                p_color = '#2563eb' if sel_team == team_home else '#475569'
                fig_hm = plot_player_heatmap(events, sel_player, color=p_color)
                if fig_hm: st.plotly_chart(fig_hm, use_container_width=True)
                st.table(pd.DataFrame(list(p_stats['metrics'].items())[9:], columns=["Metric", "Value"]).set_index("Metric"))

elif view_mode == t.get("player_comparison", "Player Comparison"):
    p_list = sorted([p for p in events['player'].dropna().unique() if p])
    cs1, cs2 = st.columns(2)
    with cs1: p1 = st.selectbox(t["select_player_1"], options=p_list, index=0)
    with cs2: p2 = st.selectbox(t["select_player_2"], options=p_list, index=min(1, len(p_list)-1))
    
    if p1 and p2:
        s1, s2 = calculate_player_metrics(events, p1), calculate_player_metrics(events, p2)
        if s1 and s2:
            cv, cn = st.columns([1.5, 1], gap="large")
            with cv:
                cats = ['xG p90', 'Key Passes p90', 'Prog Passes p90', 'Tackles p90', 'Int p90', 'Box Touches p90']
                v1 = [s1['p90']['xG'], s1['p90']['Key Passes'], s1['p90']['Progressive Passes'], s1['p90']['Tackles'], s1['p90']['Interceptions'], s1['p90']['Box Touches']]
                v2 = [s2['p90']['xG'], s2['p90']['Key Passes'], s2['p90']['Progressive Passes'], s2['p90']['Tackles'], s2['p90']['Interceptions'], s2['p90']['Box Touches']]
                fig = go.Figure()
                fig.add_trace(go.Scatterpolar(r=v1, theta=cats, fill='toself', name=p1))
                fig.add_trace(go.Scatterpolar(r=v2, theta=cats, fill='toself', name=p2))
                st.plotly_chart(fig, use_container_width=True)
                
                h1, h2 = st.columns(2)
                with h1:
                    t1 = events[events['player'] == p1]['team'].iloc[0]
                    st.plotly_chart(plot_player_heatmap(events, p1, color='#2563eb' if t1 == team_home else '#475569'), use_container_width=True)
                with h2:
                    t2 = events[events['player'] == p2]['team'].iloc[0]
                    st.plotly_chart(plot_player_heatmap(events, p2, color='#2563eb' if t2 == team_home else '#475569'), use_container_width=True)
            with cn:
                for ci in generate_player_comparison_insights(s1, s2, lang=lang, translations=TRANSLATIONS):
                    st.markdown(f"<div class='insight-item'>• {format_insight(ci)}</div>", unsafe_allow_html=True)

elif view_mode == t.get("sector_analysis", "Sector Analysis"):
    sdf = calculate_sector_metrics(events, team_home, team_away)
    st.info(format_insight(t.get("sector_explanation", "")))
    t1, t2, t3 = st.tabs([t["attacking_sectors"].upper(), t["weak_sectors"].upper(), t["sector_control"].upper()])
    with t1:
        st.pyplot(plot_sector_heatmap(sdf, st.radio(t["pass_net_team"], [team_home, team_away], key='a'), metric='sector_score'))
    with t2:
        st.pyplot(plot_sector_heatmap(sdf, st.radio(t["pass_net_team"], [team_home, team_away], key='w'), metric='turnovers', cmap="Reds"))
    with t3:
        st.pyplot(plot_sector_comparison_heatmap(sdf, team_home, team_away))

elif view_mode == t.get("post_match_review", "Post-Match Review"):
    rev_t = st.radio(t.get("select_team_review", "Team"), [team_home, team_away], horizontal=True)
    sdf = calculate_sector_metrics(events, team_home, team_away)
    rd = generate_post_match_review(events, sdf, rev_t, team_away if rev_t == team_home else team_home, lang=lang, translations=TRANSLATIONS)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"##### ✅ {t['review_positives']}")
        for p in rd["positives"]: st.markdown(f"<div class='insight-item'>• {format_insight(p)}</div>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"##### ⚠️ {t['review_weaknesses']}")
        for w in rd["weaknesses"]: st.markdown(f"<div class='insight-item'>• {format_insight(w)}</div>", unsafe_allow_html=True)

elif view_mode == t.get("event_playback", "Event Flow Playback"):
    max_m = int(events['minute'].max())
    tw = st.slider(t.get("select_time_window", "Time"), 0, max_m, (0, 15))
    st.plotly_chart(plot_event_flow(events, team_home, team_away, tw[0], tw[1]), use_container_width=True)

with st.expander(t["preview_data"]):
    st.dataframe(events[['minute', 'second', 'team', 'player', 'type']].head(50), use_container_width=True)
