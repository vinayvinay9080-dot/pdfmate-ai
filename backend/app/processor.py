"""Connects a natural-language instruction to a real PDF operation."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from . import ai_service, db, pdf_engine
from .config import settings
from .intent import HELP_TEXT, parse_instruction


def _safe_stem(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")
    return stem or "document"


async def process_document(document: dict, instruction: str) -> dict:
    """Process one document and return the completed job record."""
    intent = parse_instruction(instruction)
    job_id = uuid.uuid4().hex
    db.insert_job({
        "id": job_id,
        "document_id": document["id"],
        "owner": document["owner"],
        "instruction": instruction,
        "action": intent.action,
        "status": "processing",
        "created_at": db.utc_now(),
    })

    source_path = Path(document["stored_path"])
    stem = _safe_stem(document["filename"])
    output_path: Path | None = None
    message = ""

    try:
        if intent.action == "help":
            message = HELP_TEXT
        elif intent.action == "unknown":
            message = (
                "I could not understand that instruction yet.\n\n" + HELP_TEXT)
        elif intent.action == "info":
            info = pdf_engine.document_info(source_path)
            message = (
                f"Pages: {info['pages']}\n"
                f"Title: {info['title'] or 'Not set'}\n"
                f"Author: {info['author'] or 'Not set'}\n"
                f"Extractable characters: {info['extractable_characters']}\n"
                f"Scanned/image-only: {'Yes' if info['is_scanned_or_image_only'] else 'No'}"
            )
        elif intent.action == "summarize":
            summary = await ai_service.summarize(
                pdf_engine.extract_text(source_path), instruction)
            output_path = settings.output_dir / f"{stem}-summary-{job_id[:8]}.pdf"
            pdf_engine.create_text_pdf(f"Summary: {stem}", summary, output_path)
            message = "Here is your PDF summary."
        elif intent.action == "translate":
            translated = await ai_service.translate(
                pdf_engine.extract_text(source_path), intent.argument)
            output_path = settings.output_dir / (
                f"{stem}-{intent.argument.lower()}-{job_id[:8]}.pdf")
            pdf_engine.create_text_pdf(
                f"{stem} ({intent.argument})", translated, output_path)
            message = f"Here is your PDF translated into {intent.argument}."
        elif intent.action == "proofread":
            corrected = await ai_service.proofread(
                pdf_engine.extract_text(source_path))
            output_path = settings.output_dir / f"{stem}-corrected-{job_id[:8]}.pdf"
            pdf_engine.create_text_pdf(f"Corrected: {stem}", corrected, output_path)
            message = "Here is the spelling and grammar corrected PDF."
        elif intent.action == "replace":
            output_path = settings.output_dir / f"{stem}-edited-{job_id[:8]}.pdf"
            count = pdf_engine.replace_text(
                source_path, intent.argument, intent.second_argument, output_path)
            message = f"Done. Replaced {count} occurrence(s) while preserving the layout."
        elif intent.action == "remove_pages":
            total = pdf_engine.validate_pdf(source_path, settings.max_pages)
            indexes = pdf_engine.parse_page_selection(intent.argument, total)
            output_path = settings.output_dir / f"{stem}-edited-{job_id[:8]}.pdf"
            pdf_engine.remove_pages(source_path, indexes, output_path)
            message = f"Done. Removed page(s): {intent.argument}."
        elif intent.action == "extract_pages":
            total = pdf_engine.validate_pdf(source_path, settings.max_pages)
            indexes = pdf_engine.parse_page_selection(intent.argument, total)
            output_path = settings.output_dir / f"{stem}-pages-{job_id[:8]}.pdf"
            pdf_engine.extract_selected_pages(source_path, indexes, output_path)
            message = f"Done. Extracted page(s): {intent.argument}."
        elif intent.action == "rotate":
            total = pdf_engine.validate_pdf(source_path, settings.max_pages)
            indexes = pdf_engine.parse_page_selection(intent.argument, total)
            output_path = settings.output_dir / f"{stem}-rotated-{job_id[:8]}.pdf"
            pdf_engine.rotate_pages(
                source_path, indexes, int(intent.second_argument), output_path)
            message = f"Done. Rotated page(s) {intent.argument} by {intent.second_argument} degrees."
        elif intent.action == "merge":
            documents = db.latest_documents(document["owner"], limit=2)
            if len(documents) < 2:
                raise pdf_engine.PdfError(
                    "Send one more PDF first, then ask me to merge my last two PDFs.")
            # latest_documents is newest-first; merge in the order received.
            paths = [Path(item["stored_path"]) for item in reversed(documents)]
            output_path = settings.output_dir / f"merged-{job_id[:8]}.pdf"
            pdf_engine.merge_pdfs(paths, output_path)
            message = "Done. Your last two PDFs are merged."
        elif intent.action == "compress":
            output_path = settings.output_dir / f"{stem}-compressed-{job_id[:8]}.pdf"
            before, after = pdf_engine.compress_pdf(source_path, output_path)
            saved = max(0, round((1 - after / before) * 100)) if before else 0
            message = (
                f"Done. Size changed from {before / 1024:.1f} KB to "
                f"{after / 1024:.1f} KB ({saved}% smaller).")
        elif intent.action == "to_word":
            output_path = settings.output_dir / f"{stem}-{job_id[:8]}.docx"
            pdf_engine.convert_to_word(source_path, output_path)
            message = "Done. Here is your PDF converted to Word."
        elif intent.action == "extract_tables":
            output_path = settings.output_dir / f"{stem}-tables-{job_id[:8]}.csv"
            count = pdf_engine.extract_tables_csv(source_path, output_path)
            message = f"Done. Extracted {count} table(s) into a CSV file."
        elif intent.action == "extract_text":
            output_path = settings.output_dir / f"{stem}-text-{job_id[:8]}.txt"
            output_path.write_text(
                pdf_engine.extract_text(source_path), encoding="utf-8")
            message = "Done. Here is the extracted text."
        elif intent.action == "fill_field":
            output_path = settings.output_dir / f"{stem}-filled-{job_id[:8]}.pdf"
            pdf_engine.fill_form_field(
                source_path, intent.argument, intent.second_argument, output_path)
            message = f"Done. Filled field '{intent.argument}'."
        elif intent.action == "question":
            message = await ai_service.answer_question(
                pdf_engine.extract_text(source_path), intent.argument)
        else:
            message = HELP_TEXT

        db.finish_job(
            job_id, "completed",
            str(output_path) if output_path else None,
            output_path.name if output_path else None,
            message,
        )
    except Exception as error:
        db.finish_job(job_id, "failed", None, None, str(error))
        raise

    job = db.get_job(job_id)
    assert job is not None
    return job
