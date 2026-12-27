"""论文模块：/api/papers

数据库里额外增加了 updated_at 字段（在原表结构上做增量迁移），用于卡片上的「更新时间」。
"""

from flask import Blueprint, request

from db import affected, execute, iso, query_all, query_one
from .common import (
    ApiError,
    PAPER_STAGES,
    as_bool,
    as_choice,
    as_int,
    as_text,
    body,
    like_pattern,
    not_found,
    ok,
    search_keyword,
    text_or_existing,
)

bp = Blueprint("papers", __name__)


def stage_index(stage):
    try:
        return PAPER_STAGES.index(stage)
    except ValueError:
        return -1


def stage_percent(stage):
    index = stage_index(stage)
    if index < 0:
        return 0
    return int(round((index + 1) * 100 / len(PAPER_STAGES)))


def serialize(row):
    stage = row["stage"] or PAPER_STAGES[0]
    return {
        "id": row["id"],
        "direction": row["direction"],
        "topic": row["topic"],
        "stage": stage,
        "stage_index": stage_index(stage),
        "stage_percent": stage_percent(stage),
        "note": row["note"],
        "file_url": row["file_url"],
        "has_attachment": bool(row["file_url"]),
        "is_public": bool(row["is_public"]),
        "created_at": iso(row["created_at"]),
        "updated_at": iso(row["updated_at"]) or iso(row["created_at"]),
    }


def stage_statistics():
    """阶段分布与整体进度，供仪表盘使用。"""
    rows = query_all("SELECT stage, COUNT(*) AS n FROM papers GROUP BY stage")
    by_stage = {stage: 0 for stage in PAPER_STAGES}
    other = 0
    for row in rows:
        stage = row["stage"]
        if stage in by_stage:
            by_stage[stage] += row["n"]
        else:
            other += row["n"]

    total = sum(by_stage.values()) + other
    if total == 0:
        overall = 0
    else:
        total_percent = 0
        for row in query_all("SELECT stage FROM papers"):
            total_percent += stage_percent(row["stage"])
        overall = int(round(total_percent / total))

    return {
        "total": total,
        "by_stage": by_stage,
        "stages": [{"name": stage, "count": by_stage[stage]} for stage in PAPER_STAGES],
        "overall_percent": overall,
        "other": other,
    }


def _fetch(paper_id):
    row = query_one("SELECT * FROM papers WHERE id = ?", (paper_id,))
    if row is None:
        not_found("论文")
    return row


@bp.get("/papers")
def list_papers():
    where = []
    params = []

    stage = request.args.get("stage")
    if stage and stage != "all":
        as_choice(stage, "stage", PAPER_STAGES)
        where.append("stage = ?")
        params.append(stage)

    keyword = search_keyword()
    if keyword:
        where.append("(IFNULL(topic, '') LIKE ? ESCAPE '~' OR IFNULL(direction, '') LIKE ? ESCAPE '~' OR IFNULL(note, '') LIKE ? ESCAPE '~')")
        like = like_pattern(keyword)
        params.extend([like, like, like])

    sql = "SELECT * FROM papers"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY datetime(IFNULL(updated_at, created_at)) DESC, id DESC LIMIT ?"
    params.append(as_int(request.args.get("limit"), "limit", minimum=1, maximum=200, default=100))

    items = [serialize(row) for row in query_all(sql, tuple(params))]
    return ok(items, stats=stage_statistics(), stages=list(PAPER_STAGES))


@bp.get("/papers/<int:paper_id>")
def get_paper(paper_id):
    return ok(serialize(_fetch(paper_id)))


@bp.post("/papers")
def create_paper():
    payload = body()
    topic = as_text(payload.get("topic"), "论文题目", max_length=200, required=True)
    direction = as_text(payload.get("direction"), "研究方向", max_length=80)
    stage = as_choice(payload.get("stage"), "stage", PAPER_STAGES, default=PAPER_STAGES[0])
    note = as_text(payload.get("note"), "备注", max_length=2000)
    file_url = as_text(payload.get("file_url"), "附件地址", max_length=500)
    is_public = 1 if as_bool(payload.get("is_public"), default=True) else 0

    new_id = execute(
        """
        INSERT INTO papers (direction, topic, stage, note, file_url, is_public, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """,
        (direction, topic, stage, note, file_url, is_public),
    )
    return ok(serialize(_fetch(new_id)), status=201)


@bp.put("/papers/<int:paper_id>")
def update_paper(paper_id):
    row = _fetch(paper_id)
    payload = body()

    topic = text_or_existing(payload, "topic", "论文题目", 200, current=row["topic"], required=True)
    direction = text_or_existing(payload, "direction", "研究方向", 80, current=row["direction"])
    stage = as_choice(payload.get("stage"), "stage", PAPER_STAGES, default=row["stage"] or PAPER_STAGES[0])
    note = text_or_existing(payload, "note", "备注", 2000, current=row["note"])
    if "file_url" in payload:
        file_url = as_text(payload.get("file_url"), "附件地址", max_length=500)
    else:
        file_url = row["file_url"]
    is_public = 1 if as_bool(payload.get("is_public"), default=bool(row["is_public"])) else 0

    execute(
        """
        UPDATE papers
        SET topic = ?, direction = ?, stage = ?, note = ?, file_url = ?, is_public = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (topic, direction, stage, note, file_url, is_public, paper_id),
    )
    return ok(serialize(_fetch(paper_id)))


@bp.delete("/papers/<int:paper_id>")
def delete_paper(paper_id):
    _fetch(paper_id)
    affected("DELETE FROM papers WHERE id = ?", (paper_id,))
    return ok({"id": paper_id, "deleted": True, "stats": stage_statistics()})
