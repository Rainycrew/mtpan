#!/usr/bin/env python3
"""Build the GitHub Pages static demo in docs/ from fictional seed data.

This never reads or publishes the real local database. It creates a throwaway
SQLite database, loads seed_demo.py, renders the read-only public pages and
snapshots their GET JSON responses as static fixtures.

Usage:
    python scripts/build_pages_demo.py

Then commit docs/ and make sure GitHub Pages is set to "main" / "/docs".
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

PAGES = [
    ("/", "index.html"),
    ("/notifications", "notifications.html"),
    ("/schedule", "schedule.html"),
    ("/exams", "exams.html"),
    ("/todos", "todos.html"),
    ("/papers", "papers.html"),
    ("/projects", "projects.html"),
    ("/targets", "targets.html"),
]

ENDPOINTS = [
    "dashboard",
    "notifications",
    "schedule",
    "exams",
    "todos",
    "papers",
    "projects",
    "targets",
]

DEMO_BAR = """<div class="gh-demo-bar" role="note">
  <span><strong>GitHub Pages 静态演示</strong> · 只读 · 示例数据，写操作不会保存</span>
  <a href="https://github.com/Rainycrew/Mtpan-" target="_blank" rel="noopener">View source ↗</a>
</div>"""

DEMO_CSS = """.gh-demo-bar {
  display: flex; align-items: center; justify-content: center; gap: 8px 18px;
  flex-wrap: wrap; padding: 8px 16px; background: #1b1b1a; color: #f6f6f4;
  font: 500 12px/1.6 "Inter", "Noto Sans SC", "Microsoft YaHei", sans-serif;
  letter-spacing: .01em;
}
.gh-demo-bar strong { color: #fff; font-weight: 650; }
.gh-demo-bar a { color: #d9e5ff; text-decoration: underline; text-underline-offset: 2px; }
.gh-demo-bar a:hover { color: #fff; }
"""

DEMO_SHIM = r"""/* GitHub Pages static-demo fetch shim: read-only fixtures, no backend. */
(() => {
  window.__MTPAN_STATIC_DEMO__ = true;
  const realFetch = window.fetch.bind(window);
  const endpoints = new Set([
    'dashboard', 'notifications', 'schedule', 'exams',
    'todos', 'papers', 'projects', 'targets',
  ]);
  window.fetch = (input, init = {}) => {
    const raw = typeof input === 'string' ? input : (input && input.url) || '';
    try {
      const url = new URL(raw, window.location.href);
      if (url.origin === window.location.origin && url.pathname.startsWith('/api/')) {
        const name = url.pathname.slice('/api/'.length).replace(/\/+$/, '');
        if (endpoints.has(name) && (!init.method || init.method.toUpperCase() === 'GET')) {
          const fixture = new URL(`demo-data/${name}.json`, document.baseURI).href;
          return realFetch(fixture, { ...init, cache: 'no-store' });
        }
        return Promise.resolve(new Response(JSON.stringify({
          ok: false,
          error: { code: 'static_demo_read_only', message: 'GitHub Pages 静态演示为只读快照，写操作不会保存。' },
        }), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } }));
      }
    } catch (error) {
      /* Fall through to the real fetch for anything unexpected. */
    }
    return realFetch(input, init);
  };
})();
"""


def rewrite_html(html: str, filename: str) -> str:
    # Static assets live under docs/static, next to the generated pages.
    html = html.replace('="/static/', '="static/')
    # Multi-page navigation inside a GitHub Pages project sub-path (/Mtpan-/).
    for route, target in PAGES:
        html = html.replace('href="%s"' % route, 'href="%s"' % target)
    # The dashboard is normally the SPA home page; in the static demo every
    # page is a standalone document using the same pages.js shell.
    if filename == "index.html":
        html = html.replace('src="static/js/app.js"', 'src="static/js/pages.js"')
        if 'src="static/js/pages.js"' not in html:
            raise RuntimeError("dashboard template no longer uses app.js as expected")
    html = html.replace(
        "</head>",
        '  <link rel="stylesheet" href="static/css/demo.css" />\n</head>',
        1,
    )
    html, count = re.subn(
        r"(<body[^>]*>)",
        lambda match: match.group(1) + "\n" + DEMO_BAR,
        html,
        count=1,
    )
    if count != 1:
        raise RuntimeError("could not inject demo banner into " + filename)
    html = html.replace(
        "</body>",
        '  <script src="static/js/pages-demo.js"></script>\n</body>',
        1,
    )
    return html


def main() -> int:
    # Point the app at a throwaway DB before importing it (config is plain
    # Python, so setting the class attributes first is enough).
    sys.path.insert(0, str(ROOT))
    import config

    temp_dir = Path(tempfile.mkdtemp(prefix="mtpan-pages-demo-"))
    db_path = temp_dir / "demo.sqlite3"
    config.Config.DATABASE = str(db_path)
    config.Config.UPLOAD_FOLDER = str(temp_dir / "uploads")
    config.Config.ADMIN_TOKEN = ""
    config.Config.DEBUG = False

    try:
        import seed_demo

        with seed_demo.app.app_context():
            seed_demo.clear_all()
            seed_demo.seed()

        from app import create_app

        public = create_app(role="public")
        client = public.test_client()

        DEMO_DATA = DOCS / "demo-data"
        STATIC_OUT = DOCS / "static"
        if STATIC_OUT.exists():
            shutil.rmtree(STATIC_OUT)
        shutil.copytree(ROOT / "static", STATIC_OUT)
        if DEMO_DATA.exists():
            shutil.rmtree(DEMO_DATA)
        DEMO_DATA.mkdir(parents=True)

        # Demo pages are multi-page; make dashboard's internal links point to
        # their .html siblings instead of the Flask SPA routes.
        dash_js = STATIC_OUT / "js" / "views" / "dashboard.js"
        text = dash_js.read_text(encoding="utf-8")
        for route, target in PAGES:
            if route == "/":
                continue
            text = text.replace("'%s'" % route, "'%s'" % target)
            text = text.replace('"%s"' % route, '"%s"' % target)
        dash_js.write_text(text, encoding="utf-8")
        (STATIC_OUT / "css" / "demo.css").write_text(DEMO_CSS, encoding="utf-8")
        (STATIC_OUT / "js" / "pages-demo.js").write_text(DEMO_SHIM, encoding="utf-8")

        for endpoint in ENDPOINTS:
            response = client.get("/api/" + endpoint)
            if response.status_code != 200:
                raise RuntimeError("fixture %s returned HTTP %s" % (endpoint, response.status_code))
            payload = response.get_json()
            if not payload or not payload.get("ok"):
                raise RuntimeError("fixture %s is not a successful envelope" % endpoint)
            (DEMO_DATA / (endpoint + ".json")).write_text(
                json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8",
            )

        for route, filename in PAGES:
            response = client.get(route)
            if response.status_code != 200:
                raise RuntimeError("page %s returned HTTP %s" % (route, response.status_code))
            html = rewrite_html(response.get_data(as_text=True), filename)
            (DOCS / filename).write_text(html, encoding="utf-8")

        (DOCS / ".nojekyll").write_text("", encoding="utf-8")
        print("Built GitHub Pages static demo:")
        print("  pages:   %d html files in docs/" % len(PAGES))
        print("  assets:  docs/static/ (front-end copy + static-demo shim)")
        print("  data:    %d read-only JSON fixtures in docs/demo-data/" % len(ENDPOINTS))
        return 0
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
