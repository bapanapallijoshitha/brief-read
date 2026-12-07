from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class SpeakerTurn:
    turn_index: int
    speaker: Optional[str]
    start: int
    end: int
    is_quoted: bool = False


@dataclass
class PreprocessedText:
    original_text: str
    masked_text: str  # Exact same length as original_text; headers/signatures/boilerplate replaced with spaces
    turns: List[SpeakerTurn] = field(default_factory=list)
    detected_formats: List[str] = field(default_factory=list)
    has_quoted_lines: bool = False
    has_signature_or_disclaimer: bool = False
    has_forwarded_header: bool = False
    has_whatsapp_format: bool = False

    def speaker_for_span(self, start: int, end: int) -> Tuple[Optional[str], Optional[int], bool]:
        """Return (speaker, turn_index, is_quoted) enclosing [start, end]."""
        for t in self.turns:
            if t.start <= start and end <= t.end:
                return t.speaker, t.turn_index, t.is_quoted
        for t in self.turns:
            if not (end <= t.start or t.end <= start):
                return t.speaker, t.turn_index, t.is_quoted
        return None, None, False


# WhatsApp export line: "12/05/26, 10:32 - Name: message" or "[12/05/2026, 10:32:00 AM] Name: message"
_WHATSAPP_LINE_RE = re.compile(
    r"^(\[?\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?\]?\s*(?:[-–]\s*)?([^:\n]{1,50}):\s*)"
)

# Quoted reply marker line: "> ..." or ">> ..."
_QUOTED_LINE_RE = re.compile(r"^((?:>\s*)+)")

# Email attribution header: "On Mon, 12 May 2026 at 10:30, Client Name <email> wrote:"
_ON_WROTE_RE = re.compile(
    r"^On\s+.+?\b(?:wrote|sent)\s*:\s*$",
    re.IGNORECASE,
)
_ON_WROTE_SPEAKER_RE = re.compile(
    r",\s*([A-Z][A-Za-z.' -]{1,45}?)(?:\s*<[^>\n]+>)?\s+wrote\s*:",
    re.IGNORECASE,
)

# Forwarded message divider or email headers
_FORWARDED_DIVIDER_RE = re.compile(
    r"^(?:-{3,}\s*Forwarded message\s*-{3,}|Begin forwarded message\s*:|_{5,}|-{5,}\s*Original Message\s*-{5,})\s*$",
    re.IGNORECASE,
)
_EMAIL_HEADER_LINE_RE = re.compile(
    r"^(?:From|Sent|Date|To|Cc|Subject|Reply-To)\s*:\s*.+$",
    re.IGNORECASE,
)

# Signatures & legal disclaimers (start of signature block to end of message/section)
_SIGNATURE_START_RE = re.compile(
    r"^(?:--\s*$|Sent from my (?:iPhone|iPad|Android|Galaxy|Pixel|Mobile)|Get Outlook for (?:iOS|Android)|Best\s+regards,?\s*$|Kind\s+regards,?\s*$|Warm\s+regards,?\s*$|Thanks\s*(?:&|and)\s*regards,?\s*$)",
    re.IGNORECASE,
)
_DISCLAIMER_RE = re.compile(
    r"^(?:CONFIDENTIALITY NOTICE|DISCLAIMER\s*:|This email and any (?:files|attachments)|Please consider the environment before printing)",
    re.IGNORECASE,
)

# Plain transcript turns when multi-line speaker prefixes appear (avoid confusing field labels)
_NON_SPEAKER_LABELS = {
    "budget",
    "deadline",
    "timeline",
    "scope",
    "pages",
    "features",
    "style",
    "revisions",
    "content",
    "platform",
    "stack",
    "hosting",
    "target audience",
    "audience",
    "note",
    "summary",
    "subject",
    "from",
    "to",
    "cc",
    "date",
    "sent",
    "reference",
    "references",
    "deliverables",
}
_GENERIC_SPEAKER_RE = re.compile(r"^(([A-Z][A-Za-z0-9 .'-]{1,28}):\s+)")


