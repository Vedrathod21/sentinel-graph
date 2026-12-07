"""Tamper-evident audit log (SHA-256 hash chain) and evidence-backed explanations."""
from __future__ import annotations
import json
from .common import canon, sha


class AuditLog:
    GENESIS = "GENESIS"

    def __init__(self, clock):
        self.clock = clock
        self.entries: list[dict] = []
        self.head = self.GENESIS

    def append(self, event: str, actor: str, payload: dict) -> dict:
        body = dict(seq=len(self.entries) + 1, ts=self.clock.now(), event=event, actor=actor, payload=payload, prev=self.head)
        entry = dict(body, hash=sha(canon(body)))
        self.entries.append(entry)
        self.head = entry["hash"]
        return entry

    @staticmethod
    def ref(seq: int) -> str:
        return f"AUD-{seq:05d}"

    def get(self, ref: str) -> dict:
        return self.entries[int(ref.split("-")[1]) - 1]

    def verify(self) -> tuple[bool, int | None]:
        prev = self.GENESIS
        for e in self.entries:
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or sha(canon(body)) != e["hash"]:
                return False, e["seq"]
            prev = e["hash"]
        return True, None

    def export_jsonl(self, path):
        with open(path, "w") as f:
            for e in self.entries:
                f.write(json.dumps(e, sort_keys=True, default=str) + "\n")


def render_explanation(entry: dict, chain_ok: bool) -> str:
    p = entry["payload"]
    L = [f"AUDIT EXPLANATION  {AuditLog.ref(entry['seq'])}  ({entry['ts']})", ""]
    L.append(f"Requester : {entry['actor']}  roles={p['subject']['roles']}  clearance={p['subject']['clearance']}  purpose={p['purpose']}")
    L.append(f"Request   : {p['masked_query']!r}")
    L.append(f"Intent    : data categories sought={p['intent']['categories']}  subjects={p['intent']['subjects']}  injection_suspected={p['injection_suspected']}")
    L.append(f"Outcome   : {p['outcome']}  (allowed passages={len(p['allowed'])}, denied candidates={p['denied_total']})")
    for d in p["denied_top"]:
        L.append("")
        L.append(f"Blocked   : {d['resource']} ({d['sensitivity']} / {d['domain']})")
        L.append(f"  Access path : {d['storage_path'] or 'no storage-layer path from requester to resource'}")
        L.append(f"  Rules fired : {', '.join(d['rules'])}")
        for r in d["reasons"][:4]:
            L.append(f"    - {r}")
        if d["lineage"]:
            L.append("  Lineage     : " + "; ".join(f"{a} -[{pl}/{tf}]-> {b}" for a, b, pl, tf in d["lineage"]))
        L.append(f"  Counterfactual: {d['counterfactual']}")
    L.append("")
    L.append(f"Policy version : {p['policy_version']}")
    L.append(f"Entry hash     : {entry['hash'][:24]}...  prev={entry['prev'][:24]}...")
    L.append(f"Chain integrity: {'VERIFIED' if chain_ok else 'FAILED'}")
    return "\n".join(L)
