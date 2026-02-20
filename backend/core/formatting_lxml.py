"""
FormattingLxml - Apply formatting to selected text ranges using lxml.
Preserves all existing formatting while adding new formatting to specific text ranges.
"""

import copy
from typing import List, Dict, Any, Optional, Tuple
from lxml import etree
from .docx_manager import DocxManager
from .namespaces import NSMAP


class FormattingLxml:
    """
    Handles applying formatting (bold, italic, etc.) to specific text ranges
    while preserving all existing document formatting.
    """

    @staticmethod
    def apply_format_to_selection(
        docx: DocxManager,
        paragraph_idx: int,
        selection_start: int,
        selection_end: int,
        formatting: Dict[str, Any],
    ) -> bool:
        """
        Apply formatting to a specific text range within a paragraph.

        Args:
            docx: DocxManager instance
            paragraph_idx: Index of the paragraph
            selection_start: Start character offset (0-based)
            selection_end: End character offset (exclusive)
            formatting: Dict with formatting options (bold, italic, etc.)

        Returns:
            True if successful
        """
        p_elem = docx.get_paragraph_by_index(paragraph_idx)
        if p_elem is None:
            return False

        # Get full text and run information
        full_text, runs_info = docx.get_paragraph_text_with_runs(p_elem)

        # Validate selection range
        if (
            selection_start < 0
            or selection_end > len(full_text)
            or selection_start >= selection_end
        ):
            return False

        # Find which runs contain the selection
        affected_runs = []
        for run_info in runs_info:
            # Check if this run overlaps with the selection
            if run_info["end"] > selection_start and run_info["start"] < selection_end:
                affected_runs.append(run_info)

        if not affected_runs:
            return False

        # Apply formatting to the affected range
        return FormattingLxml._apply_format_to_runs(
            docx, p_elem, affected_runs, selection_start, selection_end, formatting
        )

    @staticmethod
    def _apply_format_to_runs(
        docx: DocxManager,
        p_elem: etree._Element,
        affected_runs: List[Dict[str, Any]],
        selection_start: int,
        selection_end: int,
        formatting: Dict[str, Any],
    ) -> bool:
        """
        Apply formatting to runs within the selection range.
        This may involve splitting runs at selection boundaries.
        """
        if not affected_runs:
            return False

        # Track all runs in the paragraph to maintain order
        all_runs = docx.get_runs_in_paragraph(p_elem)

        # Find the indices of affected runs in the original list
        affected_indices = []
        for i, run in enumerate(all_runs):
            for affected in affected_runs:
                if run is affected["element"]:
                    affected_indices.append(i)
                    break

        if not affected_indices:
            return False

        # Process from last to first to avoid index shifting
        new_runs = []
        first_affected_idx = affected_indices[0]
        last_affected_idx = affected_indices[-1]

        # Handle single run case
        if len(affected_runs) == 1:
            run_info = affected_runs[0]
            return FormattingLxml._split_and_format_run(
                docx, p_elem, run_info, selection_start, selection_end, formatting
            )

        # Handle multi-run case
        # We'll reconstruct the paragraph with properly formatted runs
        return FormattingLxml._reformat_multi_runs(
            docx, p_elem, affected_runs, selection_start, selection_end, formatting
        )

    @staticmethod
    def _split_and_format_run(
        docx: DocxManager,
        p_elem: etree._Element,
        run_info: Dict[str, Any],
        selection_start: int,
        selection_end: int,
        formatting: Dict[str, Any],
    ) -> bool:
        """
        Split a single run at selection boundaries and apply formatting.
        """
        r_elem = run_info["element"]
        run_text = run_info["text"]
        run_start = run_info["start"]
        run_end = run_info["end"]

        # Calculate relative positions
        rel_start = selection_start - run_start
        rel_end = selection_end - run_start

        # Get text segments
        prefix = run_text[:rel_start] if rel_start > 0 else ""
        middle = run_text[rel_start:rel_end]
        suffix = run_text[rel_end:] if rel_end < len(run_text) else ""

        # Get parent for inserting new runs
        parent = r_elem.getparent()
        if parent is None:
            return False

        # Get the index of current run
        run_index = list(parent).index(r_elem)

        # Remove original run
        parent.remove(r_elem)

        # Insert runs in reverse order (since we're inserting at same position)
        runs_to_insert = []

        # Suffix (unformatted)
        if suffix:
            suffix_run = FormattingLxml._clone_run_with_text(r_elem, suffix)
            runs_to_insert.append(suffix_run)

        # Middle (formatted)
        if middle:
            middle_run = FormattingLxml._clone_run_with_text(r_elem, middle)
            FormattingLxml._apply_formatting_to_run(middle_run, formatting)
            runs_to_insert.append(middle_run)

        # Prefix (unformatted)
        if prefix:
            prefix_run = FormattingLxml._clone_run_with_text(r_elem, prefix)
            runs_to_insert.append(prefix_run)

        # Insert all runs at the original position
        for run in runs_to_insert:
            parent.insert(run_index, run)

        docx._modified = True
        return True

    @staticmethod
    def _reformat_multi_runs(
        docx: DocxManager,
        p_elem: etree._Element,
        affected_runs: List[Dict[str, Any]],
        selection_start: int,
        selection_end: int,
        formatting: Dict[str, Any],
    ) -> bool:
        """
        Handle formatting across multiple runs.
        This is complex because we need to handle partial selections in first/last runs.
        """
        if not affected_runs:
            return False

        parent = None
        insert_index = None

        # Collect all new runs to insert
        new_runs = []

        for i, run_info in enumerate(affected_runs):
            r_elem = run_info["element"]
            run_text = run_info["text"]
            run_start = run_info["start"]
            run_end = run_info["end"]

            # Get parent on first iteration
            if parent is None:
                parent = r_elem.getparent()
                if parent is None:
                    return False
                insert_index = list(parent).index(r_elem)

            # Determine what part of this run is in the selection
            select_start_in_run = max(selection_start, run_start)
            select_end_in_run = min(selection_end, run_end)

            if select_start_in_run >= select_end_in_run:
                continue

            # Calculate relative positions
            rel_start = select_start_in_run - run_start
            rel_end = select_end_in_run - run_start

            # For first run: keep prefix, format middle
            if i == 0:
                prefix = run_text[:rel_start] if rel_start > 0 else ""
                middle = run_text[rel_start:]

                if prefix:
                    prefix_run = FormattingLxml._clone_run_with_text(r_elem, prefix)
                    new_runs.append(prefix_run)
                if middle:
                    middle_run = FormattingLxml._clone_run_with_text(r_elem, middle)
                    FormattingLxml._apply_formatting_to_run(middle_run, formatting)
                    new_runs.append(middle_run)

            # For last run: format middle, keep suffix
            elif i == len(affected_runs) - 1:
                middle = run_text[:rel_end]
                suffix = run_text[rel_end:] if rel_end < len(run_text) else ""

                if middle:
                    middle_run = FormattingLxml._clone_run_with_text(r_elem, middle)
                    FormattingLxml._apply_formatting_to_run(middle_run, formatting)
                    new_runs.append(middle_run)
                if suffix:
                    suffix_run = FormattingLxml._clone_run_with_text(r_elem, suffix)
                    new_runs.append(suffix_run)

            # For middle runs: format entire run
            else:
                formatted_run = FormattingLxml._clone_run_with_text(r_elem, run_text)
                FormattingLxml._apply_formatting_to_run(formatted_run, formatting)
                new_runs.append(formatted_run)

            # Remove original run
            if r_elem.getparent() is not None:
                r_elem.getparent().remove(r_elem)

        # Insert all new runs at the original position (in reverse order)
        for run in reversed(new_runs):
            parent.insert(insert_index, run)

        docx._modified = True
        return True

    @staticmethod
    def _clone_run_with_text(r_elem: etree._Element, text: str) -> etree._Element:
        """Create a deep copy of a run element with new text."""
        new_run = copy.deepcopy(r_elem)

        # Update text content
        for t_elem in new_run.findall("w:t", NSMAP):
            if t_elem.text:
                t_elem.text = text
                text = ""  # Only set first text element
            else:
                t_elem.text = text
                text = ""

        return new_run

    @staticmethod
    def _apply_formatting_to_run(r_elem: etree._Element, formatting: Dict[str, Any]):
        """Apply formatting properties to a run element."""
        # Get or create run properties
        rPr = r_elem.find("w:rPr", NSMAP)
        if rPr is None:
            rPr = etree.SubElement(r_elem, f"{{{NSMAP['w']}}}rPr")

        # Apply bold
        if "bold" in formatting:
            b_elem = rPr.find("w:b", NSMAP)
            if formatting["bold"]:
                if b_elem is None:
                    b_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}b")
                # Remove val="0" if present
                if f"{{{NSMAP['w']}}}val" in b_elem.attrib:
                    del b_elem.attrib[f"{{{NSMAP['w']}}}val"]
            else:
                if b_elem is not None:
                    rPr.remove(b_elem)

        # Apply italic
        if "italic" in formatting:
            i_elem = rPr.find("w:i", NSMAP)
            if formatting["italic"]:
                if i_elem is None:
                    i_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}i")
                if f"{{{NSMAP['w']}}}val" in i_elem.attrib:
                    del i_elem.attrib[f"{{{NSMAP['w']}}}val"]
            else:
                if i_elem is not None:
                    rPr.remove(i_elem)

        # Apply underline
        if "underline" in formatting:
            u_elem = rPr.find("w:u", NSMAP)
            if formatting["underline"]:
                if u_elem is None:
                    u_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}u")
                u_elem.set(f"{{{NSMAP['w']}}}val", "single")
            else:
                if u_elem is not None:
                    rPr.remove(u_elem)

        # Apply font size
        if "size" in formatting and formatting["size"] is not None:
            size_val = str(int(float(formatting["size"]) * 2))  # Half-points

            # Update w:sz
            sz_elem = rPr.find("w:sz", NSMAP)
            if sz_elem is None:
                sz_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}sz")
            sz_elem.set(f"{{{NSMAP['w']}}}val", size_val)

            # Update w:szCs for complex scripts
            szCs_elem = rPr.find("w:szCs", NSMAP)
            if szCs_elem is None:
                szCs_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}szCs")
            szCs_elem.set(f"{{{NSMAP['w']}}}val", size_val)

        # Apply color
        if "color" in formatting and formatting["color"]:
            color_elem = rPr.find("w:color", NSMAP)
            if color_elem is None:
                color_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}color")
            color_elem.set(f"{{{NSMAP['w']}}}val", formatting["color"])


