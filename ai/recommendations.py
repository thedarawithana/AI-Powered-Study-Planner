"""Rule-based AI study recommendation engine.

Scores incomplete tasks and study progress using:
- Task deadlines (overdue, due today, tomorrow, upcoming)
- Task priority (High, Medium, Low)
- Previous study hours logged per subject
- Remaining hours on active study goals
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

PRIORITY_WEIGHTS = {
    "High": 30,
    "Medium": 15,
    "Low": 5,
}


def _parse_date(iso_date: str) -> Optional[date]:
    try:
        return datetime.strptime(iso_date, "%Y-%m-%d").date()
    except ValueError:
        return None


def _hours_by_subject(sessions: List[Dict[str, Any]]) -> Dict[int, float]:
    totals: Dict[int, float] = {}
    for s in sessions:
        sid = s["subject_id"]
        actual = s.get("actual_duration")
        minutes = int(actual) if actual is not None else int(s["duration"])
        totals[sid] = totals.get(sid, 0.0) + (minutes / 60.0)
    return totals


def _deadline_score_and_label(days_left: Optional[int]) -> tuple:
    if days_left is None:
        return 10, "Invalid/unspecified deadline"
    if days_left < 0:
        return 100 + min(abs(days_left) * 5, 50), f"Overdue by {abs(days_left)} day(s)"
    if days_left == 0:
        return 90, "Due today"
    if days_left == 1:
        return 75, "Due tomorrow"
    if days_left <= 3:
        return 55, f"Due in {days_left} days"
    if days_left <= 7:
        return 35, f"Due in {days_left} days"
    return max(5, 25 - min(days_left, 20)), f"Due in {days_left} days"


def generate_recommendations(
    tasks: List[Dict[str, Any]],
    sessions: List[Dict[str, Any]],
    goals: Optional[List[Dict[str, Any]]] = None,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Generate personalized study recommendations from current planner data."""
    ref_date = today or date.today()
    goals = goals or []
    subject_hours = _hours_by_subject(sessions)

    pending = [t for t in tasks if t["status"] == "Pending"]
    if not pending:
        active_goals = [
            g for g in goals if float(g["target_hours"]) > float(g["completed_hours"])
        ]
        if active_goals:
            top_goal = max(
                active_goals,
                key=lambda g: float(g["target_hours"]) - float(g["completed_hours"]),
            )
            rem = round(float(top_goal["target_hours"]) - float(top_goal["completed_hours"]), 1)
            return {
                "summary": (
                    f"All tasks are completed! Focus on your '{top_goal['goal_name']}' goal "
                    f"({rem} hrs remaining)."
                ),
                "prioritized_tasks": [],
                "tips": [
                    f"Continue working toward '{top_goal['goal_name']}' — {rem} hrs left to reach your target."
                ],
            }
        return {
            "summary": "Great job! You have no pending tasks right now.",
            "prioritized_tasks": [],
            "tips": ["Add upcoming assignments or schedule a review session to stay ahead."],
        }

    scored_tasks: List[Dict[str, Any]] = []
    for task in pending:
        due = _parse_date(task["due_date"])
        days_left = (due - ref_date).days if due is not None else None
        d_score, d_label = _deadline_score_and_label(days_left)
        p_score = PRIORITY_WEIGHTS.get(task["priority"], 10)
        logged_hrs = round(subject_hours.get(task["subject_id"], 0.0), 1)

        # Boost score slightly when little or no study time has been logged for that subject.
        progress_boost = 10 if logged_hrs < 1.0 else (5 if logged_hrs < 3.0 else 0)
        total_score = d_score + p_score + progress_boost

        reasons = [d_label, f"{task['priority']} priority"]
        if progress_boost > 0:
            reasons.append(f"only {logged_hrs} hrs logged for {task['subject_name']}")

        scored_tasks.append(
            {
                "task_id": task["task_id"],
                "task_name": task["task_name"],
                "subject_name": task["subject_name"],
                "due_date": task["due_date"],
                "priority": task["priority"],
                "days_left": days_left,
                "score": total_score,
                "reason": " · ".join(reasons),
            }
        )

    scored_tasks.sort(key=lambda item: (-item["score"], item["due_date"]))

    top = scored_tasks[0]
    if top["days_left"] is not None and top["days_left"] < 0:
        lead_msg = (
            f"'{top['task_name']}' ({top['subject_name']}) is overdue by "
            f"{abs(top['days_left'])} day(s). Prioritise finishing it first today."
        )
    elif top["days_left"] == 0:
        lead_msg = (
            f"'{top['task_name']}' ({top['subject_name']}) is due today. "
            f"Make it your top priority."
        )
    elif top["days_left"] == 1:
        lead_msg = (
            f"'{top['task_name']}' ({top['subject_name']}) has the closest deadline (tomorrow). "
            f"Prioritise completing it today."
        )
    else:
        lead_msg = (
            f"'{top['task_name']}' ({top['subject_name']}) has the highest urgency "
            f"({top['reason']}). Focus on it next."
        )

    if len(scored_tasks) > 1:
        second = scored_tasks[1]
        lead_msg += (
            f" Spend some additional time on '{second['task_name']}' "
            f"({second['subject_name']}) if possible."
        )

    tips: List[str] = []
    overdue_count = sum(
        1 for item in scored_tasks if item["days_left"] is not None and item["days_left"] < 0
    )
    if overdue_count:
        tips.append(f"Clear {overdue_count} overdue task(s) before starting lower-priority work.")

    high_pri = [item for item in scored_tasks if item["priority"] == "High"]
    if high_pri:
        tips.append(
            f"You have {len(high_pri)} High-priority pending task(s); tackle '{high_pri[0]['task_name']}' during your peak focus hours."
        )

    unstudied = [
        item["subject_name"]
        for item in scored_tasks
        if subject_hours.get(
            next(
                t["subject_id"] for t in pending if t["task_id"] == item["task_id"]
            ),
            0.0,
        )
        == 0.0
    ]
    if unstudied:
        unique_unstudied = list(dict.fromkeys(unstudied))
        tips.append(
            f"No study sessions logged yet for: {', '.join(unique_unstudied[:3])}. Schedule a short block soon."
        )

    for goal in goals:
        rem = round(float(goal["target_hours"]) - float(goal["completed_hours"]), 1)
        if rem > 0:
            tips.append(
                f"Goal '{goal['goal_name']}': {rem} hrs remaining to reach {goal['target_hours']} hrs."
            )
            break

    return {
        "summary": lead_msg,
        "prioritized_tasks": scored_tasks[:5],
        "tips": tips,
    }
