"""AI document understanding with an honest local fallback.

- Summaries work locally with extractive summarization when no AI key is set.
- Proofreading has a small local correction pass.
- Translation requires an AI key; the service raises a clear error instead
  of pretending to translate.
"""

from __future__ import annotations

import re
from collections import Counter

import httpx

from .config import settings


class AiUnavailableError(RuntimeError):
    pass


async def _chat(system_prompt: str, user_prompt: str) -> str:
    if not settings.ai_configured:
        raise AiUnavailableError(
            "AI is not configured yet. Add AI_API_KEY to the server environment.")
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            f"{settings.ai_base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.ai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.ai_model,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
    if response.status_code >= 400:
        raise AiUnavailableError(
            f"AI provider returned HTTP {response.status_code}. Check AI_API_KEY and AI_MODEL.")
    data = response.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as error:
        raise AiUnavailableError("AI provider returned an unexpected response.") from error


def _clean_document_text(text: str) -> str:
    text = re.sub(r"--- Page \d+ ---", "", text)
    text = text.replace("[No extractable text]", "")
    return re.sub(r"\s+", " ", text).strip()


def extractive_summary(text: str, max_sentences: int = 8) -> str:
    clean = _clean_document_text(text)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if len(s.strip()) > 25]
    if not sentences:
        raise AiUnavailableError(
            "No readable text was found to summarize. This may be a scanned PDF needing OCR.")
    if len(sentences) <= max_sentences:
        return "\n\n".join(sentences)

    words = re.findall(r"[a-zA-Z]{3,}", clean.lower())
    stop_words = {
        "the", "and", "for", "with", "that", "this", "from", "are", "was",
        "were", "has", "have", "will", "can", "all", "any", "its", "into",
    }
    frequencies = Counter(word for word in words if word not in stop_words)

    def score(sentence: str) -> float:
        terms = [w for w in re.findall(r"[a-zA-Z]{3,}", sentence.lower())
                 if w not in stop_words]
        return sum(frequencies[w] for w in terms) / max(1, len(terms))

    ranked = sorted(range(len(sentences)), key=lambda i: score(sentences[i]), reverse=True)
    selected = sorted(ranked[:max_sentences])
    return "\n\n".join(sentences[index] for index in selected)


async def summarize(text: str, instruction: str = "") -> str:
    if settings.ai_configured:
        return await _chat(
            "You summarize documents accurately. Use headings and bullet points. "
            "Never invent facts that are not in the document.",
            f"Instruction: {instruction or 'Summarize this document.'}\n\nDocument:\n{text[:60000]}",
        )
    return extractive_summary(text)


async def translate(text: str, language: str) -> str:
    return await _chat(
        "You are a professional translator. Preserve headings, lists, numbers, "
        "names and meaning. Return only the translated document text.",
        f"Translate this document into {language}:\n\n{text[:60000]}",
    )


_COMMON_CORRECTIONS = {
    r"\bteh\b": "the",
    r"\brecieve\b": "receive",
    r"\badress\b": "address",
    r"\bseperate\b": "separate",
    r"\boccured\b": "occurred",
    r"\bgoverment\b": "government",
    r"\benviroment\b": "environment",
    r"\baccross\b": "across",
    r"\bwithing\b": "within",
    r"\bwich\b": "which",
    r"\bthier\b": "their",
    r"\bdefinately\b": "definitely",
}


def basic_proofread(text: str) -> str:
    corrected = _clean_document_text(text)
    for pattern, replacement in _COMMON_CORRECTIONS.items():
        corrected = re.sub(pattern, replacement, corrected, flags=re.IGNORECASE)
    corrected = re.sub(r"\s+([,.!?;:])", r"\1", corrected)
    corrected = re.sub(r"([.!?])\s+([a-z])",
                       lambda m: f"{m.group(1)} {m.group(2).upper()}", corrected)
    if corrected:
        corrected = corrected[0].upper() + corrected[1:]
    return corrected


async def proofread(text: str) -> str:
    if settings.ai_configured:
        return await _chat(
            "Correct spelling, grammar and punctuation. Preserve the original "
            "meaning, structure, names and numbers. Return only corrected text.",
            text[:60000],
        )
    return basic_proofread(text)


async def answer_question(text: str, question: str) -> str:
    if settings.ai_configured:
        return await _chat(
            "Answer only from the document. If the answer is not present, say so clearly.",
            f"Question: {question}\n\nDocument:\n{text[:60000]}",
        )
    keywords = [w for w in re.findall(r"[a-zA-Z]{3,}", question.lower())
                if w not in {"what", "when", "where", "which", "does", "this", "document"}]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", _clean_document_text(text))]
    matches = [s for s in sentences if any(word in s.lower() for word in keywords)]
    if not matches:
        return "I could not find that information in the document."
    return "\n\n".join(matches[:5])
