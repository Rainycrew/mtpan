"""部署包自检：解压 dist/mtpan-server.zip，在**全新虚拟环境**里只按 requirements.txt 装依赖，
然后真正启动一次，确认前台只读、后台可用、包内数据在。

这一步专门用来抓"打包漏文件""依赖没写全"这类只有上传后才会暴露的问题。
需要联网装依赖（默认走阿里云镜像，可用 PIP_INDEX 覆盖）。

用法：
    python tests/package_check.py

注意：会创建临时目录并安装依赖，跑完自动清理；不会动 dist/ 里的包。
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZIP = ROOT / "dist" / "mtpan-server.zip"
TMP = Path(os.environ.get("TEMP", "/tmp")) / "mtpan-package-check"
INDEX = os.environ.get("PIP_INDEX", "http://mirrors.aliyun.com/pypi/simple/")
# 自检用这两个端口，通过命令行参数传给 app.py（不改动包里的 config.py）
PUBLIC_PORT = 5100
ADMIN_PORT = 5101

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print("  PASS  %s" % name)
    else:
        FAILED += 1
        print("  FAIL  %s  %s" % (name, detail))


def main():
    if not ZIP.exists():
        print("找不到 %s，先运行 python pack_deploy.py" % ZIP)
        return 2

    if TMP.exists():
        shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    with zipfile.ZipFile(ZIP) as archive:
        archive.extractall(TMP)
    app_dir = TMP / "mtpan-server"

    build = app_dir / ".venv"
    print("建全新虚拟环境…")
    subprocess.run([sys.executable, "-m", "venv", str(build)], check=True, capture_output=True)

    print("按 requirements.txt 安装依赖…")
    scripts = "Scripts" if os.name == "nt" else "bin"
    pip = build / scripts / ("pip.exe" if os.name == "nt" else "pip")
    result = subprocess.run(
        [str(pip), "install", "--disable-pip-version-check", "-q", "--index-url", INDEX,
         "--trusted-host", INDEX.split("//")[-1].split("/")[0], "-r", str(app_dir / "requirements.txt")],
        capture_output=True, text=True)
    check("依赖按 requirements.txt 装得上", result.returncode == 0, (result.stderr or "")[-200:])
    if result.returncode != 0:
        return 1

    python = build / scripts / ("python.exe" if os.name == "nt" else "python")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    process = subprocess.Popen(
        [str(python), "app.py", "--host=127.0.0.1", "--port=%d" % PUBLIC_PORT,
         "--admin-host=127.0.0.1", "--admin-port=%d" % ADMIN_PORT],
        cwd=str(app_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    public = "http://127.0.0.1:%s" % PUBLIC_PORT
    admin = "http://127.0.0.1:%s" % ADMIN_PORT
    try:
        started = False
        for _ in range(30):
            time.sleep(1)
            try:
                urllib.request.urlopen(public + "/api/status", timeout=3)
                started = True
                break
            except Exception:
                if process.poll() is not None:
                    break
        output = ""
        if process.poll() is not None:
            output = (process.stdout.read() or "")[-500:]
        check("包能启动", started, output)

        if started:
            with urllib.request.urlopen(public + "/", timeout=8) as response:
                home = response.read().decode("utf-8", "replace")
            check("前台首页可访问", "bento" in home, home[:120])
            check("前台页面无后台字样", "后台" not in home and "/admin" not in home)

            with urllib.request.urlopen(public + "/api/projects", timeout=8) as response:
                check("前台读取接口正常", json.load(response)["ok"] is True)

            try:
                request = urllib.request.Request(public + "/api/projects", data=b"{}",
                                                 headers={"Content-Type": "application/json"}, method="POST")
                urllib.request.urlopen(request, timeout=8)
                check("前台写操作被拒", False, "竟然写入成功")
            except urllib.error.HTTPError as error:
                check("前台写操作被拒（403）", error.code == 403, error.code)

            with urllib.request.urlopen(admin + "/admin", timeout=8) as response:
                body = response.read().decode("utf-8", "replace")
            check("管理端口可访问后台", "后台管理" in body, body[:120])
            with urllib.request.urlopen(admin + "/api/admin/session", timeout=8) as response:
                check("后台会话接口正常", json.load(response)["ok"] is True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except Exception:
            process.kill()
        shutil.rmtree(TMP, ignore_errors=True)

    print("\n结果：%d 项通过，%d 项失败" % (PASSED, FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
