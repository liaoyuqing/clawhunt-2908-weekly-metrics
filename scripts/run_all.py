# -*- coding: utf-8 -*-
"""一键复跑：生成演示库、渲染文档、执行取数、出示例周报与 Word、自检与负向对照。

用法：python scripts/run_all.py
输出：docs/checks/all.log 记录每一步的退出码与输出摘要，任一步失败即中止并返回非零。
"""
import os
import subprocess
import sys
import time

CHILD_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECKS = os.path.join(ROOT, "docs", "checks")

STEPS = [
    ("生成演示库", "scripts/build_demo_db.py"),
    ("渲染口径文档", "scripts/render_docs.py"),
    ("执行取数", "scripts/run_metrics.py"),
    ("渲染示例周报", "scripts/render_sample.py"),
    ("生成 Word 版", "scripts/build_docx.py"),
    ("自检断言", "scripts/verify_report.py"),
    ("负向对照", "scripts/negative_control.py"),
]


def sanitize(text):
    return text.replace(ROOT, "<repo>").replace(ROOT.replace("\\", "/"), "<repo>")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    os.makedirs(CHECKS, exist_ok=True)
    lines = ["一键复跑日志", ""]
    lines.append("步骤共 %d 个，任一步返回非零即中止。" % len(STEPS))
    lines.append("")
    lines.append("| 序号 | 步骤 | 命令 | 退出码 | 用时秒 | 输出摘要 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    total = 0.0
    bad = 0
    for i, (title, script) in enumerate(STEPS, 1):
        t0 = time.time()
        proc = subprocess.run([sys.executable, script], cwd=ROOT, env=CHILD_ENV,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        cost = time.time() - t0
        total += cost
        out = sanitize((proc.stdout or "") + (proc.stderr or "")).strip()
        tail = out.split("\n")[-1] if out else ""
        if len(tail) > 120:
            tail = tail[:120] + "…"
        lines.append("| %d | %s | python %s | %d | %.1f | %s |" % (
            i, title, script, proc.returncode, cost, tail.replace("|", "/")))
        print("[%d/%d] %s -> exit %d" % (i, len(STEPS), title, proc.returncode))
        if proc.returncode != 0:
            bad += 1
            print(out[-1500:])
            break
    lines.append("")
    lines.append("总用时 %.1f 秒，失败步骤 %d 个。" % (total, bad))
    lines.append("结论：" + ("全部步骤通过" if bad == 0 else "存在失败步骤，见上表"))
    text = "\n".join(lines) + "\n"
    with open(os.path.join(CHECKS, "all.log"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(text)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
