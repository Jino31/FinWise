"""Scan module: reads expense screenshots (UPI / bank / food-app lists) and turns them into rows.

Pipeline:  image -> OCR (RapidOCR, runs offline) -> group words into text lines
           -> find date / amount / merchant on each line -> table of expenses.

The parser is heuristic, so the app always shows the result in an editable table.
"""
import io
import re
from datetime import timedelta

import numpy as np
import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
MONTH_RE = "|".join(MONTHS) + "|sept"

# (regex, kind) - tried in order; the first match on a line wins.
DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4}|\d{2})\b"), "dmy"),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s,.-]*({MONTH_RE})[a-z]*\.?(?:[\s,.-]*(\d{{4}}))?\b", re.I), "d_mon"),
    (re.compile(rf"\b({MONTH_RE})[a-z]*\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b", re.I), "mon_d"),
]
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:[AaPp]\.?[Mm]\.?)?")
LONG_ID_RE = re.compile(r"\b\d{8,}\b|\b[A-Z0-9]{12,}\b")
AMOUNT_RE = re.compile(
    r"(?P<cur>₹|(?<![A-Za-z])(?:rs\.?|inr|[Tt?]))?\s*(?P<sign>[-+−])?\s*(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)",
    re.I)
CREDIT_WORDS = re.compile(r"\b(received|credited|credit|refund(?:ed)?|cashback|salary|deposit|reversal)\b", re.I)
SKIP_WORDS = re.compile(r"\b(total|balance|bal|available|limit|statement|page|savings|opening|closing)\b", re.I)
NOISE_WORDS = re.compile(
    r"\b(paid to|payment to|sent to|paid|debited|debit|completed|successful|success|failed|upi|txn|ref(?:erence)?|"
    r"transaction|id|to|at|for|via|dr|cr)\b", re.I)


class OCRUnavailable(RuntimeError):
    """Raised when no OCR engine is installed."""


# ---------------------------------------------------------------- OCR
_ENGINE = None


def _engine():
    global _ENGINE
    if _ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _ENGINE = (RapidOCR(), "old")
        except ImportError:
            try:
                from rapidocr import RapidOCR  # newer package, needed on Python 3.13+
                _ENGINE = (RapidOCR(), "new")
            except ImportError as exc:
                raise OCRUnavailable(
                    "OCR engine not installed. Run: pip install rapidocr-onnxruntime "
                    "(Python 3.13+: pip install rapidocr onnxruntime)") from exc
    return _ENGINE


def ocr_items(image_bytes):
    """Return [(box (4x2 array), text, score)] for one image."""
    from PIL import Image
    engine, kind = _engine()
    img = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
    if kind == "old":
        result, _ = engine(img)
        return [(np.array(b, dtype=float), t, float(s)) for b, t, s in (result or [])]
    out = engine(img)
    if getattr(out, "boxes", None) is None:
        return []
    return [(np.array(b, dtype=float), t, float(s)) for b, t, s in zip(out.boxes, out.txts, out.scores)]


def group_lines(items):
    """Merge OCR words that sit on the same visual row into one text line (left to right)."""
    if not items:
        return []
    rows = sorted(((b[:, 1].mean(), b[:, 0].min(), b[:, 1].max() - b[:, 1].min(), t) for b, t, _ in items))
    med_h = float(np.median([r[2] for r in rows])) or 10.0
    lines, cur, cur_y = [], [], None
    for y, x, _, t in rows:
        if cur_y is None or abs(y - cur_y) <= 0.6 * med_h:
            cur.append((x, t))
            cur_y = y if cur_y is None else (cur_y + y) / 2
        else:
            lines.append(cur)
            cur, cur_y = [(x, t)], y
    lines.append(cur)
    return ["   ".join(t for _, t in sorted(line)) for line in lines]


