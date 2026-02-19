"""
Core module for low-level DOCX manipulation using lxml and zipfile.

This module provides surgical precision for editing DOCX files while
preserving all formatting including styles, complex structures, and metadata.

Usage:
    from backend.core import DocxManager, TextReplacer

    with DocxManager('input.docx') as docx:
        # Get paragraph text
        text = docx.get_paragraph_text(docx.get_paragraphs()[0])

        # Replace text surgically
        TextReplacer.replace_in_paragraph(docx, 0, "old", "new")

        docx.save('output.docx')
"""

from .docx_manager import DocxManager
from .text_replacer import TextReplacer
from .namespaces import NSMAP, NAMESPACES
from .formatting_lxml import (
    FormattingLxml,
    apply_bold_selection,
    apply_italic_selection,
    change_font_size_selection,
)

__all__ = [
    "DocxManager",
    "TextReplacer",
    "FormattingLxml",
    "NSMAP",
    "NAMESPACES",
    "apply_bold_selection",
    "apply_italic_selection",
    "change_font_size_selection",
]
