import re
import html

import numpy as np

from src.metrics import _progressive_mask


def format_insight(text):
    escaped_text = html.escape(text)
    return re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', escaped_text)


def _fmt(value, digits=2):
    try:
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return "N/A"
        return f"{value:.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def generate_coaching_insights(team_home, home_metrics, team_away, away_metrics, field_tilt_home,
                               ppda_home, ppda_away, home_prog_passes, away_prog_passes,
                               player_impact_df, lang="EN", translations=None):
    """Ranked, deduplicated team-level insights, most-important-first."""
    if translations is None:
        return []
    t = translations[lang]
    insights = []

    h_xg = home_metrics.get('total_xg', 0.0)
    a_xg = away_metrics.get('total_xg', 0.0)
    h_goals = home_metrics.get('total_goals', 0)
    a_goals = away_metrics.get('total_goals', 0)

    if h_xg > a_xg * 2.0 and h_xg > 0.5:
        insights.append(t["insight_quality_home"].format(team=team_home, opp=team_away))
    elif a_xg > h_xg * 2.0 and a_xg > 0.5:
        insights.append(t["insight_quality_home"].format(team=team_away, opp=team_home))

    for team, goals, xg in [(team_home, h_goals, h_xg), (team_away, a_goals, a_xg)]:
        if xg >= 0.5:
            diff = goals - xg
            if diff >= 1.0:
                insights.append(t["insight_clinical"].format(
                    team=team, goals=goals, xg=_fmt(xg), diff=_fmt(diff, 1)))
            elif diff <= -1.5:
                insights.append(t["insight_wasteful"].format(
                    team=team, goals=goals, xg=_fmt(xg), diff=_fmt(abs(diff), 1)))

    for team, m in [(team_home, home_metrics), (team_away, away_metrics)]:
        shots = m.get('total_shots', 0)
        xg = m.get('total_xg', 0.0)
        if shots >= 12 and xg < shots * 0.06:
            insights.append(t["insight_volume_no_quality"].format(
                team=team, shots=shots, xg=_fmt(xg)))
        elif 0 < shots <= 6 and xg >= 1.0:
            insights.append(t["insight_shot_quality"].format(
                team=team, xg=_fmt(xg), shots=shots))

    h_acc = home_metrics.get('pass_accuracy', 0.0)
    a_acc = away_metrics.get('pass_accuracy', 0.0)
    if h_acc - a_acc >= 8:
        insights.append(t["insight_accuracy_gap"].format(
            team=team_home, acc=_fmt(h_acc, 1), opp_acc=_fmt(a_acc, 1)))
    elif a_acc - h_acc >= 8:
        insights.append(t["insight_accuracy_gap"].format(
            team=team_away, acc=_fmt(a_acc, 1), opp_acc=_fmt(h_acc, 1)))

    if field_tilt_home > 0.65:
        territory_label = "dominant"
        insights.append(t["insight_tilt_home"].format(team=team_home, opp=team_away))
    elif field_tilt_home < 0.35:
        territory_label = "pinned"
        insights.append(t["insight_tilt_away"].format(team=team_away, opp=team_home))
    else:
        territory_label = "balanced"
        insights.append(t["insight_balanced_match"])

    # NaN PPDA safely fails the comparisons below (undefined pressing).
    def press_insight(team, ppda, label):
        if not np.isnan(ppda) and ppda < 10:
            if label == "dominant":
                return t["insight_squeeze"].format(team=team, ppda=_fmt(ppda, 1))
            if label == "pinned":
                return t["insight_emergency_def"].format(team=team)
            return t["insight_press"].format(team=team)
        if not np.isnan(ppda) and ppda > 22 and label == "pinned":
            return t["insight_deep_block"].format(team=team, ppda=_fmt(ppda, 1))
        return None

    home_press = press_insight(team_home, ppda_home, territory_label)
    if home_press:
        insights.append(home_press)
    if (not np.isnan(ppda_home) and not np.isnan(ppda_away)
            and ppda_home < 10 and ppda_away < 10):
        insights.append(t["insight_press_battle"])

    if home_prog_passes > away_prog_passes + 15:
        insights.append(t["insight_prog"].format(team=team_home))
    elif away_prog_passes > home_prog_passes + 15:
        insights.append(t["insight_prog"].format(team=team_away))

    if player_impact_df is not None and not player_impact_df.empty:
        top = player_impact_df.iloc[0]
        try:
            top_team, top_player = top.name
            if top['xG'] >= 0.5:
                insights.append(t["insight_target_man"].format(player=top_player, team=top_team))
        except (ValueError, KeyError, TypeError):
            pass

    seen = set()
    unique = []
    for ins in insights:
        if ins not in seen:
            seen.add(ins)
            unique.append(ins)
    return unique[:6]


