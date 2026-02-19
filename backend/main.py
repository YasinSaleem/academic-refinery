from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import tempfile
import re
from typing import Any, Dict, List, Optional
from uuid import uuid4
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root (one level up from backend directory)
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

try:
    from backend.tools.parser import parse_document
    from backend.tools import TOOL_REGISTRY, parse_pdf
    from backend.tools.exporter import export_docx
    from backend.llm import (
        call_llm,
        llm_configured,
        parse_intent,
        rewrite_text,
        extract_selection_context,
    )
except Exception:
    from tools.parser import parse_document
    from tools import TOOL_REGISTRY, parse_pdf
    from tools.exporter import export_docx
    from llm import (
        call_llm,
        llm_configured,
        parse_intent,
        rewrite_text,
        extract_selection_context,
    )
from pydantic import BaseModel, Field

app = FastAPI(title="Academic Refinery - Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include preview router
try:
    from backend.routers import preview
except ImportError:
    from routers import preview
app.include_router(preview.router)

DOC_STORE: Dict[str, Dict[str, Any]] = {}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/llm-status")
async def llm_status():
    return llm_configured()


@app.post("/upload")
async def upload_doc(file: UploadFile = File(...)):
    filename = file.filename.lower()
    if not (filename.endswith(".docx") or filename.endswith(".pdf")):
        raise HTTPException(
            status_code=400, detail="Only .docx or .pdf files are accepted"
        )

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
    content = await file.read()
    tmp.write(content)
    tmp.flush()

    doc_id = str(uuid4())
    if filename.endswith(".pdf"):
        parsed = parse_pdf(tmp.name)
        DOC_STORE[doc_id] = {"path": tmp.name, "type": "pdf", "heading_overrides": {}}
    else:
        parsed = parse_document(tmp.name)
        DOC_STORE[doc_id] = {"path": tmp.name, "type": "docx", "heading_overrides": {}}
        parsed = _apply_heading_overrides(
            parsed, DOC_STORE[doc_id]["heading_overrides"]
        )
    return {"doc_id": doc_id, "state": parsed}


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    state: Dict[str, Any]
    doc_id: Optional[str] = None


class ChatResponse(BaseModel):
    state: Dict[str, Any]
    assistant_message: str
    tool_call: Optional[Dict[str, Any]] = None
    proposal: Optional[Dict[str, Any]] = None
    doc_id: Optional[str] = None


class ExportRequest(BaseModel):
    state: Dict[str, Any]
    doc_id: Optional[str] = None


@app.post("/export")
async def export_doc(req: ExportRequest):
    if req.doc_id and req.doc_id in DOC_STORE:
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") != "docx":
            raise HTTPException(
                status_code=400, detail="Export is only supported for .docx documents"
            )
        return FileResponse(
            entry["path"],
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename="edited.docx",
        )

    if req.state.get("source") != "docx":
        raise HTTPException(
            status_code=400, detail="Export is only supported for .docx documents"
        )

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
    export_docx(req.state, tmp.name)
    return FileResponse(
        tmp.name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename="edited.docx",
    )


class HeadingRequest(BaseModel):
    state: Dict[str, Any]
    paragraph_id: int
    enable: bool
    heading_level: Optional[int] = None
    doc_id: Optional[str] = None


class SyncStateRequest(BaseModel):
    state: Dict[str, Any]
    doc_id: str


@app.post("/sync-state")
async def sync_state(req: SyncStateRequest):
    """Sync the frontend state back to the stored document file."""
    if req.doc_id not in DOC_STORE:
        raise HTTPException(status_code=404, detail="Document not found")

    entry = DOC_STORE[req.doc_id]
    if entry.get("type") != "docx":
        raise HTTPException(
            status_code=400, detail="Sync is only supported for .docx documents"
        )

    if req.state.get("source") != "docx":
        raise HTTPException(status_code=400, detail="Invalid state format")

    # Update the stored file with the new state
    paragraphs = req.state.get("paragraphs", [])
    paragraph_ids = [p.get("id", 0) for p in paragraphs]

    try:
        _apply_state_to_docx(entry["path"], req.state, paragraph_ids)
        return {"status": "success", "message": "State synced successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync state: {str(e)}")


@app.post("/set-heading")
async def set_heading(req: HeadingRequest):
    state = req.state
    if req.doc_id and req.doc_id in DOC_STORE:
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") != "docx":
            raise HTTPException(
                status_code=400, detail="Headings can only be updated for .docx"
            )
        state = parse_document(entry["path"])
        state = _apply_heading_overrides(state, entry.get("heading_overrides", {}))

    if state.get("source") != "docx":
        raise HTTPException(
            status_code=400, detail="Headings can only be updated for .docx"
        )

    paragraphs = state.get("paragraphs", [])
    if req.paragraph_id < 0 or req.paragraph_id >= len(paragraphs):
        raise HTTPException(status_code=400, detail="Invalid paragraph id")

    paragraph = paragraphs[req.paragraph_id]
    paragraph["heading_override"] = bool(req.enable)
    paragraph["is_heading"] = bool(req.enable)
    paragraph["heading_source"] = "override"
    paragraph["heading_confidence"] = "high" if req.enable else None
    paragraph["heading_level"] = req.heading_level if req.enable else None

    if req.doc_id and req.doc_id in DOC_STORE:
        entry = DOC_STORE[req.doc_id]
        overrides = entry.setdefault("heading_overrides", {})
        overrides[str(req.paragraph_id)] = {
            "enable": bool(req.enable),
            "heading_level": req.heading_level,
        }
        try:
            from docx import Document

            doc = Document(entry["path"])
            para = doc.paragraphs[req.paragraph_id]
            if req.enable:
                level = req.heading_level or 1
                style_name = f"Heading {level}"
                if style_name in [s.name for s in doc.styles]:
                    para.style = doc.styles[style_name]
            else:
                if "Normal" in [s.name for s in doc.styles]:
                    para.style = doc.styles["Normal"]
            doc.save(entry["path"])
        except Exception:
            pass

    return {"state": state}


def _apply_heading_overrides(state: Dict[str, Any], overrides: Dict[str, Any]):
    if state.get("source") != "docx":
        return state
    paragraphs = state.get("paragraphs", [])
    for key, value in overrides.items():
        try:
            pid = int(key)
        except Exception:
            continue
        if 0 <= pid < len(paragraphs):
            enable = bool(value.get("enable"))
            paragraphs[pid]["heading_override"] = enable
            paragraphs[pid]["is_heading"] = enable
            paragraphs[pid]["heading_source"] = "override"
            paragraphs[pid]["heading_confidence"] = "high" if enable else None
            paragraphs[pid]["heading_level"] = value.get("heading_level")
    return state


def _apply_state_to_docx(
    doc_path: str, state: Dict[str, Any], paragraph_ids: list[int]
):
    """
    Apply state changes to DOCX file using hybrid approach.
    Uses lxml for surgical text replacement to preserve ALL formatting.
    """
    try:
        # Try the new lxml-based approach first
        try:
            from backend.core import DocxManager, TextReplacer
        except Exception:
            from core import DocxManager, TextReplacer

        with DocxManager(doc_path) as docx:
            paragraphs = state.get("paragraphs", [])
            for pid in paragraph_ids:
                if pid < 0 or pid >= len(paragraphs):
                    continue

                src_para = paragraphs[pid]
                new_text = src_para.get("text", "")

                # Get current text in the paragraph
                p_elem = docx.get_paragraph_by_index(pid)
                if p_elem is None:
                    continue

                old_text = docx.get_paragraph_text(p_elem)

                # Use surgical text replacement
                if old_text != new_text:
                    TextReplacer.replace_in_paragraph(docx, pid, old_text, new_text)

            docx.save()
    except Exception as e:
        # Fallback to old python-docx approach if lxml approach fails
        print(f"LXML approach failed, falling back to python-docx: {e}")
        _apply_state_to_docx_legacy(doc_path, state, paragraph_ids)


def _apply_state_to_docx_legacy(
    doc_path: str, state: Dict[str, Any], paragraph_ids: list[int]
):
    """Legacy python-docx approach (loses formatting but more stable)."""
    from docx import Document
    from docx.shared import Pt

    doc = Document(doc_path)
    paragraphs = state.get("paragraphs", [])
    for pid in paragraph_ids:
        if pid < 0 or pid >= len(paragraphs) or pid >= len(doc.paragraphs):
            continue
        src_para = paragraphs[pid]
        target = doc.paragraphs[pid]
        for run in list(target.runs):
            run._element.getparent().remove(run._element)
        for run in src_para.get("runs", []):
            r = target.add_run(run.get("text", ""))
            r.bold = bool(run.get("bold")) if run.get("bold") is not None else None
            r.italic = (
                bool(run.get("italic")) if run.get("italic") is not None else None
            )
            size = run.get("size")
            if size:
                r.font.size = Pt(float(size))
    doc.save(doc_path)


def _extract_paragraph_id(message: str) -> Optional[int]:
    match = re.search(r"paragraph\s+(\d+)", message)
    if not match:
        return None
    return max(int(match.group(1)) - 1, 0)


def _parse_intent(message: str) -> Optional[Dict[str, Any]]:
    msg = message.lower().strip()
    paragraph_id = _extract_paragraph_id(msg)
    if paragraph_id is None:
        return None

    if "bold" in msg:
        return {
            "name": "apply_bold",
            "args": {"paragraph_id": paragraph_id, "enable": True},
        }
    if "italic" in msg:
        return {
            "name": "apply_italic",
            "args": {"paragraph_id": paragraph_id, "enable": True},
        }

    size_match = re.search(r"font\s*size\s*(\d+(\.\d+)?)", msg)
    if size_match:
        size_value = float(size_match.group(1))
        return {
            "name": "change_font_size",
            "args": {"paragraph_id": paragraph_id, "size": size_value},
        }

    return None


def _resolve_paragraph_id(state: Dict[str, Any], target_text: str) -> Optional[int]:
    if not target_text:
        return None
    for para in state.get("paragraphs", []):
        text = para.get("text", "")
        if target_text.lower() in text.lower():
            return int(para.get("id", -1))
    return None


def _find_selection_in_document(
    state: Dict[str, Any], selected_text: str
) -> Optional[Dict[str, Any]]:
    """
    Find the location of selected text in the document.
    Returns dict with paragraph_id, start_offset, end_offset, and full_paragraph_text.
    """
    if not selected_text:
        return None

    paragraphs = state.get("paragraphs", [])
    for para in paragraphs:
        para_text = para.get("text", "")
        if selected_text in para_text:
            para_id = para.get("id", 0)
            start_idx = para_text.index(selected_text)
            end_idx = start_idx + len(selected_text)
            return {
                "paragraph_id": para_id,
                "start_offset": start_idx,
                "end_offset": end_idx,
                "selected_text": selected_text,
                "paragraph_text": para_text,
            }
    return None


def _find_multi_selection_in_document(
    state: Dict[str, Any], segments: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Find multiple selected text segments in the document.
    Returns list of selection info dicts, one for each segment.
    """
    results = []
    paragraphs = state.get("paragraphs", [])

    for segment in segments:
        text = segment.get("text", "")
        found = False

        for para in paragraphs:
            para_text = para.get("text", "")
            if text in para_text:
                para_id = para.get("id", 0)
                start_idx = para_text.index(text)
                end_idx = start_idx + len(text)
                results.append(
                    {
                        "paragraph_id": para_id,
                        "start_offset": start_idx,
                        "end_offset": end_idx,
                        "selected_text": text,
                        "paragraph_text": para_text,
                        "segment_index": segment.get("index", 0),
                    }
                )
                found = True
                break

        if not found:
            # If we can't find a segment, return None for the whole operation
            return None

    return results


def _apply_tool(state: Dict[str, Any], tool_call: Dict[str, Any]) -> Dict[str, Any]:
    if state.get("source") == "pdf":
        raise HTTPException(
            status_code=400, detail="Formatting tools only supported for .docx uploads"
        )

    tool_name = tool_call["name"]
    tool_fn = TOOL_REGISTRY.get(tool_name)
    if not tool_fn:
        raise HTTPException(status_code=400, detail=f"Unknown tool: {tool_name}")

    args = tool_call["args"]
    paragraph_id = args.get("paragraph_id")
    if not isinstance(paragraph_id, int):
        paragraph_id = _resolve_paragraph_id(state, args.get("target_text", ""))
    if not isinstance(paragraph_id, int) or paragraph_id < 0:
        raise HTTPException(status_code=400, detail="Invalid paragraph target")

    paragraphs = state.get("paragraphs", [])
    if paragraph_id < 0 or paragraph_id >= len(paragraphs):
        raise HTTPException(status_code=400, detail="Paragraph id out of range")

    args["paragraph_id"] = paragraph_id
    return tool_fn(state, **args)


def _find_section_range(state: Dict[str, Any], section_name: str):
    target = section_name.strip().lower()
    paragraphs = state.get("paragraphs", [])
    start_idx = None
    for idx, para in enumerate(paragraphs):
        text = (para.get("text") or "").strip().lower()
        if para.get("is_heading") and text == target:
            start_idx = idx
            break

    if start_idx is None:
        for idx, para in enumerate(paragraphs):
            text = (para.get("text") or "").strip().lower()
            if text == target:
                start_idx = idx
                break

    if start_idx is not None:
        end_idx = len(paragraphs)
        for idx in range(start_idx + 1, len(paragraphs)):
            if paragraphs[idx].get("is_heading"):
                end_idx = idx
                break
        return start_idx, end_idx, "heading", "high"

    docling_markdown = state.get("docling_markdown")
    if not docling_markdown:
        return None

    lines = [line.strip() for line in docling_markdown.splitlines()]
    section_start = None
    section_end = len(lines)
    for idx, line in enumerate(lines):
        if line.startswith("#"):
            heading_text = line.lstrip("#").strip().lower()
            if heading_text == target:
                section_start = idx
                break

    if section_start is None:
        return None

    for idx in range(section_start + 1, len(lines)):
        if lines[idx].startswith("#"):
            section_end = idx
            break

    section_content = "\n".join(lines[section_start + 1 : section_end]).strip().lower()
    if not section_content:
        return None

    candidate_ids = []
    for para in paragraphs:
        text = (para.get("text") or "").strip().lower()
        if text and text in section_content:
            candidate_ids.append(para.get("id"))

    if not candidate_ids:
        return None

    start_idx = min(candidate_ids) - 1
    if start_idx < 0:
        start_idx = min(candidate_ids)
    end_idx = max(candidate_ids) + 1
    return start_idx, end_idx, "docling", "medium"


def _section_text(state: Dict[str, Any], start_idx: int, end_idx: int) -> str:
    paragraphs = state.get("paragraphs", [])
    lines = []
    for idx in range(start_idx + 1, end_idx):
        text = paragraphs[idx].get("text") or ""
        if text.strip():
            lines.append(text)
    return "\n".join(lines).strip()


def _last_sentence(text: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s for s in sentences if s.strip()]
    return sentences[-1] if sentences else text


def _replace_paragraph_text(paragraph: Dict[str, Any], new_text: str):
    runs = paragraph.get("runs", [])
    if runs:
        _redistribute_text_over_runs(paragraph, new_text)
        return
    paragraph["runs"] = [
        {"id": 0, "text": new_text, "bold": False, "italic": False, "size": None}
    ]
    paragraph["text"] = new_text


def _split_sentences(text: str):
    sentences = []
    start = 0
    for match in re.finditer(r"(?<=[.!?])\s+", text):
        end = match.end()
        segment = text[start:end].strip()
        if segment:
            sentences.append((start, end))
        start = end
    if start < len(text):
        segment = text[start:].strip()
        if segment:
            sentences.append((start, len(text)))
    return sentences


def _redistribute_text_over_runs(paragraph: Dict[str, Any], new_text: str):
    runs = paragraph.get("runs", [])
    if not runs:
        paragraph["runs"] = [
            {"id": 0, "text": new_text, "bold": False, "italic": False, "size": None}
        ]
        paragraph["text"] = new_text
        return

    original_lengths = [len(run.get("text") or "") for run in runs]
    total_weight = sum(original_lengths)
    if total_weight == 0:
        runs[0]["text"] = new_text
        for run in runs[1:]:
            run["text"] = ""
        paragraph["text"] = new_text
        return

    total_chars = len(new_text)
    raw = [(total_chars * length) / total_weight for length in original_lengths]
    base = [int(val) for val in raw]
    remainder = total_chars - sum(base)
    if remainder > 0:
        fractions = sorted(
            [(idx, raw[idx] - base[idx]) for idx in range(len(base))],
            key=lambda item: item[1],
            reverse=True,
        )
        for idx, _ in fractions[:remainder]:
            base[idx] += 1

    cursor = 0
    for idx, run in enumerate(runs):
        length = base[idx]
        run["text"] = new_text[cursor : cursor + length]
        cursor += length

    if cursor < total_chars:
        runs[-1]["text"] = f"{runs[-1].get('text', '')}{new_text[cursor:]}"

    paragraph["text"] = "".join(run.get("text", "") for run in runs)


def _replace_text_range_in_runs(
    paragraph: Dict[str, Any], start: int, end: int, new_text: str
):
    runs = paragraph.get("runs", [])
    if not runs:
        _replace_paragraph_text(paragraph, new_text)
        return

    new_runs = []
    cumulative = 0
    inserted = False
    style_template = runs[0]

    for run in runs:
        run_text = run.get("text") or ""
        run_start = cumulative
        run_end = cumulative + len(run_text)

        if run_end <= start:
            new_runs.append(run)
        elif run_start >= end:
            if not inserted:
                new_runs.append(
                    {
                        "id": len(new_runs),
                        "text": new_text,
                        "bold": style_template.get("bold", False),
                        "italic": style_template.get("italic", False),
                        "size": style_template.get("size"),
                    }
                )
                inserted = True
            new_runs.append(run)
        else:
            prefix = run_text[: max(start - run_start, 0)]
            suffix = run_text[max(end - run_start, 0) :]
            if prefix:
                new_runs.append({**run, "text": prefix})
            if not inserted:
                new_runs.append(
                    {
                        "id": len(new_runs),
                        "text": new_text,
                        "bold": run.get("bold", False),
                        "italic": run.get("italic", False),
                        "size": run.get("size"),
                    }
                )
                inserted = True
            if suffix:
                new_runs.append({**run, "text": suffix})

        cumulative = run_end

    if not inserted:
        new_runs.append(
            {
                "id": len(new_runs),
                "text": new_text,
                "bold": style_template.get("bold", False),
                "italic": style_template.get("italic", False),
                "size": style_template.get("size"),
            }
        )

    paragraph["runs"] = new_runs
    paragraph["text"] = "".join(run.get("text", "") for run in new_runs)


def _replace_last_sentence(paragraph: Dict[str, Any], new_sentence: str):
    full_text = paragraph.get("text") or ""
    sentences = _split_sentences(full_text)
    if not sentences:
        _replace_paragraph_text(paragraph, new_sentence)
        return

    start, end = sentences[-1]
    _replace_text_range_in_runs(paragraph, start, end, new_sentence)


def _replace_sentence_at_index(
    paragraph: Dict[str, Any], sentence_index: int, new_sentence: str
):
    full_text = paragraph.get("text") or ""
    sentences = _split_sentences(full_text)
    if not sentences:
        _replace_paragraph_text(paragraph, new_sentence)
        return

    idx = sentence_index - 1
    if idx < 0 or idx >= len(sentences):
        raise HTTPException(status_code=400, detail="Sentence index out of range")
    start, end = sentences[idx]
    _replace_text_range_in_runs(paragraph, start, end, new_sentence)


class ProposalApplyRequest(BaseModel):
    proposal: Dict[str, Any]
    state: Dict[str, Any]
    doc_id: Optional[str] = None


@app.post("/apply-proposal")
async def apply_proposal(req: ProposalApplyRequest):
    proposal = req.proposal
    state = req.state
    if state.get("source") != "docx":
        raise HTTPException(
            status_code=400, detail="Proposals can only be applied to .docx documents"
        )

    paragraph_ids = proposal.get("paragraph_ids") or []
    if not paragraph_ids:
        raise HTTPException(status_code=400, detail="Proposal has no target paragraphs")

    scope = proposal.get("scope")
    new_text = proposal.get("new_text") or ""
    paragraphs = state.get("paragraphs", [])

    if scope == "last_sentence":
        last_pid = paragraph_ids[-1]
        if last_pid < 0 or last_pid >= len(paragraphs):
            raise HTTPException(status_code=400, detail="Invalid paragraph id")
        _replace_last_sentence(paragraphs[last_pid], new_text)
        if req.doc_id and req.doc_id in DOC_STORE:
            entry = DOC_STORE[req.doc_id]
            if entry.get("type") == "docx":
                _apply_state_to_docx(entry["path"], state, paragraph_ids)
                state = parse_document(entry["path"])
                state = _apply_heading_overrides(
                    state, entry.get("heading_overrides", {})
                )
        return {"state": state}
    if scope == "sentence":
        pid = proposal.get("paragraph_id")
        sentence_index = proposal.get("sentence_index")
        if not isinstance(pid, int) or not isinstance(sentence_index, int):
            raise HTTPException(status_code=400, detail="Invalid sentence target")
        if pid < 0 or pid >= len(paragraphs):
            raise HTTPException(status_code=400, detail="Invalid paragraph id")
        _replace_sentence_at_index(paragraphs[pid], sentence_index, new_text)
        if req.doc_id and req.doc_id in DOC_STORE:
            entry = DOC_STORE[req.doc_id]
            if entry.get("type") == "docx":
                _apply_state_to_docx(entry["path"], state, paragraph_ids)
                state = parse_document(entry["path"])
                state = _apply_heading_overrides(
                    state, entry.get("heading_overrides", {})
                )
        return {"state": state}

    if scope == "selection":
        # Handle selection scope - surgical text replacement
        pid = proposal.get("paragraph_id")
        selection_start = proposal.get("selection_start")
        selection_end = proposal.get("selection_end")

        if not isinstance(pid, int):
            raise HTTPException(
                status_code=400, detail="Invalid paragraph id for selection"
            )
        if pid < 0 or pid >= len(paragraphs):
            raise HTTPException(status_code=400, detail="Invalid paragraph id")
        if not isinstance(selection_start, int) or not isinstance(selection_end, int):
            raise HTTPException(status_code=400, detail="Invalid selection range")

        # Replace only the selected text range
        _replace_text_range_in_runs(
            paragraphs[pid], selection_start, selection_end, new_text
        )

        if req.doc_id and req.doc_id in DOC_STORE:
            entry = DOC_STORE[req.doc_id]
            if entry.get("type") == "docx":
                _apply_state_to_docx(entry["path"], state, paragraph_ids)
                state = parse_document(entry["path"])
                state = _apply_heading_overrides(
                    state, entry.get("heading_overrides", {})
                )
        return {"state": state}

    if scope == "multi_selection":
        # Handle multi-paragraph selection scope
        selections = proposal.get("selections", [])
        if not selections:
            raise HTTPException(
                status_code=400, detail="No selections provided for multi_selection"
            )

        # Apply each selection separately
        for sel in selections:
            pid = sel.get("paragraph_id")
            selection_start = sel.get("selection_start")
            selection_end = sel.get("selection_end")
            sel_new_text = sel.get("new_text", "")

            if not isinstance(pid, int) or pid < 0 or pid >= len(paragraphs):
                raise HTTPException(
                    status_code=400, detail=f"Invalid paragraph id: {pid}"
                )
            if not isinstance(selection_start, int) or not isinstance(
                selection_end, int
            ):
                raise HTTPException(status_code=400, detail="Invalid selection range")

            # Replace the selected text range
            _replace_text_range_in_runs(
                paragraphs[pid], selection_start, selection_end, sel_new_text
            )

        if req.doc_id and req.doc_id in DOC_STORE:
            entry = DOC_STORE[req.doc_id]
            if entry.get("type") == "docx":
                _apply_state_to_docx(entry["path"], state, paragraph_ids)
                state = parse_document(entry["path"])
                state = _apply_heading_overrides(
                    state, entry.get("heading_overrides", {})
                )
        return {"state": state}

    first_pid = paragraph_ids[0]
    if first_pid < 0 or first_pid >= len(paragraphs):
        raise HTTPException(status_code=400, detail="Invalid paragraph id")
    lines = [line.strip() for line in (new_text or "").splitlines() if line.strip()]
    if not lines:
        lines = [""]

    # If new text has more lines than available paragraphs, append leftovers to the last paragraph.
    if len(lines) > len(paragraph_ids):
        overflow = "\n".join(lines[len(paragraph_ids) - 1 :])
        lines = lines[: len(paragraph_ids) - 1] + [overflow]

    _replace_paragraph_text(paragraphs[first_pid], lines[0])
    for i, pid in enumerate(paragraph_ids[1:], start=1):
        if 0 <= pid < len(paragraphs):
            replacement = lines[i] if i < len(lines) else ""
            _replace_paragraph_text(paragraphs[pid], replacement)
    if req.doc_id and req.doc_id in DOC_STORE:
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") == "docx":
            _apply_state_to_docx(entry["path"], state, paragraph_ids)
            state = parse_document(entry["path"])
            state = _apply_heading_overrides(state, entry.get("heading_overrides", {}))
    return {"state": state}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    state = req.state
    if req.doc_id and req.doc_id in DOC_STORE:
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") == "docx":
            state = parse_document(entry["path"])
            state = _apply_heading_overrides(state, entry.get("heading_overrides", {}))
        else:
            state = parse_pdf(entry["path"])

    intent = parse_intent(req.message, state)
    if intent.get("tool_call", {}).get("name") == "rewrite_section":
        args = intent["tool_call"]["args"]
        section_name = args.get("section_name", "")
        scope = args.get("scope", "full")
        instruction = args.get("instruction", req.message)
        paragraph_id = args.get("paragraph_id")
        sentence_index = args.get("sentence_index")

        if state.get("source") != "docx":
            return ChatResponse(
                state=state,
                assistant_message="Section rewrites are only supported for .docx uploads right now.",
                tool_call=None,
                proposal=None,
                doc_id=req.doc_id,
            )

        # Check for selection context in the message
        selection_context = extract_selection_context(req.message)
        if selection_context or scope == "selection":
            # Handle multi-paragraph selection
            if selection_context and selection_context.get("is_multi"):
                segments = selection_context.get("segments", [])
                if not segments:
                    return ChatResponse(
                        state=state,
                        assistant_message="No text was selected for rewriting.",
                        tool_call=None,
                        proposal=None,
                        doc_id=req.doc_id,
                    )

                # Find all selected segments in the document
                multi_selection_info = _find_multi_selection_in_document(
                    state, segments
                )
                if not multi_selection_info:
                    return ChatResponse(
                        state=state,
                        assistant_message="Could not find all selected text in the document.",
                        tool_call=None,
                        proposal=None,
                        doc_id=req.doc_id,
                    )

                # Rewrite each segment separately
                rewritten_segments = []
                for sel_info in multi_selection_info:
                    rewritten = rewrite_text(sel_info["selected_text"], instruction)
                    if not rewritten:
                        return ChatResponse(
                            state=state,
                            assistant_message="LLM not configured. Set OPENROUTER_API_KEY and OPENROUTER_MODEL.",
                            tool_call=None,
                            proposal=None,
                            doc_id=req.doc_id,
                        )
                    rewritten_segments.append({**sel_info, "new_text": rewritten})

                # Create multi-selection proposal
                proposal = {
                    "section_name": section_name or "Multi-Paragraph Selection",
                    "scope": "multi_selection",
                    "instruction": instruction,
                    "selections": [
                        {
                            "paragraph_id": seg["paragraph_id"],
                            "selection_start": seg["start_offset"],
                            "selection_end": seg["end_offset"],
                            "old_text": seg["selected_text"],
                            "new_text": seg["new_text"],
                        }
                        for seg in rewritten_segments
                    ],
                    "paragraph_ids": [
                        seg["paragraph_id"] for seg in rewritten_segments
                    ],
                    "old_text": "\n\n".join(
                        [seg["selected_text"] for seg in rewritten_segments]
                    ),
                    "new_text": "\n\n".join(
                        [seg["new_text"] for seg in rewritten_segments]
                    ),
                    "match_source": "multi_selection",
                    "confidence": "high",
                }
                return ChatResponse(
                    state=state,
                    assistant_message="Proposed rewrite for multi-paragraph selection. Review the diff and confirm.",
                    tool_call=None,
                    proposal=proposal,
                    doc_id=req.doc_id,
                )

            # Handle single paragraph selection
            selected_text = selection_context.get("text") if selection_context else None

            if not selected_text:
                return ChatResponse(
                    state=state,
                    assistant_message="No text was selected for rewriting.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )

            # Find the selected text in the document
            selection_info = _find_selection_in_document(state, selected_text)
            if not selection_info:
                return ChatResponse(
                    state=state,
                    assistant_message="Could not find the selected text in the document.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )

            # Rewrite only the selected text
            rewritten = rewrite_text(selected_text, instruction)
            if not rewritten:
                return ChatResponse(
                    state=state,
                    assistant_message="LLM not configured. Set OPENROUTER_API_KEY and OPENROUTER_MODEL.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )

            # Create proposal for selection scope
            proposal = {
                "section_name": section_name or "Selection",
                "scope": "selection",
                "instruction": instruction,
                "paragraph_id": selection_info["paragraph_id"],
                "selection_start": selection_info["start_offset"],
                "selection_end": selection_info["end_offset"],
                "paragraph_ids": [selection_info["paragraph_id"]],
                "old_text": selected_text,
                "new_text": rewritten,
                "match_source": "selection",
                "confidence": "high",
            }
            return ChatResponse(
                state=state,
                assistant_message="Proposed rewrite for selected text. Review the diff and confirm.",
                tool_call=None,
                proposal=proposal,
                doc_id=req.doc_id,
            )

        if scope == "sentence" and isinstance(paragraph_id, int):
            paragraphs = state.get("paragraphs", [])
            if paragraph_id < 0 or paragraph_id >= len(paragraphs):
                return ChatResponse(
                    state=state,
                    assistant_message="Invalid paragraph target for sentence rewrite.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )
            paragraph = paragraphs[paragraph_id]
            paragraph_text = paragraph.get("text") or ""
            if not paragraph_text.strip():
                return ChatResponse(
                    state=state,
                    assistant_message="Target paragraph is empty.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )
            if not isinstance(sentence_index, int):
                sentence_index = 1
            sentences = _split_sentences(paragraph_text)
            if sentence_index < 1 or sentence_index > len(sentences):
                return ChatResponse(
                    state=state,
                    assistant_message="Sentence index out of range.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )
            start, end = sentences[sentence_index - 1]
            target_text = paragraph_text[start:end]
            rewritten = rewrite_text(target_text, instruction)
            if not rewritten:
                return ChatResponse(
                    state=state,
                    assistant_message="LLM not configured. Set OPENROUTER_API_KEY and OPENROUTER_MODEL.",
                    tool_call=None,
                    proposal=None,
                    doc_id=req.doc_id,
                )
            proposal = {
                "section_name": section_name,
                "scope": scope,
                "instruction": instruction,
                "paragraph_id": paragraph_id,
                "sentence_index": sentence_index,
                "paragraph_ids": [paragraph_id],
                "old_text": target_text,
                "new_text": rewritten,
                "match_source": "direct",
                "confidence": "high",
            }
            return ChatResponse(
                state=state,
                assistant_message="Proposed sentence rewrite. Review the diff and confirm.",
                tool_call=None,
                proposal=proposal,
                doc_id=req.doc_id,
            )

        section_range = _find_section_range(state, section_name)
        if not section_range:
            return ChatResponse(
                state=state,
                assistant_message=f"Could not find a '{section_name}' section.",
                tool_call=None,
                proposal=None,
                doc_id=req.doc_id,
            )

        start_idx, end_idx, match_source, confidence = section_range
        paragraph_ids = list(range(start_idx + 1, end_idx))
        if not paragraph_ids:
            return ChatResponse(
                state=state,
                assistant_message=f"'{section_name}' section has no content paragraphs.",
                tool_call=None,
                proposal=None,
                doc_id=req.doc_id,
            )

        section_text = _section_text(state, start_idx, end_idx)
        if scope == "last_sentence":
            target_text = _last_sentence(section_text)
            rewritten = rewrite_text(target_text, instruction)
        else:
            target_text = section_text
            rewritten = rewrite_text(section_text, instruction)

        if not rewritten:
            return ChatResponse(
                state=state,
                assistant_message="LLM not configured. Set OPENROUTER_API_KEY and OPENROUTER_MODEL.",
                tool_call=None,
                proposal=None,
                doc_id=req.doc_id,
            )

        proposal = {
            "section_name": section_name,
            "scope": scope,
            "instruction": instruction,
            "paragraph_ids": paragraph_ids,
            "old_text": target_text,
            "new_text": rewritten,
            "match_source": match_source,
            "confidence": confidence,
        }

        return ChatResponse(
            state=state,
            assistant_message=f"Proposed rewrite for {section_name} ({scope}). Review the diff and confirm.",
            tool_call=None,
            proposal=proposal,
            doc_id=req.doc_id,
        )

    llm_result = call_llm(req.message, state)
    tool_call = llm_result.get("tool_call")
    assistant_message = llm_result.get("assistant_message") or ""

    if not tool_call:
        fallback_call = _parse_intent(req.message)
        if fallback_call:
            tool_call = fallback_call
        else:
            return ChatResponse(
                state=state,
                assistant_message=assistant_message
                or "I can only handle: bold, italic, or font size changes for a paragraph.",
                tool_call=None,
                doc_id=req.doc_id,
            )

    # Check if there's selection context in the message for formatting tools
    selection_context = extract_selection_context(req.message)
    if selection_context and tool_call.get("name") in [
        "apply_bold",
        "apply_italic",
        "change_font_size",
    ]:
        # Get the selected text
        selected_text = selection_context.get("text")
        if selected_text:
            # Find the selection in the document to get offsets
            selection_info = _find_selection_in_document(state, selected_text)
            if selection_info and req.doc_id and req.doc_id in DOC_STORE:
                # Inject offsets into tool call args
                tool_call["args"]["selection_start"] = selection_info["start_offset"]
                tool_call["args"]["selection_end"] = selection_info["end_offset"]
                if "paragraph_id" not in tool_call["args"]:
                    tool_call["args"]["paragraph_id"] = selection_info["paragraph_id"]

    # Check if this is a selection-based formatting request
    args = tool_call.get("args", {})
    selection_start = args.get("selection_start")
    selection_end = args.get("selection_end")
    paragraph_id = args.get("paragraph_id")

    if (
        selection_start is not None
        and selection_end is not None
        and isinstance(paragraph_id, int)
        and req.doc_id
        and req.doc_id in DOC_STORE
    ):
        # Use lxml-based selection formatting
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") == "docx":
            try:
                from backend.core import (
                    apply_bold_selection,
                    apply_italic_selection,
                    change_font_size_selection,
                )
            except Exception:
                from core import (
                    apply_bold_selection,
                    apply_italic_selection,
                    change_font_size_selection,
                )

            tool_name = tool_call.get("name")
            docx_path = entry["path"]

            if tool_name == "apply_bold":
                apply_bold_selection(
                    docx_path,
                    paragraph_id,
                    selection_start,
                    selection_end,
                    args.get("enable", True),
                )
            elif tool_name == "apply_italic":
                apply_italic_selection(
                    docx_path,
                    paragraph_id,
                    selection_start,
                    selection_end,
                    args.get("enable", True),
                )
            elif tool_name == "change_font_size":
                change_font_size_selection(
                    docx_path,
                    paragraph_id,
                    selection_start,
                    selection_end,
                    args.get("size", 12),
                )

            # Re-parse to get updated state
            updated_state = parse_document(docx_path)
            updated_state = _apply_heading_overrides(
                updated_state, entry.get("heading_overrides", {})
            )

            return ChatResponse(
                state=updated_state,
                assistant_message=assistant_message
                or f"Applied {tool_name} to selected text in paragraph {paragraph_id + 1}.",
                tool_call=tool_call,
                doc_id=req.doc_id,
            )

    # Check if this is a selection-based formatting request
    args = tool_call.get("args", {})
    selection_start = args.get("selection_start")
    selection_end = args.get("selection_end")
    paragraph_id = args.get("paragraph_id")

    if (
        selection_start is not None
        and selection_end is not None
        and isinstance(paragraph_id, int)
        and req.doc_id
        and req.doc_id in DOC_STORE
    ):
        # Use lxml-based selection formatting
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") == "docx":
            try:
                from backend.core import (
                    apply_bold_selection,
                    apply_italic_selection,
                    change_font_size_selection,
                )
            except Exception:
                from core import (
                    apply_bold_selection,
                    apply_italic_selection,
                    change_font_size_selection,
                )

            tool_name = tool_call.get("name")
            docx_path = entry["path"]

            if tool_name == "apply_bold":
                apply_bold_selection(
                    docx_path,
                    paragraph_id,
                    selection_start,
                    selection_end,
                    args.get("enable", True),
                )
            elif tool_name == "apply_italic":
                apply_italic_selection(
                    docx_path,
                    paragraph_id,
                    selection_start,
                    selection_end,
                    args.get("enable", True),
                )
            elif tool_name == "change_font_size":
                change_font_size_selection(
                    docx_path,
                    paragraph_id,
                    selection_start,
                    selection_end,
                    args.get("size", 12),
                )

            # Re-parse to get updated state
            updated_state = parse_document(docx_path)
            updated_state = _apply_heading_overrides(
                updated_state, entry.get("heading_overrides", {})
            )

            return ChatResponse(
                state=updated_state,
                assistant_message=assistant_message
                or f"Applied {tool_name} to selected text in paragraph {paragraph_id + 1}.",
                tool_call=tool_call,
                doc_id=req.doc_id,
            )

    # Fall back to original state-based formatting
    updated_state = _apply_tool(state, tool_call)
    if req.doc_id and req.doc_id in DOC_STORE:
        entry = DOC_STORE[req.doc_id]
        if entry.get("type") == "docx":
            pid = tool_call["args"].get("paragraph_id")
            if isinstance(pid, int):
                _apply_state_to_docx(entry["path"], updated_state, [pid])
                updated_state = parse_document(entry["path"])
                updated_state = _apply_heading_overrides(
                    updated_state, entry.get("heading_overrides", {})
                )
    return ChatResponse(
        state=updated_state,
        assistant_message=assistant_message
        or f"Applied {tool_call['name']} to paragraph {tool_call['args']['paragraph_id'] + 1}.",
        tool_call=tool_call,
        doc_id=req.doc_id,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
