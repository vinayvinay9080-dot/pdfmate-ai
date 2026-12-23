"""Natural-language instruction parser for WhatsApp and dashboard commands."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Intent:
    action: str
    argument: str = ""
    second_argument: str = ""


HELP_TEXT = """Send me a PDF, then tell me what to do. Examples:

• Summarize this PDF
• Translate to Hindi
• Correct spelling and grammar
• Replace "Old Name" with "New Name"
• Remove page 2
• Extract pages 1-3
• Compress this PDF
• Convert to Word
• Extract tables
• Extract text
• Fill field name = Vinay
• Merge my last two PDFs
• What is the total amount?

Your original PDF is never changed. I always send a new file."""


def parse_instruction(instruction: str) -> Intent:
    text = instruction.strip()
    lowered = text.lower()

    if lowered in {"help", "menu", "hi", "hello", "start"}:
        return Intent("help")

    replace_match = re.search(
        r"""replace\s+["'](.+?)["']\s+with\s+["'](.+?)["']""",
        text, flags=re.IGNORECASE)
    if replace_match:
        return Intent("replace", replace_match.group(1), replace_match.group(2))

    change_match = re.search(
        r"""(?:change|edit)\s+["'](.+?)["']\s+to\s+["'](.+?)["']""",
        text, flags=re.IGNORECASE)
    if change_match:
        return Intent("replace", change_match.group(1), change_match.group(2))

    fill_match = re.search(
        r"fill\s+(?:field\s+)?(.+?)\s*[:=]\s*(.+)$", text, flags=re.IGNORECASE)
    if fill_match:
        return Intent("fill_field", fill_match.group(1).strip(), fill_match.group(2).strip())

    translate_match = re.search(
        r"translate(?:\s+this(?:\s+pdf|\s+document)?)?\s+(?:to|into)\s+([a-zA-Z ]+)$",
        text, flags=re.IGNORECASE)
    if translate_match:
        return Intent("translate", translate_match.group(1).strip().title())

    page_match = re.search(r"pages?\s+([\d,\-\s]+)", lowered)
    page_selection = page_match.group(1).strip() if page_match else ""

    if any(word in lowered for word in ("remove page", "delete page", "remove pages", "delete pages")):
        return Intent("remove_pages", page_selection)
    if "extract page" in lowered or "keep page" in lowered:
        return Intent("extract_pages", page_selection)
    if "rotate" in lowered:
        degrees_match = re.search(r"(90|180|270)", lowered)
        return Intent("rotate", page_selection or "1",
                      degrees_match.group(1) if degrees_match else "90")
    if "merge" in lowered:
        return Intent("merge")
    if "compress" in lowered or "reduce size" in lowered or "smaller" in lowered:
        return Intent("compress")
    if "word" in lowered or "docx" in lowered:
        return Intent("to_word")
    if "table" in lowered:
        return Intent("extract_tables")
    if "extract text" in lowered or lowered in {"text", "ocr text"}:
        return Intent("extract_text")
    if any(word in lowered for word in ("spelling", "grammar", "proofread", "correct this")):
        return Intent("proofread")
    if any(word in lowered for word in ("summarize", "summarise", "summary", "shorten")):
        return Intent("summarize", text)
    if lowered.endswith("?") or lowered.startswith(
            ("what", "when", "where", "who", "why", "how", "which")):
        return Intent("question", text)
    if "info" in lowered or "details" in lowered:
        return Intent("info")

    return Intent("unknown", text)
