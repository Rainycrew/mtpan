# 参与贡献 · Contributing to Mtpan

感谢你愿意改进研途面板！无论是报告问题、修正文档、改进界面还是提交代码，都欢迎。  
Thanks for helping improve Mtpan — bug reports, docs fixes, UI polish and code contributions are all welcome.

请先阅读 [行为准则](CODE_OF_CONDUCT.md)。参与本项目即表示你同意遵守它。  
Please read the [Code of Conduct](CODE_OF_CONDUCT.md) first. By participating, you agree to follow it.

---

## 中文

### 报告问题

- 先搜索 [已有 Issues](https://github.com/Rainycrew/mtpan/issues)，确认不是重复问题。
- 使用仓库自带的 **Bug report** 或 **Feature request** 模板；尽量写清楚复现步骤、预期和实际结果，以及系统、浏览器、Python 版本。
- **安全漏洞不要发公开 Issue**，请按 [SECURITY.md](SECURITY.md) 私下报告。
- 提交日志或截图前，请先移除真实姓名、令牌、密钥、个人数据库、上传附件和其他隐私信息。

### 本地开发

需要 Python 3.9+。运行时只依赖 Flask，PDF 导入脚本另需 pypdf。

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt

# 可选的虚构演示数据（不要用真实数据库或附件来提交/截图）
python seed_demo.py --force
python app.py
```

- 公开前台：`http://127.0.0.1:5000`，后台：`http://127.0.0.1:5001/admin`
- `config.py` 是唯一配置入口；`ADMIN_TOKEN` 留空时，首次公网启动会随机生成口令。**不要提交真实口令。**
- `data/`、`uploads/`、日志和 `.venv/` 已被 `.gitignore` 忽略。`seed_demo.py` 只生成虚构数据。

### 测试

在项目根目录启动一套仅本机测试服务后运行：

```bash
python app.py --host=127.0.0.1 --admin-host=127.0.0.1 --port=5100 --admin-port=5101
python tests/smoke_test.py http://127.0.0.1:5101 http://127.0.0.1:5100
python tests/security_check.py
python tests/api_call_check.py
node tests/import_lint.mjs
node tests/module_link_check.mjs
python tests/ui_probe.py http://127.0.0.1:5101 http://127.0.0.1:5100   # 需要 Chrome/Edge
```

冒烟/UI 测试会创建并清理临时记录，请只对本地或临时数据库运行。提交前至少运行与你的改动相关的检查，并在 PR 中写明结果。

### 代码约定

- 后端保持「Flask + 标准库 + SQLite」的轻量栈；前端是原生 ES Modules，**不需要 npm 构建**，请勿引入框架/打包器。
- API 沿用统一响应结构 `{ok, data, meta}` / `{ok, error}`；新增写接口必须同时通过公开只读与后台口令守卫。
- 更新可选文本字段时使用 `api.common.text_or_existing(...)`，区分「未提交」与「明确清空」；搜索参数使用 `like_pattern()` 并配合 `LIKE ... ESCAPE '~'`。
- 迁移写在 `db.py::init_db()` 内并保持幂等；不要提交生成的数据库或真实附件。
- 新界面要保持响应式、键盘可操作、可见焦点、`prefers-reduced-motion` 支持；改动无障碍行为时在 PR 中说明验证方式。
- 不要伪造测试结果；未运行的检查请明确标记为未运行。

### 提交 Pull Request

1. Fork 并创建主题分支，例如 `fix/clear-optional-field`、`docs/contributing`。
2. 一次 PR 尽量只解决一个问题；小而清楚的改动更容易审阅。
3. 说明改了什么、为什么需要、如何验证，并关联相关 Issue。
4. 检查没有包含 `data/`、`uploads/`、日志、真实口令或其他敏感信息。

发布说明与版本见 [Releases](https://github.com/Rainycrew/mtpan/releases)。维护者是个人志愿者，回复时间可能不完全及时，感谢理解。

---

## English

### Reporting issues

- Search [existing Issues](https://github.com/Rainycrew/mtpan/issues) first.
- Use the **Bug report** or **Feature request** template. Include reproduction steps, expected vs. actual behavior, OS/browser and Python version.
- **Do not report security vulnerabilities in a public issue** — follow [SECURITY.md](SECURITY.md).
- Remove real names, tokens, secrets, personal databases, uploaded attachments and other private details from logs and screenshots before posting.

### Local development

Requires Python 3.9+. The app only needs Flask at runtime; `pypdf` is only used by the optional timetable-PDF importer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt

# Optional fictional demo data (never use real data for screenshots or commits)
python seed_demo.py --force
python app.py
```

- Public read-only site: `http://127.0.0.1:5000`; admin: `http://127.0.0.1:5001/admin`.
- `config.py` is the single configuration entry point. If `ADMIN_TOKEN` is empty, a random token is generated on first public launch. **Never commit a real token.**
- `data/`, `uploads/`, logs and `.venv/` are gitignored. `seed_demo.py` generates fictional data only.

### Tests

Start a local-only test instance from the repository root, then run:

```bash
python app.py --host=127.0.0.1 --admin-host=127.0.0.1 --port=5100 --admin-port=5101
python tests/smoke_test.py http://127.0.0.1:5101 http://127.0.0.1:5100
python tests/security_check.py
python tests/api_call_check.py
node tests/import_lint.mjs
node tests/module_link_check.mjs
python tests/ui_probe.py http://127.0.0.1:5101 http://127.0.0.1:5100   # Chrome/Edge required
```

Smoke/UI tests create and clean up their own temporary records. Run them against a local or throwaway database only, and report which checks you ran in your PR.

### Code conventions

- Keep the backend lightweight: Flask + Python standard library + SQLite. The frontend is vanilla ES Modules with **no npm build step**; please do not add a framework or bundler.
- Keep the unified API envelope (`{ok, data, meta}` / `{ok, error}`). New write routes must respect both the public read-only guard and the admin token guard.
- Updating optional text fields must use `api.common.text_or_existing(...)` so "not sent" and "explicitly cleared" stay distinct. Search helpers use `like_pattern()` with `LIKE ... ESCAPE '~'`.
- Put idempotent migrations in `db.py::init_db()`. Never commit a real database or uploaded attachments.
- UI changes should remain responsive, keyboard-operable, with visible focus and `prefers-reduced-motion` support. Mention how accessibility behavior was checked.
- Do not invent test results; say clearly which checks were not run.

### Pull requests

1. Fork the repository and create a focused branch, e.g. `fix/clear-optional-field`.
2. Keep one PR focused on one problem; small, readable changes are easier to review.
3. Explain what changed, why, how it was verified, and link related issues.
4. Make sure `data/`, `uploads/`, logs, real tokens and other private information are not included.

See [Releases](https://github.com/Rainycrew/mtpan/releases) for release notes. This is a volunteer-maintained personal project; response times may vary.
