"""GET /api/dashboard —— 首页仪表盘聚合数据（按当前教学周过滤课表）。"""

from datetime import date

from flask import Blueprint, current_app

from db import query_all, query_one
from timetable import WEEKDAY_LABELS, now_context, parity_of_week, periods_payload, week_active
from .common import ok
from .exams import serialize as serialize_exam
from .notifications import serialize as serialize_notification
from .papers import serialize as serialize_paper
from .papers import stage_statistics
from .projects import serialize as serialize_project
from .projects import statistics as project_statistics
from .schedule import serialize as serialize_course
from .settings_api import week_context
from .status import current_status
from .targets import serialize as serialize_target
from .targets import statistics as target_statistics
from .todos import serialize as serialize_todo

bp = Blueprint("dashboard", __name__)


def today_schedule():
    context = now_context()
    periods = {item["period"]: item for item in periods_payload()}
    info = week_context(context["now"])
    week = info.get("current_week")

    rows = query_all(
        "SELECT * FROM schedule WHERE week_day = ? ORDER BY period ASC", (context["weekday"],)
    )

    items = []
    current = None
    next_course = None
    skipped = 0
    for row in rows:
        if not week_active(week, row["week_from"], row["week_to"], row["week_parity"]):
            skipped += 1
            continue
        item = serialize_course(row)
        span = int(item["period_span"] or 1)
        first = periods.get(row["period"]) or {}
        last = periods.get(int(row["period"] or 1) + span - 1) or first
        item["start"] = first.get("start")
        item["end"] = last.get("end")
        item["is_past"] = bool(item["end"] and item["end"] < context["hhmm"])
        item["is_current"] = bool(
            context["current_period"]
            and int(row["period"]) <= context["current_period"] <= int(row["period"]) + span - 1
        )
        items.append(item)
        if item["is_current"] and current is None:
            current = item
        elif not item["is_past"] and next_course is None:
            next_course = item

    return {
        "weekday": context["weekday"],
        "weekday_label": context["weekday_label"],
        "now": context["hhmm"],
        "current_period": context["current_period"],
        "periods": list(periods.values()),
        "items": items,
        "current_course": current,
        "next_course": next_course,
        "skipped_this_week": skipped,
        **info,
    }


def week_overview(week):
    """本周一到周日的课程数量与课程名，用于仪表盘上的小周条。"""
    rows = query_all("SELECT * FROM schedule ORDER BY week_day ASC, period ASC")
    days = {}
    for row in rows:
        if not week_active(week, row["week_from"], row["week_to"], row["week_parity"]):
            continue
        days.setdefault(int(row["week_day"]), []).append(
            {"id": row["id"], "course": row["course"], "period": row["period"], "room": row["room"]}
        )
    return [
        {
            "week_day": day,
            "label": WEEKDAY_LABELS[day - 1],
            "short": WEEKDAY_LABELS[day - 1][1:],
            "count": len(days.get(day, [])),
            "courses": days.get(day, []),
        }
        for day in range(1, 8)
    ]


