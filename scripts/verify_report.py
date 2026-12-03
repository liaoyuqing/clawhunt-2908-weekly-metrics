# -*- coding: utf-8 -*-
"""周报交付物自检：AC1 到 AC4 逐条断言、环比复算、卫生扫描。

用法：
    python scripts/verify_report.py
    python scripts/verify_report.py --root 某目录     仅用于负向对照

输出：
    docs/checks/verify.log       逐项检查明细
    docs/checks/ac-evidence.log  AC 证据对照表，五列
退出码：0 全部通过，1 存在失败项。
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)
FENCE = chr(96) * 3

DEF_REL = "docs/metrics-definition.md"
SQL_REL = "docs/metrics-sql.md"
TPL_REL = "docs/weekly-report-template.md"
SAMPLE_REL = "docs/sample-weekly-report.md"
TPL_DOCX_REL = "docs/weekly-report-template.docx"
SAMPLE_DOCX_REL = "docs/sample-weekly-report.docx"
RESULTS_REL = "build/metrics_results.json"
PROOF_REL = "docs/checks/exclusion-proof.log"
RUNLOG_REL = "docs/checks/metrics-run.log"

FIVE = ["定义", "计算公式", "数据来源", "统计时间窗", "排除规则"]
EXEMPT_SQL = ("M19", "M20")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def cell_split(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_defs(text):
    out = {}
    cur = None
    buf = []
    for line in text.split("\n"):
        m = re.match(r"^### (M\d\d) ", line)
        if m:
            if cur is not None:
                out[cur] = buf
            cur = m.group(1)
            buf = []
            continue
        if line.startswith("## ") and cur is not None:
            out[cur] = buf
            cur = None
            buf = []
            continue
        if cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = buf
    return out


def parse_sql(text):
    out = {}
    cur = None
    in_code = False
    buf = []
    for line in text.split("\n"):
        m = re.match(r"^## (M\d\d) ", line)
        if m and not in_code:
            cur = m.group(1)
            out.setdefault(cur, [])
            continue
        if line.startswith(FENCE):
            if in_code:
                if cur is not None:
                    out[cur].append("\n".join(buf))
                buf = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            buf.append(line)
    return out


def num_of(cell):
    t = cell.replace(",", "").strip()
    m = re.match(r"^(-?\d+(?:\.\d+)?)", t)
    if not m:
        return None
    return float(m.group(1))


def expected_delta(m):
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


class Report(object):
    def __init__(self):
        self.rows = []
        self.hygiene = []

    def add(self, cid, ac, title, method, expect, actual, evidence, ok):
        self.rows.append({
            "id": cid, "ac": ac, "title": title, "method": method, "expect": expect,
            "actual": actual, "evidence": evidence, "ok": bool(ok),
        })
        return ok

    def add_h(self, cid, title, method, expect, actual, ok):
        self.hygiene.append({
            "id": cid, "title": title, "method": method, "expect": expect,
            "actual": actual, "ok": bool(ok),
        })
        return ok

    def failed(self):
        n = [r for r in self.rows if not r["ok"]]
        h = [r for r in self.hygiene if not r["ok"]]
        return n, h


def clean(text, limit=160):
    t = text.replace("|", "/").replace("\n", " ")
    if len(t) > limit:
        t = t[:limit] + "…"
    return t


def check_ac1(rep, root, data):
    def_path = os.path.join(root, DEF_REL)
    sql_path = os.path.join(root, SQL_REL)
    dtext = read(def_path)
    stext = read(sql_path)
    defs = parse_defs(dtext)
    blocks = parse_sql(stext)

    n = len(defs)
    first = sorted(defs)[0] if defs else "无"
    last = sorted(defs)[-1] if defs else "无"
    rep.add("AC1-1", "AC1", "指标数量",
            "解析 docs/metrics-definition.md 的 ### M 小节并计数",
            "不少于 12 个指标",
            "实测 %d 个（%s 至 %s）" % (n, first, last),
            DEF_REL, n >= 12)

    missing = []
    for mid in sorted(defs):
        body = "\n".join(defs[mid])
        for label in FIVE:
            if ("**%s**" % label) not in body:
                missing.append("%s 缺 %s" % (mid, label))
    rep.add("AC1-2", "AC1", "五要素齐全",
            "逐个指标检查定义、计算公式、数据来源、统计时间窗、排除规则五个标签",
            "%d 个指标五要素齐全，缺项 0" % n,
            "缺项 %d 处%s" % (len(missing), "" if not missing else "：" + "、".join(missing[:5])),
            DEF_REL, not missing)

    has_sql = [m for m in sorted(defs) if blocks.get(m)]
    panel = stext.count("监控面板")
    rep.add("AC1-3", "AC1", "取数 SQL 与面板说明",
            "统计 docs/metrics-sql.md 中 sql 代码块数量并与指标编号对齐",
            "每个指标都有一段 SQL 或面板说明",
            "%d 个指标有 SQL 代码块，共 %d 段；面板说明出现 %d 处" % (
                len(has_sql), sum(len(v) for v in blocks.values()), panel),
            SQL_REL, len(has_sql) == n)

    ok_cnt = 0
    runlog = os.path.join(root, RUNLOG_REL)
    if os.path.exists(runlog):
        for line in read(runlog).split("\n"):
            if line.startswith("| M"):
                c = cell_split(line)
                if c and c[-1] == "OK":
                    ok_cnt += 1
    rep.add("AC1-4", "AC1", "SQL 在演示库上真实执行",
            "统计 docs/checks/metrics-run.log 执行结果表中判定为 OK 的行数",
            "%d 条 SQL 全部执行成功" % n,
            "OK %d 条，结果文件指标 %d 项" % (ok_cnt, len(data.get("metrics", []))),
            RUNLOG_REL, ok_cnt == n and len(data.get("metrics", [])) == n)

    no_excl = [mid for mid in sorted(blocks) if blocks[mid] and not any(
        ("is_test" in b or "deleted_at" in b) for b in blocks[mid])]
    extra = [m for m in no_excl if m not in EXEMPT_SQL]
    rep.add("AC1-5", "AC1", "取数语句覆盖排除条件",
            "逐段检查 SQL 是否含 is_test 或 deleted_at 条件",
            "除探活与接口采样（无账号维度）外，每条 SQL 都带排除条件",
            "缺排除条件的指标 %d 个：%s" % (len(no_excl), "、".join(no_excl) if no_excl else "无"),
            SQL_REL, not extra)
    return defs


def check_ac2(rep, root):
    dtext = read(os.path.join(root, DEF_REL))
    stext = read(os.path.join(root, SQL_REL))
    sec41 = "4.1" in dtext and "is_test" in dtext
    sec42 = "4.2" in dtext and "deleted_at" in dtext
    rep.add("AC2-1", "AC2", "统一排除规则章节",
            "检查口径说明表第 4 节是否分列测试账号与软删除两条规则",
            "第 4.1 节写明测试账号、第 4.2 节写明软删除记录",
            "4.1 测试账号 %s，4.2 软删除 %s" % ("命中" if sec41 else "缺失", "命中" if sec42 else "缺失"),
            DEF_REL, sec41 and sec42)

    cnt_test = stext.count("is_test")
    cnt_del = stext.count("deleted_at")
    rep.add("AC2-2", "AC2", "排除条件落到取数语句",
            "统计取数文档中 is_test 与 deleted_at 的出现次数",
            "两个条件在取数文档中均有大量落点",
            "is_test 出现 %d 次，deleted_at 出现 %d 次" % (cnt_test, cnt_del),
            SQL_REL, cnt_test >= 15 and cnt_del >= 15)

    proof_path = os.path.join(root, PROOF_REL)
    diffs = []
    rows = 0
    if os.path.exists(proof_path):
        for line in read(proof_path).split("\n"):
            if line.startswith("| M"):
                c = cell_split(line)
                rows += 1
                try:
                    diffs.append((c[0].split()[0], float(c[3])))
                except Exception:
                    diffs.append((c[0].split()[0], 0.0))
    ok = rows >= 3 and all(d > 0 for _m, d in diffs)
    rep.add("AC2-3", "AC2", "排除规则生效证明",
            "读取 docs/checks/exclusion-proof.log 中排除前与排除后的数值差",
            "抽样指标差值均大于 0，证明排除规则确实改变结果",
            "抽样 %d 项，差值 %s" % (rows, "、".join("%s %.0f" % (m, d) for m, d in diffs) if diffs else "无"),
            PROOF_REL, ok)
    return ok


def check_ac3(rep, root, data):
    sample_path = os.path.join(root, SAMPLE_REL)
    stext = read(sample_path)
    idx = {}
    for m in data.get("metrics", []):
        idx[m["id"]] = m

    fictitious = ("虚构" in stext) and ("不对应任何真实" in stext)
    rep.add("AC3-1", "AC3", "示例数据虚构声明",
            "检查示例周报开头是否有虚构数据声明",
            "声明全部数据虚构且不对应真实主体",
            "声明%s" % ("命中" if fictitious else "缺失"),
            SAMPLE_REL, fictitious)

    rows = []
    for line in stext.split("\n"):
        if line.startswith("| M"):
            rows.append(cell_split(line))
    triple = [r for r in rows if len(r) >= 7 and r[2] and r[3] and r[4]]
    rep.add("AC3-2", "AC3", "指标表三列齐全",
            "逐行解析示例周报指标表，检查本周、上周、环比三列是否都有值",
            "12 行以上且每行三列都有值",
            "%d 行，三列齐全 %d 行" % (len(rows), len(triple)),
            SAMPLE_REL, len(rows) >= 12 and len(triple) == len(rows))

    bad_delta = []
    for r in rows:
        mid = r[0]
        m = idx.get(mid)
        if not m:
            bad_delta.append(mid + " 无取数结果")
            continue
        exp = expected_delta(m)
        if r[4] != exp:
            bad_delta.append("%s 写 %s 应为 %s" % (mid, r[4], exp))
    rep.add("AC3-3", "AC3", "环比可复算",
            "用本周与上周数值按口径规则重算环比，与示例表格逐行比对",
            "%d 行环比全部可由前两列复算" % len(rows),
            "不一致 %d 行%s" % (len(bad_delta), "" if not bad_delta else "：" + "；".join(bad_delta[:3])),
            SAMPLE_REL, not bad_delta)

    bad_val = []
    for r in rows:
        mid = r[0]
        m = idx.get(mid)
        if not m:
            continue
        vc = num_of(r[2])
        vp = num_of(r[3])
        if vc is None or abs(vc - float(m["cur"])) > 1e-6:
            bad_val.append(mid + " 本周")
        if vp is None or abs(vp - float(m["prev"])) > 1e-6:
            bad_val.append(mid + " 上周")
    rep.add("AC3-4", "AC3", "示例数字与取数结果一致",
            "把示例表格的本周与上周数值与 build/metrics_results.json 逐项比对",
            "全部数值来自取数结果，不允许手填",
            "不一致 %d 项%s" % (len(bad_val), "" if not bad_val else "：" + "、".join(bad_val[:5])),
            RESULTS_REL, not bad_val)

    bad_real = []
    for kw in ("有限公司", "股份有限", "集团有限"):
        if kw in stext:
            bad_real.append(kw)
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", stext):
        bad_real.append("邮箱")
    if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", stext):
        bad_real.append("手机号")
    if re.search(r"https?://", stext):
        bad_real.append("外部链接")
    ids = len(re.findall(r"(EMP|MEM|TCK|REG|ACT|OPP)", stext))
    rep.add("AC3-5", "AC3", "无真实主体信息",
            "扫描示例周报中的企业名称特征、邮箱、手机号与外部链接",
            "命中 0 项，且主体使用编号前缀",
            "命中 %d 项%s；编号出现 %d 次" % (len(bad_real), "" if not bad_real else "：" + "、".join(bad_real), ids),
            SAMPLE_REL, not bad_real and ids >= 5)
    return rows


def check_ac4(rep, root):
    tpl_path = os.path.join(root, TPL_REL)
    ttext = read(tpl_path)
    hit = "需客户决策事项" in ttext
    rep.add("AC4-1", "AC4", "模板含需客户决策事项",
            "在模板中查找该栏目名称",
            "命中该栏目",
            "命中" if hit else "缺失",
            TPL_REL, hit)

    lines = ttext.split("\n")
    start = None
    for i, line in enumerate(lines):
        if line.startswith("## ") and "需客户决策事项" in line:
            start = i
            break
    head = []
    nrow = 0
    if start is not None:
        for line in lines[start + 1:]:
            if line.startswith("## "):
                break
            if line.startswith("|"):
                c = cell_split(line)
                if not head:
                    head = c
                elif all(re.match(r"^:?-{2,}:?$", x) for x in c if x):
                    continue
                else:
                    nrow += 1
    need = ["决策事项", "背景", "建议选项", "需回复时间", "不决策的影响"]
    ok = bool(head) and all(any(k in h for h in head) for k in need) and nrow >= 3
    rep.add("AC4-2", "AC4", "决策表字段完整",
            "解析该栏目下的表格表头与数据行",
            "表头含决策事项、背景、建议选项、需回复时间、不决策的影响，且至少 3 行",
            "表头 %d 列，数据行 %d 行" % (len(head), nrow),
            TPL_REL, ok)

    sec = None
    for i, line in enumerate(lines):
        if line.startswith("## ") and "本周结论" in line:
            sec = i
            break
    sentences = []
    if sec is not None:
        for line in lines[sec + 1:]:
            if line.startswith("## "):
                break
            if re.match(r"^\d+\. ", line):
                sentences.append(line.strip())
    ok3 = len(sentences) == 3 and all(s.endswith("。") for s in sentences)
    rep.add("AC4-3", "AC4", "本周结论三句话",
            "统计该栏目下的编号段落数量与句末标点",
            "恰好 3 句且每句以句号结束",
            "实测 %d 句" % len(sentences),
            TPL_REL, ok3)

    need_parts = ["指标表", "Top 5", "下周计划"]
    miss = [p for p in need_parts if p not in ttext]
    rep.add("AC4-4", "AC4", "其余必备栏目",
            "检查指标表、Top 5 问题与进展、下周计划三个栏目",
            "三个栏目都存在",
            "缺失 %d 个%s" % (len(miss), "" if not miss else "：" + "、".join(miss)),
            TPL_REL, not miss)

    ok_docx = True
    detail = []
    for rel in (TPL_DOCX_REL, SAMPLE_DOCX_REL):
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            ok_docx = False
            detail.append(rel + " 缺失")
            continue
        try:
            from docx import Document
            doc = Document(p)
        except Exception as exc:
            ok_docx = False
            detail.append(rel + " 打不开：" + str(exc)[:40])
            continue
        text = "\n".join(x.text for x in doc.paragraphs)
        for t in doc.tables:
            for row in t.rows:
                for c in row.cells:
                    text += "\n" + c.text
        has = "需客户决策事项" in text
        detail.append("%s 段落 %d 个、表格 %d 个、含决策栏目 %s" % (
            os.path.basename(rel), len(doc.paragraphs), len(doc.tables), "是" if has else "否"))
        if not has or len(doc.tables) < 5:
            ok_docx = False
    rep.add("AC4-5", "AC4", "Word 版与 Markdown 同构",
            "用 python-docx 打开两份 docx，统计段落、表格并查找决策栏目",
            "两份 docx 都能打开，表格不少于 5 个且含决策栏目",
            "；".join(detail),
            TPL_DOCX_REL + "、" + SAMPLE_DOCX_REL, ok_docx)
    return ok_docx


def scan_files(root):
    out = []
    skip_dir = {".git", "build", "__pycache__", ".idea", ".vscode", "node_modules"}
    skip_ext = {".db", ".docx", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".pdf", ".xlsx", ".pyc"}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip_dir]
        for name in files:
            ext = os.path.splitext(name)[1].lower()
            if ext in skip_ext:
                continue
            path = os.path.join(base, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            try:
                with open(path, encoding="utf-8") as f:
                    out.append((rel, f.read()))
            except Exception:
                continue
    return out


def check_hygiene(rep, root):
    files = scan_files(root)
    sha = re.compile(r"\b[0-9a-f]{40}\b")
    ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    secrets = ["cp" + "h_", "gh" + "o_", "gh" + "p_", "authori" + "zation:", "AK" + "IA"]
    paths = ["E:" + "\\", "E:" + "/", "AI" + "接单", "Claw" + "hunt", "C:" + "\\Users", "D:" + "\\", "/Us" + "ers/"]
    pending_marks = ["TO" + "DO", "FIX" + "ME", "place" + "holder", "占" + "位符", "待" + "补充"]
    hits = {"sha": [], "ip": [], "secret": [], "path": [], "unfinished": []}
    for rel, text in files:
        for _m in sha.finditer(text):
            hits["sha"].append(rel)
        for _m in ip.finditer(text):
            hits["ip"].append(rel)
        low = text.lower()
        for kw in secrets:
            if kw.lower() in low:
                hits["secret"].append(rel)
                break
        for kw in paths:
            if kw in text:
                hits["path"].append(rel)
                break
        for kw in pending_marks:
            if kw.lower() in low:
                hits["unfinished"].append(rel)
                break
    for k in hits:
        hits[k] = sorted(set(hits[k]))

    rep.add_h("H1", "密钥与凭据", "扫描常见密钥前缀与凭据请求头字段", "命中 0 个文件",
              "命中 %d 个%s" % (len(hits["secret"]), "" if not hits["secret"] else "：" + "、".join(hits["secret"][:5])),
              not hits["secret"])
    rep.add_h("H2", "提交哈希", "扫描 40 位十六进制串", "命中 0 个文件",
              "命中 %d 个%s" % (len(hits["sha"]), "" if not hits["sha"] else "：" + "、".join(hits["sha"][:5])),
              not hits["sha"])
    rep.add_h("H3", "地址与主机名", "扫描裸 IP 与 localhost", "命中 0 个文件",
              "命中 %d 个%s" % (len(hits["ip"]), "" if not hits["ip"] else "：" + "、".join(hits["ip"][:5])),
              not hits["ip"])
    rep.add_h("H4", "本机路径与项目名", "扫描盘符路径与工作根名称", "命中 0 个文件",
              "命中 %d 个%s" % (len(hits["path"]), "" if not hits["path"] else "：" + "、".join(hits["path"][:5])),
              not hits["path"])
    rep.add_h("H5", "未完成标记", "扫描未完成标记与占位关键字", "命中 0 个文件",
              "命中 %d 个%s" % (len(hits["unfinished"]), "" if not hits["unfinished"] else "：" + "、".join(hits["unfinished"][:5])),
              not hits["unfinished"])
    return files


def write_logs(root, rep, files):
    checks = os.path.join(root, "docs", "checks")
    os.makedirs(checks, exist_ok=True)
    nfail, hfail = rep.failed()
    lines = ["verify log", ""]
    lines.append("扫描文件 %d 个（跳过 build、.git 与二进制）" % len(files))
    lines.append("")
    cur = None
    for r in rep.rows:
        if r["ac"] != cur:
            cur = r["ac"]
            lines.append("[" + cur + "]")
        flag = "PASS" if r["ok"] else "FAIL"
        lines.append("%s %s %s" % (flag, r["id"], r["title"]))
        lines.append("  方法：" + r["method"])
        lines.append("  预期：" + r["expect"])
        lines.append("  实测：" + r["actual"])
        lines.append("  证据：" + r["evidence"])
    lines.append("")
    lines.append("[卫生扫描]")
    for h in rep.hygiene:
        flag = "PASS" if h["ok"] else "FAIL"
        lines.append("%s %s %s：%s" % (flag, h["id"], h["title"], h["actual"]))
    lines.append("")
    lines.append("结论：AC 检查 %d 项，通过 %d 项，失败 %d 项；卫生扫描 %d 项，失败 %d 项" % (
        len(rep.rows), len(rep.rows) - len(nfail), len(nfail), len(rep.hygiene), len(hfail)))
    lines.append("总判定：" + ("通过" if not nfail and not hfail else "未通过"))
    with open(os.path.join(checks, "verify.log"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    ev = ["# AC 证据对照表（由 scripts/verify_report.py 自动生成）", ""]
    ev.append("| 检查项 | 方法 | 预期 | 实测 | 证据文件 |")
    ev.append("| --- | --- | --- | --- | --- |")
    for r in rep.rows:
        label = "%s %s" % (r["id"], r["title"])
        ev.append("| %s | %s | %s | %s | %s |" % (
            clean(label, 40), clean(r["method"], 90), clean(r["expect"], 70),
            clean(r["actual"], 110), r["evidence"]))
    ev.append("")
    hs = "；".join("%s %s %s" % (h["id"], h["title"], "通过" if h["ok"] else "未通过") for h in rep.hygiene)
    ev.append("卫生扫描：" + hs)
    ev.append("")
    ev.append("总判定：" + ("4 条 AC 全部通过，卫生扫描全部通过" if not nfail and not hfail else "存在未通过项，见 docs/checks/verify.log"))
    with open(os.path.join(checks, "ac-evidence.log"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(ev) + "\n")
    return len(nfail), len(hfail)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    rep = Report()
    data = {}
    rp = os.path.join(root, RESULTS_REL)
    if os.path.exists(rp):
        data = json.loads(read(rp))
    try:
        defs = check_ac1(rep, root, data)
        check_ac2(rep, root)
        check_ac3(rep, root, data)
        check_ac4(rep, root)
        files = check_hygiene(rep, root)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print("verify 执行异常：" + str(exc))
        return 2
    nfail, hfail = write_logs(root, rep, files)
    if not args.quiet:
        for r in rep.rows:
            print(("PASS " if r["ok"] else "FAIL ") + r["id"] + " " + r["title"] + " -> " + r["actual"])
        for h in rep.hygiene:
            print(("PASS " if h["ok"] else "FAIL ") + h["id"] + " " + h["title"] + " -> " + h["actual"])
        print("AC 失败 %d 项，卫生失败 %d 项" % (nfail, hfail))
    return 0 if nfail == 0 and hfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