def generate_player_insights(player_metrics, lang="EN", translations=None):
    if translations is None or not player_metrics:
        return []
    t = translations[lang]
    insights = []

    p_name = player_metrics.get("player_name")
    role = player_metrics.get("role", "Other")
    p90 = player_metrics.get("p90", {})
    metrics = player_metrics.get("metrics", {})

    if player_metrics.get("impact_score", 0) > 15:
        insights.append(t["insight_player_high_impact"].format(
            player=p_name, score=player_metrics["impact_score"]))

    goals = metrics.get("Goals", 0)
    xg = metrics.get("xG", 0.0)
    if goals >= 1 and goals - xg >= 0.5:
        insights.append(t["insight_player_efficient"].format(
            player=p_name, goals=goals, xg=_fmt(xg)))

    if role == 'CB' and metrics.get("Progressive Passes", 0) >= 5:
        insights.append(t["insight_player_ball_playing_cb"].format(
            player=p_name, prog=metrics.get("Progressive Passes")))
    elif role == 'MID' and metrics.get("Pass Completion %", 0) > 90:
        insights.append(t["insight_player_tempo"].format(player=p_name))
    elif (role in ('FWD', 'AM/W')) and p90.get("xG", 0) >= 0.4:
        insights.append(t["insight_player_threat"].format(player=p_name, xg=p90.get("xG")))

    def_actions = (metrics.get("Tackles", 0) + metrics.get("Interceptions", 0)
                   + metrics.get("Recoveries", 0))
    if def_actions >= 10:
        insights.append(t["insight_player_defensive_anchor"].format(
            player=p_name, actions=def_actions))

    if metrics.get("Key Passes", 0) >= 3:
        insights.append(t["insight_player_creator"].format(
            player=p_name, key=metrics.get("Key Passes")))

    if metrics.get("Progressive Passes", 0) >= 8:
        insights.append(t["insight_player_progressor"].format(
            player=p_name, prog=metrics.get("Progressive Passes")))

    if metrics.get("Penalty Box Touches", 0) >= 6:
        insights.append(t["insight_player_box_presence"].format(
            player=p_name, box=metrics.get("Penalty Box Touches")))

    seen = set()
    unique = []
    for ins in insights:
        if ins not in seen:
            seen.add(ins)
            unique.append(ins)
    return unique[:5]


