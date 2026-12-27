"""SQLite 访问层。

约定：
* 所有 SQL 一律使用参数化查询（? 占位符），绝不拼接用户输入。
* 每次请求复用一个连接，请求结束时统一提交并关闭。
* 时间统一以 UTC 写入（SQLite CURRENT_TIMESTAMP），返回给前端时转成 ISO 8601（带 Z）。
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS user_status (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    status_text TEXT NOT NULL,
    status_type TEXT DEFAULT 'default',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    type TEXT DEFAULT 'text',
    content TEXT,
    file_url TEXT,
    pinned INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_day INTEGER,
    period INTEGER,
    course TEXT,
    room TEXT,
    teacher TEXT,
    period_span INTEGER DEFAULT 1,
    week_from INTEGER DEFAULT 1,
    week_to INTEGER DEFAULT 18,
    week_parity TEXT DEFAULT 'all',
    note TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    summary TEXT,
    status TEXT DEFAULT 'active',
    progress INTEGER DEFAULT 0,
    role TEXT,
    start_date TEXT,
    due_date TEXT,
    link TEXT,
    note TEXT,
    is_public INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school TEXT NOT NULL,
    major TEXT NOT NULL,
    tier TEXT DEFAULT 'match',
    city TEXT,
    exam_date TEXT,
    note TEXT,
    link TEXT,
    is_public INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    date TEXT NOT NULL,
    status TEXT DEFAULT 'upcoming',
    note TEXT
);

CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    done INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    direction TEXT,
    topic TEXT,
    stage TEXT,
    note TEXT,
    file_url TEXT,
    is_public INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications (pinned DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_schedule_day_period ON schedule (week_day, period);
CREATE INDEX IF NOT EXISTS idx_exams_date ON exams (date);
CREATE INDEX IF NOT EXISTS idx_todos_done ON todos (done, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_papers_stage ON papers (stage, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects (status, progress DESC);
CREATE INDEX IF NOT EXISTS idx_targets_tier ON targets (tier, exam_date);
"""


def connect(database_path):
    """创建一个配置好的连接。"""
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(database_path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA busy_timeout = 5000")
    return con


def get_db():
    """获取当前请求的数据库连接。"""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(exc=None):
    """请求结束时关闭连接（读操作无需提交）。"""
    db = g.pop("db", None)
    if db is None:
        return
    try:
        if exc is None:
            db.commit()
    except sqlite3.Error:
        db.rollback()
    finally:
        db.close()


def _columns(con, table):
    # table 是代码里的常量，不存在注入风险；PRAGMA 不支持占位符
    return {row[1] for row in con.execute("PRAGMA table_info(%s)" % table)}


def migrate(con):
    """轻量增量迁移：给旧库补上后加的字段。"""
    if "updated_at" not in _columns(con, "papers"):
        con.execute("ALTER TABLE papers ADD COLUMN updated_at TIMESTAMP")
        con.execute("UPDATE papers SET updated_at = created_at WHERE updated_at IS NULL")

    schedule_columns = _columns(con, "schedule")
    if "period_span" not in schedule_columns:
        con.execute("ALTER TABLE schedule ADD COLUMN period_span INTEGER DEFAULT 1")
        con.execute("UPDATE schedule SET period_span = 1 WHERE period_span IS NULL")
    if "note" not in schedule_columns:
        con.execute("ALTER TABLE schedule ADD COLUMN note TEXT")
    if "week_from" not in schedule_columns:
        con.execute("ALTER TABLE schedule ADD COLUMN week_from INTEGER DEFAULT 1")
        con.execute("UPDATE schedule SET week_from = 1 WHERE week_from IS NULL")
    if "week_to" not in schedule_columns:
        con.execute("ALTER TABLE schedule ADD COLUMN week_to INTEGER DEFAULT 18")
        con.execute("UPDATE schedule SET week_to = 18 WHERE week_to IS NULL")
    if "week_parity" not in schedule_columns:
        con.execute("ALTER TABLE schedule ADD COLUMN week_parity TEXT DEFAULT 'all'")
        con.execute("UPDATE schedule SET week_parity = 'all' WHERE week_parity IS NULL")


def init_db(app=None):
    """建表 + 迁移（幂等）。"""
    db = get_db() if app is None else connect(app.config["DATABASE"])
    try:
        db.executescript(SCHEMA)
        migrate(db)
        db.commit()
    finally:
        if app is not None:
            db.close()


# --------------------------------------------------------------------------
# 查询助手：一律返回普通 dict / list，方便 jsonify
# --------------------------------------------------------------------------

def query_all(sql, params=()):
    rows = get_db().execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def query_one(sql, params=()):
    row = get_db().execute(sql, params).fetchone()
    return dict(row) if row is not None else None


def execute(sql, params=()):
    """执行写操作，返回 lastrowid（INSERT）或受影响行数。"""
    db = get_db()
    cur = db.execute(sql, params)
    db.commit()
    return cur.lastrowid if cur.lastrowid else cur.rowcount


def affected(sql, params=()):
    db = get_db()
    cur = db.execute(sql, params)
    db.commit()
    return cur.rowcount


# --------------------------------------------------------------------------
# 时间助手
# --------------------------------------------------------------------------

def iso(value):
    """把 SQLite 的 "YYYY-MM-DD HH:MM:SS"（UTC）转成 ISO 8601 字符串。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        text = text.replace("T", " ")
        if text.endswith("Z"):
            text = text[:-1]
        try:
            dt = datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            try:
                dt = datetime.strptime(text[:10], "%Y-%m-%d")
            except ValueError:
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
