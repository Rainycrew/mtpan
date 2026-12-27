"""可选：灌入一批演示数据（默认不会自动执行）。

用法：
    python seed_demo.py            # 仅在表为空时插入演示数据
    python seed_demo.py --force    # 先清空再插入
    python seed_demo.py --clear    # 只清空，不插入

现实使用中不需要运行本脚本：站点默认只建表、数据留空。
"""

import sys
from datetime import date, timedelta

from app import app
from db import execute, init_db, query_one

TODAY = date.today()


def d(days):
    return (TODAY + timedelta(days=days)).isoformat()


def clear_all():
    for table in ("user_status", "notifications", "schedule", "exams", "todos", "papers", "projects", "targets"):
        execute("DELETE FROM %s" % table)
    print("已清空所有业务表（表结构保留）")


def seed():
    # Demo semester starts three Mondays ago, so "today" falls in teaching week 4.
    semester_start = TODAY - timedelta(weeks=3) - timedelta(days=TODAY.weekday())
    execute(
        "INSERT INTO settings (key, value, updated_at) VALUES ('semester_start', ?, CURRENT_TIMESTAMP) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP",
        (semester_start.isoformat(),),
    )
    execute("DELETE FROM settings WHERE key = 'student_name'")
    execute(
        "INSERT INTO user_status (id, status_text, status_type, updated_at) VALUES (1, ?, ?, CURRENT_TIMESTAMP) "
        "ON CONFLICT(id) DO UPDATE SET status_text = excluded.status_text, status_type = excluded.status_type, updated_at = CURRENT_TIMESTAMP",
        ("正在学习，稍后回复", "study"),
    )

    schedule_rows = [
        (1, 1, "高级机器学习", "理科楼 302", "示例教师A"),
        (1, 3, "随机过程", "数学楼 115", "示例教师B"),
        (1, 9, "图神经网络专题", "信息楼 A401", "示例教师C"),
        (2, 2, "优化理论", "数学楼 220", "示例教师B"),
        (2, 6, "学术英语写作", "外语楼 210", "示例教师D"),
        (3, 1, "高级机器学习", "理科楼 302", "示例教师A"),
        (3, 5, "科研实践", "图计算实验室", "示例教师C"),
        (4, 3, "随机过程", "数学楼 115", "示例教师B"),
        (4, 7, "组会汇报", "信息楼 A401", "导师组"),
        (5, 2, "优化理论", "数学楼 220", "示例教师B"),
        (5, 9, "论文研讨", "图计算实验室", "示例教师C"),
    ]
    for week_day, period, course, room, teacher in schedule_rows:
        execute(
            "INSERT INTO schedule (week_day, period, course, room, teacher) VALUES (?, ?, ?, ?, ?)",
            (week_day, period, course, room, teacher),
        )

    exam_rows = [
        ("随机过程期末", d(-9) + "T09:00", "finished", "闭卷，可带一张 A4 手写公式"),
        ("学术英语写作", d(6) + "T10:00", "upcoming", "交课程论文初稿 + 口头汇报"),
        ("高级机器学习期末", d(13) + "T14:00", "upcoming", "开卷，重点：图表示与注意力"),
        ("优化理论期末", d(20) + "T09:00", "upcoming", "考场：数学楼 301"),
    ]
    for name, when, status, note in exam_rows:
        execute("INSERT INTO exams (name, date, status, note) VALUES (?, ?, ?, ?)", (name, when, status, note))

    notices = [
        ("本周组会改到周四 19:00", "text", "原定周三晚的组会顺延一天，地点仍是信息楼 A401，请提前把本周实验进度表发到群里。", None, 1),
        ("开题报告三稿提交截止：本周日 23:59", "text", "提交到学院系统，并在共享文档里同步一份 PDF。格式按研究生院模板。", None, 1),
        ("图计算实验室服务器维护通知", "text", "周六 08:00-14:00 停机维护，期间 GPU 不可用，请提前把长任务改期。", None, 0),
        ("会议投稿摘要截止提醒", "link", "AAAI 摘要注册截止还有 11 天，投稿系统与模板见官网。", "https://example.org/cfp", 0),
        ("文献综述参考模板（附件）", "file", "导师整理的中文综述写作模板，含章节结构与常用句式。", None, 0),
    ]
    for title, kind, content, url, pinned in notices:
        execute(
            "INSERT INTO notifications (title, type, content, file_url, pinned) VALUES (?, ?, ?, ?, ?)",
            (title, kind, content, url, pinned),
        )

    todos = [
        "复现 GCN 基线，核对三个数据集上的指标",
        "整理 12 月实验记录，补齐随机种子说明",
        "把开题报告三稿发给导师",
        "预约下周三与导师的面谈时间",
        "更新论文相关工作章节的引用格式",
    ]
    for index, title in enumerate(todos):
        execute("INSERT INTO todos (title, done) VALUES (?, ?)", (title, 1 if index == 4 else 0))

    papers = [
        (
            "图机器学习",
            "面向小样本场景的异构图节点分类方法研究",
            "初稿",
            "已完成方法章节，正在补 4 个数据集的对比实验；下一步补消融与显著性检验。",
            None,
            1,
        ),
        (
            "时序异常检测",
            "基于对比学习的工业时序异常检测",
            "开题",
            "开题报告已通过，正在复现 3 个强基线，预计下月进入实验阶段。",
            None,
            1,
        ),
        (
            "联邦学习",
            "非独立同分布下的联邦图学习通信压缩",
            "选题",
            "方向刚定，正在读 15 篇核心文献，准备写研究现状。",
            None,
            0,
        ),
    ]
    for direction, topic, stage, note, file_url, is_public in papers:
        execute(
            "INSERT INTO papers (direction, topic, stage, note, file_url, is_public, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (direction, topic, stage, note, file_url, is_public),
        )

    projects = [
        ("课程知识库", "整理课程笔记与复习资料的示例项目", "active", 45, "学习者", d(-30), d(30), "https://example.org/project", "演示项目，可自由替换", 1),
        ("毕业设计（示例）", "用于展示已完成状态的示例项目", "done", 100, "学习者", d(-180), d(-10), None, "演示数据", 1),
    ]
    for name, summary, status, progress, role, start_date, due_date, link, note, is_public in projects:
        execute(
            "INSERT INTO projects (name, summary, status, progress, role, start_date, due_date, link, note, is_public, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (name, summary, status, progress, role, start_date, due_date, link, note, is_public),
        )

    targets = [
        ("示例大学 A", "计算机科学与技术（示例）", "reach", "示例城市", d(300), "演示数据：冲刺档", "https://example.org/a", 1),
        ("示例大学 B", "软件工程（示例）", "match", "示例城市", d(300), "演示数据：稳妥档", "https://example.org/b", 1),
        ("示例大学 C", "数据科学（示例）", "safe", "示例城市", d(300), "演示数据：保底档", "https://example.org/c", 1),
    ]
    for school, major, tier, city, exam_date, note, link, is_public in targets:
        execute(
            "INSERT INTO targets (school, major, tier, city, exam_date, note, link, is_public, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (school, major, tier, city, exam_date, note, link, is_public),
        )

    print("演示数据已写入：全部为虚构示例，不含真实个人信息。")


def main():
    args = set(sys.argv[1:])
    with app.app_context():
        init_db()
        if "--clear" in args:
            clear_all()
            return
        if "--force" in args:
            clear_all()
        else:
            existing = query_one("SELECT COUNT(*) AS n FROM papers")["n"]
            if existing:
                print("数据库里已经有数据，未做改动。需要覆盖请加 --force")
                return
        seed()


if __name__ == "__main__":
    main()
