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
- **NEW**: Dual-View Document System - "Edit View" (HTML-based with text selection) and "Preview" (PDF-based exact rendering via LibreOffice)
- **NEW**: Backend PDF generation service using LibreOffice headless conversion
- **NEW**: `/preview/generate` and `/preview/{doc_id}` endpoints for PDF preview management
- **NEW**: ViewToggle and PDFPreview React components for seamless view switching
- **NEW**: Automatic cleanup of temporary preview PDFs (2-hour expiry, periodic cleanup)
- **NEW**: Comprehensive README with Docker and local development setup instructions
- **NEW**: Docker Compose configuration for full stack deployment
- **NEW**: TypeScript type definitions (@types/react, @types/react-dom) installed
- **FIXED**: All TypeScript compilation errors and implicit 'any' type issues
