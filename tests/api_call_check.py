"""静态检查：调用参数校验函数时，关键字参数必须真实存在。

起因：`as_date(..., default=...)` 这种笔误只在「编辑并保存」那条路径上才会抛
TypeError -> 500，语法检查、接口冒烟测试都可能漏掉（考试列表就是只有创建没有编辑的测试，
结果改考试时间一直 500）。这个脚本用 AST + inspect 把这类错误在运行前就抓出来。

用法：python tests/api_call_check.py
"""

import ast
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api import common  # noqa: E402

HELPERS = {
    name: getattr(common, name)
    for name in ("as_text", "as_int", "as_choice", "as_date", "as_bool", "as_float")
    if hasattr(common, name)
}

problems = []
checked = 0
for path in sorted((ROOT / "api").glob("*.py")) + sorted((ROOT).glob("*.py")):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Name) or node.func.id not in HELPERS:
            continue
        checked += 1
        signature = inspect.signature(HELPERS[node.func.id])
        for keyword in node.keywords:
            if keyword.arg is None:
                continue  # **kwargs 展开，跳过
            if keyword.arg not in signature.parameters:
                problems.append(
                    "%s:%d  %s() 没有参数 %r（可用：%s）"
                    % (path.relative_to(ROOT), node.lineno, node.func.id, keyword.arg,
                       ", ".join(signature.parameters))
                )

print("  checked  %d 处校验函数调用" % checked)
if problems:
    print("  FAIL  发现 %d 处参数名错误：" % len(problems))
    for problem in problems:
        print("        " + problem)
    sys.exit(1)

print("  PASS  所有校验函数调用的关键字参数都合法")
sys.exit(0)
