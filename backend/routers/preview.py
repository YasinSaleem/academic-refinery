"""
FastAPI router for preview generation and retrieval.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional

try:
    from backend.services.pdf_generator import pdf_generator
except ImportError:
    from services.pdf_generator import pdf_generator

router = APIRouter(prefix="/preview", tags=["preview"])


class GeneratePreviewRequest(BaseModel):
    doc_id: str


class PreviewStatusResponse(BaseModel):
    exists: bool
    path: Optional[str] = None


@router.post("/generate")
async def generate_preview(
    request: GeneratePreviewRequest, background_tasks: BackgroundTasks
):
    """
    Generate PDF preview for a document.
    Returns immediately with status.
    """
    try:
        from backend.main import DOC_STORE
    except ImportError:
        from main import DOC_STORE

    if request.doc_id not in DOC_STORE:
        raise HTTPException(status_code=404, detail="Document not found")

    entry = DOC_STORE[request.doc_id]
    if entry.get("type") != "docx":
        raise HTTPException(
            status_code=400, detail="Only DOCX files supported for preview"
        )

    docx_path = entry["path"]

    # Check if fresh preview already exists
    existing = pdf_generator.get_preview_path(request.doc_id)
    if existing:
        return {
            "status": "ready",
            "message": "Preview already exists",
            "url": f"/preview/{request.doc_id}",
        }

    # Generate new preview
    try:
        pdf_path = pdf_generator.generate_preview(docx_path, request.doc_id)
        return {
            "status": "ready",
            "message": "Preview generated successfully",
            "url": f"/preview/{request.doc_id}",
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Preview generation failed: {str(e)}"
        )


@router.get("/{doc_id}")
async def get_preview(doc_id: str):
    """Serve the preview PDF."""
    pdf_path = pdf_generator.get_preview_path(doc_id)
    if not pdf_path:
        raise HTTPException(
            status_code=404,
            detail="Preview not found or expired. Generate a new preview.",
        )

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"preview_{doc_id}.pdf",
        headers={
            "Content-Disposition": f'inline; filename="preview_{doc_id}.pdf"',
            "Cache-Control": "no-cache",
        },
    )


@router.get("/status/{doc_id}", response_model=PreviewStatusResponse)
async def check_preview_status(doc_id: str):
    """Check if preview exists and is fresh."""
    path = pdf_generator.get_preview_path(doc_id)
    return PreviewStatusResponse(exists=path is not None, path=path)


@router.delete("/{doc_id}")
async def delete_preview(doc_id: str):
    """Delete a preview PDF (useful when document is modified)."""
    pdf_path = pdf_generator.get_preview_path(doc_id)
    if pdf_path:
        try:
            from pathlib import Path

            Path(pdf_path).unlink(missing_ok=True)
            return {"status": "deleted", "message": "Preview deleted"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete: {str(e)}")
    else:
        return {"status": "not_found", "message": "Preview did not exist"}
