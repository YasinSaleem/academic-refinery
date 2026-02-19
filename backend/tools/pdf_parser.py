from docling.document_converter import DocumentConverter


_converter = DocumentConverter()


def parse_pdf(file_path: str):
    """Parse a PDF using Docling and return structured output."""
    result = _converter.convert(file_path)
    doc = result.document
    return {
        "source": "pdf",
        "docling": doc.export_to_dict(),
        "markdown": doc.export_to_markdown(),
    }
