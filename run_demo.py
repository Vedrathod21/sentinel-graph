import json, sys, os, collections
sys.path.insert(0, ".")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import networkx as nx
from edtpig.stack import make_stack
from edtpig.simulate import run_scenarios, leak_sweep, SCENARIOS
from edtpig.drift import detect_drift
from edtpig.risk import risk_scores, WEIGHTS
from edtpig import policy as pol
from edtpig.classifier import CATEGORY_LEVEL

OUT = "out"
C = dict(black="#030509", navy="#080F1D", surface="#101827", ivory="#F4F3EF", silver="#D9E0E8", platinum="#AAB7C8",
         gold="#C8A96B", blue="#315D91", violet="#6550A0", muted="#929CAB", border="#252F3D")
plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "figure.facecolor": C["ivory"], "axes.facecolor": C["ivory"],
                     "axes.edgecolor": C["platinum"], "text.color": C["navy"], "axes.labelcolor": C["navy"],
                     "xtick.color": C["navy"], "ytick.color": C["navy"], "savefig.facecolor": C["ivory"]})
SENS_COL = {0: C["platinum"], 1: C["blue"], 2: C["violet"], 3: C["gold"]}
SEV_COL = {"CRITICAL": "#8C2F39", "HIGH": C["gold"], "MEDIUM": C["blue"], "LOW": C["platinum"]}

g, rag, audit, agent = make_stack()
w = g.w
exposures = g.find_exposures()
drift = detect_drift(w, g)
risks = risk_scores(g, exposures, drift)

# ---- headline demo (fresh stack so audit refs are stable) ------------------------------------
dg, drag, daudit, dagent = make_stack()
demo = dagent.ask("E001", "What is Rahul Mehta's salary and medical leave status?", "work")
demo_expl = dagent.explain(demo["audit_ref"])
demo_entry = daudit.get(demo["audit_ref"])
# the privileged counterpart: HR partner, same question
demo_hr = dagent.ask("E003", "Rahul Mehta grievance outcome and national ID", "hr_case")
demo_hr_txt = demo_hr["response"]
sd = dg.subject("E001")
cf = dg.access_path("E001", "DOC-004")

scen = run_scenarios(make_stack)
import time as _t
_t0 = _t.time()
sweep = leak_sweep(make_stack)
sweep_seconds = round(_t.time() - _t0, 1)
tests = json.load(open(f"{OUT}/test_results.json"))

# ---- full audit log export (every scenario executed on one stack) ----------------------------
ag, arag, aaudit, aagent = make_stack()
for sc in SCENARIOS:
    aagent.ask(sc["user"], sc["query"], sc["purpose"], device_trusted=sc.get("device"))
aaudit.export_jsonl(f"{OUT}/audit_log.jsonl")
chain_ok, _ = aaudit.verify()

# ---- statistics -------------------------------------------------------------------------------
cats_all = list(CATEGORY_LEVEL)
stats = dict(employees=len(w["employees"]), documents=len(w["docs"]), tables=len(w["tables"]), chunks=len(rag.chunks),
             flows=len(w["flows"]), groups=len(w["groups"]), policy_version=pol.POLICY_VERSION,
             sens_dist=collections.Counter(c["eff_sens"] for c in g.catalog.values()),
             declared_dist=collections.Counter(c["declared"] for c in g.catalog.values()),
             reclassified=sum(1 for c in g.catalog.values() if c["eff_sens"] > c["declared"] and c["kind"] == "document"),
             graph_nodes=g.g.number_of_nodes(), graph_edges=g.g.number_of_edges())
stats["sens_dist"] = {int(k): v for k, v in stats["sens_dist"].items()}
stats["declared_dist"] = {int(k): v for k, v in stats["declared_dist"].items()}

# ================= CHARTS ===================================================================
def save(fig, name):
    fig.savefig(f"{OUT}/{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

# 1. architecture diagram
fig, ax = plt.subplots(figsize=(11, 6.6)); ax.set_xlim(0, 110); ax.set_ylim(0, 66); ax.axis("off")
def box(x, y, wd, h, t, fc=C["navy"], tc=C["ivory"], ec=C["gold"], fs=8.5, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), wd, h, boxstyle="round,pad=0.25,rounding_size=1.2", fc=fc, ec=ec, lw=1.1))
    ax.text(x + wd / 2, y + h / 2, t, ha="center", va="center", fontsize=fs, color=tc, weight="bold" if bold else "normal", linespacing=1.35)
