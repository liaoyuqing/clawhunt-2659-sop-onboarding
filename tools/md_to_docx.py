#!/usr/bin/env python3
"""把两份 Markdown 表导出为 Word：md -> docx。

只处理本项目文档用到的子集：一级/二级标题、段落、无序列表、Markdown 表格。
用法：
    python tools/md_to_docx.py            # 生成 sop-tables.docx 到仓库根
    python tools/md_to_docx.py --out x.docx
退出码：0 成功；1 输入缺失；2 用法错误。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / "docs" / "sop-exceptions.md", ROOT / "docs" / "sop-metrics.md"]


def strip_inline(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    return text.strip()


def add_table(doc: Document, lines: list[str]) -> None:
    rows = []
    for line in lines:
        cells = [strip_inline(c) for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    if not rows:
        return
    width = max(len(r) for r in rows)
    table = doc.add_table(rows=0, cols=width)
    table.style = "Table Grid"
    for r in rows:
        cells = table.add_row().cells
        for i, val in enumerate(r):
            cells[i].text = val
            for p in cells[i].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8.5)


def convert(md_path: Path, doc: Document, first: bool) -> None:
    if not first:
        doc.add_page_break()
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            add_table(doc, block)
            doc.add_paragraph()
            continue
        if line.startswith("## "):
            doc.add_heading(strip_inline(line[3:]), level=1)
        elif line.startswith("# "):
            doc.add_heading(strip_inline(line[2:]), level=1)
        elif line.strip().startswith("> "):
            p = doc.add_paragraph(strip_inline(line.strip()[2:]))
            p.style = doc.styles["Intense Quote"]
        elif line.strip().startswith("- "):
            doc.add_paragraph(strip_inline(line.strip()[2:]), style="List Bullet")
        elif line.strip() and not line.strip().startswith("#"):
            doc.add_paragraph(strip_inline(line))
        i += 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "sop-tables.docx"))
    args = ap.parse_args(argv)
    missing = [str(p) for p in SOURCES if not p.is_file()]
    if missing:
        print("INPUT MISSING: " + ", ".join(missing))
        return 1
    doc = Document()
    # 横向 A4 + 窄边距：例外表 8 列、指标表 7 列，纵向排不下会挤压到一列一行
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = Cm(29.7), Cm(21.0)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(1.5))
    for idx, src in enumerate(SOURCES):
        convert(src, doc, first=(idx == 0))
    out = Path(args.out)
    doc.save(out)
    print(f"WROTE {out.name} tables={len(doc.tables)} paragraphs={len(doc.paragraphs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
