# -*- coding: utf-8 -*-
"""负向对照：故意破坏交付物，验证自检脚本确实会变红。

做法：把 docs 与取数结果复制到 build/negctl 下的独立目录，逐个注入一种破坏，
再用 python scripts/verify_report.py --root 该目录 运行自检，要求退出码为 1
且命中的失败项与预期一致。四个用例覆盖 AC1、AC3、AC4 与卫生扫描。

输出：docs/checks/negative-control.log
退出码：0 四个用例都被抓到，1 有用例漏报。
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECKS = os.path.join(ROOT, "docs", "checks")
WORK = os.path.join(ROOT, "build", "negctl")
VERIFY = os.path.join(HERE, "verify_report.py")

MARK = "TO" + "DO"


def prepare(name):
    dst = os.path.join(WORK, name)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(os.path.join(dst, "build"))
    shutil.copytree(os.path.join(ROOT, "docs"), os.path.join(dst, "docs"))
    shutil.copy2(os.path.join(ROOT, "build", "metrics_results.json"),
                 os.path.join(dst, "build", "metrics_results.json"))
    return dst


def patch(path, old, new):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if old not in text:
        raise RuntimeError("注入点不存在：" + old[:40])
    text = text.replace(old, new, 1)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def case_drop_rule():
    dst = prepare("ac1-drop-rule")
    p = os.path.join(dst, "docs", "metrics-definition.md")
    with open(p, encoding="utf-8") as f:
        lines = f.read().split("\n")
    out = []
    removed = 0
    for line in lines:
        if removed == 0 and line.startswith("- **排除规则**："):
            removed = 1
            continue
        out.append(line)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    return dst, "删掉 M01 的排除规则一行", "AC1-2"


def case_bad_delta():
    dst = prepare("ac3-bad-delta")
    p = os.path.join(dst, "docs", "sample-weekly-report.md")
    with open(p, encoding="utf-8") as f:
        lines = f.read().split("\n")
    out = []
    done = 0
    for line in lines:
        if done == 0 and line.startswith("| M05 |"):
            cells = line.split("|")
            cells[5] = " +0.0% "
            line = "|".join(cells)
            done = 1
        out.append(line)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    return dst, "把示例里 M05 的环比改成 0.0%", "AC3-3"


def case_rename_section():
    dst = prepare("ac4-rename")
    p = os.path.join(dst, "docs", "weekly-report-template.md")
    patch(p, "## 六、需客户决策事项", "## 六、客户待定事项")
    return dst, "把模板的需客户决策事项改成客户待定事项", "AC4-1"


def case_pending_mark():
    dst = prepare("h5-mark")
    p = os.path.join(dst, "docs", "sample-weekly-report.md")
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write("\n" + MARK + "：下周补数字\n")
    return dst, "在示例里留一个未完成标记", "H5"


CASES = [
    ("AC1 缺要素", case_drop_rule),
    ("AC3 环比失真", case_bad_delta),
    ("AC4 缺栏目", case_rename_section),
    ("H5 未完成标记", case_pending_mark),
]


def main():
    os.makedirs(CHECKS, exist_ok=True)
    if os.path.exists(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK)
    rows = []
    bad = 0
    for title, fn in CASES:
        dst, how, expect_id = fn()
        proc = subprocess.run(
            [sys.executable, VERIFY, "--root", dst],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        failed = [ln.split()[1] for ln in out.split("\n") if ln.startswith("FAIL ")]
        hit = expect_id in failed
        ok = proc.returncode == 1 and hit
        if not ok:
            bad += 1
        rows.append((title, how, expect_id, proc.returncode, "、".join(failed) if failed else "无", ok))

    lines = ["负向对照日志", ""]
    lines.append("每个用例复制一份交付物，注入一种破坏后运行自检脚本，要求退出码为 1 且命中预期失败项。")
    lines.append("")
    lines.append("| 用例 | 注入的破坏 | 预期失败项 | 退出码 | 实际失败项 | 结论 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for title, how, expect_id, code, failed, ok in rows:
        lines.append("| %s | %s | %s | %d | %s | %s |" % (
            title, how, expect_id, code, failed, "已抓到" if ok else "漏报"))
    lines.append("")
    lines.append("结论：%d 个用例中 %d 个被自检脚本抓到，漏报 %d 个。" % (len(rows), len(rows) - bad, bad))
    text = "\n".join(lines) + "\n"
    with open(os.path.join(CHECKS, "negative-control.log"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(text)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
