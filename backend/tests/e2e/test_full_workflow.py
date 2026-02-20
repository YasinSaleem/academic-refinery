"""End-to-end tests for complete user workflows."""

import os
import tempfile
import io

import pytest
from fastapi.testclient import TestClient
from docx import Document
from docx.shared import Pt

from main import app


@pytest.fixture
def client():
    """Create a test client for the FastAPI app."""
    return TestClient(app)


class TestFullDocumentEditingWorkflow:
    """E2E tests for complete document editing workflows."""

    @pytest.fixture
    def create_document(self):
        """Factory fixture to create documents with custom content."""

        def _create(paragraphs):
            with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
                doc = Document()
                for text in paragraphs:
                    doc.add_paragraph(text)
                doc.save(tmp.name)
                return tmp.name

        return _create

    def test_upload_format_export_workflow(self, client, create_document):
        docx_path = create_document(
            [
                "Document Title",
                "First paragraph of content.",
                "Second paragraph of content.",
            ]
        )

        try:
            with open(docx_path, "rb") as f:
                upload_response = client.post(
                    "/upload",
                    files={
                        "file": (
                            "workflow.docx",
                            f,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                )

            assert upload_response.status_code == 200
            upload_data = upload_response.json()
            doc_id = upload_data["doc_id"]
            state = upload_data["state"]

            assert len(state["paragraphs"]) == 3

            chat_response = client.post(
                "/chat",
                json={
                    "message": "make paragraph 1 bold",
                    "state": state,
                    "doc_id": doc_id,
                },
            )

            assert chat_response.status_code == 200
            chat_data = chat_response.json()
            state = chat_data["state"]

            export_response = client.post(
                "/export", json={"state": state, "doc_id": doc_id}
            )

            assert export_response.status_code == 200
            assert (
                export_response.headers["content-type"]
                == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

        finally:
            os.unlink(docx_path)

    def test_heading_management_workflow(self, client, create_document):
        docx_path = create_document(
            [
                "Abstract",
                "This is the abstract text.",
                "Introduction",
                "This is the introduction text.",
            ]
        )

        try:
            with open(docx_path, "rb") as f:
                upload_response = client.post(
                    "/upload",
                    files={
                        "file": (
                            "headings.docx",
                            f,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                )

            state = upload_response.json()["state"]

            heading_response = client.post(
                "/set-heading",
                json={
                    "state": state,
                    "paragraph_id": 0,
                    "enable": True,
                    "heading_level": 1,
                },
            )

            assert heading_response.status_code == 200
            state = heading_response.json()["state"]
            assert state["paragraphs"][0]["is_heading"] is True

            heading_response2 = client.post(
                "/set-heading",
                json={
                    "state": state,
                    "paragraph_id": 2,
                    "enable": True,
                    "heading_level": 2,
                },
            )

            assert heading_response2.status_code == 200
            state = heading_response2.json()["state"]
            assert state["paragraphs"][2]["is_heading"] is True
            assert state["paragraphs"][2]["heading_level"] == 2

        finally:
            os.unlink(docx_path)

    def test_proposal_apply_workflow(self, client, create_document):
        docx_path = create_document(
            [
                "Original title",
                "Original paragraph content.",
            ]
        )

        try:
            with open(docx_path, "rb") as f:
                upload_response = client.post(
                    "/upload",
                    files={
                        "file": (
                            "proposal.docx",
                            f,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                )

            state = upload_response.json()["state"]

            proposal_response = client.post(
                "/apply-proposal",
                json={
                    "proposal": {
                        "scope": "paragraph",
                        "paragraph_ids": [0],
                        "new_text": "Modified Title",
                    },
                    "state": state,
                },
            )

            assert proposal_response.status_code == 200
            state = proposal_response.json()["state"]
            assert state["paragraphs"][0]["text"] == "Modified Title"

            export_response = client.post("/export", json={"state": state})

            assert export_response.status_code == 200

        finally:
            os.unlink(docx_path)


class TestSelectionFormattingE2E:
    """E2E tests for selection-based formatting workflows."""

    @pytest.fixture
    def formatted_document(self):
        """Create a document with formatted text."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            doc = Document()
            para = doc.add_paragraph()
            para.add_run("This is ")
            run = para.add_run("important")
            run.bold = True
            para.add_run(" text.")
            doc.save(tmp.name)
            yield tmp.name
            os.unlink(tmp.name)

    def test_upload_preserves_existing_formatting(self, client, formatted_document):
        with open(formatted_document, "rb") as f:
            response = client.post(
                "/upload",
                files={
                    "file": (
                        "formatted.docx",
                        f,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )

        assert response.status_code == 200
        state = response.json()["state"]

        bold_run_found = any(run.get("bold") for run in state["paragraphs"][0]["runs"])
        assert bold_run_found

    def test_export_preserves_formatting(self, client, formatted_document):
        with open(formatted_document, "rb") as f:
            upload_response = client.post(
                "/upload",
                files={
                    "file": (
                        "formatted.docx",
                        f,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )

        state = upload_response.json()["state"]

        export_response = client.post("/export", json={"state": state})

        assert export_response.status_code == 200

        content = export_response.content
        doc = Document(io.BytesIO(content))

        bold_found = False
        for para in doc.paragraphs:
            for run in para.runs:
                if run.text == "important" and run.bold:
                    bold_found = True

        assert bold_found


class TestErrorHandlingE2E:
    """E2E tests for error handling scenarios."""

    def test_invalid_file_upload(self, client):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
            tmp.write(b"Not a valid document")
            tmp.flush()

            try:
                with open(tmp.name, "rb") as f:
                    response = client.post(
                        "/upload", files={"file": ("invalid.txt", f, "text/plain")}
                    )

                assert response.status_code == 400
            finally:
                os.unlink(tmp.name)

    def test_chat_with_invalid_state(self, client):
        response = client.post(
            "/chat",
            json={"message": "test", "state": {"source": "invalid", "paragraphs": []}},
        )

        assert response.status_code in [200, 400, 422]

    def test_export_with_missing_paragraphs(self, client):
        response = client.post(
            "/export", json={"state": {"source": "docx", "paragraphs": []}}
        )

        assert response.status_code == 200