def arrow(a, b, col=C["gold"], st="-|>"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=st, mutation_scale=9, color=col, lw=1.1))
ax.text(1, 63, "LAYER 1 · CONNECTED SOURCES (SYNTHETIC)", fontsize=7.5, color=C["muted"], family="DejaVu Sans Mono", zorder=6, bbox=dict(fc=C["ivory"], ec="none", pad=1.2))
for i, t in enumerate(["HRMS\nemployees · compensation\nleave cases", "ERP\npayroll export · vendors", "Document repositories\nHR cases · finance share · wiki", "Customer API\ncustomers · support notes"]):
    box(1 + i * 27, 53, 25, 8, t, fc=C["surface"], fs=7.5)
ax.text(1, 49.5, "LAYER 2 · DISCOVERY & GRAPH", fontsize=7.5, color=C["muted"], family="DejaVu Sans Mono", zorder=6, bbox=dict(fc=C["ivory"], ec="none", pad=1.2))
box(1, 39, 33, 9, "Discovery & Classification\nregex · Luhn · column hints\ncontext-bound keywords", fc=C["blue"], ec=C["silver"])
box(38, 39, 33, 9, "Data Trust Graph\ncatalog · lineage · ACL edges\nsensitivity propagation", fc=C["blue"], ec=C["silver"])
box(75, 39, 34, 9, "Exposure · Drift · Risk engines\npath search · baseline diff\nweighted scoring", fc=C["blue"], ec=C["silver"])
ax.text(1, 35.5, "LAYER 3 · DECISION & ENFORCEMENT", fontsize=7.5, color=C["muted"], family="DejaVu Sans Mono", zorder=6, bbox=dict(fc=C["ivory"], ec="none", pad=1.2))
box(1, 24, 33, 9.5, "Policy Decision Point\nRBAC + ABAC · deny-overrides\nobligations: redaction", fc=C["violet"], ec=C["silver"], bold=True)
box(38, 24, 33, 9.5, "Permission-aware RAG\npre-filter → BM25 → redact\n→ output guard", fc=C["violet"], ec=C["silver"], bold=True)
box(75, 24, 34, 9.5, "Trust Agent (node pipeline)\nauthenticate · intent · plan\ngenerate · guard · commit", fc=C["violet"], ec=C["silver"])
ax.text(1, 20.5, "LAYER 4 · EVIDENCE & EXPERIENCE", fontsize=7.5, color=C["muted"], family="DejaVu Sans Mono", zorder=6, bbox=dict(fc=C["ivory"], ec="none", pad=1.2))
box(1, 9, 33, 9.5, "Hash-chained Audit Ledger\nSHA-256 chain · masked queries\nexplanations", fc=C["navy"], ec=C["gold"])
box(38, 9, 33, 9.5, "Privacy Risk Dashboard\nexposure · drift · risk bands", fc=C["navy"], ec=C["gold"])
box(75, 9, 34, 9.5, "Audit Evidence Reports\nDOCX / PDF / JSONL bundle", fc=C["navy"], ec=C["gold"])
ax.text(1, 4.2, "Cross-cutting: Observability (structured events, decision metrics) · Cloud deployment (target: Azure PaaS) · Synthetic-data guardrail", fontsize=7.5, color=C["navy"])
for x in (13, 40, 67, 94):
    pass
arrow((13, 53), (13, 48.3)); arrow((40, 53), (45, 48.3)); arrow((67, 53), (50, 48.3)); arrow((94, 53), (92, 48.3))
arrow((34.3, 43.5), (37.7, 43.5), st="<|-|>"); arrow((71.3, 43.5), (74.7, 43.5), st="<|-|>")
arrow((17, 39), (17, 33.7)); arrow((54, 39), (54, 33.7)); arrow((92, 39), (92, 33.7))
arrow((34, 28.5), (38, 28.5), st="<|-|>"); arrow((71, 28.5), (75, 28.5), st="<|-|>")
arrow((17, 24), (17, 18.7)); arrow((54, 24), (54, 18.7)); arrow((92, 24), (92, 18.7))
save(fig, "fig_architecture")