def apply_bold_selection(
    docx_path: str,
    paragraph_idx: int,
    selection_start: int,
    selection_end: int,
    enable: bool = True,
) -> bool:
    """
    Apply or remove bold formatting to a selected text range.

    Args:
        docx_path: Path to the DOCX file
        paragraph_idx: Paragraph index (0-based)
        selection_start: Start character offset (0-based)
        selection_end: End character offset (exclusive)
        enable: True to apply bold, False to remove

    Returns:
        True if successful
    """
    from .docx_manager import DocxManager

    with DocxManager(docx_path) as docx:
        result = FormattingLxml.apply_format_to_selection(
            docx,
            paragraph_idx,
            selection_start,
            selection_end,
            {"bold": enable},
        )
        if result:
            docx.save()
        return result


def apply_italic_selection(
    docx_path: str,
    paragraph_idx: int,
    selection_start: int,
    selection_end: int,
    enable: bool = True,
) -> bool:
    """
    Apply or remove italic formatting to a selected text range.
    """
    from .docx_manager import DocxManager

    with DocxManager(docx_path) as docx:
        result = FormattingLxml.apply_format_to_selection(
            docx,
            paragraph_idx,
            selection_start,
            selection_end,
            {"italic": enable},
        )
        if result:
            docx.save()
        return result


def change_font_size_selection(
    docx_path: str,
    paragraph_idx: int,
    selection_start: int,
    selection_end: int,
    size: float,
) -> bool:
    """
    Change font size for a selected text range.
    """
    from .docx_manager import DocxManager

    with DocxManager(docx_path) as docx:
        result = FormattingLxml.apply_format_to_selection(
            docx,
            paragraph_idx,
            selection_start,
            selection_end,
            {"size": size},
        )
        if result:
            docx.save()
        return result
