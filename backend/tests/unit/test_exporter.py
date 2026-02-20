"""Unit tests for tools/exporter.py."""

import os
import tempfile

import pytest
from docx import Document

from tools.exporter import export_docx


class TestExportDocx:
    """Tests for export_docx function."""

    def test_export_creates_file(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        export_docx(sample_state, output_path)

        assert os.path.exists(output_path)

    def test_export_preserves_paragraph_count(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        export_docx(sample_state, output_path)

        doc = Document(output_path)
        assert len(doc.paragraphs) == len(sample_state["paragraphs"])

    def test_export_preserves_text(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        export_docx(sample_state, output_path)

        doc = Document(output_path)
        for i, para in enumerate(doc.paragraphs):
            expected_text = sample_state["paragraphs"][i]["text"]
            assert para.text == expected_text

    def test_export_preserves_bold(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        export_docx(sample_state, output_path)

        doc = Document(output_path)
        first_para = doc.paragraphs[0]

        bold_found = False
        for run in first_para.runs:
            if run.text == "Sample Document" and run.bold:
                bold_found = True

        assert bold_found

    def test_export_preserves_italic(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        export_docx(sample_state, output_path)

        doc = Document(output_path)
        second_para = doc.paragraphs[1]

        italic_found = False
        for run in second_para.runs:
            if run.text == "italic text" and run.italic:
                italic_found = True

        assert italic_found

    def test_export_preserves_font_size(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        sample_state["paragraphs"][0]["runs"][0]["size"] = 14.0

        export_docx(sample_state, output_path)

        doc = Document(output_path)
        first_run = doc.paragraphs[0].runs[0]

        assert first_run.font.size.pt == 14.0

    def test_export_empty_paragraphs(self, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        state = {
            "paragraphs": [
                {"text": "", "runs": []},
                {"text": "", "runs": []},
            ]
        }

        export_docx(state, output_path)

        doc = Document(output_path)
        assert len(doc.paragraphs) == 2

    def test_export_single_run_paragraph(self, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        state = {
            "paragraphs": [
                {
                    "text": "Single run",
                    "runs": [
                        {
                            "text": "Single run",
                            "bold": False,
                            "italic": False,
                            "size": None,
                        }
                    ],
                }
            ]
        }

        export_docx(state, output_path)

        doc = Document(output_path)
        assert doc.paragraphs[0].text == "Single run"

    def test_export_overwrites_existing_file(self, sample_state, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        export_docx(sample_state, output_path)

        doc = Document(output_path)
        original_count = len(doc.paragraphs)

        new_state = {
            "paragraphs": [
                {
                    "text": "New content",
                    "runs": [
                        {
                            "text": "New content",
                            "bold": False,
                            "italic": False,
                            "size": None,
                        }
                    ],
                }
            ]
        }

        export_docx(new_state, output_path)

        doc = Document(output_path)
        assert len(doc.paragraphs) == 1
        assert doc.paragraphs[0].text == "New content"

    def test_export_multiple_runs_with_formatting(self, temp_output_dir):
        output_path = os.path.join(temp_output_dir, "output.docx")

        state = {
            "paragraphs": [
                {
                    "text": "Bold and italic",
                    "runs": [
                        {"text": "Bold ", "bold": True, "italic": False, "size": None},
                        {"text": "and ", "bold": False, "italic": False, "size": None},
                        {"text": "italic", "bold": False, "italic": True, "size": None},
                    ],
                }
            ]
        }

        export_docx(state, output_path)

        doc = Document(output_path)
        para = doc.paragraphs[0]

        assert para.runs[0].bold is True
        assert para.runs[2].italic is True
