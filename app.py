"""个人学习与研究管理站点 —— Flask 应用入口。

分两个端口运行（同一条 SQLite 数据库）：

    前台（只读展示）  http://服务器IP:5000   对外分享的就是这个
    后台（管理）      http://服务器IP:5001   改数据用这个（需要口令）

端口、监听地址、后台口令全部写在 config.py 里，不用任何环境变量。

启动：
    python app.py                                  # 前台 + 后台一起起（用 config.py 里的端口）
    python app.py public                           # 只起前台
    python app.py admin                            # 只起后台
    python app.py --port=8000 --admin-port=8001    # 临时换端口
    python app.py --host=127.0.0.1                 # 临时只绑本机

前台端口上：所有写接口被统一拦掉、/api/admin/* 根本不存在、页面上也没有任何后台字样或入口。
"""

import os
import re
import secrets
import sys
import time
from pathlib import Path

from flask import Flask, render_template, request
from werkzeug.exceptions import HTTPException

from api import PUBLIC_HIDDEN_PATHS, register_blueprints
from api.common import ApiError, admin_mode, admin_required, fail, is_admin_request
from config import Config
from db import close_db, init_db

# 导航结构：SPA 与独立页面共用
MODULES = [
    {
        "key": "dashboard",
        "label": "仪表盘",
        "icon": "grid",
        "path": "/",
        "template": "index.html",
        "title": "仪表盘",
    },
    {
        "key": "notifications",
        "label": "通知中心",
        "icon": "bell",
        "path": "/notifications",
        "template": "notifications.html",
        "title": "通知中心",
    },
    {
        "key": "schedule",
        "label": "课表",
        "icon": "calendar",
        "path": "/schedule",
        "template": "schedule.html",
        "title": "课表",
    },
    {
        "key": "exams",
        "label": "考试节点",
        "icon": "target",
        "path": "/exams",
        "template": "exams.html",
        "title": "考试节点",
    },
    {
        "key": "todos",
        "label": "待办清单",
        "icon": "check",
        "path": "/todos",
        "template": "todos.html",
        "title": "待办清单",
    },
    {
        "key": "papers",
        "label": "论文进度",
        "icon": "paper",
        "path": "/papers",
        "template": "papers.html",
        "title": "论文进度",
    },
    {
        "key": "projects",
        "label": "项目",
        "icon": "cube",
        "path": "/projects",
        "template": "projects.html",
        "title": "在做项目",
    },
    {
        "key": "targets",
        "label": "考研目标",
        "icon": "cap",
        "path": "/targets",
        "template": "targets.html",
        "title": "考研目标院校",
    },
]

HTTP_MESSAGES = {
    400: "请求参数不正确",
    403: "没有权限访问该资源",
    404: "接口或页面不存在",
    405: "请求方法不被允许",
    413: "文件超过大小限制",
    415: "不支持的内容类型",
    500: "服务器内部错误",
}

HTTP_CODES = {
    400: "bad_request",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    413: "too_large",
    415: "unsupported_media_type",
    500: "internal_error",
}

READ_ONLY_METHODS = ("GET", "HEAD", "OPTIONS")


