#!/bin/bash

# Setup verification script for Academic Refinery
# This script checks if all prerequisites are installed

echo "🔍 Checking Academic Refinery setup..."
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python
echo "Checking Python..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version)
    echo -e "${GREEN}✓${NC} Python found: $PYTHON_VERSION"
else
    echo -e "${RED}✗${NC} Python 3 not found. Please install Python 3.11+"
    exit 1
fi

# Check Node.js
echo ""
echo "Checking Node.js..."
if command -v node &> /dev/null; then
    NODE_VERSION=$(node --version)
    echo -e "${GREEN}✓${NC} Node.js found: $NODE_VERSION"
else
    echo -e "${RED}✗${NC} Node.js not found. Please install Node.js 18+"
    exit 1
fi

# Check npm
echo ""
echo "Checking npm..."
if command -v npm &> /dev/null; then
    NPM_VERSION=$(npm --version)
    echo -e "${GREEN}✓${NC} npm found: $NPM_VERSION"
else
    echo -e "${RED}✗${NC} npm not found. Please install npm"
    exit 1
fi

# Check LibreOffice (optional but recommended)
echo ""
echo "Checking LibreOffice..."
if command -v soffice &> /dev/null || command -v libreoffice &> /dev/null; then
    echo -e "${GREEN}✓${NC} LibreOffice found"
else
    echo -e "${YELLOW}⚠${NC} LibreOffice not found (optional for local dev, required for PDF preview)"
    echo "  Install with:"
    echo "    macOS: brew install --cask libreoffice"
    echo "    Ubuntu: sudo apt-get install libreoffice-writer"
fi

# Check Docker (optional)
echo ""
echo "Checking Docker..."
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version)
    echo -e "${GREEN}✓${NC} Docker found: $DOCKER_VERSION"
    
    if command -v docker-compose &> /dev/null; then
        COMPOSE_VERSION=$(docker-compose --version)
        echo -e "${GREEN}✓${NC} Docker Compose found: $COMPOSE_VERSION"
    else
        echo -e "${YELLOW}⚠${NC} Docker Compose not found"
    fi
else
    echo -e "${YELLOW}⚠${NC} Docker not found (optional, but recommended for full setup)"
fi

# Check environment file
echo ""
echo "Checking environment configuration..."
if [ -f ".env" ]; then
    echo -e "${GREEN}✓${NC} .env file found"
    
    # Check for API key
    if grep -q "OPENROUTER_API_KEY=your_" .env; then
        echo -e "${YELLOW}⚠${NC} OPENROUTER_API_KEY not configured in .env"
        echo "  Please edit .env and add your OpenRouter API key"
    elif grep -q "OPENROUTER_API_KEY=" .env; then
        echo -e "${GREEN}✓${NC} OPENROUTER_API_KEY configured"
    fi
else
    echo -e "${YELLOW}⚠${NC} .env file not found"
    echo "  Run: cp .env.example .env"
    echo "  Then edit .env with your API credentials"
fi

# Check backend dependencies
echo ""
echo "Checking backend dependencies..."
if [ -d "backend/.venv" ] || [ -d "backend/venv" ]; then
    echo -e "${GREEN}✓${NC} Python virtual environment found"
else
    echo -e "${YELLOW}⚠${NC} Virtual environment not found"
    echo "  Run: cd backend && uv venv && uv sync"
fi

# Check frontend dependencies
echo ""
echo "Checking frontend dependencies..."
if [ -d "frontend/node_modules" ]; then
    echo -e "${GREEN}✓${NC} Frontend dependencies installed"
else
    echo -e "${YELLOW}⚠${NC} Frontend dependencies not found"
    echo "  Run: cd frontend && npm install"
fi

echo ""
echo "========================================"
echo "Setup verification complete!"
echo ""
echo "To start the application:"
echo ""
echo "Option 1 - Docker (Recommended):"
echo "  docker-compose up --build"
echo ""
echo "Option 2 - Local Development:"
echo "  Terminal 1: cd backend && uv run uvicorn main:app --reload"
echo "  Terminal 2: cd frontend && npm run dev"
echo ""
echo "Access the application at:"
echo "  Frontend: http://localhost:5173"
echo "  Backend API: http://localhost:8000"
echo "  API Docs: http://localhost:8000/docs"
echo "========================================"
