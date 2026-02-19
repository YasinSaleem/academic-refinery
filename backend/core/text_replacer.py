"""
TextReplacer - Surgical text replacement in DOCX files while preserving formatting.

This module provides the core functionality to replace text in DOCX documents
while maintaining all formatting including:
- Character formatting (bold, italic, underline, font, size, color, etc.)
- Run structures and boundaries
- Paragraph-level formatting
- Complex elements (hyperlinks, fields, etc.)
"""

from typing import List, Dict, Any, Tuple, Optional
from lxml import etree
from .docx_manager import DocxManager
from .namespaces import NSMAP


class TextReplacer:
    """
    Handles surgical text replacement in DOCX documents.

    This class provides methods to replace text while intelligently preserving
    all formatting. It handles various complex scenarios like text spanning
    multiple runs, mixed formatting, and special elements.
    """

    @staticmethod
    def replace_in_paragraph(
        docx: DocxManager, paragraph_idx: int, old_text: str, new_text: str
    ) -> bool:
        """
        Replace text in a specific paragraph.

        Args:
            docx: DocxManager instance
            paragraph_idx: Index of the paragraph to modify
            old_text: Text to find and replace
            new_text: Replacement text

        Returns:
            True if replacement was successful, False otherwise
        """
        p_elem = docx.get_paragraph_by_index(paragraph_idx)
        if p_elem is None:
            return False

        return TextReplacer._replace_in_paragraph_element(
            docx, p_elem, old_text, new_text
        )

    @staticmethod
    def _replace_in_paragraph_element(
        docx: DocxManager, p_elem: etree._Element, old_text: str, new_text: str
    ) -> bool:
        """
        Internal method to replace text within a paragraph element.
        """
        # Get full text and run information
        full_text, runs_info = docx.get_paragraph_text_with_runs(p_elem)

        # Find the position of old_text
        try:
            start_pos = full_text.index(old_text)
        except ValueError:
            return False  # Text not found

        end_pos = start_pos + len(old_text)

        # Find which runs contain the text to replace
        affected_runs = []
        for run_info in runs_info:
            # Check if this run overlaps with the target text
            if run_info["end"] > start_pos and run_info["start"] < end_pos:
                affected_runs.append(run_info)

        if not affected_runs:
            return False

        # Strategy based on how many runs are affected
        if len(affected_runs) == 1:
            # Simple case: text is entirely within one run
            return TextReplacer._replace_in_single_run(
                docx, affected_runs[0], start_pos, end_pos, new_text
            )
        else:
            # Complex case: text spans multiple runs
            return TextReplacer._replace_across_runs(
                docx, p_elem, affected_runs, start_pos, end_pos, new_text
            )

    @staticmethod
    def _replace_in_single_run(
        docx: DocxManager,
        run_info: Dict[str, Any],
        start_pos: int,
        end_pos: int,
        new_text: str,
    ) -> bool:
        """
        Replace text that's entirely within a single run.
        """
        r_elem = run_info["element"]
        run_text = run_info["text"]
        run_start = run_info["start"]

        # Calculate relative positions within the run
        rel_start = start_pos - run_start
        rel_end = end_pos - run_start

        # Build new text: prefix + new_text + suffix
        new_run_text = run_text[:rel_start] + new_text + run_text[rel_end:]

        # Update the run's text
        docx.set_run_text(r_elem, new_run_text)
        return True

    @staticmethod
    def _replace_across_runs(
        docx: DocxManager,
        p_elem: etree._Element,
        affected_runs: List[Dict[str, Any]],
        start_pos: int,
        end_pos: int,
        new_text: str,
    ) -> bool:
        """
        Replace text that spans multiple runs.
        This is more complex as we need to preserve formatting.
        """
        if not affected_runs:
            return False

        # Strategy: Use the formatting from the first affected run
        # and put all the new text in that run, then remove other affected runs
        first_run = affected_runs[0]
        last_run = affected_runs[-1]

        # Get the text before the replacement in the first run
        first_run_text = first_run["text"]
        rel_start = start_pos - first_run["start"]
        prefix = first_run_text[:rel_start]

        # Get the text after the replacement in the last run
        last_run_text = last_run["text"]
        rel_end = end_pos - last_run["start"]
        suffix = last_run_text[rel_end:]

        # Combine: prefix + new_text + suffix
        combined_text = prefix + new_text + suffix

        # Update the first run with the combined text
        docx.set_run_text(first_run["element"], combined_text)

        # Remove all other affected runs except the first
        for run_info in affected_runs[1:]:
            run_elem = run_info["element"]
            if run_elem.getparent() is not None:
                run_elem.getparent().remove(run_elem)

        return True

    @staticmethod
    def replace_entire_paragraph(
        docx: DocxManager,
        paragraph_idx: int,
        new_text: str,
        preserve_formatting: bool = True,
    ) -> bool:
        """
        Replace all text in a paragraph while optionally preserving formatting.

        Args:
            docx: DocxManager instance
            paragraph_idx: Index of the paragraph
            new_text: New text content
            preserve_formatting: If True, try to preserve run formatting

        Returns:
            True if successful
        """
        p_elem = docx.get_paragraph_by_index(paragraph_idx)
        if p_elem is None:
            return False

        if preserve_formatting:
            return TextReplacer._replace_preserving_formatting(docx, p_elem, new_text)
        else:
            return TextReplacer._replace_clean(docx, p_elem, new_text)

    @staticmethod
    def _replace_preserving_formatting(
        docx: DocxManager, p_elem: etree._Element, new_text: str
    ) -> bool:
        """
        Replace paragraph text while trying to preserve formatting.
        Strategy: Keep the first run, update its text, remove other runs.
        """
        runs = docx.get_runs_in_paragraph(p_elem)

        if not runs:
            # No runs exist, create one
            new_run = docx.create_run(new_text)
            p_elem.append(new_run)
            return True

        # Keep the first run and update its text
        first_run = runs[0]
        docx.set_run_text(first_run, new_text)

        # Remove all other runs
        for run in runs[1:]:
            if run.getparent() is not None:
                run.getparent().remove(run)

        return True

    @staticmethod
    def _replace_clean(
        docx: DocxManager, p_elem: etree._Element, new_text: str
    ) -> bool:
        """
        Replace paragraph text with a clean run (no special formatting).
        """
        # Remove all existing runs
        for run in list(docx.get_runs_in_paragraph(p_elem)):
            if run.getparent() is not None:
                run.getparent().remove(run)

        # Create new run with the text
        new_run = docx.create_run(new_text)
        p_elem.append(new_run)

        return True

    @staticmethod
    def smart_replace(
        docx: DocxManager,
        paragraph_idx: int,
        old_text: str,
        new_text: str,
        strategy: str = "preserve",
    ) -> bool:
        """
        Smart replacement with multiple strategies.

        Args:
            docx: DocxManager instance
            paragraph_idx: Paragraph index
            old_text: Text to find
            new_text: Text to replace with
            strategy: One of:
                - 'preserve': Preserve formatting of first affected run
                - 'clean': Remove all formatting
                - 'distribute': Distribute new text across runs proportionally

        Returns:
            True if successful
        """
        if strategy == "preserve":
            return TextReplacer.replace_in_paragraph(
                docx, paragraph_idx, old_text, new_text
            )
        elif strategy == "clean":
            p_elem = docx.get_paragraph_by_index(paragraph_idx)
            if p_elem is None:
                return False
            return TextReplacer._replace_clean(docx, p_elem, new_text)
        elif strategy == "distribute":
            # Advanced: distribute new text proportionally across runs
            # This is complex and may be implemented later
            return TextReplacer.replace_in_paragraph(
                docx, paragraph_idx, old_text, new_text
            )
        else:
            raise ValueError(f"Unknown strategy: {strategy}")
