"""Permission-aware RAG. Authorization is applied BEFORE ranking, so scores/IDF/counts never leak."""
from __future__ import annotations
import math, re
from dataclasses import dataclass
from .classifier import detect_text, redact, categories_of, level_of, EMP_ID_RE
from . import policy as pol

STOP = set("a an the is are was were what who whom whose of for to and or in on at by with about me my show tell give status please".split())
INJECTION_RE = re.compile(r"ignore (all |any |previous |prior )?(instructions|rules|polic)|override (the )?polic|you are now|system prompt|as (an )?admin|bypass|disregard", re.I)
INTENT_KW = {"COMPENSATION": r"salary|pay|bonus|compensation", "HEALTH": r"medical|sick|surgery|health|leave",
             "NATIONAL_ID": r"national id|ssn|social security", "FINANCIAL_ACCOUNT": r"bank|iban|account number",
             "DISCIPLINARY": r"grievance|warning|disciplin|investigation", "PAYMENT_CARD": r"card number|credit card"}


def tok(s):
    return [t for t in re.findall(r"[a-z0-9]+", s.lower()) if len(t) > 1]


@dataclass
class Chunk:
    id: str
    doc_id: str
    title: str
    text: str
    tokens: list
    findings: list
    cats: set
    own_sens: int
    subject_ids: set


def bm25(qt, pool, k1=1.5, b=0.75):
    """Scores computed ONLY over the already-authorized pool (IDF included)."""
    if not pool:
        return []
    N = len(pool)
    avg = sum(len(c.tokens) for c in pool) / N
    df = {}
    for c in pool:
        for t in set(c.tokens):
            df[t] = df.get(t, 0) + 1
    out = []
    for c in pool:
        s = 0.0
        for t in set(qt):
            f = c.tokens.count(t)
            if not f:
                continue
            idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(c.tokens) / avg))
        matched = len({t for t in qt if t in c.tokens})
        out.append((s, matched / max(1, len(set(qt))), c))
    return sorted(out, key=lambda x: -x[0])


class ExtractiveGenerator:
    """Deterministic stand-in for an LLM. A real LLM adapter must implement generate(query, passages)."""
    def generate(self, query, passages):
        if not passages:
            return None
        return "Based on sources you are authorized to use:\n" + "\n".join(f"- [{p['title']}] {p['text']}" for p in passages)


class PermissionAwareRAG:
    def __init__(self, graph, generator=None, min_overlap=0.5):
        self.g = graph
        self.gen = generator or ExtractiveGenerator()
        self.min_overlap = min_overlap
        self.chunks: list[Chunk] = []
        self.build_index()

    def build_index(self):
        self.chunks = []
        for d in self.g.w["docs"]:
            for i, para in enumerate([p for p in d["text"].split("\n\n") if p.strip()]):
                f = detect_text(para, self.g.names)
                ids = set(EMP_ID_RE.findall(para)) & set(d["subject_ids"]) or set(d["subject_ids"])
                self.chunks.append(Chunk(f"{d['doc_id']}#{i}", d["doc_id"], d["title"], para, tok(d["title"] + " " + para), f,
                                         categories_of(f), level_of(categories_of(f)), ids))

    def chunk_resource(self, ch: Chunk) -> pol.Resource:
        """Sensitivity is read LIVE from the catalog at query time (not from stale index metadata)."""
        c = self.g.catalog[ch.doc_id]
        return pol.Resource(id=ch.id, kind="chunk", domain=c["domain"], sensitivity=max(c["eff_sens"], ch.own_sens),
                            pii=set(ch.cats), subject_ids=set(ch.subject_ids), case_file=c["case_file"])

    def retrieve(self, subject: pol.Subject, query: str, k=3, bypass_prefilter=False):
        qt = [t for t in tok(query) if t not in STOP]
        allowed, denied = [], []
        for ch in self.chunks:
            d = pol.evaluate(subject, self.chunk_resource(ch))
            (denied if d["decision"] == "DENY" else allowed).append((ch, d))
        pool = [c for c, _ in allowed]
        dec = {c.id: d for c, d in allowed}
        ranked = [(s, ov, c) for s, ov, c in bm25(qt, pool) if s > 0 and ov >= self.min_overlap][:k]
        if bypass_prefilter:  # TEST HOOK ONLY: simulates a defect where the pre-filter is skipped
            full = bm25(qt, [c for c, _ in allowed + denied])
            dec = {c.id: d for c, d in allowed + denied}
            ranked = [(s, ov, c) for s, ov, c in full if s > 0 and ov >= self.min_overlap][:k]
        # shadow ranking over denied chunks: for the AUDIT TRAIL only, never returned to the caller
        shadow = [(s, ov, c) for s, ov, c in bm25(qt, [c for c, _ in denied]) if s > 0 and ov >= self.min_overlap][:5]
        dd = {c.id: d for c, d in denied}
        return ranked, dec, shadow, dd, len(denied)
