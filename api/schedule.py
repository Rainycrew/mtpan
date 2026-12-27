"""课表：/api/schedule

数据模型里一门课可以是「连堂」（period_span，比如第 1-2 节连上），并且带周次信息
（week_from / week_to / week_parity = all|odd|even），前台按当前教学周过滤后展示。
"""

from flask import Blueprint, current_app, request

from db import affected, execute, query_all, query_one
from timetable import WEEKDAY_LABELS, now_context, parity_of_week, periods_payload, week_active
from .common import ApiError, as_choice, as_int, as_text, body, like_pattern, not_found, ok, text_or_existing
from .settings_api import week_context

bp = Blueprint("schedule", __name__)

MAX_PERIOD = 12
MAX_SPAN = 4
PARITIES = ("all", "odd", "even")
PARITY_LABELS = {"all": "每周", "odd": "单周", "even": "双周"}


def week_label(week_from, week_to, parity):
    text = "%d-%d 周" % (int(week_from or 1), int(week_to or 18))
    label = PARITY_LABELS.get((parity or "all").lower(), "每周")
    return text if label == "每周" else "%s · %s" % (text, label)


def serialize(row, periods=None):
    periods = periods or {item["period"]: item for item in periods_payload()}
    span = int(row["period_span"] or 1)
    first = periods.get(row["period"]) or {}
    last = periods.get(int(row["period"] or 1) + span - 1) or first
    week_day = row["week_day"]
    return {
        "id": row["id"],
        "week_day": week_day,
        "weekday_label": WEEKDAY_LABELS[week_day - 1] if week_day and 1 <= week_day <= 7 else None,
        "period": row["period"],
        "period_span": span,
        "end_period": int(row["period"] or 1) + span - 1,
        "course": row["course"],
        "room": row["room"],
        "teacher": row["teacher"],
        "note": row["note"],
        "week_from": row["week_from"],
        "week_to": row["week_to"],
        "week_parity": row["week_parity"] or "all",
        "week_label": week_label(row["week_from"], row["week_to"], row["week_parity"]),
        "start": first.get("start"),
        "end": last.get("end"),
    }


def serialize_all(rows):
    periods = {item["period"]: item for item in periods_payload()}
    return [serialize(row, periods) for row in rows]


def _fetch(course_id):
    row = query_one("SELECT * FROM schedule WHERE id = ?", (course_id,))
    if row is None:
        not_found("课程")
    return row


def _intervals_overlap(period_a, span_a, period_b, span_b):
    start_a, end_a = int(period_a), int(period_a) + int(span_a) - 1
    start_b, end_b = int(period_b), int(period_b) + int(span_b) - 1
    return start_a <= end_b and start_b <= end_a


def _weeks_overlap(row_a, row_b):
    if max(int(row_a["week_from"] or 1), int(row_b["week_from"] or 1)) > min(
        int(row_a["week_to"] or 18), int(row_b["week_to"] or 18)
    ):
        return False
    parity_a = (row_a["week_parity"] or "all").lower()
    parity_b = (row_b["week_parity"] or "all").lower()
    if parity_a == "all" or parity_b == "all" or parity_a == parity_b:
        return True
    return False


def _guard_conflict(candidate, exclude_id=None):
    """同一时间格（考虑连堂与周次/单双周）不能有两门课。"""
    rows = query_all("SELECT * FROM schedule WHERE week_day = ?", (candidate["week_day"],))
    for row in rows:
        if exclude_id is not None and row["id"] == exclude_id:
            continue
        if not _intervals_overlap(
            candidate["period"], candidate["period_span"], row["period"], row["period_span"] or 1
        ):
            continue
        if not _weeks_overlap(candidate, row):
            continue
        raise ApiError(
            "%s 第 %d 节已经有《%s》（%s），周次重叠，请先调整或删除原课程"
            % (
                WEEKDAY_LABELS[candidate["week_day"] - 1],
                candidate["period"],
                row["course"],
                week_label(row["week_from"], row["week_to"], row["week_parity"]),
            ),
            status=409,
            code="slot_taken",
        )


