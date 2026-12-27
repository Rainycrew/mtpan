"""文件上传：POST /api/upload

附件默认保存到项目根目录的 uploads/ 文件夹（可在 config.py 里改 UPLOAD_FOLDER）。
只允许白名单扩展名，大小由 MAX_CONTENT_LENGTH 限制（config.py 里的 MAX_UPLOAD_MB），
超限时 Flask 直接返回 413，由全局错误处理转成统一 JSON。

中文文件名会保留（例如 20261007_开题报告_a1b2c3.pdf），
扩展名从原始文件名单独提取，不依赖 secure_filename，避免中文名被清空后判成"不支持的类型"。
"""

import re
import uuid
from datetime import datetime
from pathlib import Path

from flask import Blueprint, current_app, request, send_from_directory

from .common import ApiError, ok

bp = Blueprint("uploads", __name__)

# 文件名里允许保留中文，只清掉路径分隔符与非法字符
UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def upload_dir():
    path = Path(current_app.config["UPLOAD_FOLDER"]).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def public_url(filename):
    """上传目录在 static 下时直接走静态路径，否则走 /api/uploads 下载路由。"""
    static_dir = Path(current_app.static_folder).resolve()
    target = (upload_dir() / filename).resolve()
    try:
        target.relative_to(static_dir)
    except ValueError:
        return "/api/uploads/" + filename
    return "/" + target.relative_to(Path(current_app.root_path)).as_posix()


def _recover_legacy_name(name):
    """把曾被按 GBK 误解码的中文文件名恢复成 UTF-8 原名；无法恢复则返回 None。"""
    try:
        raw = bytearray()
        for char in str(name):
            # Windows 的 CP936 解码器会把孤立的 0x80 字节映射成欧元符号 €；
            # Python 的 gbk 编解码器不接受 €，这里按原字节补回去再按 UTF-8 解码。
            raw.extend(b"\x80" if char == "\u20ac" else char.encode("gbk"))
        recovered = bytes(raw).decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return None
    return recovered if recovered != name else None


def _safe_existing(name):
    """只接受纯文件名（拒绝任何目录成分），并确保真的在附件目录里。"""
    text = str(name or "")
    candidate = Path(text).name
    if not candidate or candidate != text or candidate.startswith("."):
        raise ApiError("文件名不合法", code="invalid_name")
    base = upload_dir().resolve()
    target = (base / candidate).resolve()
    if target.parent == base and not target.is_file():
        # 兼容历史遗留：旧上传目录里的中文名被错误解码成乱码（例如
        # “我的教育规划…”变成“鎴戠殑…”。数据库里保存的仍是正常中文 URL，
        # 这里按同样规则找回磁盘上的真实文件，无需改数据库即可重新预览/下载。
        for entry in base.iterdir():
            if entry.is_file() and _recover_legacy_name(entry.name) == candidate:
                target = entry.resolve()
                break
    if target.parent != base or not target.is_file():
        raise ApiError("文件不存在", status=404, code="not_found")
    return target


def _extension(filename):
    """从原始文件名里取扩展名（只保留字母数字，兼容中文文件名）。"""
    name = Path(str(filename).replace("\\", "/")).name
    if "." not in name:
        return ""
    return re.sub(r"[^a-z0-9]", "", name.rsplit(".", 1)[-1].lower())


def _display_size(size):
    if size < 1024:
        return "%d B" % size
    if size < 1024 * 1024:
        return "%.1f KB" % (size / 1024)
    return "%.1f MB" % (size / 1024 / 1024)


def save_file(storage):
    original = (storage.filename or "").strip()
    if not original:
        raise ApiError("未选择文件或文件名无效", code="invalid_name")

    ext = _extension(original)
    allowed = current_app.config["ALLOWED_EXTENSIONS"]
    if not ext or ext not in allowed:
        raise ApiError(
            "不支持的文件类型：%s（允许：%s）" % (ext or "无扩展名", "、".join(sorted(allowed))),
            code="unsupported_type",
        )

    stem = Path(original.replace("\\", "/")).name.rsplit(".", 1)[0]
    stem = UNSAFE_CHARS.sub("_", stem).strip("._ ")[:40] or "file"
    filename = "%s_%s_%s.%s" % (datetime.now().strftime("%Y%m%d%H%M%S"), stem, uuid.uuid4().hex[:6], ext)
    target = upload_dir() / filename
    storage.save(target)

    size = target.stat().st_size
    max_bytes = current_app.config["MAX_CONTENT_LENGTH"]
    if size > max_bytes:
        target.unlink(missing_ok=True)
        raise ApiError(
            "文件超过大小限制（%d MB）" % (max_bytes // (1024 * 1024)),
            status=413,
            code="too_large",
        )

    return {
        "filename": filename,
        "original_name": original,
        "url": public_url(filename),
        "size": size,
        "size_display": _display_size(size),
        "ext": ext,
    }


@bp.post("/upload")
def upload():
    files = request.files.getlist("file") or request.files.getlist("files")
    if not files:
        raise ApiError("请求中没有文件字段 file", code="no_file")
    saved = [save_file(item) for item in files if item and item.filename]
    if not saved:
        raise ApiError("未选择文件", code="no_file")
    return ok(saved[0] if len(saved) == 1 else saved, status=201, count=len(saved))


@bp.get("/uploads")
def list_uploads():
    items = []
    for path in sorted(upload_dir().iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not path.is_file() or path.name.startswith("."):
            continue
        stat = path.stat()
        items.append(
            {
                "filename": path.name,
                "url": public_url(path.name),
                "size": stat.st_size,
                "size_display": _display_size(stat.st_size),
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            }
        )
    return ok(items, total=len(items))


@bp.get("/uploads/<path:name>")
def download(name):
    target = _safe_existing(name)
    return send_from_directory(str(target.parent), target.name, as_attachment=False)


@bp.delete("/uploads/<path:name>")
def remove(name):
    target = _safe_existing(name)
    target.unlink()
    return ok({"filename": target.name, "deleted": True})
