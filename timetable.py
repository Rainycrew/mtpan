"""课表相关的作息常量与「当前课程」判定。"""

from datetime import date, datetime, timedelta, time as dtime

from flask import current_app

WEEKDAY_LABELS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 每天 12 节，索引 0 对应第 1 节（按你学校教务系统里的实际作息）
DEFAULT_PERIOD_TIMES = [
    ("08:40", "09:20"),
    ("09:25", "10:05"),
    ("10:25", "11:05"),
    ("11:10", "11:50"),
    ("13:30", "14:10"),
    ("14:15", "14:55"),
    ("15:15", "15:55"),
    ("16:00", "16:40"),
    ("17:50", "18:30"),
    ("18:35", "19:15"),
    ("19:20", "20:00"),
    ("20:05", "20:45"),
]


def _parse(raw):
    result = []
    for chunk in str(raw).split(","):
        chunk = chunk.strip()
        if not chunk or "-" not in chunk:
            continue
        start, _, end = chunk.partition("-")
        try:
            result.append((dtime.fromisoformat(start.strip()), dtime.fromisoformat(end.strip())))
        except ValueError:
            continue
    return result


def period_times():
    """返回 [(start_time, end_time), ...]，可通过 PERIOD_TIMES 环境变量覆盖。"""
    raw = ""
    try:
        raw = current_app.config.get("PERIOD_TIMES") or ""
    except RuntimeError:  # 脱离应用上下文时使用默认值
        raw = ""
    parsed = _parse(raw)
    if parsed:
        return parsed
    return [(dtime.fromisoformat(a), dtime.fromisoformat(b)) for a, b in DEFAULT_PERIOD_TIMES]


def periods_payload():
    """给前端用的作息表。"""
    payload = []
    for index, (start, end) in enumerate(period_times(), start=1):
        payload.append(
            {
                "period": index,
                "start": start.strftime("%H:%M"),
                "end": end.strftime("%H:%M"),
                "label": "第 %d 节" % index,
            }
        )
    return payload


def now_context(moment=None):
    """当前时间上下文：星期（1-7）、时间、所属节次。"""
    moment = moment or datetime.now()
    weekday = moment.isoweekday()  # 1=周一 ... 7=周日
    current_period = None
    for index, (start, end) in enumerate(period_times(), start=1):
        if start <= moment.time() <= end:
            current_period = index
            break
    return {
        "now": moment,
        "weekday": weekday,
        "weekday_label": WEEKDAY_LABELS[weekday - 1],
        "hhmm": moment.strftime("%H:%M"),
        "current_period": current_period,
        "is_weekend": weekday >= 6,
    }


# --------------------------------------------------------------------------
# 教学周：单双周、周次区间
# --------------------------------------------------------------------------

WEEK_PARITIES = ("all", "odd", "even")
PARITY_LABELS = {"all": "每周", "odd": "单周", "even": "双周"}


def parse_semester_start(value):
    """把 'YYYY-MM-DD' 解析成 date，失败返回 None。"""
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def week_of(semester_start, moment=None):
    """今天是第几教学周（第 1 周从 semester_start 所在周算起）。"""
    start = parse_semester_start(semester_start)
    if start is None:
        return None
    monday = start - timedelta(days=start.weekday())
    today = (moment or datetime.now()).date()
    delta = (today - monday).days
    if delta < 0:
        return 0
    return delta // 7 + 1


def parity_of_week(week):
    if not week:
        return None
    return "odd" if week % 2 == 1 else "even"


def week_active(week, week_from, week_to, parity):
    """某门课在第 N 周是否上课。"""
    if week is None:
        return True  # 没配置学期开始时间时不做周次过滤
    if week <= 0:
        return False
    start = int(week_from or 1)
    end = int(week_to or 18)
    if week < start or week > end:
        return False
    parity = (parity or "all").lower()
    if parity == "all":
        return True
    return parity == parity_of_week(week)
