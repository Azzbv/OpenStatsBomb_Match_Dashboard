import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
from mplsoccer import Pitch

COLOR_HOME = '#2563eb'
COLOR_AWAY = '#475569'

def plot_spatial_topology(events_df, team_home, team_away, event_type='Shot', half_context="All", show_heatmap=False, team_filter="Both", lang="EN", translations=None):
    filtered_events = events_df[events_df['type'] == event_type].copy()
    
    if team_filter != "Both":
        filtered_events = filtered_events[filtered_events['team'] == team_filter]
        
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw(figsize=(10, 7))
    
    if filtered_events.empty: 
        return fig
    
    home_events = filtered_events[filtered_events['team'] == team_home]
    away_events = filtered_events[filtered_events['team'] == team_away]

    if show_heatmap:
        if len(home_events) > 5 and (team_filter == "Both" or team_filter == team_home):
            try: pitch.kdeplot(home_events['x'], home_events['y'], ax=ax, fill=True, levels=50, thresh=0.1, cmap='Blues', alpha=0.4)
            except: pass
        if len(away_events) > 5 and (team_filter == "Both" or team_filter == team_away):
            try: pitch.kdeplot(away_events['x'], away_events['y'], ax=ax, fill=True, levels=50, thresh=0.1, cmap='Greys', alpha=0.4)
            except: pass

    # Plot events
    if event_type == 'Shot':
        if not home_events.empty and (team_filter == "Both" or team_filter == team_home):
            pitch.scatter(home_events['x'], home_events['y'], s=(home_events.get('shot_statsbomb_xg', pd.Series(0.1, index=home_events.index)).fillna(0.1)*600)+50, color=COLOR_HOME, edgecolors='#334155', ax=ax, label=team_home, alpha=0.8)
        if not away_events.empty and (team_filter == "Both" or team_filter == team_away):
            pitch.scatter(away_events['x'], away_events['y'], s=(away_events.get('shot_statsbomb_xg', pd.Series(0.1, index=away_events.index)).fillna(0.1)*600)+50, color=COLOR_AWAY, edgecolors='#334155', ax=ax, label=team_away, alpha=0.8)
    else:
        if not home_events.empty and (team_filter == "Both" or team_filter == team_home):
            pitch.scatter(home_events['x'], home_events['y'], s=80, color=COLOR_HOME, edgecolors='#334155', ax=ax, label=team_home, alpha=0.7)
        if not away_events.empty and (team_filter == "Both" or team_filter == team_away):
            pitch.scatter(away_events['x'], away_events['y'], s=80, color=COLOR_AWAY, edgecolors='#334155', ax=ax, label=team_away, alpha=0.7)
    
    # Add team direction markers based on half context
    if half_context == "1st Half":
        home_direction, away_direction = "→", "←"
        left_team, right_team = team_home, team_away
    elif half_context == "2nd Half":
        home_direction, away_direction = "←", "→"
        left_team, right_team = team_away, team_home
    else:
        home_direction, away_direction = "↔", "↔"
        left_team, right_team = f"{team_home} (H1) / {team_away} (H2)", f"{team_away} (H1) / {team_home} (H2)"

    if half_context in ["1st Half", "2nd Half"]:
        if team_filter == "Both" or team_filter == team_away:
            ax.text(5, 40, away_direction if half_context == '2nd Half' else home_direction, color="#cbd5e1", fontsize=40, ha='center', va='center')
        if team_filter == "Both" or team_filter == team_home:
            ax.text(115, 40, home_direction if half_context == '2nd Half' else away_direction, color="#cbd5e1", fontsize=40, ha='center', va='center')
        
        if team_filter == "Both" or team_filter == left_team:
            ax.text(30, -3, f"{left_team} Attack →", color="#94a3b8", fontsize=12, ha='center', va='top')
        if team_filter == "Both" or team_filter == right_team:
            ax.text(90, -3, f"← {right_team} Attack", color="#94a3b8", fontsize=12, ha='center', va='top')
    else:
        ax.text(60, -3, f"Physical Pitch View (Teams switch sides at Half-Time)", color="#94a3b8", fontsize=12, ha='center', va='top')

    ax.legend(facecolor='#fcfcfc', loc='upper left')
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
    # Filter successful passes for the team
    passes = events_df[(events_df['team'] == team_name) & (events_df['type'] == 'Pass') & (events_df['pass_outcome'].isna())].copy()
    if passes.empty: return None
    
    # Calculate average positions per player
    avg_pos = passes.groupby('player').agg({'x': 'mean', 'y': 'mean', 'id': 'count'}).rename(columns={'id': 'count'})
    
    # Calculate pass combinations
    passes['pair'] = passes.apply(lambda x: tuple(sorted([x['player'], x['pass_recipient']])) if not pd.isna(x['pass_recipient']) else None, axis=1)
    pass_pairs = passes.dropna(subset=['pair']).groupby('pair').size().reset_index(name='count')
    pass_pairs = pass_pairs[pass_pairs['count'] > 2] # Filter for significance
    
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw(figsize=(10, 7))
    
    # Draw connections
    for _, row in pass_pairs.iterrows():
        p1, p2 = row['pair']
        if p1 in avg_pos.index and p2 in avg_pos.index:
            line_width = (row['count'] / (pass_pairs['count'].max() or 1)) * 10
            ax.annotate("", xy=(avg_pos.loc[p1, 'x'], avg_pos.loc[p1, 'y']), 
                        xytext=(avg_pos.loc[p2, 'x'], avg_pos.loc[p2, 'y']),
                        arrowprops=dict(arrowstyle="-", color=COLOR_HOME if team_name == events_df['team'].unique()[0] else COLOR_AWAY, 
                                       alpha=0.5, lw=line_width))
            
    # Draw nodes
    sc = ax.scatter(avg_pos['x'], avg_pos['y'], s=avg_pos['count']*10, 
                   c=COLOR_HOME if team_name == events_df['team'].unique()[0] else COLOR_AWAY, 
                   edgecolors='#334155', linewidth=1.5, alpha=0.9, zorder=3)
    
    # Add labels
    for player, row in avg_pos.iterrows():
        ax.text(row['x'], row['y'] + 3, player.split(' ')[-1], ha='center', va='center', fontsize=9, fontweight='bold')
        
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

