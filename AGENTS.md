# AI Agent Guide

This document provides context for AI assistants working on the academic-refinery codebase.

## Project Overview

Academic Refinery is an AI-powered document editor with a dual-view system:
- **Edit View**: HTML-based preview with text selection and AI interactions
- **Preview View**: PDF-based exact rendering via LibreOffice

## Architecture

### Backend (Python/FastAPI)

| Directory | Purpose |
|-----------|---------|
| `backend/main.py` | FastAPI app, API endpoints, chat logic |
| `backend/llm.py` | OpenRouter LLM integration, tool definitions |
| `backend/core/` | Low-level DOCX manipulation using lxml/zipfile |
| `backend/tools/` | Document parsing and formatting utilities |
| `backend/routers/` | API route modules (preview generation) |
| `backend/services/` | Business logic (PDF generation) |

### Key Files

| File | Purpose |
|------|---------|
| `backend/core/docx_manager.py` | Context manager for DOCX editing via lxml |
| `backend/core/text_replacer.py` | Surgical text replacement preserving formatting |
| `backend/core/formatting_lxml.py` | Selection-based formatting (bold, italic, size, color, underline) |
| `backend/tools/parser.py` | Document parsing (currently python-docx + Docling) |
| `backend/tools/exporter.py` | Document export (currently creates new doc) |

### Frontend (React/TypeScript)

- `frontend/src/App.tsx` - Main application with dual-view logic
- `frontend/src/components/` - React components

## Current Architecture Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Document editing | lxml/zipfile | Best formatting preservation, surgical precision |
| Upload format | DOCX only | Simplifies handling, better editing support |
| Export format | DOCX + PDF | DOCX preserves structure, PDF for sharing |
| Agentic operations | Planned | Multi-step operation planning |

## Immediate Priorities

See `ROADMAP.md` for full details. Key tasks:

### Phase 1: Quick Wins
- Expose underline and text color tools (already in `formatting_lxml.py`)
- Add strikethrough support
- Add "clear formatting" tool

### Phase 2: Agentic Loop
- Design multi-step operation planning
- Implement operation history for undo/redo
- Tool composition for combined operations

### Phase 3: Remove python-docx
- Migrate parser.py to pure lxml
- Migrate exporter.py to lxml (preserve exact structure)
- Consolidate formatting systems

## Code Conventions

### Python
- Use `copy.deepcopy()` for lxml element cloning (NOT `etree.deepcopycopy`)
- Selection formatting uses `formatting_lxml.py` functions
- State-based formatting uses `tools/formatting.py` functions
- Tests go in `backend/tests/` with appropriate subdirectory

### Testing
```bash
cd backend
uv run pytest                    # All tests
uv run pytest tests/unit/        # Unit tests only
uv run pytest tests/integration/ # Integration tests only
uv run pytest tests/e2e/         # E2E tests only
```

### Import Patterns
The codebase handles both package and direct imports:
```python
try:
    from backend.core import DocxManager
except ImportError:
    from core import DocxManager
```

## Known Issues

1. **Duplicate selection handling** in `main.py` (lines 1135-1269)
2. **`_redistribute_text_over_runs`** should be in `text_replacer.py`
3. **Export creates new document** - loses headers/footers/page layout (needs lxml migration)
4. **Parser uses python-docx** - less accurate for complex formatting (needs lxml migration)

## LLM Tool System

Tools are defined in `backend/llm.py`:
- `TOOLS` - Formatting tools (bold, italic, font size)
- `INTENT_TOOLS` - Section rewrite tool

To add a new tool:
1. Add tool definition to `TOOLS` in `llm.py`
2. Implement function in `tools/formatting.py` (state-based) or `core/formatting_lxml.py` (selection-based)
3. Register in `TOOL_REGISTRY` in `tools/__init__.py`

## Environment Variables

Required in `.env` (project root):
- `OPENROUTER_API_KEY` - API key for LLM
- `OPENROUTER_MODEL` - Model to use (e.g., `openai/gpt-4`)
- `OPENROUTER_BASE_URL` - API endpoint (default: `https://openrouter.ai/api/v1`)