def _payload_from_request(payload, row=None):
    """把请求体整理成一门课的字段（PUT 时以原记录兜底）。"""
    base = row or {}
    week_day = as_int(
        payload.get("week_day"), "week_day", minimum=1, maximum=7, default=base.get("week_day"), required=row is None
    )
    period = as_int(
        payload.get("period"), "period", minimum=1, maximum=MAX_PERIOD, default=base.get("period"), required=row is None
    )
    span = as_int(payload.get("period_span"), "period_span", minimum=1, maximum=MAX_SPAN, default=base.get("period_span") or 1)
    if period + span - 1 > MAX_PERIOD:
        raise ApiError("第 %d 节加连堂会超出一整天 %d 节的范围" % (period, MAX_PERIOD), code="out_of_range")

    course = text_or_existing(payload, "course", "课程名", 80, current=base.get("course"), required=True)
    room = text_or_existing(payload, "room", "教室", 80, current=base.get("room"))
    teacher = text_or_existing(payload, "teacher", "老师", 60, current=base.get("teacher"))
    note = text_or_existing(payload, "note", "备注", 200, current=base.get("note"))
    week_from = as_int(payload.get("week_from"), "week_from", minimum=1, maximum=30, default=base.get("week_from") or 1)
    week_to = as_int(payload.get("week_to"), "week_to", minimum=1, maximum=30, default=base.get("week_to") or 18)
    if week_to < week_from:
        raise ApiError("结束周不能早于开始周", code="out_of_range")
    parity = as_choice(
        payload.get("week_parity"), "week_parity", PARITIES, default=(base.get("week_parity") or "all")
    )

    return {
        "week_day": week_day,
        "period": period,
        "period_span": span,
        "course": course,
        "room": room,
        "teacher": teacher,
        "note": note,
        "week_from": week_from,
        "week_to": week_to,
        "week_parity": parity,
    }


def _meta(items):
    context = now_context()
    total_weeks = int(current_app.config.get("SEMESTER_WEEKS", 20))
    weeks_info = week_context(context["now"])
    current = weeks_info.get("current_week")
    weeks = []
    for week in range(1, total_weeks + 1):
        active = [item for item in items if week_active(week, item["week_from"], item["week_to"], item["week_parity"])]
        weeks.append(
            {
                "week": week,
                "parity": parity_of_week(week),
                "count": len(active),
                "is_current": week == current,
            }
        )
    return {
        "periods": periods_payload(),
        "weekdays": [{"value": index + 1, "label": label} for index, label in enumerate(WEEKDAY_LABELS)],
        "today_weekday": context["weekday"],
        "current_period": context["current_period"],
        "now": context["hhmm"],
        "today": context["now"].date().isoformat(),
        "total": len(items),
        "weeks": weeks,
        **weeks_info,
    }


@bp.get("/schedule")
def list_schedule():
    where = []
    params = []

    week_day = request.args.get("week_day")
    if week_day not in (None, "", "all"):
        day = as_int(week_day, "week_day", minimum=1, maximum=7, required=True)
        where.append("week_day = ?")
        params.append(day)

    keyword = request.args.get("q")
    if keyword and keyword.strip():
        where.append("(course LIKE ? ESCAPE '~' OR IFNULL(room, '') LIKE ? ESCAPE '~' OR IFNULL(teacher, '') LIKE ? ESCAPE '~')")
        like = like_pattern(keyword)
        params.extend([like, like, like])

    sql = "SELECT * FROM schedule"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY week_day ASC, period ASC"

    rows = query_all(sql, tuple(params))
    items = serialize_all(rows)

    week_raw = request.args.get("week")
    selected_week = None
    if week_raw not in (None, "", "all"):
        selected_week = as_int(week_raw, "week", minimum=1, maximum=30, required=True)
        items = [item for item in items if week_active(selected_week, item["week_from"], item["week_to"], item["week_parity"])]

    # 只把节次信息补进 meta；items 里已经带了 start/end
    meta = _meta(serialize_all(rows))
    meta["selected_week"] = selected_week
    return ok(items, **meta)


@bp.post("/schedule")
def create_course():
    candidate = _payload_from_request(body())
    _guard_conflict(candidate)
    new_id = execute(
        """
        INSERT INTO schedule (week_day, period, period_span, course, room, teacher, week_from, week_to, week_parity, note)
        VALUES (:week_day, :period, :period_span, :course, :room, :teacher, :week_from, :week_to, :week_parity, :note)
        """,
        candidate,
    )
    return ok(serialize(_fetch(new_id)), status=201)


@bp.put("/schedule/<int:course_id>")
def update_course(course_id):
    row = _fetch(course_id)
    candidate = _payload_from_request(body(), row)
    _guard_conflict(candidate, exclude_id=course_id)
    execute(
        """
        UPDATE schedule
        SET week_day = :week_day, period = :period, period_span = :period_span, course = :course,
            room = :room, teacher = :teacher, week_from = :week_from, week_to = :week_to,
            week_parity = :week_parity, note = :note
        WHERE id = :id
        """,
        dict(candidate, id=course_id),
    )
    return ok(serialize(_fetch(course_id)))


@bp.delete("/schedule/<int:course_id>")
def delete_course(course_id):
    _fetch(course_id)
    affected("DELETE FROM schedule WHERE id = ?", (course_id,))
    return ok({"id": course_id, "deleted": True})


@bp.get("/schedule/<int:course_id>")
def get_course(course_id):
    return ok(serialize(_fetch(course_id)))
