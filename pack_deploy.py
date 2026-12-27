"""打包部署包：把运行需要的文件 + 你的数据打成 dist/mtpan-server.zip。

用法：
    python pack_deploy.py

产出：
    dist/mtpan-server/      干净的目录（可直接 scp 上传）
    dist/mtpan-server.zip   上传用压缩包
    dist/文件清单.txt        包内文件与大小

不包含：.venv（pip 装好的包）、__pycache__、.pyc、日志、.idea、.env、dist 自身。
打包结束会校验关键文件是否齐全，缺文件直接报错退出（避免上传后起不来）。
"""

import re
import shutil
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
TARGET = DIST / "mtpan-server"

INCLUDE_FILES = [
    "app.py", "config.py", "db.py", "timetable.py",
    "import_schedule_pdf.py", "seed_demo.py",
    "requirements.txt", "README.md", "DEPLOY.md", "LICENSE",
    "pack_deploy.py", ".gitignore", "start.bat", "stop.bat",
]
INCLUDE_DIRS = ["api", "static", "templates", "tests", "data", "uploads"]

EXCLUDE_DIRS = {".venv", "__pycache__", ".git", ".idea", "logs", "dist",
                ".shots", ".chrome-profile", ".probe-profile", "node_modules", ".pytest_cache"}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".log", ".sqlite3-wal", ".sqlite3-shm"}
EXCLUDE_NAMES = {"_ui_probe.html", ".env", ".env.example"}
EXCLUDE_PREFIX = ("_",)  # 临时脚本 _stats.py 之类
KEEP_PREFIX = {"__init__.py"}  # 但包初始化文件必须留：少了它 api/ 会变成命名空间包，启动即 ImportError

REQUIRED = [
    "app.py", "config.py", "db.py", "timetable.py",
    "api/__init__.py", "api/common.py", "api/admin_api.py", "api/targets.py",
    "static/js/app.js", "static/js/pages.js", "static/js/admin.js",
    "static/js/views/index.js", "static/js/views/dashboard.js",
    "static/css/base.css", "static/css/components.css", "static/css/views.css",
    "templates/base.html", "templates/_icons.html", "templates/_single.html", "templates/admin.html",
    "requirements.txt",
]


def keep(path: Path, base: Path) -> bool:
    relative = path.relative_to(base)
    if any(part in EXCLUDE_DIRS for part in relative.parts):
        return False
    if path.name in EXCLUDE_NAMES or path.suffix in EXCLUDE_SUFFIX:
        return False
    # templates/ 下的 _icons.html、_single.html 是正式模板，必须保留
    if relative.parts and relative.parts[0] == "templates":
        return True
    if path.name.startswith(EXCLUDE_PREFIX) and path.name not in KEEP_PREFIX:
        return False
    if path.name.endswith(".zip"):
        return False
    return True


def sanitize_config(path: Path) -> bool:
    """把包内 config.py 的后台口令清空：服务器首次启动会自动生成一个自己的。

    本机 config.py 里已经生成的口令不外传，避免"同一个口令满地跑"。
    """
    text = path.read_text(encoding="utf-8")
    updated = re.sub(r'ADMIN_TOKEN\s*=\s*(["\']).*?\1',
                     'ADMIN_TOKEN = ""  # 留空：首次启动会自动生成并写回这里', text, count=1)
    if updated != text:
        path.write_text(updated, encoding="utf-8")
        return True
    return False


def main():
    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    copied = []
    for name in INCLUDE_FILES:
        source = ROOT / name
        if source.exists():
            shutil.copy2(source, TARGET / name)
            copied.append(TARGET / name)
        else:
            print("  跳过（不存在）：%s" % name)

    for name in INCLUDE_DIRS:
        source = ROOT / name
        if not source.is_dir():
            print("  跳过（不存在）：%s/" % name)
            continue
        for path in sorted(source.rglob("*")):
            if path.is_dir() or not keep(path, ROOT):
                continue
            destination = TARGET / path.relative_to(ROOT)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            copied.append(destination)

    for name in ("uploads", "data"):
        (TARGET / name).mkdir(exist_ok=True)

    if sanitize_config(TARGET / "config.py"):
        print("  已清空包内的 ADMIN_TOKEN（服务器首次启动会自动生成自己的口令）")

    missing = [name for name in REQUIRED if not (TARGET / name).exists()]
    if missing:
        print("\n打包失败：以下关键文件不在包里 ->")
        for name in missing:
            print("    %s" % name)
        raise SystemExit(1)

    zip_path = DIST / "mtpan-server.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(TARGET.rglob("*")):
            if path.is_file():
                archive.write(path, Path("mtpan-server") / path.relative_to(TARGET))

    lines = ["mtpan-server 部署包文件清单（%s）" % date.today().isoformat(), ""]
    total = 0
    for path in sorted(copied):
        size = path.stat().st_size
        total += size
        lines.append("%9.1f KB  %s" % (size / 1024, path.relative_to(TARGET).as_posix()))
    lines += [
        "",
        "共 %d 个文件，%.2f MB（未压缩）" % (len(copied), total / 1024 / 1024),
        "压缩包：dist/mtpan-server.zip（%.2f MB）" % (zip_path.stat().st_size / 1024 / 1024),
        "不含 .venv / pip 包 / 缓存 / 日志；已校验关键文件齐全。",
    ]
    (DIST / "文件清单.txt").write_text("\n".join(lines), encoding="utf-8")

    print("\n".join(lines[-5:]))
    print("\n包内顶层：")
    for item in sorted(TARGET.iterdir()):
        print("  %s %s" % ("[目录]" if item.is_dir() else "[文件]", item.name))


if __name__ == "__main__":
    main()
