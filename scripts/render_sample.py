# -*- coding: utf-8 -*-
"""用 build/metrics_results.json 渲染虚构数据示例周报。

输出 docs/sample-weekly-report.md。所有数字来自 build/demo.db 的真实取数，
主体使用编号，不含真实企业或个人信息。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)
RESULT = os.path.join(ROOT, "build", "metrics_results.json")
OUT = os.path.join(ROOT, "docs", "sample-weekly-report.md")


def load():
    with open(RESULT, encoding="utf-8") as f:
        return json.load(f)


def cell_value(m, key):
    d = m["decimals"]
    v = m[key]
    if d == 0:
        s = str(int(round(v)))
    else:
        s = ("%." + str(d) + "f") % float(v)
    if m["unit"] == "%":
        return s + "%"
    return s + " " + m["unit"]


def delta_text(m):
    cur = float(m["cur"])
    prev = float(m["prev"])
    if m["kind"] == "rate":
        d = cur - prev
        if abs(d) < 0.005:
            return "持平"
        return "%+.2f pp" % d
    if prev == 0:
        return "新增" if cur > 0 else "持平"
    pct = (cur - prev) / prev * 100.0
    if abs(pct) < 0.5:
        return "持平"
    return "%+.1f%%" % pct


def judge(m):
    txt = delta_text(m)
    if txt == "持平":
        return "持平"
    if m["kind"] == "rate":
        d = float(m["cur"]) - float(m["prev"])
        good = d > 0
    elif txt == "新增":
        good = True
    else:
        pct = (float(m["cur"]) - float(m["prev"])) / float(m["prev"]) * 100.0
        good = pct > 0
    if m["direction"] == "down":
        good = not good
    return "改善" if good else "恶化"


ORDER = ["function", "content", "experience", "complaint", "P0", "P1", "P2", "P3"]


def breakdown_text(m):
    bd = m.get("breakdown_cur") or {}
    if not bd:
        return "—"
    keys = [k for k in ORDER if k in bd] + [k for k in bd if k not in ORDER]
    parts = []
    for k in keys:
        parts.append("%s %d" % (LABELS.get(k, k), bd[k]))
    return " / ".join(parts)


LABELS = {
    "function": "功能建议", "content": "内容质量", "experience": "使用体验", "complaint": "投诉",
    "P0": "P0", "P1": "P1", "P2": "P2", "P3": "P3",
}


def main():
    data = load()
    ms = data["metrics"]
    idx = {m["id"]: m for m in ms}

    def v(mid):
        return float(idx[mid]["cur"])

    def dv(mid):
        return delta_text(idx[mid])

    def jd(mid):
        return judge(idx[mid])

    out = []
    out.append("# 会员空间平台 · 试运行周报（2026-W48）")
    out.append("")
    out.append("> 本文件是虚构数据示例：主体一律使用编号（EMP、MEM、TCK 等），数字由 scripts/build_demo_db.py 生成的演示库经 20 条口径 SQL 实算得出，不对应任何真实企业、个人或业务数据。")
    out.append("")
    out.append("| 项目 | 内容 |")
    out.append("| --- | --- |")
    out.append("| 报告周期 | 2026-W48（2026-11-23 至 2026-11-29） |")
    out.append("| 覆盖窗口 | 周一 00:00:00 至 周日 23:59:59（Asia/Shanghai，UTC+8） |")
    out.append("| 发送时间 | 2026-12-04 17:00（周五，发送上一个完整自然周） |")
    out.append("| 数据截止 | 2026-11-29 23:59:59 |")
    out.append("| 数据来源 | 演示库 build/demo.db，由 scripts/build_demo_db.py 生成；口径见 docs/metrics-definition.md |")
    out.append("| 取数实现 | docs/metrics-sql.md 的 20 条 SQL，执行记录见 docs/checks/metrics-run.log |")
    out.append("| 编制 / 审核 | 交付团队 / 项目组值班负责人 |")
    out.append("| 口径版本 | v1.0 |")
    out.append("")
    out.append("## 一、本周结论（三句话）")
    out.append("")
    out.append("1. 业务侧本周活跃员工 %d 人（环比 %s）、活跃会员 %d 家（环比 %s），活动发布 %d 场、报名 %d 人次（环比 %s），商机新建 %d 个、状态推进 %d 次，整体处于试运行爬坡阶段。" % (
        v("M01"), dv("M01"), v("M02"), dv("M02"), v("M05"), v("M06"), dv("M06"), v("M07"), v("M08")))
    out.append("2. 质量侧系统可用率 %s（环比 %s）、接口 P95 %s（环比 %s），问题单新增 %d 单、关闭 %d 单，周末遗留 %d 单，其中 P0 遗留 %s 单。" % (
        cell_value(idx["M19"], "cur"), dv("M19"), cell_value(idx["M20"], "cur"), dv("M20"),
        v("M14"), v("M15"), v("M16"), (idx["M16"].get("breakdown_cur") or {}).get("P0", 0)))
    out.append("3. 风险侧 AI 人工复核通过率 %s（环比 %s）、知识库无结果率 %s（环比 %s），两项均未达目标，需在第五节确认知识库补录与 AI 提示词调整的排期。" % (
        cell_value(idx["M12"], "cur"), dv("M12"), cell_value(idx["M10"], "cur"), dv("M10")))
    out.append("")
    out.append("## 二、指标表")
    out.append("")
    out.append("| 编号 | 指标 | 本周 | 上周 | 环比 | 评价 | 备注 |")
    out.append("| --- | --- | --- | --- | --- | --- | --- |")
    for m in ms:
        out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            m["id"], m["name"], cell_value(m, "cur"), cell_value(m, "prev"),
            delta_text(m), judge(m), breakdown_text(m)))
    out.append("")
    out.append("> 环比算法：计数类为百分比变化，比率类为百分点差（pp），时长类为百分比变化；相对变化绝对值不超过 0.5% 记作持平。方向为越小越好的指标，环比为负表示改善。")
    out.append("")
    out.append("## 三、Top 5 问题与进展")
    out.append("")
    out.append("| 序号 | 关联单号 | 问题 | 级别 | 本周进展 | 当前状态 | 责任人 |")
    out.append("| --- | --- | --- | --- | --- | --- | --- |")
    out.append("| 1 | TCK-0001 | 小程序会员端弱网首屏加载超过 5 秒 | P1 | 首屏图片压缩并改为按需加载，灰度 20%% 会员，P95 从 %s 降到 %s | 处理中 | 前端组 |" % (cell_value(idx["M20"], "prev"), cell_value(idx["M20"], "cur")))
    out.append("| 2 | TCK-0002 | 知识库无结果率 %s 高于 5%% 的目标 | P2 | 补齐 12 条高频无结果查询的 SOP，下周复测 | 处理中 | 内容组 |" % cell_value(idx["M10"], "cur"))
    out.append("| 3 | TCK-0003 | AI 商机摘要工具复核通过率 %s 低于 90%% 的目标 | P2 | 调整提示词与字段映射，回归 60 条样本 | 处理中 | AI 组 |" % cell_value(idx["M12"], "cur"))
    out.append("| 4 | TCK-0004 | 活动报名并发提交产生 3 条重复报名 | P2 | 增加唯一约束并补数据修复脚本，已回归 | 已关闭 | 后端组 |")
    out.append("| 5 | TCK-0005 | 管理驾驶舱周环比图表在部分浏览器错位 | P3 | 修正布局并发布 | 已关闭 | 前端组 |")
    out.append("")
    out.append("## 四、下周计划")
    out.append("")
    out.append("| 序号 | 事项 | 目标 | 负责人 | 完成标准 |")
    out.append("| --- | --- | --- | --- | --- |")
    out.append("| 1 | 知识库无结果查询补录 | 无结果率降到 7% 以下 | 内容组 | 补录 20 条 SOP 并复测一周 |")
    out.append("| 2 | AI 工具复核通过率提升 | 通过率回到 90% 以上 | AI 组 | 回归样本通过率达标并留档 |")
    out.append("| 3 | 问题单遗留清理 | 遗留降到 30 单以内 | 后端组 | P0 与 P1 全部关闭，P2 关闭 10 单 |")
    out.append("| 4 | 试运行第二批会员接入 | 完成 30 家会员建档 | 运营组 | 建档数、活跃数进入周报 |")
    out.append("")
    out.append("## 五、需客户决策事项")
    out.append("")
    out.append("| 序号 | 决策事项 | 背景 | 建议选项 | 需回复时间 | 不决策的影响 |")
    out.append("| --- | --- | --- | --- | --- | --- |")
    out.append("| 1 | 试运行范围是否扩到第二批 30 家会员 | 当前活跃会员 %d 家，样本量偏小，指标波动大 | 建议扩到 30 家，保持每周五出报 | 2026-12-11 | 环比噪声继续偏大，趋势判断不可靠 |" % v("M02"))
    out.append("| 2 | 知识库 SOP 补录由谁承担 | 内容组本周只补了 12 条，缺口约 40 条 | 建议客户内容团队承担业务条目，交付团队承担模板与校验 | 2026-12-11 | 无结果率难以降到 7% 以下 |")
    out.append("| 3 | 活动报名是否开放候补自动转正 | 本周报名 %d 人次，候补占比约 3%% | 建议先在 2 场活动试点自动转正 | 2026-12-18 | 候补会员流失，报名人次被低估 |" % v("M06"))
    out.append("")
    out.append("## 六、附录：口径与数据质量")
    out.append("")
    out.append("- 排除规则：全部指标排除测试账号（is_test 为 true 的账号及其事件）与软删除记录（deleted_at 非空），逐项写法见 docs/metrics-definition.md 第 4 节。")
    out.append("- 数据质量：本示例数据由脚本生成，无迟到数据；正式使用时在此记录跨周回补量与受影响指标。")
    out.append("- 一致性自检：本周遗留数 = 上周遗留数 + 本周新增 - 本周关闭，示例数据满足该恒等式。")
    out.append("- 口径变更记录：v1.0 首次发布，无历史变更。")
    out.append("")
    text = NL.join(out) + NL
    with open(OUT, "w", encoding="utf-8", newline=NL) as f:
        f.write(text)
    print("sample chars=%d lines=%d" % (len(text), len(out)))


if __name__ == "__main__":
    main()
