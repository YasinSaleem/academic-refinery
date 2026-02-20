"""Unit tests for core/docx_manager.py."""

import os
import tempfile

import pytest
from docx import Document
from docx.shared import Pt

from core import DocxManager


class TestDocxManagerContext:
    """Tests for DocxManager context manager behavior."""

    def test_context_manager_enter_exit(self):
        """Test that context manager properly opens and closes."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Test")
            doc.save(tmp.name)

        try:
            with DocxManager(tmp.name) as docx:
                assert docx.xml_root is not None
                assert docx.xml_tree is not None
        finally:
            os.unlink(tmp.name)

    def test_context_manager_with_invalid_file(self):
        """Test that invalid file raises appropriate error."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            tmp.write(b"not a valid docx")

        try:
            with pytest.raises(Exception):
                with DocxManager(tmp.name):
                    pass
        finally:
            os.unlink(tmp.name)


class TestDocxManagerGetParagraphs:
    """Tests for DocxManager.get_paragraphs method."""

    @pytest.fixture
    def multi_para_docx(self):
        """Create a DOCX with multiple paragraphs."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("First paragraph")
            doc.add_paragraph("Second paragraph")
            doc.add_paragraph("Third paragraph")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_get_paragraphs_returns_list(self, multi_para_docx):
        with DocxManager(multi_para_docx) as docx:
            paragraphs = docx.get_paragraphs()
            assert isinstance(paragraphs, list)

    def test_get_paragraphs_count(self, multi_para_docx):
        with DocxManager(multi_para_docx) as docx:
            paragraphs = docx.get_paragraphs()
            assert len(paragraphs) == 3

    def test_get_paragraph_by_index_valid(self, multi_para_docx):
        with DocxManager(multi_para_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            assert para is not None

            para2 = docx.get_paragraph_by_index(2)
            assert para2 is not None

    def test_get_paragraph_by_index_invalid(self, multi_para_docx):
        with DocxManager(multi_para_docx) as docx:
            para = docx.get_paragraph_by_index(99)
            assert para is None

            para_neg = docx.get_paragraph_by_index(-1)
            assert para_neg is None


class TestDocxManagerGetText:
    """Tests for text extraction methods."""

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
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_get_paragraph_text(self, formatted_docx):
        with DocxManager(formatted_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            text = docx.get_paragraph_text(para)
            assert text == "Normal bold and italic"

    def test_get_paragraph_text_with_runs(self, formatted_docx):
        with DocxManager(formatted_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            full_text, runs_info = docx.get_paragraph_text_with_runs(para)

            assert full_text == "Normal bold and italic"
            assert len(runs_info) == 4

    def test_get_run_text(self, formatted_docx):
        with DocxManager(formatted_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            runs = docx.get_runs_in_paragraph(para)

            assert len(runs) == 4
            text = docx.get_run_text(runs[0])
            assert text == "Normal "


class TestDocxManagerSetRunText:
    """Tests for set_run_text method."""

    @pytest.fixture
    def simple_docx(self):
        """Create a simple DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Hello World")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_set_run_text(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            runs = docx.get_runs_in_paragraph(para)

            docx.set_run_text(runs[0], "Hi World")

            new_text = docx.get_run_text(runs[0])
            assert new_text == "Hi World"

    def test_set_run_text_marks_modified(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            runs = docx.get_runs_in_paragraph(para)

            docx._modified = False
            docx.set_run_text(runs[0], "Modified text")
            assert docx._modified is True


class TestDocxManagerExtractRunProperties:
    """Tests for _extract_run_properties method."""

    @pytest.fixture
    def formatted_docx(self):
        """Create a DOCX with various formatting."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            run = para.add_run("formatted")
            run.bold = True
            run.italic = True
            run.font.size = Pt(14)
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_extract_bold_property(self, formatted_docx):
        with DocxManager(formatted_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            _, runs_info = docx.get_paragraph_text_with_runs(para)

            assert runs_info[0]["properties"].get("bold") is True

    def test_extract_italic_property(self, formatted_docx):
        with DocxManager(formatted_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            _, runs_info = docx.get_paragraph_text_with_runs(para)

            assert runs_info[0]["properties"].get("italic") is True

    def test_extract_size_property(self, formatted_docx):
        with DocxManager(formatted_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            _, runs_info = docx.get_paragraph_text_with_runs(para)

            assert runs_info[0]["properties"].get("size") == 14.0


class TestDocxManagerSave:
    """Tests for save method."""

    @pytest.fixture
    def simple_docx(self):
        """Create a simple DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("Original text")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_save_modifications(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            runs = docx.get_runs_in_paragraph(para)
            docx.set_run_text(runs[0], "Modified text")
            docx.save()

        with DocxManager(simple_docx) as docx:
            para = docx.get_paragraph_by_index(0)
            text = docx.get_paragraph_text(para)
            assert text == "Modified text"

    def test_save_to_different_path(self, simple_docx):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as output:
            output_path = output.name
        os.unlink(output_path)

        try:
            with DocxManager(simple_docx) as docx:
                para = docx.get_paragraph_by_index(0)
                runs = docx.get_runs_in_paragraph(para)
                docx.set_run_text(runs[0], "New content")
                docx.save(output_path)

            assert os.path.exists(output_path)

            with DocxManager(output_path) as docx:
                para = docx.get_paragraph_by_index(0)
                text = docx.get_paragraph_text(para)
                assert text == "New content"
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)


class TestDocxManagerCreateRun:
    """Tests for create_run method."""

    @pytest.fixture
    def simple_docx(self):
        """Create a simple DOCX file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            doc.add_paragraph("")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_create_run_basic(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            new_run = docx.create_run("Test text")
            assert new_run is not None

    def test_create_run_with_bold(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            new_run = docx.create_run("Bold text", bold=True)

            _, runs_info = docx.get_paragraph_text_with_runs(
                docx.get_paragraph_by_index(0)
            )
            para = docx.get_paragraph_by_index(0)
            para.append(new_run)

            _, runs_info = docx.get_paragraph_text_with_runs(para)
            assert runs_info[-1]["properties"].get("bold") is True

    def test_create_run_with_size(self, simple_docx):
        with DocxManager(simple_docx) as docx:
            new_run = docx.create_run("Sized text", size=16.0)

            para = docx.get_paragraph_by_index(0)
            para.append(new_run)

            _, runs_info = docx.get_paragraph_text_with_runs(para)
            assert runs_info[-1]["properties"].get("size") == 16.0
