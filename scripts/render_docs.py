# -*- coding: utf-8 -*-
"""由 scripts/catalog.py 渲染指标口径说明表与取数说明。

输出 docs/metrics-definition.md 与 docs/metrics-sql.md。
为避免转义问题，换行与反引号用常量拼接。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)
BT = chr(96)
FENCE = BT * 3

DIRECTION_TEXT = {"up": "越大越好", "down": "越小越好"}


def overview_table():
    lines = [
        "| 编号 | 指标 | 单位 | 方向 | 主数据源 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for m in catalog.METRICS:
        lines.append("| {id} | {name} | {unit} | {d} | {t} |".format(
            id=m["id"], name=m["name"], unit=m["unit"],
            d=DIRECTION_TEXT[m["direction"]], t=m["tables"]))
    return lines


def definition_doc():
    out = []
    out.append("# 会员空间平台 · 试运行周报指标口径说明表")
    out.append("")
    out.append("| 项目 | 内容 |")
    out.append("| --- | --- |")
    out.append("| 口径版本 | v1.0 |")
    out.append("| 适用阶段 | 第四阶段 联调、试运行与上线 |")
    out.append("| 统计时区 | %s |" % catalog.TIMEZONE)
    out.append("| 统计窗口 | %s |" % catalog.WEEK_RULE)
    out.append("| 发送时点 | %s |" % catalog.SEND_RULE)
    out.append("| 指标数量 | %d 项 |" % len(catalog.METRICS))
    out.append("| 单一事实源 | scripts/catalog.py，本文件由 scripts/render_docs.py 渲染，不手工编辑 |")
    out.append("")
    out.append("## 1. 使用说明")
    out.append("")
    out.append("本表是试运行周报的取数契约。周报里的每一个数字都必须能在本表找到对应的定义、公式、数据来源、时间窗与排除规则；五要素缺一不可，缺项视为口径未定义，不得出现在周报中。")
    out.append("")
    out.append("- 统计窗口固定为%s，按事件发生时间归属自然周；跨周的迟到数据在下一周按事件时间回补，周报备注注明回补量。" % catalog.WEEK_RULE)
    out.append("- 时区固定为%s，取数脚本、监控面板、数据库会话三者必须一致，避免周末边界差 8 小时。" % catalog.TIMEZONE)
    out.append("- 周报在%s，因此报告覆盖的是上一个完整自然周，不是发送当周；这样保证每期都是满 7 天可比窗口。" % catalog.SEND_RULE)
    out.append("- 口径变更走第 6 节的流程，历史周报不回改。")
    out.append("")
    out.append("## 2. 指标总览")
    out.append("")
    out.extend(overview_table())
    out.append("")
    out.append("## 3. 逐项口径")
    out.append("")
    for m in catalog.METRICS:
        out.append("### %s %s" % (m["id"], m["name"]))
        out.append("")
        out.append("- **定义**：%s" % m["definition"])
        out.append("- **计算公式**：%s" % m["formula"])
        out.append("- **数据来源**：%s" % m["source"])
        out.append("- **统计时间窗**：%s" % m["window"])
        out.append("- **排除规则**：%s" % m["exclusion"])
        out.append("- **拆分维度**：%s" % m["note"])
        out.append("- **取数实现**：docs/metrics-sql.md 的 %s 小节" % m["id"])
        out.append("")
    out.append("## 4. 统一排除规则")
    out.append("")
    out.append("本节是验收标准第 2 条要求写明的内容，也是第 3 节每条排除规则的共同底座。")
    out.append("")
    out.append("### 4.1 测试账号")
    out.append("")
    out.append("- 判定依据是账号主数据的 is_test 字段为 true，不按账号名、手机号段或邮箱后缀模糊匹配。")
    out.append("- 排除是双端的：既排除测试账号本身（employee、member 主表行），也排除该账号产生的事件行（登录、访问、报名、检索、调用、反馈、工单）。事件表同样带 is_test 冗余列，取数时两端都要判断，避免主表改了标记而历史事件漏排。")
    out.append("- 测试账号清单由运维在账号主数据维护，新增测试账号必须同时把 is_test 置为 true，否则会污染周报。")
    out.append("")
    out.append("### 4.2 软删除记录")
    out.append("")
    out.append("- 判定依据是 deleted_at 非空。业务表统一采用软删除，物理删除只发生在合规要求下的离线归档。")
    out.append("- JOIN 关联的两张表都要判断 deleted_at：主表未删但事件行已删、或事件行未删但主表已删，都不计入。")
    out.append("- 被软删除后又因数据修复重新写入的行仍保留 deleted_at，继续排除，直到走完恢复流程清空该字段。")
    out.append("")
    out.append("### 4.3 规则生效的证明")
    out.append("")
    out.append("规则不能只写在文档里。scripts/run_metrics.py 对 5 个代表性指标同时计算排除前与排除后的数值，差值写入 docs/checks/exclusion-proof.log；差值必须大于 0，否则说明演示数据里没有测试账号或软删除样本，规则未被真正验证。")
    out.append("")
    out.append("### 4.4 明确不排除的内容")
    out.append("")
    out.append("为避免选择性美化，以下内容照常计入：发布窗口内的探活失败、5xx 请求的响应时间、候补转正前的报名、未关闭的遗留工单。排除规则只针对测试与已删除数据，不针对不好看的数据。")
    out.append("")
    out.append("## 5. 环比与数值规则")
    out.append("")
    out.append("| 指标类型 | 环比算法 | 展示格式 | 示例 |")
    out.append("| --- | --- | --- | --- |")
    out.append("| 计数类 | (本周 - 上周) / 上周 × 100% | 百分比，保留 1 位小数 | 21 人比 18 人，环比 +16.7% |")
    out.append("| 比率类 | 本周值 - 上周值 | 百分点差，保留 2 位小数 | 99.812% 比 99.901%，环比 -0.089 pp |")
    out.append("| 时长类 | (本周 - 上周) / 上周 × 100% | 百分比，保留 1 位小数 | 22.4 分钟比 25.1 分钟，环比 -10.8% |")
    out.append("")
    out.append("- 上周为 0 且本周大于 0 时，环比写「新增」，不做除零。")
    out.append("- 两周都为 0 时，环比写「持平」。")
    out.append("- 相对变化绝对值不超过 0.5% 时按「持平」处理，避免噪声被读成趋势。")
    out.append("- 比率类与时长类同时标注方向：方向为越小越好的指标，环比为负是改善。")
    out.append("")
    out.append("## 6. 口径变更流程")
    out.append("")
    out.append("1. 修改 scripts/catalog.py 中对应指标的字段，不直接改渲染产物。")
    out.append("2. 重跑 scripts/render_docs.py 与 scripts/verify_report.py，校验通过才可发布。")
    out.append("3. 口径版本号加 0.1，并在周报附录的口径变更记录里写明变更项、原因、生效周。")
    out.append("4. 历史周报保持原口径，不回溯重算；跨版本对比时在周报备注注明口径差异。")
    out.append("")
    return NL.join(out) + NL


def sql_doc():
    out = []
    out.append("# 取数 SQL 与监控面板说明")
    out.append("")
    out.append("本文件与 docs/metrics-definition.md 一一对应，%d 个指标每个都给出一条可直接执行的取数语句；带监控面板的指标另给面板查询式。" % len(catalog.METRICS))
    out.append("")
    out.append("## 0. 运行前提")
    out.append("")
    out.append("- 表名省略 schema 前缀：业务表在生产库的 app schema 下，监控结果表在 ops schema 下；演示库为单文件 SQLite，表名一致。")
    out.append("- " + BT + ":ws" + BT + " 与 " + BT + ":we" + BT + " 是统计窗口边界的命名参数，以参数字典绑定（如 sqlite3 的 execute(sql, {\"ws\": ..., \"we\": ...})），不做字符串拼接；闭区间，取值形如 2026-11-23 00:00:00 与 2026-11-29 23:59:59，时区 Asia/Shanghai。")
    out.append("- 取数账号只读，仅授予 app 与 ops 两个 schema 的 SELECT 权限；周报取数不得在生产主库上执行聚合，统一走只读副本。")
    out.append("- 一键复跑：python scripts/run_metrics.py，输出 docs/checks/metrics-run.log。")
    out.append("")
    for m in catalog.METRICS:
        out.append("## %s %s" % (m["id"], m["name"]))
        out.append("")
        out.append(FENCE + "sql")
        out.append(m["sql"].strip())
        out.append(FENCE)
        out.append("")
        if m.get("panel"):
            out.append("- 监控面板：%s" % m["panel"])
        else:
            out.append("- 监控面板：无，离线取数。")
        if m.get("breakdown_sql"):
            out.append("- 拆分查询，用于备注列的分级展示：")
            out.append("")
            out.append(FENCE + "sql")
            out.append(m["breakdown_sql"].strip())
            out.append(FENCE)
            out.append("")
        out.append("- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。")
        out.append("")
    return NL.join(out) + NL


def main():
    docs = os.path.join(ROOT, "docs")
    os.makedirs(docs, exist_ok=True)
    d1 = definition_doc()
    d2 = sql_doc()
    with open(os.path.join(docs, "metrics-definition.md"), "w", encoding="utf-8", newline=NL) as f:
        f.write(d1)
    with open(os.path.join(docs, "metrics-sql.md"), "w", encoding="utf-8", newline=NL) as f:
        f.write(d2)
    print("metrics-definition.md chars=%d" % len(d1))
    print("metrics-sql.md chars=%d" % len(d2))
    print("metrics=%d" % len(catalog.METRICS))


if __name__ == "__main__":
    main()
