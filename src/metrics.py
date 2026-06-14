import pandas as pd
import numpy as np

# Floor for the p90 denominator; without it, sparse-minute players get wildly
# inflated per-90 figures.
P90_MIN_MINUTES = 15


def _is_progressive(start_x, end_x):
    if pd.isna(start_x) or pd.isna(end_x):
        return False
    dist_start = 120 - start_x
    dist_end = 120 - end_x
    return (dist_end < dist_start * 0.75) if start_x < 60 else (dist_end < dist_start * 0.90)


def _progressive_mask(passes):
    if passes.empty:
        return pd.Series(False, index=passes.index)
    sx = passes['x']
    ex = passes['pass_end_x']
    dist_start = 120 - sx
    dist_end = 120 - ex
    threshold = np.where(sx < 60, 0.75, 0.90)
    mask = dist_end < dist_start * threshold
    mask = mask & sx.notna() & ex.notna()
    return pd.Series(mask, index=passes.index).fillna(False)


def _match_end_minute(events_df):
    minutes = events_df['minute'].dropna()
    if minutes.empty:
        return 90
    return int(np.ceil(minutes.max()))


def calculate_minutes_played(events_df):
    """Accurate minutes per player from Starting XI / Substitution / red-card
    events. Players not covered (e.g. missing Starting XI) are absent, so the
    caller falls back to the event-span proxy."""
    end_min = _match_end_minute(events_df)
    on_at = {}
    off_at = {}

    starting = events_df[events_df['type'] == 'Starting XI']
    for _, row in starting.iterrows():
        tactics = row.get('tactics')
        if isinstance(tactics, dict):
            for entry in tactics.get('lineup', []):
                name = (entry.get('player') or {}).get('name')
                if name:
                    on_at.setdefault(name, 0)

    subs = events_df[events_df['type'] == 'Substitution']
    for _, row in subs.iterrows():
        minute = row.get('minute')
        if pd.isna(minute):
            continue
        minute = int(minute)
        player_off = row.get('player')
        player_on = row.get('substitution_replacement')
        if isinstance(player_off, str):
            off_at.setdefault(player_off, minute)
        if isinstance(player_on, str):
            on_at.setdefault(player_on, minute)

    card_cols = [c for c in ('foul_committed_card', 'bad_behaviour_card') if c in events_df.columns]
    red_values = {'Red Card', 'Second Yellow'}
    for col in card_cols:
        sent_off = events_df[events_df[col].isin(red_values)]
        for _, row in sent_off.iterrows():
            name = row.get('player')
            minute = row.get('minute')
            if isinstance(name, str) and not pd.isna(minute):
                off_at[name] = min(off_at.get(name, end_min), int(minute))

    minutes = {}
    players = set(on_at) | set(off_at)
    for name in players:
        start = on_at.get(name, 0)
        end = off_at.get(name, end_min)
        minutes[name] = max(0, end - start)
    return minutes


