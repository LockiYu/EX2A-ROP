#!/usr/bin/env python3
"""把 docs/report.md 编译成 docx + pdf。

用法（在仓库根目录）：
    /path/to/python3 docs/build_report.py

依赖：pandoc、LibreOffice（soffice）、python-docx。
先渲染一份 reference.docx 定义中文字体与代码样式，再 pandoc 转换，最后转 PDF。
"""
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REF = DOCS / "_reference.docx"
MD = DOCS / "report.md"
DOCX = DOCS / "report.docx"
PDF = DOCS / "report.pdf"

BODY_EA = "Songti SC"
BODY_LATIN = "Times New Roman"
HEAD_EA = "Heiti SC"
MONO = "Menlo"


def set_ea_font(style, latin: str, ea: str, size: float, bold=False, color=None):
    style.font.name = latin
    style.font.size = Pt(size)
    style.font.bold = bold
    if color:
        style.font.color.rgb = RGBColor.from_string(color)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:ascii"), latin)
    fonts.set(qn("w:hAnsi"), latin)
    fonts.set(qn("w:eastAsia"), ea)


def shade(style, fill="F6F8FA"):
    ppr = style.element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def table_borders(style):
    tpr = style.element.find(qn("w:tblPr"))
    if tpr is None:
        tpr = OxmlElement("w:tblPr")
        style.element.append(tpr)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), "A6A6A6")
        borders.append(e)
    tpr.append(borders)


def build_reference():
    doc = Document()
    st = doc.styles

    # A4 纸张 + 常规页边距
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    sec.left_margin = sec.right_margin = Cm(3.0)

    normal = st["Normal"]
    set_ea_font(normal, BODY_LATIN, BODY_EA, 10.5)
    normal.paragraph_format.line_spacing = 1.45
    normal.paragraph_format.space_after = Pt(4)

    # 标题层级
    for name, size, color in (("Heading 1", 18, "1F3864"),
                              ("Heading 2", 14, "2E5496"),
                              ("Heading 3", 12, "2E5496")):
        s = st[name]
        set_ea_font(s, HEAD_EA, HEAD_EA, size, bold=True, color=color)
        s.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10)
        s.paragraph_format.space_after = Pt(6)
        s.paragraph_format.keep_with_next = True

    # 封面
    s = st["Title"]
    set_ea_font(s, HEAD_EA, HEAD_EA, 26, bold=True, color="1F3864")
    s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    s.paragraph_format.space_after = Pt(10)

    s = st["Subtitle"]
    set_ea_font(s, BODY_LATIN, BODY_EA, 13, color="595959")
    s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for name in ("Author", "Date"):
        try:
            s = st[name]
        except KeyError:
            s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        set_ea_font(s, BODY_LATIN, BODY_EA, 12)
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 代码块
    code = st.add_style("Source Code", WD_STYLE_TYPE.PARAGRAPH)
    set_ea_font(code, MONO, MONO, 8.5)
    code.paragraph_format.line_spacing = 1.05
    code.paragraph_format.space_before = Pt(2)
    code.paragraph_format.space_after = Pt(2)
    code.paragraph_format.left_indent = Cm(0.3)
    shade(code)

    # 图题
    cap = st.add_style("Image Caption", WD_STYLE_TYPE.PARAGRAPH)
    set_ea_font(cap, BODY_LATIN, BODY_EA, 9)
    cap.font.color.rgb = RGBColor.from_string("595959")
    cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)

    # 表格
    tbl = st.add_style("Table", WD_STYLE_TYPE.TABLE)
    set_ea_font(tbl, BODY_LATIN, BODY_EA, 9)
    table_borders(tbl)

    doc.save(REF)


def rebuild_tables(path: Path, table_cm: float = 15.0) -> None:
    """pandoc 生成的表格 LibreOffice 渲染会错位，这里用 python-docx 重建一遍。

    Word 对两种写法都正常，但重建之后 docx→pdf 的路径才能出正确的表格。
    """
    doc = Document(str(path))
    for t in list(doc.tables):
        rows = [[c.text.strip() for c in r.cells] for r in t.rows]
        if not rows or not rows[0]:
            continue
        old = t._tbl
        new = doc.add_table(rows=len(rows), cols=len(rows[0]))
        new.autofit = False
        col_cm = table_cm / len(rows[0])
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = new.cell(i, j)
                cell.text = val
                cell.width = Cm(col_cm)
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(1)
                    for r in p.runs:
                        r.font.size = Pt(9)
                        if i == 0:
                            r.font.bold = True
        pr = new._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:space"), "0")
            e.set(qn("w:color"), "B4B4B4")
            borders.append(e)
        pr.append(borders)
        for c in new.rows[0].cells:
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:fill"), "F2F5FA")
            c._tc.get_or_add_tcPr().append(shd)
        for row in new.rows:                      # 行内不跨页，避免版面撕裂
            trPr = row._tr.get_or_add_trPr()
            cant = OxmlElement("w:cantSplit")
            trPr.append(cant)
        old.addprevious(new._tbl)
        old.getparent().remove(old)
    # 页脚：第 N 页
    for sec in doc.sections:
        footer = sec.footer
        para = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_ = para.add_run("第 ")
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), "PAGE")
        para._p.append(fld)
        para.add_run(" 页")
    doc.save(str(path))


def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT)


def main():
    if not MD.exists():
        sys.exit(f"缺少 {MD}")
    build_reference()
    run(["pandoc", str(MD), "-o", str(DOCX), "--reference-doc", str(REF),
         "--resource-path", str(DOCS), "--columns", "100"])
    rebuild_tables(DOCX)
    run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(DOCS), str(DOCX)])
    for p in (DOCX, PDF):
        print(f"{p.name}: {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
