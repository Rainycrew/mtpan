"""从教务系统导出的课表 PDF 导入课程。

解析思路：PDF 的文本层带坐标，用「表头星期的 x」定位列、用「节次数字的 y」定位行，
再把每个格子里的多行详情拼回一行，从里面取出 (节次)周次(单双)/场地/教师。

用法：
    python import_schedule_pdf.py "课表.pdf" --dry-run          # 只解析打印，不写库
    python import_schedule_pdf.py "课表.pdf" --clear            # 清空课表后导入
    python import_schedule_pdf.py "课表.pdf" --week-now 5       # 顺便把「今天是第 5 周」写进设置

不写库时不会改动任何数据；写库时若课表已有数据，需要显式 --clear 或 --append。
"""

import argparse
import re
import sys
from datetime import date, datetime, timedelta

from pypdf import PdfReader

from app import app
from db import execute, init_db, query_one

WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
MARKS = "◆◇★☆"
COLUMN_GAP = 103.85  # 相邻星期列的间距（仅在没有表头时作为兜底）


def collect_items(reader):
    """把每页的文本碎片收集成 {page, x, y, size, text}。"""
    items = []
    for page_index, page in enumerate(reader.pages):
        def visitor(text, cm, tm, font_dict, font_size, page_index=page_index):
            if text and text.strip():
                items.append(
                    {
                        "page": page_index,
                        "x": round(float(tm[4]), 1),
                        "y": round(float(tm[5]), 1),
                        "size": round(float(font_size), 1),
                        "text": text.strip(),
                    }
                )

        page.extract_text(visitor_text=visitor)
    return items


def day_anchors(items):
    """从表头「星期一…星期日」的文字中心 x 建立列锚点。"""
    anchors = {}
    for item in items:
        if item["text"] in WEEKDAYS and item["size"] >= 10:
            anchors.setdefault(item["text"], item["x"])
    if len(anchors) == 7:
        return anchors, "header"

    # 兜底：没有表头时按格子文字聚类，假设列是等距的
    xs = sorted({round(item["x"] / 10) * 10 for item in items if 8 <= item["size"] <= 10})
    clusters = []
    for value in xs:
        if clusters and value - clusters[-1][-1] <= 12:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    starts = [max(cluster) for cluster in clusters]
    starts = [value for value in starts if 60 < value < 800][:7]
    labels = WEEKDAYS[: len(starts)]
    return {label: starts[index] + 29 for index, label in enumerate(labels)}, "cluster"


def nearest_day(anchors, x):
    best, best_distance = None, None
    for label, anchor_x in anchors.items():
        distance = abs(anchor_x - x)
        if best_distance is None or distance < best_distance:
            best, best_distance = label, distance
    # 列间距约 104，超过一半说明不属于任何一列
    return best if best_distance is not None and best_distance < 52 else None


def period_anchors(items):
    """每页「节次」数字的 y 坐标 -> (page, period) -> y。"""
    anchors = {}
    for item in items:
        text = item["text"].strip()
        if item["size"] >= 11 and text.isdigit() and 1 <= int(text) <= 12 and 50 < item["x"] < 100:
            anchors[(item["page"], int(text))] = item["y"]
    return anchors


def period_of(anchors, page, y, tolerance=3.0):
    """把格子的 y 归到最近的节次行（真实块首行与节次锚点几乎同一高度）。"""
    best, best_distance = None, None
    for (anchor_page, period), anchor_y in anchors.items():
        if anchor_page != page:
            continue
        distance = abs(anchor_y - y)
        if best_distance is None or distance < best_distance:
            best, best_distance = period, distance
    return best if best_distance is not None and best_distance <= tolerance else None


def parse_week_text(text):
    """'4-18周(双)' / '4-19周' -> (week_from, week_to, parity, label)"""
    match = re.search(r"(\d+)\s*-\s*(\d+)\s*周", text or "")
    if not match:
        return 1, 18, "all", "1-18 周"
    week_from, week_to = int(match.group(1)), int(match.group(2))
    parity = "all"
    if "双" in text:
        parity = "even"
    elif "单" in text:
        parity = "odd"
    label = "%d-%d 周" % (week_from, week_to)
    if parity == "odd":
        label += " · 单周"
    elif parity == "even":
        label += " · 双周"
    return week_from, week_to, parity, label


