"""前端交互冒烟测试：用无头浏览器真实点击后台的「新增」按钮。

纯静态检查（node --check / 模块链接检查）抓不到运行时报错，比如某个函数里引用了
没有导入的变量——只有真的点一下才会暴露。这个脚本就是干这件事的：

* 逐个模块点击「新增」，断言表单弹窗真的出现、有字段、有提交按钮
* 对待办做一次完整提交，确认数据真的写进去了（写完自动删除）
* 收集页面的 JS 错误

用法：
    python tests/ui_probe.py
    CHROME_PATH="C:\\...\\msedge.exe" python tests/ui_probe.py

需要先启动服务（python app.py），并且本机有 Chrome 或 Edge。
"""

import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ADMIN_BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5001").rstrip("/")
PUBLIC_BASE = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:5000").rstrip("/")
BASE = ADMIN_BASE  # 探针页面、后台点击、数据准备都走管理端口
ROOT = Path(__file__).resolve().parent.parent
PROBE_FILE = ROOT / "static" / "_ui_probe.html"

# 后台口令从 config.py 读（不用环境变量）：探针页面会先把它写进 localStorage，
# 否则配了口令时后台会停在"输入口令"界面，后面的点击测试都跑不了。
sys.path.insert(0, str(ROOT))
try:
    from config import Config as _Config

    ADMIN_TOKEN = (_Config.ADMIN_TOKEN or "").strip()
except Exception:
    ADMIN_TOKEN = ""

