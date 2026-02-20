# Academic Refinery

AI-powered document editor with dual-view system: Edit View for AI interactions and exact Preview via LibreOffice rendering.

## Features

- **Dual-View System**: Toggle between "Edit View" (HTML-based with text selection) and "Preview" (PDF-based exact rendering)
- **AI Chat Interface**: Natural language editing with context-aware suggestions
- **Selection-Based Formatting**: Select text and apply formatting via AI commands
- **Exact Rendering**: LibreOffice-powered PDF preview shows document exactly as it appears in Word
- **Document Intelligence**: Automatic heading detection with confidence scoring
- **Format Preservation**: Surgical DOCX editing using lxml maintains all formatting

## Quick Start (Docker - Recommended)

The easiest way to run the full stack with LibreOffice integration:

```bash
# Clone the repository
git clone <repository-url>
cd academic-refinery

# Create environment file (in project root)
cp .env.example .env
# Edit .env and add your OpenRouter API credentials

# Start all services
docker-compose up --build

# Access the application
# Frontend: http://localhost:5173
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

**Note**: The `.env` file must be in the **project root** (not in backend/ or frontend/ directories). This single file works for both Docker and local development.

To stop:
```bash
docker-compose down
```

To rebuild after code changes:
```bash
docker-compose up --build
```

## Local Development Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- LibreOffice (for PDF preview generation)

### Option 1: Full Local Setup

#### 1. Backend Setup

```bash
# In project root: Create environment file (if not already done)
cp .env.example .env
# Edit .env and add your OpenRouter API credentials

# Navigate to backend directory
cd backend

# Create virtual environment with uv
uv venv

# Install dependencies
uv sync

# Run the backend
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The backend will be available at `http://localhost:8000`

