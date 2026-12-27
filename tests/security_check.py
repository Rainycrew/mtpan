"""权限模型测试：不需要启动服务，直接用 Flask 测试客户端验证写入保护。

覆盖两种情况：
  A. 没配置 ADMIN_TOKEN —— 只有本机能写，外部来源（模拟成公网 IP）一律 401
  B. 配置了 ADMIN_TOKEN —— 所有人都要带 X-Admin-Token，包括本机
读取接口在两种情况下都是公开的，前台因此可以被任何人浏览（但看的人不会拿到编辑入口）。

用法：python tests/security_check.py
"""

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from config import Config  # noqa: E402

PASSED = 0
FAILED = 0
REMOTE = {"REMOTE_ADDR": "203.0.113.9"}  # 模拟公网访客
LOCAL = {"REMOTE_ADDR": "127.0.0.1"}


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print("  PASS  %s" % name)
    else:
        FAILED += 1
        print("  FAIL  %s  %s" % (name, detail))


class TempConfig(Config):
    """把数据库和附件目录指到临时目录，别碰真实数据。"""

    DEBUG = False
    ADMIN_TOKEN = ""
    DATABASE = ""
    UPLOAD_FOLDER = ""


def make_app(tmp, token="", role="admin"):
    class C(TempConfig):
        pass

    C.ADMIN_TOKEN = token
    C.DATABASE = str(Path(tmp) / ("db-%s-%s.sqlite3" % (token or "local", role)))
    C.UPLOAD_FOLDER = str(Path(tmp) / ("uploads-%s-%s" % (token or "local", role)))
    return create_app(C, role=role)


def main():
    tmp = tempfile.mkdtemp(prefix="mtpan-security-")
    try:
        print("[A. 未配置 ADMIN_TOKEN：只有本机能写]")
        app = make_app(tmp, token="")
        client = app.test_client()

        check("读取接口公开（远程）", client.get("/api/todos", environ_base=REMOTE).status_code == 200)
        check("远程写入被拒绝 401",
              client.post("/api/todos", json={"title": "x"}, environ_base=REMOTE).status_code == 401)
        check("远程删除被拒绝 401",
              client.delete("/api/todos/1", environ_base=REMOTE).status_code == 401)
        check("本机写入放行",
              client.post("/api/todos", json={"title": "本机待办"}, environ_base=LOCAL).status_code == 201)
        check("会话接口报告 loopback 模式",
              client.get("/api/admin/session", environ_base=LOCAL).get_json()["data"]["mode"] == "loopback")
        check("远程访问 /admin 页面被拒",
              client.get("/admin", environ_base=REMOTE).status_code == 403)
        check("本机访问 /admin 页面正常",
              client.get("/admin", environ_base=LOCAL).status_code == 200)

        print("\n[B. 配置 ADMIN_TOKEN：所有人都要带口令]")
        app2 = make_app(tmp, token="s3cret-token")
        client2 = app2.test_client()

        session = client2.get("/api/admin/session", environ_base=LOCAL).get_json()["data"]
        check("会话接口报告 token 模式", session["mode"] == "token", session)
        check("本机未带口令时也不认为已登录", session["authenticated"] is False, session)
        check("本机未带口令写入被拒 401",
              client2.post("/api/todos", json={"title": "x"}, environ_base=LOCAL).status_code == 401)
        check("远程未带口令写入被拒 401",
              client2.post("/api/todos", json={"title": "x"}, environ_base=REMOTE).status_code == 401)
        check("带正确口令可以写入（本机）",
              client2.post("/api/todos", json={"title": "带口令"}, headers={"X-Admin-Token": "s3cret-token"},
                           environ_base=LOCAL).status_code == 201)
        check("带正确口令可以写入（远程）",
              client2.post("/api/todos", json={"title": "远程带口令"},
                           headers={"X-Admin-Token": "s3cret-token"}, environ_base=REMOTE).status_code == 201)
        check("口令错误仍然被拒",
              client2.post("/api/todos", json={"title": "x"}, headers={"X-Admin-Token": "wrong"},
                           environ_base=REMOTE).status_code == 401)
        check("配了口令后本机也能打开 /admin 页面（页面上再验证口令）",
              client2.get("/admin", environ_base=LOCAL).status_code == 200)
        check("配了口令后前台页面不暴露后台入口",
              b'href="/admin"' not in client2.get("/", environ_base=REMOTE).data)
        check("读取接口依然公开",
              client2.get("/api/projects", environ_base=REMOTE).status_code == 200)

        print("\n[C. 前台端口（公开角色）：只能看，改不动]")
        public = make_app(tmp, token="", role="public")
        visitor = public.test_client()

        check("读取接口公开", visitor.get("/api/projects", environ_base=REMOTE).status_code == 200)
        check("本机也不能写（403）",
              visitor.post("/api/todos", json={"title": "x"}, environ_base=LOCAL).status_code == 403)
        check("远程也不能写（403）",
              visitor.post("/api/todos", json={"title": "x"}, environ_base=REMOTE).status_code == 403)
        check("删除被拒（403）", visitor.delete("/api/todos/1", environ_base=LOCAL).status_code == 403)
        check("上传被拒（403）", visitor.post("/api/upload", environ_base=LOCAL).status_code == 403)
        check("改设置被拒（403）",
              visitor.put("/api/settings", json={"student_name": "x"}, environ_base=LOCAL).status_code == 403)
        check("没有 /api/admin/* 接口（404）",
              visitor.get("/api/admin/session", environ_base=LOCAL).status_code == 404)
        check("没有后台概览接口（404）",
              visitor.get("/api/admin/summary", environ_base=LOCAL).status_code == 404)
        check("没有管理页面（404）", visitor.get("/admin", environ_base=LOCAL).status_code == 404)
        check("不暴露附件列表（404）", visitor.get("/api/uploads", environ_base=LOCAL).status_code == 404)

        home = visitor.get("/", environ_base=LOCAL).data.decode("utf-8", "replace")
        check("前台首页没有后台字样", "后台" not in home)
        check("前台首页没有后台链接", "/admin" not in home)
        check("前台首页没有管理脚本", "admin.js" not in home)

        for page in ("/notifications", "/schedule", "/exams", "/todos", "/papers", "/projects", "/targets"):
            body = visitor.get(page, environ_base=LOCAL).data.decode("utf-8", "replace")
            if "后台" in body or "/admin" in body:
                check("前台 %s 无后台痕迹" % page, False, "含后台字样")
                break
        else:
            check("前台全部页面无后台痕迹", True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\n结果：%d 项通过，%d 项失败" % (PASSED, FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