BROWSERS = [
    os.getenv("CHROME_PATH", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

MODULES = [
    # key, 名称, 触发「新增」的选择器, 类型
    ("status", "个人状态", '[data-act="status-set"]', "inline"),
    ("notifications", "通知中心", '[data-act="create"]', "form"),
    ("schedule", "课表", '[data-act="create"]', "form"),
    ("exams", "考试节点", '[data-act="create"]', "form"),
    ("todos", "待办清单", '[data-act="add"]', "inline"),
    ("papers", "论文进度", '[data-act="create"]', "form"),
    ("projects", "在做项目", '[data-act="create"]', "form"),
    ("targets", "考研目标", '[data-act="create"]', "form"),
]

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print("  PASS  %s" % name)
    else:
        FAILED += 1
        print("  FAIL  %s  %s" % (name, detail))


def find_browser():
    for path in BROWSERS:
        if path and Path(path).exists():
            return path
    print("找不到 Chrome / Edge，可用 CHROME_PATH 环境变量指定浏览器路径")
    sys.exit(2)


def api(method, path, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"}
    if ADMIN_TOKEN:
        headers["X-Admin-Token"] = ADMIN_TOKEN
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8") or "{}")


PROBE_SCRIPT = """
<script type="module">
  // 探针用：配了后台口令时，先把口令写进 localStorage，admin.js 才会直接进后台界面
  try {
    var seed = '__ADMIN_TOKEN__';
    if (seed && seed.indexOf('__ADMIN') !== 0) localStorage.setItem('mtpan_admin_token', seed);
  } catch (error) {}

  window.__diag = { errors: [] };
  window.addEventListener('error', function (e) { window.__diag.errors.push(String(e.message)); });
  window.addEventListener('unhandledrejection', function (e) {
    window.__diag.errors.push('rejection: ' + String((e.reason && e.reason.message) || e.reason));
  });
  import('/static/js/admin.js');

  var params = new URLSearchParams(location.search);
  var moduleKey = params.get('m') || 'overview';
  var trigger = params.get('t') || '[data-act="create"]';
  var wantSubmit = params.get('submit') === '1';
  var wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  // 轮询等待元素出现：冷启动（浏览器缓存空的第一次）比热启动慢很多
  var waitFor = async function (selector, timeout) {
    var deadline = Date.now() + (timeout || 15000);
    while (Date.now() < deadline) {
      var node = document.querySelector(selector);
      if (node) return node;
      await wait(200);
    }
    return null;
  };

  window.addEventListener('load', async function () {
    var diag = window.__diag;
    diag.module = moduleKey;

    // 如果停在"输入口令"界面（配了 ADMIN_TOKEN 的情况），先真的输一遍口令登录
    var lockInput = await waitFor('[data-token-input]', 4000);
    if (lockInput) {
      diag.lockScreen = true;
      var seedToken = '__ADMIN_TOKEN__';
      if (seedToken.indexOf('__ADMIN') !== 0) {
        lockInput.value = seedToken;
        lockInput.dispatchEvent(new Event('input', { bubbles: true }));
        var submitToken = document.querySelector('[data-act="token-submit"]');
        if (submitToken) submitToken.click();
        diag.tokenSubmitted = true;
      }
    }

    // 等后台侧栏渲染出来（最长 20 秒）
    diag.navReady = !!(await waitFor('#admin-root a[href^="/admin"]', 20000));

    if (moduleKey !== 'overview') {
      var link = await waitFor('a[href="/admin/' + moduleKey + '"]', 10000);
      diag.foundLink = !!link;
      if (link) link.click();
      await wait(1700);
    }

    // 页面上的表单控件（弹窗里的 + 页面内联的）
    diag.pageInputs = document.querySelectorAll('#admin-root input, #admin-root textarea, #admin-root select').length;

    var btn = document.querySelector('#admin-root ' + trigger);
    diag.hasTrigger = !!btn;
    if (btn) {
      btn.click();
      await wait(1000);
    }

    var modal = document.querySelector('.modal');
    diag.modalOpen = !!modal;
    if (modal) {
      var cs = getComputedStyle(modal);
      diag.modalDisplay = cs.display;
      diag.modalOpacity = cs.opacity;
      var rect = modal.getBoundingClientRect();
      diag.modalSize = [Math.round(rect.width), Math.round(rect.height)];
      diag.fields = modal.querySelectorAll('.field').length;
      diag.inputs = modal.querySelectorAll('input, textarea, select').length;
      diag.modalTitle = (modal.querySelector('.modal__title') || {}).textContent || '';
      diag.hasSubmit = !!modal.querySelector('[data-act="submit"]');
      diag.hasUpload = !!modal.querySelector('[data-upload]');
    }

    if (wantSubmit && modal) {
      var textInput = modal.querySelector('input[name="title"]');
      if (textInput) {
        textInput.value = '__PROBE__通知';
        textInput.dispatchEvent(new Event('input', { bubbles: true }));
      }
      var submit = modal.querySelector('[data-act="submit"]');
      if (submit) {
        submit.click();
        await wait(2200);
      }
      diag.modalAfterSubmit = !!document.querySelector('.modal');
      diag.toastText = (document.querySelector('.toast') || {}).textContent || '';
    }

    // 编辑已有考试的时间（就是之前 500 的那条路径）
    if (params.get('edit') === 'exam') {
      var targetId = params.get('id');
      var row = targetId
        ? document.querySelector('#admin-root [data-id="' + targetId + '"]')
        : document.querySelector('#admin-root [data-id]');
      var nameNode = row ? row.querySelector('.exam-node__name') : null;
      diag.targetName = nameNode ? nameNode.textContent.trim() : null;
      // 保险：只允许编辑本次测试自己创建的那条（名字带 __PROBE__），绝不碰真实数据
      var editBtn = null;
      if (nameNode && nameNode.textContent.indexOf('__PROBE__') !== -1) {
        editBtn = row.querySelector('[data-act="edit"]');
      } else if (nameNode) {
        diag.refusedForeignRow = true;
      }
      diag.foundEditButton = !!editBtn;
      if (editBtn) {
        editBtn.click();
        await wait(1000);
        var editModal = document.querySelector('.modal');
        var dateInput = document.querySelector('.modal [name="date"]');
        var timeInput = document.querySelector('.modal [name="time"]');
        diag.editModalTitle = editModal ? (editModal.querySelector('.modal__title') || {}).textContent : null;
        diag.hasDateInput = !!dateInput;
        diag.dateBefore = dateInput ? dateInput.value : null;
        if (dateInput) {
          dateInput.value = '2032-03-08';
          dateInput.dispatchEvent(new Event('input', { bubbles: true }));
        }
        if (timeInput) {
          timeInput.value = '16:45';
          timeInput.dispatchEvent(new Event('input', { bubbles: true }));
        }
        var editSubmit = document.querySelector('.modal [data-act="submit"]');
        if (editSubmit) {
          editSubmit.click();
          await wait(2400);
        }
        diag.modalAfterEdit = !!document.querySelector('.modal');
        diag.editToast = (document.querySelector('.toast') || {}).textContent || '';
        diag.errorToasts = Array.prototype.map
          .call(document.querySelectorAll('.toast--error'), function (t) { return t.textContent.trim(); })
          .join(' | ');
        // 保存后列表应该刷新出新日期
        diag.listHasNewDate = document.querySelector('#admin-root').textContent.indexOf('2032-03-08') !== -1;
        diag.listHasNewTime = document.querySelector('#admin-root').textContent.indexOf('16:45') !== -1;
      }
    }

    var pre = document.createElement('pre');
    pre.id = 'probe-result';
    pre.textContent = JSON.stringify(diag);
    document.body.appendChild(pre);
  });
</script>
"""


def build_probe_page():
    with urllib.request.urlopen(BASE + "/admin", timeout=20) as response:
        page = response.read().decode("utf-8")
    script = PROBE_SCRIPT
    if ADMIN_TOKEN:
        script = script.replace("__ADMIN_TOKEN__", ADMIN_TOKEN)
    page = page.replace("</body>", script + "</body>")
    PROBE_FILE.write_text(page, encoding="utf-8")


def dump_dom(browser, query):
    try:
        result = subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-crash-reporter",
                "--user-data-dir=%s" % (ROOT / ".probe-profile"),
                "--virtual-time-budget=25000",
                "--dump-dom",
                "%s/static/_ui_probe.html%s" % (BASE, query),
            ],
            capture_output=True,
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        return ""
    return result.stdout.decode("utf-8", "replace")


def dump_public(browser, path):
    """直接抓前台真实页面的渲染结果（前台端口，只读展示）。内嵌 PDF 等资源可能拖住虚拟时间，所以带超时。"""
    try:
        result = subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-crash-reporter",
                "--user-data-dir=%s" % (ROOT / ".probe-profile"),
                "--virtual-time-budget=12000",
                "--dump-dom",
                PUBLIC_BASE + path,
            ],
            capture_output=True,
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        return None
    return result.stdout.decode("utf-8", "replace")


def read_diag(dom):
    match = re.search(r'<pre id="probe-result">(.*?)</pre>', dom, re.S)
    if not match:
        return None
    return json.loads(html_lib.unescape(match.group(1)).strip())


def validate_probe_script():
    """把注入的探针脚本抽出来做一次语法检查，避免手写探针 JS 有笔误时白跑一趟浏览器。"""
    inner = PROBE_SCRIPT.split('<script type="module">', 1)[1].rsplit("</script>", 1)[0]
    tmp = ROOT / "_probe_check.mjs"
    tmp.write_text(inner, encoding="utf-8")
    try:
        result = subprocess.run(["node", "--check", str(tmp)], capture_output=True)
        if result.returncode != 0:
            return False, result.stderr.decode("utf-8", "replace").split("\n")[0:6]
        return True, ""
    except FileNotFoundError:
        return True, "（没找到 node，跳过探针脚本语法检查）"
    finally:
        tmp.unlink(missing_ok=True)


def main():
    browser = find_browser()
    print("浏览器：%s\n管理端口：%s\n前台端口：%s\n" % (browser, ADMIN_BASE, PUBLIC_BASE))

    ok, message = validate_probe_script()
    if not ok:
        print("探针脚本本身有语法错误，先修它：")
        print("\n".join(message) if isinstance(message, list) else message)
        return 2
    if message:
        print(message + "\n")

    for label, base in (("管理端口", ADMIN_BASE), ("前台端口", PUBLIC_BASE)):
        try:
            urllib.request.urlopen(base + "/api/status", timeout=10)
        except Exception as error:
            print("无法连接%s %s：%s\n请先启动 python app.py" % (label, base, error))
            return 2

    build_probe_page()
    created_id = None

    try:
        for key, label, trigger, kind in MODULES:
            print("[%s]" % label)
            query = "?m=%s&t=%s" % (key, urllib.parse.quote(trigger))
            diag = read_diag(dump_dom(browser, query))
            if not diag:
                check("%s 探针执行完成" % label, False, "页面没有返回诊断结果（可能有 JS 报错）")
                continue
            check("进入后台模块", diag.get("foundLink") is True, diag)
            check("找到操作按钮 %s" % trigger, diag.get("hasTrigger") is True, diag)

            if kind == "form":
                check("表单弹窗打开", diag.get("modalOpen") is True, "diag=%s" % diag)
                check("弹窗已布局（display 非 none、有尺寸）",
                      diag.get("modalDisplay") != "none" and (diag.get("modalSize") or [0, 0])[1] > 80,
                      diag.get("modalSize"))
                check("弹窗里有表单字段", (diag.get("fields") or 0) >= 1, "fields=%s" % diag.get("fields"))
                check("有提交按钮", diag.get("hasSubmit") is True, diag)
                print("        标题=%s 字段=%s 输入框=%s 尺寸=%s" % (
                    diag.get("modalTitle"), diag.get("fields"), diag.get("inputs"), diag.get("modalSize")))
            else:
                check("页面有可编辑控件", (diag.get("pageInputs") or 0) >= 1, "pageInputs=%s" % diag.get("pageInputs"))
                print("        页面控件=%s（%s）" % (diag.get("pageInputs"), "状态快捷设置" if key == "status" else "内联新增待办"))
            check("没有 JS 报错", not diag.get("errors"), diag.get("errors"))

        print("\n[前台各页渲染]")
        PUBLIC_PAGES = [
            ("/", "仪表盘", 'class="bento"'),
            ("/notifications", "通知中心", 'data-list'),
            ("/schedule", "课表", "data-week"),
            ("/exams", "考试节点", 'data-list'),
            ("/todos", "待办清单", 'data-list'),
            ("/papers", "论文进度", "data-stats"),
            ("/projects", "在做项目", "data-stats"),
            ("/targets", "考研目标院校", "data-stats"),
        ]
        for path, label, marker in PUBLIC_PAGES:
            dom = dump_public(browser, path)
            if dom is None:
                check("%s（%s）渲染完成" % (label, path), False, "超时（页面上可能有内嵌 PDF 这类资源）")
                continue
            check("%s 页面没有报错" % label, "加载失败" not in dom and "is not defined" not in dom,
                  (re.search(r"class=\"empty__text\">([^<]*)<", dom) or [None, ""])[1])
            check("%s 视图已挂载" % label, marker in dom, marker)
            check("%s 标题正确" % label, label in dom, path)

        # 前台是纯展示：任何页面都不应该出现编辑入口，也不能出现「后台」字样
        print("\n[前台是纯展示：无编辑入口、无后台字样]")
        for path, label, _marker in PUBLIC_PAGES:
            dom = dump_public(browser, path)
            if dom is None:
                check("前台 %s 只读检查" % label, False, "页面抓取超时")
                continue
            has_edit = (
                'data-act="create"' in dom
                or 'data-act="edit"' in dom
                or 'data-act="delete"' in dom
                or 'data-act="add"' in dom
                or "data-new-todo" in dom
                or "owner-hint" in dom
            )
            check("前台 %s 没有编辑入口" % label, not has_edit, "found edit affordance")
            check("前台 %s 没有后台字样/链接" % label, "后台" not in dom and "/admin" not in dom and "admin.js" not in dom,
                  "含后台字样")

        print("\n[编辑考试时间（管理端口，之前这里 500）]")
        created_exam = api("POST", "/api/exams", {"name": "__PROBE__改期考试", "date": "2032-01-01"})
        exam_id = (created_exam[1].get("data") or {}).get("id")
        if not exam_id:
            check("准备一条待编辑的考试", False, created_exam)
        else:
            diag = read_diag(dump_dom(browser, "?m=exams&edit=exam&id=%d" % exam_id)) or {}
            check("找到编辑按钮", diag.get("foundEditButton") is True, diag)
            check("只改测试数据（没误碰真实记录）", not diag.get("refusedForeignRow"), diag.get("targetName"))
            check("编辑弹窗打开", diag.get("editModalTitle") is not None, diag.get("editModalTitle"))
            check("弹窗里带出了原日期", diag.get("dateBefore") == "2032-01-01", diag.get("dateBefore"))
            check("提交后弹窗关闭", diag.get("modalAfterEdit") is False, diag)
            check("出现成功提示", "已更新" in (diag.get("editToast") or ""), diag.get("editToast"))
            check("没有错误提示", not (diag.get("errorToasts") or "").strip(), diag.get("errorToasts"))
            check("保存后列表显示新日期", diag.get("listHasNewDate") is True, diag)
            check("保存后列表显示新时间点", diag.get("listHasNewTime") is True, diag)
            # 数据层的一致性由 smoke_test.py 覆盖（PUT /api/exams/<id> 改时间）
            api("DELETE", "/api/exams/%d" % exam_id)

        print("\n[完整提交：通知]")
        diag = read_diag(dump_dom(browser, "?m=notifications&submit=1")) or {}
        check("提交后弹窗关闭", diag.get("modalAfterSubmit") is False, diag)
        check("提交后出现成功提示", "已发布" in (diag.get("toastText") or "") or "已保存" in (diag.get("toastText") or ""),
              diag.get("toastText"))
        _, listing = api("GET", "/api/notifications")
        titles = [item["title"] for item in (listing.get("data") or [])]
        check("数据真的写进了数据库", any(t.startswith("__PROBE__") for t in titles), titles[:5])
        for item in listing.get("data") or []:
            if item["title"].startswith("__PROBE__"):
                created_id = item["id"]
    finally:
        if created_id:
            api("DELETE", "/api/notifications/%d" % created_id)
        if PROBE_FILE.exists():
            PROBE_FILE.unlink()
        profile = ROOT / ".probe-profile"
        if profile.exists():
            shutil.rmtree(profile, ignore_errors=True)

    print("\n结果：%d 项通过，%d 项失败" % (PASSED, FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
