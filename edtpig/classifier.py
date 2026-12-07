"""PII discovery & classification: regex + checksum + column hints + context-bound keywords."""
from __future__ import annotations
import re
from dataclasses import dataclass
from .common import Sens

CATEGORY_LEVEL = {
    "NATIONAL_ID": 3, "FINANCIAL_ACCOUNT": 3, "PAYMENT_CARD": 3, "HEALTH": 3, "DISCIPLINARY": 3,
    "COMPENSATION": 2, "DOB": 2, "PHONE": 2, "EMAIL": 1, "PERSON_NAME": 1,
}
SPAN_CATS = {"NATIONAL_ID", "FINANCIAL_ACCOUNT", "PAYMENT_CARD", "EMAIL", "PHONE", "DOB"}
PATTERNS = {
    "NATIONAL_ID": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "FINANCIAL_ACCOUNT": re.compile(r"\b[A-Z]{2}\d{2}[A-Z]{4}\d{14}\b"),
    "EMAIL": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
    "PHONE": re.compile(r"\+\d{1,2}-\d{3}-\d{3}-\d{4}"),
    "DOB": re.compile(r"(?:DOB|date of birth|born(?: on)?)\W{0,3}\d{4}-\d{2}-\d{2}", re.I),
}
CARD_RE = re.compile(r"\b(?:\d[ -]?){15}\d\b")
AMOUNT_RE = re.compile(r"(?:USD|INR|\$)\s?\d[\d,]*")
COMP_KW = re.compile(r"\b(salary|bonus|compensation|net pay|base pay)\b", re.I)
HEALTH_KW = re.compile(r"\b(medical|diagnosis|surgery|treatment|hospital|sick leave|procedure)\b", re.I)
DISC_KW = re.compile(r"\b(grievance|disciplinary|written warning|investigation|misconduct)\b", re.I)
EMP_ID_RE = re.compile(r"\bE\d{3}\b")
SENT_RE = re.compile(r".*?(?:[.!?](?=\s|$)|$)", re.S)

COLUMN_HINTS = [
    (re.compile(r"national_id|ssn|tax_id"), "NATIONAL_ID"),
    (re.compile(r"iban|bank_account"), "FINANCIAL_ACCOUNT"),
    (re.compile(r"card"), "PAYMENT_CARD"),
    (re.compile(r"salary|bonus|net_pay|compensation"), "COMPENSATION"),
    (re.compile(r"^dob$|birth"), "DOB"),
    (re.compile(r"phone|mobile"), "PHONE"),
    (re.compile(r"email"), "EMAIL"),
    (re.compile(r"(^|_)name$"), "PERSON_NAME"),
    (re.compile(r"leave_note|diagnosis"), "HEALTH"),
]


@dataclass
class Finding:
    category: str
    start: int
    end: int
    method: str
    confidence: float


def luhn_ok(digits: str) -> bool:
    d = [int(c) for c in re.sub(r"\D", "", digits)]
    if len(d) < 13:
        return False
    s = 0
    for i, x in enumerate(reversed(d)):
        if i % 2 == 1:
            x *= 2
            if x > 9:
                x -= 9
        s += x
    return s % 10 == 0


def _sentences(text):
    for m in SENT_RE.finditer(text):
        if m.group().strip():
            yield m.start(), m.end(), m.group()


def detect_text(text: str, names: set[str] | None = None) -> list[Finding]:
    names = names or set()
    out: list[Finding] = []
    for cat, rx in PATTERNS.items():
        for m in rx.finditer(text):
            out.append(Finding(cat, m.start(), m.end(), "regex", 0.95))
    for m in CARD_RE.finditer(text):
        if luhn_ok(m.group()):
            out.append(Finding("PAYMENT_CARD", m.start(), m.end(), "regex+luhn", 0.99))
    name_hits = [n for n in names if n in text]
    for n in name_hits:
        i = text.find(n)
        out.append(Finding("PERSON_NAME", i, i + len(n), "directory", 0.9))
    person_bound = bool(EMP_ID_RE.search(text)) or bool(name_hits)
    for s, e, sent in _sentences(text):
        if COMP_KW.search(sent) and AMOUNT_RE.search(sent):
            out.append(Finding("COMPENSATION", s, e, "keyword+amount", 0.85))
        if person_bound and HEALTH_KW.search(sent):
            out.append(Finding("HEALTH", s, e, "context-bound keyword", 0.8))
        if person_bound and DISC_KW.search(sent):
            out.append(Finding("DISCIPLINARY", s, e, "context-bound keyword", 0.8))
    return out


def categories_of(findings) -> set[str]:
    return {f.category for f in findings}


def level_of(cats) -> int:
    return max([CATEGORY_LEVEL[c] for c in cats] or [0])


def classify_text(text: str, names=None) -> dict:
    f = detect_text(text, names)
    cats = categories_of(f)
    return {"categories": cats, "sensitivity": level_of(cats), "findings": f}


def classify_table(rows: list[dict], sample=50) -> dict:
    """Per-field classification using column-name hints AND value sampling."""
    fields = {}
    if not rows:
        return {"fields": fields, "categories": set(), "sensitivity": 0}
    for col in rows[0].keys():
        cats, evidence = set(), []
        for rx, cat in COLUMN_HINTS:
            if rx.search(col.lower()):
                cats.add(cat)
                evidence.append("column-name")
                break
        vals = [str(r[col]) for r in rows[:sample]]
        for v in vals:
            for c in categories_of(detect_text(v)):
                if c not in ("PERSON_NAME",):
                    cats.add(c)
                    evidence.append("value-sample")
        # free-text leave notes are health-bound by column semantics
        fields[col] = {"categories": sorted(cats), "evidence": sorted(set(evidence))}
    allc = {c for f in fields.values() for c in f["categories"]}
    return {"fields": fields, "categories": allc, "sensitivity": level_of(allc)}


def redact(text: str, findings: list[Finding], allowed: set[str]) -> tuple[str, set[str]]:
    """Replace non-allowed spans. Sentence-level categories blank the whole sentence."""
    removed: set[str] = set()
    spans = []
    for f in findings:
        if f.category in allowed or f.category == "PERSON_NAME":
            continue
        spans.append((f.start, f.end, f.category))
    spans.sort()
    merged = []
    for s, e, c in spans:
        if merged and s < merged[-1][1]:
            ps, pe, pc = merged[-1]
            merged[-1] = (ps, max(pe, e), pc if pc == c else pc + "+" + c)
        else:
            merged.append((s, e, c))
    out, pos = [], 0
    for s, e, c in merged:
        out.append(text[pos:s])
        out.append(f"[REDACTED:{c}]")
        removed.update(c.split("+"))
        pos = e
    out.append(text[pos:])
    return "".join(out), removed
