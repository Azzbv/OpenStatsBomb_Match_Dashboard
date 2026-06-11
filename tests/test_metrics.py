import pandas as pd
import numpy as np
from src.metrics import calculate_player_metrics, calculate_team_metrics

def test_calculate_player_metrics_empty():
    df = pd.DataFrame(columns=['player', 'type', 'minute', 'position'])
    res = calculate_player_metrics(df, "NonExistent")
    assert res is None

def test_calculate_player_metrics_basic():
    data = [
        {'player': 'P1', 'type': 'Pass', 'minute': 1, 'position': 'Center Midfield', 'pass_outcome': np.nan, 'x': 50, 'pass_end_x': 60, 'y': 40, 'pass_end_y': 40},
        {'player': 'P1', 'type': 'Shot', 'minute': 2, 'position': 'Center Midfield', 'shot_outcome': 'Goal', 'shot_statsbomb_xg': 0.1, 'x': 110, 'y': 40},
        {'player': 'P1', 'type': 'Pass', 'minute': 91, 'position': 'Center Midfield', 'pass_outcome': 'Incomplete', 'x': 50, 'pass_end_x': 60, 'y': 40, 'pass_end_y': 40}
    ]
    df = pd.DataFrame(data)
    
    res = calculate_player_metrics(df, 'P1')
    
    assert res is not None
    assert res['player_name'] == 'P1'
    assert res['minutes_played'] == 90 
    assert res['metrics']['Goals'] == 1
    assert res['metrics']['Passes Attempted'] == 2
    assert res['metrics']['Pass Completion %'] == 50.0
    assert res['metrics']['xG'] == 0.1

def test_calculate_team_metrics():
    data = [
        {'team': 'T1', 'type': 'Shot', 'shot_outcome': 'Goal', 'shot_statsbomb_xg': 0.5, 'pass_outcome': np.nan},
        {'team': 'T1', 'type': 'Shot', 'shot_outcome': 'Saved', 'shot_statsbomb_xg': 0.2, 'pass_outcome': np.nan},
        {'team': 'T1', 'type': 'Pass', 'pass_outcome': np.nan, 'shot_outcome': np.nan},
        {'team': 'T1', 'type': 'Pass', 'pass_outcome': 'Incomplete', 'shot_outcome': np.nan}
    ]
    df = pd.DataFrame(data)
    
    res = calculate_team_metrics(df)
    
    assert res['total_shots'] == 2
    assert res['total_goals'] == 1
    assert res['shots_on_target'] == 2
    assert res['total_xg'] == 0.7
    assert res['total_passes'] == 2
    assert res['pass_accuracy'] == 50.0