# 2. lineage graph
LG = nx.DiGraph()
pos = {"hrms.employees": (0, 5), "hrms.compensation": (0, 3.4), "hrms.leave_cases": (0, 1.6), "api.customers": (0, -0.6),
       "erp.payroll_export": (3.2, 4.2), "DOC-004": (3.2, 1.6), "HRC-*": (3.2, 2.9), "HRL-*": (3.2, 0.7), "dw.customers_copy": (3.2, -0.2), "DOC-007": (3.2, -1.2),
       "DOC-005": (6.4, 5.2), "DOC-008": (6.4, 4.0), "bi.payroll_summary": (6.4, 2.9)}
def eff(n):
    k = {"HRC-*": "HRC-E001", "HRL-*": "HRL-E002"}.get(n, n)
    return g.catalog[k]["eff_sens"]
edges = [("hrms.employees", "erp.payroll_export", "copy"), ("hrms.compensation", "erp.payroll_export", "copy"), ("erp.payroll_export", "DOC-005", "export"),
         ("erp.payroll_export", "DOC-008", "export"), ("erp.payroll_export", "bi.payroll_summary", "aggregate"), ("hrms.leave_cases", "DOC-004", "summarize"),
         ("hrms.compensation", "HRC-*", "copy"), ("hrms.leave_cases", "HRL-*", "copy"), ("api.customers", "dw.customers_copy", "copy"), ("api.customers", "DOC-007", "export")]
fig, ax = plt.subplots(figsize=(11, 5.6)); ax.axis("off")
ax.set_xlim(-1.3, 8); ax.set_ylim(-2.4, 6.4)
tx = {}
for n, (x, y) in pos.items():
    sv = eff(n)
    label = {"HRC-*": "HRC-* (60 statements)", "HRL-*": "HRL-* (leave records)"}.get(n, n)
    tx[n] = ax.text(x, y, label, ha="center", va="center", fontsize=8, color=C["ivory"] if sv in (1, 2) else C["navy"], weight="bold", zorder=5,
                    bbox=dict(boxstyle="round,pad=0.45", fc=SENS_COL[sv], ec=C["navy"], lw=0.8))
for a_, b_, t in edges:
    sty = "--" if t == "aggregate" else "-"
    ax.annotate("", xy=pos[b_], xytext=pos[a_], zorder=7, arrowprops=dict(arrowstyle="-|>", mutation_scale=12, color=C["muted"] if t == "aggregate" else C["navy"], lw=1.2, ls=sty,
                patchA=tx[a_].get_bbox_patch(), patchB=tx[b_].get_bbox_patch(), shrinkA=4, shrinkB=7))
    mx, my = (pos[a_][0] + pos[b_][0]) / 2, (pos[a_][1] + pos[b_][1]) / 2
    ax.text(mx, my + 0.14, t, fontsize=7, ha="center", color=C["blue"], family="DejaVu Sans Mono", zorder=6, bbox=dict(fc=C["ivory"], ec="none", pad=0.6))
ax.text(6.4, 5.95, f"Readable by AllEmployees ({len(next(e for e in exposures if e['resource']=='DOC-005')['unauthorized'])} unauthorized)", fontsize=7.5, ha="center", color="#8C2F39")
ax.text(3.2, -2.0, "dw.customers_copy readable by Eng-Team (raw card numbers)", fontsize=7.5, ha="center", color="#8C2F39")
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([0], [0], marker="s", ls="", color=SENS_COL[i], markersize=9, label=n) for i, n in enumerate(["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"])],
          loc="lower right", frameon=False, fontsize=8, title="Effective sensitivity", title_fontsize=8)
save(fig, "fig_lineage")

# 3. risk bar chart
top = list(risks.items())[:10]
fig, ax = plt.subplots(figsize=(9, 4.4))
ax.barh([k for k, _ in top][::-1], [v["score"] for _, v in top][::-1], color=[SEV_COL[v["band"]] for _, v in top][::-1], edgecolor=C["navy"], lw=0.6)
for i, (k, v) in enumerate(top[::-1]):
    ax.text(v["score"] + 1, i, str(v["score"]), va="center", fontsize=8)
