import re
import html

def format_insight(text):
    escaped_text = html.escape(text)
    return re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', escaped_text)

def generate_coaching_insights(team_home, home_metrics, team_away, away_metrics, field_tilt_home, ppda_home, ppda_away, home_prog_passes, away_prog_passes, player_impact_df, lang="EN", translations=None):
    if translations is None: return []
    t = translations[lang]
    insights = []
    
    # 1. Quality Gap
    if home_metrics['total_xg'] > away_metrics['total_xg'] * 2.0:
        insights.append(t["insight_quality_home"].format(team=team_home, opp=team_away))
    elif away_metrics['total_xg'] > home_metrics['total_xg'] * 2.0:
        insights.append(t["insight_quality_home"].format(team=team_away, opp=team_home))
    
    # 2. Territorial Logic (Field Tilt)
    # 0.6+ is dominant, 0.4-0.6 is balanced, <0.4 is pinned back
    if field_tilt_home > 0.65:
        territory_label = "dominant"
        insights.append(t["insight_tilt_home"].format(team=team_home, opp=team_away))
    elif field_tilt_home < 0.35:
        territory_label = "pinned"
        insights.append(t["insight_tilt_away"].format(team=team_away, opp=team_home))
    else:
        territory_label = "balanced"
        
    # 3. Pressing Logic (PPDA) - nuancing based on territory
    # Low PPDA (<10) is aggressive, High PPDA (>20) is passive/deep block
    if ppda_home < 10:
        if territory_label == "dominant":
            insights.append(f"**{team_home}** utilized a highly effective 'squeeze', winning balls back almost immediately.")
        elif territory_label == "pinned":
             # This is the "contradiction" fix: if pinned but low PPDA, it's a frantic defense
            insights.append(f"**{team_home}** was forced into high-volume emergency defending in their own half.")
        else:
            insights.append(t["insight_press"].format(team=team_home))
    elif ppda_home > 22:
        if territory_label == "pinned":
            insights.append(f"**{team_home}** settled into a deep, passive defensive block.")
            
    # 4. Verticality
    if home_prog_passes > away_prog_passes + 15:
        insights.append(t["insight_prog"].format(team=team_home))
    elif away_prog_passes > home_prog_passes + 15:
        insights.append(t["insight_prog"].format(team=team_away))

    return insights[:4]

def generate_player_insights(player_metrics, lang="EN", translations=None):
    if translations is None or not player_metrics: return []
    t = translations[lang]
    insights = []
    
    p_name = player_metrics.get("player_name")
    role = player_metrics.get("role", "Other")
    p90 = player_metrics.get("p90", {})
    metrics = player_metrics.get("metrics", {})

    if player_metrics.get("impact_score", 0) > 15:
        insights.append(t["insight_player_high_impact"].format(player=p_name, score=player_metrics["impact_score"]))
        
    if role == 'CB' and metrics.get("Progressive Passes", 0) >= 5:
        insights.append(t["insight_player_ball_playing_cb"].format(player=p_name, prog=metrics.get("Progressive Passes")))
    elif role == 'MID' and metrics.get("Pass Completion %", 0) > 90:
        insights.append(t["insight_player_tempo"].format(player=p_name))
    elif (role == 'FWD' or role == 'AM/W') and p90.get("xG", 0) >= 0.4:
        insights.append(t["insight_player_threat"].format(player=p_name, xg=p90.get("xG")))

    return insights[:3]

def generate_player_comparison_insights(p1_metrics, p2_metrics, lang="EN", translations=None):
    if translations is None or not p1_metrics or not p2_metrics: return []
    t = translations[lang]
    insights = []

    p1_name, p2_name = p1_metrics['player_name'], p2_metrics['player_name']
    m1, m2 = p1_metrics['minutes_played'], p2_metrics['minutes_played']
    
    if abs(m1 - m2) > 15:
        insights.append(t["comp_playtime_gap"].format(p1=p1_name, m1=m1, p2=p2_name, m2=m2))

    if p1_metrics['role'] != p2_metrics['role']:
        insights.append(t["comp_role_diff"].format(p1=p1_name, r1=p1_metrics['role'], p2=p2_name, r2=p2_metrics['role']))
    else:
        insights.append(f"Matching roles: Both players acting as **{p1_metrics['role']}**.")

    # More detailed comparison
    metrics_to_compare = [
        ("xG", "Goal threat"),
        ("Key Passes", "Creativity"),
        ("Progressive Passes", "Ball progression"),
        ("Tackles", "Defensive activity")
    ]
    
    for metric, label in metrics_to_compare:
        v1 = p1_metrics['metrics'].get(metric, 0)
        v2 = p2_metrics['metrics'].get(metric, 0)
        if v1 > v2 * 1.5 and v1 > 1:
            insights.append(f"**{p1_name}** significantly more active in {label} ({v1} vs {v2}).")
        elif v2 > v1 * 1.5 and v2 > 1:
            insights.append(f"**{p2_name}** significantly more active in {label} ({v2} vs {v1}).")

    diff = p1_metrics['impact_score'] - p2_metrics['impact_score']
    if abs(diff) > 5:
        winner = p1_name if diff > 0 else p2_name
        insights.append(t["comp_impact_gap"].format(winner=winner, diff=abs(round(diff, 1))))

    return insights

