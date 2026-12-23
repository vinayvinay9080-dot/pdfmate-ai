"""PDFMate AI API, dashboard host and WhatsApp webhook."""

from __future__ import annotations

import mimetypes
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import (
    BackgroundTasks, Depends, FastAPI, File, Header, HTTPException,
    Request, UploadFile,
)
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, pdf_engine
from .config import settings
from .intent import HELP_TEXT
from .processor import process_document
from .whatsapp import WhatsAppClient, WhatsAppError, extract_messages, verify_signature


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings.ensure_directories()
    db.init_db()
    yield


app = FastAPI(
    title="PDFMate AI",
    description="AI-powered PDF editing through WhatsApp and a web dashboard.",
    version="1.0.0",
    lifespan=lifespan,
)

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


class ProcessRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=1000)


def require_dashboard_key(x_api_key: str | None = Header(default=None)) -> None:
    if settings.dashboard_api_key and x_api_key != settings.dashboard_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing dashboard API key.")


def _safe_filename(filename: str) -> str:
    name = Path(filename or "document.pdf").name
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return name or "document.pdf"


def save_document(owner: str, source: str, filename: str, content: bytes) -> dict:
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise pdf_engine.PdfError(
            f"PDF is too large. Maximum allowed size is {settings.max_upload_mb} MB.")
    settings.ensure_directories()
    document_id = uuid.uuid4().hex
    safe_name = _safe_filename(filename)
    stored_path = settings.upload_dir / f"{document_id}-{safe_name}"
    stored_path.write_bytes(content)
    try:
        pages = pdf_engine.validate_pdf(stored_path, settings.max_pages)
    except Exception:
        stored_path.unlink(missing_ok=True)
        raise
    document = {
        "id": document_id,
        "owner": owner,
        "source": source,
        "filename": safe_name,
        "stored_path": str(stored_path),
        "pages": pages,
        "size_bytes": len(content),
        "status": "ready",
        "created_at": db.utc_now(),
    }
    db.insert_document(document)
    return document


def public_document(document: dict) -> dict:
    return {key: value for key, value in document.items() if key != "stored_path"}


def public_job(job: dict) -> dict:
    result = {key: value for key, value in job.items() if key != "output_path"}
    result["download_url"] = (
        f"/api/jobs/{job['id']}/download" if job.get("output_path") else None)
    return result


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "ai_configured": settings.ai_configured,
        "whatsapp_configured": settings.whatsapp_configured,
    }


@app.get("/api/stats", dependencies=[Depends(require_dashboard_key)])
def stats() -> dict:
    return {
        **db.dashboard_stats(),
        "whatsapp_connected": settings.whatsapp_configured,
        "ai_connected": settings.ai_configured,
    }


@app.get("/api/documents", dependencies=[Depends(require_dashboard_key)])
def documents() -> list[dict]:
    return [public_document(document) for document in db.list_documents()]


@app.get("/api/jobs", dependencies=[Depends(require_dashboard_key)])
def jobs() -> list[dict]:
    return [public_job(job) for job in db.list_jobs()]


@app.post("/api/documents", dependencies=[Depends(require_dashboard_key)])
async def upload_document(file: UploadFile = File(...)) -> dict:
    content = await file.read()
    try:
        document = save_document(
            owner="dashboard", source="dashboard",
            filename=file.filename or "document.pdf", content=content)
    except pdf_engine.PdfError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    db.log_message("dashboard", "incoming", f"Uploaded {document['filename']}")
    return public_document(document)


@app.post("/api/documents/{document_id}/process",
          dependencies=[Depends(require_dashboard_key)])
async def process_uploaded_document(document_id: str, payload: ProcessRequest) -> dict:
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    db.log_message(document["owner"], "incoming", payload.instruction)
    try:
        job = await process_document(document, payload.instruction)
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    db.log_message(document["owner"], "outgoing", job.get("message") or "Done")
    return public_job(job)


@app.get("/api/jobs/{job_id}/download",
         dependencies=[Depends(require_dashboard_key)])
def download_job(job_id: str) -> FileResponse:
    job = db.get_job(job_id)
    if not job or not job.get("output_path"):
        raise HTTPException(status_code=404, detail="Output file not found.")
    path = Path(job["output_path"])
    if not path.exists():
        raise HTTPException(status_code=410, detail="Output file has expired.")
    db.log_download(job_id, job["owner"])
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type, filename=path.name)


