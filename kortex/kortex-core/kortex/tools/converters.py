"""
File Conversion Tools for KORTEX.

Provides PDF↔DOCX conversion and file rename utilities.
Uses pymupdf for PDF and python-docx for DOCX — both already in pyproject.toml.
"""

import os
import logging
from pathlib import Path
from typing import Optional

from .registry import tool

logger = logging.getLogger(__name__)


@tool(
    id="pdf_to_docx",
    name="PDF to DOCX Converter",
    description="Convert a PDF file to a DOCX (Word) document. Extracts text and preserves basic formatting.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "input_path": {
                "type": "string",
                "description": "Path to the source PDF file",
            },
            "output_path": {
                "type": "string",
                "description": "Path for the output DOCX file (auto-generated if omitted)",
            },
        },
        "required": ["input_path"],
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "output_path": {"type": "string"},
            "pages": {"type": "integer"},
        },
    },
)
async def pdf_to_docx(params: dict) -> dict:
    """Convert PDF to DOCX.

    Args:
        params: Dict with 'input_path', optional 'output_path'

    Returns:
        Dict with success, output_path, pages
    """
    input_path = params["input_path"]
    output_path = params.get("output_path")

    if not os.path.exists(input_path):
        return {"success": False, "output_path": "", "pages": 0, "error": "Input file not found"}

    if not output_path:
        output_path = str(Path(input_path).with_suffix(".docx"))

    try:
        import fitz  # pymupdf

        doc = fitz.open(input_path)
        pages = len(doc)

        from docx import Document
        from docx.shared import Pt, Inches

        word_doc = Document()

        # Set default font
        style = word_doc.styles["Normal"]
        font = style.font
        font.name = "Calibri"
        font.size = Pt(11)

        for page_num in range(pages):
            page = doc[page_num]
            text = page.get_text("text")

            if page_num > 0:
                word_doc.add_page_break()

            # Split text into paragraphs and add them
            paragraphs = text.split("\n")
            for para_text in paragraphs:
                stripped = para_text.strip()
                if stripped:
                    word_doc.add_paragraph(stripped)

        doc.close()

        # Save DOCX
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        word_doc.save(output_path)

        logger.info(f"Converted PDF→DOCX: {input_path} → {output_path} ({pages} pages)")

        return {
            "success": True,
            "output_path": os.path.abspath(output_path),
            "pages": pages,
        }

    except ImportError as e:
        return {"success": False, "output_path": "", "pages": 0, "error": f"Missing dependency: {e}"}
    except Exception as e:
        logger.error(f"PDF→DOCX conversion failed: {e}")
        return {"success": False, "output_path": "", "pages": 0, "error": str(e)}


@tool(
    id="docx_to_pdf",
    name="DOCX to PDF Converter",
    description="Convert a DOCX (Word) document to PDF.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "input_path": {
                "type": "string",
                "description": "Path to the source DOCX file",
            },
            "output_path": {
                "type": "string",
                "description": "Path for the output PDF file (auto-generated if omitted)",
            },
        },
        "required": ["input_path"],
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "output_path": {"type": "string"},
            "pages": {"type": "integer"},
        },
    },
)
async def docx_to_pdf(params: dict) -> dict:
    """Convert DOCX to PDF.

    Args:
        params: Dict with 'input_path', optional 'output_path'

    Returns:
        Dict with success, output_path, pages
    """
    input_path = params["input_path"]
    output_path = params.get("output_path")

    if not os.path.exists(input_path):
        return {"success": False, "output_path": "", "pages": 0, "error": "Input file not found"}

    if not output_path:
        output_path = str(Path(input_path).with_suffix(".pdf"))

    try:
        from docx import Document
        import fitz  # pymupdf

        # Read DOCX
        word_doc = Document(input_path)

        # Extract all text
        full_text = []
        for para in word_doc.paragraphs:
            full_text.append(para.text)

        text_content = "\n".join(full_text)

        # Create PDF using pymupdf
        pdf_doc = fitz.open()
        page = pdf_doc.new_page()

        # Insert text with wrapping
        text_rect = fitz.Rect(72, 72, page.rect.width - 72, page.rect.height - 72)
        fontsize = 11
        rc = page.insert_textbox(
            text_rect,
            text_content,
            fontsize=fontsize,
            fontname="helv",
            align=0,  # left align
        )

        # If text overflows, add more pages
        overflow_text = text_content
        while rc < 0:
            # Text didn't fit — get what's left and add a new page
            # Simple approach: split text and paginate
            lines = overflow_text.split("\n")
            mid = len(lines) // 2
            overflow_text = "\n".join(lines[mid:])

            page = pdf_doc.new_page()
            text_rect = fitz.Rect(72, 72, page.rect.width - 72, page.rect.height - 72)
            rc = page.insert_textbox(
                text_rect,
                overflow_text,
                fontsize=fontsize,
                fontname="helv",
                align=0,
            )

            if mid == 0:
                break

        pages = len(pdf_doc)

        # Save PDF
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        pdf_doc.save(output_path)
        pdf_doc.close()

        logger.info(f"Converted DOCX→PDF: {input_path} → {output_path} ({pages} pages)")

        return {
            "success": True,
            "output_path": os.path.abspath(output_path),
            "pages": pages,
        }

    except ImportError as e:
        return {"success": False, "output_path": "", "pages": 0, "error": f"Missing dependency: {e}"}
    except Exception as e:
        logger.error(f"DOCX→PDF conversion failed: {e}")
        return {"success": False, "output_path": "", "pages": 0, "error": str(e)}


