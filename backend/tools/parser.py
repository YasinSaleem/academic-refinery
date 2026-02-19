from docx import Document
from docling.document_converter import DocumentConverter
import re

MAX_HEADING_WORDS = 12

_docling_converter = DocumentConverter()


def parse_document(file_path: str):
    """Parse a .docx file and return a JSON-serializable state.

    This follows the MVP parser shape described in MVP.md.
    """
    doc = Document(file_path)
    paragraphs = []

    for idx, para in enumerate(doc.paragraphs):
        style_name = None
        try:
            if para.style is not None:
                style_name = para.style.name
        except Exception:
            style_name = None

        para_data = {
            "id": idx,
            "text": para.text,
            "style": style_name,
            "is_heading": False,
            "heading_level": None,
            "heading_source": None,
            "heading_confidence": None,
            "heading_override": None,
            "runs": [],
        }

        for run_idx, run in enumerate(para.runs):
            size_pt = None
            if run.font and run.font.size:
                try:
                    size_pt = run.font.size.pt
                except Exception:
                    size_pt = None

            para_data["runs"].append({
                "id": run_idx,
                "text": run.text,
                "bold": bool(run.font.bold) if run.font is not None else False,
                "italic": bool(run.font.italic) if run.font is not None else False,
                "size": size_pt,
            })

        paragraphs.append(para_data)

    docling_markdown = None
    docling_dict = None
    docling_headings = []
    try:
        result = _docling_converter.convert(file_path)
        doc = result.document
        docling_markdown = doc.export_to_markdown()
        docling_dict = doc.export_to_dict()
        for line in docling_markdown.splitlines():
            if line.strip().startswith("#"):
                heading_text = line.lstrip("#").strip()
                if heading_text:
                    docling_headings.append(heading_text)
    except Exception:
        docling_markdown = None
        docling_dict = None

    def normalize_heading(text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text.strip().lower())
        return cleaned

    def is_heading_candidate(text: str) -> bool:
        if not text:
            return False
        word_count = len(text.split())
        return word_count <= MAX_HEADING_WORDS

    docling_heading_set = {
        normalize_heading(h) for h in docling_headings if is_heading_candidate(h)
    }
    has_docling = len(docling_heading_set) > 0

    for para in paragraphs:
        text_stripped = (para.get("text") or "").strip()
        normalized = normalize_heading(text_stripped) if text_stripped else ""
        style_name = para.get("style") or ""

        style_heading = bool(style_name and "heading" in style_name.lower())
        docling_heading = normalized in docling_heading_set if normalized else False
        candidate = is_heading_candidate(text_stripped)
        heuristic_heading = False
        if not has_docling and not style_heading and text_stripped and candidate:
            words = text_stripped.split()
            is_short = len(words) <= 8
            is_upper = text_stripped.isupper()
            ends_colon = text_stripped.endswith(":")
            heuristic_heading = (is_upper and is_short) or ends_colon

        if candidate and docling_heading and style_heading:
            para["is_heading"] = True
            para["heading_source"] = "style+docling"
            para["heading_confidence"] = "high"
        elif candidate and docling_heading:
            para["is_heading"] = True
            para["heading_source"] = "docling"
            para["heading_confidence"] = "medium"
        elif candidate and style_heading:
            para["is_heading"] = True
            para["heading_source"] = "style"
            para["heading_confidence"] = "medium"
        elif candidate and heuristic_heading:
            para["is_heading"] = True
            para["heading_source"] = "heuristic"
            para["heading_confidence"] = "low"
        else:
            para["is_heading"] = False
            para["heading_source"] = None
            para["heading_confidence"] = None

        if style_heading:
            parts = style_name.split()
            if len(parts) > 1 and parts[1].isdigit():
                para["heading_level"] = int(parts[1])

    return {
        "source": "docx",
        "paragraphs": paragraphs,
        "docling_markdown": docling_markdown,
        "docling": docling_dict,
        "docling_headings": docling_headings,
    }