def calculate_team_metrics(team_events_df):
    metrics = {}

    shots = team_events_df[team_events_df['type'] == 'Shot']
    metrics['total_shots'] = len(shots)
    metrics['total_goals'] = len(shots[shots['shot_outcome'] == 'Goal'])

    on_target_outcomes = ['Goal', 'Saved', 'Post', 'Saved Off Line', 'Saved to Post']
    metrics['shots_on_target'] = len(shots[shots['shot_outcome'].isin(on_target_outcomes)])

    metrics['total_xg'] = shots['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in shots.columns else 0.0

    passes = team_events_df[team_events_df['type'] == 'Pass']
    metrics['total_passes'] = len(passes)
    successful_passes = passes[passes['pass_outcome'].isna()]
    metrics['pass_accuracy'] = (len(successful_passes) / len(passes) * 100) if len(passes) > 0 else 0.0

    return metrics

def calculate_field_tilt(home_events, away_events):
    home_f3_passes = len(home_events[(home_events['type'] == 'Pass') & (home_events['x'] >= 80) & (home_events['pass_outcome'].isna())])
    away_f3_passes = len(away_events[(away_events['type'] == 'Pass') & (away_events['x'] >= 80) & (away_events['pass_outcome'].isna())])

    total_f3 = home_f3_passes + away_f3_passes
    if total_f3 == 0: return 0.5, 0.5

    return home_f3_passes / total_f3, away_f3_passes / total_f3

PPDA_PRESS_ZONE_X = 48


def calculate_ppda_proxy(defending_team_events, attacking_team_passes):
    """Opponent passes per defensive action, both counted in the same press
    zone. Returns NaN when there are no defensive actions (undefined, not a
    genuinely high PPDA)."""
    opp_passes = attacking_team_passes[attacking_team_passes['x'] >= PPDA_PRESS_ZONE_X]

    def_actions = defending_team_events[
        defending_team_events['type'].isin(['Interception', 'Ball Recovery', 'Foul Committed', 'Duel'])
    ]
    def_actions = def_actions[def_actions['x'] >= PPDA_PRESS_ZONE_X]

    if len(def_actions) == 0:
        return float('nan')
    return len(opp_passes) / len(def_actions)

def identify_progressive_passes(team_events):
    passes = team_events[team_events['type'] == 'Pass'].copy()
    if passes.empty: return passes

    is_prog = _progressive_mask(passes)
    return passes[is_prog & passes['pass_outcome'].isna()]

def calculate_player_metrics(events_df, player_name, minutes_lookup=None):
    """minutes_lookup: optional {player: minutes} from calculate_minutes_played,
    computed once per match. Used when it covers the player; else the event-span
    proxy is used."""
    player_events = events_df[events_df['player'] == player_name].copy()
    if player_events.empty: return None

    pos_map = {
        'Center Back': 'CB', 'Left Center Back': 'CB', 'Right Center Back': 'CB',
        'Left Back': 'FB/WB', 'Right Back': 'FB/WB', 'Left Wing Back': 'FB/WB', 'Right Wing Back': 'FB/WB',
        'Defensive Midfield': 'MID', 'Center Midfield': 'MID', 'Left Midfield': 'MID', 'Right Midfield': 'MID',
        'Attacking Midfield': 'AM/W', 'Left Wing': 'AM/W', 'Right Wing': 'AM/W',
        'Center Forward': 'FWD', 'Secondary Striker': 'FWD', 'Striker': 'FWD'
    }
    if 'position' in player_events.columns and not player_events['position'].dropna().empty:
        main_pos = player_events['position'].mode().iloc[0]
    else:
        main_pos = 'Unknown'
    role = pos_map.get(main_pos, 'Other')

    real_minutes = minutes_lookup.get(player_name) if minutes_lookup else None
    if real_minutes is not None and real_minutes > 0:
        played = int(real_minutes)
    else:
        min_m = player_events['minute'].min()
        max_m = player_events['minute'].max()
        span = max_m - min_m
        played = int(span) if span > 0 else 1
    p90 = 90 / max(played, P90_MIN_MINUTES)

    shots = player_events[player_events['type'] == 'Shot']
    xg = shots['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in shots.columns else 0.0
    
    passes = player_events[player_events['type'] == 'Pass']
    att = len(passes)
    comp = len(passes[passes['pass_outcome'].isna()])
    acc = (comp / att * 100) if att > 0 else 0.0
    
    key = len(passes[passes['pass_shot_assist_id'].notna()]) if 'pass_shot_assist_id' in passes.columns else 0

    completed_passes = passes[passes['pass_outcome'].isna()]
    prog = int(_progressive_mask(completed_passes).sum()) if att > 0 else 0
    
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
    """Per-sector attacking value and turnover risk for both teams, over the
    full grid (empty cells included). Does NOT mutate the input frame."""
    df = events_df.copy()

    x_edges = np.linspace(0, 120, x_bins + 1)
    y_edges = np.linspace(0, 80, y_bins + 1)

    df = df[df['team'].isin([team_home, team_away])].dropna(subset=['x', 'y'])

    has_xg = 'shot_statsbomb_xg' in df.columns
    has_key = 'pass_shot_assist_id' in df.columns

    df = df.assign(
        sector_x=pd.cut(df['x'], bins=x_edges, labels=range(1, x_bins + 1),
                        include_lowest=True, right=False).astype('Int64'),
        sector_y=pd.cut(df['y'], bins=y_edges, labels=range(1, y_bins + 1),
                        include_lowest=True, right=False).astype('Int64'),
    )
    df = df.dropna(subset=['sector_x', 'sector_y'])

    is_shot = df['type'] == 'Shot'
    is_pass = df['type'] == 'Pass'
    df['_xg'] = (df['shot_statsbomb_xg'].where(is_shot, 0.0) if has_xg else 0.0)
    df['_key'] = ((is_pass & df['pass_shot_assist_id'].notna()).astype(int)
                  if has_key else 0)
    failed_pass = is_pass & df['pass_outcome'].notna()
    df['_turnover'] = ((df['type'] == 'Dispossessed') | failed_pass).astype(int)

    grouped = df.groupby(['team', 'sector_x', 'sector_y'], observed=True).agg(
        xg=('_xg', 'sum'),
        key_passes=('_key', 'sum'),
        turnovers=('_turnover', 'sum'),
    ).reset_index()

    full_index = pd.MultiIndex.from_product(
        [[team_home, team_away], range(1, x_bins + 1), range(1, y_bins + 1)],
        names=['team', 'sector_x', 'sector_y'],
    )
    grouped = (grouped.set_index(['team', 'sector_x', 'sector_y'])
               .reindex(full_index, fill_value=0)
               .reset_index())

    grouped['sector_score'] = (grouped['xg'] * 10
                               + grouped['key_passes'] * 3
                               - grouped['turnovers'] * 0.2)
    grouped['xg'] = grouped['xg'].round(3)
    grouped['sector_score'] = grouped['sector_score'].round(2)
    grouped['key_passes'] = grouped['key_passes'].astype(int)
    grouped['turnovers'] = grouped['turnovers'].astype(int)

    return grouped[['team', 'sector_x', 'sector_y', 'xg', 'key_passes', 'turnovers', 'sector_score']]
