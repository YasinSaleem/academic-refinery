"""Backend formatting tools package"""

try:
    from backend.tools.formatting import apply_bold, apply_italic, change_font_size
    from backend.tools.pdf_parser import parse_pdf
except Exception:
    from tools.formatting import apply_bold, apply_italic, change_font_size
    from tools.pdf_parser import parse_pdf

TOOL_REGISTRY = {
    "apply_bold": apply_bold,
    "apply_italic": apply_italic,
    "change_font_size": change_font_size,
}

__all__ = [
    "TOOL_REGISTRY",
    "apply_bold",
    "apply_italic",
    "change_font_size",
    "parse_pdf",
]
