"""WhatsApp Business Cloud API client and webhook helpers."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
from typing import Any

import httpx

from .config import settings


class WhatsAppError(RuntimeError):
    pass


def graph_url(path: str) -> str:
    return f"https://graph.facebook.com/{settings.whatsapp_api_version}/{path.lstrip('/')}"


def verify_signature(body: bytes, signature_header: str | None) -> bool:
    """Verify Meta's X-Hub-Signature-256 header when an app secret is set."""
    if not settings.whatsapp_app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(
        settings.whatsapp_app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.removeprefix("sha256="))


def extract_messages(payload: dict[str, Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message in value.get("messages", []):
                messages.append(message)
    return messages


class WhatsAppClient:
    def __init__(self) -> None:
        if not settings.whatsapp_configured:
            raise WhatsAppError(
                "WhatsApp is not configured. Set WHATSAPP_TOKEN and "
                "WHATSAPP_PHONE_NUMBER_ID.")
        self.headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}

    async def download_media(self, media_id: str) -> tuple[bytes, str]:
        async with httpx.AsyncClient(timeout=90) as client:
            metadata_response = await client.get(
                graph_url(media_id), headers=self.headers)
            if metadata_response.status_code >= 400:
                raise WhatsAppError("Could not get the WhatsApp document download link.")
            metadata = metadata_response.json()
            download_url = metadata.get("url")
            mime_type = metadata.get("mime_type", "application/pdf")
            if not download_url:
                raise WhatsAppError("WhatsApp did not return a document download link.")
            file_response = await client.get(download_url, headers=self.headers)
            if file_response.status_code >= 400:
                raise WhatsAppError("Could not download the PDF from WhatsApp.")
            return file_response.content, mime_type

    async def send_text(self, to: str, body: str) -> None:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                graph_url(f"{settings.whatsapp_phone_number_id}/messages"),
                headers={**self.headers, "Content-Type": "application/json"},
                json={
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": to,
                    "type": "text",
                    "text": {"preview_url": False, "body": body[:4096]},
                },
            )
        if response.status_code >= 400:
            raise WhatsAppError(f"WhatsApp text send failed: HTTP {response.status_code}")

    async def upload_media(self, path: Path, mime_type: str) -> str:
        async with httpx.AsyncClient(timeout=120) as client:
            with path.open("rb") as file:
                response = await client.post(
                    graph_url(f"{settings.whatsapp_phone_number_id}/media"),
                    headers=self.headers,
                    data={"messaging_product": "whatsapp", "type": mime_type},
                    files={"file": (path.name, file, mime_type)},
                )
        if response.status_code >= 400:
            raise WhatsAppError(f"WhatsApp media upload failed: HTTP {response.status_code}")
        media_id = response.json().get("id")
        if not media_id:
            raise WhatsAppError("WhatsApp did not return a media ID.")
        return media_id

    async def send_document(self, to: str, path: Path, caption: str,
                            mime_type: str = "application/pdf") -> None:
        media_id = await self.upload_media(path, mime_type)
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                graph_url(f"{settings.whatsapp_phone_number_id}/messages"),
                headers={**self.headers, "Content-Type": "application/json"},
                json={
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": to,
                    "type": "document",
                    "document": {
                        "id": media_id,
                        "filename": path.name,
                        "caption": caption[:1024],
                    },
                },
            )
        if response.status_code >= 400:
            raise WhatsAppError(f"WhatsApp document send failed: HTTP {response.status_code}")
