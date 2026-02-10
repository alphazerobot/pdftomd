#!/usr/bin/env python3
"""
pdf2md - Convert PDF files to Markdown

Usage:
    python pdf2md.py input.pdf                  # Output to input.md
    python pdf2md.py input.pdf -o output.md     # Specify output file
    python pdf2md.py input.pdf --pages 1-5      # Convert specific pages
    python pdf2md.py input.pdf --ocr            # Use OCR for scanned PDFs
    python pdf2md.py *.pdf                      # Batch convert multiple PDFs

Requirements:
    pip3 install pdfplumber Pillow

Optional (for OCR support):
    pip3 install pytesseract pdf2image
    # Also requires system packages: tesseract-ocr, poppler-utils
"""

import argparse
import os
import re
import sys
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    print("Error: pdfplumber is required. Install with: pip3 install pdfplumber Pillow")
    sys.exit(1)


def extract_tables_as_markdown(page):
    """Extract tables from a page and return them as Markdown tables."""
    tables = page.extract_tables()
    md_tables = []

    for table in tables:
        if not table or len(table) < 1:
            continue

        # Clean cells
        cleaned = []
        for row in table:
            cleaned.append([
                (cell or "").replace("\n", " ").strip() for cell in row
            ])

        if len(cleaned) < 1:
            continue

        # Build markdown table
        header = cleaned[0]
        col_count = len(header)
        lines = []

        # Header row
        lines.append("| " + " | ".join(header) + " |")
        # Separator
        lines.append("| " + " | ".join(["---"] * col_count) + " |")
        # Data rows
        for row in cleaned[1:]:
            # Pad or trim row to match header column count
            padded = row + [""] * (col_count - len(row)) if len(row) < col_count else row[:col_count]
            lines.append("| " + " | ".join(padded) + " |")

        md_tables.append("\n".join(lines))

    return md_tables


def get_table_bboxes(page):
    """Get bounding boxes for all detected tables on a page."""
    settings = page.find_tables()
    bboxes = []
    for table in settings:
        bboxes.append(table.bbox)
    return bboxes


def is_in_table(char, bboxes):
    """Check if a character falls within any table bounding box."""
    cx, cy = char.get("x0", 0), char.get("top", 0)
    for bbox in bboxes:
        x0, top, x1, bottom = bbox
        if x0 <= cx <= x1 and top <= cy <= bottom:
            return True
    return False


def detect_headings(text_lines):
    """Heuristically detect headings and apply Markdown formatting."""
    result = []

    for line in text_lines:
        stripped = line.strip()
        if not stripped:
            result.append("")
            continue

        # Detect patterns that look like headings:
        # - All caps short lines (likely section headers)
        # - Lines ending with no period that are short
        # - Numbered sections like "1.2 Something"
        is_heading = False
        heading_level = "## "

        # Numbered section headers: "1. Title" or "1.2 Title" or "1.2.3 Title"
        if re.match(r"^\d+(\.\d+)*\.?\s+\S", stripped):
            depth = stripped.split()[0].count(".")
            if depth == 0:
                heading_level = "## "
            elif depth == 1:
                heading_level = "### "
            else:
                heading_level = "#### "
            # Only treat as heading if reasonably short
            if len(stripped) < 120:
                is_heading = True

        # ALL CAPS short lines (common for section headers)
        elif stripped.isupper() and len(stripped) < 80 and len(stripped.split()) <= 10:
            heading_level = "## "
            is_heading = True

        if is_heading:
            result.append(f"{heading_level}{stripped}")
        else:
            result.append(stripped)

    return result


def merge_paragraph_lines(lines):
    """Merge lines that belong to the same paragraph."""
    merged = []
    buffer = ""

    for line in lines:
        # Blank line or heading → flush buffer
        if not line or line.startswith("#"):
            if buffer:
                merged.append(buffer)
                buffer = ""
            merged.append(line)
            continue

        # Table row
        if line.startswith("|"):
            if buffer:
                merged.append(buffer)
                buffer = ""
            merged.append(line)
            continue

        # If current line looks like a continuation of a paragraph
        if buffer:
            # If previous line ended with a hyphen (word wrap), join without space
            if buffer.endswith("-"):
                buffer = buffer[:-1] + line
            else:
                buffer += " " + line
        else:
            buffer = line

    if buffer:
        merged.append(buffer)

    return merged


def convert_page(page, page_num, use_ocr=False):
    """Convert a single PDF page to Markdown text."""
    markdown_parts = []

    if use_ocr:
        # OCR path for scanned documents
        try:
            from pdf2image import convert_from_path
            import pytesseract
        except ImportError:
            print("Error: OCR requires pytesseract and pdf2image.")
            print("Install with: pip3 install pytesseract pdf2image")
            print("Also install system packages: tesseract-ocr, poppler-utils")
            sys.exit(1)

        img = page.to_image(resolution=300)
        pil_img = img.original
        text = pytesseract.image_to_string(pil_img)
        if text.strip():
            lines = text.split("\n")
            lines = detect_headings(lines)
            lines = merge_paragraph_lines(lines)
            markdown_parts.append("\n\n".join(lines))
        return "\n\n".join(markdown_parts)

    # Standard extraction path
    # 1) Extract tables and their bounding boxes
    md_tables = extract_tables_as_markdown(page)
    table_bboxes = get_table_bboxes(page)

    # 2) Extract text, excluding table regions
    text = page.extract_text(x_tolerance=3, y_tolerance=3)

    if text:
        # If we have tables, try to filter out table text from the main text
        # (pdfplumber's extract_text includes table text)
        if table_bboxes:
            # Re-extract text filtering out table regions
            chars = page.chars
            non_table_chars = [c for c in chars if not is_in_table(c, table_bboxes)]
            if non_table_chars:
                # Reconstruct text from non-table characters
                # Group by approximate y-position (line)
                lines_dict = {}
                for c in non_table_chars:
                    y_key = round(c["top"] / 3) * 3  # Group within 3pt
                    if y_key not in lines_dict:
                        lines_dict[y_key] = []
                    lines_dict[y_key].append(c)

                text_lines = []
                for y_key in sorted(lines_dict.keys()):
                    line_chars = sorted(lines_dict[y_key], key=lambda c: c["x0"])
                    line_text = "".join(c["text"] for c in line_chars)
                    text_lines.append(line_text)

                text_lines = detect_headings(text_lines)
                text_lines = merge_paragraph_lines(text_lines)
                markdown_parts.extend(text_lines)
            else:
                # All text is in tables
                pass
        else:
            lines = text.split("\n")
            lines = detect_headings(lines)
            lines = merge_paragraph_lines(lines)
            markdown_parts.extend(lines)

    # 3) Append tables
    for md_table in md_tables:
        markdown_parts.append("")
        markdown_parts.append(md_table)
        markdown_parts.append("")

    return "\n\n".join(markdown_parts)


