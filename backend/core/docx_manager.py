"""
DocxManager - Low-level DOCX manipulation using lxml and zipfile.
This provides surgical precision for editing while preserving all formatting.
"""

import zipfile
import shutil
import os
import tempfile
from typing import List, Optional, Dict, Any, Tuple
from lxml import etree
from .namespaces import NSMAP, W_P, W_R, W_T


class DocxManager:
    """
    Context manager for editing DOCX files using direct XML manipulation.

    Usage:
        with DocxManager('input.docx') as docx:
            paragraphs = docx.get_paragraphs()
            # Edit paragraphs...
            docx.save('output.docx')
    """

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.zip_file: Optional[zipfile.ZipFile] = None
        self.xml_tree: Optional[etree._ElementTree] = None
        self.xml_root: Optional[etree._Element] = None
        self._temp_dir: Optional[str] = None
        self._modified = False

    def __enter__(self):
        """Open the DOCX file and load document.xml."""
        self.zip_file = zipfile.ZipFile(self.file_path, "r")

        # Read document.xml
        try:
            with self.zip_file.open("word/document.xml") as doc_xml:
                self.xml_tree = etree.parse(doc_xml)
                self.xml_root = self.xml_tree.getroot()
        except KeyError:
            raise ValueError(
                f"Invalid DOCX file: {self.file_path} (missing document.xml)"
            )

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Cleanup resources."""
        if self.zip_file:
            self.zip_file.close()
        if self._temp_dir and os.path.exists(self._temp_dir):
            shutil.rmtree(self._temp_dir)

    def get_paragraphs(self) -> List[etree._Element]:
        """Get all paragraph elements from the document."""
        if self.xml_root is None:
            raise RuntimeError("Document not loaded")
        # Find all w:p elements anywhere in the document
        return self.xml_root.findall(".//w:p", NSMAP)

    def get_paragraph_by_index(self, index: int) -> Optional[etree._Element]:
        """Get a paragraph by its index."""
        paragraphs = self.get_paragraphs()
        if 0 <= index < len(paragraphs):
            return paragraphs[index]
        return None

    def get_paragraph_text(self, p_elem: etree._Element) -> str:
        """
        Extract all text content from a paragraph element.
        Concatenates text from all runs including hyperlinks, fields, etc.
        """
        texts = []

        # Get all text elements within this paragraph (including in hyperlinks, fields, etc.)
        for t_elem in p_elem.iter(f"{{{NSMAP['w']}}}t"):
            if t_elem.text:
                texts.append(t_elem.text)

        return "".join(texts)

    def get_run_text(self, r_elem: etree._Element) -> str:
        """Get text content from a run element."""
        texts = []
        for t_elem in r_elem.findall("w:t", NSMAP):
            if t_elem.text:
                texts.append(t_elem.text)
        return "".join(texts)

    def set_run_text(self, r_elem: etree._Element, text: str):
        """Set text content of a run element."""
        t_elem = r_elem.find("w:t", NSMAP)
        if t_elem is None:
            # Create new w:t element if it doesn't exist
            t_elem = etree.SubElement(r_elem, f"{{{NSMAP['w']}}}t")
        t_elem.text = text
        self._modified = True

    def get_runs_in_paragraph(self, p_elem: etree._Element) -> List[etree._Element]:
        """Get all run elements directly within a paragraph."""
        return p_elem.findall("w:r", NSMAP)

    def get_paragraph_text_with_runs(
        self, p_elem: etree._Element
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Get paragraph text and detailed run information.
        Returns: (full_text, list of run dicts with text and properties)
        """
        runs_info = []
        full_text = ""

        for r_elem in self.get_runs_in_paragraph(p_elem):
            run_text = self.get_run_text(r_elem)
            if (
                run_text or len(runs_info) == 0
            ):  # Include empty runs if they're the first
                run_info = {
                    "element": r_elem,
                    "text": run_text,
                    "start": len(full_text),
                    "end": len(full_text) + len(run_text),
                    "properties": self._extract_run_properties(r_elem),
                }
                runs_info.append(run_info)
                full_text += run_text

        return full_text, runs_info

    def _extract_run_properties(self, r_elem: etree._Element) -> Dict[str, Any]:
        """Extract formatting properties from a run element."""
        props = {}
        rPr = r_elem.find("w:rPr", NSMAP)

        if rPr is not None:
            # Bold
            b_elem = rPr.find("w:b", NSMAP)
            props["bold"] = b_elem is not None and (
                b_elem.get(f"{{{NSMAP['w']}}}val") != "0"
            )

            # Italic
            i_elem = rPr.find("w:i", NSMAP)
            props["italic"] = i_elem is not None and (
                i_elem.get(f"{{{NSMAP['w']}}}val") != "0"
            )

            # Underline
            u_elem = rPr.find("w:u", NSMAP)
            props["underline"] = (
                u_elem.get(f"{{{NSMAP['w']}}}val") if u_elem is not None else None
            )

            # Font size (half-points)
            sz_elem = rPr.find("w:sz", NSMAP)
            if sz_elem is not None:
                try:
                    props["size"] = int(sz_elem.get(f"{{{NSMAP['w']}}}val", "0")) / 2
                except (ValueError, TypeError):
                    props["size"] = None

            # Font size for complex scripts
            szCs_elem = rPr.find("w:szCs", NSMAP)
            if szCs_elem is not None and props.get("size") is None:
                try:
                    props["size"] = int(szCs_elem.get(f"{{{NSMAP['w']}}}val", "0")) / 2
                except (ValueError, TypeError):
                    pass

            # Color
            color_elem = rPr.find("w:color", NSMAP)
            props["color"] = (
                color_elem.get(f"{{{NSMAP['w']}}}val")
                if color_elem is not None
                else None
            )

            # Highlight
            highlight_elem = rPr.find("w:highlight", NSMAP)
            props["highlight"] = (
                highlight_elem.get(f"{{{NSMAP['w']}}}val")
                if highlight_elem is not None
                else None
            )

            # Font family
            rFonts_elem = rPr.find("w:rFonts", NSMAP)
            if rFonts_elem is not None:
                props["font"] = rFonts_elem.get(
                    f"{{{NSMAP['w']}}}ascii"
                ) or rFonts_elem.get(f"{{{NSMAP['w']}}}hAnsi")

        return props

    def clone_run(self, r_elem: etree._Element) -> etree._Element:
        """Create a deep copy of a run element."""
        return etree.deepcopycopy(r_elem)

    def create_run(
        self,
        text: str = "",
        bold: bool = False,
        italic: bool = False,
        size: Optional[float] = None,
    ) -> etree._Element:
        """Create a new run element with specified formatting."""
        # Create run element
        r_elem = etree.Element(f"{{{NSMAP['w']}}}r")

        # Add run properties
        rPr = etree.SubElement(r_elem, f"{{{NSMAP['w']}}}rPr")

        if bold:
            etree.SubElement(rPr, f"{{{NSMAP['w']}}}b")

        if italic:
            etree.SubElement(rPr, f"{{{NSMAP['w']}}}i")

        if size is not None:
            sz_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}sz")
            sz_elem.set(f"{{{NSMAP['w']}}}val", str(int(size * 2)))
            szCs_elem = etree.SubElement(rPr, f"{{{NSMAP['w']}}}szCs")
            szCs_elem.set(f"{{{NSMAP['w']}}}val", str(int(size * 2)))

        # Add text
        t_elem = etree.SubElement(r_elem, f"{{{NSMAP['w']}}}t")
        t_elem.text = text

        self._modified = True
        return r_elem

    def save(self, output_path: Optional[str] = None):
        """
        Save the modified document.
        If output_path is None, overwrites the original file.
        """
        if not self._modified:
            # If no modifications, just copy the file
            if output_path and output_path != self.file_path:
                shutil.copy2(self.file_path, output_path)
            return

        output_path = output_path or self.file_path

        # Create temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            # Extract original docx
            with zipfile.ZipFile(self.file_path, "r") as zip_in:
                zip_in.extractall(temp_dir)

            # Write modified document.xml
            doc_xml_path = os.path.join(temp_dir, "word", "document.xml")
            self.xml_tree.write(
                doc_xml_path, xml_declaration=True, encoding="UTF-8", standalone=True
            )

            # Create new docx
            with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zip_out:
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, temp_dir)
                        zip_out.write(file_path, arcname)

        self._modified = False