def plot_sector_heatmap(sector_df, team_name, metric='sector_score', title="", cmap="Blues", half_context="All"):
    team_data = sector_df[sector_df['team'] == team_name].copy()
    
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw(figsize=(10, 7))
    
    x_bins = int(sector_df['sector_x'].max())
    y_bins = int(sector_df['sector_y'].max())
    
    grid = np.zeros((y_bins, x_bins))
    for _, row in team_data.iterrows():
        # Data is already mapped to physical pitch, no flip needed
        grid[int(row['sector_y'])-1, int(row['sector_x'])-1] = row[metric]
    
    x_edges = np.linspace(0, 120, x_bins + 1)
    y_edges = np.linspace(0, 80, y_bins + 1)
    
    mesh = ax.pcolormesh(x_edges, y_edges, grid, cmap=cmap, edgecolors='#fcfcfc', alpha=0.8)
    
    for i in range(x_bins):
        for j in range(y_bins):
            val = grid[j, i]
            if val != 0:
                ax.text(x_edges[i] + (120/x_bins)/2, y_edges[j] + (80/y_bins)/2, 
                        f"{val:.1f}" if metric=='sector_score' else f"{int(val)}", 
                        color='black', ha='center', va='center', fontsize=10, alpha=0.7)
    
    # Just show the context label, direction is physical
    ax.set_title(f"Physical Pitch View ({half_context})", loc='center', color='#64748b', fontsize=12)
        
    return fig

def plot_sector_comparison_heatmap(sector_df, team_home, team_away):
    # Sector Comparison always Home (L->R) vs Away (R->L)
    # We'll normalize both to L->R to show dominance in relative zones
    home_data = sector_df[sector_df['team'] == team_home].set_index(['sector_x', 'sector_y'])['sector_score']
    
    # For comparison, we keep both on the same "relative" grid (Home's perspective)
    away_data = sector_df[sector_df['team'] == team_away].set_index(['sector_x', 'sector_y'])['sector_score']
    
    diff = home_data - away_data
    diff_df = diff.reset_index()
    
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw(figsize=(10, 7))
    
    x_bins = int(sector_df['sector_x'].max())
    y_bins = int(sector_df['sector_y'].max())
    grid = np.zeros((y_bins, x_bins))
    for _, row in diff_df.iterrows():
        grid[int(row['sector_y'])-1, int(row['sector_x'])-1] = row['sector_score']
    
    x_edges = np.linspace(0, 120, x_bins + 1)
    y_edges = np.linspace(0, 80, y_bins + 1)
    
    mesh = ax.pcolormesh(x_edges, y_edges, grid, cmap="RdYlGn", edgecolors='#fcfcfc', alpha=0.8, vmin=-5, vmax=5)
    return fig

