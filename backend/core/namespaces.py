"""
OpenXML namespace constants for DOCX manipulation.
These are used throughout the lxml-based DOCX handling.
"""

# Main namespaces used in DOCX files
NAMESPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "ve": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "o": "urn:schemas-microsoft-com:office:office",
    "v": "urn:schemas-microsoft-com:vml",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "w10": "urn:schemas-microsoft-com:office:word",
    "wne": "http://schemas.microsoft.com/office/word/2006/wordml",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "wpc": "http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordml",
}


# Convenience function to get namespace URI
def ns(prefix: str) -> str:
    """Get namespace URI for a prefix."""
    return NAMESPACES.get(prefix, "")


# XPath namespace map for lxml
NSMAP = {k: v for k, v in NAMESPACES.items()}

# Common element tags with full namespaces
W_P = f"{{{NAMESPACES['w']}}}p"  # Paragraph
W_R = f"{{{NAMESPACES['w']}}}r"  # Run
W_T = f"{{{NAMESPACES['w']}}}t"  # Text
W_PPR = f"{{{NAMESPACES['w']}}}pPr"  # Paragraph properties
W_RPR = f"{{{NAMESPACES['w']}}}rPr"  # Run properties
W_B = f"{{{NAMESPACES['w']}}}b"  # Bold
W_I = f"{{{NAMESPACES['w']}}}i"  # Italic
W_U = f"{{{NAMESPACES['w']}}}u"  # Underline
W_SZ = f"{{{NAMESPACES['w']}}}sz"  # Font size
W_COLOR = f"{{{NAMESPACES['w']}}}color"  # Text color
W_HIGHLIGHT = f"{{{NAMESPACES['w']}}}highlight"  # Highlighting
W_STYLE = f"{{{NAMESPACES['w']}}}pStyle"  # Paragraph style
