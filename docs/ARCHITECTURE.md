# 架构说明 · Architecture Notes

> Bilingual overview of how Mtpan is put together. 中英双语架构说明。

## 1. 请求流 · Request flow

```text
Browser (public pages, read-only)
        │  GET /api/...
        ▼
Flask app · role="public"  ──►  SQLite data/mtpan.sqlite3
        ▲
        │  reads/writes (POST · PUT · PATCH · DELETE)

Browser (/admin, admin token) ──► Flask app · role="admin" ──► SQLite
                                   │
                                   └─ static uploads → uploads/
```

`app.py::create_app(role=...)` builds two WSGI apps from the same codebase:

- `role="public"` (default port `5000`) — display pages and GET APIs only. Non-GET requests are rejected with `403 read_only`; `/admin` and `/api/admin/*` are not registered at all.
- `role="admin"` (default port `5001`) — all APIs plus `/admin`, `/admin/<module>` pages. Write APIs are protected by a token or loopback rule.

The two processes share one SQLite database. WAL mode and `busy_timeout` keep concurrent reads/writes comfortable for a personal site.

## 2. 后端模块 · Backend modules

| File | Responsibility |
|---|---|
| `app.py` | Flask factory, blueprint registration, static pages, error envelopes, before-request guards |
| `config.py` | Single-place configuration: ports, hosts, admin token, uploads, periods, semester defaults |
| `db.py` | Connection lifecycle, schema creation/migrations, query helpers, row serialization |
| `timetable.py` | 12-period default schedule, current period, teaching-week and odd/even-week math |
| `api/common.py` | Unified response envelope, input validation helpers (`as_text`, `as_int`, `as_date`, …), auth helpers |
| `api/status.py` | Current personal status card |
| `api/notifications.py` | Notice CRUD, pin, search, type-specific validation |
| `api/schedule.py` | Course CRUD, period spans, week range/parity, conflict detection |
| `api/exams.py` | Exam CRUD, computed countdown and display state |
| `api/todos.py` | Todo CRUD, toggle, clear completed |
| `api/papers.py` | Paper CRUD and stage statistics |
| `api/projects.py` | Project CRUD and progress statistics |
| `api/targets.py` | Graduate-school target CRUD and tier statistics |
| `api/dashboard.py` | One aggregate endpoint for the dashboard |
| `api/settings_api.py` | Semester start, student display name, week context |
| `api/uploads.py` | Whitelisted uploads, download/delete, legacy filename compatibility |
| `api/admin_api.py` | Admin session probe and summary page data (admin role only) |

All API responses use one envelope:

```json
// success
{ "ok": true, "data": { }, "meta": { } }
// failure
{ "ok": false, "error": { "code": "invalid_field", "message": "…" } }
```

HTTP errors on `/api/*` (400/401/403/404/405/413/500) are JSON as well.

## 3. 数据模型 · Data model

Main tables: `user_status`, `notifications`, `schedule`, `exams`, `todos`, `papers`, `projects`, `targets`, `settings`.

- Timestamps are stored as local-naive timestamp strings and serialized to ISO-8601 by helpers such as `db.iso()`.
- Optional text fields may be `NULL`; edit APIs distinguish "field omitted" from "field explicitly cleared".
- `settings` is a simple key/value table (`student_name`, `semester_start`).
- `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON` are set per connection.

Schema and incremental migrations live in `db.py::init_db()`; the app creates `data/` and the SQLite file automatically on first run.

## 4. 前端 · Frontend

```text
static/js/
├─ app.js        # public SPA shell (hash routes, read-only views)
├─ pages.js      # standalone public pages (/notifications, /schedule, …)
├─ admin.js      # admin shell: token lock screen, sidebar, module router
├─ core/
│  ├─ api.js     # fetch wrapper, admin token header, unified errors
│  ├─ dom.js     # tiny DOM builder (`html` tagged template, `$`, icons, stagger)
│  ├─ format.js  # dates, relative time, numbers
│  ├─ shell.js   # public shell helpers (theme/toast/scroll)
│  └─ ui.js      # modal / form builder / segmented filter / empty states
└─ views/        # 8 feature views shared by public pages and admin
```

Each view exports `mount(root, { admin })`. The same code renders either read-only cards for the public shell or edit/delete controls in the admin shell. All dynamic text is escaped by the DOM builder; templates never concatenate untrusted HTML.

## 5. 鉴权与权限 · Authentication & access control

- `ADMIN_TOKEN` configured → every write request to the admin role needs an `X-Admin-Token` header matching it with `secrets.compare_digest`.
- `ADMIN_TOKEN` empty + admin host is loopback → only loopback clients may write (`loopback` mode).
- `ADMIN_TOKEN` empty + admin host is public → first launch generates a random token and writes it back to `config.py`, preventing an unprotected public admin panel.
- The admin page stores the token in `localStorage`; a wrong token clears it and shows the lock screen again. There are no accounts, roles or cookie sessions: this is intentionally a single-owner tool.

## 6. 文件与导入 · Files & timetable import

- Uploads live under `UPLOAD_FOLDER` (default `uploads/`) and are served by `GET /api/uploads/<name>`.
- The uploader keeps Chinese filenames readable, enforces an extension allowlist and a per-file size limit (`MAX_UPLOAD_MB`).
- `import_schedule_pdf.py` is optional. It reads the text layer of a university timetable PDF, detects weekdays/periods, and writes schedule rows plus semester settings. Use `--dry-run` before applying.
- Keep `uploads/` private: notices and papers can reference personal documents.

## 7. 测试 · Tests

| Command | What it covers |
|---|---|
| `python tests/smoke_test.py` | 161 HTTP assertions against a running public + admin server; cleans up its own temporary records and restores status |
| `python tests/security_check.py` | 31 assertions with Flask test clients: token / loopback / public read-only roles |
| `python tests/api_call_check.py` | Static check that helper argument names exist |
| `node tests/import_lint.mjs` | Frontend modules: no used-but-not-imported symbols |
| `node tests/module_link_check.mjs` | ES module import links are valid |
| `python tests/ui_probe.py` | 102 real-browser clicks in headless Chrome/Edge: create/edit forms, admin UI, public pages, no admin leaks |

Tests use temporary records / temporary databases and never require real personal data. Run browser probes against a local test instance.

## 8. 设计约定 · Conventions

- Pure Python standard library except Flask and optional pypdf.
- No npm packages, no bundler, no external CDN at runtime.
- Keep configuration in `config.py` (the app intentionally avoids `.env` files); never commit real tokens or data.
- API errors are calm, user-facing and contain no stack traces or SQL.
- New text fields on update use `api.common.text_or_existing(payload, key, label, max_len, current=…)` so clearing a field actually clears it.
- Search uses `api.common.like_pattern()` plus `LIKE ? ESCAPE '~'` so `%` / `_` stay literal.