def create_app(config_object=Config, role="admin"):
    """role="public" 是只读展示站点；role="admin" 是完整的管理站点。"""
    if role not in ("public", "admin"):
        raise ValueError("role 只能是 public 或 admin")

    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(config_object)
    app.config["ROLE"] = role

    # JSON：中文不转义、保持字段顺序（兼容 Flask 2.2 与 3.x）
    try:
        app.json.ensure_ascii = False
        app.json.sort_keys = False
    except AttributeError:  # pragma: no cover - 旧版本 Flask
        app.config["JSON_AS_ASCII"] = False
        app.config["JSON_SORT_KEYS"] = False

    # 管理端口注册全部蓝图（含 /api/admin/*）；公开端口不注册管理蓝图
    register_blueprints(app, include_admin=(role == "admin"))
    app.teardown_appcontext(close_db)

    # ---------------- 请求守卫 ----------------
    if role == "public":
        @app.before_request
        def public_read_only_guard():
            """公开端口一律只读：写方法拦掉，后台专用接口当作不存在。"""
            if request.method not in READ_ONLY_METHODS:
                return fail("该站点为只读展示，不支持修改数据", status=403, code="read_only")
            if request.path.rstrip("/") in [path.rstrip("/") for path in PUBLIC_HIDDEN_PATHS] or request.path in PUBLIC_HIDDEN_PATHS:
                return fail("接口不存在", status=404, code="not_found")
            return None
    else:
        @app.before_request
        def guard_write_requests():
            # 管理端口沿用口令 / 仅本机 的校验
            return admin_required()

    # ---------------- 错误处理：统一 JSON / 友好错误页 ----------------
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return fail(error.message, status=error.status, code=error.code)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        code = error.code or 500
        message = HTTP_MESSAGES.get(code, error.description or "请求失败")
        if request.path.startswith("/api/"):
            return fail(message, status=code, code=HTTP_CODES.get(code, "http_error"))
        return render_template("error.html", code=code, message=message), code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        # 开发模式下页面报错仍然走调试器，方便定位
        if app.debug and not request.path.startswith("/api/"):
            raise error
        app.logger.exception("未处理的异常: %s", error)
        if request.path.startswith("/api/"):
            return fail("服务器内部错误，请稍后重试", status=500, code="internal_error")
        return render_template("error.html", code=500, message="服务器内部错误"), 500

    # ---------------- 模板上下文与响应头 ----------------
    @app.context_processor
    def inject_nav():
        try:
            from api.settings_api import get_setting

            student_name = get_setting("student_name") or ""
        except Exception:  # 数据库还没准备好时不影响页面渲染
            student_name = ""
        return {
            "modules": MODULES,
            "student_name": student_name,
            # 前台页面上不再出现任何后台入口或字样
            "show_admin_link": False,
        }

    @app.after_request
    def set_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # ---------------- 页面路由（前台展示页：两个端口都提供） ----------------
    def make_page_view(module, spa):
        def view():
            return render_template(
                module["template"],
                active=module["key"],
                page_title=module["title"],
                mode="spa" if spa else "page",
            )

        view.__name__ = "page_%s" % module["key"]
        return view

    for module in MODULES:
        is_spa = module["key"] == "dashboard"
        endpoint = "page_%s" % module["key"]
        if module["path"] == "/":
            aliases = ["/index.html", "/dashboard"]
        else:
            aliases = ["%s.html" % module["path"], "/%s.html" % module["key"]]
        app.add_url_rule(module["path"], endpoint, make_page_view(module, is_spa))
        for index, alias in enumerate(aliases):
            app.add_url_rule(
                alias,
                "%s_alias%d" % (endpoint, index),
                make_page_view(module, is_spa),
            )

    # ---------------- 后台（管理）页面：只在管理端口 ----------------
    if role == "admin":

        def admin_page(module=None):
            # 未配置口令时后台只允许本机；配置了口令则先渲染页面、由前端校验口令
            if admin_mode() == "loopback" and not is_admin_request():
                return (
                    render_template(
                        "error.html",
                        code=403,
                        message="后台仅限本机访问",
                        page_title="后台仅限本机访问",
                        active=None,
                    ),
                    403,
                )
            return render_template(
                "admin.html",
                active="admin",
                page_title="后台管理",
                mode="admin",
                admin_module=module or "overview",
            )

        app.add_url_rule("/admin", "admin_index", admin_page)
        app.add_url_rule("/admin/<module>", "admin_module", admin_page)
        app.add_url_rule("/admin.html", "admin_html", admin_page)

    # 建表（幂等）
    with app.app_context():
        init_db()

    return app


# `flask --app app run` 这种单端口用法：给完整的管理站点
app = create_app(role="admin")

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
WILDCARD_HOSTS = ("0.0.0.0", "::", "")


def local_addresses():
    """本机可被访问的 IPv4 地址，用来拼出可直接复制的访问地址。"""
    addresses = []
    try:
        import socket

        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in addresses and not ip.startswith("127."):
                addresses.append(ip)
    except Exception:  # pragma: no cover - 拿不到就只显示 127.0.0.1
        pass
    return addresses


def resolve_admin_token():
    """公网开放后台但没设口令时，自动生成一个并写回 config.py，避免后台裸奔。"""
    token = (Config.ADMIN_TOKEN or "").strip()
    if token:
        return token
    if Config.ADMIN_HOST in LOOPBACK_HOSTS:
        return ""  # 只绑本机：沿用「仅本机可写」的默认策略，不需要口令

    token = secrets.token_urlsafe(12)
    path = Path(__file__).with_name("config.py")
    try:
        text = path.read_text(encoding="utf-8")
        updated = re.sub(r'ADMIN_TOKEN\s*=\s*(["\'])\1', 'ADMIN_TOKEN = "%s"' % token, text, count=1)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            print("已为公网后台自动生成口令，并写入 config.py：%s" % token)
            print("（想换成好记的，直接编辑 config.py 里的 ADMIN_TOKEN）")
        else:
            print("提示：没能自动写回 config.py，本次运行口令为：%s" % token)
    except Exception as error:  # pragma: no cover
        print("提示：写回 config.py 失败（%s），本次运行口令为：%s" % (error, token))

    Config.ADMIN_TOKEN = token
    return token