def generate_player_comparison_insights(p1_metrics, p2_metrics, lang="EN", translations=None):
    if translations is None or not p1_metrics or not p2_metrics:
        return []
    t = translations[lang]
    insights = []

    p1_name, p2_name = p1_metrics['player_name'], p2_metrics['player_name']
    m1, m2 = p1_metrics['minutes_played'], p2_metrics['minutes_played']

    if abs(m1 - m2) > 15:
        insights.append(t["comp_playtime_gap"].format(p1=p1_name, m1=m1, p2=p2_name, m2=m2))

    if p1_metrics['role'] != p2_metrics['role']:
        insights.append(t["comp_role_diff"].format(
            p1=p1_name, r1=p1_metrics['role'], p2=p2_name, r2=p2_metrics['role']))
    else:
        insights.append(f"Matching roles: Both players acting as **{p1_metrics['role']}**.")

    metrics_to_compare = [
        ("xG", "Goal threat"),
        ("Key Passes", "Creativity"),
        ("Progressive Passes", "Ball progression"),
        ("Tackles", "Defensive activity"),
        ("Interceptions", "Ball-winning"),
        ("Penalty Box Touches", "Box presence"),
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
    if translations is None:
        return []
    t = translations[lang]
    insights = []

    team_data = sector_df[sector_df['team'] == team_name]
    if team_data.empty:
        return []

    top_sector = team_data.loc[team_data['sector_score'].idxmax()]
    insights.append(
        f"Highest control in **Zone {int(top_sector['sector_x'])}-{int(top_sector['sector_y'])}** "
        f"(Score: {top_sector['sector_score']}).")

    high_turnover = team_data.loc[team_data['turnovers'].idxmax()]
    if high_turnover['turnovers'] > 5:
        insights.append(
            f"⚠️ High turnover risk in **Zone {int(high_turnover['sector_x'])}-"
            f"{int(high_turnover['sector_y'])}** ({int(high_turnover['turnovers'])} losses).")

    y_max = int(sector_df['sector_y'].max())
    central_band = {(y_max // 2) + 1}
    wide_score = team_data[~team_data['sector_y'].isin(central_band)]['sector_score'].sum()
    central_score = team_data[team_data['sector_y'].isin(central_band)]['sector_score'].sum()
    if central_score > wide_score * 1.3 and central_score > 1:
        insights.append(t["insight_sector_central"].format(team=team_name))
    elif wide_score > central_score * 2.0 and wide_score > 1:
        low_y = team_data[team_data['sector_y'] <= y_max // 2]['sector_score'].sum()
        high_y = team_data[team_data['sector_y'] > (y_max + 1) // 2]['sector_score'].sum()
        side = "left" if low_y >= high_y else "right"
        insights.append(t["insight_sector_wing"].format(team=team_name, side=side))

    return insights[:4]


def generate_post_match_review(events_df, sector_df, team_name, opp_team, lang="EN", translations=None):
    if translations is None:
        return {"positives": [], "weaknesses": [], "takeaways": []}
    t = translations[lang]

    team_events = events_df[events_df['team'] == team_name]
    opp_events = events_df[events_df['team'] == opp_team]

    positives = []
    weaknesses = []

    team_shots = team_events[team_events['type'] == 'Shot']
    opp_shots = opp_events[opp_events['type'] == 'Shot']

    xg_team = team_shots['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in team_shots.columns else 0.0
    xg_opp = opp_shots['shot_statsbomb_xg'].sum() if 'shot_statsbomb_xg' in opp_shots.columns else 0.0
    if xg_team > xg_opp + 0.5:
        positives.append(f"Superior chance creation with {xg_team:.2f} total xG.")
    elif xg_team < xg_opp - 0.5:
        weaknesses.append(f"Conceded high-value scoring opportunities ({xg_opp:.2f} xG).")

    goals = int((team_shots['shot_outcome'] == 'Goal').sum()) if not team_shots.empty else 0
    if xg_team >= 0.5:
        if goals - xg_team >= 0.75:
            positives.append(t["review_clinical_finishing"])
        elif goals - xg_team <= -1.0:
            weaknesses.append(t["review_wasteful_finishing"])

    f3_team = len(team_events[(team_events['type'] == 'Pass') & (team_events['x'] >= 80) & (team_events['pass_outcome'].isna())])
    f3_opp = len(opp_events[(opp_events['type'] == 'Pass') & (opp_events['x'] >= 80) & (opp_events['pass_outcome'].isna())])
    if f3_team > f3_opp * 1.3:
        positives.append("Excellent sustained pressure in the opponent's final third.")
    elif f3_opp > f3_team * 1.3:
        weaknesses.append("Unable to disrupt opponent's final third entries.")

    def_high = len(team_events[(team_events['type'].isin(['Interception', 'Ball Recovery', 'Duel'])) & (team_events['x'] > 60)])
    if def_high > 15:
        positives.append(t["review_pressing_intensity"])
    elif def_high < 5:
        weaknesses.append(t["review_passive_pressing"])

    team_passes = team_events[(team_events['type'] == 'Pass') & (team_events['pass_outcome'].isna())]
    prog_passes = int(_progressive_mask(team_passes).sum()) if not team_passes.empty else 0
    if prog_passes > 30:
        positives.append("Strong verticality and progressive ball movement.")
    elif prog_passes < 15:
        weaknesses.append("Lacked verticality, favoring low-risk lateral circulation.")

    team_sectors = sector_df[sector_df['team'] == team_name]
    if not team_sectors.empty:
        critical_gaps = len(team_sectors[team_sectors['sector_score'] < -2.0])
        if critical_gaps >= 3:
            weaknesses.append(f"Significant structural holes in {critical_gaps} pitch sectors.")
        elif team_sectors['sector_score'].mean() > 2.0:
            positives.append("Solid structural control across most pitch areas.")

    if 'shot_type' in team_shots.columns:
        set_piece_shots = len(team_shots[team_shots['shot_type'].isin(['Free Kick', 'Corner'])])
        if set_piece_shots >= 3:
            positives.append(f"High threat from dead-ball situations ({set_piece_shots} shots).")

    if len(positives) < 2:
        positives.append("Maintained tactical organization for long periods.")
    if len(weaknesses) < 2:
        weaknesses.append("Prone to counter-attacks during high possession phases.")

    takeaways = [
        "Strengthen defensive transitions to mitigate turnover risks.",
        "Utilize high-control zones for systematic build-up.",
        "Optimize final third patterns to improve xG conversion.",
    ]

    return {"positives": positives[:5], "weaknesses": weaknesses[:5], "takeaways": takeaways}
