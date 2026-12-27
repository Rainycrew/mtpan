"""站点设置：学期开始时间等。

* GET  /api/settings   读取（公开：前台要知道当前第几周）
* PUT  /api/settings   修改（写操作；前台端口被只读守卫拦下，只有管理端口能生效）

后台专用的 /api/admin/* 在 admin_api.py 里，只在管理端口注册。
"""

from datetime import timedelta

from flask import Blueprint, current_app

from db import execute, query_all, query_one
from timetable import parity_of_week, parse_semester_start, week_of
from .common import ApiError, as_text, body, ok

bp = Blueprint("settings", __name__)

DEFAULTS = {
    "semester_start": "",
    "student_name": "",
}


def get_setting(key, default=None):
    row = query_one("SELECT value FROM settings WHERE key = ?", (key,))
    if row is None or row["value"] is None:
        return DEFAULTS.get(key, default)
    return row["value"]


def set_setting(key, value):
    execute(
        """
        INSERT INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
        """,
        (key, value),
    )


def semester_start():
    """优先取设置表，其次取环境变量。"""
    value = get_setting("semester_start") or current_app.config.get("SEMESTER_START") or ""
    return str(value).strip()


def week_context(moment=None):
    start = semester_start()
    week = week_of(start, moment)
    return {
        "semester_start": start or None,
        "current_week": week,
        "current_week_parity": parity_of_week(week) if week else None,
        "total_weeks": int(current_app.config.get("SEMESTER_WEEKS", 20)),
        "configured": bool(start),
    }


@bp.get("/settings")
def read_settings():
    return ok(
        {
            "semester_start": semester_start() or None,
            "student_name": get_setting("student_name") or "",
            **week_context(),
        },
        items=[dict(row) for row in query_all("SELECT key, value FROM settings ORDER BY key")],
    )


@bp.put("/settings")
def update_settings():
    payload = body()
    changed = {}

    if "semester_start" in payload:
        raw = as_text(payload.get("semester_start"), "学期开始日期", max_length=10)
        if raw:
            start = parse_semester_start(raw)
            if start is None:
                raise ApiError("学期开始日期需要是 YYYY-MM-DD 格式", code="invalid_date")
            # 统一存成该周的周一
            monday = start - timedelta(days=start.weekday())
            set_setting("semester_start", monday.isoformat())
            changed["semester_start"] = monday.isoformat()
        else:
            set_setting("semester_start", "")
            changed["semester_start"] = ""

    if "student_name" in payload:
        name = as_text(payload.get("student_name"), "姓名", max_length=40) or ""
        set_setting("student_name", name)
        changed["student_name"] = name

    if not changed:
        raise ApiError("没有需要更新的设置项", code="empty_body")

    return ok({"changed": changed, **week_context()})
