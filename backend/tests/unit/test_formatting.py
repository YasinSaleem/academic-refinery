"""Unit tests for tools/formatting.py."""

import copy
import pytest

from tools.formatting import apply_bold, apply_italic, change_font_size


class TestApplyBold:
    """Tests for apply_bold function."""

    def test_apply_bold_true(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = apply_bold(state, paragraph_id=0, enable=True)

        for run in result["paragraphs"][0]["runs"]:
            assert run["bold"] is True

    def test_apply_bold_false(self, sample_state):
        state = copy.deepcopy(sample_state)
        state["paragraphs"][0]["runs"][1]["bold"] = True

        result = apply_bold(state, paragraph_id=0, enable=False)

        for run in result["paragraphs"][0]["runs"]:
            assert run["bold"] is False

    def test_apply_bold_returns_same_state_object(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = apply_bold(state, paragraph_id=1, enable=True)

        assert result is state

    def test_apply_bold_preserves_other_paragraphs(self, sample_state):
        state = copy.deepcopy(sample_state)
        original_para2_runs = copy.deepcopy(state["paragraphs"][2]["runs"])

        apply_bold(state, paragraph_id=0, enable=True)

        assert state["paragraphs"][2]["runs"] == original_para2_runs

    def test_apply_bold_middle_paragraph(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = apply_bold(state, paragraph_id=2, enable=True)

        for run in result["paragraphs"][2]["runs"]:
            assert run["bold"] is True

    def test_apply_bold_single_run_paragraph(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = apply_bold(state, paragraph_id=3, enable=True)

        assert len(result["paragraphs"][3]["runs"]) == 1
        assert result["paragraphs"][3]["runs"][0]["bold"] is True


class TestApplyItalic:
    """Tests for apply_italic function."""

    def test_apply_italic_true(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = apply_italic(state, paragraph_id=0, enable=True)

        for run in result["paragraphs"][0]["runs"]:
            assert run["italic"] is True

    def test_apply_italic_false(self, sample_state):
        state = copy.deepcopy(sample_state)
        state["paragraphs"][1]["runs"][3]["italic"] = True

        result = apply_italic(state, paragraph_id=1, enable=False)

        for run in result["paragraphs"][1]["runs"]:
            assert run["italic"] is False

    def test_apply_italic_returns_same_state_object(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = apply_italic(state, paragraph_id=1, enable=True)

        assert result is state

    def test_apply_italic_preserves_bold(self, sample_state):
        state = copy.deepcopy(sample_state)
        state["paragraphs"][0]["runs"][1]["bold"] = True

        result = apply_italic(state, paragraph_id=0, enable=True)

        assert result["paragraphs"][0]["runs"][1]["bold"] is True
        assert result["paragraphs"][0]["runs"][1]["italic"] is True


class TestChangeFontSize:
    """Tests for change_font_size function."""

    def test_change_font_size_basic(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = change_font_size(state, paragraph_id=0, size=14.0)

        for run in result["paragraphs"][0]["runs"]:
            assert run["size"] == 14.0

    def test_change_font_size_float(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = change_font_size(state, paragraph_id=1, size=12.5)

        for run in result["paragraphs"][1]["runs"]:
            assert run["size"] == 12.5

    def test_change_font_size_returns_same_state_object(self, sample_state):
        state = copy.deepcopy(sample_state)
        result = change_font_size(state, paragraph_id=2, size=16.0)

        assert result is state

    def test_change_font_size_preserves_other_paragraphs(self, sample_state):
        state = copy.deepcopy(sample_state)
        original_para1_runs = copy.deepcopy(state["paragraphs"][1]["runs"])

        change_font_size(state, paragraph_id=0, size=18.0)

        assert state["paragraphs"][1]["runs"] == original_para1_runs

    def test_change_font_size_overwrites_existing(self, sample_state):
        state = copy.deepcopy(sample_state)
        state["paragraphs"][0]["runs"][0]["size"] = 10.0

        result = change_font_size(state, paragraph_id=0, size=16.0)

        for run in result["paragraphs"][0]["runs"]:
            assert run["size"] == 16.0

    def test_change_font_size_preserves_bold_and_italic(self, sample_state):
        state = copy.deepcopy(sample_state)
        state["paragraphs"][1]["runs"][1]["bold"] = True
        state["paragraphs"][1]["runs"][3]["italic"] = True

        result = change_font_size(state, paragraph_id=1, size=14.0)

        assert result["paragraphs"][1]["runs"][1]["bold"] is True
        assert result["paragraphs"][1]["runs"][3]["italic"] is True
