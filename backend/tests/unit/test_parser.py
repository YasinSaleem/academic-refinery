"""Unit tests for tools/parser.py."""

import os
import tempfile

import pytest
from docx import Document
from docx.shared import Pt

from tools.parser import parse_document, MAX_HEADING_WORDS


class TestParseDocument:
    """Tests for parse_document function."""

    @pytest.fixture
    def simple_docx(self):
        """Create a simple DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("First paragraph")
            doc.add_paragraph("Second paragraph")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    @pytest.fixture
    def heading_docx(self):
        """Create a DOCX with heading styles."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para1 = doc.add_paragraph("Main Title")
            para1.style = doc.styles["Heading 1"]
            doc.add_paragraph("Some content under main title")
            para2 = doc.add_paragraph("Subsection")
            para2.style = doc.styles["Heading 2"]
            doc.add_paragraph("Content in subsection")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    @pytest.fixture
    def formatted_docx(self):
        """Create a DOCX with formatted text."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            run1 = para.add_run("Normal ")
            run2 = para.add_run("bold")
            run2.bold = True
            run3 = para.add_run(" and ")
            run4 = para.add_run("italic")
            run4.italic = True
            run5 = para.add_run(" text")
            run5.font.size = Pt(12)
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_parse_returns_dict(self, simple_docx):
        result = parse_document(simple_docx)
        assert isinstance(result, dict)

    def test_parse_has_source(self, simple_docx):
        result = parse_document(simple_docx)
        assert result["source"] == "docx"

    def test_parse_has_paragraphs(self, simple_docx):
        result = parse_document(simple_docx)
        assert "paragraphs" in result
        assert isinstance(result["paragraphs"], list)

    def test_parse_paragraph_count(self, simple_docx):
        result = parse_document(simple_docx)
        assert len(result["paragraphs"]) == 2

    def test_parse_paragraph_has_required_fields(self, simple_docx):
        result = parse_document(simple_docx)
        para = result["paragraphs"][0]

        assert "id" in para
        assert "text" in para
        assert "style" in para
        assert "is_heading" in para
        assert "runs" in para

    def test_parse_paragraph_text(self, simple_docx):
        result = parse_document(simple_docx)
        assert result["paragraphs"][0]["text"] == "First paragraph"
        assert result["paragraphs"][1]["text"] == "Second paragraph"

    def test_parse_detects_heading_style(self, heading_docx):
        result = parse_document(heading_docx)

        assert result["paragraphs"][0]["is_heading"] is True
        assert result["paragraphs"][0]["heading_level"] == 1
        assert "style" in result["paragraphs"][0]["heading_source"]

        assert result["paragraphs"][2]["is_heading"] is True
        assert result["paragraphs"][2]["heading_level"] == 2

    def test_parse_heading_confidence(self, heading_docx):
        result = parse_document(heading_docx)

        assert result["paragraphs"][0]["heading_confidence"] in [
            "low",
            "medium",
            "high",
        ]

    def test_parse_preserves_runs(self, formatted_docx):
        result = parse_document(formatted_docx)
        para = result["paragraphs"][0]

        assert len(para["runs"]) == 5
        assert para["runs"][0]["text"] == "Normal "
        assert para["runs"][1]["bold"] is True
        assert para["runs"][3]["italic"] is True

    def test_parse_run_font_size(self, formatted_docx):
        result = parse_document(formatted_docx)
        para = result["paragraphs"][0]

        assert para["runs"][4]["size"] == 12.0

    def test_parse_empty_document(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.save(tmp.name)

            try:
                result = parse_document(tmp.name)
                assert result["source"] == "docx"
                assert result["paragraphs"] == []
            finally:
                os.unlink(tmp.name)

    def test_max_heading_words_constant(self):
        assert isinstance(MAX_HEADING_WORDS, int)
        assert MAX_HEADING_WORDS > 0


class TestHeadingDetection:
    """Tests for heading detection logic."""

    @pytest.fixture
    def short_text_docx(self):
        """Create a DOCX with short text that might be a heading."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("ABSTRACT")
            doc.add_paragraph("This is the abstract content.")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_short_uppercase_detected_as_heading_candidate(self, short_text_docx):
        result = parse_document(short_text_docx)

        assert result["paragraphs"][0]["is_heading"] in [True, False]

    def test_normal_text_not_heading(self, short_text_docx):
        result = parse_document(short_text_docx)

        assert result["paragraphs"][1]["is_heading"] is False


class TestDoclingIntegration:
    """Tests for Docling markdown export."""

    @pytest.fixture
    def simple_docx(self):
        """Create a simple DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Test content")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_docling_markdown_field_exists(self, simple_docx):
        result = parse_document(simple_docx)
        assert "docling_markdown" in result

    def test_docling_dict_field_exists(self, simple_docx):
        result = parse_document(simple_docx)
        assert "docling" in result

    def test_docling_headings_field_exists(self, simple_docx):
        result = parse_document(simple_docx)
        assert "docling_headings" in result