def parse_page_range(page_str, total_pages):
    """Parse page range string like '1-5' or '1,3,5-7' into a list of 0-indexed page numbers."""
    pages = set()
    for part in page_str.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-", 1)
            start = max(1, int(start))
            end = min(total_pages, int(end))
            pages.update(range(start - 1, end))
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p - 1)
    return sorted(pages)


def convert_pdf_to_markdown(
    input_path,
    output_path=None,
    page_range=None,
    ocr=False,
    include_page_breaks=False,
    include_metadata=False,
):
    """Convert a PDF file to a Markdown file.

    Args:
        input_path: Path to the input PDF file.
        output_path: Path to the output .md file (default: same name as input with .md).
        page_range: String specifying pages to convert (e.g., '1-5', '1,3,7-10').
        ocr: Whether to use OCR for scanned PDFs.
        include_page_breaks: Whether to insert horizontal rules between pages.
        include_metadata: Whether to include PDF metadata at the top.

    Returns:
        Path to the created Markdown file.
    """
    input_path = Path(input_path)
    if not input_path.exists():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)

    if output_path is None:
        output_path = input_path.with_suffix(".md")
    else:
        output_path = Path(output_path)

    print(f"Converting: {input_path} → {output_path}")

    with pdfplumber.open(str(input_path)) as pdf:
        total_pages = len(pdf.pages)
        print(f"  Total pages: {total_pages}")

        # Determine which pages to process
        if page_range:
            pages_to_process = parse_page_range(page_range, total_pages)
            print(f"  Processing pages: {', '.join(str(p + 1) for p in pages_to_process)}")
        else:
            pages_to_process = list(range(total_pages))

        md_parts = []

        # Optional metadata header
        if include_metadata:
            meta = pdf.metadata or {}
            md_parts.append("---")
            for key in ["Title", "Author", "Subject", "Creator", "Producer"]:
                val = meta.get(f"/{key}") or meta.get(key, "")
                if val:
                    md_parts.append(f"{key.lower()}: \"{val}\"")
            md_parts.append(f"pages: {total_pages}")
            md_parts.append(f"source: \"{input_path.name}\"")
            md_parts.append("---")
            md_parts.append("")

        # Convert each page
        for i, page_idx in enumerate(pages_to_process):
            page = pdf.pages[page_idx]
            print(f"  Processing page {page_idx + 1}/{total_pages}...")

            page_md = convert_page(page, page_idx + 1, use_ocr=ocr)

            if page_md.strip():
                md_parts.append(page_md)

            if include_page_breaks and i < len(pages_to_process) - 1:
                md_parts.append("\n---\n")

    # Join and clean up
    markdown = "\n\n".join(md_parts)

    # Clean up excessive blank lines
    markdown = re.sub(r"\n{4,}", "\n\n\n", markdown)
    markdown = markdown.strip() + "\n"

    # Write output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")

    print(f"  Done! Output: {output_path} ({len(markdown):,} chars)")
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Convert PDF files to Markdown",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python pdf2md.py report.pdf                    Convert to report.md
  python pdf2md.py report.pdf -o notes.md        Specify output filename
  python pdf2md.py report.pdf --pages 1-5        Convert only pages 1 through 5
  python pdf2md.py report.pdf --pages 1,3,5-7    Convert specific pages
  python pdf2md.py report.pdf --ocr              Use OCR for scanned documents
  python pdf2md.py report.pdf --meta             Include PDF metadata as YAML front matter
  python pdf2md.py report.pdf --breaks           Insert horizontal rules between pages
  python pdf2md.py *.pdf                         Batch convert all PDFs in directory
        """,
    )

    parser.add_argument("input", nargs="+", help="Input PDF file(s)")
    parser.add_argument("-o", "--output", help="Output Markdown file (single file mode only)")
    parser.add_argument("--pages", help="Page range to convert (e.g., '1-5', '1,3,7-10')")
    parser.add_argument("--ocr", action="store_true", help="Use OCR for scanned PDFs")
    parser.add_argument("--breaks", action="store_true", help="Insert page breaks (horizontal rules) between pages")
    parser.add_argument("--meta", action="store_true", help="Include PDF metadata as YAML front matter")

    args = parser.parse_args()

    if args.output and len(args.input) > 1:
        print("Error: --output can only be used with a single input file.")
        sys.exit(1)

    for input_file in args.input:
        convert_pdf_to_markdown(
            input_path=input_file,
            output_path=args.output,
            page_range=args.pages,
            ocr=args.ocr,
            include_page_breaks=args.breaks,
            include_metadata=args.meta,
        )


if __name__ == "__main__":
    main()
