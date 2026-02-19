#!/usr/bin/env python3
"""
Test script for selection-based editing functionality.
Tests that selected text is properly detected and replaced.
"""

import re
from typing import Any, Dict, Optional


def extract_selection_context(message: str) -> Optional[Dict[str, str]]:
    """
    Extract selection context from message format: [Context: "selected text"]
    Returns dict with 'text' key containing the selected text, or None if no context found.
    """
    match = re.search(r'\[Context:\s*"([^"]*)"\]', message)
    if match:
        return {"text": match.group(1)}
    return None


def _find_selection_in_document(
    state: Dict[str, Any], selected_text: str
) -> Optional[Dict[str, Any]]:
    """
    Find the location of selected text in the document.
    Returns dict with paragraph_id, start_offset, end_offset, and full_paragraph_text.
    """
    if not selected_text:
        return None

    paragraphs = state.get("paragraphs", [])
    for para in paragraphs:
        para_text = para.get("text", "")
        if selected_text in para_text:
            para_id = para.get("id", 0)
            start_idx = para_text.index(selected_text)
            end_idx = start_idx + len(selected_text)
            return {
                "paragraph_id": para_id,
                "start_offset": start_idx,
                "end_offset": end_idx,
                "selected_text": selected_text,
                "paragraph_text": para_text,
            }
    return None


def test_extract_selection_context():
    """Test extracting selection context from message."""
    print("Testing extract_selection_context...")

    # Test with context
    msg1 = '[Context: "This is selected text"]\n\nRewrite this to be more formal'
    result1 = extract_selection_context(msg1)
    assert result1 is not None, "Should extract context"
    assert result1["text"] == "This is selected text", (
        f"Expected 'This is selected text', got '{result1['text']}'"
    )
    print(f"  ✓ Extracted: '{result1['text']}'")

    # Test without context
    msg2 = "Rewrite this to be more formal"
    result2 = extract_selection_context(msg2)
    assert result2 is None, "Should return None when no context"
    print("  ✓ Correctly returns None when no context")

    # Test with empty context
    msg3 = '[Context: ""]\n\nRewrite this'
    result3 = extract_selection_context(msg3)
    assert result3 is not None, "Should extract even empty context"
    assert result3["text"] == "", "Empty context should have empty text"
    print("  ✓ Handles empty context")

    print("  ✓ All extract_selection_context tests passed\n")


def test_find_selection_in_document():
    """Test finding selected text location in document."""
    print("Testing _find_selection_in_document...")

    # Mock document state
    state = {
        "source": "docx",
        "paragraphs": [
            {"id": 0, "text": "This is the first paragraph with some text."},
            {"id": 1, "text": "This is the second paragraph with selected content."},
            {"id": 2, "text": "This is the third paragraph."},
        ],
    }

    # Test finding text in second paragraph
    result1 = _find_selection_in_document(state, "selected content")
    assert result1 is not None, "Should find the text"
    assert result1["paragraph_id"] == 1, (
        f"Expected paragraph 1, got {result1['paragraph_id']}"
    )
    assert "selected content" in result1["paragraph_text"], (
        "Should contain the selected text"
    )
    print(
        f"  ✓ Found 'selected content' in paragraph {result1['paragraph_id']} at offset {result1['start_offset']}-{result1['end_offset']}"
    )

    # Test finding text in first paragraph
    result2 = _find_selection_in_document(state, "first paragraph")
    assert result2 is not None, "Should find text in first paragraph"
    assert result2["paragraph_id"] == 0, (
        f"Expected paragraph 0, got {result2['paragraph_id']}"
    )
    print(f"  ✓ Found 'first paragraph' in paragraph {result2['paragraph_id']}")

    # Test text not found
    result3 = _find_selection_in_document(state, "nonexistent text")
    assert result3 is None, "Should return None for text not found"
    print("  ✓ Correctly returns None for text not in document")

    # Test empty selection
    result4 = _find_selection_in_document(state, "")
    assert result4 is None, "Should return None for empty selection"
    print("  ✓ Correctly handles empty selection")

    print("  ✓ All _find_selection_in_document tests passed\n")


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("Testing Selection-Based Editing")
    print("=" * 60)
    print()

    try:
        test_extract_selection_context()
        test_find_selection_in_document()

        print("=" * 60)
        print("All tests passed! ✓")
        print("=" * 60)
        return True
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        import traceback

        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
