#!/usr/bin/env python3
"""
Markdown to PowerPoint converter
Uses python-pptx with default template. Simple and clean layout.
No excessive styling - just clear content presentation.
"""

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

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.text import PP_ALIGN
    from pptx.dml.color import RGBColor
except ImportError:
    print("[ERROR] python-pptx not installed. Run: pip install python-pptx")
    sys.exit(1)


def parse_markdown(md_text: str):
    """Parse markdown into structured slides."""
    slides = []
    current_slide = {"type": "content", "title": "", "lines": [], "table": None}
    in_table = False
    table_rows = []

    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Title page: # Title
        if re.match(r'^#\s+', stripped) and not re.match(r'^##\s+', stripped):
            title = re.sub(r'^#\s+', '', stripped).strip()
            slides.append({"type": "title", "title": title, "subtitle": "", "lines": []})
            i += 1
            continue

        # Section divider: ## Section
        if re.match(r'^##\s+', stripped):
            if current_slide["lines"] or current_slide["table"]:
                slides.append(current_slide)
            title = re.sub(r'^##\s+', '', stripped).strip()
            current_slide = {"type": "section", "title": title, "lines": [], "table": None}
            i += 1
            continue

        # Sub-section: ### Subsection
        if re.match(r'^###\s+', stripped):
            if current_slide["lines"] or current_slide["table"]:
                slides.append(current_slide)
            title = re.sub(r'^###\s+', '', stripped).strip()
            current_slide = {"type": "content", "title": title, "lines": [], "table": None}
            i += 1
            continue

        # Table start
        if stripped.startswith('|') and not in_table:
            in_table = True
            table_rows = [stripped]
            i += 1
            continue

        if in_table:
            if stripped.startswith('|'):
                table_rows.append(stripped)
                i += 1
                continue
            else:
                in_table = False
                current_slide["table"] = parse_table(table_rows)
                table_rows = []
                i += 1
                continue

        # Blockquote / metadata line
        if stripped.startswith('>'):
            text = re.sub(r'^>\s*', '', stripped).strip()
            if text:
                current_slide["lines"].append({"type": "quote", "text": text})
            i += 1
            continue

        # Bullet list
        if re.match(r'^[-*]\s+', stripped):
            text = re.sub(r'^[-*]\s+', '', stripped).strip()
            text = strip_md_formatting(text)
            if text:
                current_slide["lines"].append({"type": "bullet", "text": text, "level": 0})
            i += 1
            continue

        # Numbered list
        if re.match(r'^\d+\.\s+', stripped):
            text = re.sub(r'^\d+\.\s+', '', stripped).strip()
            text = strip_md_formatting(text)
            if text:
                current_slide["lines"].append({"type": "bullet", "text": text, "level": 0})
            i += 1
            continue

        # Normal text paragraph
        if stripped:
            text = strip_md_formatting(stripped)
            if text:
                current_slide["lines"].append({"type": "text", "text": text})
        i += 1

    if in_table and table_rows:
        current_slide["table"] = parse_table(table_rows)
    if current_slide["lines"] or current_slide["table"]:
        slides.append(current_slide)

    return slides


def strip_md_formatting(text: str) -> str:
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    return text


def parse_table(rows: list) -> dict:
    parsed = []
    for row in rows:
        if re.match(r'^\|[\s\-:|]+\|$', row):
            continue
        cells = [c.strip() for c in row.split('|')[1:-1]]
        if cells:
            parsed.append(cells)
    if not parsed:
        return None
    return {"header": parsed[0], "rows": parsed[1:]}


def add_title_slide(prs, title: str, subtitle: str = ""):
    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(2.5), Inches(9), Inches(1.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(40)
    p.font.bold = True
    p.font.name = "PingFang SC"
    p.alignment = PP_ALIGN.CENTER

    if subtitle:
        sub_box = slide.shapes.add_textbox(Inches(0.5), Inches(4.2), Inches(9), Inches(1))
        tf2 = sub_box.text_frame
        tf2.word_wrap = True
        p2 = tf2.paragraphs[0]
        p2.text = subtitle
        p2.font.size = Pt(20)
        p2.font.name = "PingFang SC"
        p2.alignment = PP_ALIGN.CENTER
        p2.font.color.rgb = RGBColor(100, 100, 100)

    return slide


def add_section_slide(prs, title: str):
    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(3), Inches(9), Inches(1.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(36)
    p.font.bold = True
    p.font.name = "PingFang SC"
    p.alignment = PP_ALIGN.CENTER
    p.font.color.rgb = RGBColor(0, 51, 102)

    return slide


def add_content_slide(prs, title: str, lines: list, table: dict = None):
    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    title_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.3), Inches(9.2), Inches(0.8))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.name = "PingFang SC"
    p.font.color.rgb = RGBColor(0, 51, 102)

    if table:
        add_table_to_slide(slide, table, Inches(0.4), Inches(1.2), Inches(9.2), Inches(5.8))
    elif lines:
        add_lines_to_slide(slide, lines, Inches(0.4), Inches(1.2), Inches(9.2), Inches(5.8))

    return slide


