"""GET /api/status、PUT /api/status —— 个人状态。

user_status 表始终只保留一条最新记录（id = 1），更新时覆盖旧值。
"""

from flask import Blueprint, current_app

from db import affected, execute, iso, query_one
from .common import ApiError, as_choice, body, ok, STATUS_TYPES

bp = Blueprint("status", __name__)

EMPTY_STATUS = {"status_text": None, "status_type": "default", "updated_at": None, "is_set": False}


def current_status():
    """读取当前状态，供 dashboard 复用。"""
    row = query_one("SELECT status_text, status_type, updated_at FROM user_status ORDER BY id LIMIT 1")
    if row is None or not (row.get("status_text") or "").strip():
        return dict(EMPTY_STATUS)
    return {
        "status_text": row["status_text"],
        "status_type": row["status_type"] or "default",
        "updated_at": iso(row["updated_at"]),
        "is_set": True,
    }


@bp.get("/status")
def get_status():
    return ok(current_status())


@bp.put("/status")
def put_status():
    payload = body()
    raw_text = payload.get("status_text")
    if raw_text is None:
        raw_text = payload.get("text")

    status_type = as_choice(payload.get("status_type"), "status_type", STATUS_TYPES, default="custom")

    # 传空字符串表示清空状态
    if raw_text is None or (isinstance(raw_text, str) and not raw_text.strip()):
        affected("DELETE FROM user_status")
        return ok(dict(EMPTY_STATUS))

    if not isinstance(raw_text, str):
        raise ApiError("status_text 必须是文本", code="invalid_field")
    text = raw_text.strip()
    limit = int(current_app.config.get("STATUS_MAX_LENGTH", 60))
    if len(text) > limit:
        raise ApiError("状态文字不能超过 %d 个字符" % limit, code="too_long")

    if status_type in (None, "default"):
        status_type = "custom"

    # 只保留一条：清掉多余记录后 upsert id=1
    affected("DELETE FROM user_status WHERE id != 1")
    execute(
        """
        INSERT INTO user_status (id, status_text, status_type, updated_at)
        VALUES (1, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(id) DO UPDATE SET
            status_text = excluded.status_text,
            status_type = excluded.status_type,
            updated_at = CURRENT_TIMESTAMP
        """,
        (text, status_type),
    )
    return ok(current_status())


@bp.delete("/status")
def delete_status():
    affected("DELETE FROM user_status")
    return ok(dict(EMPTY_STATUS))
