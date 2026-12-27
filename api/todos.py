"""待办清单：/api/todos"""

from flask import Blueprint, request

from db import affected, execute, iso, query_all, query_one
from .common import ApiError, as_bool, as_choice, as_text, body, like_pattern, not_found, ok, search_keyword, text_or_existing

bp = Blueprint("todos", __name__)

FILTERS = ("all", "pending", "done")


def serialize(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
        "created_at": iso(row["created_at"]),
    }


def _fetch(todo_id):
    row = query_one("SELECT * FROM todos WHERE id = ?", (todo_id,))
    if row is None:
        not_found("待办")
    return row


def counts():
    row = query_one(
        "SELECT COUNT(*) AS total, SUM(CASE WHEN done = 1 THEN 1 ELSE 0 END) AS done FROM todos"
    )
    total = row["total"] or 0
    done = row["done"] or 0
    return {"total": total, "done": done, "pending": total - done}


@bp.get("/todos")
def list_todos():
    wanted = as_choice(request.args.get("filter"), "filter", FILTERS, default="all")
    keyword = search_keyword()

    where = []
    params = []
    if wanted == "pending":
        where.append("done = 0")
    elif wanted == "done":
        where.append("done = 1")
    if keyword:
        where.append("title LIKE ? ESCAPE '~'")
        params.append(like_pattern(keyword))

    sql = "SELECT * FROM todos"
    if where:
        sql += " WHERE " + " AND ".join(where)
    # 未完成在前，其次按创建时间倒序
    sql += " ORDER BY done ASC, datetime(created_at) DESC, id DESC"

    items = [serialize(row) for row in query_all(sql, tuple(params))]
    return ok(items, counts=counts(), filter=wanted)


@bp.post("/todos")
def create_todo():
    payload = body()
    title = as_text(payload.get("title"), "待办内容", max_length=160, required=True)
    done = 1 if as_bool(payload.get("done")) else 0
    new_id = execute("INSERT INTO todos (title, done) VALUES (?, ?)", (title, done))
    return ok(serialize(_fetch(new_id)), status=201)


@bp.route("/todos/<int:todo_id>", methods=["PUT", "PATCH"])
def update_todo(todo_id):
    row = _fetch(todo_id)
    payload = body()

    title = text_or_existing(payload, "title", "待办内容", 160, current=row["title"], required=True)
    if "done" in payload:
        done = 1 if as_bool(payload.get("done")) else 0
    else:
        done = row["done"]
    execute("UPDATE todos SET title = ?, done = ? WHERE id = ?", (title, done, todo_id))
    return ok(serialize(_fetch(todo_id)))


@bp.post("/todos/<int:todo_id>/toggle")
def toggle_todo(todo_id):
    row = _fetch(todo_id)
    done = 0 if row["done"] else 1
    execute("UPDATE todos SET done = ? WHERE id = ?", (done, todo_id))
    return ok(serialize(_fetch(todo_id)))


@bp.delete("/todos/completed")
def clear_completed():
    removed = affected("DELETE FROM todos WHERE done = 1")
    return ok({"removed": removed, "counts": counts()})


@bp.delete("/todos/<int:todo_id>")
def delete_todo(todo_id):
    _fetch(todo_id)
    affected("DELETE FROM todos WHERE id = ?", (todo_id,))
    return ok({"id": todo_id, "deleted": True, "counts": counts()})
