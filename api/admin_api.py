"""后台专用接口：只在管理端口上注册，前台端口上根本不存在这些路由。

* GET /api/admin/session   后台页面用它判断是否需要输入口令
* GET /api/admin/summary   后台总览：各模块数量、附件目录、数据库路径
"""

from datetime import date
from pathlib import Path

from flask import Blueprint, current_app

from db import query_one
from .common import admin_mode, is_admin_request, ok
from .settings_api import week_context

bp = Blueprint("admin_api", __name__)


@bp.get("/admin/session")
def admin_session():
    return ok(
        {
            "mode": admin_mode(),
            "authenticated": is_admin_request(),
            "need_token": admin_mode() == "token",
        }
    )


@bp.get("/admin/summary")
def admin_summary():
    counts = {}
    for table, key in (
        ("notifications", "notifications"),
        ("schedule", "schedule"),
        ("exams", "exams"),
        ("todos", "todos"),
        ("papers", "papers"),
        ("projects", "projects"),
        ("targets", "targets"),
    ):
        counts[key] = query_one("SELECT COUNT(*) AS n FROM %s" % table)["n"]  # 表名是常量，无注入风险
    counts["todos_pending"] = query_one("SELECT COUNT(*) AS n FROM todos WHERE done = 0")["n"]

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    files = []
    if upload_dir.is_dir():
        files = sorted(
            (path for path in upload_dir.iterdir() if path.is_file() and not path.name.startswith(".")),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

    return ok(
        {
            "counts": counts,
            "today": date.today().isoformat(),
            "paths": {
                "upload_dir": str(upload_dir),
                "database": str(Path(current_app.config["DATABASE"]).resolve()),
            },
            "uploads": {
                "count": len(files),
                "size": sum(path.stat().st_size for path in files),
                "latest": [path.name for path in files[:5]],
            },
            **week_context(),
        }
    )
