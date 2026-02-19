# Development Log

## 2026-02-19

- Document upload and parsing (.docx, .pdf)
- AI chat interface with natural language editing
- Selection-based text editing with diff preview
- Hybrid DOCX editing (lxml + zipfile for formatting preservation)
- Real-time document preview with formatting
- Undo/redo history stack
- Export to .docx with preserved formatting
- Heading detection with confidence scoring
- Drag & drop file upload
- Collapsible chat context panel
- **NEW**: Selection-based formatting - users can select text and say "make this bold/italic" and the LLM returns structured JSON tool calls with selection offsets, applied via lxml to preserve formatting