def preprocess_text(text: str) -> PreprocessedText:
    """
    Recognise real-world formatting (email quotes, signatures/disclaimers, forwarded headers,
    WhatsApp exports, multi-speaker turns) while keeping EXACT character offsets of text.
    """
    if not text:
        return PreprocessedText(original_text="", masked_text="")

    chars = list(text)
    turns: List[SpeakerTurn] = []
    formats: List[str] = []

    has_quoted = False
    has_sig = False
    has_fwd = False
    has_wa = False

    def _mask_range(s: int, e: int) -> None:
        for i in range(s, e):
            if chars[i] != "\n":
                chars[i] = " "

    lines = text.splitlines(keepends=True)
    # Count candidate plain speakers first so single lines like "Goal: sales" aren't misread as chat turns
    plain_speaker_hits = 0
    for ln in lines:
        m_gen = _GENERIC_SPEAKER_RE.match(ln.rstrip("\r\n"))
        if m_gen and m_gen.group(2).strip().lower() not in _NON_SPEAKER_LABELS:
            plain_speaker_hits += 1
    allow_plain_speakers = plain_speaker_hits >= 2

    offset = 0
    in_signature = False
    current_speaker: Optional[str] = None
    quoted_attribution_speaker: Optional[str] = None
    turn_counter = 0

    for line_with_end in lines:
        line_len = len(line_with_end)
        line = line_with_end.rstrip("\r\n")
        line_end = offset + len(line)

        if in_signature:
            # Stop masking signature if a new explicit WhatsApp / On-wrote / Forwarded header starts later
            if _WHATSAPP_LINE_RE.match(line) or _ON_WROTE_RE.match(line) or _FORWARDED_DIVIDER_RE.match(line):
                in_signature = False
            else:
                _mask_range(offset, line_end)
                offset += line_len
                continue

        # 1. Forwarded / Original message dividers & email header lines
        if _FORWARDED_DIVIDER_RE.match(line):
            has_fwd = True
            _mask_range(offset, line_end)
            offset += line_len
            continue

        if _EMAIL_HEADER_LINE_RE.match(line):
            has_fwd = True
            _mask_range(offset, line_end)
            # Capture From: Name as speaker fallback if present
            m_from = re.match(r"^From\s*:\s*([^<\n]+)", line, re.IGNORECASE)
            if m_from:
                cand = m_from.group(1).strip().strip('"')
                if cand:
                    current_speaker = cand
            offset += line_len
            continue

        # 2. "On ... wrote:" email attribution line
        if _ON_WROTE_RE.match(line):
            has_quoted = True
            m_sp = _ON_WROTE_SPEAKER_RE.search(line)
            if m_sp:
                quoted_attribution_speaker = m_sp.group(1).strip()
            _mask_range(offset, line_end)
            offset += line_len
            continue

        # 3. Disclaimers & Signatures
        if _DISCLAIMER_RE.match(line) or _SIGNATURE_START_RE.match(line):
            has_sig = True
            in_signature = True
            _mask_range(offset, line_end)
            offset += line_len
            continue

        # 4. WhatsApp line prefix: "12/05/26, 10:32 - Name: message"
        m_wa = _WHATSAPP_LINE_RE.match(line)
        if m_wa:
            has_wa = True
            prefix = m_wa.group(1)
            speaker = m_wa.group(2).strip()
            _mask_range(offset, offset + len(prefix))
            current_speaker = speaker
            body_start = offset + len(prefix)
            if body_start < line_end:
                turn_counter += 1
                turns.append(
                    SpeakerTurn(
                        turn_index=turn_counter,
                        speaker=speaker,
                        start=body_start,
                        end=line_end,
                        is_quoted=False,
                    )
                )
            offset += line_len
            continue

        # 5. Quoted email lines ("> ...")
        m_q = _QUOTED_LINE_RE.match(line)
        if m_q:
            has_quoted = True
            marker = m_q.group(1)
            _mask_range(offset, offset + len(marker))
            body_start = offset + len(marker)
            sp = quoted_attribution_speaker or current_speaker
            if body_start < line_end:
                turn_counter += 1
                turns.append(
                    SpeakerTurn(
                        turn_index=0,  # quoted lines are chronologically earlier than unquoted reply turns
                        speaker=sp,
                        start=body_start,
                        end=line_end,
                        is_quoted=True,
                    )
                )
            offset += line_len
            continue

        # 6. Plain multi-speaker transcript turn ("Client: ...")
        if allow_plain_speakers:
            m_gen = _GENERIC_SPEAKER_RE.match(line)
            if m_gen and m_gen.group(2).strip().lower() not in _NON_SPEAKER_LABELS:
                prefix = m_gen.group(1)
                speaker = m_gen.group(2).strip()
                _mask_range(offset, offset + len(prefix))
                current_speaker = speaker
                body_start = offset + len(prefix)
                if body_start < line_end:
                    turn_counter += 1
                    turns.append(
                        SpeakerTurn(
                            turn_index=turn_counter,
                            speaker=speaker,
                            start=body_start,
                            end=line_end,
                            is_quoted=False,
                        )
                    )
                offset += line_len
                continue

        # Regular content line belonging to current turn / speaker
        if line.strip():
            # Unquoted text after email header starts a fresh later turn if current turn was quoted or unassigned
            turn_counter += 1
            turns.append(
                SpeakerTurn(
                    turn_index=turn_counter,
                    speaker=current_speaker,
                    start=offset,
                    end=line_end,
                    is_quoted=False,
                )
            )
        offset += line_len

    if has_wa:
        formats.append("whatsapp")
    if has_quoted:
        formats.append("email_quote")
    if has_fwd:
        formats.append("forwarded")
    if has_sig:
        formats.append("signature")

    return PreprocessedText(
        original_text=text,
        masked_text="".join(chars),
        turns=turns,
        detected_formats=formats,
        has_quoted_lines=has_quoted,
        has_signature_or_disclaimer=has_sig,
        has_forwarded_header=has_fwd,
        has_whatsapp_format=has_wa,
    )