@app.get("/api/whatsapp/status", dependencies=[Depends(require_dashboard_key)])
def whatsapp_status() -> dict:
    phone_id = settings.whatsapp_phone_number_id
    masked = f"••••{phone_id[-4:]}" if len(phone_id) >= 4 else "Not configured"
    return {
        "connected": settings.whatsapp_configured,
        "phone_number_id": masked,
        "webhook_path": "/webhooks/whatsapp",
    }


@app.get("/webhooks/whatsapp")
def verify_webhook(request: Request) -> PlainTextResponse:
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge", "")
    if mode == "subscribe" and token and token == settings.whatsapp_verify_token:
        return PlainTextResponse(challenge)
    raise HTTPException(status_code=403, detail="Webhook verification failed.")


async def handle_whatsapp_message(message: dict[str, Any]) -> None:
    sender = str(message.get("from", ""))
    if not sender:
        return
    client = WhatsAppClient()
    message_type = message.get("type")

    try:
        if message_type == "document":
            document_data = message.get("document", {})
            media_id = document_data.get("id")
            filename = document_data.get("filename") or "document.pdf"
            mime_type = document_data.get("mime_type", "")
            if mime_type and mime_type != "application/pdf":
                await client.send_text(sender, "Please send a PDF document.")
                return
            if not media_id:
                await client.send_text(sender, "I could not read that document. Please send it again.")
                return
            content, _ = await client.download_media(media_id)
            document = save_document(sender, "whatsapp", filename, content)
            db.log_message(sender, "incoming", f"Sent PDF: {filename}")
            reply = (
                f"✅ Received *{document['filename']}* ({document['pages']} page(s)).\n\n"
                "Now tell me what to do:\n"
                "• Summarize this PDF\n"
                "• Translate to Hindi\n"
                "• Correct spelling and grammar\n"
                "• Remove page 2\n"
                "• Compress this PDF\n"
                "• Convert to Word\n\n"
                "Send *help* for all commands.")
            await client.send_text(sender, reply)
            db.log_message(sender, "outgoing", reply)
            return

        if message_type == "text":
            instruction = message.get("text", {}).get("body", "").strip()
            db.log_message(sender, "incoming", instruction)
            if instruction.lower() in {"help", "menu", "hi", "hello", "start"}:
                await client.send_text(sender, HELP_TEXT)
                db.log_message(sender, "outgoing", HELP_TEXT)
                return

            documents = db.latest_documents(sender, limit=1)
            if not documents:
                reply = "Please send me a PDF first, then tell me what to change."
                await client.send_text(sender, reply)
                db.log_message(sender, "outgoing", reply)
                return

            await client.send_text(sender, "⏳ Working on your PDF...")
            job = await process_document(documents[0], instruction)
            output_path = Path(job["output_path"]) if job.get("output_path") else None
            if output_path and output_path.exists():
                mime_type = mimetypes.guess_type(output_path.name)[0] or "application/pdf"
                await client.send_document(
                    sender, output_path, job.get("message") or "Here is your edited file.",
                    mime_type=mime_type)
                db.log_download(job["id"], sender)
            else:
                await client.send_text(sender, job.get("message") or "Done.")
            db.log_message(sender, "outgoing", job.get("message") or "Done")
            return

        await client.send_text(
            sender, "Please send a PDF document or type *help* to see commands.")
    except Exception as error:
        # Never leave the WhatsApp user without an explanation.
        try:
            await client.send_text(sender, f"⚠️ Sorry, I could not complete that.\n\n{error}")
        except WhatsAppError:
            pass
        db.log_message(sender, "outgoing", f"Error: {error}")


@app.post("/webhooks/whatsapp")
async def whatsapp_webhook(request: Request, background_tasks: BackgroundTasks) -> JSONResponse:
    body = await request.body()
    if not verify_signature(body, request.headers.get("x-hub-signature-256")):
        raise HTTPException(status_code=403, detail="Invalid webhook signature.")
    payload = await request.json()
    for message in extract_messages(payload):
        background_tasks.add_task(handle_whatsapp_message, message)
    return JSONResponse({"status": "received"})


# Serve the premium dashboard. API and webhook routes above take priority.
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
