"""考研目标院校：/api/targets

只记两件核心的事——学校 + 专业，其余（档次、城市、考试日期、备注、招生简章链接）都是可选。
档次按考研常用的「冲刺 / 稳妥 / 保底」分，界面按这个顺序排。
"""

from datetime import date

from flask import Blueprint, request

from db import affected, execute, iso, query_all, query_one
from .common import (
    ApiError,
    as_bool,
    as_choice,
    as_date,
    as_text,
    body,
    like_pattern,
    not_found,
    ok,
    search_keyword,
    text_or_existing,
)

bp = Blueprint("targets", __name__)

TIERS = ("reach", "match", "safe")
TIER_LABELS = {"reach": "冲刺", "match": "稳妥", "safe": "保底"}
TIER_ORDER = {"reach": 0, "match": 1, "safe": 2}


def days_left(exam_date):
    if not exam_date:
        return None
    try:
        return (date.fromisoformat(str(exam_date)[:10]) - date.today()).days
    except ValueError:
        return None


def serialize(row):
    tier = row["tier"] or "match"
    return {
        "id": row["id"],
        "school": row["school"],
        "major": row["major"],
        "tier": tier,
        "tier_label": TIER_LABELS.get(tier, tier),
        "city": row["city"],
        "exam_date": row["exam_date"],
        "days_left": days_left(row["exam_date"]),
        "note": row["note"],
        "link": row["link"],
        "is_public": bool(row["is_public"]),
        "created_at": iso(row["created_at"]),
        "updated_at": iso(row["updated_at"]) or iso(row["created_at"]),
    }


def statistics():
    rows = query_all("SELECT tier, COUNT(*) AS n FROM targets GROUP BY tier")
    by_tier = {tier: 0 for tier in TIERS}
    total = 0
    for row in rows:
        tier = row["tier"] or "match"
        if tier in by_tier:
            by_tier[tier] = row["n"]
        total += row["n"]

    # 最近的一场目标考试
    upcoming = [
        item
        for item in (serialize(row) for row in query_all("SELECT * FROM targets WHERE exam_date IS NOT NULL"))
        if item["days_left"] is not None and item["days_left"] >= 0
    ]
    upcoming.sort(key=lambda item: item["days_left"])
    nearest = upcoming[0] if upcoming else None

    return {
        "total": total,
        "by_tier": by_tier,
        "nearest": nearest,
        "next_exam_date": nearest["exam_date"] if nearest else None,
        "next_exam_days": nearest["days_left"] if nearest else None,
    }


def _fetch(target_id):
    row = query_one("SELECT * FROM targets WHERE id = ?", (target_id,))
    if row is None:
        not_found("目标院校")
    return row


def _payload(payload, row=None):
    base = row or {}
    school = text_or_existing(payload, "school", "学校", 80, current=base.get("school"), required=True)
    major = text_or_existing(payload, "major", "专业", 80, current=base.get("major"), required=True)
    tier = as_choice(payload.get("tier"), "tier", TIERS, default=base.get("tier") or "match")
    city = text_or_existing(payload, "city", "城市", 40, current=base.get("city"))
    note = text_or_existing(payload, "note", "备注", 2000, current=base.get("note"))
    link = text_or_existing(payload, "link", "相关链接", 500, current=base.get("link"))
    is_public = 1 if as_bool(payload.get("is_public"), default=bool(base.get("is_public", 1))) else 0

    if "exam_date" not in payload:
        exam_date = base.get("exam_date")
    else:
        raw = payload.get("exam_date")
        exam_date = None if raw is None or str(raw).strip() == "" else as_date(raw, "考试日期", required=True)

    return {
        "school": school,
        "major": major,
        "tier": tier,
        "city": city,
        "exam_date": exam_date,
        "note": note,
        "link": link,
        "is_public": is_public,
    }


@bp.get("/targets")
def list_targets():
    where = []
    params = []

    tier = request.args.get("tier")
    if tier and tier != "all":
        as_choice(tier, "tier", TIERS)
        where.append("tier = ?")
        params.append(tier)

    keyword = search_keyword()
    if keyword:
        where.append("(school LIKE ? ESCAPE '~' OR major LIKE ? ESCAPE '~' OR IFNULL(city, '') LIKE ? ESCAPE '~' OR IFNULL(note, '') LIKE ? ESCAPE '~')")
        like = like_pattern(keyword)
        params.extend([like, like, like, like])

    sql = "SELECT * FROM targets"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY datetime(IFNULL(updated_at, created_at)) DESC, id DESC"

    items = [serialize(row) for row in query_all(sql, tuple(params))]
    # 冲刺 → 稳妥 → 保底，同档次内按考试日期从近到远
    items.sort(
        key=lambda item: (
            TIER_ORDER.get(item["tier"], 3),
            item["days_left"] if item["days_left"] is not None else 9999,
        )
    )
    return ok(items, stats=statistics(), tiers=[{"value": t, "label": TIER_LABELS[t]} for t in TIERS])


@bp.get("/targets/<int:target_id>")
def get_target(target_id):
    return ok(serialize(_fetch(target_id)))


@bp.post("/targets")
def create_target():
    fields = _payload(body())
    new_id = execute(
        """
        INSERT INTO targets (school, major, tier, city, exam_date, note, link, is_public, updated_at)
        VALUES (:school, :major, :tier, :city, :exam_date, :note, :link, :is_public, CURRENT_TIMESTAMP)
        """,
        fields,
    )
    return ok(serialize(_fetch(new_id)), status=201)


@bp.put("/targets/<int:target_id>")
def update_target(target_id):
    row = _fetch(target_id)
    fields = _payload(body(), row)
    execute(
        """
        UPDATE targets
        SET school = :school, major = :major, tier = :tier, city = :city, exam_date = :exam_date,
            note = :note, link = :link, is_public = :is_public, updated_at = CURRENT_TIMESTAMP
        WHERE id = :id
        """,
        dict(fields, id=target_id),
    )
    return ok(serialize(_fetch(target_id)))


@bp.delete("/targets/<int:target_id>")
def delete_target(target_id):
    _fetch(target_id)
    affected("DELETE FROM targets WHERE id = ?", (target_id,))
    return ok({"id": target_id, "deleted": True, "stats": statistics()})