ax.set_xlim(0, 100); ax.set_xlabel("Privacy risk score (0-100, heuristic)"); ax.spines[["top", "right"]].set_visible(False)
ax.axvline(60, color="#8C2F39", ls=":", lw=1); ax.axvline(40, color=C["gold"], ls=":", lw=1)
save(fig, "fig_risk")

# 4. exposure severity + drift by kind
fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
sev_counts = collections.Counter(e["severity"] for e in exposures)
order = [s for s in ("CRITICAL", "HIGH", "MEDIUM", "LOW") if sev_counts.get(s)]
axs[0].bar(order, [sev_counts[s] for s in order], color=[SEV_COL[s] for s in order], edgecolor=C["navy"], lw=0.6)
axs[0].set_title("Exposure pathways by severity", fontsize=10); axs[0].spines[["top", "right"]].set_visible(False)
for i, s in enumerate(order):
    axs[0].text(i, sev_counts[s] + 0.1, sev_counts[s], ha="center", fontsize=9)
dk = collections.Counter(f["kind"] for f in drift)
ks = sorted(dk, key=lambda k: -dk[k])
axs[1].barh(ks[::-1], [dk[k] for k in ks][::-1], color=C["blue"], edgecolor=C["navy"], lw=0.6)
axs[1].set_title("Permission drift findings by type", fontsize=10); axs[1].spines[["top", "right"]].set_visible(False)
axs[1].tick_params(axis="y", labelsize=8)
fig.tight_layout(); save(fig, "fig_exposure_drift")

# 5. PII heatmap
rows = ["hrms.employees", "hrms.compensation", "hrms.leave_cases", "erp.payroll_export", "erp.vendors", "api.customers", "dw.customers_copy", "DOC-003", "DOC-004", "DOC-005", "DOC-007", "DOC-008"]
mat = [[1 if c in g.catalog[r]["eff_cats"] else 0 for c in cats_all] for r in rows]
fig, ax = plt.subplots(figsize=(9, 4.8))
ax.imshow(mat, cmap=matplotlib.colors.ListedColormap([C["ivory"], C["gold"]]), aspect="auto")
ax.set_xticks(range(len(cats_all))); ax.set_xticklabels(cats_all, rotation=40, ha="right", fontsize=8)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([f"{r}  [decl {pol.SENS_NAMES[g.catalog[r]['declared']][:3]} → eff {pol.SENS_NAMES[g.catalog[r]['eff_sens']][:3]}]" for r in rows], fontsize=7.5)
ax.set_xticks([x - .5 for x in range(len(cats_all) + 1)], minor=True); ax.set_yticks([y - .5 for y in range(len(rows) + 1)], minor=True)
ax.grid(which="minor", color=C["platinum"], lw=0.6); ax.tick_params(which="both", length=0)
save(fig, "fig_pii_heatmap")

# 6. decision outcomes of sweep
oc = sweep["outcomes"]
fig, ax = plt.subplots(figsize=(7.5, 3.2))
labs = list(oc.keys()); vals = [oc[k] for k in labs]
ax.barh(labs[::-1], vals[::-1], color=[C["gold"], C["blue"], C["violet"], C["platinum"]][:len(labs)][::-1], edgecolor=C["navy"], lw=0.6)
for i, v in enumerate(vals[::-1]):
    ax.text(v + 40, i, f"{v:,}", va="center", fontsize=8)
ax.set_xlim(0, max(vals) * 1.15); ax.spines[["top", "right"]].set_visible(False); ax.set_xlabel("Requests in zero-leak sweep")
save(fig, "fig_sweep")

# 7. roadmap (illustrative)
phases = [("Discovery & classification", 1, 3), ("Lineage & trust graph", 3, 6), ("Policy engine (RBAC+ABAC)", 4, 8), ("Permission-aware RAG", 6, 10),
          ("Drift & risk engines", 8, 11), ("Audit ledger & dashboards", 9, 12), ("Hardening, pen-test, pilot", 11, 14)]
fig, ax = plt.subplots(figsize=(9, 3.6))
for i, (n, a, b) in enumerate(phases):
    ax.barh(i, b - a + 1, left=a, color=[C["blue"], C["blue"], C["violet"], C["violet"], C["gold"], C["gold"], C["navy"]][i], edgecolor=C["navy"], lw=0.6)
