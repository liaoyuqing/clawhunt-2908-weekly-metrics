# -*- coding: utf-8 -*-
"""把 docs 下的 Markdown 周报渲染成 Word（docx）。

输入：docs/weekly-report-template.md、docs/sample-weekly-report.md
输出：docs/weekly-report-template.docx、docs/sample-weekly-report.docx
日志：docs/checks/docx.log
"""
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
CHECKS = os.path.join(DOCS, "checks")
FONT = "Microsoft YaHei"
MONO = "Consolas"
SEP = re.compile(r"^:?-{2,}:?$")


def set_font(style, name, size, bold=None, color=None):
    style.font.name = name
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    for attr in ("w:eastAsia", "w:ascii", "w:hAnsi"):
        rfonts.set(qn(attr), name)


def setup(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.8)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(1.7)
    sec.right_margin = Cm(1.7)
    set_font(doc.styles["Normal"], FONT, 10.5)
    doc.styles["Normal"].paragraph_format.space_after = Pt(4)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.25
    set_font(doc.styles["Heading 1"], FONT, 20, bold=True, color=RGBColor(0x1F, 0x3A, 0x5F))
    set_font(doc.styles["Heading 2"], FONT, 14, bold=True, color=RGBColor(0x1F, 0x3A, 0x5F))
    set_font(doc.styles["Heading 3"], FONT, 12, bold=True, color=RGBColor(0x33, 0x33, 0x33))
    set_font(doc.styles["List Bullet"], FONT, 10.5)
    set_font(doc.styles["List Number"], FONT, 10.5)


def add_rich(paragraph, text, size=None, mono=False):
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        run = paragraph.add_run(part)
        run.bold = (i % 2 == 1)
        if mono:
            run.font.name = MONO
            run.font.size = Pt(9)
        elif size:
            run.font.size = Pt(size)
    return paragraph


def add_table(doc, rows):
    cells = []
    for row in rows:
        line = row.strip()
        if line.startswith("|"):
            line = line[1:]
        if line.endswith("|"):
            line = line[:-1]
        parts = [c.strip() for c in line.split("|")]
        if parts and all(SEP.match(c) for c in parts if c):
            continue
        cells.append(parts)
    if not cells:
        return 0
    ncol = max(len(r) for r in cells)
    table = doc.add_table(rows=0, cols=ncol)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    for ri, row in enumerate(cells):
        tr = table.add_row()
        for ci in range(ncol):
            text = row[ci] if ci < len(row) else ""
            cell = tr.cells[ci]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.0
            add_rich(p, text, size=8.5)
            if ri == 0:
                for run in p.runs:
                    run.bold = True
    doc.add_paragraph()
    return len(cells)


def count_saved(dst):
    """保存后用 python-docx 重新打开，按文件实际内容统计。

    paragraphs 取 doc.paragraphs 的顶层段落数（含表格后的空段落），
    tables 取 doc.tables 的表格数，table_rows 取全部表格的行数之和（含表头行）。
    """
    saved = Document(dst)
    n_para = len(saved.paragraphs)
    n_table = len(saved.tables)
    n_rows = sum(len(t.rows) for t in saved.tables)
    return n_para, n_table, n_rows


def convert(src, dst):
    with open(src, encoding="utf-8") as f:
        lines = f.read().split(chr(10))
    doc = Document()
    setup(doc)
    blocks = []
    table = []
    code = []
    in_code = False
    for raw in lines:
        line = raw.rstrip()
        if line.startswith(chr(96) * 3):
            if in_code:
                blocks.append(("code", code))
                code = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code.append(line)
            continue
        if line.startswith("|"):
            table.append(line)
            continue
        if table:
            blocks.append(("table", table))
            table = []
        if not line.strip():
            continue
        blocks.append(("line", line))
    if table:
        blocks.append(("table", table))
    if code:
        blocks.append(("code", code))

    n_table = 0
    n_rows = 0
    n_para = 0
    for kind, payload in blocks:
        if kind == "table":
            n_rows += add_table(doc, payload)
            n_table += 1
            continue
        if kind == "code":
            for cl in payload:
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                run = p.add_run(cl)
                run.font.name = MONO
                run.font.size = Pt(8.5)
                n_para += 1
            continue
        line = payload
        if line.startswith("# "):
            doc.add_heading(line[2:].strip(), level=1)
            n_para += 1
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
            n_para += 1
        elif line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
            n_para += 1
        elif line.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            add_rich(p, line[2:].strip(), size=9.5)
            for run in p.runs:
                run.italic = True
                run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
            n_para += 1
        elif line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            add_rich(p, line[2:].strip())
            n_para += 1
        elif re.match(r"^\d+\. ", line):
            p = doc.add_paragraph(style="List Number")
            add_rich(p, re.sub(r"^\d+\. ", "", line))
            n_para += 1
        else:
            p = doc.add_paragraph()
            add_rich(p, line)
            n_para += 1

    cp = doc.core_properties
    cp.title = os.path.basename(src).replace(".md", "")
    cp.author = "交付团队"
    cp.subject = "会员空间平台试运行周报"
    doc.save(dst)
    s_para, s_table, s_rows = count_saved(dst)
    return n_para, n_table, n_rows, s_para, s_table, s_rows


def main():
    os.makedirs(CHECKS, exist_ok=True)
    jobs = [
        ("weekly-report-template.md", "weekly-report-template.docx"),
        ("sample-weekly-report.md", "sample-weekly-report.docx"),
    ]
    log = [
        "docx build log",
        "统计口径：saved_paragraphs / saved_tables / saved_table_rows 均在 doc.save 之后用 python-docx 重新打开文件统计；",
        "saved_paragraphs 为 doc.paragraphs 的顶层段落数（含表格之后的空段落），saved_table_rows 为 doc.tables 全部行数之和且含表头行。",
        "converted_paragraphs / converted_tables 为本次脚本新增的顶层段落数与表格数，仅用于对账，不作为交付口径。",
        "",
    ]
    for src_name, dst_name in jobs:
        src = os.path.join(DOCS, src_name)
        dst = os.path.join(DOCS, dst_name)
        n_para, n_table, n_rows, s_para, s_table, s_rows = convert(src, dst)
        size = os.path.getsize(dst)
        log.append("%s -> %s saved_paragraphs=%d saved_tables=%d saved_table_rows=%d bytes=%d converted_paragraphs=%d converted_tables=%d" % (
            src_name, dst_name, s_para, s_table, s_rows, size, n_para, n_table))
    with open(os.path.join(CHECKS, "docx.log"), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(chr(10).join(log) + chr(10))
    print(chr(10).join(log))


if __name__ == "__main__":
    main()
