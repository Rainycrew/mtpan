"""项目板块：/api/projects

展示「现在在做什么、做到哪了」——状态 + 进度百分比 + 起止时间 + 相关链接。
"""

from datetime import date

from flask import Blueprint, request

from db import affected, execute, iso, query_all, query_one
from .common import (
    ApiError,
    as_bool,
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

bp = Blueprint("projects", __name__)

STATUSES = ("active", "paused", "done")
STATUS_LABELS = {"active": "进行中", "paused": "已搁置", "done": "已完成"}
STATUS_ORDER = {"active": 0, "paused": 1, "done": 2}


def days_left(due_date):
    if not due_date:
        return None
    try:
        return (date.fromisoformat(str(due_date)[:10]) - date.today()).days
    except ValueError:
        return None


def serialize(row):
    status = row["status"] or "active"
    return {
        "id": row["id"],
        "name": row["name"],
        "summary": row["summary"],
        "status": status,
        "status_label": STATUS_LABELS.get(status, status),
        "progress": int(row["progress"] or 0),
        "role": row["role"],
        "start_date": row["start_date"],
        "due_date": row["due_date"],
        "days_left": days_left(row["due_date"]),
        "link": row["link"],
        "note": row["note"],
        "is_public": bool(row["is_public"]),
        "created_at": iso(row["created_at"]),
        "updated_at": iso(row["updated_at"]) or iso(row["created_at"]),
    }


def statistics():
    rows = query_all("SELECT status, COUNT(*) AS n, AVG(progress) AS avg FROM projects GROUP BY status")
    by_status = {status: 0 for status in STATUSES}
    total = 0
    weighted = 0
    for row in rows:
        status = row["status"] or "active"
        if status in by_status:
            by_status[status] = row["n"]
        total += row["n"]
        weighted += (row["avg"] or 0) * row["n"]
    return {
        "total": total,
        "by_status": by_status,
        "active": by_status.get("active", 0),
        "done": by_status.get("done", 0),
        "average_progress": int(round(weighted / total)) if total else 0,
    }


def _fetch(project_id):
    row = query_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    if row is None:
        not_found("项目")
    return row


@bp.get("/projects")
def list_projects():
    where = []
    params = []

    status = request.args.get("status")
    if status and status != "all":
        as_choice(status, "status", STATUSES)
        where.append("status = ?")
        params.append(status)

    keyword = search_keyword()
    if keyword:
        where.append("(name LIKE ? ESCAPE '~' OR IFNULL(summary, '') LIKE ? ESCAPE '~' OR IFNULL(note, '') LIKE ? ESCAPE '~' OR IFNULL(role, '') LIKE ? ESCAPE '~')")
        like = like_pattern(keyword)
        params.extend([like, like, like, like])

    sql = "SELECT * FROM projects"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY datetime(IFNULL(updated_at, created_at)) DESC, id DESC"

    rows = query_all(sql, tuple(params))
    items = [serialize(row) for row in rows]
    # 进行中排前面，同组内进度高的在前
    items.sort(key=lambda item: (STATUS_ORDER.get(item["status"], 3), -item["progress"]))
    return ok(items, stats=statistics(), statuses=[{"value": s, "label": STATUS_LABELS[s]} for s in STATUSES])


@bp.get("/projects/<int:project_id>")
def get_project(project_id):
    return ok(serialize(_fetch(project_id)))


def _payload(payload, row=None):
    base = row or {}
    name = text_or_existing(payload, "name", "项目名称", 120, current=base.get("name"), required=True)
    summary = text_or_existing(payload, "summary", "一句话简介", 300, current=base.get("summary"))
    status = as_choice(payload.get("status"), "status", STATUSES, default=base.get("status") or "active")
    progress = as_int(payload.get("progress"), "progress", minimum=0, maximum=100, default=base.get("progress") or 0)
    role = text_or_existing(payload, "role", "我的角色", 60, current=base.get("role"))
    link = text_or_existing(payload, "link", "相关链接", 500, current=base.get("link"))
    note = text_or_existing(payload, "note", "备注", 2000, current=base.get("note"))
    is_public = 1 if as_bool(payload.get("is_public"), default=bool(base.get("is_public", 1))) else 0

    def pick_date(key, field):
        """请求体里没带 -> 保持原值；带了空值 -> 清空；带了值 -> 校验后写入。"""
        if key not in payload:
            return base.get(key)
        raw = payload.get(key)
        if raw is None or str(raw).strip() == "":
            return None
        return as_date(raw, field, required=True)

    start_date = pick_date("start_date", "开始日期")
    due_date = pick_date("due_date", "截止日期")

    if status == "done":
        progress = 100
    if start_date and due_date and str(due_date)[:10] < str(start_date)[:10]:
        raise ApiError("截止日期不能早于开始日期", code="out_of_range")

    return {
        "name": name,
        "summary": summary,
        "status": status,
        "progress": progress,
        "role": role,
        "start_date": start_date,
        "due_date": due_date,
        "link": link,
        "note": note,
        "is_public": is_public,
    }


@bp.post("/projects")
def create_project():
    fields = _payload(body())
    new_id = execute(
        """
        INSERT INTO projects (name, summary, status, progress, role, start_date, due_date, link, note, is_public, updated_at)
        VALUES (:name, :summary, :status, :progress, :role, :start_date, :due_date, :link, :note, :is_public, CURRENT_TIMESTAMP)
        """,
        fields,
    )
    return ok(serialize(_fetch(new_id)), status=201)


@bp.put("/projects/<int:project_id>")
def update_project(project_id):
    row = _fetch(project_id)
    fields = _payload(body(), row)
    execute(
        """
        UPDATE projects
        SET name = :name, summary = :summary, status = :status, progress = :progress, role = :role,
            start_date = :start_date, due_date = :due_date, link = :link, note = :note,
            is_public = :is_public, updated_at = CURRENT_TIMESTAMP
        WHERE id = :id
        """,
        dict(fields, id=project_id),
    )
    return ok(serialize(_fetch(project_id)))


@bp.delete("/projects/<int:project_id>")
def delete_project(project_id):
    _fetch(project_id)
    affected("DELETE FROM projects WHERE id = ?", (project_id,))
    return ok({"id": project_id, "deleted": True, "stats": statistics()})
