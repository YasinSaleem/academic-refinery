"""
PDF generation service using LibreOffice headless conversion.
Generates preview PDFs from DOCX files for exact rendering.
"""

import subprocess
import tempfile
import os
import uuid
from pathlib import Path
from typing import Optional
from datetime import datetime, timedelta
import threading
import time


class PDFGenerator:
    """
    Service for converting DOCX to PDF using LibreOffice.
    Handles temporary file management and cleanup.
    """

    def __init__(self, temp_dir: str = "/tmp/academic-refinery/previews"):
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self._cleanup_interval = 3600  # 1 hour
        self._max_age = 7200  # 2 hours
        self._start_cleanup_thread()

    def generate_preview(self, docx_path: str, doc_id: str) -> str:
        """
        Generate PDF preview for a DOCX file.
        Returns path to generated PDF.
        """
        output_path = self.temp_dir / f"{doc_id}.pdf"

        # Use LibreOffice headless conversion
        cmd = [
            "soffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(self.temp_dir),
            docx_path,
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,  # 30 second timeout
        )

        if result.returncode != 0:
            raise RuntimeError(f"PDF conversion failed: {result.stderr}")

        # LibreOffice creates file with original name, rename to doc_id
        original_name = Path(docx_path).stem + ".pdf"
        original_pdf = self.temp_dir / original_name
        if original_pdf.exists():
            original_pdf.rename(output_path)

        if not output_path.exists():
            raise RuntimeError("PDF file not created")

        return str(output_path)

    def get_preview_path(self, doc_id: str) -> Optional[str]:
        """Check if preview already exists and is fresh."""
        pdf_path = self.temp_dir / f"{doc_id}.pdf"
        if pdf_path.exists():
            # Check age
            mtime = datetime.fromtimestamp(pdf_path.stat().st_mtime)
            if datetime.now() - mtime < timedelta(seconds=self._max_age):
                return str(pdf_path)
            else:
                # Delete old preview
                pdf_path.unlink(missing_ok=True)
        return None

    def _start_cleanup_thread(self):
        """Background thread to clean up old previews."""

        def cleanup_loop():
            while True:
                time.sleep(self._cleanup_interval)
                self._cleanup_old_previews()

        thread = threading.Thread(target=cleanup_loop, daemon=True)
        thread.start()

    def _cleanup_old_previews(self):
        """Remove preview PDFs older than max_age."""
        cutoff = datetime.now() - timedelta(seconds=self._max_age)
        try:
            for pdf_file in self.temp_dir.glob("*.pdf"):
                try:
                    mtime = datetime.fromtimestamp(pdf_file.stat().st_mtime)
                    if mtime < cutoff:
                        pdf_file.unlink()
                        print(f"Cleaned up old preview: {pdf_file.name}")
                except Exception as e:
                    print(f"Error cleaning up {pdf_file}: {e}")
        except Exception as e:
            print(f"Error in cleanup: {e}")


# Singleton instance
pdf_generator = PDFGenerator()
