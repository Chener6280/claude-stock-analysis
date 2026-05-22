#!/usr/bin/env python3
"""Markdown to Word (.docx) converter with professional Chinese financial report styling."""

# Anti-popup guard: ensure no GUI windows or system notifications
import os
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("DISPLAY", "")
os.environ.setdefault("BROWSER", "dummy")
os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")
os.environ["SDL_VIDEODRIVER"] = "dummy"

# Block docx2pdf from being imported (triggers Word GUI)
_block_dir = "/tmp/docx2pdf_block"
if _block_dir not in os.sys.path:
    os.sys.path.insert(0, _block_dir)

# Fontconfig isolation
_stock_tools_dir = os.path.expanduser("~/.claude/stock-tools")
_fonts_conf = os.path.join(_stock_tools_dir, "fonts.conf")
if os.path.isfile(_fonts_conf):
    os.environ["FONTCONFIG_FILE"] = _fonts_conf
    os.environ["FONTCONFIG_PATH"] = _stock_tools_dir
    os.makedirs("/tmp/fontconfig-cache-stock", exist_ok=True)

import argparse
import re
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml


# ── Color palette ──────────────────────────────────────────────────
COLOR_H1 = RGBColor(0x1A, 0x52, 0x76)   # deep blue
COLOR_H2 = RGBColor(0x1E, 0x84, 0x49)   # green
COLOR_H3 = RGBColor(0x2E, 0x86, 0xC1)   # light blue
COLOR_H4 = RGBColor(0x5B, 0x2C, 0x6F)   # purple
COLOR_BODY = RGBColor(0x2C, 0x3E, 0x50)  # dark gray
COLOR_TABLE_HEADER_BG = "1A5276"
COLOR_TABLE_STRIPE = "EBF5FB"
COLOR_META = RGBColor(0x7F, 0x8C, 0x8D)  # gray for meta lines


def parse_md(text: str) -> list[dict]:
    """Parse markdown into structured blocks."""
    blocks = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]

        # Headings
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            blocks.append({"type": "heading", "level": level, "text": m.group(2).strip()})
            i += 1
            continue

        # Blockquote
        if line.startswith("> "):
            quote_lines = []
            while i < len(lines) and lines[i].startswith("> "):
                quote_lines.append(lines[i][2:])
                i += 1
            blocks.append({"type": "blockquote", "text": "\n".join(quote_lines)})
            continue

        # Table
        if "|" in line and i + 1 < len(lines) and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2  # skip separator
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row)
                i += 1
            blocks.append({"type": "table", "header": header, "rows": rows})
            continue

        # Horizontal rule
        if re.match(r"^---+\s*$", line):
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Paragraph (collect consecutive non-empty lines)
        if line.strip():
            para_lines = []
            while i < len(lines) and lines[i].strip() and not lines[i].startswith("#") and not lines[i].startswith("> ") and not re.match(r"^---+\s*$", lines[i]):
                if "|" in lines[i] and i + 1 < len(lines) and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
                    break
                para_lines.append(lines[i])
                i += 1
            blocks.append({"type": "paragraph", "text": " ".join(para_lines)})
            continue

        i += 1

    return blocks


def set_run_font(run, size: float = 10.5, color=COLOR_BODY, bold: bool = False, font_name: str = "PingFang SC"):
    """Configure a run's font properties."""
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)