def add_lines_to_slide(slide, lines: list, left, top, width, height):
    text_box = slide.shapes.add_textbox(left, top, width, height)
    tf = text_box.text_frame
    tf.word_wrap = True

    first = True
    for item in lines:
        if not first:
            p = tf.add_paragraph()
        else:
            p = tf.paragraphs[0]
            first = False

        p.text = item["text"]
        p.font.name = "PingFang SC"

        if item["type"] == "bullet":
            p.level = item.get("level", 0)
            p.font.size = Pt(18)
        elif item["type"] == "quote":
            p.font.size = Pt(16)
            p.font.italic = True
            p.font.color.rgb = RGBColor(80, 80, 80)
        else:
            p.font.size = Pt(18)


def add_table_to_slide(slide, table: dict, left, top, width, height):
    header = table["header"]
    rows = table["rows"]
    if not header:
        return

    num_rows = 1 + len(rows)
    num_cols = len(header)

    if num_cols > 8:
        num_cols = 8
        header = header[:8]
        rows = [r[:8] for r in rows]

    max_rows = 12
    if num_rows > max_rows:
        rows = rows[:max_rows - 1]
        num_rows = max_rows

    tbl = slide.shapes.add_table(num_rows, num_cols, left, top, width, height).table

    for i, cell_text in enumerate(header):
        if i >= num_cols:
            break
        cell = tbl.cell(0, i)
        cell.text = strip_md_formatting(cell_text)
        for paragraph in cell.text_frame.paragraphs:
            paragraph.font.size = Pt(12)
            paragraph.font.bold = True
            paragraph.font.name = "PingFang SC"
            paragraph.font.color.rgb = RGBColor(255, 255, 255)
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor(0, 51, 102)

    for r_idx, row in enumerate(rows):
        for c_idx, cell_text in enumerate(row):
            if c_idx >= num_cols:
                break
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.text = strip_md_formatting(cell_text)
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.size = Pt(11)
                paragraph.font.name = "PingFang SC"
            if r_idx % 2 == 1:
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor(240, 245, 250)


def build_presentation(slides: list, title: str = "") -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)

    first_title = title
    for slide_data in slides:
        if slide_data["type"] == "title":
            first_title = slide_data["title"]
            break

    subtitle = ""
    for slide_data in slides:
        if slide_data["type"] == "title" and slide_data["lines"]:
            for line in slide_data["lines"]:
                if line["type"] == "quote":
                    subtitle = line["text"]
                    break
            break

    add_title_slide(prs, first_title, subtitle)

    for slide_data in slides:
        if slide_data["type"] == "section":
            add_section_slide(prs, slide_data["title"])
        elif slide_data["type"] == "content":
            add_content_slide(prs, slide_data["title"], slide_data["lines"], slide_data.get("table"))
        elif slide_data["type"] == "title":
            pass

    return prs


def main():
    parser = argparse.ArgumentParser(description="Convert Markdown to PowerPoint")
    parser.add_argument("input", help="Input Markdown file")
    parser.add_argument("output", help="Output PowerPoint file (.pptx)")
    parser.add_argument("--title", default="", help="Presentation title")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"[ERROR] Input file not found: {input_path}")
        sys.exit(1)

    md_text = input_path.read_text(encoding="utf-8")
    slides = parse_markdown(md_text)

    if not slides:
        print("[ERROR] No slides generated from markdown")
        sys.exit(1)

    prs = build_presentation(slides, args.title)
    prs.save(str(output_path))
    print(f"[OK] PowerPoint saved: {output_path}")


if __name__ == "__main__":
    main()
