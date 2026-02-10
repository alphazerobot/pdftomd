# pdf2md

A lightweight Python CLI tool to convert PDF files to clean Markdown.

## Features

- **Text extraction** with paragraph merging and heading detection
- **Table extraction** → Markdown tables
- **OCR support** for scanned PDFs (optional)
- **Page range selection** — convert specific pages
- **Batch conversion** — process multiple PDFs at once
- **Metadata extraction** as YAML front matter
- **Zero config** — works out of the box with sensible defaults

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/pdf2md.git
cd pdf2md
pip3 install -r requirements.txt
```

### Optional: OCR support for scanned PDFs

```bash
pip3 install pytesseract pdf2image

# macOS
brew install tesseract poppler

# Ubuntu/Debian
sudo apt install tesseract-ocr poppler-utils
```

## Usage

```bash
# Basic conversion (creates report.md alongside the PDF)
python pdf2md.py report.pdf

# Specify output file
python pdf2md.py report.pdf -o notes.md

# Convert only specific pages
python pdf2md.py report.pdf --pages 1-5
python pdf2md.py report.pdf --pages 1,3,5-7

# Use OCR for scanned documents
python pdf2md.py scanned.pdf --ocr

# Include PDF metadata as YAML front matter
python pdf2md.py report.pdf --meta

# Insert horizontal rules between pages
python pdf2md.py report.pdf --breaks

# Batch convert all PDFs in a directory
python pdf2md.py *.pdf
```

## How It Works

1. **Text extraction** — Uses `pdfplumber` to extract text while preserving reading order
2. **Table detection** — Identifies tables and converts them to Markdown table syntax
3. **Text filtering** — Separates body text from table regions to avoid duplication
4. **Heading detection** — Heuristically identifies headings (ALL CAPS lines, numbered sections)
5. **Paragraph merging** — Rejoins lines that were split by PDF line breaks, including hyphenated words

## Output Example

Given a PDF with a title, paragraphs, and a table, the output looks like:

```markdown
## INTRODUCTION

This is the first paragraph of the document, with lines properly merged
back into flowing text.

| Name | Value | Description |
| --- | --- | --- |
| Alpha | 1.0 | First item |
| Beta | 2.5 | Second item |

### 1.1 Subsection

More content follows here...
```

## Python API

You can also use `pdf2md` as a library:

```python
from pdf2md import convert_pdf_to_markdown

# Basic conversion
convert_pdf_to_markdown("report.pdf")

# With options
convert_pdf_to_markdown(
    "report.pdf",
    output_path="output.md",
    page_range="1-10",
    ocr=False,
    include_page_breaks=True,
    include_metadata=True,
)
```

## Requirements

- Python 3.8+
- pdfplumber
- Pillow

## License

MIT
