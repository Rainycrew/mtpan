"""接口冒烟测试：对着已经启动的服务跑一遍全部 API（跑在**管理端口**上）。

用法：
    1) 另开一个终端启动服务： python app.py      # 前台 5000 + 后台 5001
    2) 运行测试：            python tests/smoke_test.py
       或指定地址：          python tests/smoke_test.py http://127.0.0.1:5001

所有写接口只在管理端口开放，所以默认打 5001。
测试全部使用临时数据，结束时会把自己创建的数据删掉，不影响你的真实数据。
"""

import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5001").rstrip("/")
PUBLIC_BASE = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:5000").rstrip("/")

# 后台口令直接读 config.py（不用环境变量）；配了口令时测试请求要带上它
try:
    from config import Config as _Config

    ADMIN_TOKEN = (_Config.ADMIN_TOKEN or "").strip()
except Exception:
    ADMIN_TOKEN = ""

PASSED = 0
FAILED = 0
CREATED = []  # [(method, path)]
ORIGINAL_STATUS = {}  # 测试开始前真实的个人状态，结束时还原


def call(method, path, payload=None, raw_body=None, content_type=None, base=None):
    # 路径里可能含中文（附件文件名），先做百分号编码
    url = (base or BASE) + urllib.parse.quote(path, safe="/?&=%:")
    data = None
    headers = {"Accept": "application/json"}
    if ADMIN_TOKEN:
        headers["X-Admin-Token"] = ADMIN_TOKEN
    if raw_body is not None:
        data = raw_body
        headers["Content-Type"] = content_type
    elif payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read().decode("utf-8", "replace")
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")
    except urllib.error.URLError as error:
        print("无法连接 %s：%s" % (url, error))
        print("请先启动服务：python app.py")
        sys.exit(2)


def as_json(body):
    try:
        return json.loads(body)
    except ValueError:
        return None


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print("  PASS  %s" % name)
    else:
        FAILED += 1
        print("  FAIL  %s %s" % (name, ("-> " + str(detail)[:300]) if detail else ""))


def track(method, path):
    CREATED.append((method, path))


def cleanup():
    print("\n清理测试数据…")
    for method, path in reversed(CREATED):
        status, _ = call(method, path)
        if status >= 400 and status != 404:
            print("  清理失败 %s %s -> %s" % (method, path, status))

    # 无论测试是否中途失败，都要把真实的个人状态还原回去
    if ORIGINAL_STATUS.get("is_set"):
        call("PUT", "/api/status", {
            "status_text": ORIGINAL_STATUS.get("status_text"),
            "status_type": ORIGINAL_STATUS.get("status_type") or "custom",
        })
        print("已还原个人状态「%s」" % ORIGINAL_STATUS.get("status_text"))
    elif ORIGINAL_STATUS:
        call("PUT", "/api/status", {"status_text": ""})
        print("原本没有个人状态，已恢复为空")


def ensure_list(payload):
    data = (payload or {}).get("data")
    return data if isinstance(data, list) else []


