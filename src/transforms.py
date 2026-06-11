import pandas as pd
import numpy as np

def clean_events_data(events_df):
    df = events_df.copy()
    if 'location' in df.columns:
        df['x'] = df['location'].apply(lambda loc: loc[0] if isinstance(loc, list) else np.nan)
        df['y'] = df['location'].apply(lambda loc: loc[1] if isinstance(loc, list) else np.nan)
    if 'pass_end_location' in df.columns:
        df['pass_end_x'] = df['pass_end_location'].apply(lambda loc: loc[0] if isinstance(loc, list) else np.nan)
        df['pass_end_y'] = df['pass_end_location'].apply(lambda loc: loc[1] if isinstance(loc, list) else np.nan)
    return df

def extract_team_events(events_df, team_name):
    return events_df[events_df['team'] == team_name].copy()