**Note**: For PDF preview generation, you need LibreOffice installed:
- **macOS**: `brew install --cask libreoffice`
- **Ubuntu/Debian**: `sudo apt-get install libreoffice-writer`
- **Windows**: Download from [libreoffice.org](https://www.libreoffice.org/)

#### 2. Frontend Setup

```bash
# In a new terminal, navigate to frontend
cd frontend

# Install dependencies
npm install

# Run the development server
npm run dev
```

The frontend will be available at `http://localhost:5173`

### Option 2: Hybrid Setup (Docker Backend + Local Frontend)

Useful for frontend development without installing LibreOffice:

```bash
# Terminal 1: Start only the backend with Docker
docker-compose up backend

# Terminal 2: Run frontend locally
cd frontend
npm install
npm run dev
```

## Environment Variables

**Important**: Create a single `.env` file in the **project root** (same directory as `docker-compose.yml`):

```env
# Required for AI features
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-4

# Optional
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
```

This single `.env` file works for:
- **Docker deployment** (automatically picked up by docker-compose)
- **Local development** (backend loads from project root)
- **Hybrid setups** (Docker backend + local frontend)

**Note**: The backend automatically loads the `.env` file from the project root, so you don't need a separate `.env` in the `backend/` directory.

## Usage Guide

### 1. Upload a Document
- Click "Choose .docx" to upload a Word document
- Documents are parsed and displayed in Edit View by default

### 2. Edit View (Default)
- HTML-based preview with fast rendering
- Select text to add AI context
- Use chat to apply formatting: "make paragraph 1 bold"
- Text selection works perfectly for AI features

### 3. Generate Preview
- Click "Generate Preview" button in the header
- Wait for LibreOffice conversion (2-3 seconds)
- View switches to PDF preview automatically

### 4. Preview View
- Shows exact document formatting (99.9% accurate)
- Includes tables, headers, footers, complex layouts
- Use "Refresh" button after making changes
- Click "Back to Edit" to return to Edit View

### 5. AI Chat Features
- Select text in Edit View and click "Ask AI" or use chat
- Context is automatically added to your query
- Supports: bold, italic, font size changes, and text rewrites
- Proposed changes show in diff view before applying

## API Endpoints

### Document Operations
- `POST /upload` - Upload DOCX file (PDF uploads not supported for editing)
- `POST /export` - Export modified DOCX (with exact structure preservation)
- `POST /chat` - AI chat with document context
- `POST /apply-proposal` - Apply suggested changes

### Preview System
- `POST /preview/generate` - Generate PDF preview
- `GET /preview/{doc_id}` - View PDF preview
- `GET /preview/status/{doc_id}` - Check preview status
- `DELETE /preview/{doc_id}` - Delete preview

### System
- `GET /health` - Health check
- `GET /llm-status` - LLM configuration status

Visit `http://localhost:8000/docs` for full API documentation.

## Architecture

### Backend (Python/FastAPI)
- `main.py` - Main application and chat logic
- `services/pdf_generator.py` - LibreOffice PDF generation
- `routers/preview.py` - Preview API endpoints
- `tools/` - Document parsing and formatting
- `core/` - lxml-based DOCX manipulation

### Frontend (React/TypeScript)
- `App.tsx` - Main application with dual-view logic
- `components/ViewToggle.tsx` - View switcher component
- `components/PDFPreview.tsx` - PDF preview component

### Preview System
- Temporary PDFs stored in `/tmp/academic-refinery/previews`
- Auto-cleanup after 2 hours
- Background cleanup runs every hour
- Previews invalidated when document is modified

## Development

### Adding New Formatting Tools

1. Add tool to `backend/llm.py` TOOLS list
2. Implement in `backend/tools/formatting.py`
3. Update frontend types if needed

### Docker Tips

```bash
# View logs
docker-compose logs -f backend
docker-compose logs -f frontend

# Rebuild specific service
docker-compose up --build backend

# Shell into backend container
docker-compose exec backend bash

# Clean up all containers and volumes
docker-compose down -v
```

## Troubleshooting

### LibreOffice not found (Local Development)
**Error**: `soffice: command not found`

**Solution**: Install LibreOffice:
```bash
# macOS
brew install --cask libreoffice

# Ubuntu/Debian
sudo apt-get update
sudo apt-get install libreoffice-writer

# Verify installation
which soffice
```

### PDF generation timeout
**Error**: Conversion takes too long or times out

**Solutions**:
- Reduce document complexity
- Check LibreOffice is properly installed
- Try with a smaller test document

### Port already in use
**Error**: `Port 8000 is already in use`

**Solution**: 
```bash
# Find and kill process using port 8000
lsof -ti:8000 | xargs kill -9

# Or use different ports in docker-compose.yml
```

### Frontend type errors
**Note**: The frontend may show TypeScript type errors about missing @types/react. These don't affect runtime functionality. To fix:

```bash
cd frontend
npm install -D @types/react @types/react-dom
```

## Project Structure

```
academic-refinery/
├── backend/
│   ├── core/              # lxml DOCX manipulation
│   ├── routers/           # API routes
│   ├── services/          # Business logic (PDF generation)
│   ├── tools/             # Document parsing
│   ├── main.py           # FastAPI app
│   └── Dockerfile        # Backend with LibreOffice
├── frontend/
│   ├── src/
│   │   ├── components/   # React components
│   │   ├── App.tsx       # Main app
│   │   └── styles.css    # Styling
│   └── Dockerfile
├── docker-compose.yml
├── CHANGELOG.md
├── ROADMAP.md
└── README.md
```

## Testing

The project includes a comprehensive test suite following the testing pyramid best practices:
- **Unit Tests** (~70%): Fast, isolated tests for individual functions
- **Integration Tests** (~20%): Tests for component interactions
- **E2E Tests** (~10%): Full system workflow tests

### Running Tests

All tests are run using `uv` from the `backend` directory:

```bash
cd backend

# Run all tests
uv run pytest

# Run specific test categories
uv run pytest tests/unit/          # Unit tests only
uv run pytest tests/integration/   # Integration tests only
uv run pytest tests/e2e/           # E2E tests only

# Run with markers
uv run pytest -m unit              # Unit tests (fastest)
uv run pytest -m integration       # Integration tests
uv run pytest -m e2e               # E2E tests

# Run with coverage
uv run pytest --cov=. --cov-report=html

# Run specific test file
uv run pytest tests/unit/test_formatting.py -v

# Run specific test
uv run pytest tests/unit/test_formatting.py::TestApplyBold::test_apply_bold_true -v
```

### Test Categories

| Category | Location | Description | Speed |
|----------|----------|-------------|-------|
| Unit | `tests/unit/` | Individual function tests, no external dependencies | Fast |
| Integration | `tests/integration/` | API endpoints, document workflows | Medium |
| E2E | `tests/e2e/` | Complete user workflows | Slower |

### Writing Tests

Tests should follow these conventions:
- Place unit tests in `tests/unit/`
- Place integration tests in `tests/integration/`
- Place E2E tests in `tests/e2e/`
- Use fixtures from `tests/conftest.py`
- Mark tests with `@pytest.mark.unit`, `@pytest.mark.integration`, or `@pytest.mark.e2e`

## Contributing

1. Check `ROADMAP.md` for planned features
2. Create feature branch
3. Update `CHANGELOG.md` with your changes
4. Submit PR

## License

[Your License Here]

## Support

- Issues: [GitHub Issues](https://github.com/your-repo/issues)
- Documentation: See `DUAL_VIEW_IMPLEMENTATION.md` for technical details