def generate_sector_insights(sector_df, team_name, lang="EN", translations=None):
    if translations is None: return []
    t = translations[lang]
    insights = []
    
    team_data = sector_df[sector_df['team'] == team_name]
    
    # Strongest sector
    top_sector = team_data.loc[team_data['sector_score'].idxmax()]
    insights.append(f"Highest control in **Zone {int(top_sector['sector_x'])}-{int(top_sector['sector_y'])}** (Score: {top_sector['sector_score']}).")
    
    # Turnover danger
    high_turnover = team_data.loc[team_data['turnovers'].idxmax()]
    if high_turnover['turnovers'] > 5:
        insights.append(f"⚠️ High turnover risk in **Zone {int(high_turnover['sector_x'])}-{int(high_turnover['sector_y'])}** ({int(high_turnover['turnovers'])} losses).")
        
    return insights

def generate_post_match_review(events_df, sector_df, team_name, opp_team, lang="EN", translations=None):
    if translations is None: return {"positives":[], "weaknesses":[], "takeaways":[]}
    t = translations[lang]
    
    team_events = events_df[events_df['team'] == team_name]
    opp_events = events_df[events_df['team'] == opp_team]
    
    positives = []
    weaknesses = []
    
    # 1. Goal Quality & efficiency
    xg_team = team_events[team_events['type'] == 'Shot']['shot_statsbomb_xg'].sum()
    xg_opp = opp_events[opp_events['type'] == 'Shot']['shot_statsbomb_xg'].sum()
    
    if xg_team > xg_opp + 0.5:
        positives.append(f"Superior chance creation with {xg_team:.2f} total xG.")
    elif xg_team < xg_opp - 0.5:
        weaknesses.append(f"Conceded high-value scoring opportunities ({xg_opp:.2f} xG).")
        
    # 2. Territorial Dominance
    f3_team = len(team_events[(team_events['type'] == 'Pass') & (team_events['x'] >= 80) & (team_events['pass_outcome'].isna())])
    f3_opp = len(opp_events[(opp_events['type'] == 'Pass') & (opp_events['x'] >= 80) & (opp_events['pass_outcome'].isna())])
    
    if f3_team > f3_opp * 1.3:
        positives.append("Excellent sustained pressure in the opponent's final third.")
    elif f3_opp > f3_team * 1.3:
        weaknesses.append("Unable to disrupt opponent's final third entries.")
        
    # 3. Pressing Effectiveness
    def_high = len(team_events[(team_events['type'].isin(['Interception', 'Ball Recovery', 'Duel'])) & (team_events['x'] > 60)])
    if def_high > 15:
        positives.append("Effective high-pressing winning balls in advanced positions.")
    
    # 4. Vertical Progression
    prog_passes = len(team_events[(team_events['type'] == 'Pass') & (team_events.get('is_progressive', False))])
    if prog_passes > 30:
        positives.append("Strong verticality and progressive ball movement.")
    elif prog_passes < 15:
        weaknesses.append("Lacked verticality, favoring low-risk lateral circulation.")

    # 5. Sector control
    team_sectors = sector_df[sector_df['team'] == team_name]
    # More robust gap detection: only count significant structural holes
    critical_gaps = len(team_sectors[team_sectors['sector_score'] < -2.0])
    if critical_gaps >= 3:
        weaknesses.append(f"Significant structural holes in {critical_gaps} pitch sectors.")
    elif team_sectors['sector_score'].mean() > 2.0:
        positives.append("Solid structural control across most pitch areas.")

    # 6. Set Piece Threat
    set_piece_shots = len(team_events[(team_events['type'] == 'Shot') & (team_events['shot_type'].isin(['Free Kick', 'Corner']))])
    if set_piece_shots >= 3:
        positives.append(f"High threat from dead-ball situations ({set_piece_shots} shots).")

    # Ensure we always have content
    if len(positives) < 2: positives.append("Maintained tactical organization for long periods.")
    if len(weaknesses) < 2: weaknesses.append("Prone to counter-attacks during high possession phases.")
    
    takeaways = [
        "Strengthen defensive transitions to mitigate turnover risks.",
        "Utilize high-control zones for systematic build-up.",
        "Optimize final third patterns to improve xG conversion."
    ]
    
    return {"positives": positives[:4], "weaknesses": weaknesses[:4], "takeaways": takeaways}
