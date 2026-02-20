# Roadmap

## Immediate Priorities (Next Sprint)

### Phase 1: Quick Wins (Day 1-2)
- [ ] **Expose underline formatting tool** - Already in `formatting_lxml.py`, just needs TOOLS entry in `llm.py`
- [ ] **Expose text color tool** - Already in `formatting_lxml.py`, just needs TOOLS entry in `llm.py`
- [ ] **Add strikethrough support** - Similar pattern to bold/italic
- [ ] **Add "clear formatting" tool** - Remove all formatting from selection

### Phase 2: Agentic Loop System (Week 1)
- [ ] **Design agentic loop architecture** - Multi-step operation planning
- [ ] **Implement operation planner** - LLM breaks down complex requests into tool calls
- [ ] **Add operation history tracking** - Enable undo/redo at operation level
- [ ] **Tool composition** - Allow combining tools in single request (e.g., "bold and blue")
- [ ] **Context-aware suggestions** - LLM suggests relevant operations based on selection

### Phase 3: Remove python-docx Dependency (Week 1-2)
- [ ] **Migrate parser.py to pure lxml** - More accurate parsing for complex formatting
  - Current: python-docx + Docling → New: lxml + Docling
  - Better detection of: styles, headers, footers, page layout
- [ ] **Migrate exporter.py to lxml** - Preserve exact document structure
  - Current: Creates new document (loses styles/headers/footers)
  - New: In-place edit of original document structure
- [ ] **Remove python-docx from dependencies** - Cleaner architecture
- [ ] **Update heading detection** - Use lxml-based style detection
- [ ] **Consolidate formatting systems** - Single lxml-based approach for all operations

### Phase 4: DOCX-Only Upload Policy (Day 1)
- [x] Reject PDF uploads at API level - Simplifies handling
- [ ] Update error messages and documentation
- [ ] Keep PDF export functionality via LibreOffice

### Code Quality Tasks (Ongoing)
- [ ] **Deduplicate selection handling** - `main.py` lines 1135-1269 have duplicate code
- [ ] **Move utilities to core modules** - `_redistribute_text_over_runs` belongs in `text_replacer.py`
- [ ] **Add paragraph alignment via lxml** - Roadmap item, straightforward implementation
- [ ] **Add font family tool** - Detected in properties but not exposed

---

## Architecture Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Document editing approach | Pure lxml/zipfile | Best formatting preservation, surgical precision |
| Upload format | DOCX only | Simplifies handling, better editing support |
| Export format | DOCX + PDF | DOCX preserves structure, PDF for sharing |
| Agentic operations | Multi-step planning | Users can give high-level instructions |
| Operation tracking | Full history | Enables undo/redo at operation level |

---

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
