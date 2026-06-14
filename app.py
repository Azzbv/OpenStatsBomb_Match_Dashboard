import streamlit as st
import pandas as pd
from src.data_loader import get_competitions, get_matches, get_match_events
from src.transforms import clean_events_data, extract_team_events
from src.metrics import (
    calculate_team_metrics,
    calculate_field_tilt,
    calculate_ppda_proxy,
    identify_progressive_passes,
    calculate_player_metrics,
    calculate_sector_metrics,
    calculate_minutes_played
)
from src.visuals import (
    plot_spatial_topology, 
    plot_team_stats, 
    plot_xg_timeline, 
    plot_field_tilt_bar, 
    plot_pass_network,
    plot_sector_heatmap,
    plot_sector_comparison_heatmap,
    plot_event_flow,
    plot_player_heatmap,
    plot_player_comparison_heatmap
)
from src.insights import generate_coaching_insights, generate_player_insights, generate_post_match_review, generate_player_comparison_insights, generate_sector_insights, format_insight
from src.translations import TRANSLATIONS
from src.style import apply_custom_style, render_match_header
import plotly.graph_objects as go

st.set_page_config(page_title="Match Analysis", layout="wide",
                   initial_sidebar_state="expanded", page_icon="⚽")
apply_custom_style()


def fmt_ppda(value):
    """Format a PPDA value, showing N/A when undefined (no defensive actions)."""
    return "N/A" if pd.isna(value) else f"{value:.1f}"


def fmt_mmss(minutes_float):
    """Format a fractional-minute value as MM:SS for the playback slider."""
    total_seconds = int(round(minutes_float * 60))
    return f"{total_seconds // 60:02d}:{total_seconds % 60:02d}"

with st.sidebar:
    lang = "EN"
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
    selected_half = st.sidebar.radio("Match Period", ["All", "1st Half", "2nd Half"], index=0)
    pitch_view = st.sidebar.radio("Pitch Mapping", ["Normalized", "Physical (Switch Sides)"], index=0, help="Normalized maps all attacks to one direction. Physical shows teams switching sides.")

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
    full_match_events = clean_events_data(raw_events)
    # Accurate minutes only apply to the whole match; per-half views fall back
    # to the event-span proxy inside calculate_player_metrics.
    minutes_lookup = calculate_minutes_played(full_match_events) if selected_half == "All" else None

    events = full_match_events

    if selected_half == "1st Half":
        events = events[events['period'] == 1]
    elif selected_half == "2nd Half":
        events = events[events['period'] == 2]

    team_home = match_info['home_team']
    team_away = match_info['away_team']
    home_events = extract_team_events(events, team_home)
    away_events = extract_team_events(events, team_away)

    viz_events = events.copy()
    if pitch_view == "Physical (Switch Sides)":
        # StatsBomb normalizes all events to attack left->right, so physical
        # sides are a presentation convention: put the teams on opposite halves
        # and swap each period. Parity comes from the actual periods present
        # (not hardcoded numbers) so extra time is handled.
        periods = sorted(p for p in viz_events['period'].dropna().unique())
        period_parity = {p: idx % 2 for idx, p in enumerate(periods)}
        parity = viz_events['period'].map(period_parity)

        flip_away = (viz_events['team'] == team_away) & (parity == 0)
        flip_home = (viz_events['team'] == team_home) & (parity == 1)
        flip_mask = flip_away | flip_home

        viz_events.loc[flip_mask, 'x'] = 120 - viz_events.loc[flip_mask, 'x']
        viz_events.loc[flip_mask, 'y'] = 80 - viz_events.loc[flip_mask, 'y']
        if 'pass_end_x' in viz_events.columns:
            viz_events.loc[flip_mask, 'pass_end_x'] = 120 - viz_events.loc[flip_mask, 'pass_end_x']
            viz_events.loc[flip_mask, 'pass_end_y'] = 80 - viz_events.loc[flip_mask, 'pass_end_y']