def main():
    tag = uuid.uuid4().hex[:6]
    print("管理端口：%s\n前台端口：%s\n" % (BASE, PUBLIC_BASE))
    if ADMIN_TOKEN:
        print("（已从 config.py 读到后台口令，写请求会自动带上）\n")

    # 先记下真实的个人状态，测试结束要还原（测试过程会反复改它）
    global ORIGINAL_STATUS
    _, original_body = call("GET", "/api/status")
    ORIGINAL_STATUS = (as_json(original_body) or {}).get("data") or {}
    if ORIGINAL_STATUS.get("is_set"):
        print("检测到已有个人状态「%s」，测试结束后会还原\n" % ORIGINAL_STATUS.get("status_text"))

    # ---------------- 页面 ----------------
    print("[页面]")
    status, body = call("GET", "/")
    check("GET / 返回 200 且含站点标题", status == 200 and "研途面板" in body, status)
    for path in ("/notifications", "/schedule", "/exams", "/todos", "/papers",
                 "/schedule.html", "/todos.html", "/index.html"):
        status, _ = call("GET", path)
        check("GET %s 可访问" % path, status == 200, status)

    # ---------------- 统一响应体 / 错误格式 ----------------
    print("\n[响应规范]")
    status, body = call("GET", "/api/not-a-real-endpoint")
    payload = as_json(body)
    check("未知接口返回 404 JSON", status == 404 and payload and payload.get("ok") is False, body[:120])
    check("错误体包含 code/message", bool(payload and payload.get("error", {}).get("code")), body[:200])

    status, body = call("GET", "/api/status")
    payload = as_json(body)
    check("GET /api/status 结构正确", status == 200 and payload["ok"] and "status_type" in payload["data"], body[:160])

    # ---------------- 个人状态 ----------------
    print("\n[个人状态]")
    status, body = call("PUT", "/api/status", {"status_text": "冒烟测试：正在写代码", "status_type": "study"})
    payload = as_json(body)
    check("PUT /api/status 更新成功", status == 200 and payload["data"]["status_text"] == "冒烟测试：正在写代码", body[:200])
    check("中文未乱码", "冒烟测试" in body, body[:200])
    check("状态类型与更新时间存在", payload["data"]["status_type"] == "study" and payload["data"]["updated_at"], body[:200])

    status, body = call("GET", "/api/status")
    check("GET /api/status 读到刚写入的值", "冒烟测试" in body, body[:200])

    status, body = call("PUT", "/api/status", {"status_text": "x", "status_type": "不存在的类型"})
    check("非法状态类型被拒绝", status == 400, body[:160])

    status, body = call("PUT", "/api/status", {"status_text": ""})
    check("空字符串清空状态", status == 200 and as_json(body)["data"]["is_set"] is False, body[:160])

    status, body = call("PUT", "/api/status", {"status_text": "继续测试", "status_type": "custom"})
    check("恢复一个自定义状态", status == 200 and as_json(body)["data"]["is_set"] is True, body[:160])

    # ---------------- 通知 ----------------
    print("\n[通知中心]")
    status, body = call("POST", "/api/notifications", {
        "title": "冒烟测试通知 %s" % tag,
        "type": "text",
        "content": "这是一条测试通知，包含中文内容。",
        "pinned": 1,
    })
    payload = as_json(body)
    check("POST 创建通知", status == 201 and payload["data"]["id"], body[:200])
    notice_id = payload["data"]["id"] if payload and payload.get("data") else None
    if notice_id:
        track("DELETE", "/api/notifications/%d" % notice_id)
        check("置顶标记生效", payload["data"]["pinned"] is True, body[:200])

    status, body = call("GET", "/api/notifications")
    payload = as_json(body)
    items = ensure_list(payload)
    check("GET 通知列表为数组", isinstance(items, list) and len(items) >= 1, body[:160])
    if items:
        check("置顶通知排在最前", items[0].get("pinned") is True, items[0])

    if notice_id:
        status, body = call("PUT", "/api/notifications/%d" % notice_id, {"title": "冒烟测试通知（已改）%s" % tag, "pinned": 0})
        check("PUT 更新通知", status == 200 and "已改" in body, body[:200])

    status, body = call("POST", "/api/notifications", {"title": ""})
    check("空标题被拒绝", status == 400, body[:160])

    # 正文预览（PDF 嵌在正文里，且不能再加正文）
    status, body = call("POST", "/api/notifications", {
        "title": "冒烟测试正文预览 %s" % tag,
        "type": "preview",
        "content": "这段正文应该被服务端清掉",
        "file_url": "/api/uploads/whatever.pdf",
    })
    payload = as_json(body)
    check("正文预览可以发布", status == 201 and payload and payload["data"]["type"] == "preview", body[:200])
    preview_id = payload["data"]["id"] if payload and payload.get("data") else None
    if preview_id:
        track("DELETE", "/api/notifications/%d" % preview_id)
        check("正文预览会清空正文（不能既预览又写正文）", payload["data"]["content"] in (None, ""), payload["data"])
        check("正文预览标记为带附件", payload["data"]["has_attachment"] is True, payload["data"])

    status, body = call("POST", "/api/notifications", {"title": "缺文件的预览", "type": "preview"})
    check("正文预览没给文件时被拒绝", status == 400, body[:200])

    # ---------------- 课表 ----------------
    print("\n[课表]")
    slot = {"week_day": 6, "period": 11, "course": "冒烟测试课程 %s" % tag, "room": "测试楼 101", "teacher": "测试老师"}
    status, body = call("POST", "/api/schedule", slot)
    payload = as_json(body)
    check("POST 新增课程", status == 201 and payload["data"]["id"], body[:200])
    course_id = payload["data"]["id"] if payload and payload.get("data") else None
    if course_id:
        track("DELETE", "/api/schedule/%d" % course_id)

    status, body = call("POST", "/api/schedule", slot)
    check("同一时间格冲突返回 409", status == 409, body[:200])

    status, body = call("POST", "/api/schedule", dict(slot, week_day=9))
    check("越界星期被拒绝", status == 400, body[:200])

    status, body = call("GET", "/api/schedule")
    payload = as_json(body)
    check("列表带 meta.periods 作息表", bool(payload.get("meta", {}).get("periods")), body[:120])
    check("列表带 meta.today_weekday", payload["meta"].get("today_weekday") in range(1, 8), body[:120])

    if course_id:
        status, body = call("PUT", "/api/schedule/%d" % course_id, dict(slot, room="测试楼 202"))
        check("PUT 修改课程", status == 200 and "202" in body, body[:200])

    # ---------------- 考试 ----------------
    print("\n[考试节点]")
    status, body = call("POST", "/api/exams", {
        "name": "冒烟测试考试 %s" % tag,
        "date": "2030-06-01T09:00",
        "note": "测试备注",
    })
    payload = as_json(body)
    check("POST 新增考试", status == 201 and payload["data"]["id"], body[:200])
    exam_id = payload["data"]["id"] if payload and payload.get("data") else None
    if exam_id:
        track("DELETE", "/api/exams/%d" % exam_id)
        check("计算 days_left", isinstance(payload["data"]["days_left"], int), body[:200])
        check("识别时间部分", payload["data"]["time_display"] == "09:00", body[:200])

    status, body = call("POST", "/api/exams", {"name": "坏日期", "date": "2026/13/45"})
    check("非法日期被拒绝", status == 400, body[:200])

    status, body = call("POST", "/api/exams", {"name": "冒烟测试过期 %s" % tag, "date": "2020-01-01"})
    payload = as_json(body)
    if payload and payload.get("data"):
        track("DELETE", "/api/exams/%d" % payload["data"]["id"])
        check("过期考试 state=expired", payload["data"]["state"] == "expired", payload["data"])

    status, body = call("GET", "/api/exams?scope=upcoming")
    payload = as_json(body)
    check("scope=upcoming 只返回待考", all(i["state"] in ("upcoming", "today") for i in ensure_list(payload)), body[:200])

    # ---------------- 待办 ----------------
    print("\n[待办清单]")
    status, body = call("POST", "/api/todos", {"title": "冒烟测试待办 %s" % tag})
    payload = as_json(body)
    check("POST 新增待办", status == 201 and payload["data"]["done"] is False, body[:200])
    todo_id = payload["data"]["id"] if payload and payload.get("data") else None
    if todo_id:
        track("DELETE", "/api/todos/%d" % todo_id)
        status, body = call("POST", "/api/todos/%d/toggle" % todo_id)
        check("切换完成状态", status == 200 and as_json(body)["data"]["done"] is True, body[:200])
        status, body = call("PATCH", "/api/todos/%d" % todo_id, {"done": 0})
        check("PATCH 改回未完成", status == 200 and as_json(body)["data"]["done"] is False, body[:200])

    status, body = call("GET", "/api/todos")
    payload = as_json(body)
    counts = payload.get("meta", {}).get("counts", {})
    check("列表带 counts 统计", {"total", "done", "pending"} <= set(counts), body[:200])

    status, body = call("GET", "/api/todos?filter=pending")
    check("filter=pending 只返回未完成", all(not i["done"] for i in ensure_list(as_json(body))), body[:200])

    status, body = call("DELETE", "/api/todos/completed")
    check("清除已完成接口可用", status == 200 and "removed" in as_json(body)["data"], body[:200])

    # ---------------- 论文 ----------------
    print("\n[论文进度]")
    paper = {"topic": "冒烟测试论文 %s" % tag, "direction": "测试方向", "stage": "初稿", "note": "测试备注", "is_public": 1}
    status, body = call("POST", "/api/papers", paper)
    payload = as_json(body)
    check("POST 新增论文", status == 201 and payload["data"]["id"], body[:200])
    paper_id = payload["data"]["id"] if payload and payload.get("data") else None
    if paper_id:
        track("DELETE", "/api/papers/%d" % paper_id)
        check("阶段进度百分比正确", payload["data"]["stage_percent"] == 60, payload["data"])
        check("返回 updated_at", bool(payload["data"]["updated_at"]), payload["data"])

    status, body = call("POST", "/api/papers", {"topic": "非法阶段", "stage": "随便写的"})
    check("非法阶段被拒绝", status == 400, body[:200])

    status, body = call("GET", "/api/papers")
    payload = as_json(body)
    stats = payload.get("meta", {}).get("stats", {})
    check("列表带阶段统计", "by_stage" in stats and "overall_percent" in stats, body[:200])
    check("by_stage 含五个阶段", set(stats.get("by_stage", {})) == {"选题", "开题", "初稿", "修改", "定稿"}, stats.get("by_stage"))

    if paper_id:
        status, body = call("PUT", "/api/papers/%d" % paper_id, {"stage": "定稿"})
        check("PUT 推进到定稿", status == 200 and as_json(body)["data"]["stage_percent"] == 100, body[:200])

    status, body = call("GET", "/api/papers?stage=%E5%88%9D%E7%A8%BF")
    check("按阶段筛选可用", status == 200, body[:160])

    # ---------------- 上传 ----------------
    print("\n[附件上传]")
    boundary = "----smoke%s" % tag
    content = "冒烟测试附件内容 smoke test".encode("utf-8")
    body_bytes = b"".join([
        ("--%s\r\n" % boundary).encode(),
        b'Content-Disposition: form-data; name="file"; filename="smoke-%s.txt"\r\n' % tag.encode(),
        b"Content-Type: text/plain\r\n\r\n",
        content,
        ("\r\n--%s--\r\n" % boundary).encode(),
    ])
    status, body = call("POST", "/api/upload", raw_body=body_bytes,
                        content_type="multipart/form-data; boundary=%s" % boundary)
    payload = as_json(body)
    check("上传 txt 附件成功", status == 201 and payload["data"]["url"], body[:200])
    upload_name = payload["data"]["filename"] if payload and payload.get("data") else None
    if upload_name:
        track("DELETE", "/api/uploads/%s" % upload_name)
        url = payload["data"]["url"]
        status, fetched = call("GET", url)
        check("附件可通过返回地址访问", status == 200 and "smoke test" in fetched, status)

        status, summary_body = call("GET", "/api/admin/summary")
        upload_dir = (as_json(summary_body) or {}).get("data", {}).get("paths", {}).get("upload_dir", "")
        on_disk = os.path.join(upload_dir, upload_name) if upload_dir else ""
        check("附件目录就是项目文件夹里的 uploads/", os.path.basename(upload_dir.rstrip("\\/")) == "uploads", upload_dir)
        check("附件确实落在该目录里", bool(on_disk) and os.path.exists(on_disk), on_disk)

    bad_body = b"".join([
        ("--%s\r\n" % boundary).encode(),
        b'Content-Disposition: form-data; name="file"; filename="bad.exe"\r\n',
        b"Content-Type: application/octet-stream\r\n\r\n",
        b"MZ",
        ("\r\n--%s--\r\n" % boundary).encode(),
    ])
    status, body = call("POST", "/api/upload", raw_body=bad_body,
                        content_type="multipart/form-data; boundary=%s" % boundary)
    check("非法扩展名被拒绝", status == 400, body[:200])

    # 中文文件名（最常见的真实场景：开题报告.pdf）
    cn_boundary = "----smokecn%s" % tag
    cn_body = b"".join([
        ("--%s\r\n" % cn_boundary).encode(),
        'Content-Disposition: form-data; name="file"; filename="开题报告-初稿.txt"\r\n'.encode("utf-8"),
        b"Content-Type: text/plain\r\n\r\n",
        "中文文件名测试".encode("utf-8"),
        ("\r\n--%s--\r\n" % cn_boundary).encode(),
    ])
    status, body = call("POST", "/api/upload", raw_body=cn_body,
                        content_type="multipart/form-data; boundary=%s" % cn_boundary)
    payload = as_json(body)
    check("中文文件名也能上传", status == 201 and payload and payload.get("data"), body[:200])
    if payload and payload.get("data"):
        cn_name = payload["data"]["filename"]
        check("保存的文件名保留中文可读性", "开题报告" in cn_name, cn_name)
        check("扩展名被正确识别", payload["data"]["ext"] == "txt", payload["data"])
        status, fetched = call("GET", payload["data"]["url"])
        check("中文名附件可访问", status == 200 and "中文文件名测试" in fetched, status)
        status, _ = call("DELETE", "/api/uploads/%s" % cn_name)
        check("中文名附件可删除", status == 200, status)

    # ---------------- 仪表盘 ----------------
    print("\n[仪表盘聚合]")
    status, body = call("GET", "/api/dashboard")
    payload = as_json(body)
    data = payload.get("data") or {}
    check("GET /api/dashboard 返回 200", status == 200 and payload.get("ok") is True, body[:200])
    check("包含 status / schedule / exams / todos / papers",
          {"status", "schedule", "exams", "todos", "papers", "projects"} <= set(data), sorted(data))
    check("包含日期与摘要", "date" in data and "summary" in data, sorted(data))
    check("课表块带 items 与 periods", "items" in data.get("schedule", {}) and "periods" in data.get("schedule", {}), data.get("schedule"))
    check("课表块带本周概览（7 天）", len(data.get("schedule", {}).get("week_overview", [])) == 7, data.get("schedule", {}).get("week_overview"))
    check("论文块带阶段统计", "stats" in data.get("papers", {}), data.get("papers"))
    check("仪表盘带考研目标块", "targets" in data and "stats" in data.get("targets", {}), sorted(data))

    # ---------------- 项目板块 ----------------
    print("\n[项目板块]")
    status, body = call("POST", "/api/projects", {
        "name": "冒烟测试项目 %s" % tag,
        "summary": "用来验证项目板块的接口",
        "status": "active",
        "progress": 42,
        "role": "负责人",
        "start_date": "2026-09-01",
        "due_date": "2026-12-31",
        "link": "https://example.org/project",
    })
    payload = as_json(body)
    check("POST 新增项目", status == 201 and payload["data"]["progress"] == 42, body[:200])
    project_id = payload["data"]["id"] if payload and payload.get("data") else None
    if project_id:
        track("DELETE", "/api/projects/%d" % project_id)
        check("返回状态标签", payload["data"]["status_label"] == "进行中", payload["data"])
        check("算出剩余天数", isinstance(payload["data"]["days_left"], int), payload["data"])

        status, body = call("PUT", "/api/projects/%d" % project_id, {"status": "done"})
        check("标记完成后进度自动补到 100", status == 200 and as_json(body)["data"]["progress"] == 100, body[:200])

        status, body = call("PUT", "/api/projects/%d" % project_id, {"progress": 130})
        check("进度越界被拒绝", status == 400, body[:160])

        status, body = call("PUT", "/api/projects/%d" % project_id, {"status": "active", "start_date": "2026-10-01", "due_date": "2026-09-01"})
        check("截止早于开始被拒绝", status == 400, body[:160])

    status, body = call("GET", "/api/projects")
    payload = as_json(body)
    stats = payload.get("meta", {}).get("stats", {})
    check("项目列表带统计", {"total", "by_status", "average_progress"} <= set(stats), stats)
    check("项目按状态排序（进行中在前）",
          all(payload["data"][i]["status"] != "done" or payload["data"][i + 1]["status"] == "done"
              for i in range(len(payload["data"]) - 1)),
          [i["status"] for i in payload["data"]])

    status, body = call("POST", "/api/projects", {"name": ""})
    check("空项目名被拒绝", status == 400, body[:160])

    # ---------------- 编辑 / 局部更新（曾经在这里 500） ----------------
    print("\n[编辑与局部更新]")
    status, body = call("POST", "/api/exams", {"name": "冒烟改期 %s" % tag, "date": "2031-01-01"})
    editable_id = (as_json(body) or {}).get("data", {}).get("id")
    if editable_id:
        track("DELETE", "/api/exams/%d" % editable_id)
        status, body = call("PUT", "/api/exams/%d" % editable_id, {"date": "2031-05-20T14:30"})
        payload = as_json(body)
        check("改考试时间成功（这里曾经 500）", status == 200 and payload["data"]["date"].startswith("2031-05-20"), body[:200])
        check("改完时间点也解析出来了", payload["data"]["time_display"] == "14:30", body[:200])
        check("改完倒计时重新算了", isinstance(payload["data"]["days_left"], int), payload["data"])

        status, body = call("PUT", "/api/exams/%d" % editable_id, {"name": "冒烟改期（只改名字）%s" % tag})
        check("只改名字时日期保持原值", status == 200 and as_json(body)["data"]["date"].startswith("2031-05-20"), body[:200])

        status, body = call("PUT", "/api/exams/%d" % editable_id, {"date": "2031-13-45"})
        check("日期填错返回 400（不是 500）", status == 400, body[:160])

        status, body = call("PUT", "/api/exams/%d" % editable_id, {"date": ""})
        check("把必填日期清空返回 400", status == 400, body[:160])

    # 项目：日期可以改也可以清空
    status, body = call("POST", "/api/projects", {"name": "冒烟日期项目 %s" % tag, "due_date": "2031-03-03"})
    project_date_id = (as_json(body) or {}).get("data", {}).get("id")
    if project_date_id:
        track("DELETE", "/api/projects/%d" % project_date_id)
        status, body = call("PUT", "/api/projects/%d" % project_date_id, {"due_date": "2031-06-06"})
        check("改项目截止日期成功", status == 200 and as_json(body)["data"]["due_date"] == "2031-06-06", body[:200])
        status, body = call("PUT", "/api/projects/%d" % project_date_id, {"due_date": ""})
        check("清空项目截止日期成功", status == 200 and as_json(body)["data"]["due_date"] is None, body[:200])

    # 后台「改」：清空选填文本必须真的落库；必填文本清空要返回 400，不能 500 或悄悄忽略
    print("\n[编辑清空选填文本 / 必填校验]")
    clear_cases = [
        ("projects", {"name": "冒烟清空项目 %s" % tag, "summary": "旧简介", "role": "旧角色", "link": "https://example.org/a", "note": "旧备注"},
         {"summary": "", "role": "", "link": "", "note": ""}, ["summary", "role", "link", "note"]),
        ("schedule", {"week_day": 7, "period": 11, "course": "冒烟清空课程 %s" % tag, "room": "旧教室", "teacher": "旧老师", "note": "旧备注",
                      "period_span": 1, "week_from": 1, "week_to": 18, "week_parity": "all"},
         {"room": "", "teacher": "", "note": ""}, ["room", "teacher", "note"]),
        ("papers", {"topic": "冒烟清空论文 %s" % tag, "direction": "旧方向", "note": "旧备注"}, {"direction": "", "note": ""}, ["direction", "note"]),
        ("targets", {"school": "冒烟清空学校 %s" % tag, "major": "旧专业", "city": "旧城市", "note": "旧备注", "link": "https://example.org/b"},
         {"city": "", "note": "", "link": ""}, ["city", "note", "link"]),
        ("exams", {"name": "冒烟清空考试 %s" % tag, "date": "2031-02-02", "note": "旧备注"}, {"note": ""}, ["note"]),
    ]
    for endpoint, payload, change, fields in clear_cases:
        status, body = call("POST", "/api/%s" % endpoint, payload)
        item_id = (as_json(body) or {}).get("data", {}).get("id")
        if not item_id:
            check("%s 清空选填文本" % endpoint, False, "创建失败：%s" % body[:120])
            continue
        track("DELETE", "/api/%s/%d" % (endpoint, item_id))
        status, body = call("PUT", "/api/%s/%d" % (endpoint, item_id), change)
        data = (as_json(body) or {}).get("data") or {}
        check("%s 清空选填文本真的落库" % endpoint, status == 200 and all(data.get(field) in (None, "") for field in fields), body[:200])

    for endpoint, payload, change in [
        ("projects", {"name": "冒烟必填校验项目 %s" % tag}, {"name": ""}),
        ("papers", {"topic": "冒烟必填校验论文 %s" % tag}, {"topic": ""}),
        ("targets", {"school": "冒烟必填校验学校 %s" % tag, "major": "数学"}, {"school": ""}),
        ("schedule", {"week_day": 7, "period": 12, "course": "冒烟必填校验课程 %s" % tag, "period_span": 1}, {"course": ""}),
        ("exams", {"name": "冒烟必填校验考试 %s" % tag, "date": "2031-02-02"}, {"name": ""}),
        ("todos", {"title": "冒烟必填校验待办 %s" % tag}, {"title": ""}),
        ("notifications", {"title": "冒烟必填校验通知 %s" % tag, "content": "正文"}, {"title": ""}),
    ]:
        status, body = call("POST", "/api/%s" % endpoint, payload)
        item_id = (as_json(body) or {}).get("data", {}).get("id")
        if not item_id:
            check("%s 清空必填文本返回 400" % endpoint, False, "创建失败：%s" % body[:120])
            continue
        track("DELETE", "/api/%s/%d" % (endpoint, item_id))
        status, body = call("PUT", "/api/%s/%d" % (endpoint, item_id), change)
        error = (as_json(body) or {}).get("error") or {}
        check("%s 清空必填文本返回 400" % endpoint, status == 400 and error.get("code") == "empty_field", "%s %s" % (status, body[:160]))

    # 「查」：LIKE 的通配符按字面匹配，搜索含 % 的标题不会把全部记录都命中
    status, body = call("GET", "/api/notifications?q=%25")
    check("搜索关键词里的 % 按字面匹配", status == 200 and len((as_json(body) or {}).get("data") or []) == 0, body[:160])
    status, body = call("GET", "/api/projects?q=__no_such_project__")
    check("搜索关键词里的 _ 按字面匹配", status == 200 and len((as_json(body) or {}).get("data") or []) == 0, body[:160])

    # 通用兜底：每个资源的空体局部更新都不应该 500
    fixtures = [
        ("notifications", {"title": "冒烟空体通知 %s" % tag}),
        ("schedule", {"week_day": 6, "period": 12, "course": "冒烟空体课 %s" % tag}),
        ("exams", {"name": "冒烟空体考试 %s" % tag, "date": "2031-02-02"}),
        ("todos", {"title": "冒烟空体待办 %s" % tag}),
        ("papers", {"topic": "冒烟空体论文 %s" % tag}),
        ("projects", {"name": "冒烟空体项目 %s" % tag}),
        ("targets", {"school": "冒烟空体学校 %s" % tag, "major": "冒烟专业"}),
    ]
    for endpoint, payload in fixtures:
        status, body = call("POST", "/api/%s" % endpoint, payload)
        item_id = (as_json(body) or {}).get("data", {}).get("id")
        if not item_id:
            check("%s 空体局部更新" % endpoint, False, "创建失败：%s" % body[:120])
            continue
        track("DELETE", "/api/%s/%d" % (endpoint, item_id))
        status, body = call("PUT", "/api/%s/%d" % (endpoint, item_id), {})
        check("%s 空体局部更新不报 500" % endpoint, status < 500, "%s %s" % (status, body[:140]))
        status, body = call("PUT", "/api/%s/%d" % (endpoint, item_id), {"不存在的字段": 1})
        check("%s 未知字段不报 500" % endpoint, status < 500, "%s %s" % (status, body[:140]))

    # ---------------- 考研目标院校 ----------------
    print("\n[考研目标院校]")
    status, body = call("POST", "/api/targets", {
        "school": "华中科技大学",
        "major": "计算机科学与技术",
        "tier": "reach",
        "city": "武汉",
        "exam_date": "2029-12-22",
        "note": "专业课 408，需要早点准备数学",
    })
    payload = as_json(body)
    check("POST 新增目标院校", status == 201 and payload["data"]["school"] == "华中科技大学", body[:200])
    target_id = payload["data"]["id"] if payload and payload.get("data") else None
    if target_id:
        track("DELETE", "/api/targets/%d" % target_id)
        check("返回档次标签", payload["data"]["tier_label"] == "冲刺", payload["data"])
        check("算出考试倒计时", isinstance(payload["data"]["days_left"], int), payload["data"])

        status, body = call("PUT", "/api/targets/%d" % target_id, {"tier": "match"})
        check("只改档次不影响其他字段", status == 200 and as_json(body)["data"]["tier"] == "match"
              and as_json(body)["data"]["school"] == "华中科技大学", body[:200])

        status, body = call("PUT", "/api/targets/%d" % target_id, {"exam_date": ""})
        check("可以清空考试日期", status == 200 and as_json(body)["data"]["exam_date"] is None, body[:200])

        status, body = call("PUT", "/api/targets/%d" % target_id, {})
        check("空体局部更新不报 500", status < 500, body[:160])

    status, body = call("POST", "/api/targets", {"school": "只有学校"})
    check("缺专业时被拒绝", status == 400, body[:160])

    status, body = call("GET", "/api/targets")
    payload = as_json(body)
    stats = payload.get("meta", {}).get("stats", {})
    check("目标列表带统计", {"total", "by_tier"} <= set(stats), stats)
    check("统计里有冲刺/稳妥/保底", {"reach", "match", "safe"} <= set(stats.get("by_tier", {})), stats.get("by_tier"))

    # ---------------- 教学周 / 单双周 ----------------
    print("\n[教学周与单双周]")
    status, body = call("GET", "/api/settings")
    payload = as_json(body)
    check("GET /api/settings 可用", status == 200 and "current_week" in payload["data"], body[:200])
    before = payload["data"].get("semester_start")
    check("能算出当前教学周", isinstance(payload["data"].get("current_week"), int), payload["data"])

    status, body = call("PUT", "/api/settings", {"semester_start": "2026-09-07"})
    payload = as_json(body)
    check("PUT /api/settings 设置学期开始", status == 200 and payload["data"]["changed"]["semester_start"] == "2026-09-07", body[:200])

    status, body = call("GET", "/api/schedule")
    meta = as_json(body).get("meta", {})
    check("课表 meta 带周次列表", isinstance(meta.get("weeks"), list) and len(meta.get("weeks")) >= 10, str(meta.get("weeks"))[:120])

    odd_slot = {"week_day": 7, "period": 5, "course": "冒烟测试单周课 %s" % tag, "period_span": 2,
                "week_from": 1, "week_to": 4, "week_parity": "odd"}
    status, body = call("POST", "/api/schedule", odd_slot)
    payload = as_json(body)
    check("新增单周连堂课", status == 201 and payload["data"]["period_span"] == 2 and payload["data"]["week_parity"] == "odd", body[:220])
    odd_id = payload["data"]["id"] if payload and payload.get("data") else None
    if odd_id:
        track("DELETE", "/api/schedule/%d" % odd_id)
        check("连堂算出结束节次与结束时间", payload["data"]["end_period"] == 6 and payload["data"]["end"], payload["data"])

    even_slot = dict(odd_slot, course="冒烟测试双周课 %s" % tag, week_from=5, week_to=8, week_parity="even")
    status, body = call("POST", "/api/schedule", even_slot)
    payload = as_json(body)
    check("同一格子但周次不重叠可以共存", status == 201, body[:220])
    even_id = payload["data"]["id"] if payload and payload.get("data") else None
    if even_id:
        track("DELETE", "/api/schedule/%d" % even_id)

    status, body = call("POST", "/api/schedule", dict(odd_slot, course="冒烟测试冲突 %s" % tag))
    check("周次重叠且同为单周时仍然 409", status == 409, body[:220])

    status, body = call("GET", "/api/schedule?week=2")
    items = ensure_list(as_json(body))
    check("week=2 只返回单周且周次覆盖的课", all(i["week_parity"] in ("all", "odd") for i in items[:50]), body[:160])
    check("week=2 不包含双周课", all(i["week_parity"] != "even" for i in items), str([i["week_parity"] for i in items])[:120])

    status, body = call("GET", "/api/dashboard")
    data = as_json(body)["data"]
    check("仪表盘带周次信息", "week" in data["date"] and "week_label" in data["date"], data["date"])
    check("今日课表条目带连堂与周次", all("period_span" in i and "week_label" in i for i in data["schedule"]["items"]), data["schedule"]["items"][:1])

    if before is not None:
        call("PUT", "/api/settings", {"semester_start": before})

    # ---------------- 前台端口：只读 + 无后台痕迹 ----------------
    print("\n[前台端口：只能看，改不动]")
    status, body = call("POST", "/api/projects", {"name": "__PROBE__不该写进去"}, base=PUBLIC_BASE)
    check("前台端口写接口被拒（403）", status == 403, "%s %s" % (status, body[:160]))
    check("前台端口拒绝理由不提后台", "后台" not in body, body[:160])
    status, body = call("PUT", "/api/settings", {"student_name": "x"}, base=PUBLIC_BASE)
    check("前台端口改设置被拒", status == 403, "%s %s" % (status, body[:120]))
    status, body = call("DELETE", "/api/todos/1", base=PUBLIC_BASE)
    check("前台端口删数据被拒", status == 403, "%s %s" % (status, body[:120]))
    status, body = call("POST", "/api/upload", {"x": 1}, base=PUBLIC_BASE)
    check("前台端口上传被拒", status == 403, "%s %s" % (status, body[:120]))

    status, body = call("GET", "/api/admin/session", base=PUBLIC_BASE)
    check("前台端口没有会话接口（404）", status == 404, status)
    status, body = call("GET", "/api/admin/summary", base=PUBLIC_BASE)
    check("前台端口没有后台概览接口（404）", status == 404, status)
    status, body = call("GET", "/admin", base=PUBLIC_BASE)
    check("前台端口没有管理页面（404）", status == 404, status)
    status, body = call("GET", "/api/uploads", base=PUBLIC_BASE)
    check("前台端口不暴露附件列表（404）", status == 404, status)

    status, body = call("GET", "/api/projects", base=PUBLIC_BASE)
    check("前台端口读取接口正常", status == 200 and as_json(body)["ok"] is True, status)

    for page in ("/", "/notifications", "/schedule", "/exams", "/todos", "/papers", "/projects", "/targets"):
        status, body = call("GET", page, base=PUBLIC_BASE)
        has_admin_text = "后台" in body or "/admin" in body
        check("前台 %s 页面没有后台字样/入口" % page, status == 200 and not has_admin_text,
              "status=%s admin=%s" % (status, has_admin_text))

    # ---------------- 后台 ----------------
    print("\n[后台与权限]")
    status, body = call("GET", "/admin")
    check("管理端口可访问 /admin", status == 200 and "后台管理" in body, status)
    status, body = call("GET", "/api/admin/session")
    payload = as_json(body)
    check("会话接口返回权限模式", status == 200 and payload["data"]["mode"] in ("token", "loopback"), body[:160])
    check("本机默认有管理权限", payload["data"]["authenticated"] is True, payload["data"])
    status, body = call("GET", "/api/admin/summary")
    check("后台概览统计可用", status == 200 and "counts" in as_json(body)["data"], body[:200])
    status, body = call("GET", "/static/js/admin.js")
    check("后台脚本可访问", status == 200, status)

    # ---------------- 收尾 ----------------
    # 个人状态的还原统一在 cleanup() 里做（中途失败也会执行）


if __name__ == "__main__":
    try:
        main()
    finally:
        cleanup()
    print("\n结果：%d 项通过，%d 项失败" % (PASSED, FAILED))
    sys.exit(1 if FAILED else 0)