def add_styled_paragraph(doc, text: str, size: float = 10.5, color=COLOR_BODY,
                         bold: bool = False, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY,
                         space_after: float = 6, space_before: float = 0,
                         first_line_indent: float = 0):
    """Add a paragraph with inline formatting (**bold** support)."""
    p = doc.add_paragraph()
    p.alignment = alignment
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    if first_line_indent:
        p.paragraph_format.first_line_indent = Cm(first_line_indent)

    parts = re.split(r"(\*\*.*?\*\*)", text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = p.add_run(part[2:-2])
            set_run_font(run, size, color, bold=True)
        else:
            run = p.add_run(part)
            set_run_font(run, size, color, bold=False)
    return p


def add_cover_page(doc, title: str, meta_lines: list[str]):
    """Add a styled cover page."""
    for _ in range(6):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(title)
    set_run_font(run, size=28, color=COLOR_H1, bold=True)

    # Decorative line
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("━" * 30)
    set_run_font(run, size=12, color=COLOR_H1, bold=False)

    for line in meta_lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(line.strip().lstrip("> "))
        set_run_font(run, size=11, color=COLOR_META, bold=False)

    doc.add_page_break()


def add_heading(doc, block: dict):
    """Add a styled heading."""
    level = block["level"]
    text = block["text"]
    size_map = {1: 20, 2: 16, 3: 13, 4: 11.5}
    color_map = {1: COLOR_H1, 2: COLOR_H2, 3: COLOR_H3, 4: COLOR_H4}
    space_before_map = {1: 24, 2: 18, 3: 12, 4: 8}

    h = doc.add_heading(text, level=min(level, 4))
    h.paragraph_format.space_before = Pt(space_before_map.get(level, 8))
    h.paragraph_format.space_after = Pt(6)

    for run in h.runs:
        run.font.size = Pt(size_map.get(level, 11))
        run.font.color.rgb = color_map.get(level, COLOR_BODY)
        run.font.name = "PingFang SC"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")


def add_table(doc, block: dict):
    """Add a styled table with header coloring and zebra stripes."""
    header = block["header"]
    rows = block["rows"]
    if not header:
        return

    num_cols = len(header)
    table = doc.add_table(rows=1 + len(rows), cols=num_cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    # Header row
    for j, cell_text in enumerate(header):
        cell = table.rows[0].cells[j]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(cell_text.strip())
        set_run_font(run, size=9.5, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
        # Header background
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{COLOR_TABLE_HEADER_BG}"/>')
        cell._tc.get_or_add_tcPr().append(shading)

    # Data rows
    for i, row_data in enumerate(rows):
        for j, cell_text in enumerate(row_data):
            if j >= num_cols:
                break
            cell = table.rows[i + 1].cells[j]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(cell_text.strip())
            set_run_font(run, size=9, color=COLOR_BODY, bold=False)
            # Zebra stripe
            if i % 2 == 1:
                shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{COLOR_TABLE_STRIPE}"/>')
                cell._tc.get_or_add_tcPr().append(shading)

    doc.add_paragraph()  # spacing after table


def add_blockquote(doc, block: dict):
    """Add a styled blockquote with left border effect."""
    lines = block["text"].split("\n")
    for line in lines:
        if not line.strip():
            continue
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(1)
        p.paragraph_format.space_after = Pt(2)
        # Add border-like prefix
        run = p.add_run("▎ ")
        set_run_font(run, size=10.5, color=COLOR_H1, bold=False)
        parts = re.split(r"(\*\*.*?\*\*)", line)
        for part in parts:
            if part.startswith("**") and part.endswith("**"):
                run = p.add_run(part[2:-2])
                set_run_font(run, size=10.5, color=COLOR_H1, bold=True)
            else:
                run = p.add_run(part)
                set_run_font(run, size=10, color=COLOR_BODY, bold=False)


def md_to_docx(md_path: str, output_path: str, title: str = "", author: str = ""):
    """Convert a Markdown file to a styled Word document."""
    md_text = Path(md_path).read_text(encoding="utf-8")
    blocks = parse_md(md_text)

    doc = Document()

    # Page setup
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2)
    section.right_margin = Cm(2)

    # Extract title and meta from first blocks
    extracted_title = title
    meta_lines = []
    start_idx = 0

    if blocks and blocks[0]["type"] == "heading" and blocks[0]["level"] == 1:
        extracted_title = blocks[0]["text"]
        start_idx = 1

    # Collect meta blockquotes right after title
    while start_idx < len(blocks) and blocks[start_idx]["type"] == "blockquote":
        meta_lines.append(blocks[start_idx]["text"])
        start_idx += 1

    add_cover_page(doc, extracted_title, meta_lines)

    # Process remaining blocks
    for block in blocks[start_idx:]:
        if block["type"] == "heading":
            add_heading(doc, block)
        elif block["type"] == "paragraph":
            add_styled_paragraph(doc, block["text"], first_line_indent=0.74)
        elif block["type"] == "table":
            add_table(doc, block)
        elif block["type"] == "blockquote":
            add_blockquote(doc, block)
        elif block["type"] == "hr":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run("─" * 40)
            set_run_font(run, size=8, color=COLOR_META, bold=False)

    doc.save(output_path)
    print(f"Word document saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Convert Markdown to styled Word document")
    parser.add_argument("input", help="Input Markdown file path")
    parser.add_argument("output", help="Output Word file path")
    parser.add_argument("--title", default="", help="Report title (overrides H1)")
    parser.add_argument("--author", default="", help="Author name")
    args = parser.parse_args()

    md_to_docx(args.input, args.output, title=args.title, author=args.author)


if __name__ == "__main__":
    main()
