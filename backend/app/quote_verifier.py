from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import List, Literal, Optional, Set, Tuple
from .schemas import QuoteSource, QuoteSpan

_TRANSLATION = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
})

_WS_RE = re.compile(r"\s+")
_WORD_SPAN_RE = re.compile(r"[\w$€£₹]+(?:[.,'-][\w]+)*")
_THOUSAND_COMMA_RE = re.compile(r"(?<=\d),(?=\d)")
_NUMBER_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?")
_CURRENCY_TOKEN_RE = re.compile(
    r"([$€£₹]|\b(?:usd|inr|eur|gbp|rs|rupees?|rupaye|rupaiye|dollars?|euros?|pounds?|lakh|lakhs|crore|thousand|million)\b|(?<=\d)[kKmM]\b)",
    re.IGNORECASE,
)
_DATE_UNIT_RE = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|"
    r"mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?|"
    r"tomorrow|today|days?|weeks?|months?|years?|quarter|q[1-4])\b",
    re.IGNORECASE,
)

_MONTH_CANON = {
    "january": "jan", "february": "feb", "march": "mar", "april": "apr", "june": "jun",
    "july": "jul", "august": "aug", "september": "sep", "sept": "sep",
    "october": "oct", "november": "nov", "december": "dec",
}
_WEEKDAY_CANON = {
    "monday": "mon", "tuesday": "tue", "wednesday": "wed", "thursday": "thu",
    "friday": "fri", "saturday": "sat", "sunday": "sun",
}

FUZZY_MATCH_THRESHOLD = 0.82


def _strict_token_signature(raw: str) -> Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]]:
    """Extract digits, currency markers, and date tokens for strict equality checks during fuzzy matching."""
    norm = unicodedata.normalize("NFKC", raw).translate(_TRANSLATION)
    num_clean = _THOUSAND_COMMA_RE.sub("", norm)
    digits = tuple(_NUMBER_TOKEN_RE.findall(num_clean))

    currencies: List[str] = []
    for m in _CURRENCY_TOKEN_RE.finditer(norm):
        tok = m.group(0).lower().rstrip("s")
        if tok in ("rs.", "rs"):
            tok = "rs"
        currencies.append(tok)

    date_tokens: List[str] = []
    for m in _DATE_UNIT_RE.finditer(norm):
        tok = m.group(0).lower()
        tok = _MONTH_CANON.get(tok, _WEEKDAY_CANON.get(tok, tok))
        if tok in ("days", "weeks", "months", "years"):
            tok = tok[:-1]
        date_tokens.append(tok)

    return digits, tuple(currencies), tuple(date_tokens)


def _strip_punct_for_fuzzy(raw: str) -> str:
    norm = unicodedata.normalize("NFKC", raw).translate(_TRANSLATION).lower()
    norm = _THOUSAND_COMMA_RE.sub("", norm)
    cleaned = re.sub(r"[^a-z0-9$€£₹\s]+", " ", norm)
    return _WS_RE.sub(" ", cleaned).strip()


def _find_fuzzy_quote_span(
    quote: str,
    text: str,
    source: QuoteSource,
    used_ranges: Optional[Set[Tuple[QuoteSource, int, int]]] = None,
    threshold: float = FUZZY_MATCH_THRESHOLD,
) -> Optional[QuoteSpan]:
    """
    Bounded fuzzy fallback tolerating whitespace, punctuation, and minor wording tweaks ONLY
    when digits, currency markers, and date/time tokens match strictly identically.
    """
    q_stripped = _strip_punct_for_fuzzy(quote)
    q_words = q_stripped.split()
    if len(q_words) < 2 or len(q_stripped) < 6:
        return None

    q_sig = _strict_token_signature(quote)
    best_score = 0.0
    best_span: Optional[QuoteSpan] = None

    # Scan line/sentence segments so fuzzy windows never cross newline/sentence boundaries
    for seg_match in re.finditer(r"[^\n.!?;]+", text):
        seg_start = seg_match.start()
        seg_text = seg_match.group(0)
        tokens = [(m.group(0), seg_start + m.start(), seg_start + m.end()) for m in _WORD_SPAN_RE.finditer(seg_text)]
        if len(tokens) < 2:
            continue

        min_w = max(2, len(q_words) - 2)
        max_w = min(len(tokens), len(q_words) + 3)
        for i in range(len(tokens)):
            for wlen in range(min_w, max_w + 1):
                if i + wlen > len(tokens):
                    break
                orig_start = tokens[i][1]
                orig_end = tokens[i + wlen - 1][2]
                if used_ranges and (source, orig_start, orig_end) in used_ranges:
                    continue
                cand_raw = text[orig_start:orig_end]
                if _strict_token_signature(cand_raw) != q_sig:
                    continue
                cand_stripped = _strip_punct_for_fuzzy(cand_raw)
                if not cand_stripped:
                    continue
                ratio = SequenceMatcher(None, q_stripped, cand_stripped).ratio()
                if ratio >= threshold and ratio > best_score:
                    best_score = ratio
                    best_span = QuoteSpan(
                        start=orig_start,
                        end=orig_end,
                        source=source,
                        text=cand_raw,
                    )

    return best_span


