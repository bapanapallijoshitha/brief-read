from __future__ import annotations

import re
from typing import Optional
from .schemas import LanguageNotice, MAX_REPLY_LENGTH, MAX_REQUEST_LENGTH

# Strip C0/C1 control characters except \n, \r, \t
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")

_ENGLISH_COMMON_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "build", "by", "can", "client",
    "content", "create", "design", "do", "for", "from", "have", "i", "if", "in",
    "is", "it", "make", "need", "new", "no", "not", "of", "on", "or", "our",
    "page", "pages", "please", "project", "site", "so", "that", "the", "this",
    "to", "want", "we", "website", "app", "with", "without", "you", "your",
}

_TRANSLIT_LEXICON_WORDS = {
    "jaldi", "chahiye", "chaheye", "kitne", "ketne", "nahi", "nhi", "shayad",
    "hume", "humko", "mera", "meri", "banana", "banwana", "rupaye", "rupaiye",
    "kavali", "twaraga", "ventane", "vaddu", "vaddhu", "oddu", "akkarledu",
    "cheyandi", "naku", "maku", "enni", "inni", "okavela", "velu",
}


def normalize_text(raw: str, max_len: int = MAX_REQUEST_LENGTH) -> str:
    """Clean control characters and normalize line endings while preserving wording."""
    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = cleaned.strip()
    if len(cleaned) > max_len:
        raise ValueError(f"Input exceeds maximum length of {max_len} characters.")
    return cleaned


def normalize_optional_text(
    raw: Optional[str], max_len: int = MAX_REPLY_LENGTH
) -> Optional[str]:
    if raw is None:
        return None
    cleaned = normalize_text(raw, max_len=max_len)
    return cleaned if cleaned else None


def detect_language_notice(text: str) -> LanguageNotice:
    """Detect non-English or heavily non-ASCII inputs and emit an honest low-confidence notice."""
    if not text:
        return LanguageNotice()

    alpha_chars = [ch for ch in text if ch.isalpha()]
    if not alpha_chars:
        return LanguageNotice(
            is_english_likely=False,
            confidence="low",
            message=(
                "Input has almost no alphabetic text. BriefReady supports English requests best; "
                "please review every label manually."
            ),
        )

    ascii_alpha = sum(1 for ch in alpha_chars if "a" <= ch.lower() <= "z")
    ascii_ratio = ascii_alpha / len(alpha_chars)

    words = re.findall(r"[a-zA-Z']+", text.lower())
    common_hits = sum(1 for w in words if w in _ENGLISH_COMMON_WORDS)
    translit_hits = sum(1 for w in words if w in _TRANSLIT_LEXICON_WORDS)

    if ascii_ratio < 0.75:
        return LanguageNotice(
            is_english_likely=False,
            confidence="low",
            message=(
                "Non-English or mixed-script text detected. BriefReady's rule engine is calibrated "
                "for English requests, so results are marked low-confidence — please review and edit."
            ),
        )

    if translit_hits >= 2 and (translit_hits >= common_hits or (len(words) > 0 and translit_hits / len(words) >= 0.2)):
        return LanguageNotice(
            is_english_likely=False,
            confidence="low",
            message=(
                "Mostly non-English / transliterated wording detected (e.g. Hinglish/Telugu). "
                "Common terms are matched by rules and other details go through verification — please review all labels."
            ),
        )

    if len(words) >= 8 and common_hits == 0:
        return LanguageNotice(
            is_english_likely=False,
            confidence="low",
            message=(
                "Text may not be in English (or uses unusual phrasing). BriefReady works best on "
                "English requests; verify all labels before sending."
            ),
        )

    return LanguageNotice(is_english_likely=True, confidence="high", message=None)