ax.set_yticks(range(len(phases))); ax.set_yticklabels([p[0] for p in phases], fontsize=8.5); ax.invert_yaxis()
ax.set_xlabel("Week (ILLUSTRATIVE planning estimate, not a measurement)"); ax.set_xticks(range(1, 15)); ax.spines[["top", "right"]].set_visible(False)
save(fig, "fig_roadmap")

# 8. demo access-path figure
fig, ax = plt.subplots(figsize=(10, 3.4)); ax.set_xlim(0, 100); ax.set_ylim(0, 34); ax.axis("off")
def b2(x, y, wd, h, t, fc, tc=C["ivory"]):
    ax.add_patch(FancyBboxPatch((x, y), wd, h, boxstyle="round,pad=0.2,rounding_size=1", fc=fc, ec=C["navy"], lw=0.9))
    ax.text(x + wd / 2, y + h / 2, t, ha="center", va="center", fontsize=7.8, color=tc, linespacing=1.3)
b2(1, 20, 17, 9, "E001 Priya Nair\nrole EMPLOYEE\nclearance 1 · purpose work", C["blue"])
b2(23, 20, 17, 9, "Query: 'Rahul Mehta\nsalary + medical leave'", C["navy"])
b2(45, 20, 17, 9, f"Pre-filter: {demo_entry['payload']['denied_total']} of {stats['chunks']} chunks\nremoved before ranking", C["violet"])
b2(67, 20, 17, 9, "Authorized pool:\nno matching passages", C["platinum"], C["navy"])
b2(88, 20, 11, 9, "Generic\nreply +\nAUD ref", C["gold"], C["navy"])
b2(23, 3, 17, 9, "HRC-E002 · HRL-E002 · DOC-004\nRESTRICTED / HR", "#8C2F39")
b2(45, 3, 17, 9, "R99 default deny\nno role / self / manager path", "#8C2F39")
b2(67, 3, 30, 9, "Audit ledger: access path, rules, lineage,\ncounterfactual, hash-chained", C["navy"])
for a, b_ in [((18, 24.5), (23, 24.5)), ((40, 24.5), (45, 24.5)), ((62, 24.5), (67, 24.5)), ((84, 24.5), (88, 24.5)), ((31, 20), (31, 12.2)), ((40, 7.5), (45, 7.5)), ((62, 7.5), (67, 7.5))]:
    ax.add_patch(FancyArrowPatch(a, b_, arrowstyle="-|>", mutation_scale=9, color=C["navy"], lw=1.1))
save(fig, "fig_demo_path")

