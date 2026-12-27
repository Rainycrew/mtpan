"""考试节点：/api/exams

数据库里的 status 只存 upcoming / ongoing / finished（人工标记），
接口额外计算 days_left 与 state（expired / today / upcoming / finished）供前端置灰或强调。
"""

from datetime import date, datetime

from flask import Blueprint, request

from db import affected, execute, query_all, query_one
from .common import (
    ApiError,
    EXAM_STATUSES,
    as_choice,
    as_date,
    as_int,
    as_text,
    body,
    like_pattern,
    not_found,
    ok,
    search_keyword,
    text_or_existing,
)

bp = Blueprint("exams", __name__)


def parse_exam_date(value):
    """返回 (date, has_time)。"""
    text = str(value or "").strip()
    if "T" in text:
        try:
            return datetime.fromisoformat(text).date(), True
        except ValueError:
            pass
    try:
        return date.fromisoformat(text[:10]), False
    except ValueError:
        return None, False


def serialize(row, today=None):
    today = today or date.today()
    exam_date, has_time = parse_exam_date(row["date"])
    if exam_date is None:
        days_left = None
        state = "upcoming"
    else:
        days_left = (exam_date - today).days
        if (row["status"] or "upcoming") == "finished":
            state = "finished"
        elif days_left < 0:
            state = "expired"
        elif days_left == 0:
            state = "today"
        else:
            state = "upcoming"

    return {
        "id": row["id"],
        "name": row["name"],
        "date": row["date"],
        "date_display": exam_date.strftime("%Y-%m-%d") if exam_date else row["date"],
        "has_time": has_time,
        "time_display": row["date"][11:16] if has_time and len(row["date"]) >= 16 else None,
        "status": row["status"] or "upcoming",
        "note": row["note"],
        "days_left": days_left,
        "state": state,
    }


def upcoming_rows(limit=None):
    """未过期考试，按日期从近到远。"""
    sql = "SELECT * FROM exams ORDER BY date ASC, id ASC"
    rows = query_all(sql)
    today = date.today()
    items = [serialize(row, today) for row in rows]
    items = [item for item in items if item["state"] not in ("expired", "finished")]
    return items[:limit] if limit else items


@bp.get("/exams")
def list_exams():
    where = []
    params = []

    status = request.args.get("status")
    if status and status != "all":
        where.append("status = ?")
        params.append(as_choice(status, "status", EXAM_STATUSES))

    keyword = search_keyword()
    if keyword:
        where.append("(name LIKE ? ESCAPE '~' OR IFNULL(note, '') LIKE ? ESCAPE '~')")
        like = like_pattern(keyword)
        params.extend([like, like])

    scope = request.args.get("scope")
    sql = "SELECT * FROM exams"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY date ASC, id ASC"

    today = date.today()
    items = [serialize(row, today) for row in query_all(sql, tuple(params))]

    if scope == "upcoming":
        items = [item for item in items if item["state"] not in ("expired", "finished")]
    elif scope == "past":
        items = [item for item in items if item["state"] in ("expired", "finished")]

    return ok(
        items,
        total=len(items),
        upcoming_count=len([i for i in items if i["state"] in ("upcoming", "today")]),
        expired_count=len([i for i in items if i["state"] == "expired"]),
        today=today.isoformat(),
    )


def _fetch(exam_id):
    row = query_one("SELECT * FROM exams WHERE id = ?", (exam_id,))
    if row is None:
        not_found("考试")
    return row


@bp.post("/exams")
def create_exam():
    payload = body()
    name = as_text(payload.get("name"), "考试名称", max_length=120, required=True)
    exam_date = as_date(payload.get("date"), "考试日期", required=True)
    status = as_choice(payload.get("status"), "status", EXAM_STATUSES, default="upcoming")
    note = as_text(payload.get("note"), "备注", max_length=500)

    new_id = execute(
        "INSERT INTO exams (name, date, status, note) VALUES (?, ?, ?, ?)",
        (name, exam_date, status, note),
    )
    return ok(serialize(_fetch(new_id)), status=201)


@bp.put("/exams/<int:exam_id>")
def update_exam(exam_id):
    row = _fetch(exam_id)
    payload = body()

    name = text_or_existing(payload, "name", "考试名称", 120, current=row["name"], required=True)
    # 日期是必填的：请求体里带了就重新校验，没带就保持原值
    if "date" in payload:
        exam_date = as_date(payload.get("date"), "考试日期", required=True)
    else:
        exam_date = row["date"]
    status = as_choice(payload.get("status"), "status", EXAM_STATUSES, default=row["status"] or "upcoming")
    note = text_or_existing(payload, "note", "备注", 500, current=row["note"])

    execute(
        "UPDATE exams SET name = ?, date = ?, status = ?, note = ? WHERE id = ?",
        (name, exam_date, status, note, exam_id),
    )
    return ok(serialize(_fetch(exam_id)))


@bp.delete("/exams/<int:exam_id>")
def delete_exam(exam_id):
    _fetch(exam_id)
    affected("DELETE FROM exams WHERE id = ?", (exam_id,))
    return ok({"id": exam_id, "deleted": True})
