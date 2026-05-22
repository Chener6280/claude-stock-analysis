#!/usr/bin/env python3
"""
Convert Word (.docx) to PDF.
Priority on macOS: LibreOffice headless (no popups) > weasyprint (pure Python, no popups)
On Linux: LibreOffice headless.
On Windows: weasyprint only (docx2pdf removed to prevent popups).
"""

# Anti-popup guard: enforce headless / no-GUI environment
import os
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("DISPLAY", "")
os.environ.setdefault("BROWSER", "dummy")
os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")
os.environ["SDL_VIDEODRIVER"] = "dummy"

# Block docx2pdf from being imported
block_dir = "/tmp/docx2pdf_block"
if block_dir not in os.sys.path:
    os.sys.path.insert(0, block_dir)

# Fontconfig isolation
STOCK_TOOLS_DIR = os.path.expanduser("~/.claude/stock-tools")
FONTS_CONF = os.path.join(STOCK_TOOLS_DIR, "fonts.conf")
if os.path.isfile(FONTS_CONF):
    os.environ["FONTCONFIG_FILE"] = FONTS_CONF
    os.environ["FONTCONFIG_PATH"] = STOCK_TOOLS_DIR
    os.makedirs("/tmp/fontconfig-cache-stock", exist_ok=True)

import argparse
import platform
import subprocess
import sys
from pathlib import Path


def convert_with_libreoffice(input_path: Path, output_path: Path):
    """Convert DOCX to PDF using LibreOffice in headless mode. No popups."""
    output_dir = output_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    system = platform.system()
    candidates = []

    if system == "Darwin":
        candidates = [
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",
            "/Applications/LibreOffice.app/Contents/MacOS/libreoffice",
        ]
    elif system == "Linux":
        candidates = ["/usr/bin/libreoffice", "/usr/bin/soffice"]

    for base in ["libreoffice", "soffice"]:
        try:
            result = subprocess.run(
                ["which", base], capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                p = result.stdout.strip()
                if p not in candidates:
                    candidates.append(p)
        except Exception:
            pass

    candidates = [c for c in candidates if Path(c).exists()]

    for cmd in candidates:
        try:
            result = subprocess.run(
                [
                    cmd,
                    "--headless",
                    "--convert-to", "pdf",
                    "--outdir", str(output_dir),
                    str(input_path),
                ],
                capture_output=True,
                text=True,
                timeout=180,
                env={**os.environ, "DISPLAY": ""},
            )
            if result.returncode == 0:
                generated = output_dir / input_path.with_suffix(".pdf").name
                if generated.exists():
                    if generated.resolve() != output_path.resolve():
                        generated.rename(output_path)
                    return True
        except Exception:
            continue

    return False


def convert_with_weasyprint(input_path: Path, output_path: Path):
    """
    Pure-Python fallback using python-docx + weasyprint.
    No external GUI apps, no popups.
    Handles paragraphs, headings, bold/italic, and tables.
    """
    try:
        from docx import Document
        from docx.table import Table
        from weasyprint import HTML, CSS
    except ImportError:
        return False

    doc = Document(str(input_path))
    html_parts = ["<!DOCTYPE html><html><head><meta charset='utf-8'><style>"]
    html_parts.append("""
        @page { size: A4; margin: 2.5cm; }
        body { font-family: "PingFang SC", "Heiti SC", "STHeiti", sans-serif; font-size: 11pt; line-height: 1.6; color: #333; }
        h1 { font-size: 20pt; color: #003366; border-bottom: 2px solid #003366; padding-bottom: 6px; margin-top: 24pt; }
        h2 { font-size: 16pt; color: #003366; margin-top: 20pt; }
        h3 { font-size: 13pt; color: #003366; margin-top: 16pt; }
        p { margin: 6pt 0; }
        table { width: 100%; border-collapse: collapse; margin: 12pt 0; font-size: 10pt; }
        th, td { border: 1px solid #ccc; padding: 6px 8px; text-align: left; }
        th { background: #003366; color: #fff; font-weight: bold; }
        tr:nth-child(even) { background: #f5f5f5; }
        blockquote { margin: 10pt 0; padding: 10pt 14pt; background: #f8f9fa; border-left: 4px solid #003366; color: #555; font-style: italic; }
        strong { font-weight: bold; }
        em { font-style: italic; }
    """)
    html_parts.append("</style></head><body>")

    def para_to_html(para):
        text_parts = []
        for run in para.runs:
            text = run.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if run.bold:
                text = f"<strong>{text}</strong>"
            if run.italic:
                text = f"<em>{text}</em>"
            text_parts.append(text)
        return "".join(text_parts) if text_parts else para.text

    def table_to_html(table):
        rows_html = []
        for i, row in enumerate(table.rows):
            cells = []
            for cell in row.cells:
                cell_text = " ".join(p.text for p in cell.paragraphs)
                cell_text = cell_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                tag = "th" if i == 0 else "td"
                cells.append(f"<{tag}>{cell_text}</{tag}>")
            rows_html.append("<tr>" + "".join(cells) + "</tr>")
        return "<table>" + "".join(rows_html) + "</table>"

    for block in doc.element.body:
        if block.tag.endswith("p"):
            para = None
            for p in doc.paragraphs:
                if p._element is block:
                    para = p
                    break
            if para is None:
                continue
            text = para_to_html(para)
            if not text.strip():
                continue
            style_name = para.style.name if para.style else "Normal"
            if style_name.startswith("Heading 1"):
                html_parts.append(f"<h1>{text}</h1>")
            elif style_name.startswith("Heading 2"):
                html_parts.append(f"<h2>{text}</h2>")
            elif style_name.startswith("Heading 3"):
                html_parts.append(f"<h3>{text}</h3>")
            else:
                html_parts.append(f"<p>{text}</p>")
        elif block.tag.endswith("tbl"):
            table = None
            for t in doc.tables:
                if t._element is block:
                    table = t
                    break
            if table:
                html_parts.append(table_to_html(table))

    html_parts.append("</body></html>")
    html = "\n".join(html_parts)

    HTML(string=html).write_pdf(str(output_path))
    return True


def convert_with_docx2pdf(input_path: Path, output_path: Path):
    """
    BLOCKED: docx2pdf triggers Microsoft Word GUI on macOS.
    This function is intentionally disabled.
    """
    return False


def main():
    parser = argparse.ArgumentParser(description="Convert DOCX to PDF")
    parser.add_argument("input", help="Input DOCX file")
    parser.add_argument("output", help="Output PDF file")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"[ERROR] Input file not found: {input_path}")
        sys.exit(1)

    # 1. Try LibreOffice headless first (no popups)
    if convert_with_libreoffice(input_path, output_path):
        print(f"[OK] PDF generated (via LibreOffice): {output_path}")
        return

    # 2. Try weasyprint pure-Python fallback (no popups, no external apps)
    if convert_with_weasyprint(input_path, output_path):
        print(f"[OK] PDF generated (via weasyprint): {output_path}")
        return

    # 3. docx2pdf is permanently blocked to prevent Word GUI popups
    print("[ERROR] Failed to convert DOCX to PDF.")
    print("        docx2pdf is disabled to prevent Microsoft Word popups.")
    print("        Please install LibreOffice:  brew install --cask libreoffice")
    print("        Or install weasyprint:       pip install weasyprint")
    sys.exit(1)


if __name__ == "__main__":
    main()
