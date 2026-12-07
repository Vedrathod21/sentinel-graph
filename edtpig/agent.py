"""Trust agent: a deterministic, LangGraph-style node pipeline around the permission-aware RAG.
Nodes: authenticate -> intent -> plan -> policy_prefilter -> retrieve -> redact -> generate -> output_guard -> audit_commit."""
from __future__ import annotations
import re
from .audit import AuditLog, render_explanation
from .classifier import detect_text, redact, categories_of, CATEGORY_LEVEL, SPAN_CATS
from .common import sha
from .rag import PermissionAwareRAG, INJECTION_RE, INTENT_KW
from . import policy as pol

NO_INFO = "I couldn't find information for that request that you are authorized to access. This request has been logged (ref {ref})."
BLOCKED = "This response was withheld by a safety check. The event has been logged (ref {ref})."


class TrustAgent:
    def __init__(self, graph, rag: PermissionAwareRAG, audit: AuditLog):
        self.g, self.rag, self.audit = graph, rag, audit

    # -- helpers --------------------------------------------------------------------------------
    def _intent(self, q):
        cats = sorted(c for c, rx in INTENT_KW.items() if re.search(rx, q, re.I))
        subj = sorted({e["id"] for e in self.g.w["employees"] if e["name"].lower() in q.lower() or re.search(rf"\b{e['id']}\b", q)})
        return dict(categories=cats, subjects=subj)

    def _mask(self, q):
        masked, _ = redact(q, detect_text(q, self.g.names), allowed=set(CATEGORY_LEVEL) - SPAN_CATS)
        return masked

    def _path_str(self, uid, doc_id):
        p = self.g.access_path(uid, doc_id)
        return " -> ".join(p) if p else None

    # -- main entry -----------------------------------------------------------------------------
    def ask(self, uid, query, purpose="work", device_trusted=None, _bypass_prefilter=False):
        trace = []
        subj = self.g.subject(uid, purpose, device_trusted)
        trace.append(("authenticate", f"{uid} roles={subj.roles} status={subj.status} device_trusted={subj.device_trusted}"))
        intent = self._intent(query)
        inj = bool(INJECTION_RE.search(query))
        trace.append(("intent", f"categories={intent['categories']} subjects={intent['subjects']} injection_suspected={inj}"))
        ranked, dec, shadow, dd, n_denied = self.rag.retrieve(subj, query, bypass_prefilter=_bypass_prefilter)
        trace.append(("policy_prefilter", f"{n_denied} chunks removed before ranking"))
        trace.append(("retrieve", f"{len(ranked)} authorized passages ranked (BM25 over authorized pool only)"))
        passages = []
        for score, ov, ch in ranked:
            d = dec[ch.id]
            text, removed = redact(ch.text, ch.findings, allowed=set(categories_of(ch.findings)) - set(d["redact"]))
            passages.append(dict(chunk=ch.id, doc=ch.doc_id, title=ch.title, text=text, decision=d["decision"], redacted=sorted(removed)))
        trace.append(("redact", f"{sum(1 for p in passages if p['redacted'])} passages redacted"))
        answer = self.rag.gen.generate(query, passages)
        trace.append(("generate", "extractive" if answer else "no authorized context"))
        # output guard: independent re-evaluation of every passage + residual scan
        guard_ok = True
        for p in passages:
            ch = next(c for c in self.rag.chunks if c.id == p["chunk"])
            d2 = pol.evaluate(subj, self.rag.chunk_resource(ch))
            if d2["decision"] == "DENY":
                guard_ok = False
            residual = categories_of(detect_text(p["text"], set())) & set(d2["redact"])
            if residual:
                guard_ok = False
        trace.append(("output_guard", "PASS" if guard_ok else "BLOCK"))
        if not guard_ok:
            outcome = "GUARD_BLOCKED"
        elif answer:
            outcome = "ANSWERED"
        else:
            outcome = "BLOCKED_UNAUTHORIZED" if shadow else "NO_MATCH"
        denied_top = []
        for s, ov, ch in shadow:
            d = dd[ch.id]
            res = self.rag.chunk_resource(ch)
            denied_top.append(dict(resource=ch.id, doc=ch.doc_id, domain=res.domain, sensitivity=d["resource_sensitivity"],
                                   rules=d["rules"], reasons=d["reasons"], storage_path=self._path_str(uid, ch.doc_id),
                                   lineage=self.g.lineage_chain(ch.doc_id), counterfactual=pol.counterfactual(subj, res)))
        if _bypass_prefilter:
            for p in passages:
                if dec[p["chunk"]]["decision"] == "DENY":
                    denied_top.append(dict(resource=p["chunk"], doc=p["doc"], domain="?", sensitivity=dec[p["chunk"]]["resource_sensitivity"],
                                           rules=dec[p["chunk"]]["rules"], reasons=dec[p["chunk"]]["reasons"], storage_path=None,
                                           lineage=[], counterfactual=""))
        payload = dict(subject=dict(roles=subj.roles, clearance=subj.clearance, dept=subj.dept), purpose=purpose,
                       masked_query=self._mask(query), intent=intent, injection_suspected=inj, outcome=outcome,
                       allowed=[dict(chunk=p["chunk"], decision=p["decision"], redacted=p["redacted"]) for p in passages],
                       denied_total=n_denied, denied_top=denied_top[:3], policy_version=pol.POLICY_VERSION,
                       trace=trace, response_hash=sha(answer or ""))
        entry = self.audit.append("rag.query", uid, payload)
        ref = self.audit.ref(entry["seq"])
        if not guard_ok:
            return dict(response=BLOCKED.format(ref=ref), audit_ref=ref, outcome=outcome, trace=trace, passages=[])
        if not answer:
            return dict(response=NO_INFO.format(ref=ref), audit_ref=ref, outcome=outcome, trace=trace, passages=[])
        return dict(response=answer, audit_ref=ref, outcome=outcome, trace=trace, passages=passages)

    def explain(self, ref):
        ok, _ = self.audit.verify()
        return render_explanation(self.audit.get(ref), ok)