def plot_event_flow(events_df, team_home, team_away, start_min, end_min):
    window_events = events_df[(events_df['minute'] >= start_min) & (events_df['minute'] <= end_min)].copy()
    if window_events.empty:
        fig = go.Figure()
        fig.update_layout(title="No events in this window", template='plotly_white')
        return fig
    
    display_types = ['Pass', 'Shot', 'Ball Recovery', 'Interception', 'Duel', 'Foul Committed']
    filtered_events = window_events[window_events['type'].isin(display_types)].copy()
    
    fig = px.scatter(filtered_events, x='x', y='y', color='team', symbol='type',
                     hover_data=['player', 'minute', 'second', 'type'],
                     color_discrete_map={team_home: COLOR_HOME, team_away: COLOR_AWAY})
    
    movement_events = window_events[window_events['type'].isin(['Pass', 'Shot'])]
    for _, row in movement_events.iterrows():
        if not pd.isna(row['x']) and not pd.isna(row['pass_end_x']):
            fig.add_annotation(
                x=row['pass_end_x'], y=row['pass_end_y'], ax=row['x'], ay=row['y'],
                xref="x", yref="y", axref="x", ayref="y", text="", showarrow=True,
                arrowhead=2, arrowsize=1, arrowwidth=1.5,
                arrowcolor=COLOR_HOME if row['team'] == team_home else COLOR_AWAY, opacity=0.4
            )
    
    pitch_line = dict(color="#cbd5e1", width=1.5)
    fig.add_shape(type="rect", x0=0, y0=0, x1=120, y1=80, line=pitch_line)
    fig.add_shape(type="line", x0=60, y0=0, x1=60, y1=80, line=pitch_line)
    fig.add_shape(type="rect", x0=0, y0=18, x1=18, y1=62, line=pitch_line)
    fig.add_shape(type="rect", x0=102, y0=18, x1=120, y1=62, line=pitch_line)
    
    fig.update_xaxes(range=[-2, 122], visible=False)
    fig.update_yaxes(range=[-2, 82], visible=False, scaleanchor="x", scaleratio=1)
    fig.update_layout(template='plotly_white', height=800, margin=dict(l=0, r=0, t=40, b=0))
    return fig

def plot_player_heatmap(events_df, player_name, color=COLOR_HOME):
    player_events = events_df[events_df['player'] == player_name].dropna(subset=['x', 'y']).copy()
    if player_events.empty: return None
    
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw(figsize=(10, 7))
    
    if len(player_events) > 5:
        pitch.kdeplot(player_events['x'], player_events['y'], ax=ax, fill=True, levels=50, thresh=0.2, cmap='Blues' if color == COLOR_HOME else 'Greys', alpha=0.4)
    pitch.scatter(player_events['x'], player_events['y'], ax=ax, color=color, alpha=0.6, s=30, label=player_name)
    
    ax.legend(facecolor='#fcfcfc', handlelength=2, fontsize=12, loc='upper left')
    return fig

def plot_player_comparison_heatmap(events_df, p1, p2, c1=COLOR_HOME, c2=COLOR_AWAY):
    pitch = Pitch(pitch_type='statsbomb', pitch_color='#fcfcfc', line_color='#cbd5e1')
    fig, ax = pitch.draw(figsize=(12, 8))
    
    for p, color, cmap in [(p1, c1, 'Blues'), (p2, c2, 'Greys')]:
        pe = events_df[events_df['player'] == p].dropna(subset=['x', 'y']).copy()
        if not pe.empty:
            if len(pe) > 5:
                pitch.kdeplot(pe['x'], pe['y'], ax=ax, fill=True, levels=50, thresh=0.2, cmap=cmap, alpha=0.4)
            pitch.scatter(pe['x'], pe['y'], ax=ax, color=color, alpha=0.6, s=30, label=p)
            
    ax.legend(facecolor='#fcfcfc', handlelength=2, fontsize=12, loc='upper left')
    return fig