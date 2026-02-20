"""Unit tests for llm.py."""

import pytest

from llm import (
    extract_selection_context,
    llm_configured,
    _build_context,
)


class TestExtractSelectionContext:
    """Tests for extract_selection_context function."""

    def test_single_paragraph_selection(self):
        message = '[Context: "selected text"]\n\nPlease rewrite this'
        result = extract_selection_context(message)

        assert result is not None
        assert result.get("text") == "selected text"
        assert result.get("is_multi") is False

    def test_single_paragraph_with_special_chars(self):
        message = '[Context: "text with (parentheses) and numbers 123"]'
        result = extract_selection_context(message)

        assert result is not None
        assert "parentheses" in result.get("text", "")
        assert "123" in result.get("text", "")

    def test_multi_paragraph_selection(self):
        message = """[Context:
[PARAGRAPH_0]: "text from paragraph 0"
[PARAGRAPH_1]: "text from paragraph 1"
]"""
        result = extract_selection_context(message)

        assert result is not None
        assert result.get("is_multi") is True
        segments = result.get("segments", [])
        assert len(segments) == 2
        assert segments[0]["text"] == "text from paragraph 0"
        assert segments[0]["index"] == 0
        assert segments[1]["text"] == "text from paragraph 1"
        assert segments[1]["index"] == 1

    def test_no_context_returns_none(self):
        message = "Please rewrite this paragraph"
        result = extract_selection_context(message)

        assert result is None

    def test_empty_context(self):
        message = '[Context: ""]'
        result = extract_selection_context(message)

        assert result is not None
        assert result.get("text") == ""

    def test_context_with_newlines_in_text(self):
        message = '[Context: "line one\nline two"]'
        result = extract_selection_context(message)

        assert result is not None
        assert "\n" in result.get("text", "")


class TestLlmConfigured:
    """Tests for llm_configured function."""

    def test_configured_with_env(self, mock_env_with_llm):
        result = llm_configured()

        assert result["configured"] is True
        assert result["model"] == "test-model"
        assert result["base_url"] == "https://test.example.com/v1"

    def test_not_configured_without_api_key(self, mock_env_without_llm):
        result = llm_configured()

        assert result["configured"] is False
        assert result["model"] is None

    def test_not_configured_with_empty_key(self, monkeypatch):
        monkeypatch.setenv("OPENROUTER_API_KEY", "")
        monkeypatch.setenv("OPENROUTER_MODEL", "test-model")

        result = llm_configured()

        assert result["configured"] is False


class TestBuildContext:
    """Tests for _build_context function."""

    def test_build_context_docx(self, sample_state):
        context = _build_context(sample_state)

        assert isinstance(context, str)
        assert "[0]" in context
        assert "Title: Sample Document" in context

    def test_build_context_truncates_long_documents(self, sample_state):
        for i in range(300):
            sample_state["paragraphs"].append(
                {
                    "id": len(sample_state["paragraphs"]),
                    "text": f"Paragraph {i} content",
                    "runs": [],
                }
            )

        context = _build_context(sample_state)

        lines = context.split("\n")
        assert len(lines) <= 200

    def test_build_context_skips_empty_paragraphs(self, sample_state):
        sample_state["paragraphs"].append(
            {
                "id": 100,
                "text": "",
                "runs": [],
            }
        )

        context = _build_context(sample_state)

        assert "[100]" not in context

    def test_build_context_pdf_source(self):
        state = {
            "source": "pdf",
            "markdown": "# Heading\n\nContent here",
        }

        context = _build_context(state)

        assert "Heading" in context
        assert "Content" in context

    def test_build_context_unknown_source(self):
        state = {"source": "unknown"}

        context = _build_context(state)

        assert context == ""

    def test_build_context_includes_paragraph_ids(self, sample_state):
        context = _build_context(sample_state)

        for para in sample_state["paragraphs"][:5]:
            if para.get("text", "").strip():
                assert f"[{para['id']}]" in context
