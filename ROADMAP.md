# Roadmap

## Must-Have Features

### Formatting Tools
- [x] Selection-based formatting (bold/italic on selected text with lxml preservation) - **COMPLETED**
- [ ] Underline formatting
- [ ] Text color changes
- [ ] Paragraph alignment (left/center/right/justify)
- [ ] Line spacing adjustments
- [ ] Font family changes
- [ ] Remove formatting (clear all styles)

### Dual-View Document System (COMPLETED)
- [x] Backend PDF generation service with LibreOffice integration
- [x] `/preview/generate` endpoint for on-demand PDF conversion
- [x] Temporary PDF storage with automatic cleanup
- [x] Frontend ViewToggle component (Edit View ↔ Preview)
- [x] PDFPreview component with iframe rendering
- [x] Integration with existing App.tsx state management
- [x] Docker configuration with LibreOffice
- [x] Loading states and error handling for PDF generation
- [x] TypeScript type definitions installed and errors fixed
- [ ] **FUTURE**: PDF text selection for AI context (requires react-pdf)

### Document Operations
- [ ] Save session state (localStorage)
- [ ] Load recent documents
- [ ] Export to PDF
- [ ] Search/find text in document

### UI/UX Improvements
- [ ] Keyboard shortcuts (Ctrl+Z/Y for undo/redo)
- [ ] Inline formatting toolbar on text selection
- [ ] Document statistics (word count, paragraph count)
- [ ] Loading skeleton for preview panel
- [ ] Toast notifications for actions

### Text Operations
- [ ] Find and replace
- [ ] Batch operations on multiple paragraphs
- [ ] Copy/paste formatting

---

## Nice-to-Have Features

- [ ] Table editing support
- [ ] Header/footer editing
- [ ] Document templates
- [ ] Cloud storage integration
- [ ] Collaborative editing
- [ ] Comments/annotations
- [ ] Track changes mode
- [ ] Dark mode toggle
- [ ] Print preview
- [ ] Mobile app version

---

Last updated: 2026-02-19
