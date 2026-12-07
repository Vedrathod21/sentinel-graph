"""Privacy risk scoring (transparent heuristic; weights are uncalibrated defaults)."""
from __future__ import annotations

WEIGHTS = dict(S=0.30, E=0.30, L=0.15, D=0.15, C=0.10)


def risk_scores(graph, exposures, drift):
    scores = {}
    total_users = len(graph.emp)
    exp_by = {e["resource"]: e for e in exposures}
    for rid, c in graph.catalog.items():
        if rid.startswith(("HRC-", "HRL-")):
            continue
        S = c["eff_sens"] / 3
        e = exp_by.get(rid)
        E = min(1.0, (len(e["unauthorized"]) / total_users) * 3) if e else 0.0
        L = min(1.0, len(graph.descendants(rid)) / 3)
        D = min(1.0, sum(1 for f in drift if rid in f["resources"]) / 2)
        misclass = 1.0 if c["eff_sens"] > c["declared"] and c["declared"] <= 1 and c["kind"] == "document" else 0.0
        has_dp = bool(c["eff_cats"] & {"NATIONAL_ID", "PAYMENT_CARD", "FINANCIAL_ACCOUNT"})
        C = 1.0 if (misclass or (has_dp and e)) else 0.0
        raw = WEIGHTS["S"] * S + WEIGHTS["E"] * E + WEIGHTS["L"] * L + WEIGHTS["D"] * D + WEIGHTS["C"] * C
        score = round(100 * raw)
        band = "CRITICAL" if score >= 60 else "HIGH" if score >= 40 else "MEDIUM" if score >= 20 else "LOW"
        scores[rid] = dict(score=score, band=band, S=round(S, 2), E=round(E, 2), L=round(L, 2), D=round(D, 2), C=C,
                           title=c.get("title", rid), eff=c["eff_sens"])
    return dict(sorted(scores.items(), key=lambda kv: -kv[1]["score"]))
