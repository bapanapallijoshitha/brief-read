from __future__ import annotations

import datetime
import re
from typing import Optional, Tuple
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


_RANGE_SEP_RE = re.compile(r"\s*(?:-|–|—|\bto\b|\band\b)\s*", re.IGNORECASE)
_DURATION_NORM_RE = re.compile(r"\b(\d+)[-\s]+(?:business\s+)?(days?|weeks?|months?)\b", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_SLASH_FULL_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_DMY_MONTH_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:,?\s+(\d{4}))?\b",
    re.IGNORECASE,
)
_MDY_MONTH_RE = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b",
    re.IGNORECASE,
)
_WEEKDAY_NORM_RE = re.compile(
    r"\b(?:(this|next)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.IGNORECASE,
)

_MONTH_NUMS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_WEEKDAY_NUMS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def _fmt_amount(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return f"{int(round(val)):,}"
    return f"{val:,.2f}"


def _detect_currency_code(text: str) -> Optional[str]:
    low = text.lower()
    if "$" in text or re.search(r"\b(?:usd|dollars?)\b", low):
        return "USD"
    if "₹" in text or re.search(r"\b(?:rs\.?|inr|rupees?|rupaye|rupaiye)\b", low):
        return "INR"
    if "€" in text or re.search(r"\b(?:eur|euros?)\b", low):
        return "EUR"
    if "£" in text or re.search(r"\b(?:gbp|pounds?)\b", low):
        return "GBP"
    return None


def _parse_single_currency(part: str) -> Optional[float]:
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*([kKmM])?", part)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    suffix = (m.group(2) or "").lower()
    if suffix == "k":
        val *= 1000.0
    elif suffix == "m":
        val *= 1_000_000.0
    low = part.lower()
    if "crore" in low:
        val *= 10_000_000.0
    elif "lakh" in low:
        val *= 100_000.0
    elif "thousand" in low or "velu" in low:
        val *= 1000.0
    return val


def normalize_currency_info(text: Optional[str]) -> Tuple[Optional[float], Optional[str], Optional[str]]:
    """Normalize currency phrases ('50k', 'Rs 50,000', '$500', '$500-$1k') into (amount, currency_code, display)."""
    if not text or not text.strip():
        return None, None, None
    raw = text.strip()
    currency = _detect_currency_code(raw)
    parts = [p.strip() for p in _RANGE_SEP_RE.split(raw) if p.strip()]
    amounts = [a for a in (_parse_single_currency(p) for p in parts[:2]) if a is not None]
    if not amounts:
        return None, None, None

    if len(amounts) == 2:
        lo, hi = amounts[0], amounts[1]
        prefix = f"{currency} " if currency else ""
        suffix = "" if currency else " (currency unspecified)"
        return lo, currency, f"{prefix}{_fmt_amount(lo)} - {_fmt_amount(hi)}{suffix}"

    amt = amounts[0]
    if currency:
        return amt, currency, f"{currency} {_fmt_amount(amt)}"
    return amt, None, f"{_fmt_amount(amt)} (currency unspecified)"


def normalize_date_info(
    text: Optional[str],
    reference_date: Optional[datetime.date] = None,
) -> Tuple[Optional[float], Optional[str], Optional[str]]:
    """
    Normalize explicit dates and durations ('20 December', 'in 2 weeks').
    Relative phrases without an explicit reference_date (e.g. 'next Friday', 'ASAP') keep 'date not resolved'.
    """
    if not text or not text.strip():
        return None, None, None

    raw = text.strip()
    low = raw.lower()
    ref = reference_date or datetime.date.today()

    m_dur = _DURATION_NORM_RE.search(low)
    if m_dur:
        n = int(m_dur.group(1))
        unit = m_dur.group(2).lower()
        days = n * (30 if "month" in unit else 7 if "week" in unit else 1)
        return float(days), "days", f"{days} days duration"

    m_iso = _ISO_DATE_RE.search(raw)
    if m_iso:
        try:
            dt = datetime.date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
            return None, "date", dt.isoformat()
        except ValueError:
            pass

    m_dmy = _DMY_MONTH_RE.search(raw)
    if m_dmy:
        day = int(m_dmy.group(1))
        mon = _MONTH_NUMS.get(m_dmy.group(2).lower())
        yr = int(m_dmy.group(3)) if m_dmy.group(3) else ref.year
        if mon:
            try:
                dt = datetime.date(yr, mon, day)
                if not m_dmy.group(3) and dt < ref - datetime.timedelta(days=30):
                    dt = datetime.date(yr + 1, mon, day)
                return None, "date", dt.isoformat()
            except ValueError:
                pass

    m_mdy = _MDY_MONTH_RE.search(raw)
    if m_mdy:
        mon = _MONTH_NUMS.get(m_mdy.group(1).lower())
        day = int(m_mdy.group(2))
        yr = int(m_mdy.group(3)) if m_mdy.group(3) else ref.year
        if mon:
            try:
                dt = datetime.date(yr, mon, day)
                if not m_mdy.group(3) and dt < ref - datetime.timedelta(days=30):
                    dt = datetime.date(yr + 1, mon, day)
                return None, "date", dt.isoformat()
            except ValueError:
                pass

    m_slash = _SLASH_FULL_DATE_RE.search(raw)
    if m_slash:
        a, b, yr = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
        try:
            if a > 12 and 1 <= b <= 12:
                return None, "date", datetime.date(yr, b, a).isoformat()
            if b > 12 and 1 <= a <= 12:
                return None, "date", datetime.date(yr, a, b).isoformat()
        except ValueError:
            pass

    # Relative dates: only resolve to an exact calendar date if caller explicitly supplied reference_date;
    # otherwise never guess an anchor date and report 'date not resolved'.
    if reference_date is None:
        return None, "unresolved_date", "date not resolved"

    if "tomorrow" in low:
        return 1.0, "days", (ref + datetime.timedelta(days=1)).isoformat()

    m_wk = _WEEKDAY_NORM_RE.search(low)
    if m_wk:
        qual = (m_wk.group(1) or "").lower()
        target_wd = _WEEKDAY_NUMS[m_wk.group(2).lower()]
        delta = (target_wd - ref.weekday()) % 7
        if delta == 0:
            delta = 7
        elif qual == "next" and target_wd > ref.weekday():
            delta += 7
        dt = ref + datetime.timedelta(days=delta)
        return float(delta), "days", dt.isoformat()

    if "next week" in low:
        dt = ref + datetime.timedelta(days=7)
        return 7.0, "days", f"~7 days ({dt.isoformat()})"

    if "next month" in low:
        dt = ref + datetime.timedelta(days=30)
        return 30.0, "days", f"~30 days ({dt.isoformat()})"

    if "end of" in low and "week" in low:
        delta = max(1, 4 - ref.weekday()) if ref.weekday() <= 4 else (4 - ref.weekday()) % 7
        dt = ref + datetime.timedelta(days=delta)
        return float(delta), "days", dt.isoformat()

    if "end of" in low and "month" in low:
        if ref.month == 12:
            dt = datetime.date(ref.year, 12, 31)
        else:
            dt = datetime.date(ref.year, ref.month + 1, 1) - datetime.timedelta(days=1)
        return None, "date", dt.isoformat()

    return None, "unresolved_date", "date not resolved"
