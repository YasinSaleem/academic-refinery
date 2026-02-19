from docx import Document
from docx.shared import Pt


def export_docx(state: dict, output_path: str):
    doc = Document()
    paragraphs = state.get("paragraphs", [])

    for para in paragraphs:
        p = doc.add_paragraph()
        runs = para.get("runs", [])
        if not runs:
            p.add_run("")
            continue
        for run in runs:
            r = p.add_run(run.get("text", ""))
            r.bold = bool(run.get("bold")) if run.get("bold") is not None else None
            r.italic = bool(run.get("italic")) if run.get("italic") is not None else None
            size = run.get("size")
            if size:
                r.font.size = Pt(float(size))

    doc.save(output_path)
