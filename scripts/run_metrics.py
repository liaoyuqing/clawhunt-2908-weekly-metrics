# -*- coding: utf-8 -*-
"""对演示库执行 20 条指标 SQL，输出结果与日志。

输出：
- build/metrics_results.json  本周与上周的取值、拆分维度
- docs/checks/metrics-run.log 逐项执行记录
- docs/checks/exclusion-proof.log 排除规则生效的前后对比
"""
import json
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "build", "demo.db")
CHECKS = os.path.join(ROOT, "docs", "checks")
NL = chr(10)

CUR = ("2026-11-23 00:00:00", "2026-11-29 23:59:59")
PREV = ("2026-11-16 00:00:00", "2026-11-22 23:59:59")
CUR_LABEL = "2026-W48"
PREV_LABEL = "2026-W47"

NAIVE = [
    ("M01", "活跃员工数",
     "SELECT COUNT(DISTINCT l.employee_id) AS v FROM employee_login l "
     "WHERE l.login_at >= :ws AND l.login_at <= :we AND l.client = 'workbench'"),
    ("M02", "活跃会员数",
     "SELECT COUNT(DISTINCT v.member_id) AS v FROM member_visit v "
     "WHERE v.visited_at >= :ws AND v.visited_at <= :we AND v.channel = 'miniprogram'"),
    ("M06", "活动报名人次",
     "SELECT COALESCE(SUM(r.seat_count), 0) AS v FROM activity_registration r "
     "WHERE r.registered_at >= :ws AND r.registered_at <= :we AND r.status = 'confirmed'"),
    ("M09", "知识库检索次数",
     "SELECT COUNT(*) AS v FROM kb_search k "
     "WHERE k.searched_at >= :ws AND k.searched_at <= :we AND k.source <> 'warmup'"),
    ("M14", "问题单新增数",
     "SELECT COUNT(*) AS v FROM ticket t "
     "WHERE t.opened_at >= :ws AND t.opened_at <= :we AND t.merged_into IS NULL"),
]


def bind(sql, ws, we):
    return sql.replace(":ws", "'" + ws + "'").replace(":we", "'" + we + "'")


def decimals(m):
    if m["kind"] == "count":
        return 0
    if m["id"] == "M19":
        return 3
    if m["kind"] == "rate":
        return 2
    return 1


def run_one(cur, m, win):
    row = cur.execute(bind(m["sql"], win[0], win[1])).fetchone()
    value = 0 if row is None or row[0] is None else row[0]
    breakdown = {}
    if m.get("breakdown_sql"):
        rows = cur.execute(bind(m["breakdown_sql"], win[0], win[1])).fetchall()
        for label, v in rows:
            breakdown[label] = v
    return value, breakdown


def fmt_value(m, value):
    d = decimals(m)
    if d == 0:
        return str(int(round(value)))
    return ("%." + str(d) + "f") % float(value)


def main():
    if not os.path.exists(DB_PATH):
        print("演示库不存在，请先运行 python scripts/build_demo_db.py")
        return 2
    os.makedirs(CHECKS, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    results = []
    lines = []
    lines.append("# 指标取数执行日志")
    lines.append("")
    lines.append("- 生成时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    lines.append("- 数据库：build/demo.db（SQLite，虚构数据）")
    lines.append("- 本周窗口：%s 至 %s（%s）" % (CUR[0], CUR[1], CUR_LABEL))
    lines.append("- 上周窗口：%s 至 %s（%s）" % (PREV[0], PREV[1], PREV_LABEL))
    lines.append("- 时区：%s" % catalog.TIMEZONE)
    lines.append("")
    lines.append("| 编号 | 指标 | 本周 | 上周 | 单位 | 结果行数 | 状态 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")

    ok = 0
    bad = 0
    for m in catalog.METRICS:
        try:
            cv, cb = run_one(cur, m, CUR)
            pv, pb = run_one(cur, m, PREV)
            rows = 1
            status = "OK"
            ok += 1
        except Exception as exc:  # noqa: BLE001
            cv, pv, cb, pb, rows, status = 0, 0, {}, {}, 0, "FAIL " + str(exc)[:60]
            bad += 1
        item = {
            "id": m["id"], "name": m["name"], "unit": m["unit"], "kind": m["kind"],
            "direction": m["direction"], "decimals": decimals(m),
            "cur": cv, "prev": pv, "breakdown_cur": cb, "breakdown_prev": pb,
            "note": m["note"],
        }
        results.append(item)
        lines.append("| %s | %s | %s | %s | %s | %d | %s |" % (
            m["id"], m["name"], fmt_value(m, cv), fmt_value(m, pv), m["unit"], rows, status))

    lines.append("")
    lines.append("共 %d 项，成功 %d 项，失败 %d 项。" % (len(catalog.METRICS), ok, bad))
    with open(os.path.join(CHECKS, "metrics-run.log"), "w", encoding="utf-8", newline=NL) as f:
        f.write(NL.join(lines) + NL)

    proof = []
    proof.append("# 排除规则生效对比（同一窗口、同一数据库）")
    proof.append("")
    proof.append("窗口：%s 至 %s（%s）。排除后为周报口径，未排除为去掉 is_test 与 deleted_at 条件后的朴素计数。" % (CUR[0], CUR[1], CUR_LABEL))
    proof.append("")
    proof.append("| 指标 | 排除后 | 未排除 | 差值 | 结论 |")
    proof.append("| --- | --- | --- | --- | --- |")
    all_positive = True
    for mid, name, sql in NAIVE:
        m = catalog.by_id(mid)
        excluded_value, _ = run_one(cur, m, CUR)
        naive_row = cur.execute(bind(sql, CUR[0], CUR[1])).fetchone()
        naive_value = 0 if naive_row is None or naive_row[0] is None else naive_row[0]
        diff = naive_value - excluded_value
        if diff <= 0:
            all_positive = False
        proof.append("| %s %s | %s | %s | %s | %s |" % (
            mid, name, fmt_value(m, excluded_value), fmt_value(m, naive_value),
            fmt_value(m, diff), "规则生效" if diff > 0 else "规则未生效"))
    proof.append("")
    proof.append("结论：%s" % ("5 个抽样指标的差值均大于 0，排除规则在演示库上确实改变结果。" if all_positive else "存在差值为 0 的指标，需要检查演示数据是否缺少测试账号或软删除样本。"))
    with open(os.path.join(CHECKS, "exclusion-proof.log"), "w", encoding="utf-8", newline=NL) as f:
        f.write(NL.join(proof) + NL)

    payload = {
        "cur_label": CUR_LABEL, "prev_label": PREV_LABEL,
        "cur_window": CUR, "prev_window": PREV,
        "timezone": catalog.TIMEZONE, "metrics": results,
    }
    with open(os.path.join(ROOT, "build", "metrics_results.json"), "w", encoding="utf-8", newline=NL) as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write(NL)

    con.close()
    print("metrics=%d ok=%d fail=%d" % (len(catalog.METRICS), ok, bad))
    print("exclusion_proof_ok=%s" % all_positive)
    return 0 if bad == 0 and all_positive else 1


if __name__ == "__main__":
    sys.exit(main())