@tool(
    id="file_renamer",
    name="File Renamer",
    description="Rename a file or directory.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Current path of the file/directory",
            },
            "new_name": {
                "type": "string",
                "description": "New name (just the filename, not full path)",
            },
        },
        "required": ["path", "new_name"],
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "old_path": {"type": "string"},
            "new_path": {"type": "string"},
        },
    },
)
async def file_renamer(params: dict) -> dict:
    """Rename a file or directory.

    Args:
        params: Dict with 'path', 'new_name'

    Returns:
        Dict with success, old_path, new_path
    """
    path = params["path"]
    new_name = params["new_name"]

    if not os.path.exists(path):
        return {"success": False, "old_path": path, "new_path": "", "error": "Path not found"}

    try:
        parent_dir = os.path.dirname(path)
        new_path = os.path.join(parent_dir, new_name)

        if os.path.exists(new_path):
            return {
                "success": False,
                "old_path": path,
                "new_path": new_path,
                "error": "Destination already exists",
            }

        os.rename(path, new_path)

        logger.info(f"Renamed: {path} → {new_path}")
        return {
            "success": True,
            "old_path": os.path.abspath(path),
            "new_path": os.path.abspath(new_path),
        }

    except Exception as e:
        logger.error(f"Rename failed: {e}")
        return {"success": False, "old_path": path, "new_path": "", "error": str(e)}


# ════════════════════════════════════════════════════════════════════════════════
# Utility: detect conversion type from user text
# ════════════════════════════════════════════════════════════════════════════════

CONVERSION_PATTERNS = {
    ("pdf", "docx"): "pdf_to_docx",
    ("pdf", "word"): "pdf_to_docx",
    ("pdf", "doc"): "pdf_to_docx",
    ("docx", "pdf"): "docx_to_pdf",
    ("word", "pdf"): "docx_to_pdf",
    ("doc", "pdf"): "docx_to_pdf",
}


def detect_conversion(text: str) -> Optional[dict]:
    """Detect file conversion intent from natural language.

    Args:
        text: User message text

    Returns:
        Dict with 'tool_id', 'source_ext', 'target_ext' or None
    """
    import re

    text_lower = text.lower()

    # Pattern: "convert X.pdf to word/docx"
    match = re.search(
        r"convert\s+(.+?)\s+to\s+(pdf|docx|word|doc)",
        text_lower,
    )
    if not match:
        # Pattern: "turn X into Y"
        match = re.search(
            r"(?:turn|change|transform)\s+(.+?)\s+(?:into|to)\s+(pdf|docx|word|doc)",
            text_lower,
        )
    if not match:
        # Pattern: "pdf to word"
        match = re.search(
            r"(pdf|docx|word|doc)\s+to\s+(pdf|docx|word|doc)",
            text_lower,
        )

    if match:
        source_text = match.group(1).strip()
        target_format = match.group(2).strip()

        # Try to extract the file path
        file_path = None
        path_match = re.search(r'["\']?([A-Za-z]:[/\\].+?\.\w+)["\']?', text)
        if not path_match:
            path_match = re.search(r'["\']?([/~].+?\.\w+)["\']?', text)
        if not path_match:
            path_match = re.search(r'["\']?(\S+\.\w+)["\']?', text)
        if path_match:
            file_path = path_match.group(1)

        # Determine source format from file extension or text
        source_ext = None
        if file_path:
            source_ext = Path(file_path).suffix.lstrip(".").lower()
        else:
            for ext in ("pdf", "docx", "doc", "word"):
                if ext in source_text:
                    source_ext = ext
                    break

        if source_ext:
            target_ext = target_format
            tool_id = CONVERSION_PATTERNS.get((source_ext, target_ext))
            if tool_id:
                return {
                    "tool_id": tool_id,
                    "source_ext": source_ext,
                    "target_ext": target_ext,
                    "file_path": file_path,
                }

    return None
