# 研途面板 · Mtpan

[![Live demo](https://img.shields.io/badge/demo-GitHub%20Pages-3a63c8)](https://rainycrew.github.io/mtpan/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Flask 3.x](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
[![Latest release](https://img.shields.io/github/v/release/Rainycrew/mtpan?display_name=tag)](https://github.com/Rainycrew/mtpan/releases)

> 把个人状态、通知、课表、考试、待办、论文、项目与考研目标，收进一个安静、快速的自托管学习工作台。  
> A calm, self-hosted study & research workspace for your status, notices, timetable, exams, todos, papers, projects and graduate-school targets.

[中文](#中文) · [English](#english)

**在线演示 / Live demo:** <https://rainycrew.github.io/mtpan/> — GitHub Pages 只读静态演示，全部使用虚构示例数据。

![研途面板仪表盘 · Mtpan dashboard](docs/screenshots/dashboard.png)

---

## 中文

### 在线演示

<https://rainycrew.github.io/mtpan/> 是由 **GitHub Pages** 托管的只读静态演示。它直接复用前台页面与样式，使用 `seed_demo.py` 生成的虚构数据；可以切换所有模块、筛选、搜索和展开通知，但写操作不会保存。

- 托管方式：GitHub Pages，来源 `main` 分支的 `/docs` 目录。
- 修改演示数据或前台后重新生成：`python scripts/build_pages_demo.py`（只使用临时演示库，不读取或发布真实数据库）。

### 它能做什么

- **仪表盘**：个人状态、今日课表、最近考试、待办、论文与目标院校一屏速览。
- **通知中心**：文本 / 链接 / 附件 / 图片 / PDF 正文内嵌预览，支持置顶、搜索与筛选。
- **课表**：按教学周和单双周过滤，支持连堂、周次区间、冲突检测、今日时间轴与移动端布局。
- **考试节点**：倒计时、进行中 / 已完成状态、按时间排序。
- **待办清单**：快速添加、勾选、清除已完成、搜索。
- **论文进度**：选题 → 开题 → 初稿 → 修改 → 定稿五阶段看板与进度统计。
- **在做项目**：进度条、角色、起止日期、相关链接、状态分组。
- **考研目标**：冲刺 / 稳妥 / 保底分档、城市、考试日期与倒计时。
- **后台管理**：独立的 `/admin` 界面，所有模块可视化管理（增删改查）；发布后前台仍保持只读。
- **细节**：原生 HTML + CSS + ES Modules，无构建步骤；零第三方前端依赖；适配桌面与手机；尊重 `prefers-reduced-motion`。

### 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.9+、Flask 3.x |
| 数据 | SQLite 3（WAL、外键、参数化查询） |
| 前端 | 原生 HTML / CSS / JavaScript（ES Modules，无构建工具） |
| 可选依赖 | `pypdf`（仅导入教务课表 PDF 时使用） |

### 本地运行

```bash
git clone <your-repo-url> mtpan
cd mtpan

python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt

# 可选：写入一份完全虚构的演示数据（不含任何真实个人信息）
python seed_demo.py --force

python app.py
```

启动后：

- 前台（只读展示）：<http://127.0.0.1:5000>
- 后台（数据管理）：<http://127.0.0.1:5001/admin>

首次启动会自动建表。`config.py` 的 `ADMIN_TOKEN` 留空时会自动生成随机后台口令并写回本文件（终端也会打印）；本仓库**不包含任何真实口令、账号或个人数据**。

也可以只启动其中一个端口：

```bash
python app.py public              # 仅前台只读站点
python app.py admin               # 仅后台
python app.py --port=8000 --admin-port=8001
python app.py --host=127.0.0.1 --admin-host=127.0.0.1   # 仅本机访问
```

Windows 下也可以使用 `start.bat` / `stop.bat`。

### 演示数据

仓库自带的 `seed_demo.py` 会生成完全虚构的示例数据：示例课程、示例教师、示例大学和占位链接。它不是任何人的真实课表、成绩、论文或个人档案。

```bash
python seed_demo.py --force   # 清空业务表后写入演示数据
python seed_demo.py --clear   # 只清空业务表
```

不要提交自己的 `data/` 和 `uploads/`：`.gitignore` 已默认忽略数据库、上传附件、日志与本地配置。默认数据库位于 `data/mtpan.sqlite3`，首次运行自动创建。

### 主要配置（`config.py`）

| 配置 | 默认 | 说明 |
|---|---|---|
| `HOST` / `PORT` | `0.0.0.0` / `5000` | 前台只读展示监听地址与端口 |
| `ADMIN_HOST` / `ADMIN_PORT` | `0.0.0.0` / `5001` | 后台管理监听地址与端口 |
| `ADMIN_TOKEN` | 空 | 后台口令；留空且后台监听公网时会自动生成随机口令。生产环境请设置强口令，**不要提交真实口令** |
| `DATABASE` | `data/mtpan.sqlite3` | SQLite 数据库路径 |
| `UPLOAD_FOLDER` | `uploads/` | 附件保存目录 |
| `MAX_UPLOAD_MB` | `12` | 单个上传大小上限 |
| `SEMESTER_START` / `SEMESTER_WEEKS` | 空 / `20` | 学期第一周周一、总周数（也可以在后台「学期设置」修改） |
| `PERIOD_TIMES` | 空（使用内置 12 节作息） | 自定义每节课起止时间 |
| `DEBUG` | `False` | 生产环境保持 `False` |

完整的配置说明、Nginx/HTTPS 反向代理与 systemd 示例见 [DEPLOY.md](DEPLOY.md)。

### 安全模型

- **前台只读由服务端保证**：前台端口没有 `/admin` 和 `/api/admin/*` 路由，所有非 GET 写请求返回 `403 read_only`，页面中也没有后台入口。
- **后台口令**：写接口需要 `X-Admin-Token`；后台页面把口令存在浏览器 `localStorage`。适用个人自托管场景，不适合多用户/RBAC。
- 生产环境请使用 HTTPS 反向代理，并只让反向代理访问绑在 `127.0.0.1` 的后台端口。
- 附件上传有扩展名白名单；请求体、错误信息与 SQL 都做了收敛与参数化。
- 本项目为单用户设计，不提供账号体系。请自行备份 `data/` 与 `uploads/`。

### 测试

```bash
python tests/smoke_test.py          # 161 项 API 冒烟断言（需先启动服务，打 5001 / 5000）
python tests/security_check.py      # 31 项权限模型检查（无需启动服务）
python tests/api_call_check.py      # 静态检查函数调用参数名
node   tests/import_lint.mjs        # 前端「用了没导入」检查
node   tests/module_link_check.mjs  # 前端 ES 模块链接自检
python tests/ui_probe.py            # 102 项真实浏览器交互检查（需先启动服务 + Chrome/Edge）
```

接口、前端交互与权限的更多细节见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

### 目录结构

```text
mtpan/
├─ app.py                  # Flask 入口：双端口、路由、错误处理、权限守卫
├─ config.py               # 端口、监听地址、后台口令、上传与业务参数
├─ db.py / timetable.py    # SQLite 连接/迁移，作息与教学周计算
├─ api/                    # 各模块 REST API（CRUD、仪表盘、设置、上传）
├─ static/                 # 原生 CSS / ES Modules 前端
├─ templates/              # Jinja 页面模板与图标
├─ tests/                  # API 冒烟、安全检查、前端链接检查、UI 真实点击探针
├─ seed_demo.py            # 可选的虚构演示数据
├─ import_schedule_pdf.py  # 教务课表 PDF 导入脚本（可选）
├─ scripts/build_pages_demo.py  # 生成 GitHub Pages 静态演示
├─ docs/                   # GitHub Pages 只读演示（index.html + 静态资源）、架构与截图
├─ DEPLOY.md               # 双语部署指南
└─ uploads/ · data/        # 运行时文件（已被 .gitignore 忽略）
```

### 参与贡献

欢迎提交 Issue 和 Pull Request。参与前请阅读 [贡献指南](CONTRIBUTING.md) 和 [行为准则](CODE_OF_CONDUCT.md)；安全问题请按 [安全策略](SECURITY.md) 私下报告；无障碍相关反馈与说明见 [无障碍说明](ACCESSIBILITY.md)。

### License

[MIT](LICENSE) © 2026 mtpan contributors

---

## English

### Live demo

<https://rainycrew.github.io/mtpan/> is a **read-only static demo hosted on GitHub Pages**. It reuses the public pages and styles with fictional data generated by `seed_demo.py`. Every module, filter, search and notification can be explored, but writes are not persisted.

- Hosting: GitHub Pages, source `main` branch → `/docs` folder.
- Rebuild after changing the demo or public frontend: `python scripts/build_pages_demo.py` (uses a throwaway demo DB; never reads or publishes the real database).

### What it does

- **Dashboard** — status, today's timetable, upcoming exams, pending todos, paper progress and target schools at a glance.
- **Notifications** — text / link / file / image / inline PDF preview, pinning, search and filtering.
- **Timetable** — teaching-week and odd/even-week filtering, multi-period blocks, week ranges, conflict detection, today's agenda and mobile layout.
- **Exams** — countdowns, status tracking, chronological ordering.
- **Todos** — quick add, toggle, clear completed, search.
- **Papers** — five-stage progress board (topic → proposal → draft → revision → final) with statistics.
- **Projects** — progress bars, role, date range, links and status grouping.
- **Graduate-school targets** — reach / match / safe tiers, city, exam date and countdown.
- **Admin** — a separate `/admin` workspace to create, edit, delete and search every module; the public port remains read-only.
- **Craft** — native HTML + CSS + ES Modules, no build step, no third-party frontend dependencies, responsive layout and `prefers-reduced-motion` support.

### Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.9+, Flask 3.x |
| Storage | SQLite 3 (WAL, foreign keys, parameterized SQL) |
| Frontend | Vanilla HTML / CSS / JavaScript (ES Modules, no bundler) |
| Optional | `pypdf` (only for importing timetable PDFs) |

### Run locally

```bash
git clone <your-repo-url> mtpan
cd mtpan

python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt

# Optional: load fictional demo data (contains no real personal information)
python seed_demo.py --force

python app.py
```

Then open:

- Public read-only site: <http://127.0.0.1:5000>
- Admin console: <http://127.0.0.1:5001/admin>

The database schema is created on first start. If `ADMIN_TOKEN` in `config.py` is empty, a random admin token is generated on first public launch, printed in the terminal and written back to `config.py`. This repository contains **no real passwords, accounts or personal data**.

Single-port modes and overrides:

```bash
python app.py public              # public read-only site only
python app.py admin               # admin only
python app.py --port=8000 --admin-port=8001
python app.py --host=127.0.0.1 --admin-host=127.0.0.1   # loopback only
```

On Windows you can also use `start.bat` / `stop.bat`.

### Demo data

`seed_demo.py` generates clearly fictional sample content: sample courses, sample teachers, sample universities and placeholder links. It is not anyone's real timetable, grades, papers or profile.

```bash
python seed_demo.py --force   # clear business tables, then load demo data
python seed_demo.py --clear   # just clear business tables
```

Do **not** commit your `data/` or `uploads/`: `.gitignore` already ignores the SQLite database, attachments, logs and local config. The default database path is `data/mtpan.sqlite3` and is created on first run.

### Configuration (`config.py`)

| Setting | Default | Purpose |
|---|---|---|
| `HOST` / `PORT` | `0.0.0.0` / `5000` | Public read-only site bind address and port |
| `ADMIN_HOST` / `ADMIN_PORT` | `0.0.0.0` / `5001` | Admin bind address and port |
| `ADMIN_TOKEN` | empty | Admin token. When empty on a public bind, a random token is generated. Set a strong token in production and **never commit it** |
| `DATABASE` | `data/mtpan.sqlite3` | SQLite database path |
| `UPLOAD_FOLDER` | `uploads/` | Attachment folder |
| `MAX_UPLOAD_MB` | `12` | Per-file upload limit |
| `SEMESTER_START` / `SEMESTER_WEEKS` | empty / `20` | Semester Monday and total weeks (also editable in the admin UI) |
| `PERIOD_TIMES` | empty (built-in 12 periods) | Custom period start/end times |
| `DEBUG` | `False` | Keep `False` in production |

See [DEPLOY.md](DEPLOY.md) for the bilingual deployment guide (systemd, Nginx, HTTPS, backups).

### Security model

- **Read-only is enforced server-side.** The public port does not register `/admin` or `/api/admin/*`; every non-GET request returns `403 read_only`; there is no admin entry point in public pages.
- **Admin token.** Write APIs require `X-Admin-Token`. The admin page stores the token in browser `localStorage`. It is designed for a single-owner self-hosted setup, not multi-user RBAC.
- In production, use HTTPS via a reverse proxy and bind the admin port to `127.0.0.1`.
- Uploads are checked against an extension allowlist; SQL is parameterized and error messages are sanitized.
- Back up `data/` and `uploads/` yourself.

### Tests

```bash
python tests/smoke_test.py          # 161 API smoke assertions (server must be running; hits 5001 / 5000)
python tests/security_check.py      # 31 permission-model checks (no server required)
python tests/api_call_check.py      # static check of function-call argument names
node   tests/import_lint.mjs        # frontend "used but not imported" check
node   tests/module_link_check.mjs  # ES module link check
python tests/ui_probe.py            # 102 real-browser interaction checks (server + Chrome/Edge required)
```

Architecture and API notes: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Repository layout

```text
mtpan/
├─ app.py                  # Flask entry: two ports, routes, errors, auth guard
├─ config.py               # ports, bind addresses, admin token, upload and business settings
├─ db.py / timetable.py    # SQLite helpers/migrations, periods and teaching-week math
├─ api/                    # REST APIs (CRUD, dashboard, settings, uploads)
├─ static/                 # vanilla CSS / ES Modules frontend
├─ templates/              # Jinja templates and icon sprite
├─ tests/                  # API smoke, security, import/link checks, browser UI probe
├─ seed_demo.py            # optional fictional demo data
├─ import_schedule_pdf.py  # optional university timetable PDF importer
├─ scripts/build_pages_demo.py  # builds the GitHub Pages static demo
├─ docs/                   # GitHub Pages read-only demo (index.html + assets), docs & screenshot
├─ DEPLOY.md               # bilingual deployment guide
└─ uploads/ · data/        # runtime files (gitignored)
```

### Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md) first. Report security issues privately per [SECURITY.md](SECURITY.md); see [ACCESSIBILITY.md](ACCESSIBILITY.md) for accessibility notes and feedback.

### License

[MIT](LICENSE) © 2026 mtpan contributors
