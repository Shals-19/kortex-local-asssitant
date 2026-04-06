"""
File Conversion REST API routes for KORTEX.
"""

import os
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Conversion"])


class ConvertRequest(BaseModel):
    input_path: str
    output_path: Optional[str] = None
    target_format: str  # "docx", "pdf"


class ConvertResponse(BaseModel):
    success: bool
    output_path: str
    pages: int = 0
    message: str = ""
    error: Optional[str] = None


@router.post("/convert", response_model=ConvertResponse)
async def convert_file(req: ConvertRequest):
    """Convert a file to a different format.

    Supported conversions:
    - PDF → DOCX
    - DOCX → PDF
    """
    if not os.path.exists(req.input_path):
        raise HTTPException(status_code=404, detail=f"File not found: {req.input_path}")

    source_ext = Path(req.input_path).suffix.lower().lstrip(".")
    target = req.target_format.lower().strip(".")

    # Normalize target
    if target in ("word", "doc"):
        target = "docx"

    params = {
        "input_path": req.input_path,
    }
    if req.output_path:
        params["output_path"] = req.output_path

    try:
        if source_ext == "pdf" and target == "docx":
            from kortex.tools.converters import pdf_to_docx
            result = await pdf_to_docx(params)

        elif source_ext in ("docx", "doc") and target == "pdf":
            from kortex.tools.converters import docx_to_pdf
            result = await docx_to_pdf(params)

        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported conversion: {source_ext} → {target}. "
                       f"Supported: PDF→DOCX, DOCX→PDF",
            )

        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "Conversion failed"))

        return ConvertResponse(
            success=True,
            output_path=result["output_path"],
            pages=result.get("pages", 0),
            message=f"Converted {source_ext.upper()} → {target.upper()} ({result.get('pages', 0)} pages)",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Conversion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
