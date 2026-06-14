"""Regression tests for the metrics fixes (sector mutation, PPDA NaN,
p90 floor, vectorized progressive parity, real minutes)."""
import numpy as np
import pandas as pd

from src.metrics import (
    calculate_sector_metrics,
    calculate_ppda_proxy,
    calculate_player_metrics,
    calculate_minutes_played,
    identify_progressive_passes,
    _is_progressive,
    _progressive_mask,
    P90_MIN_MINUTES,
)


def _make_match():
    """A small synthetic two-team match with passes, shots and defensive actions."""
    rows = []
    for i in range(20):
        rows.append({'team': 'Home', 'type': 'Pass', 'x': 50, 'y': 40,
                     'pass_end_x': 95, 'pass_end_y': 40, 'pass_outcome': np.nan,
                     'minute': i, 'second': 0, 'player': 'H1', 'position': 'Center Midfield',
                     'shot_statsbomb_xg': np.nan, 'shot_outcome': np.nan,
                     'pass_shot_assist_id': np.nan, 'pass_recipient': 'H2', 'id': i})
    for i in range(5):
        rows.append({'team': 'Home', 'type': 'Shot', 'x': 110, 'y': 40,
                     'pass_end_x': np.nan, 'pass_end_y': np.nan, 'pass_outcome': np.nan,
                     'minute': i, 'second': 0, 'player': 'H3', 'position': 'Center Forward',
                     'shot_statsbomb_xg': 0.3, 'shot_outcome': 'Goal' if i == 0 else 'Saved',
                     'pass_shot_assist_id': np.nan, 'id': 100 + i})
    for i in range(8):
        rows.append({'team': 'Away', 'type': 'Pass', 'x': 30, 'y': 20,
                     'pass_end_x': 35, 'pass_end_y': 20, 'pass_outcome': 'Incomplete',
                     'minute': i, 'second': 0, 'player': 'A1', 'position': 'Left Back',
                     'shot_statsbomb_xg': np.nan, 'shot_outcome': np.nan,
                     'pass_shot_assist_id': np.nan, 'pass_recipient': 'A2', 'id': 200 + i})
    for i in range(6):
        rows.append({'team': 'Away', 'type': 'Interception', 'x': 50, 'y': 40,
                     'pass_end_x': np.nan, 'pass_end_y': np.nan, 'pass_outcome': np.nan,
                     'minute': i, 'second': 0, 'player': 'A2', 'position': 'Defensive Midfield',
                     'shot_statsbomb_xg': np.nan, 'shot_outcome': np.nan,
                     'pass_shot_assist_id': np.nan, 'id': 300 + i})
    return pd.DataFrame(rows)


def test_sector_metrics_does_not_mutate_input():
    df = _make_match()
    cols_before = set(df.columns)
    calculate_sector_metrics(df, 'Home', 'Away')
    # Previously this wrote an 'is_progressive' column onto the caller's frame.
    assert set(df.columns) == cols_before


def test_sector_metrics_returns_full_grid():
    df = _make_match()
    sdf = calculate_sector_metrics(df, 'Home', 'Away', x_bins=6, y_bins=5)
    # Full grid for both teams, including empty cells.
    assert len(sdf) == 6 * 5 * 2
    assert set(sdf['team']) == {'Home', 'Away'}
    assert set(sdf.columns) == {'team', 'sector_x', 'sector_y', 'xg',
                                'key_passes', 'turnovers', 'sector_score'}


def test_ppda_returns_nan_when_no_defensive_actions():
    df = _make_match()
    # Home has no defensive actions in the press zone -> undefined PPDA.
    home_ppda = calculate_ppda_proxy(df[df.team == 'Home'],
                                     df[(df.team == 'Away') & (df.type == 'Pass')])
    assert np.isnan(home_ppda)


def test_ppda_computes_ratio_when_actions_present():
    df = _make_match()
    # Away has 6 interceptions at x=50 (>=48), Home has 20 passes at x=50.
    away_ppda = calculate_ppda_proxy(df[df.team == 'Away'],
                                     df[(df.team == 'Home') & (df.type == 'Pass')])
    assert away_ppda == 20 / 6


def test_p90_floor_prevents_inflation():
    df = _make_match()
    # H3's shots span minutes 0-4 (span 4). With a 15' floor the p90 multiplier
    # is 90/15=6, not 90/4=22.5.
    pm = calculate_player_metrics(df, 'H3')
    assert pm['minutes_played'] == 4  # true event span reported
    expected_p90_xg = round((5 * 0.3) * (90 / P90_MIN_MINUTES), 2)
    assert pm['p90']['xG'] == expected_p90_xg


def test_progressive_vectorized_matches_scalar():
    df = _make_match()
    passes = df[df['type'] == 'Pass'].copy()
    mask = _progressive_mask(passes)
    scalar = passes.apply(lambda r: _is_progressive(r['x'], r['pass_end_x']), axis=1)
    assert mask.tolist() == scalar.tolist()


def test_identify_progressive_passes_counts_completed_only():
    df = _make_match()
    # Home: 20 completed progressive passes (50->95). Away: 8 progressive-by-distance
    # but all Incomplete, so excluded.
    assert len(identify_progressive_passes(df[df.team == 'Home'])) == 20
    assert len(identify_progressive_passes(df[df.team == 'Away'])) == 0


def test_calculate_minutes_played_starters_subs_and_cards():
    # Starting XI for one team, a substitution, and a red card.
    rows = [
        {'type': 'Starting XI', 'team': 'T', 'minute': 0, 'player': np.nan,
         'substitution_replacement': np.nan, 'foul_committed_card': np.nan,
         'tactics': {'lineup': [
             {'player': {'id': 1, 'name': 'Starter'}},
             {'player': {'id': 2, 'name': 'GetsSubbed'}},
             {'player': {'id': 3, 'name': 'GetsRed'}},
         ]}},
        {'type': 'Substitution', 'team': 'T', 'minute': 60, 'player': 'GetsSubbed',
         'substitution_replacement': 'SubOn', 'foul_committed_card': np.nan, 'tactics': np.nan},
        {'type': 'Foul Committed', 'team': 'T', 'minute': 75, 'player': 'GetsRed',
         'substitution_replacement': np.nan, 'foul_committed_card': 'Red Card', 'tactics': np.nan},
        {'type': 'Pass', 'team': 'T', 'minute': 90, 'player': 'Starter',
         'substitution_replacement': np.nan, 'foul_committed_card': np.nan, 'tactics': np.nan},
    ]
    df = pd.DataFrame(rows)
    minutes = calculate_minutes_played(df)
    assert minutes['Starter'] == 90       # full match (end minute = 90)
    assert minutes['GetsSubbed'] == 60    # off at 60
    assert minutes['SubOn'] == 30         # on 60 -> end 90
    assert minutes['GetsRed'] == 75       # sent off at 75


def test_calculate_player_metrics_uses_real_minutes_when_provided():
    df = _make_match()
    # Provide a real-minutes lookup that differs from the event span.
    pm = calculate_player_metrics(df, 'H3', minutes_lookup={'H3': 90})
    assert pm['minutes_played'] == 90
    # p90 now uses 90, not the 4-minute span.
    assert pm['p90']['xG'] == round((5 * 0.3) * (90 / 90), 2)