render_match_header(
    team_home, team_away,
    f"{match_info['match_date']}  ·  {match_info.get('stadium', 'N/A')}",
)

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
            xg_timeline = plot_xg_timeline(viz_events, team_home, team_away, lang=lang, translations=TRANSLATIONS)
            if xg_timeline: st.plotly_chart(xg_timeline, use_container_width=True)
            st.plotly_chart(plot_team_stats(team_home, home_metrics, team_away, away_metrics), use_container_width=True)
        with tab2:
            st.markdown("**Event Filter**")
            spatial_events = viz_events.dropna(subset=['x', 'y'])
            available_events = sorted(spatial_events['type'].unique().tolist())
            
            if available_events:
                default_event = 'Shot' if 'Shot' in available_events else available_events[0]
                sel_event_type = st.selectbox("Select Event Type", options=available_events, index=available_events.index(default_event))
                
                sel_team_filter = st.radio("Select Team", options=["Both", team_home, team_away], horizontal=True)
                show_hm = st.toggle("Overlay Heatmap", value=False)
                
                fig_spatial = plot_spatial_topology(viz_events, team_home, team_away, event_type=sel_event_type, half_context=selected_half, show_heatmap=show_hm, team_filter=sel_team_filter, lang=lang, translations=TRANSLATIONS)
                st.pyplot(fig_spatial)
            else:
                st.warning("No spatial events available for this selection.")
        with tab3:
            net_team = st.radio(t["pass_net_team"], options=[team_home, team_away], horizontal=True)
            net_color = '#2563eb' if net_team == team_home else '#475569'
            fig_net = plot_pass_network(viz_events, net_team, color=net_color)
            if fig_net: st.pyplot(fig_net)
    
    with col_data:
        st.markdown(f"#### 01 | {t['team_overview'].upper()}")
        st.table(pd.DataFrame({
            "Metric": [t["metric_goals"], t["metric_shots"], t["metric_xg"], t["metric_passes"], t["metric_accuracy"]],
            team_home: [str(home_metrics['total_goals']), str(home_metrics['total_shots']), f"{home_metrics['total_xg']:.2f}", str(home_metrics['total_passes']), f"{home_metrics['pass_accuracy']:.1f}%"],
            team_away: [str(away_metrics['total_goals']), str(away_metrics['total_shots']), f"{away_metrics['total_xg']:.2f}", str(away_metrics['total_passes']), f"{away_metrics['pass_accuracy']:.1f}%"]
        }).set_index("Metric"))
        
        st.markdown(f"#### 02 | {t['tactical_metrics'].upper()}")
        st.plotly_chart(plot_field_tilt_bar(team_home, tilt_home, team_away, tilt_away, lang=lang, translations=TRANSLATIONS), use_container_width=True)
        st.table(pd.DataFrame({
            "Metric": [t["metric_tilt"], t["metric_ppda"], t["metric_prog"]],
            team_home: [f"{tilt_home*100:.1f}%", fmt_ppda(ppda_home), str(home_prog_passes)],
            team_away: [f"{tilt_away*100:.1f}%", fmt_ppda(ppda_away), str(away_prog_passes)]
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
        p_stats = calculate_player_metrics(events, sel_player, minutes_lookup=minutes_lookup)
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
                fig_hm = plot_player_heatmap(viz_events, sel_player, color=p_color)
                if fig_hm: st.pyplot(fig_hm)
                st.table(pd.DataFrame(list(p_stats['metrics'].items())[9:], columns=["Metric", "Value"]).set_index("Metric"))

elif view_mode == t.get("player_comparison", "Player Comparison"):
    p_data = []
    for p in sorted([p for p in events['player'].dropna().unique() if p]):
        p_stats = calculate_player_metrics(events, p, minutes_lookup=minutes_lookup)
        if p_stats:
            p_data.append({"name": p, "role": p_stats['role']})
    
    p_df = pd.DataFrame(p_data)
    
    cs1, cs2 = st.columns(2)
    with cs1: 
        p1 = st.selectbox(t["select_player_1"], options=p_df['name'].tolist(), index=0)
        p1_role = p_df[p_df['name'] == p1]['role'].iloc[0]
        st.caption(f"Role: {p1_role}")
        
    with cs2: 
        matching_players = p_df[p_df['role'] == p1_role]['name'].tolist()
        other_players = p_df[p_df['role'] != p1_role]['name'].tolist()
        sorted_options = matching_players + ["--- OTHER ROLES ---"] + other_players
        
        p2 = st.selectbox(t["select_player_2"], options=sorted_options, index=1 if len(sorted_options) > 1 else 0)
        if p2 == "--- OTHER ROLES ---":
             st.warning("Please select a player, not the separator.")
             st.stop()
        p2_role = p_df[p_df['name'] == p2]['role'].iloc[0]
        st.caption(f"Role: {p2_role}")
    
    if p1 and p2:
        s1 = calculate_player_metrics(events, p1, minutes_lookup=minutes_lookup)
        s2 = calculate_player_metrics(events, p2, minutes_lookup=minutes_lookup)
        if s1 and s2:
            cv, cn = st.columns([1.5, 1], gap="large")
            with cv:
                cats = ['xG p90', 'Key Passes p90', 'Prog Passes p90', 'Tackles p90', 'Int p90', 'Box Touches p90']
                v1 = [s1['p90']['xG'], s1['p90']['Key Passes'], s1['p90']['Progressive Passes'], s1['p90']['Tackles'], s1['p90']['Interceptions'], s1['p90']['Box Touches']]
                v2 = [s2['p90']['xG'], s2['p90']['Key Passes'], s2['p90']['Progressive Passes'], s2['p90']['Tackles'], s2['p90']['Interceptions'], s2['p90']['Box Touches']]
                fig_radar = go.Figure()
                fig_radar.add_trace(go.Scatterpolar(r=v1, theta=cats, fill='toself', name=p1,
                                                    line_color='#2563eb', fillcolor='rgba(37,99,235,0.12)'))
                fig_radar.add_trace(go.Scatterpolar(r=v2, theta=cats, fill='toself', name=p2,
                                                    line_color='#475569', fillcolor='rgba(71,85,105,0.12)'))
                fig_radar.update_layout(
                    template='plotly_white',
                    font=dict(family="Inter, -apple-system, Segoe UI, sans-serif", size=12, color="#334155"),
                    paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                    height=360, margin=dict(l=30, r=30, t=40, b=30),
                    legend=dict(orientation='h', yanchor='bottom', y=1.05, xanchor='left', x=0),
                    polar=dict(bgcolor='rgba(0,0,0,0)',
                               radialaxis=dict(gridcolor='#eef2f7', linecolor='#eef2f7'),
                               angularaxis=dict(gridcolor='#eef2f7', linecolor='#e9edf3')),
                )
                st.plotly_chart(fig_radar, use_container_width=True)
                
                st.markdown("#### TACTICAL HEATMAP COMPARISON")
                st.pyplot(plot_player_comparison_heatmap(viz_events, p1, p2))
                st.info("💡 **Blue**: Player A | **Grey**: Player B. Contours show high-intensity activity zones.")
            with cn:
                for ci in generate_player_comparison_insights(s1, s2, lang=lang, translations=TRANSLATIONS):
                    st.markdown(f"<div class='insight-item'>• {format_insight(ci)}</div>", unsafe_allow_html=True)

elif view_mode == t.get("sector_analysis", "Sector Analysis"):
    sdf = calculate_sector_metrics(viz_events, team_home, team_away)
    
    col_viz, col_notes = st.columns([2, 1], gap="large")
    with col_viz:
        t1, t2, t3 = st.tabs([t["attacking_sectors"].upper(), t["weak_sectors"].upper(), t["sector_control"].upper()])
        with t1:
            st.markdown("**Attacking Contribution**: Score based on xG creation and Key Passes in each sector.")
            sel_t = st.radio(t["pass_net_team"], [team_home, team_away], key='a', horizontal=True)
            st.pyplot(plot_sector_heatmap(sdf, sel_t, metric='sector_score', half_context=selected_half))
        with t2:
            st.markdown("**Turnover Heatmap**: Frequency of ball losses and failed passes (Darker = More Risky).")
            sel_t = st.radio(t["pass_net_team"], [team_home, team_away], key='w', horizontal=True)
            st.pyplot(plot_sector_heatmap(sdf, sel_t, metric='turnovers', cmap="Reds", half_context=selected_half))
        with t3:
            st.markdown("**Control Differential**: Home vs Away sector dominance (Green = Home, Red = Away).")
            st.pyplot(plot_sector_comparison_heatmap(sdf, team_home, team_away))
    
    with col_notes:
        st.markdown(f"#### 01 | {t['sector_analysis'].upper()} NOTES")
        st.markdown(f"**{team_home}**")
        for ins in generate_sector_insights(sdf, team_home, lang=lang, translations=TRANSLATIONS):
            st.markdown(f"<div class='insight-item'>• {format_insight(ins)}</div>", unsafe_allow_html=True)
        st.divider()
        st.markdown(f"**{team_away}**")
        for ins in generate_sector_insights(sdf, team_away, lang=lang, translations=TRANSLATIONS):
            st.markdown(f"<div class='insight-item'>• {format_insight(ins)}</div>", unsafe_allow_html=True)

elif view_mode == t.get("post_match_review", "Post-Match Review"):
    rev_t = st.radio(t.get("select_team_review", "Team"), [team_home, team_away], horizontal=True)
    sdf = calculate_sector_metrics(viz_events, team_home, team_away)
    rd = generate_post_match_review(events, sdf, rev_t, team_away if rev_t == team_home else team_home, lang=lang, translations=TRANSLATIONS)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"##### ✅ {t['review_positives']}")
        for p in rd["positives"]: st.markdown(f"<div class='insight-item'>• {format_insight(p)}</div>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"##### ⚠️ {t['review_weaknesses']}")
        for w in rd["weaknesses"]: st.markdown(f"<div class='insight-item'>• {format_insight(w)}</div>", unsafe_allow_html=True)

elif view_mode == t.get("event_playback", "Event Flow Playback"):
    # Guard empty/degenerate bounds so the slider construction can't raise.
    minutes = events['minute'].dropna()
    if minutes.empty:
        st.warning("No events available for this period.")
    else:
        # Slider works in fractional minutes (minute + second/60) -> 15s steps.
        STEP = 0.25
        if selected_half == "2nd Half":
            min_m = float(int(minutes.min()))
        else:
            min_m = 0.0
        max_m = float(int(minutes.max()) + 1)

        if max_m <= min_m + STEP:
            st.info(f"Only a single moment of events available (around minute {int(min_m)}).")
            st.plotly_chart(plot_event_flow(viz_events, team_home, team_away, min_m, max_m),
                            use_container_width=True)
        else:
            default_end = min(min_m + 15.0, max_m)
            tw = st.slider(
                t.get("select_time_window", "Time"),
                min_value=min_m, max_value=max_m, value=(min_m, default_end),
                step=STEP, format="",  # numeric labels hidden; show MM:SS below
            )
            st.caption(f"Window: **{fmt_mmss(tw[0])} – {fmt_mmss(tw[1])}**")
            st.plotly_chart(plot_event_flow(viz_events, team_home, team_away, tw[0], tw[1]),
                            use_container_width=True)

with st.expander(t["preview_data"]):
    st.dataframe(events[['minute', 'second', 'team', 'player', 'type']].head(50), use_container_width=True)
