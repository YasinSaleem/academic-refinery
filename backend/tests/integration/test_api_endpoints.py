"""Integration tests for FastAPI endpoints."""

import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from docx import Document

from main import app


@pytest.fixture
def client():
    """Create a test client for the FastAPI app."""
    return TestClient(app)


@pytest.fixture
def sample_docx():
    """Create a sample DOCX file for testing."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
        doc = Document()
        doc.add_paragraph("Test paragraph one")
        doc.add_paragraph("Test paragraph two")
        doc.save(tmp.name)
        yield tmp.name
        os.unlink(tmp.name)


class TestHealthEndpoint:
    """Tests for /health endpoint."""

    def test_health_returns_ok(self, client):
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "ok"


class TestLLMStatusEndpoint:
    """Tests for /llm-status endpoint."""

    def test_llm_status_returns_dict(self, client):
        response = client.get("/llm-status")

        assert response.status_code == 200
        data = response.json()
        assert "configured" in data


class TestUploadEndpoint:
    """Tests for /upload endpoint."""

    def test_upload_docx_file(self, client, sample_docx):
        with open(sample_docx, "rb") as f:
            response = client.post(
                "/upload",
                files={
                    "file": (
                        "test.docx",
                        f,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "doc_id" in data
        assert "state" in data
        assert data["state"]["source"] == "docx"

    def test_upload_rejects_invalid_extension(self, client):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
            tmp.write(b"Not a docx file")
            tmp.flush()

            try:
                with open(tmp.name, "rb") as f:
                    response = client.post("/upload", files={"file": ("test.txt", f, "text/plain")})

                assert response.status_code == 400
            finally:
                os.unlink(tmp.name)

    def test_upload_rejects_pdf(self, client):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(b"%PDF-1.4 fake pdf content")
            tmp.flush()

            try:
                with open(tmp.name, "rb") as f:
                    response = client.post(
                        "/upload", files={"file": ("test.pdf", f, "application/pdf")}
                    )

                assert response.status_code == 400
                assert "Only .docx" in response.json()["detail"]
            finally:
                os.unlink(tmp.name)

    def test_upload_returns_paragraphs(self, client, sample_docx):
        with open(sample_docx, "rb") as f:
            response = client.post(
                "/upload",
                files={
                    "file": (
                        "test.docx",
                        f,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )

        data = response.json()
        assert "paragraphs" in data["state"]
        assert len(data["state"]["paragraphs"]) == 2


class TestChatEndpoint:
    """Tests for /chat endpoint."""

    def test_chat_without_doc_id(self, client, sample_state):
        response = client.post(
            "/chat", json={"message": "make paragraph 1 bold", "state": sample_state}
        )

        assert response.status_code == 200
        data = response.json()
        assert "state" in data
        assert "assistant_message" in data

    def test_chat_returns_state(self, client, sample_state):
        response = client.post("/chat", json={"message": "hello", "state": sample_state})

        assert response.status_code == 200
        data = response.json()
        assert "state" in data

    def test_chat_requires_message(self, client, sample_state):
        response = client.post("/chat", json={"message": "", "state": sample_state})

        assert response.status_code == 422


class TestSetHeadingEndpoint:
    """Tests for /set-heading endpoint."""

    def test_set_heading_enable(self, client, sample_state):
        response = client.post(
            "/set-heading",
            json={
                "state": sample_state,
                "paragraph_id": 0,
                "enable": True,
                "heading_level": 1,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["state"]["paragraphs"][0]["is_heading"] is True
        assert data["state"]["paragraphs"][0]["heading_level"] == 1

    def test_set_heading_disable(self, client, sample_state):
        sample_state["paragraphs"][0]["is_heading"] = True
        sample_state["paragraphs"][0]["heading_level"] = 1

        response = client.post(
            "/set-heading",
            json={"state": sample_state, "paragraph_id": 0, "enable": False},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["state"]["paragraphs"][0]["is_heading"] is False

    def test_set_heading_invalid_paragraph(self, client, sample_state):
        response = client.post(
            "/set-heading",
            json={"state": sample_state, "paragraph_id": 999, "enable": True},
        )

        assert response.status_code == 400


class TestExportEndpoint:
    """Tests for /export endpoint."""

    def test_export_returns_file(self, client, sample_state):
        response = client.post("/export", json={"state": sample_state})

        assert response.status_code == 200
        assert (
            response.headers["content-type"]
            == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    def test_export_rejects_pdf_source(self, client):
        response = client.post("/export", json={"state": {"source": "pdf", "paragraphs": []}})

        assert response.status_code == 400


class TestApplyProposalEndpoint:
    """Tests for /apply-proposal endpoint."""

    def test_apply_proposal_paragraph_scope(self, client, sample_state):
        proposal = {
            "scope": "paragraph",
            "paragraph_ids": [0],
            "new_text": "New title text",
        }

        response = client.post(
            "/apply-proposal", json={"proposal": proposal, "state": sample_state}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["state"]["paragraphs"][0]["text"] == "New title text"

    def test_apply_proposal_selection_scope(self, client, sample_state):
        proposal = {
            "scope": "selection",
            "paragraph_id": 0,
            "paragraph_ids": [0],
            "selection_start": 0,
            "selection_end": 6,
            "new_text": "Header",
        }

        response = client.post(
            "/apply-proposal", json={"proposal": proposal, "state": sample_state}
        )

        assert response.status_code == 200
        data = response.json()
        assert "Header" in data["state"]["paragraphs"][0]["text"]

    def test_apply_proposal_invalid_paragraph(self, client, sample_state):
        proposal = {"scope": "paragraph", "paragraph_ids": [999], "new_text": "Invalid"}

        response = client.post(
            "/apply-proposal", json={"proposal": proposal, "state": sample_state}
        )

        assert response.status_code == 400


class TestSyncStateEndpoint:
    """Tests for /sync-state endpoint."""

    def test_sync_state_requires_doc_id(self, client, sample_state):
        response = client.post(
            "/sync-state", json={"state": sample_state, "doc_id": "nonexistent-id"}
        )

        assert response.status_code == 404