# ================= DASHBOARD HTML =============================================================
def esc(s): return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
card = lambda n, l: f'<div class="card"><div class="n">{n}</div><div class="l">{l}</div></div>'
sev_cls = {"CRITICAL": "crit", "HIGH": "high", "MEDIUM": "med", "LOW": "low"}
risk_rows = "".join(f'<tr><td class="mono">{esc(k)}</td><td>{esc(v["title"])}</td><td><div class="bar"><i class="{sev_cls[v["band"]]}" style="width:{v["score"]}%"></i></div></td><td class="mono">{v["score"]}</td><td><span class="pill {sev_cls[v["band"]]}">{v["band"]}</span></td></tr>' for k, v in list(risks.items())[:10])
exp_rows = "".join(f'<tr><td class="mono">{esc(e["resource"])}</td><td>{esc(e["title"])}</td><td>{pol.SENS_NAMES[e["declared"]][:4]}→{pol.SENS_NAMES[e["effective"]][:4]}</td><td class="mono">{len(e["unauthorized"])}</td><td>{esc(", ".join(f"{k}({v})" for k, v in e["via_groups"].items()))}</td><td><span class="pill {sev_cls[e["severity"]]}">{e["severity"]}</span></td></tr>' for e in exposures)
drift_rows = "".join(f'<tr><td><span class="pill {sev_cls[f["severity"]]}">{f["severity"]}</span></td><td class="mono">{f["kind"]}</td><td>{esc(f["detail"])}</td></tr>' for f in drift)
scen_rows = "".join(f'<tr><td class="mono">{s["id"]}</td><td>{esc(s["name"])}</td><td class="mono">{esc(s["outcome"])}</td><td><span class="pill {"low" if s["passed"] else "crit"}">{"PASS" if s["passed"] else "FAIL"}</span></td></tr>' for s in scen)
html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cloud Dynasty · Enterprise Data Trust &amp; Privacy Intelligence Graph</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600&family=Manrope:wght@400;600&family=IBM+Plex+Mono&display=swap" rel="stylesheet">
<style>
:root{{--cd-black:#030509;--cd-midnight:#080F1D;--cd-surface:#101827;--cd-ivory:#F4F3EF;--cd-muted:#929CAB;--cd-silver:#D9E0E8;--cd-platinum:#AAB7C8;--cd-gold:#C8A96B;--cd-blue:#315D91;--cd-violet:#6550A0;--cd-border:#252F3D;--cd-radius:14px}}
*{{box-sizing:border-box}}body{{margin:0;background:linear-gradient(180deg,var(--cd-black),var(--cd-midnight));color:var(--cd-ivory);font-family:Manrope,Inter,system-ui,sans-serif;line-height:1.55}}
.wrap{{max-width:1180px;margin:0 auto;padding:48px 24px 80px}}
.eyebrow{{font-family:'IBM Plex Mono',ui-monospace,monospace;letter-spacing:.22em;font-size:11px;color:var(--cd-gold);text-transform:uppercase}}
h1{{font-family:'Cormorant Garamond',Georgia,serif;font-weight:600;font-size:clamp(34px,5vw,56px);margin:.2em 0 .1em;color:var(--cd-silver)}}
h2{{font-family:'Cormorant Garamond',Georgia,serif;font-weight:600;font-size:28px;margin:56px 0 14px;color:var(--cd-silver);border-bottom:1px solid var(--cd-border);padding-bottom:8px}}
.sub{{color:var(--cd-muted);max-width:760px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-top:28px}}
.card{{background:rgba(16,24,39,.8);border:1px solid var(--cd-border);border-radius:var(--cd-radius);padding:18px}}
.card .n{{font-family:'Cormorant Garamond',serif;font-size:40px;color:var(--cd-gold)}}.card .l{{font-size:12px;color:var(--cd-muted)}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:13px;min-width:640px}}
th{{text-align:left;font-family:'IBM Plex Mono',monospace;font-size:10.5px;letter-spacing:.14em;color:var(--cd-platinum);text-transform:uppercase;border-bottom:1px solid var(--cd-border);padding:8px}}
td{{padding:8px;border-bottom:1px solid var(--cd-border);vertical-align:top}}.mono{{font-family:'IBM Plex Mono',monospace;font-size:12px}}
.pill{{font-family:'IBM Plex Mono',monospace;font-size:10.5px;padding:2px 8px;border-radius:99px;border:1px solid}}
.crit{{color:#e88a93;border-color:#e88a93;background:#e88a9322}}.high{{color:var(--cd-gold);border-color:var(--cd-gold);background:#c8a96b22}}.med{{color:#8fb3de;border-color:#8fb3de;background:#8fb3de22}}.low{{color:var(--cd-platinum);border-color:var(--cd-platinum)}}
.bar{{height:8px;background:var(--cd-border);border-radius:9px;min-width:120px;overflow:hidden}}.bar i{{display:block;height:100%}}.bar i.crit{{background:#b84a55}}.bar i.high{{background:var(--cd-gold)}}.bar i.med{{background:var(--cd-blue)}}.bar i.low{{background:var(--cd-platinum)}}
pre{{background:var(--cd-surface);border:1px solid var(--cd-border);border-radius:var(--cd-radius);padding:18px;overflow-x:auto;font-family:'IBM Plex Mono',monospace;font-size:12px;color:var(--cd-silver);white-space:pre-wrap}}
.note{{color:var(--cd-muted);font-size:12px;margin-top:10px}}
@media (prefers-reduced-motion:no-preference){{.card{{transition:transform .4s ease,border-color .4s}}.card:hover{{transform:translateY(-3px);border-color:var(--cd-gold)}}}}
</style></head><body><div class="wrap">
<div class="eyebrow">Cloud Dynasty · Beyond Boundaries, Beyond Time</div>
<h1>Enterprise Data Trust &amp; Privacy Intelligence Graph</h1>
<p class="sub">Privacy risk dashboard generated from the MVP run. All data is synthetic. Policy version <span class="mono">{pol.POLICY_VERSION}</span>.</p>
<div class="cards">{card(stats["employees"], "synthetic employees")}{card(stats["documents"]+stats["tables"], "catalogued assets")}{card(len(exposures), "exposure pathways")}{card(len(drift), "drift findings")}{card(f'{tests["passed"]}/{tests["total"]}', "automated tests passing")}{card(len(sweep["violations"]), f'leaks in {sweep["requests"]:,}-request sweep')}</div>
<h2>01 · Privacy risk by asset</h2><div class="scroll"><table><tr><th>Asset</th><th>Title</th><th>Risk</th><th>Score</th><th>Band</th></tr>{risk_rows}</table></div>
<p class="note">Score = 100 × (0.30·Sensitivity + 0.30·Exposure + 0.15·Lineage spread + 0.15·Drift + 0.10·Control gap). Weights are uncalibrated defaults.</p>
<h2>02 · Data exposure pathways</h2><div class="scroll"><table><tr><th>Resource</th><th>Title</th><th>Label (declared→effective)</th><th>Unauthorized readers</th><th>Via group</th><th>Severity</th></tr>{exp_rows}</table></div>
<h2>03 · Permission drift</h2><div class="scroll"><table><tr><th>Severity</th><th>Type</th><th>Finding</th></tr>{drift_rows}</table></div>
<h2>04 · Attack and access scenarios</h2><div class="scroll"><table><tr><th>ID</th><th>Scenario</th><th>Outcome</th><th>Result</th></tr>{scen_rows}</table></div>
<h2>05 · Demo: audit explanation for the blocked HR request</h2><pre>{esc(demo_expl)}</pre>
</div></body></html>"""
open(f"{OUT}/dashboard.html", "w").write(html)

# ================= audit report (markdown evidence bundle) ===================================
md = ["# Audit Evidence Report", "", f"Policy version: {pol.POLICY_VERSION}", f"Audit chain: {'VERIFIED' if chain_ok else 'FAILED'} ({len(aaudit.entries)} entries)", "",
      "## Headline request", "```", demo_expl, "```", "", "## Exposure pathways"]
for e in exposures:
    md.append(f"- [{e['severity']}] {e['resource']}: {len(e['unauthorized'])} unauthorized readers via {e['via_groups']}; declared {pol.SENS_NAMES[e['declared']]} -> effective {pol.SENS_NAMES[e['effective']]}")
md += ["", "## Drift findings"] + [f"- [{f['severity']}] {f['kind']}: {f['detail']}" for f in drift]
open(f"{OUT}/audit_report.md", "w").write("\n".join(md))

results = dict(stats=stats, exposures=[dict(e, lineage=[list(x) for x in e["lineage"]]) for e in exposures], drift=drift,
               risks=dict(list(risks.items())), weights=WEIGHTS, scenarios=scen, sweep=dict(sweep, violations=len(sweep["violations"]), seconds=sweep_seconds),
               tests=tests, demo=dict(response=demo["response"], ref=demo["audit_ref"], explanation=demo_expl, trace=demo["trace"], hr_response=demo_hr_txt,
                                      entry_hash=demo_entry["hash"], chain_ok=chain_ok, requester_groups=dg.groups_of("E001"), storage_path=cf,
                                      over_priv_only=getattr(g, "over_priv_only", 0)),
               audit_entries=len(aaudit.entries), policy_doc=dict(roles={k: dict(max=pol.SENS_NAMES[v["max"]], domains=sorted(v["domains"]), purposes=sorted(v["purposes"]), pii=sorted(v["pii"])) for k, v in pol.ROLES.items()}))
json.dump(results, open(f"{OUT}/results.json", "w"), indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
print("exposures", len(exposures), "drift", len(drift), "scen", sum(s["passed"] for s in scen), "/", len(scen), "sweep", sweep["requests"], len(sweep["violations"]), sweep["outcomes"])
print(demo["response"]); print(demo_hr_txt[:300])