@bp.get("/dashboard")
def dashboard():
    today = date.today()
    context = now_context()
    limit = int(current_app.config.get("DASHBOARD_EXAM_LIMIT", 4))

    schedule_block = today_schedule()
    week = schedule_block.get("current_week")
    schedule_block["week_overview"] = week_overview(week)
    if week:
        schedule_block["week_total"] = sum(item["count"] for item in schedule_block["week_overview"])

    # --- 考试：按时间从近到远，已过期/已完成的过滤掉 ---
    exam_rows = query_all("SELECT * FROM exams ORDER BY date ASC, id ASC")
    exams = [serialize_exam(row, today) for row in exam_rows]
    live_exams = [item for item in exams if item["state"] not in ("expired", "finished")]
    nearest_exam = live_exams[0] if live_exams else None

    # --- 待办 ---
    todo_counts = query_one(
        "SELECT COUNT(*) AS total, SUM(CASE WHEN done = 1 THEN 1 ELSE 0 END) AS done FROM todos"
    )
    total_todos = todo_counts["total"] or 0
    done_todos = todo_counts["done"] or 0
    pending_rows = query_all(
        "SELECT * FROM todos WHERE done = 0 ORDER BY datetime(created_at) DESC, id DESC LIMIT 6"
    )

    # --- 论文 ---
    paper_stats = stage_statistics()
    recent_papers = query_all(
        "SELECT * FROM papers ORDER BY datetime(IFNULL(updated_at, created_at)) DESC, id DESC LIMIT 3"
    )

    # --- 项目 ---
    project_stats = project_statistics()
    project_rows = query_all("SELECT * FROM projects ORDER BY datetime(IFNULL(updated_at, created_at)) DESC, id DESC LIMIT 8")
    projects = [serialize_project(row) for row in project_rows]
    order = {"active": 0, "paused": 1, "done": 2}
    projects.sort(key=lambda item: (order.get(item["status"], 3), -item["progress"]))

    # --- 考研目标 ---
    target_rows = query_all("SELECT * FROM targets ORDER BY id ASC")
    targets = [serialize_target(row) for row in target_rows]
    tier_order = {"reach": 0, "match": 1, "safe": 2}
    targets.sort(key=lambda item: (tier_order.get(item["tier"], 3), item["days_left"] if item["days_left"] is not None else 9999))
    target_stats = target_statistics()

    # --- 通知 ---
    notice_total = query_one("SELECT COUNT(*) AS n FROM notifications")["n"]
    pinned_total = query_one("SELECT COUNT(*) AS n FROM notifications WHERE pinned = 1")["n"]
    recent_notices = query_all(
        "SELECT * FROM notifications ORDER BY pinned DESC, datetime(created_at) DESC, id DESC LIMIT 3"
    )

    week_label = None
    if week:
        week_label = "第 %d 周%s" % (week, "（单周）" if parity_of_week(week) == "odd" else "（双周）")

    data = {
        "generated_at": context["now"].isoformat(),
        "date": {
            "iso": today.isoformat(),
            "weekday": context["weekday"],
            "weekday_label": context["weekday_label"],
            "now": context["hhmm"],
            "is_weekend": context["is_weekend"],
            "week": week,
            "week_label": week_label,
            "week_parity": parity_of_week(week) if week else None,
            "semester_start": schedule_block.get("semester_start"),
        },
        "status": current_status(),
        "schedule": schedule_block,
        "exams": {
            "nearest": nearest_exam,
            "items": live_exams[:limit],
            "live_count": len(live_exams),
            "expired_count": len([item for item in exams if item["state"] == "expired"]),
            "total": len(exams),
        },
        "todos": {
            "items": [serialize_todo(row) for row in pending_rows],
            "pending": total_todos - done_todos,
            "done": done_todos,
            "total": total_todos,
        },
        "papers": {
            "stats": paper_stats,
            "items": [serialize_paper(row) for row in recent_papers],
        },
        "projects": {
            "stats": project_stats,
            "items": projects[:4],
            "total": project_stats["total"],
        },
        "targets": {
            "stats": target_stats,
            "items": targets[:4],
            "total": target_stats["total"],
        },
        "notifications": {
            "items": [serialize_notification(row) for row in recent_notices],
            "total": notice_total,
            "pinned_count": pinned_total,
        },
        "summary": {
            "today_course_count": len(schedule_block["items"]),
            "current_course": (schedule_block["current_course"] or {}).get("course"),
            "next_exam_name": (nearest_exam or {}).get("name"),
            "next_exam_days": (nearest_exam or {}).get("days_left"),
            "pending_todos": total_todos - done_todos,
            "paper_percent": paper_stats["overall_percent"],
            "paper_total": paper_stats["total"],
        },
    }
    return ok(data)
