"""API 公共助手：统一响应体、入参校验。

所有接口统一返回：
    成功 -> {"ok": true,  "data": ...}
    失败 -> {"ok": false, "error": {"code": "...", "message": "..."}}
错误信息只描述「用户输入哪里不对」，不暴露数据库、堆栈等内部细节。
"""

from __future__ import annotations

import secrets
from datetime import date, datetime

from flask import current_app, jsonify, request

# 状态类型 -> 前端配色（study 蓝 / sleep 紫 / game 橙 / free 绿 / custom 灰 / default 灰）
STATUS_TYPES = ("default", "custom", "study", "sleep", "game", "free")

PAPER_STAGES = ("选题", "开题", "初稿", "修改", "定稿")

# 通知类型：text 文本正文 / preview 正文内嵌预览 / file 附件下载 / link 外链 / image 图片 / markdown 文档
NOTIFICATION_TYPES = ("text", "preview", "file", "link", "image", "markdown")

EXAM_STATUSES = ("upcoming", "ongoing", "finished")


class ApiError(Exception):
    """可预期的接口错误。"""

    def __init__(self, message, status=400, code="bad_request"):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


def ok(data=None, status=200, **meta):
    payload = {"ok": True, "data": data}
    if meta:
        payload["meta"] = meta
    return jsonify(payload), status


def fail(message, status=400, code="bad_request"):
    return jsonify({"ok": False, "error": {"code": code, "message": message}}), status


def not_found(what="记录"):
    raise ApiError("%s不存在或已被删除" % what, status=404, code="not_found")


def body():
    """安全地拿到 JSON 请求体。"""
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ApiError("请求体必须是 JSON 对象", status=400, code="invalid_body")
    return data


def as_text(value, field, max_length=200, required=False, default=None):
    """清洗字符串字段。"""
    if value is None:
        if required:
            raise ApiError("缺少必填字段：%s" % field, code="missing_field")
        return default
    if not isinstance(value, str):
        raise ApiError("%s 必须是文本" % field, code="invalid_field")
    text = value.strip()
    if not text:
        if required:
            raise ApiError("%s 不能为空" % field, code="empty_field")
        return default
    if len(text) > max_length:
        raise ApiError("%s 长度不能超过 %d 个字符" % (field, max_length), code="too_long")
    return text


def text_or_existing(payload, key, field, max_length=200, *, current=None, required=False):
    """Update-friendly text field.

    Missing key -> keep ``current``. Present-but-empty -> clear optional fields
    (``None``) or report a real validation error for required ones. The old
    ``as_text(payload.get(key), default=current)`` pattern could not tell an
    omitted field from one the user deliberately cleared: clearing a summary,
    room, note, etc. silently reverted to the old text.
    """
    if key in payload:
        return as_text(payload.get(key), field, max_length=max_length, required=required)
    if required and current is None:
        raise ApiError("缺少必填字段：%s" % field, code="missing_field")
    return current


def like_pattern(keyword):
    """Build a contains-LIKE pattern that treats ``%`` / ``_`` as literals."""
    escaped = str(keyword or "").replace("~", "~~").replace("%", "~%").replace("_", "~_")
    return "%" + escaped + "%"


def as_choice(value, field, choices, default=None, required=False):
    if value is None or value == "":
        if required:
            raise ApiError("缺少必填字段：%s" % field, code="missing_field")
        return default
    text = str(value).strip()
    if text not in choices:
        raise ApiError(
            "%s 只能是以下之一：%s" % (field, "、".join(choices)), code="invalid_choice"
        )
    return text


def as_int(value, field, minimum=None, maximum=None, default=None, required=False):
    if value is None or value == "":
        if required:
            raise ApiError("缺少必填字段：%s" % field, code="missing_field")
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError("%s 必须是整数" % field, code="invalid_field")
    if minimum is not None and number < minimum:
        raise ApiError("%s 不能小于 %d" % (field, minimum), code="out_of_range")
    if maximum is not None and number > maximum:
        raise ApiError("%s 不能大于 %d" % (field, maximum), code="out_of_range")
    return number


def as_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "on", "是"}


def as_date(value, field, required=True, default=None):
    """接受 YYYY-MM-DD 或 YYYY-MM-DDTHH:MM / YYYY-MM-DD HH:MM，统一存成 ISO 片段。

    default 用于「局部更新」：请求体里没带这个字段时保持原值。
    """
    if value is None or str(value).strip() == "":
        if required:
            raise ApiError("缺少必填字段：%s" % field, code="missing_field")
        return default
    text = str(value).strip().replace("/", "-")
    if "T" not in text and " " not in text:
        try:
            date.fromisoformat(text)
        except ValueError:
            raise ApiError("%s 需要是 YYYY-MM-DD 格式的日期" % field, code="invalid_date")
        return text
    try:
        moment = datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        raise ApiError("%s 需要是 YYYY-MM-DDTHH:MM 格式" % field, code="invalid_date")
    return moment.strftime("%Y-%m-%dT%H:%M")


def paginate_limit(default=50, maximum=200):
    raw = request.args.get("limit")
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return max(1, min(maximum, int(str(raw).strip())))
    except ValueError:
        return default


def search_keyword():
    raw = request.args.get("q")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


# --------------------------------------------------------------------------
# 管理员（后台）鉴权
# --------------------------------------------------------------------------

LOOPBACK = {"127.0.0.1", "::1", "localhost", "::ffff:127.0.0.1"}


def admin_mode():
    """token：已配置口令，任何来源都需要带口令；loopback：未配置口令，仅本机可写。"""
    token = (current_app.config.get("ADMIN_TOKEN") or "").strip()
    return "token" if token else "loopback"


def is_admin_request():
    """是否有管理权限。"""
    mode = admin_mode()
    remote = (request.remote_addr or "").strip()
    if mode == "loopback":
        return remote in LOOPBACK
    token = (current_app.config.get("ADMIN_TOKEN") or "").strip()
    supplied = request.headers.get("X-Admin-Token") or request.args.get("token") or ""
    return bool(supplied) and secrets.compare_digest(str(supplied), token)


def admin_required():
    """写操作守卫，供 app.before_request 调用。"""
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
        if not is_admin_request():
            return fail(
                "需要管理员权限：请在后台页面填写管理口令（本机访问可直接操作）",
                status=401,
                code="unauthorized",
            )
    return None