def _build_norm_index(text: str) -> Tuple[str, List[int]]:
    """Build a lowercase NFKC whitespace-collapsed string plus a map to original indices."""
    norm_chars: List[str] = []
    orig_indices: List[int] = []
    prev_space = True

    for idx, raw_ch in enumerate(text):
        nfkc = unicodedata.normalize("NFKC", raw_ch).translate(_TRANSLATION)
        for sub_ch in nfkc:
            if sub_ch.isspace():
                if not prev_space:
                    norm_chars.append(" ")
                    orig_indices.append(idx)
                    prev_space = True
            else:
                for lower_ch in sub_ch.lower():
                    norm_chars.append(lower_ch)
                    orig_indices.append(idx)
                prev_space = False

    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        orig_indices.pop()

    return "".join(norm_chars), orig_indices


def _normalize_quote(quote: str) -> str:
    q = unicodedata.normalize("NFKC", quote).translate(_TRANSLATION).strip()
    q = _WS_RE.sub(" ", q)
    return q.lower()


def find_all_quote_spans(
    quote: str,
    text: str,
    source: QuoteSource,
) -> List[QuoteSpan]:
    """Find all verbatim occurrences of quote in text."""
    if not quote or not text:
        return []

    norm_quote = _normalize_quote(quote)
    if len(norm_quote) < 2 or not any(ch.isalnum() for ch in norm_quote):
        return []

    norm_text, index_map = _build_norm_index(text)
    if not norm_text:
        return []

    spans: List[QuoteSpan] = []
    pos = norm_text.find(norm_quote)
    while pos != -1:
        end_pos = pos + len(norm_quote) - 1
        orig_start = index_map[pos]
        orig_end = index_map[end_pos] + 1

        left_ok = (
            orig_start == 0
            or not norm_quote[0].isalnum()
            or not text[orig_start - 1].isalnum()
        )
        if left_ok and norm_quote[0].isdigit() and orig_start >= 2 and text[orig_start - 1] in (",", ".") and text[orig_start - 2].isdigit():
            left_ok = False
        right_ok = (
            orig_end >= len(text)
            or not norm_quote[-1].isalnum()
            or not text[orig_end].isalnum()
        )
        if right_ok and norm_quote[-1].isdigit() and orig_end + 1 < len(text) and text[orig_end] in (",", ".") and text[orig_end + 1].isdigit():
            right_ok = False
        if left_ok and right_ok:
            spans.append(
                QuoteSpan(
                    start=orig_start,
                    end=orig_end,
                    source=source,
                    text=text[orig_start:orig_end],
                )
            )
        pos = norm_text.find(norm_quote, pos + 1)

    return spans


def find_quote_span(
    quote: str,
    text: str,
    source: QuoteSource,
    used_ranges: Optional[Set[Tuple[QuoteSource, int, int]]] = None,
    allow_fuzzy: bool = True,
) -> Optional[QuoteSpan]:
    """Find first unused verbatim occurrence of quote in text, with strict fuzzy fallback."""
    spans = find_all_quote_spans(quote, text, source)
    if spans:
        if used_ranges:
            for sp in spans:
                if (source, sp.start, sp.end) not in used_ranges:
                    return sp
        return spans[0]
    if allow_fuzzy:
        return _find_fuzzy_quote_span(quote, text, source, used_ranges=used_ranges)
    return None


def verify_quote_with_match_type(
    quote: Optional[str],
    request_text: str,
    reply_text: Optional[str] = None,
    prefer_source: Optional[QuoteSource] = None,
    used_ranges: Optional[Set[Tuple[QuoteSource, int, int]]] = None,
    named_sources: Optional[List[Tuple[QuoteSource, str]]] = None,
    allow_fuzzy: bool = True,
) -> Tuple[Optional[QuoteSpan], Literal["exact", "fuzzy", "none"]]:
    """
    Verify quote within a single source message and return (QuoteSpan | None, match_type).
    Exact match returns 'exact'; fuzzy fallback returns 'fuzzy' (for review only, never Confirmed).
    """
    if not quote:
        return None, "none"

    if named_sources is not None:
        order = list(named_sources)
        if prefer_source:
            order.sort(key=lambda pair: 0 if pair[0] == prefer_source else 1)
    else:
        order = (
            [("reply", reply_text), ("request", request_text)]
            if prefer_source == "reply"
            else [("request", request_text), ("reply", reply_text)]
        )

    for src, txt in order:
        if txt:
            span = find_quote_span(
                quote, txt, src, used_ranges=used_ranges, allow_fuzzy=False
            )
            if span is not None:
                return span, "exact"
    if allow_fuzzy:
        for src, txt in order:
            if txt:
                span = find_quote_span(
                    quote, txt, src, used_ranges=used_ranges, allow_fuzzy=True
                )
                if span is not None:
                    return span, "fuzzy"
    return None, "none"


def verify_quote(
    quote: Optional[str],
    request_text: str,
    reply_text: Optional[str] = None,
    prefer_source: Optional[QuoteSource] = None,
    used_ranges: Optional[Set[Tuple[QuoteSource, int, int]]] = None,
    named_sources: Optional[List[Tuple[QuoteSource, str]]] = None,
    allow_fuzzy: bool = True,
) -> Optional[QuoteSpan]:
    """Verify that quote exists verbatim (or passes strict fuzzy match) within a single source message."""
    span, _ = verify_quote_with_match_type(
        quote,
        request_text,
        reply_text=reply_text,
        prefer_source=prefer_source,
        used_ranges=used_ranges,
        named_sources=named_sources,
        allow_fuzzy=allow_fuzzy,
    )
    return span
