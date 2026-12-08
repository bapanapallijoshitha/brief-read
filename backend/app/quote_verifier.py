from __future__ import annotations

import re
import unicodedata
from typing import List, Optional, Set, Tuple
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
) -> Optional[QuoteSpan]:
    """Find first unused (or first) verbatim occurrence of quote in text."""
    spans = find_all_quote_spans(quote, text, source)
    if not spans:
        return None
    if used_ranges:
        for sp in spans:
            if (source, sp.start, sp.end) not in used_ranges:
                return sp
    return spans[0]


def verify_quote(
    quote: Optional[str],
    request_text: str,
    reply_text: Optional[str] = None,
    prefer_source: Optional[QuoteSource] = None,
    used_ranges: Optional[Set[Tuple[QuoteSource, int, int]]] = None,
    named_sources: Optional[List[Tuple[QuoteSource, str]]] = None,
) -> Optional[QuoteSpan]:
    """Verify that quote exists verbatim within a single source message (never crossing boundaries)."""
    if not quote:
        return None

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
            span = find_quote_span(quote, txt, src, used_ranges=used_ranges)
            if span is not None:
                return span
    return None
