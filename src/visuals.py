import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
from mplsoccer import Pitch

COLOR_HOME = '#2563eb'
COLOR_AWAY = '#475569'

def plot_shot_map(events_df, team_home, team_away, lang="EN", translations=None):
    shots = events_df[events_df['type'] == 'Shot'].copy()
    if shots.empty: return go.Figure()
    
    shots.loc[shots['team'] == team_away, 'x'] = 120 - shots.loc[shots['team'] == team_away, 'x']
    shots.loc[shots['team'] == team_away, 'y'] = 80 - shots.loc[shots['team'] == team_away, 'y']

    fig = px.scatter(shots, x='x', y='y', color='team', size='shot_statsbomb_xg',
                     color_discrete_map={team_home: COLOR_HOME, team_away: COLOR_AWAY})
    fig.update_layout(template='plotly_white', xaxis_visible=False, yaxis_visible=False, showlegend=True)
    return fig

def plot_xg_timeline(events_df, team_home, team_away, lang="EN", translations=None):
    shots = events_df[events_df['type'] == 'Shot'].copy()
    if shots.empty: return None
    
    shots['cum_xg'] = shots.groupby('team')['shot_statsbomb_xg'].cumsum()
    fig = px.line(shots, x='minute', y='cum_xg', color='team', line_shape='hv',
                  color_discrete_map={team_home: COLOR_HOME, team_away: COLOR_AWAY})
    fig.update_layout(template='plotly_white', hovermode='x unified')
    return fig

def plot_field_tilt_bar(home_name, home_tilt, away_name, away_tilt, lang="EN", translations=None):
    fig = go.Figure(data=[
        go.Bar(name=home_name, x=[home_tilt], y=[''], orientation='h', marker_color=COLOR_HOME),
        go.Bar(name=away_name, x=[away_tilt], y=[''], orientation='h', marker_color=COLOR_AWAY)
    ])
    fig.update_layout(barmode='stack', height=100, template='plotly_white', xaxis_visible=False, yaxis_visible=False)
    return fig

def plot_pass_network(events_df, team_name):
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw()
    return fig

def plot_team_stats(team_a_name, team_a_metrics, team_b_name, team_b_metrics):
    df = pd.DataFrame([
        {'Team': team_a_name, 'Metric': 'Goals', 'Value': team_a_metrics['total_goals']},
        {'Team': team_b_name, 'Metric': 'Goals', 'Value': team_b_metrics['total_goals']},
        {'Team': team_a_name, 'Metric': 'xG', 'Value': team_a_metrics['total_xg']},
        {'Team': team_b_name, 'Metric': 'xG', 'Value': team_b_metrics['total_xg']}
    ])
    return px.bar(df, x='Metric', y='Value', color='Team', barmode='group',
                  color_discrete_map={team_a_name: COLOR_HOME, team_b_name: COLOR_AWAY})

def plot_sector_heatmap(sector_df, team_name, metric='sector_score', title="", cmap="Blues"):
    pitch = Pitch(pitch_type='statsbomb')
    fig, ax = pitch.draw()
    return fig

def plot_sector_comparison_heatmap(sector_df, team_home, team_away):
    pitch = Pitch(pitch_type='statsbomb')
    fig, ax = pitch.draw()
    return fig

def plot_event_flow(events_df, team_home, team_away, start_min, end_min):
    fig = go.Figure()
    fig.update_layout(template='plotly_white', xaxis_visible=False, yaxis_visible=False)
    return fig

def plot_player_heatmap(events_df, player_name, title="Activity", color=COLOR_HOME):
    player_events = events_df[events_df['player'] == player_name].dropna(subset=['x', 'y']).copy()
    if player_events.empty: return None
    
    h = color.lstrip('#')
    rgb = tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    
    colorscale = [
        [0.0, 'rgba(0,0,0,0)'], 
        [0.2, f'rgba({rgb[0]},{rgb[1]},{rgb[2]},0.3)'],
        [0.5, f'rgba({rgb[0]},{rgb[1]},{rgb[2]},0.6)'],
        [0.8, f'rgba({rgb[0]},{rgb[1]},{rgb[2]},0.85)'],
        [1.0, f'rgba({rgb[0]},{rgb[1]},{rgb[2]},1.0)']
    ]

    fig = go.Figure(data=go.Histogram2dContour(
        x=player_events['x'], y=player_events['y'], colorscale=colorscale,
        contours=dict(coloring='fill', showlines=True), opacity=0.9, nbinsx=20, nbinsy=14, showscale=False
    ))
    
    pitch_line = dict(color="#334155", width=2.5)
    fig.add_shape(type="rect", x0=0, y0=0, x1=120, y1=80, line=pitch_line)
    fig.add_shape(type="line", x0=60, y0=0, x1=60, y1=80, line=pitch_line)
    fig.update_layout(template='plotly_white', xaxis_visible=False, yaxis_visible=False, height=450)
    return fig
