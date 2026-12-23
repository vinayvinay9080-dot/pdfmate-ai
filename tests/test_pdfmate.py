import os
import sys
import tempfile
from pathlib import Path

# Configure isolated test storage before importing the app.
TEST_DATA = tempfile.mkdtemp(prefix="pdfmate-test-")
os.environ["DATA_DIR"] = TEST_DATA
os.environ["WHATSAPP_VERIFY_TOKEN"] = "test-verify-token"
os.environ["WHATSAPP_APP_SECRET"] = "test-secret"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import pymupdf
from fastapi.testclient import TestClient

from app import pdf_engine
from app.intent import parse_instruction
from app.main import app
from app.whatsapp import verify_signature
import hashlib
import hmac


def make_sample_pdf(path: Path) -> Path:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Hello Vinay. This is a test document.", fontsize=14)
    page.insert_text((72, 105), "PDFMate can edit PDF files through WhatsApp.", fontsize=12)
    page2 = document.new_page()
    page2.insert_text((72, 72), "Second page with important information.", fontsize=12)
    document.save(path)
    document.close()
    return path


def test_intent_parser():
    assert parse_instruction("Summarize this PDF").action == "summarize"
    assert parse_instruction("Translate to Hindi").argument == "Hindi"
    assert parse_instruction("Remove page 2").action == "remove_pages"
    replace = parse_instruction('Replace "Old Name" with "New Name"')
    assert replace.action == "replace"
    assert replace.argument == "Old Name"
    assert replace.second_argument == "New Name"


def test_pdf_operations(tmp_path):
    source = make_sample_pdf(tmp_path / "sample.pdf")
    assert pdf_engine.validate_pdf(source, 500) == 2
    assert "Hello Vinay" in pdf_engine.extract_text(source)

    edited = tmp_path / "edited.pdf"
    count = pdf_engine.replace_text(source, "Vinay", "PDFMate", edited)
    assert count == 1
    edited_text = pdf_engine.extract_text(edited)
    assert "Hello" in edited_text and "PDFMate" in edited_text
    assert "Vinay" not in edited_text

    one_page = tmp_path / "one-page.pdf"
    pdf_engine.remove_pages(source, [1], one_page)
    assert pdf_engine.validate_pdf(one_page, 500) == 1

    compressed = tmp_path / "compressed.pdf"
    before, after = pdf_engine.compress_pdf(source, compressed)
    assert before > 0 and after > 0

    word = tmp_path / "sample.docx"
    pdf_engine.convert_to_word(source, word)
    assert word.exists() and word.stat().st_size > 0


def test_whatsapp_signature():
    body = b'{"entry":[]}'
    signature = "sha256=" + hmac.new(
        b"test-secret", body, hashlib.sha256).hexdigest()
    assert verify_signature(body, signature)
    assert not verify_signature(body, "sha256=wrong")


def test_api_upload_and_summarize(tmp_path):
    sample = make_sample_pdf(tmp_path / "api-sample.pdf")
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        with sample.open("rb") as file:
            upload = client.post(
                "/api/documents",
                files={"file": ("api-sample.pdf", file, "application/pdf")},
            )
        assert upload.status_code == 200
        document_id = upload.json()["id"]

        process = client.post(
            f"/api/documents/{document_id}/process",
            json={"instruction": "Summarize this PDF"},
        )
        assert process.status_code == 200
        job = process.json()
        assert job["status"] == "completed"
        assert job["download_url"]

        download = client.get(job["download_url"])
        assert download.status_code == 200
        assert download.content.startswith(b"%PDF-")

        verify = client.get(
            "/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "test-verify-token",
                "hub.challenge": "12345",
            },
        )
        assert verify.status_code == 200
        assert verify.text == "12345"
