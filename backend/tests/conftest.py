"""
Shared pytest fixtures for academic-refinery tests.
"""

import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Generator

import pytest
from docx import Document
from docx.shared import Pt


@pytest.fixture
def sample_docx_path() -> Generator[str, None, None]:
    """Create a sample DOCX file with various formatting for testing."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
        doc = Document()

        title = doc.add_paragraph()
        run1 = title.add_run("Title: ")
        run2 = title.add_run("Sample Document")
        run2.bold = True
        run3 = title.add_run(" for Testing")

        para1 = doc.add_paragraph()
        run_a = para1.add_run("This is the ")
        run_b = para1.add_run("first paragraph")
        run_b.bold = True
        run_c = para1.add_run(" with some ")
        run_d = para1.add_run("italic text")
        run_d.italic = True
        run_e = para1.add_run(".")

        para2 = doc.add_paragraph()
        run_f = para2.add_run("Second paragraph with ")
        run_g = para2.add_run("mixed")
        run_g.bold = True
        run_g.italic = True
        run_h = para2.add_run(" formatting.")

        doc.add_paragraph("Third paragraph without special formatting.")

        heading = doc.add_paragraph("Introduction")
        heading.style = doc.styles["Heading 1"]

        doc.add_paragraph("This is the introduction content.")

        doc.save(tmp.name)
        yield tmp.name
        os.unlink(tmp.name)


@pytest.fixture
def sample_state() -> Dict[str, Any]:
    """Create a sample document state for testing."""
    return {
        "source": "docx",
        "paragraphs": [
            {
                "id": 0,
                "text": "Title: Sample Document for Testing",
                "style": "Normal",
                "is_heading": False,
                "runs": [
                    {
                        "id": 0,
                        "text": "Title: ",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                    {
                        "id": 1,
                        "text": "Sample Document",
                        "bold": True,
                        "italic": False,
                        "size": None,
                    },
                    {
                        "id": 2,
                        "text": " for Testing",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                ],
            },
            {
                "id": 1,
                "text": "This is the first paragraph with some italic text.",
                "style": "Normal",
                "is_heading": False,
                "runs": [
                    {
                        "id": 0,
                        "text": "This is the ",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                    {
                        "id": 1,
                        "text": "first paragraph",
                        "bold": True,
                        "italic": False,
                        "size": None,
                    },
                    {
                        "id": 2,
                        "text": " with some ",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                    {
                        "id": 3,
                        "text": "italic text",
                        "bold": False,
                        "italic": True,
                        "size": None,
                    },
                    {
                        "id": 4,
                        "text": ".",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                ],
            },
            {
                "id": 2,
                "text": "Second paragraph with mixed formatting.",
                "style": "Normal",
                "is_heading": False,
                "runs": [
                    {
                        "id": 0,
                        "text": "Second paragraph with ",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                    {
                        "id": 1,
                        "text": "mixed",
                        "bold": True,
                        "italic": True,
                        "size": None,
                    },
                    {
                        "id": 2,
                        "text": " formatting.",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                ],
            },
            {
                "id": 3,
                "text": "Third paragraph without special formatting.",
                "style": "Normal",
                "is_heading": False,
                "runs": [
                    {
                        "id": 0,
                        "text": "Third paragraph without special formatting.",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                ],
            },
            {
                "id": 4,
                "text": "Introduction",
                "style": "Heading 1",
                "is_heading": True,
                "heading_level": 1,
                "heading_source": "style",
                "runs": [
                    {
                        "id": 0,
                        "text": "Introduction",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                ],
            },
            {
                "id": 5,
                "text": "This is the introduction content.",
                "style": "Normal",
                "is_heading": False,
                "runs": [
                    {
                        "id": 0,
                        "text": "This is the introduction content.",
                        "bold": False,
                        "italic": False,
                        "size": None,
                    },
                ],
            },
        ],
        "docling_markdown": None,
        "docling": None,
        "docling_headings": [],
    }


@pytest.fixture
def sample_pdf_path() -> Generator[str, None, None]:
    """Create a minimal PDF file for testing (if reportlab is available)."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            c = canvas.Canvas(tmp.name, pagesize=letter)
            c.drawString(100, 750, "Sample PDF for Testing")
            c.drawString(100, 730, "This is test content.")
            c.save()
            yield tmp.name
            os.unlink(tmp.name)
    except ImportError:
        pytest.skip("reportlab not installed")


@pytest.fixture
def temp_output_dir() -> Generator[str, None, None]:
    """Create a temporary directory for output files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def mock_env_with_llm(monkeypatch) -> None:
    """Set mock environment variables for LLM configuration."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-api-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "test-model")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://test.example.com/v1")


@pytest.fixture
def mock_env_without_llm(monkeypatch) -> None:
    """Clear LLM environment variables."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
