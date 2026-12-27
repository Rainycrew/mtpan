"""通知中心：/api/notifications"""

from flask import Blueprint, request

from db import affected, execute, iso, query_all, query_one
from .common import (
    ApiError,
    NOTIFICATION_TYPES,
    as_bool,
    as_choice,
    as_int,
    as_text,
    body,
    like_pattern,
    not_found,
    ok,
    paginate_limit,
    search_keyword,
    text_or_existing,
)

bp = Blueprint("notifications", __name__)


def serialize(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "type": row["type"] or "text",
        "content": row["content"],
        "file_url": row["file_url"],
        "has_attachment": bool(row["file_url"]),
        "pinned": bool(row["pinned"]),
        "created_at": iso(row["created_at"]),
    }


def _fetch(notification_id):
    row = query_one("SELECT * FROM notifications WHERE id = ?", (notification_id,))
    if row is None:
        not_found("通知")
    return row


@bp.get("/notifications")
def list_notifications():
    where = []
    params = []

    pinned_raw = request.args.get("pinned")
    if pinned_raw is not None and str(pinned_raw).strip() != "":
        where.append("pinned = ?")
        params.append(1 if as_bool(pinned_raw) else 0)

    notice_type = request.args.get("type")
    if notice_type:
        where.append("type = ?")
        params.append(as_choice(notice_type, "type", NOTIFICATION_TYPES))

    keyword = search_keyword()
    if keyword:
        where.append("(title LIKE ? ESCAPE '~' OR IFNULL(content, '') LIKE ? ESCAPE '~')")
        like = like_pattern(keyword)
        params.extend([like, like])

    sql = "SELECT * FROM notifications"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY pinned DESC, datetime(created_at) DESC, id DESC LIMIT ?"
    params.append(paginate_limit(default=100))

    rows = query_all(sql, tuple(params))
    total = query_one("SELECT COUNT(*) AS n FROM notifications")["n"]
    pinned_count = query_one("SELECT COUNT(*) AS n FROM notifications WHERE pinned = 1")["n"]
    return ok(
        [serialize(row) for row in rows],
        total=total,
        pinned_count=pinned_count,
        returned=len(rows),
    )


@bp.post("/notifications")
def create_notification():
    payload = body()
    title = as_text(payload.get("title"), "标题", max_length=120, required=True)
    notice_type = as_choice(
        payload.get("type"), "type", NOTIFICATION_TYPES, default="text"
    )
    content = as_text(payload.get("content"), "内容", max_length=5000)
    file_url = as_text(payload.get("file_url"), "附件地址", max_length=500)
    pinned = 1 if as_bool(payload.get("pinned")) else 0

    if notice_type == "file" and not file_url:
        raise ApiError("类型为 file 时必须提供 file_url", code="missing_field")
    if notice_type == "preview":
        # 正文预览：PDF/图片整篇内嵌展示，不再允许另加正文
        if not file_url:
            raise ApiError("选择「正文预览」时必须先上传要展示的 PDF 或图片", code="missing_field")
        content = None

    new_id = execute(
        "INSERT INTO notifications (title, type, content, file_url, pinned) VALUES (?, ?, ?, ?, ?)",
        (title, notice_type, content, file_url, pinned),
    )
    return ok(serialize(_fetch(new_id)), status=201)


@bp.put("/notifications/<int:notification_id>")
def update_notification(notification_id):
    row = _fetch(notification_id)
    payload = body()

    title = text_or_existing(payload, "title", "标题", 120, current=row["title"], required=True)
    notice_type = as_choice(
        payload.get("type"), "type", NOTIFICATION_TYPES, default=row["type"] or "text"
    )
    if "content" in payload:
        content = as_text(payload.get("content"), "内容", max_length=5000)
    else:
        content = row["content"]
    if "file_url" in payload:
        file_url = as_text(payload.get("file_url"), "附件地址", max_length=500)
    else:
        file_url = row["file_url"]
    pinned = 1 if as_bool(payload.get("pinned"), default=bool(row["pinned"])) else 0

    if notice_type == "file" and not file_url:
        raise ApiError("类型为 file 时必须提供 file_url", code="missing_field")
    if notice_type == "preview":
        if not file_url:
            raise ApiError("选择「正文预览」时必须先上传要展示的 PDF 或图片", code="missing_field")
        content = None

    execute(
        "UPDATE notifications SET title = ?, type = ?, content = ?, file_url = ?, pinned = ? WHERE id = ?",
        (title, notice_type, content, file_url, pinned, notification_id),
    )
    return ok(serialize(_fetch(notification_id)))


@bp.delete("/notifications/<int:notification_id>")
def delete_notification(notification_id):
    _fetch(notification_id)
    affected("DELETE FROM notifications WHERE id = ?", (notification_id,))
    return ok({"id": notification_id, "deleted": True})


@bp.put("/notifications/<int:notification_id>/pin")
def toggle_pin(notification_id):
    row = _fetch(notification_id)
    payload = body()
    pinned = 1 if as_bool(payload.get("pinned"), default=not bool(row["pinned"])) else 0
    execute("UPDATE notifications SET pinned = ? WHERE id = ?", (pinned, notification_id))
    return ok(serialize(_fetch(notification_id)))
