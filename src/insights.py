import re
import html

def format_insight(text):
    escaped_text = html.escape(text)
    return re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', escaped_text)

def generate_coaching_insights(team_home, home_metrics, team_away, away_metrics, field_tilt_home, ppda_home, ppda_away, home_prog_passes, away_prog_passes, player_impact_df, lang="EN", translations=None):
    if translations is None: return []
    t = translations[lang]
    insights = []
    
    if home_metrics['total_xg'] > away_metrics['total_xg'] * 1.5:
        insights.append(t["insight_quality_home"].format(team=team_home, opp=team_away))
    
    if field_tilt_home > 0.6:
        insights.append(t["insight_tilt_home"].format(team=team_home, opp=team_away))
    elif field_tilt_home < 0.4:
        insights.append(t["insight_tilt_away"].format(team=team_away, opp=team_home))
        
    if ppda_home < 10:
        insights.append(t["insight_press"].format(team=team_home))
        
    if home_prog_passes > away_prog_passes + 10:
        insights.append(t["insight_prog"].format(team=team_home))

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

    m1, m2 = p1_metrics['minutes_played'], p2_metrics['minutes_played']
    if abs(m1 - m2) > 15:
        insights.append(t["comp_playtime_gap"].format(p1=p1_metrics['player_name'], m1=m1, p2=p2_metrics['player_name'], m2=m2))
        return insights[:1]

    if p1_metrics['role'] != p2_metrics['role']:
        insights.append(t["comp_role_diff"].format(p1=p1_metrics['player_name'], r1=p1_metrics['role'], p2=p2_metrics['player_name'], r2=p2_metrics['role']))

    diff = p1_metrics['impact_score'] - p2_metrics['impact_score']
    if abs(diff) > 5:
        winner = p1_metrics['player_name'] if diff > 0 else p2_metrics['player_name']
        insights.append(t["comp_impact_gap"].format(winner=winner, diff=abs(round(diff, 1))))

    return insights[:5]

def generate_post_match_review(events_df, sector_df, team_name, opp_team, lang="EN", translations=None):
    if translations is None: return {"positives":[], "weaknesses":[], "takeaways":[]}
    t = translations[lang]
    
    positives = [f"Controlled play for large periods of the match."]
    weaknesses = [f"Defensive lapses in transition."]
    takeaways = [f"Focus on final third efficiency in next training session."]
    
    return {"positives": positives, "weaknesses": weaknesses, "takeaways": takeaways}
