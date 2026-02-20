"""Unit tests for core/text_replacer.py."""

import os
import tempfile

import pytest
from docx import Document
from docx.shared import Pt

from core import DocxManager, TextReplacer


class TestTextReplacerReplaceInParagraph:
    """Tests for TextReplacer.replace_in_paragraph method."""

    @pytest.fixture
    def simple_docx(self):
        """Create a simple DOCX file for testing."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Hello World")
            doc.add_paragraph("Second paragraph")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    @pytest.fixture
    def multi_run_docx(self):
        """Create a DOCX with multiple runs in a paragraph."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            para.add_run("First ")
            run = para.add_run("bold")
            run.bold = True
            para.add_run(" part")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_replace_simple_text(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            result = TextReplacer.replace_in_paragraph(docx, 0, "Hello", "Hi")
            assert result is True

            paragraphs = docx.get_paragraphs()
            text = docx.get_paragraph_text(paragraphs[0])
            assert text == "Hi World"

    def test_replace_nonexistent_text(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            result = TextReplacer.replace_in_paragraph(
                docx, 0, "Nonexistent", "Replacement"
            )
            assert result is False

    def test_replace_invalid_paragraph_index(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            result = TextReplacer.replace_in_paragraph(docx, 99, "Hello", "Hi")
            assert result is False

    def test_replace_in_second_paragraph(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            result = TextReplacer.replace_in_paragraph(docx, 1, "Second", "Third")
            assert result is True

            paragraphs = docx.get_paragraphs()
            text = docx.get_paragraph_text(paragraphs[1])
            assert text == "Third paragraph"

    def test_replace_across_multiple_runs(self, multi_run_docx):
        with DocxManager(multi_run_docx) as docx:
            result = TextReplacer.replace_in_paragraph(
                docx, 0, "bold part", "formatted text"
            )
            assert result is True

            paragraphs = docx.get_paragraphs()
            text = docx.get_paragraph_text(paragraphs[0])
            assert "formatted text" in text
            assert "bold part" not in text

    def test_replace_preserves_formatting_in_affected_run(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            run = para.add_run("bold text here")
            run.bold = True
            doc.save(tmp.name)

            try:
                with DocxManager(tmp.name) as docx:
                    result = TextReplacer.replace_in_paragraph(
                        docx, 0, "text", "content"
                    )
                    assert result is True

                    _, runs_info = docx.get_paragraph_text_with_runs(
                        docx.get_paragraphs()[0]
                    )
                    assert any(r["properties"].get("bold") for r in runs_info)
            finally:
                os.unlink(tmp.name)


class TestTextReplacerReplaceEntireParagraph:
    """Tests for TextReplacer.replace_entire_paragraph method."""

    @pytest.fixture
    def test_docx(self):
        """Create a test DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            run = para.add_run("Original ")
            run.bold = True
            para.add_run("content")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_replace_entire_paragraph_preserve_formatting(self, test_docx):
        with DocxManager(test_docx) as docx:
            result = TextReplacer.replace_entire_paragraph(
                docx, 0, "New content", preserve_formatting=True
            )
            assert result is True

            paragraphs = docx.get_paragraphs()
            text = docx.get_paragraph_text(paragraphs[0])
            assert text == "New content"

    def test_replace_entire_paragraph_clean(self, test_docx):
        with DocxManager(test_docx) as docx:
            result = TextReplacer.replace_entire_paragraph(
                docx, 0, "Clean content", preserve_formatting=False
            )
            assert result is True

            paragraphs = docx.get_paragraphs()
            text = docx.get_paragraph_text(paragraphs[0])
            assert text == "Clean content"

    def test_replace_entire_paragraph_invalid_index(self, test_docx):
        with DocxManager(test_docx) as docx:
            result = TextReplacer.replace_entire_paragraph(docx, 99, "New content")
            assert result is False


class TestTextReplacerSmartReplace:
    """Tests for TextReplacer.smart_replace method."""

    @pytest.fixture
    def test_docx(self):
        """Create a test DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Test paragraph for smart replace")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_smart_replace_preserve_strategy(self, test_docx):
        with DocxManager(test_docx) as docx:
            result = TextReplacer.smart_replace(
                docx, 0, "Test", "Demo", strategy="preserve"
            )
            assert result is True

            paragraphs = docx.get_paragraphs()
            text = docx.get_paragraph_text(paragraphs[0])
            assert "Demo" in text

    def test_smart_replace_clean_strategy(self, test_docx):
        with DocxManager(test_docx) as docx:
            result = TextReplacer.smart_replace(
                docx, 0, "paragraph", "section", strategy="clean"
            )
            assert result is True

    def test_smart_replace_invalid_strategy_raises(self, test_docx):
        with DocxManager(test_docx) as docx:
            with pytest.raises(ValueError):
                TextReplacer.smart_replace(docx, 0, "Test", "Demo", strategy="invalid")
