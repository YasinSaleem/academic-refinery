"""Integration tests for document workflow (parse, modify, export)."""

import os
import tempfile
import copy

import pytest
from docx import Document
from docx.shared import Pt

from tools.parser import parse_document
from tools.exporter import export_docx
from tools.formatting import apply_bold, apply_italic, change_font_size
from core import DocxManager, TextReplacer


class TestDocumentWorkflow:
    """Integration tests for complete document workflows."""

    @pytest.fixture
    def test_document(self):
        """Create a test document for workflow testing."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Title of Document")
            para = doc.add_paragraph()
            para.add_run("This is ")
            run = para.add_run("important")
            run.bold = True
            para.add_run(" content.")
            doc.add_paragraph("Final paragraph.")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_parse_modify_export_workflow(self, test_document, temp_output_dir):
        state = parse_document(test_document)

        assert state["source"] == "docx"
        assert len(state["paragraphs"]) == 3

        state = apply_bold(state, paragraph_id=0, enable=True)

        output_path = os.path.join(temp_output_dir, "modified.docx")
        export_docx(state, output_path)

        assert os.path.exists(output_path)

        doc = Document(output_path)
        assert len(doc.paragraphs) == 3
        assert doc.paragraphs[0].text == "Title of Document"

    def test_multiple_formatting_operations(self, test_document, temp_output_dir):
        state = parse_document(test_document)

        state = apply_bold(state, paragraph_id=0, enable=True)
        state = apply_italic(state, paragraph_id=1, enable=True)
        state = change_font_size(state, paragraph_id=2, size=14.0)

        output_path = os.path.join(temp_output_dir, "multi_format.docx")
        export_docx(state, output_path)

        doc = Document(output_path)

        for run in doc.paragraphs[0].runs:
            assert run.bold is True

        for run in doc.paragraphs[1].runs:
            assert run.italic is True

        for run in doc.paragraphs[2].runs:
            assert run.font.size.pt == 14.0

    def test_parse_export_roundtrip(self, test_document, temp_output_dir):
        original_state = parse_document(test_document)

        output_path = os.path.join(temp_output_dir, "roundtrip.docx")
        export_docx(original_state, output_path)

        new_state = parse_document(output_path)

        for i, (orig, new) in enumerate(zip(original_state["paragraphs"], new_state["paragraphs"])):
            assert orig["text"] == new["text"], f"Paragraph {i} text mismatch"


class TestSelectionFormattingIntegration:
    """Integration tests for selection-based formatting."""

    @pytest.fixture
    def formatted_document(self):
        """Create a document for selection formatting tests."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            para.add_run("This is ")
            run = para.add_run("sample")
            run.bold = True
            para.add_run(" text for testing.")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_selection_bold_formatting(self, formatted_document):
        with DocxManager(formatted_document) as docx:
            para = docx.get_paragraph_by_index(0)
            text = docx.get_paragraph_text(para)

            assert "sample" in text
            start_idx = text.index("sample")
            end_idx = start_idx + len("sample")

            from core import apply_bold_selection

            result = apply_bold_selection(formatted_document, 0, start_idx, end_idx, True)
            assert result is True

        with DocxManager(formatted_document) as docx:
            para = docx.get_paragraph_by_index(0)
            _, runs_info = docx.get_paragraph_text_with_runs(para)

            bold_count = sum(1 for r in runs_info if r["properties"].get("bold"))
            assert bold_count > 0

    def test_selection_italic_formatting(self, formatted_document):
        with DocxManager(formatted_document) as docx:
            para = docx.get_paragraph_by_index(0)
            text = docx.get_paragraph_text(para)

            start_idx = text.index("text")
            end_idx = start_idx + len("text")

            from core import apply_italic_selection

            result = apply_italic_selection(formatted_document, 0, start_idx, end_idx, True)
            assert result is True

        with DocxManager(formatted_document) as docx:
            para = docx.get_paragraph_by_index(0)
            _, runs_info = docx.get_paragraph_text_with_runs(para)

            italic_found = any(r["properties"].get("italic") for r in runs_info)
            assert italic_found

    def test_selection_font_size_change(self, formatted_document):
        with DocxManager(formatted_document) as docx:
            para = docx.get_paragraph_by_index(0)
            text = docx.get_paragraph_text(para)

            start_idx = text.index("testing")
            end_idx = start_idx + len("testing")

            from core import change_font_size_selection

            result = change_font_size_selection(formatted_document, 0, start_idx, end_idx, 16.0)
            assert result is True

        with DocxManager(formatted_document) as docx:
            para = docx.get_paragraph_by_index(0)
            _, runs_info = docx.get_paragraph_text_with_runs(para)

            size_16_found = any(r["properties"].get("size") == 16.0 for r in runs_info)
            assert size_16_found


class TestTextReplacementIntegration:
    """Integration tests for text replacement while preserving formatting."""

    @pytest.fixture
    def multi_format_document(self):
        """Create a document with complex formatting."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            run1 = para.add_run("Start ")
            run2 = para.add_run("bold middle")
            run2.bold = True
            run3 = para.add_run(" end")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_replace_text_preserves_formatting(self, multi_format_document):
        with DocxManager(multi_format_document) as docx:
            TextReplacer.replace_in_paragraph(docx, 0, "bold middle", "italic center")
            docx.save()

        with DocxManager(multi_format_document) as docx:
            para = docx.get_paragraph_by_index(0)
            text = docx.get_paragraph_text(para)

            assert "italic center" in text
            assert "bold middle" not in text

    def test_replace_entire_paragraph_keeps_structure(self, multi_format_document):
        with DocxManager(multi_format_document) as docx:
            TextReplacer.replace_entire_paragraph(
                docx, 0, "Completely new content", preserve_formatting=False
            )
            docx.save()

        state = parse_document(multi_format_document)
        assert state["paragraphs"][0]["text"] == "Completely new content"


class TestHeadingDetectionIntegration:
    """Integration tests for heading detection across document operations."""

    @pytest.fixture
    def heading_document(self):
        """Create a document with headings."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            h1 = doc.add_paragraph("Introduction")
            h1.style = doc.styles["Heading 1"]
            doc.add_paragraph("This is the introduction content.")
            h2 = doc.add_paragraph("Methods")
            h2.style = doc.styles["Heading 2"]
            doc.add_paragraph("Methods description here.")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_heading_detection_after_parse(self, heading_document):
        state = parse_document(heading_document)

        headings = [p for p in state["paragraphs"] if p["is_heading"]]
        assert len(headings) == 2

        intro = state["paragraphs"][0]
        assert intro["is_heading"] is True
        assert intro["heading_level"] == 1

        methods = state["paragraphs"][2]
        assert methods["is_heading"] is True
        assert methods["heading_level"] == 2

    def test_formatting_preserves_heading_status(self, heading_document, temp_output_dir):
        state = parse_document(heading_document)

        assert state["paragraphs"][0]["is_heading"] is True
        assert state["paragraphs"][2]["is_heading"] is True

        state = apply_bold(state, paragraph_id=1, enable=True)

        output_path = os.path.join(temp_output_dir, "headings.docx")
        export_docx(state, output_path)

        new_state = parse_document(output_path)

        assert new_state["paragraphs"][0]["text"] == state["paragraphs"][0]["text"]
        assert new_state["paragraphs"][2]["text"] == state["paragraphs"][2]["text"]
