import pandas as pd
import numpy as np

def calculate_team_metrics(team_events_df):
    """
    Calculate summary metrics for a team based on their events.
    """
    metrics = {}
    
    shots = team_events_df[team_events_df['type'] == 'Shot']
    metrics['total_shots'] = len(shots)
    metrics['total_goals'] = len(shots[shots['shot_outcome'] == 'Goal'])
    
    # On target: Goal, Saved, Post, Saved Off Line, Saved to Post
    on_target_outcomes = ['Goal', 'Saved', 'Post', 'Saved Off Line', 'Saved to Post']
    metrics['shots_on_target'] = len(shots[shots['shot_outcome'].isin(on_target_outcomes)])
    
    metrics['total_xg'] = shots['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in shots.columns else 0.0
    
    passes = team_events_df[team_events_df['type'] == 'Pass']
    metrics['total_passes'] = len(passes)
    successful_passes = passes[passes['pass_outcome'].isna()]
    metrics['pass_accuracy'] = (len(successful_passes) / len(passes) * 100) if len(passes) > 0 else 0.0
    
    return metrics

def calculate_field_tilt(home_events, away_events):
    """
    Field Tilt: Share of final third passes.
    """
    home_f3_passes = len(home_events[(home_events['type'] == 'Pass') & (home_events['x'] >= 80) & (home_events['pass_outcome'].isna())])
    away_f3_passes = len(away_events[(away_events['type'] == 'Pass') & (away_events['x'] >= 80) & (away_events['pass_outcome'].isna())])
    
    total_f3 = home_f3_passes + away_f3_passes
    if total_f3 == 0: return 0.5, 0.5
    
    return home_f3_passes / total_f3, away_f3_passes / total_f3

def calculate_ppda_proxy(defending_team_events, attacking_team_passes):
    """
    PPDA Proxy: Opponent passes allowed in their attacking 60% per defensive action.
    """
    opp_passes = attacking_team_passes[attacking_team_passes['x'] >= 48]
    
    def_actions = defending_team_events[defending_team_events['type'].isin(['Interception', 'Ball Recovery', 'Foul Committed', 'Duel'])]
    # Filter for actions in the press zone (high pitch)
    def_actions = def_actions[def_actions['x'] >= 40]
    
    if len(def_actions) == 0: return 100.0
    return len(opp_passes) / len(def_actions)

def calculate_final_third_metrics(team_events):
    entries = len(team_events[(team_events['type'] == 'Pass') & (team_events['x'] < 80) & (team_events['pass_end_x'] >= 80) & (team_events['pass_outcome'].isna())])
    touches = len(team_events[team_events['x'] >= 80])
    return entries, touches

def calculate_defensive_actions(team_events):
    return len(team_events[team_events['type'].isin(['Interception', 'Ball Recovery', 'Duel', 'Clearance', 'Block'])])

def identify_progressive_passes(team_events):
    passes = team_events[team_events['type'] == 'Pass'].copy()
    if passes.empty: return passes
    
    def is_progressive(row):
        start_x, end_x = row['x'], row['pass_end_x']
        if pd.isna(start_x) or pd.isna(end_x): return False
        dist_start = 120 - start_x
        dist_end = 120 - end_x
        return (dist_end < dist_start * 0.75) if start_x < 60 else (dist_end < dist_start * 0.90)

    passes['is_progressive'] = passes.apply(is_progressive, axis=1)
    return passes[passes['is_progressive'] & passes['pass_outcome'].isna()]

def calculate_player_metrics(events_df, player_name):
    player_events = events_df[events_df['player'] == player_name].copy()
    if player_events.empty: return None
    
    pos_map = {
        'Center Back': 'CB', 'Left Center Back': 'CB', 'Right Center Back': 'CB',
        'Left Back': 'FB/WB', 'Right Back': 'FB/WB', 'Left Wing Back': 'FB/WB', 'Right Wing Back': 'FB/WB',
        'Defensive Midfield': 'MID', 'Center Midfield': 'MID', 'Left Midfield': 'MID', 'Right Midfield': 'MID',
        'Attacking Midfield': 'AM/W', 'Left Wing': 'AM/W', 'Right Wing': 'AM/W',
        'Center Forward': 'FWD', 'Secondary Striker': 'FWD', 'Striker': 'FWD'
    }
    main_pos = player_events['position'].mode().iloc[0] if not player_events['position'].dropna().empty else 'Unknown'
    role = pos_map.get(main_pos, 'Other')

    min_m = player_events['minute'].min()
    max_m = player_events['minute'].max()
    played = max(1, max_m - min_m)
    p90 = 90 / played

    shots = player_events[player_events['type'] == 'Shot']
    xg = shots['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in shots.columns else 0.0
    
    passes = player_events[player_events['type'] == 'Pass']
    att = len(passes)
    comp = len(passes[passes['pass_outcome'].isna()])
    acc = (comp / att * 100) if att > 0 else 0.0
    
    key = len(passes[passes['pass_shot_assist_id'].notna()]) if 'pass_shot_assist_id' in passes.columns else 0
    
    def check_prog(row):
        sx, ex = row['x'], row['pass_end_x']
        if pd.isna(sx) or pd.isna(ex): return False
        ds, de = 120-sx, 120-ex
        return (de < ds*0.75) if sx < 60 else (de < ds*0.90)
    
    prog = sum(passes[passes['pass_outcome'].isna()].apply(check_prog, axis=1)) if att > 0 else 0
    
    tackles = len(player_events[(player_events['type'] == 'Duel') & (player_events.get('duel_type') == 'Tackle')])
    interceptions = len(player_events[player_events['type'] == 'Interception'])
    recoveries = len(player_events[player_events['type'] == 'Ball Recovery'])
    
    f3_touches = len(player_events[player_events['x'] >= 80])
    box_touches = len(player_events[(player_events['x'] >= 102) & (player_events['y'] >= 18) & (player_events['y'] <= 62)])

    impact = (xg*10) + (key*2) + prog + (tackles*1.5) + (interceptions*1.5) + (recoveries*0.5) + (f3_touches*0.1)

    return {
        "player_name": player_name,
        "position": main_pos,
        "role": role,
        "minutes_played": played,
        "impact_score": round(impact, 1),
        "metrics": {
            "Goals": int(len(shots[shots['shot_outcome'] == 'Goal'])),
            "Shots": len(shots),
            "xG": round(xg, 2),
            "Passes Attempted": att,
            "Pass Completion %": round(acc, 1),
            "Key Passes": key,
            "Progressive Passes": prog,
            "Tackles": tackles,
            "Interceptions": interceptions,
            "Recoveries": recoveries,
            "Final 3rd Touches": f3_touches,
            "Penalty Box Touches": box_touches
        },
        "p90": {
            "xG": round(xg * p90, 2),
            "Key Passes": round(key * p90, 1),
            "Progressive Passes": round(prog * p90, 1),
            "Tackles": round(tackles * p90, 1),
            "Interceptions": round(interceptions * p90, 1),
            "Recoveries": round(recoveries * p90, 1),
            "F3 Touches": round(f3_touches * p90, 1),
            "Box Touches": round(box_touches * p90, 1)
        }
    }

def calculate_sector_metrics(events_df, team_home, team_away, x_bins=6, y_bins=5):
    # Add progressive pass flag to the main events_df for later use
    def is_prog(row):
        if row['type'] != 'Pass': return False
        sx, ex = row['x'], row['pass_end_x']
        if pd.isna(sx) or pd.isna(ex): return False
        ds, de = 120-sx, 120-ex
        return (de < ds*0.75) if sx < 60 else (de < ds*0.90)
    
    events_df['is_progressive'] = events_df.apply(is_prog, axis=1)

    x_edges = np.linspace(0, 120, x_bins + 1)
# ... rest of the function
    y_edges = np.linspace(0, 80, y_bins + 1)
    
    results = []
    for team in [team_home, team_away]:
        team_df = events_df[events_df['team'] == team]
        for i in range(x_bins):
            for j in range(y_bins):
                sector_events = team_df[
                    (team_df['x'] >= x_edges[i]) & (team_df['x'] < x_edges[i+1]) &
                    (team_df['y'] >= y_edges[j]) & (team_df['y'] < y_edges[j+1])
                ]
                
                xg = sector_events[sector_events['type'] == 'Shot']['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in sector_events.columns else 0
                passes = sector_events[sector_events['type'] == 'Pass']
                key = len(passes[passes['pass_shot_assist_id'].notna()]) if 'pass_shot_assist_id' in passes.columns else 0
                turnovers = len(sector_events[sector_events['type'] == 'Dispossessed']) + len(passes[passes['pass_outcome'].notna()])
                
                score = (xg*10) + (key*3) - (turnovers*0.2)
                
                results.append({
                    'team': team, 'sector_x': i+1, 'sector_y': j+1,
                    'xg': round(xg, 3), 'key_passes': key, 'turnovers': turnovers,
                    'sector_score': round(score, 2)
                })
    return pd.DataFrame(results)