def parse_cli(argv):
    """支持： python app.py [both|public|admin] [--host=] [--port=] [--admin-host=] [--admin-port=]"""
    options = {"role": "both", "host": None, "port": None, "admin_host": None, "admin_port": None}
    for item in argv[1:]:
        lowered = item.lower()
        if lowered in ("both", "public", "admin"):
            options["role"] = lowered
        elif item.startswith("--host="):
            options["host"] = item.split("=", 1)[1]
        elif item.startswith("--port="):
            options["port"] = int(item.split("=", 1)[1])
        elif item.startswith("--admin-host="):
            options["admin_host"] = item.split("=", 1)[1]
        elif item.startswith("--admin-port="):
            options["admin_port"] = int(item.split("=", 1)[1])
        else:
            print("无法识别的参数：%s" % item, file=sys.stderr)
            print(__doc__.split("启动：")[-1].strip(), file=sys.stderr)
            raise SystemExit(2)
    return options


def apply_overrides(options):
    if options["host"]:
        Config.HOST = options["host"]
    if options["port"]:
        Config.PORT = options["port"]
    if options["admin_host"]:
        Config.ADMIN_HOST = options["admin_host"]
    if options["admin_port"]:
        Config.ADMIN_PORT = options["admin_port"]


def print_banner(entries):
    """entries: [(标签, host, port, 说明)]"""
    print("=" * 62)
    for label, host, port, note in entries:
        if host in WILDCARD_HOSTS:
            addresses = local_addresses()
            first = addresses[0] if addresses else "服务器公网IP"
            print("  %s  http://%s:%d" % (label, first, port))
            print("  %s  http://127.0.0.1:%d" % (" " * len(label), port))
        else:
            print("  %s  http://%s:%d" % (label, host, port))
        if note:
            print("  %s  %s" % (" " * len(label), note))
    print("=" * 62)


def run_single(role):
    """只起一个端口。"""
    target = create_app(role=role)
    host = target.config.get("ADMIN_HOST" if role == "admin" else "HOST", "0.0.0.0")
    port = int(target.config.get("ADMIN_PORT" if role == "admin" else "PORT", 5001 if role == "admin" else 5000))
    label = "后台（管理）" if role == "admin" else "前台（只读展示）"
    note = "改数据用这个地址，浏览器里输入口令即可" if role == "admin" else "对外分享这个地址"
    print_banner([(label, host, port, note)])
    if host in WILDCARD_HOSTS:
        print("  提示：已监听所有网卡，记得在服务器防火墙 / 云安全组放行 %d 端口。" % port)
    target.run(host=host, port=port, debug=bool(target.config.get("DEBUG", False)), use_reloader=False)


def run_both():
    """同时起前台与后台两个端口（同一条数据库）。"""
    from threading import Thread

    from werkzeug.serving import make_server

    public_app = create_app(role="public")
    admin_app = create_app(role="admin")

    public_host = public_app.config.get("HOST", "0.0.0.0")
    public_port = int(public_app.config.get("PORT", 5000))
    admin_host = admin_app.config.get("ADMIN_HOST", "0.0.0.0")
    admin_port = int(admin_app.config.get("ADMIN_PORT", 5001))
    if (public_host, public_port) == (admin_host, admin_port):
        print("前台和后台不能是同一个端口，请修改 config.py 里的 PORT / ADMIN_PORT", file=sys.stderr)
        return 1

    servers = []
    try:
        servers.append(("前台（只读展示）", make_server(public_host, public_port, public_app, threaded=True)))
        servers.append(("后台（管理）    ", make_server(admin_host, admin_port, admin_app, threaded=True)))
    except OSError as error:
        print("端口被占用，启动失败：%s" % error, file=sys.stderr)
        print("可以改 config.py 里的 PORT / ADMIN_PORT，或先运行 stop.bat 停掉旧进程。", file=sys.stderr)
        return 1

    for _, server in servers:
        Thread(target=server.serve_forever, daemon=True).start()

    print_banner(
        [
            ("前台（只读展示）", public_host, public_port, "对外分享这个地址，别人只能看"),
            ("后台（管理）    ", admin_host, admin_port, "改数据用这个地址，浏览器里输入口令"),
        ]
    )
    if public_host in WILDCARD_HOSTS or admin_host in WILDCARD_HOSTS:
        print("  已监听所有网卡：用「公网IP:端口」访问前，需在服务器防火墙和云安全组放行 %d / %d。" % (public_port, admin_port))
    if (Config.ADMIN_TOKEN or "").strip():
        print("  后台口令：%s" % Config.ADMIN_TOKEN)
    print("  按 Ctrl+C 停止。")

    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n正在停止…")
        for _, server in servers:
            server.shutdown()
    return 0


if __name__ == "__main__":
    cli = parse_cli(sys.argv)
    apply_overrides(cli)
    resolve_admin_token()
    # 让 `flask --app app run` 用到的那个 app 也跟着用最新配置
    app.config["ADMIN_TOKEN"] = Config.ADMIN_TOKEN
    app.config["HOST"] = Config.HOST
    app.config["ADMIN_HOST"] = Config.ADMIN_HOST

    if cli["role"] in ("public", "admin"):
        run_single(cli["role"])
    else:
        sys.exit(run_both())