def parse_pdf(path):
    reader = PdfReader(path)
    items = collect_items(reader)
    anchors, mode = day_anchors(items)
    p_anchors = period_anchors(items)

    # 按「页 + 星期」分列（忽略左侧的时间段/节次/上午下午等标签列）
    columns = {}
    for item in items:
        if item["x"] < 90:
            continue
        day = nearest_day(anchors, item["x"])
        if day:
            columns.setdefault((item["page"], day), []).append(item)

    courses = []
    for (page, day), column in columns.items():
        column.sort(key=lambda entry: -entry["y"])
        blocks = []  # 每个块 = 一个时间格的课：与节次锚点同高的那一行是块首
        for entry in column:
            period = period_of(p_anchors, page, entry["y"])
            if period is not None and entry["size"] >= 8.5:
                blocks.append({"period": period, "titles": [entry], "details": []})
            elif blocks:
                # 标题换行的续行（字号较大）归到标题，其余是详情
                key = "titles" if entry["size"] >= 8.5 else "details"
                blocks[-1][key].append(entry)
            # 块之前的页眉文字（姓名、学号等）直接忽略

        for block in blocks:
            title_text = "".join(entry["text"] for entry in block["titles"])
            detail = "".join(entry["text"] for entry in block["details"])
            if not detail:
                continue

            period = block["period"]
            span_match = re.search(r"\((\d+)\s*-\s*(\d+)\s*节\)", detail)
            if span_match:
                period = int(span_match.group(1))
                span = int(span_match.group(2)) - period + 1
            else:
                span = 1

            weeks_match = re.search(r"节\)([^/]+)", detail)
            week_from, week_to, parity, week_label = parse_week_text(
                weeks_match.group(1) if weeks_match else ""
            )
            room_match = re.search(r"场地[:：]([^/]+)", detail)
            teacher_match = re.search(r"教师[:：]([^/]+)", detail)

            courses.append(
                {
                    "week_day": WEEKDAYS.index(day) + 1,
                    "period": period,
                    "period_span": span,
                    "course": re.sub(r"[%s]+$" % MARKS, "", title_text).strip(),
                    "room": (room_match.group(1).strip() if room_match else ""),
                    "teacher": (teacher_match.group(1).strip() if teacher_match else ""),
                    "week_from": week_from,
                    "week_to": week_to,
                    "week_parity": parity,
                    "week_label": week_label,
                    "note": "",
                }
            )

    courses.sort(key=lambda item: (item["week_day"], item["period"]))
    return courses, mode


def print_courses(courses):
    print("\n解析结果：共 %d 门课安排\n" % len(courses))
    print("%-4s %-6s %-4s %-22s %-16s %-12s %s" % ("星期", "节次", "连堂", "课程", "教室", "教师", "周次"))
    print("-" * 108)
    for item in courses:
        print(
            "%-4s %-6d %-4d %-22s %-16s %-12s %s"
            % (
                WEEKDAYS[item["week_day"] - 1],
                item["period"],
                item["period_span"],
                item["course"],
                item["room"] or "-",
                item["teacher"] or "-",
                item["week_label"],
            )
        )
    print()


def main():
    parser = argparse.ArgumentParser(description="导入教务课表 PDF")
    parser.add_argument("pdf", help="课表 PDF 路径")
    parser.add_argument("--dry-run", action="store_true", help="只解析打印，不写数据库")
    parser.add_argument("--clear", action="store_true", help="导入前清空课表")
    parser.add_argument("--append", action="store_true", help="允许在已有课表上追加")
    parser.add_argument("--week-now", type=int, help="今天是第几教学周，用来反推学期开始日期")
    parser.add_argument("--semester-start", help="学期第一周的周一，如 2026-09-07")
    parser.add_argument("--student-name", help="写入站点设置里的姓名")
    args = parser.parse_args()

    courses, mode = parse_pdf(args.pdf)
    if mode == "cluster":
        print("提示：PDF 里没有找到星期表头，已按列间距推断（请核对结果）")
    print_courses(courses)
    if not courses:
        print("没有解析出任何课程，请检查 PDF 是否为教务系统导出的课表")
        return 1

    if args.dry_run:
        print("（--dry-run，未写入数据库）")
        return 0

    semester_start = args.semester_start
    if args.week_now:
        today = date.today()
        guess = today - timedelta(days=(args.week_now - 1) * 7)
        semester_start = (guess - timedelta(days=guess.weekday())).isoformat()
        print("按「今天是第 %d 周」推算学期开始：%s" % (args.week_now, semester_start))

    with app.app_context():
        init_db()
        existing = query_one("SELECT COUNT(*) AS n FROM schedule")["n"]
        if existing and not (args.clear or args.append):
            print("课表里已经有 %d 条记录，未做改动。要覆盖请加 --clear，要追加请加 --append" % existing)
            return 1
        if args.clear:
            execute("DELETE FROM schedule")
            print("已清空原课表")

        for item in courses:
            execute(
                """
                INSERT INTO schedule
                    (week_day, period, period_span, course, room, teacher, week_from, week_to, week_parity, note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["week_day"],
                    item["period"],
                    item["period_span"],
                    item["course"],
                    item["room"],
                    item["teacher"],
                    item["week_from"],
                    item["week_to"],
                    item["week_parity"],
                    item["note"],
                ),
            )

        if semester_start:
            execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES ('semester_start', ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
                """,
                (semester_start,),
            )
            print("学期开始日期已写入设置：%s" % semester_start)

        if args.student_name:
            execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES ('student_name', ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
                """,
                (args.student_name,),
            )
            print("姓名已写入设置：%s" % args.student_name)

        total = query_one("SELECT COUNT(*) AS n FROM schedule")["n"]
        print("导入完成，课表现有 %d 条记录" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