# ---------------------------------------------------------------- parsing
def find_date(text, default_date):
    """Return (Timestamp or None, text with the date removed)."""
    default = pd.Timestamp(default_date)
    low = text.lower()
    if re.fullmatch(r"\W*today\W*", low):
        return default, ""
    if re.fullmatch(r"\W*yesterday\W*", low):
        return default - timedelta(days=1), ""
    for rx, kind in DATE_PATTERNS:
        m = rx.search(text)
        if not m:
            continue
        try:
            if kind == "ymd":
                y, mo, d = map(int, m.groups())
            elif kind == "dmy":
                d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                y += 2000 if y < 100 else 0
            else:
                g = m.groups()
                d, mon, y = (int(g[0]), g[1], g[2]) if kind == "d_mon" else (int(g[1]), g[0], g[2])
                mo = MONTHS[mon.lower()[:3]]
                y = int(y) if y else default.year
            ts = pd.Timestamp(year=y, month=mo, day=d)
        except (ValueError, KeyError):
            continue
        if ts > default + timedelta(days=1):  # no-year dates like "28 Dec" seen in January belong to last year
            ts = ts - pd.DateOffset(years=1)
        return ts, (text[:m.start()] + " " + text[m.end():]).strip()
    return None, text


def find_amount(text):
    """Return (amount or None, is_credit, text without the amount). Prefers marked / decimal amounts, then the last number."""
    cleaned = LONG_ID_RE.sub(" ", TIME_RE.sub(" ", text))
    cands = []
    for m in AMOUNT_RE.finditer(cleaned):
        raw = m.group("num")
        if len(raw.replace(",", "").split(".")[0]) > 7:
            continue
        ns = m.start("num")
        pre = cleaned[ns - 1] if ns > 0 else " "
        if pre.isalpha() and not m.group("cur"):  # digits glued to a word, e.g. UPI2
            continue
        value = float(raw.replace(",", ""))
        score = (2 if m.group("cur") and m.group("cur") != "?" else 0) + (1 if "." in raw else 0)
        cands.append((score, m.start(), value, m))
    if not cands:
        return None, False, text
    best = max(cands, key=lambda c: (c[0], c[1]))  # best marker score, then right-most
    m = best[3]
    credit = m.group("sign") == "+"
    return best[2], credit, (cleaned[:m.start()] + " " + cleaned[m.end():])


def clean_description(text):
    text = NOISE_WORDS.sub(" ", text)
    text = re.sub(r"[₹|•·>\\\[\]()_=*:;~]+|\s-\s|^\W+|\W+$", " ", text)
    text = re.sub(r"\b\d+\b", " ", text) if re.fullmatch(r"[\d\s.,]*", text) else text
    text = re.sub(r"\s+", " ", text).strip(" -.,")
    return text[:60]


def parse_lines(lines, default_date):
    """Turn text lines into expense rows. Returns (DataFrame[date, description, amount], notes list)."""
    rows, notes = [], []
    current, pending, skipped_credits = None, "", 0
    for line in lines:
        d, no_date = find_date(line, default_date)
        if d is not None:
            current = d
        amount, credit, rest = find_amount(no_date)
        text = clean_description(rest)
        if amount is None:
            if text and re.search(r"[A-Za-z]{3,}", text):
                pending = text
            continue
        if SKIP_WORDS.search(line):
            continue
        if credit or CREDIT_WORDS.search(line):
            skipped_credits += 1
            pending = ""
            continue
        desc = text if re.search(r"[A-Za-z]{2,}", text) else pending
        rows.append({"date": (current or pd.Timestamp(default_date)).strftime("%Y-%m-%d"),
                     "description": desc or "Scanned expense", "amount": round(amount, 2)})
        pending = ""
    if skipped_credits:
        notes.append(f"Ignored {skipped_credits} credit / refund line(s)")
    return pd.DataFrame(rows, columns=["date", "description", "amount"]), notes


def scan_images(images, default_date):
    """images: list of raw image bytes. Returns (DataFrame, raw text lines, notes)."""
    frames, all_lines, notes = [], [], []
    for n, data in enumerate(images, start=1):
        lines = group_lines(ocr_items(data))
        all_lines += [f"[image {n}] {l}" for l in lines]
        df, note = parse_lines(lines, default_date)
        frames.append(df)
        notes += [f"Image {n}: {x}" for x in note]
        if df.empty:
            notes.append(f"Image {n}: no expenses recognised")
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["date", "description", "amount"])
    return out, all_lines, notes
