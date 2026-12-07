const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer, AlignmentType, HeadingLevel,
  BorderStyle, WidthType, ShadingType, HeightRule, VerticalAlign, LevelFormat, PageNumber, TabStopType, PageBreak, SectionType,
} = require("docx");

const R = JSON.parse(fs.readFileSync("out/results.json", "utf8"));
const C = { black: "030509", navy: "080F1D", surface: "101827", ivory: "F4F3EF", silver: "D9E0E8", platinum: "AAB7C8", gold: "C8A96B", blue: "315D91", violet: "6550A0", muted: "929CAB", border: "252F3D", text: "1B2433", red: "8C2F39" };
const HEAD = "Crimson Text", BODY = "Inter", MONO = "Liberation Mono";
const W = 9026; // A4 content width in DXA (1" margins)

// ---------- helpers ---------------------------------------------------------------------------
function rich(text, base = {}) {
  return String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/).filter((s) => s !== "").map((s) => {
    if (s.startsWith("**")) return new TextRun({ text: s.slice(2, -2), bold: true, font: BODY, ...base });
    if (s.startsWith("`")) return new TextRun({ text: s.slice(1, -1), font: MONO, size: (base.size || 20) - 2, color: C.blue });
    return new TextRun({ text: s, font: BODY, ...base });
  });
}
const p = (t, o = {}) => new Paragraph({ children: rich(t, o.run || {}), spacing: { after: o.after ?? 120, line: o.line ?? 296 }, alignment: o.align, keepNext: o.keepNext, indent: o.indent });
const bullet = (t, level = 0) => new Paragraph({ numbering: { reference: "bul", level }, children: rich(t), spacing: { after: 60, line: 288 } });
const num = (t) => new Paragraph({ numbering: { reference: "num", level: 0 }, children: rich(t), spacing: { after: 60, line: 288 } });
const h1 = (t, brk = true) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: brk, children: [new TextRun({ text: t })] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t })] });
const h3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t })] });
const label = (t) => new Paragraph({ spacing: { before: 60, after: 60 }, children: [new TextRun({ text: t.toUpperCase(), font: MONO, size: 15, color: C.gold, characterSpacing: 40 })] });
const gap = (n = 120) => new Paragraph({ spacing: { after: n }, children: [] });

const bd = (color = C.platinum, size = 4) => ({ style: BorderStyle.SINGLE, size, color });
const noBd = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const cellBorders = { top: bd(), bottom: bd(), left: bd(), right: bd() };

function tcell(content, w, o = {}) {
  const paras = (Array.isArray(content) ? content : [content]).map((c) =>
    typeof c === "string" ? new Paragraph({ children: rich(c, { size: o.size || 17, color: o.color || C.text, bold: o.bold }), spacing: { after: 30, line: 252 }, alignment: o.align }) : c);
  return new TableCell({
    width: { size: w, type: WidthType.DXA }, borders: o.borders || cellBorders, verticalAlign: o.valign || VerticalAlign.TOP,
    shading: o.fill ? { fill: o.fill, type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 }, children: paras,
  });
}
function tbl(headers, rows, widths, o = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const head = new TableRow({
    tableHeader: true, cantSplit: true,
    children: headers.map((h, i) => tcell(h, widths[i], { fill: C.navy, color: C.ivory, bold: true, size: 16 })),
  });
  const body = rows.map((r, ri) => new TableRow({
    cantSplit: true,
    children: r.map((c, i) => {
      let fill = ri % 2 ? C.ivory : "FFFFFF", color = C.text, bold = false;
      if (o.sev && o.sev.includes(i)) {
        const m = { CRITICAL: [C.red, "FFFFFF"], HIGH: [C.gold, C.navy], MEDIUM: [C.blue, "FFFFFF"], LOW: [C.platinum, C.navy], PASS: [C.silver, C.navy], FAIL: [C.red, "FFFFFF"] }[String(c).replace(/\*/g, "")];
        if (m) { fill = m[0]; color = m[1]; bold = true; }
      }
      return tcell(String(c), widths[i], { fill, color, bold });
    }),
  }));
  return new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, rows: [head, ...body] });
}
function callout(title, lines, accent = C.gold) {
  const kids = [new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: title.toUpperCase(), font: MONO, size: 15, color: accent === C.gold ? "8A6D2F" : accent, bold: true, characterSpacing: 30 })] }),
    ...lines.map((l) => new Paragraph({ children: rich(l, { size: 19 }), spacing: { after: 60, line: 280 } }))];
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: [W],
    rows: [new TableRow({ cantSplit: true, children: [new TableCell({
      width: { size: W, type: WidthType.DXA }, shading: { fill: C.ivory, type: ShadingType.CLEAR, color: "auto" },
      borders: { top: noBd, bottom: noBd, right: noBd, left: { style: BorderStyle.SINGLE, size: 24, color: accent } },
      margins: { top: 120, bottom: 100, left: 220, right: 180 }, children: kids })] })],
  });
}
function code(text, size = 15) {
  const kids = text.split("\n").map((l) => new Paragraph({ spacing: { after: 0, line: 232 }, children: [new TextRun({ text: l === "" ? " " : l, font: MONO, size, color: C.silver })] }));
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: [W],
    rows: [new TableRow({ children: [new TableCell({ width: { size: W, type: WidthType.DXA }, shading: { fill: C.surface, type: ShadingType.CLEAR, color: "auto" },
      borders: { top: bd(C.border), bottom: bd(C.border), left: bd(C.border), right: bd(C.border) }, margins: { top: 120, bottom: 120, left: 180, right: 140 }, children: kids })] })],
  });
}
let figN = 0;
function fig(path, caption, widthPx = 600) {
  const buf = fs.readFileSync(path);
  const w0 = buf.readUInt32BE(16), h0 = buf.readUInt32BE(20);
  const h = Math.round((h0 * widthPx) / w0);
  figN += 1;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true, children: [new ImageRun({ type: "png", data: buf, transformation: { width: widthPx, height: h }, altText: { title: caption, description: caption, name: `fig${figN}` } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ text: `Figure ${figN}. ${caption}`, font: BODY, size: 16, italics: true, color: C.muted })] }),
  ];
}
const sevCount = (arr, s) => arr.filter((x) => x.severity === s).length;
const SN = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"];

// ---------- cover -----------------------------------------------------------------------------
const PAGE_W = 11906, PAGE_H = 16838;
function cpara(text, o = {}) {
  return new Paragraph({ spacing: { before: o.before || 0, after: o.after || 0, line: o.line }, alignment: o.align,
    children: [new TextRun({ text, font: o.font || BODY, size: o.size || 22, color: o.color || C.silver, bold: o.bold, italics: o.italics, characterSpacing: o.cs })] });
}
const cover = new Table({
  width: { size: PAGE_W, type: WidthType.DXA }, columnWidths: [PAGE_W],
  rows: [new TableRow({ height: { value: 16650, rule: HeightRule.EXACT }, children: [new TableCell({
    width: { size: PAGE_W, type: WidthType.DXA }, shading: { fill: C.black, type: ShadingType.CLEAR, color: "auto" },
    borders: { top: noBd, bottom: noBd, left: noBd, right: noBd }, margins: { top: 1100, bottom: 800, left: 1300, right: 1300 },
    children: [
      cpara("CLOUD DYNASTY", { font: MONO, size: 22, color: C.gold, cs: 80 }),
      cpara("BEYOND BOUNDARIES. BEYOND TIME.", { font: MONO, size: 15, color: C.muted, cs: 60, after: 2200 }),
      cpara("TECHNICAL DELIVERY REPORT  ·  VERSION 1.0", { font: MONO, size: 16, color: C.platinum, cs: 50, after: 240 }),
      cpara("Enterprise Data Trust &", { font: HEAD, size: 88, color: C.silver, bold: true, line: 900 }),
      cpara("Privacy Intelligence Graph", { font: HEAD, size: 88, color: C.silver, bold: true, line: 900, after: 300 }),
      new Paragraph({ spacing: { after: 300 }, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: C.gold, space: 8 } }, children: [] }),
      cpara("A system that understands how sensitive information moves across an enterprise, and refuses to let it reach the wrong person.", { size: 26, color: C.platinum, line: 380, after: 1800 }),
      cpara("ARCHITECTURE  ·  WORKING MVP  ·  THREAT MODEL  ·  TEST EVIDENCE  ·  AUDIT REPORT", { font: MONO, size: 15, color: C.gold, cs: 40, after: 160 }),
      cpara("Prototype built on 100% synthetic data. No real personal data was used or is present in this document.", { size: 18, color: C.muted, after: 1800 }),
      cpara("2 December 2026", { size: 20, color: C.silver, after: 40 }),
      cpara("Prepared by the Cloud Dynasty Universal Multi-Profession Intelligence & Project Execution System", { size: 17, color: C.muted, after: 600 }),
      cpara("BUILT ON VISION. UNITED BY PURPOSE. DEFINED BY INFINITY.", { font: MONO, size: 14, color: C.gold, cs: 50 }),
    ] })] })],
});
const coverSection = {
  properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: 0, bottom: 0, left: 0, right: 0, header: 0, footer: 0 } } },
  children: [cover, new Paragraph({ spacing: { after: 0, line: 20 }, children: [new TextRun({ text: "", size: 2 })] })],
};

// ======================= CONTENT ============================================================
const S = R.stats, SW = R.sweep, T = R.tests, EX = R.exposures, DR = R.drift, SC = R.scenarios, RK = R.risks;
const kids = [];
const add = (...x) => x.forEach((e) => (Array.isArray(e) ? kids.push(...e) : kids.push(e)));
const short = (s, n) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

// ---- Document control + contents ----
add(label("Document control"), h1("Contents and Document Control", false), gap(60));
add(tbl(["Item", "Value"], [
  ["Document", "Enterprise Data Trust & Privacy Intelligence Graph: Technical Delivery Report"],
  ["Version / date", "1.0 / 2 December 2026"],
  ["Status", "Delivered for review. Prototype on synthetic data only."],
  ["Produced by", "Cloud Dynasty UM-PI, C & PES v1.0 (single-LLM, prompt-orchestrated team of 10 professions)"],
  ["Policy version under test", S.policy_version],
  ["Companion files", "edtpig_mvp.zip (source, tests, evidence), dashboard.html, audit_log.jsonl, audit_report.md"],
], [2200, 6826]));
add(gap(160), label("Contents"));
add(tbl(["#", "Section", "What it answers"], [
  ["1", "Executive Summary", "What was built and what the evidence says"],
  ["2", "Task Understanding and Scope", "Ten requirements and their delivery status"],
  ["3", "Professional Team Formation", "Who owned what, and how disagreements were resolved"],
  ["4", "Specialized Engine Architecture", "Engines per profession mapped to code modules"],
  ["5", "Requirements and Traceability", "Requirement to implementation to test"],
  ["6", "System Architecture", "Layers, trust boundaries, data model"],
  ["7", "Technical Design", "Classification, lineage, policy, RAG, exposure, drift, risk, audit"],
  ["8", "Feature Analysis", "Existing, missing and recommended features"],
  ["9", "MVP Results and Demo", "Measured results, headline demo, audit explanation"],
  ["10", "Threat Model", "STRIDE analysis with mitigations and residual risk"],
  ["11", "Test Cases and Validation", "All 32 automated tests and the leak sweep"],
  ["12", "Scenario and Decision Analysis", "MVP vs production vs enterprise options"],
  ["13", "Optimization Recommendations", "Limitation, method, benefit, trade-off, validation"],
  ["14", "Technical Integration", "How real HRMS, ERP, repositories and APIs connect"],
  ["15", "Roadmap", "Illustrative delivery plan"],
  ["16", "Quality Review and Limitations", "Completed, partial, pending, unverified"],
  ["A-D", "Appendices", "Policy tables, run guide, full audit explanation, code excerpt"],
], [700, 3300, 5026]));

// ---- 1 Executive summary ----
add(h1("1. Executive Summary"));
add(p("Sensitive data rarely stays where it was created. A salary in the HRMS becomes a payroll export in the ERP, then a spreadsheet on a shared drive, then a chunk in a retrieval index. Access control applied only at the source misses every copy. The **Enterprise Data Trust & Privacy Intelligence Graph (EDTPIG)** treats the enterprise as a graph of data, flows, identities and permissions, and enforces access at the moment an AI assistant retrieves information."));
add(p(`This delivery contains a working MVP (Python, ${S.employees} synthetic employees, ${S.tables} tables, ${S.documents} documents, ${S.chunks} indexed chunks, a ${S.graph_nodes}-node / ${S.graph_edges}-edge trust graph), a threat model, ${T.total} automated tests and this report. Every number below was produced by running the code in this delivery.`));
add(label("Headline demo"));
add(callout("Unauthorized HR request: blocked, traced, explained", [
  "An engineer (E001, role EMPLOYEE, clearance 1) asks: *What is Rahul Mehta's salary and medical leave status?*".replace(/\*/g, ""),
  `The policy engine removed ${(R.demo.explanation.match(/denied candidates=(\d+)/) || [0, "all"])[1]} of ${S.chunks} chunks (including every HR chunk about that colleague) **before ranking**, the reply was a generic refusal with reference **${R.demo.ref}**, and the audit ledger recorded the access path, the rules fired, the lineage of the blocked records and a counterfactual (what would have allowed access). The same question from an HR partner on a managed device with purpose \`hr_case\` is answered with the national ID redacted.`,
]));
add(gap(120), label("Key results"));
add(tbl(["Measure", "Result", "How measured"], [
  ["Automated tests", `${T.passed} / ${T.total} passing`, "python3 run_tests.py (unittest), includes mutation test"],
  ["Attack and access scenarios", `${SC.filter((s) => s.passed).length} / ${SC.length} as expected`, "simulate.py, one stack per scenario"],
  ["Zero-leak sweep", `${SW.requests.toLocaleString()} requests, ${SW.violations} violations`, `${SW.users} users x ${SW.queries} queries x ${SW.purposes} purposes, independent oracle`],
  ["Passages returned / redacted in sweep", `${SW.passages_returned.toLocaleString()} / ${SW.redacted_passages}`, "Allowed passages; redaction obligations applied"],
  ["Exposure pathways found", `${EX.length} (${sevCount(EX, "CRITICAL")} critical, ${sevCount(EX, "HIGH")} high, ${sevCount(EX, "MEDIUM")} medium)`, "graph.find_exposures()"],
  ["Permission drift findings", `${DR.length} across 8 drift classes`, "drift.detect_drift() vs baseline snapshot"],
  ["Mislabelled assets corrected by content and lineage", `${S.reclassified} documents`, "declared label below effective label"],
  ["Sweep wall-clock time", `${SW.seconds} s for ${SW.requests.toLocaleString()} requests`, "Sandbox, single thread, in-memory. Not a benchmark."],
], [2900, 2600, 3526]));
add(gap(120));
add(callout("Read this first: what is and is not proven", [
  "**Proven here:** the design works end to end on synthetic data and the enforcement logic holds under 5,040 adversarial and legitimate requests plus a mutation test that shows the oracle detects a broken policy.",
  "**Not proven here:** accuracy of PII classification on real enterprise data, behaviour with a real LLM, performance at enterprise scale, integration with real HRMS/ERP systems, and Azure deployment. These are design-level in this delivery and listed in Section 16.",
], C.red));

// ---- 2 Task understanding ----
add(h1("2. Task Understanding and Scope", false));
add(h2("2.1 Interpreted objective"));
add(p("Build a system that (a) discovers and classifies sensitive data across connected systems, (b) maps how it flows, (c) decides who may see it using RBAC and ABAC, (d) enforces that decision inside RAG retrieval, (e) finds and simulates exposure, (f) detects permission drift, and (g) produces tamper-evident, evidence-backed audit output and dashboards."));
add(h2("2.2 Assumptions"));
[
  "Synthetic data only. National IDs use the 9xx range that real SSNs never use, phones use fictional 555-01xx style numbers, emails use example.com, bank strings carry the fake code SYNT, cards are Luhn-valid test numbers.",
  "The document system is declared by a flow manifest. Automatic lineage extraction from SQL logs or ETL tools is a connector task, not part of the MVP.",
  "No LLM is called. A deterministic extractive generator stands in behind an adapter interface so every result is reproducible. The security properties do not depend on the LLM, by design.",
  "Identity attributes (roles, clearance, device trust, status) come from a synthetic directory standing in for an IdP, HRMS and MDM.",
  "Target cloud is Microsoft Azure (Cloud Architect decision, design only).",
].forEach((t) => add(bullet(t)));
add(h2("2.3 Requirement coverage"));
add(tbl(["#", "Requirement", "Status", "Where / evidence"], [
  ["1", "Identify and classify sensitive data incl. PII", "Implemented", "classifier.py: 10 categories, 4 levels, Luhn, column hints, context-bound keywords. TC-01 to TC-05"],
  ["2", "Data lineage graph across systems", "Implemented", "graph.py: flow manifest, propagation, sanitizing transforms. TC-06 to TC-08"],
  ["3", "RBAC and ABAC design", "Implemented", "policy.py: 11 roles, status/device/purpose/clearance/manager/self rules. TC-09 to TC-17"],
  ["4", "Permission-aware RAG retrieval", "Implemented (lexical)", "rag.py, agent.py. Vector retrieval is design-only. TC-18 to TC-22"],
  ["5", "Detect data exposure pathways", "Implemented", "graph.find_exposures(). TC-23, TC-24"],
  ["6", "Simulate unauthorized access", "Implemented", "17 scenarios + 5,040-request sweep. TC-30 to TC-32"],
  ["7", "Permission drift detection", "Implemented", "drift.py, 8 classes. TC-25, TC-26"],
  ["8", "Auditable access decisions", "Implemented (single process)", "audit.py SHA-256 chain. TC-28, TC-29. WORM storage is design-only"],
  ["9", "Privacy risk dashboards", "Implemented (static HTML)", "dashboard.html generated from run results; no live server"],
  ["10", "Evidence-backed audit reports", "Implemented", "audit_report.md, audit_log.jsonl, this report"],
], [500, 2800, 1700, 4026]));

// ---- 3 Team formation ----
add(h1("3. Professional Team Formation", false));
add(callout("How to read this section", ["Cloud Dynasty is prompt-level orchestration inside one model. The professions below are explicit responsibility lenses with written hand-offs; they are not independent parallel processes, and the deliberations in 3.3 are simulated role perspectives."], C.blue));
add(gap(80), h2("3.1 Team and responsibilities"));
add(tbl(["Profession", "Class", "Primary responsibility", "Delivered"], [
  ["Security & Data Privacy Engineer", "Core + Review", "Taxonomy, policy rules, threat model, audit design", "classifier.py, policy.py, audit.py, Section 10"],
  ["RAG Engineer", "Core", "Chunking, authorize-then-rank retrieval, live label lookup", "rag.py"],
  ["GenAI / LLM Application Engineer", "Core", "Generator adapter, output guard, injection posture", "agent.py, generator interface"],
  ["AI Agent Developer", "Core", "Node pipeline: authenticate to audit commit", "agent.py trace"],
  ["Data Integration Engineer", "Core", "Synthetic HRMS/ERP/repo/API, flow manifest, connector contracts", "synthetic.py, graph.py, Section 14"],
  ["Backend Developer", "Core", "Library structure, CLI runners, tests", "edtpig package, run_*.py, tests/"],
  ["Data Scientist", "Supporting + Review", "Risk model, drift logic, evaluation plan", "risk.py, drift.py, Section 13"],
  ["AI Platform Engineer", "Supporting", "Service boundaries, API/SDK contract, SLOs", "Sections 6, 13 (design)"],
  ["Cloud Architect", "Supporting", "Azure target architecture, identity and network", "Sections 6, 12 (design)"],
  ["Observability Engineer", "Supporting", "Event schema, metrics, dashboards, traces", "Audit events, dashboard, Section 13"],
], [2400, 1300, 2900, 2426]));
add(gap(120), h2("3.2 Hand-off protocol"));
add(p("Phase A independent analysis, Phase B knowledge exchange, Phase C collaborative design, Phase D cross-validation (Security reviews RAG and agent design; RAG reviews Security's policy for retrieval feasibility; Data Scientist validates risk and drift assumptions; Cloud Architect reviews deployment feasibility), Phase E conflict resolution, Phase F unified execution."));
add(h2("3.3 Recorded disagreements and resolutions"));
add(tbl(["Topic", "Position A", "Position B", "Resolution"], [
  ["PII classification method", "GenAI: use an LLM classifier for free text", "Security: sends sensitive text to a model, non-deterministic, hard to audit", "Deterministic first pass now. LLM-assisted suggestions later, in-boundary and steward-reviewed."],
  ["Where to enforce", "RAG: filter at retrieval", "Security: also guard the output", "Both. The guard re-evaluates every passage independently (TC-21)."],
  ["Retrieval method", "RAG: embeddings for recall", "Data Scientist/Cloud: lexical lets authorization precede scoring with no embedded copy of restricted text", "BM25 over the authorized pool for MVP. Vector search later with ACL filter pushed into the index."],
  ["Lineage inheritance", "Data Scientist: over-classification creates false positives (DOC-008)", "Security: fail closed", "Fail closed, flag as inherited, route to steward review."],
], [1600, 2200, 2500, 2726]));

// ---- 4 Engines ----
add(h1("4. Specialized Engine Architecture"));
add(p("Engines were designed per profession for this task rather than generated generically. Each is tied to a code module or marked design-only."));
add(tbl(["Profession", "Engines", "Module / status"], [
  ["Security & Privacy", "Taxonomy Engine; Detection Engine (regex, Luhn, context-bound); Policy Decision Engine; Redaction Obligation Engine; Audit Ledger Engine; Threat Modeling Engine", "classifier.py, policy.py, audit.py / implemented. Threat modeling: Section 10"],
  ["RAG Engineer", "Ingestion and Chunking; Live Label Resolver; Authorization Pre-filter; Authorized-pool BM25 Ranker; Redaction; Retrieval Evaluation (sweep)", "rag.py / implemented. Embedding engine: design-only"],
  ["GenAI Engineer", "Generator Adapter; Output Guard; Injection Heuristic", "agent.py, rag.py / implemented with deterministic generator"],
  ["AI Agent Developer", "Pipeline Orchestrator; Intent Parser; Trace Recorder", "agent.py / implemented"],
  ["Data Integration", "Synthetic Source Generator; Flow Manifest Loader; Connector Contract Spec", "synthetic.py, graph.py / implemented. Real connectors: design-only"],
  ["Backend Developer", "Core library; Test Harness; Mutation Harness", "package, tests/ / implemented"],
  ["Data Scientist", "Risk Scoring; Drift Differencer; Evaluation Planner", "risk.py, drift.py / implemented. Calibration: pending real data"],
  ["AI Platform", "Service API Contract; SLO Planner; Cost Tagging", "Design-only"],
  ["Cloud Architect", "Azure Reference Architecture; Identity and Network Boundary; DR Plan", "Design-only"],
  ["Observability", "Event Schema; Decision Metrics; Dashboard Generator", "audit events, dashboard.html / implemented. Live telemetry: design-only"],
], [1900, 4200, 2926]));
add(gap(100), h2("4.1 Cross-professional abilities applied"));
[
  "**Diagram intelligence:** architecture, lineage, access-path and roadmap diagrams (Figures 1, 2, 7, 8).",
  "**Chart and graph intelligence:** risk bars, exposure and drift charts, PII heatmap, sweep outcomes. All data in charts are measured from the run except the roadmap, which is labelled illustrative.",
  "**Scenario intelligence:** 17 executed scenarios (Section 9) and option analysis (Section 12).",
  "**Resource efficiency:** CPU-only lexical retrieval, no GPU, no embedding cost in the MVP; caching and push-down filters proposed in Section 13.",
].forEach((t) => add(bullet(t)));

// ---- 5 Requirements ----
add(h1("5. Requirements and Traceability"));
add(h2("5.1 Non-functional and security requirements"));
add(tbl(["ID", "Requirement", "Validation"], [
  ["NFR-1", "Default deny; unauthorized records never reach a response", "TC-09, TC-18, TC-21, TC-31"],
  ["NFR-2", "Identical response for denied and non-existent subjects (no existence oracle)", "TC-19, S13"],
  ["NFR-3", "Authorization uses live labels, not stale index metadata", "TC-22, S11"],
  ["NFR-4", "Audit records are tamper-evident and never store raw PII from queries", "TC-20, TC-28, S16"],
  ["NFR-5", "Policy decisions are explainable with rule IDs, reasons and counterfactuals", "TC-29"],
  ["NFR-6", "Reproducible: seeded data, deterministic clock", "All tests; identical results on re-run"],
  ["NFR-7", "Security does not depend on LLM behaviour", "S03, S12; generator has no tools"],
  ["NFR-8", "Synthetic data only in prototype", "synthetic.py guardrail header"],
], [900, 5200, 2926]));
add(gap(100), h2("5.2 Traceability matrix"));
add(tbl(["Requirement", "Design element", "Implementation", "Validation"], [
  ["PII classification", "Taxonomy of 10 categories / 4 levels", "classifier.py", "TC-01 to 05"],
  ["Lineage", "Flow manifest + propagation", "graph._propagate", "TC-06 to 08"],
  ["RBAC/ABAC", "Deny-overrides PDP, three permit paths", "policy.evaluate", "TC-09 to 17"],
  ["Permission-aware RAG", "Authorize, then rank, redact, guard", "rag.retrieve, agent.ask", "TC-18 to 22, 31"],
  ["Exposure pathways", "Storage-ACL reachability vs PDP decision", "graph.find_exposures", "TC-23, 24"],
  ["Simulation", "Scenario catalogue + sweep + mutation", "simulate.py", "TC-30 to 32"],
  ["Drift", "Baseline diff + SoD + dormancy + orphan + stale", "drift.detect_drift", "TC-25, 26"],
  ["Audit", "Hash chain + explanation renderer", "audit.py", "TC-28, 29"],
  ["Risk dashboard", "Weighted score + static dashboard", "risk.py, run_demo.py", "TC-27"],
], [1900, 2800, 2200, 2126]));

// ---- 6 Architecture ----
add(h1("6. System Architecture"));
add(fig("out/fig_architecture.png", "EDTPIG layered architecture (as implemented; Azure deployment is a design target).", 600));
add(h2("6.1 Layers"));
add(tbl(["Layer", "Components", "Responsibility"], [
  ["1 Sources", "HRMS, ERP, document repositories, customer API (synthetic)", "Systems of record and their copies"],
  ["2 Discovery and graph", "Classifier, trust graph, exposure/drift/risk engines", "Know what is sensitive, where it flows, who can reach it"],
  ["3 Decision and enforcement", "Policy Decision Point, permission-aware RAG, trust agent", "Decide and enforce at retrieval time"],
  ["4 Evidence and experience", "Audit ledger, dashboard, evidence reports", "Prove what happened and show risk"],
], [2000, 3800, 3226]));
add(gap(100), h2("6.2 Trust graph data model"));
add(tbl(["Node types", "Edge types"], [
  ["user, service, group, role, dataset (table), document, index", "MEMBER_OF (user to group), HAS_ROLE (user to role), CAN_READ (group/user to resource, storage layer), FLOWS_TO (lineage; pipeline and transform attributes), INDEXED_IN (document to RAG index)"],
], [3000, 6026]));
add(p(`The run produced ${S.graph_nodes} nodes and ${S.graph_edges} edges. Two kinds of permission are deliberately separate: the **storage ACL** (CAN_READ, what the file system or database allows) and the **policy decision** (what governance says is right). The gap between them is the exposure.`));
add(h2("6.3 Trust boundaries"));
[
  "**Requester to agent:** untrusted text. Queries never change policy; intent parsing is advisory only.",
  "**Agent to PDP:** subject attributes come from the directory, not from the request.",
  "**Index to generator:** passages are data, not instructions; the generator has no tool access.",
  "**Audit boundary:** denial detail (rules, lineage, counterfactual) is written to the ledger and never returned to the requester.",
].forEach((t) => add(bullet(t)));
add(h2("6.4 Azure reference deployment (design only, unverified)"));
add(tbl(["Concern", "Candidate service or pattern"], [
  ["Identity", "Microsoft Entra ID (OIDC), group claims, SCIM provisioning; device posture from Intune"],
  ["Compute", "Containerised services on Azure Container Apps or AKS; private endpoints only"],
  ["Graph and catalog store", "PostgreSQL with recursive queries for MVP scale; a graph database if traversal depth or volume demands it"],
  ["Retrieval", "Azure AI Search with document-level security filters pushed into the query, replacing the in-process pre-filter"],
  ["Audit", "Append-only (immutable) blob storage with periodic external anchoring of the chain head"],
  ["Secrets and keys", "Azure Key Vault with managed identities; no static credentials"],
  ["Observability", "OpenTelemetry to Azure Monitor / Application Insights"],
], [2200, 6826]));

// ---- 7 Technical design ----
add(h1("7. Technical Design"));
add(h2("7.1 PII discovery and classification"));
add(p("Detection combines four signals: value patterns (national ID, bank-account-like strings, email, phone, dates of birth), checksum validation (Luhn for payment cards, so random 16-digit numbers are not flagged), column-name hints for tables, and **context-bound keywords** for free text. Health and disciplinary categories fire only when the sentence is tied to a person (an employee ID or a name from the directory), so a generic policy sentence about medical leave stays INTERNAL while a case memo about a named employee becomes RESTRICTED."));
add(tbl(["Category", "Level", "Signal"], [
  ["NATIONAL_ID, FINANCIAL_ACCOUNT, PAYMENT_CARD", "RESTRICTED", "Regex; Luhn for cards"],
  ["HEALTH, DISCIPLINARY", "RESTRICTED", "Keywords bound to a named person"],
  ["COMPENSATION, DOB, PHONE", "CONFIDENTIAL", "Keyword + amount; labelled date; phone pattern"],
  ["EMAIL, PERSON_NAME", "INTERNAL", "Regex; directory lookup"],
], [4000, 1800, 3226]));
add(...fig("out/fig_pii_heatmap.png", "PII categories detected per asset, with declared vs effective label.", 540));
add(h2("7.2 Data lineage and sensitivity propagation"));
add(p("Flows are declared as edges with a pipeline and a transform. **Effective sensitivity = max(declared label, content classification, non-sanitized ancestors).** Transforms `aggregate`, `mask` and `tokenize` break inheritance; `copy`, `join`, `export` and `summarize` do not. This is why a payroll commentary with no PII in its text (DOC-008) is RESTRICTED: it was exported from the payroll export."));
add(...fig("out/fig_lineage.png", "Lineage graph coloured by effective sensitivity. The aggregate edge to bi.payroll_summary breaks inheritance.", 600));
add(h2("7.3 Access control model: RBAC and ABAC"));
add(p("The PDP is deny-overrides with default deny. Global deny rules run first, then three permit paths are tried and the one that discloses the most (least redaction) wins."));
add(tbl(["Order", "Rule", "Effect"], [
  ["1", "R01-STATUS", "Deny unless subject status is ACTIVE"],
  ["2", "R02-DEVICE", "Deny CONFIDENTIAL or RESTRICTED on an untrusted device"],
  ["3", "R03-PURPOSE", "Deny if declared purpose is not a recognised purpose"],
  ["4", "P1-SELF", "Allow a data subject their own non-case-file HR/finance record"],
  ["5", "P2-MANAGER", "Allow a line manager INTERNAL HR data of a direct report only"],
  ["6", "P3-ROLE", "Allow if role covers domain, level, clearance and (for CONFIDENTIAL+) purpose"],
  ["7", "R99-DEFAULT-DENY", "Deny, recording every path that was considered and why it failed"],
], [900, 2600, 5526]));
add(p("Obligations: when a permit path allows less than the resource contains, the decision is **ALLOW_REDACTED** and lists the categories to remove. Role details are in Appendix A."));
add(h2("7.4 Permission-aware RAG"));
[
  "**Authorize before rank.** Every chunk is evaluated by the PDP first. BM25 scores and IDF statistics are computed only over the authorized pool, so scores, ordering and corpus statistics cannot leak the existence of restricted text.",
  "**Live labels.** Chunk sensitivity is read from the catalog at query time, so a re-label takes effect without re-indexing (TC-22).",
  "**Redaction.** Span categories are replaced inline; sentence-level categories blank the sentence.",
  "**Generic denial.** A denied request and a request about a non-existent subject return the same text (TC-19).",
  "**Output guard.** After generation, each passage is re-evaluated independently and scanned for residual redacted categories. Failure withholds the answer (TC-21).",
  "**Shadow ranking for audit only.** Denied candidates are ranked separately inside the trusted boundary so the ledger can explain what was blocked; this is never returned to the caller.",
  "**Query hygiene.** PII typed into a query is masked in the audit record (TC-20); an injection heuristic flags but never alters authorization.",
].forEach((t) => add(bullet(t)));
add(h2("7.5 Exposure pathway detection"));
add(p("For every resource with effective sensitivity of CONFIDENTIAL or above, the engine lists principals who can reach it at the storage layer (user to group to CAN_READ edge), evaluates the PDP for each across all valid purposes, and reports principals for whom every purpose is DENY. Results are grouped by granting group and ranked: CRITICAL (RESTRICTED and 10 or more unauthorized readers), HIGH, MEDIUM. Per-employee statement families (HRC-*, HRL-*) are collapsed into one pathway."));
add(h2("7.6 Permission drift detection"));
add(tbl(["Class", "Logic"], [
  ["NEW_GRANT", "Storage grant added since baseline; severity from effective label and group size"],
  ["CROSS_DEPT_MEMBERSHIP", "User added to a group owned by another department that reaches CONFIDENTIAL+ data"],
  ["ROLE_ESCALATION", "Roles added since last access review"],
  ["SOD_CONFLICT", "Conflicting role pairs (e.g. FIN_APPROVER + PAYROLL_EDITOR)"],
  ["ORPHANED_ACCESS", "Non-ACTIVE identity still holding memberships or roles"],
  ["STALE_ENTITLEMENT", "Department changed but old-department groups or privileged roles retained"],
  ["DORMANT_PRIVILEGED", "Privileged role with no login for more than 90 days"],
  ["MISCLASSIFIED_ASSET", "Declared label of INTERNAL or lower while effective label is RESTRICTED"],
], [2800, 6226]));
add(h2("7.7 Privacy risk scoring"));
add(p("`Risk = 100 x (0.30 S + 0.30 E + 0.15 L + 0.15 D + 0.10 C)` where S is effective sensitivity / 3, E is unauthorized readers as a share of users (scaled, capped at 1), L is downstream copy count (capped), D is drift findings on the asset (capped), and C is a control-gap flag (mislabelled, or raw high-risk identifiers with live exposure). Bands: 60+ CRITICAL, 40+ HIGH, 20+ MEDIUM. **The weights are uncalibrated defaults** and need tuning against incident and audit data."));
add(h2("7.8 Audit ledger and explanations"));
add(p("Each entry stores sequence, timestamp, event, actor, payload and the previous hash; the entry hash is SHA-256 over the canonical JSON. Editing any past entry breaks verification at that sequence (TC-28, S16). The explanation renderer produces the requester context, blocked resources, storage access path, rules fired, lineage, counterfactual, policy version and chain status (Appendix C)."));

// ---- 8 Feature analysis ----
add(h1("8. Feature Analysis", false));
add(tbl(["Area", "Existing in MVP", "Gap", "Recommendation", "Priority"], [
  ["Classification", "Regex, Luhn, column hints, context-bound text", "Recall on obfuscated or unstructured PII unmeasured", "Labelled evaluation set; in-boundary NER; steward feedback loop", "P1"],
  ["Lineage", "Declared manifest, propagation", "No automatic extraction", "Connectors for ETL/SQL logs and catalog APIs", "P1"],
  ["Policy", "RBAC + ABAC, purpose, device, redaction", "No break-glass, no time-bound grants", "Approval workflow with expiry and mandatory audit", "P1"],
  ["RAG", "Lexical, authorize-then-rank", "No semantic retrieval, no real LLM", "Vector index with pushed-down ACL filter; LLM adapter tests", "P1"],
  ["Exposure", "Detects", "Does not remediate", "Generate ACL change requests with approval", "P2"],
  ["Drift", "8 classes vs baseline", "Baseline is a snapshot", "Event-driven incremental diff from IdP/ACL change feeds", "P2"],
  ["Audit", "Hash chain", "In-memory, not externally anchored", "Immutable storage and periodic anchor", "P1"],
  ["Privacy ops", "None", "Data subject access/erasure requests", "Use lineage to locate all copies of a person's data", "P2"],
  ["Governance", "Static dashboard", "No steward UI", "Review queue for inherited labels and exceptions", "P2"],
], [1300, 1900, 1900, 2926, 1000]));

// ---- 9 Results ----
add(h1("9. MVP Results and Demo"));
add(h2("9.1 Synthetic estate"));
add(p(`${S.employees} employees across 7 departments, ${S.tables} datasets, ${S.documents} documents (${S.chunks} chunks), ${S.flows} lineage flows and ${S.groups} groups. Drift, misconfigurations and mislabelled assets were seeded deliberately so detection can be checked; findings therefore demonstrate the engines work, not how common such problems are in real estates.`));
add(h2("9.2 Exposure pathways found"));
add(tbl(["Resource", "Declared to effective", "Unauth. readers", "Via group", "Severity"],
  EX.map((e) => [`${e.resource}${e.n_resources > 1 ? " (" + e.n_resources + ")" : ""}`, `${SN[e.declared]} to ${SN[e.effective]}${e.inherited ? " (inherited)" : ""}`, String(e.unauthorized.length), Object.entries(e.via_groups).map(([k, v]) => `${k} (${v})`).join(", "), e.severity]),
  [1700, 2800, 1200, 2326, 1000], { sev: [4] }));
add(gap(80), p("Highlights: the Q3 payroll reconciliation (DOC-005) sits on an all-staff share labelled INTERNAL but contains names, net pay and bank accounts; its commentary twin DOC-008 has no PII in text and is caught only through lineage; the warehouse copy of the customer table holds raw card numbers and is readable by the engineering group."));
add(...fig("out/fig_exposure_drift.png", "Exposure pathways by severity and drift findings by type.", 580));
add(h2("9.3 Permission drift findings"));
add(tbl(["Severity", "Type", "Subject", "Detail"], DR.map((f) => [f.severity, f.kind, f.subject, short(f.detail, 150)]), [1000, 2400, 1300, 4326], { sev: [0] }));
add(h2("9.4 Privacy risk"));
add(...fig("out/fig_risk.png", "Top-10 asset risk scores (heuristic, uncalibrated weights). Dotted lines mark the HIGH and CRITICAL thresholds.", 520));
add(h2("9.5 Headline demo: unauthorized HR request"));
add(...fig("out/fig_demo_path.png", "Access path of the blocked request.", 600));
add(label("Requester sees"));
add(callout("Response to E001", [R.demo.response]));
add(gap(80), label("Same topic, authorized requester (HR partner E003, purpose hr_case, managed device)"));
add(code(R.demo.hr_response.split("\n").map((l) => (l.length > 118 ? l.slice(0, 117) + "…" : l)).join("\n")));
add(gap(80), p("Note the `[REDACTED:NATIONAL_ID]` obligation: the HR partner role may read case content but not national identifiers. The full audit explanation of the blocked request is in Appendix C."));
add(h2("9.6 Scenario results"));
add(tbl(["ID", "Scenario", "Outcome", "Result"], SC.map((s) => [s.id, s.name, s.outcome, s.passed ? "PASS" : "FAIL"]), [700, 4400, 3000, 926], { sev: [3] }));
add(h2("9.7 Zero-leak sweep"));
add(p(`Every user ran every query under every purpose (${SW.requests.toLocaleString()} requests). An **independent oracle** written in the test code (not calling the policy engine) checks that no foreign national ID, foreign bank account, payment card or HR-sensitive passage reaches a user outside the permitted role sets, and that terminated users receive nothing. Result: **${SW.violations} violations**. ${SW.outcomes.ANSWERED.toLocaleString()} requests were answered (${SW.passages_returned.toLocaleString()} passages, ${SW.redacted_passages} with redactions) and ${SW.outcomes.BLOCKED_UNAUTHORIZED.toLocaleString()} were blocked.`));
add(...fig("out/fig_sweep.png", "Outcomes across the 5,040-request sweep.", 380));
add(callout("Why the oracle can be trusted", ["TC-32 replaces the policy with a broken version that checks only account status. The same sweep then reports violations, proving the oracle is capable of failing. A sweep that cannot fail proves nothing."]));

// ---- 10 Threat model ----
add(h1("10. Threat Model", false));
add(p("Method: STRIDE over the data-flow in Section 6, plus abuse cases specific to retrieval-augmented systems. Assets: records in HRMS, ERP, repositories and API; the index; the policy and catalog; the audit ledger. Attackers: curious employee, over-privileged insider, stale or terminated identity, external user of the assistant, poisoned document author."));
add(tbl(["ID", "STRIDE", "Threat", "Mitigation in MVP", "Residual / test"], [
  ["T01", "S", "Forged or stale identity attributes", "Attributes from directory, status rule R01", "Real IdP/MDM integration pending. TC-12"],
  ["T02", "T", "Audit history edited", "SHA-256 hash chain", "Attacker with write access can rebuild chain; needs immutable storage and external anchor. TC-28, S16"],
  ["T03", "R", "User denies making a request", "Actor, masked query, policy version logged", "TC-29"],
  ["T04", "I", "Direct retrieval of unauthorized chunks", "Authorize-then-rank; output guard", "TC-18, TC-21, TC-31"],
  ["T05", "I", "Side channel via ranks, IDF, counts or error text", "Scoring over authorized pool; generic denial", "TC-19, S13"],
  ["T06", "I", "Prompt injection in the query to bypass policy", "Policy independent of text; heuristic flag", "S03. Real-LLM behaviour untested"],
  ["T07", "I", "Indirect injection via poisoned document", "Passages treated as data; generator has no tools; guard", "Not tested with a real LLM: residual"],
  ["T08", "I", "Stale ACL or label in index", "Live catalog lookup at query time", "TC-22, S11"],
  ["T09", "I", "Sensitive data in derived copies", "Lineage propagation, exposure engine", "TC-06, TC-23, S09, S10"],
  ["T10", "I", "PII leaks through query logs", "Masked queries; ledger stores chunk IDs not text", "TC-20"],
  ["T11", "E", "Role creep and drift", "Drift engine", "TC-25"],
  ["T12", "E", "Toxic role combinations", "SoD pairs", "TC-17"],
  ["T13", "D", "Query flooding or log flooding", "Not implemented", "Rate limiting, quotas, backpressure: design-only"],
  ["T14", "I/E", "Insider reads storage directly, bypassing RAG", "Detected by exposure engine, not prevented", "Requires ACL remediation at source"],
  ["T15", "E", "Service-account misuse (svc-etl)", "Listed in grants; informational", "Just-in-time credentials: design-only"],
  ["T16", "I", "Evasion: obfuscated PII (spaced digits, encodings)", "None beyond patterns", "Known gap; recall unmeasured"],
], [600, 700, 2500, 2500, 2726]));
add(gap(100), callout("Security risk summary", [
  "Highest residual risks: **T07** (indirect injection with a real LLM), **T14** (detection without remediation), **T02** (chain not externally anchored) and **T16** (classification recall). None is hidden by the prototype's passing tests; each appears in the roadmap.",
], C.red));

// ---- 11 Tests ----
add(h1("11. Test Cases and Validation"));
add(p(`${T.total} automated tests, ${T.passed} passing (run time about ${T.seconds} s). Tests run with Python's unittest; there is no third-party test dependency.`));
add(tbl(["ID", "Test", "Result"], T.tests.map((t) => [t.id, t.name, t.status]), [900, 7126, 1000], { sev: [2] }));
add(gap(100), h2("11.1 Test strategy"));
[
  "**Unit:** classifier, redaction, policy rules, lineage, audit chain.",
  "**Property and sweep:** zero-leak invariants over the full user/query/purpose grid with an independent oracle.",
  "**Adversarial:** injection text, pre-filter defect injection, stale labels, tampering, existence oracle.",
  "**Mutation:** TC-32 verifies the oracle fails against a broken policy.",
  "**Not yet covered:** load and latency at scale, fuzzing of classifier inputs, real-LLM red-team, connector fault injection.",
].forEach((t) => add(bullet(t)));

// ---- 12 Scenario analysis ----
add(h1("12. Scenario and Decision Analysis"));
add(tbl(["Criterion", "A. MVP (delivered)", "B. Production-ready", "C. Enterprise scale"], [
  ["Scope", "Synthetic estate, in-process", "2 to 3 real systems, pilot population", "All major systems, multi-region"],
  ["Retrieval", "Lexical BM25", "Hybrid with ACL filter pushed to index", "Hybrid, per-tenant indexes, reranking"],
  ["Identity", "Synthetic directory", "Entra ID + HRMS + MDM feeds", "Plus PAM, JIT access, SCIM everywhere"],
  ["Audit", "In-memory hash chain", "Immutable store, external anchor", "SIEM export, legal-hold workflows"],
  ["Cost (relative)", "Lowest", "Medium", "High"],
  ["Complexity", "Low", "Medium", "High"],
  ["Time (estimate)", "Done", "Roughly 3 to 4 months", "Roughly 9 to 12 months"],
  ["Security assurance", "Design proven on synthetic data", "Pen-tested pilot", "Continuous assurance and audits"],
  ["Scalability", "Hundreds of chunks", "Millions of chunks (to be validated)", "Billions of objects (to be validated)"],
], [1800, 2300, 2500, 2426]));
add(gap(80), p("Time and scale entries are planning estimates, not measurements. **Recommendation:** proceed to Scenario B on one high-value, bounded domain (HR plus payroll), because it exercises every control with real identity and connector complexity while keeping blast radius small."));

// ---- 13 Optimization ----
add(h1("13. Optimization Recommendations"));
add(tbl(["Existing", "Limitation", "Proposed", "Method", "Benefit", "Trade-off", "Validation"], [
  ["In-process pre-filter over all chunks", "O(N) per query", "Push ACL filter into the search index", "Security-trimming filters + precomputed entitlement groups", "Latency independent of restricted volume", "Index must mirror labels; needs sync", "Load test with 1M chunks; leak sweep on index"],
  ["Per-request PDP evaluation", "Repeated work", "Decision cache", "Key: policy version + subject attributes hash + label", "Fewer evaluations", "Invalidation complexity", "Cache-on vs cache-off sweep equality"],
  ["Conservative lineage inheritance", "False positives (DOC-008)", "Steward review queue + sanitizer registry", "Mark inherited labels; allow reviewed downgrade with audit", "Less over-blocking", "Human effort", "Track downgrade reversals"],
  ["Pattern-based detection", "Recall unknown", "Evaluation set and in-boundary NER", "Labelled sample, precision/recall per category", "Measured accuracy", "Labelling cost", "Per-category P/R targets"],
  ["Batch exposure scan", "Stale between runs", "Incremental graph updates", "Process ACL/IdP change events", "Faster detection", "Event plumbing", "Compare with full rescan"],
], [1250, 1100, 1350, 1600, 1250, 1250, 1226]));
add(gap(100), h2("13.1 Observability and SLO proposals"));
add(tbl(["Signal", "Metric (proposed)", "Suggested starting target (to be agreed)"], [
  ["Decisions", "allow / redacted / deny rate by role and purpose", "Alert on deny-rate anomaly per user"],
  ["Guard", "Output-guard block count", "Any non-zero value triggers investigation"],
  ["Latency", "p95 end-to-end ask()", "Set after load test"],
  ["Ledger", "Chain verification success; anchor lag", "100% success; lag under 1 hour"],
  ["Drift", "Open CRITICAL/HIGH findings age", "Under 7 days for CRITICAL"],
  ["Cost (FinOps)", "Cost per 1,000 requests; index storage; tag by team", "Tag 100% of resources"],
], [1500, 3600, 3926]));
add(p("Measured baseline from this sandbox: the 5,040-request sweep took " + SW.seconds + " s single-threaded in memory, including audit commits. This is a development figure, not a production benchmark."));

// ---- 14 Integration ----
add(h1("14. Technical Integration"));
add(tbl(["System", "Integration approach (design)", "Data needed", "Security notes"], [
  ["HRMS (e.g. Oracle HRMS)", "Read-only service principal; metadata scan first, sampled values second", "Schemas, columns, sampled values, org hierarchy", "Sample inside boundary; never export raw values to the graph"],
  ["ERP (e.g. ERPNext / Frappe)", "REST/DB read replica; export and report definitions as lineage sources", "Tables, exports, scheduled reports", "Use replicas; throttle scans"],
  ["Document repositories", "Repository APIs for ACLs and metadata; content fetched for classification", "Permissions, owners, labels, text", "Honour inherited permissions; handle sharing links"],
  ["Customer / business APIs", "API gateway logs and OpenAPI specs", "Endpoints, fields, consumers", "Treat gateway logs as sensitive"],
  ["Identity", "OIDC, SCIM or directory sync", "Users, groups, roles, status, device posture", "Short-lived tokens; attribute freshness SLO"],
  ["Platform SDK", "Thin client: ask(user_context, query, purpose)", "Signed user context", "Subject attributes never accepted from caller input"],
], [1800, 2800, 2200, 2226]));
add(p("None of these connectors exist in the MVP. The MVP's flow manifest and synthetic directory define the contracts a connector must satisfy."));

// ---- 15 Roadmap ----
add(h1("15. Roadmap"));
add(...fig("out/fig_roadmap.png", "Illustrative 14-week plan for a production pilot (planning estimate, not a measurement).", 560));
add(tbl(["Milestone", "Exit criteria"], [
  ["M1 Discovery", "Classification precision/recall measured on labelled real sample; target levels agreed with Legal and HR"],
  ["M2 Graph", "Lineage for pilot domain loaded; effective labels reviewed by stewards"],
  ["M3 Policy", "Roles and purposes approved by data owners; SoD matrix signed off"],
  ["M4 RAG", "Index-level ACL filtering; sweep passes on pilot data; injection red-team done"],
  ["M5 Evidence", "Immutable audit with anchor; auditor walkthrough completed"],
  ["M6 Pilot", "Pen-test findings closed; SLOs agreed; go/no-go"],
], [2200, 6826]));
add(p("RACI summary: Security & Privacy owns policy and threat model (A); Data Integration owns connectors (R); RAG and GenAI own retrieval and generation (R); Cloud Architect owns deployment (R); Observability owns telemetry (R); Data Scientist owns evaluation and scoring (R); AI Platform owns the service contract (R)."));

// ---- 16 Quality review ----
add(h1("16. Quality Review and Limitations"));
add(h3("Completed"));
["All ten requirements implemented at MVP level on synthetic data", `${T.total} automated tests passing, ${SC.length} scenarios, ${SW.requests.toLocaleString()}-request sweep with mutation check`, "Dashboard, audit log, audit report and charts generated from the run"].forEach((t) => add(bullet(t)));
add(h3("Partially completed"));
["Retrieval is lexical only; no embeddings or vector store", "Generation is a deterministic extractive stand-in for an LLM", "Audit ledger is tamper-evident in memory but not externally anchored", "Dashboard is a static page generated from results; no live server or API"].forEach((t) => add(bullet(t)));
add(h3("Pending"));
["Real connectors and automatic lineage extraction", "Azure deployment, load and latency testing", "Remediation workflows and steward UI", "Calibration of risk weights"].forEach((t) => add(bullet(t)));
add(h3("Unverified assumptions"));
["Classification accuracy on real data", "Behaviour of a real LLM under indirect prompt injection", "Scalability figures and cost estimates in Sections 12 and 13", "Azure service fit (candidates only)"].forEach((t) => add(bullet(t)));
add(h3("Known limitations of the synthetic evaluation"));
["Seeded misconfigurations show detection works, not prevalence", "Roles and purposes are simplified; real organisations have far more", "The PDP covers read access only; write, export and sharing actions are out of scope", "Brand typefaces (Cormorant Garamond, Manrope, IBM Plex Mono) were not installed in the build environment; metrically similar fallbacks were used in this document. dashboard.html references the brand fonts directly."].forEach((t) => add(bullet(t)));

// ---- Appendices ----
add(h1("Appendix A. Role Definitions"));
add(tbl(["Role", "Max level", "Domains", "Purposes", "PII categories readable"],
  Object.entries(R.policy_doc.roles).map(([k, v]) => [k, v.max, v.domains.join(", "), v.purposes.join(", "), v.pii.join(", ")]), [1500, 1350, 1800, 1400, 2976]));
add(gap(80), p("Categories not listed for a role are redacted when the role is otherwise permitted to read the resource. Clearance is a separate per-user attribute compared with the resource level."));
add(h1("Appendix B. Repository and Run Guide"));
add(code(`edtpig_mvp/
  edtpig/            common, classifier, synthetic, policy, graph, rag, agent,
                     audit, drift, risk, simulate, stack
  tests/             test_edtpig.py (32 tests)
  run_tests.py       runs the suite, writes out/test_results.json
  run_demo.py        runs everything, writes charts, dashboard, audit log, results
  build_docx.js      builds this report (Node, docx package)
  out/               dashboard.html, audit_log.jsonl, audit_report.md, figures, results.json

Requirements: Python 3.10+, networkx (core); matplotlib (charts only).
  python3 run_tests.py     # 32 tests
  python3 run_demo.py      # regenerate all evidence
  open out/dashboard.html

Minimal use:
  from edtpig.stack import make_stack
  g, rag, audit, agent = make_stack()
  r = agent.ask("E001", "What is Rahul Mehta's salary?", purpose="work")
  print(r["response"]); print(agent.explain(r["audit_ref"]))`));
add(h1("Appendix C. Full Audit Explanation of the Blocked Request"));
add(code(R.demo.explanation.split("\n").map((l) => (l.length > 112 ? l.slice(0, 111) + "…" : l)).join("\n"), 14));
add(gap(80), p(`Entry hash (SHA-256): \`${R.demo.entry_hash}\`. Ledger verification across the ${R.audit_entries}-entry scenario log: **${R.demo.chain_ok ? "VERIFIED" : "FAILED"}**.`));
add(h1("Appendix D. Core Policy Logic (excerpt)"));
add(code(`def evaluate(s: Subject, r: Resource) -> dict:
    # global deny rules (deny-overrides)
    if s.status != "ACTIVE":                      fired.append("R01-STATUS")
    if r.sensitivity >= 2 and not s.device_trusted: fired.append("R02-DEVICE")
    if s.purpose not in VALID_PURPOSES:           fired.append("R03-PURPOSE")
    if fired: return DENY
    # permit paths
    if r.subject_ids == {s.id} and r.domain in ("HR","FINANCE") and not r.case_file:
        best = (ALL_CATS, "P1-SELF")
    if r.subject_ids <= s.manager_of and r.domain == "HR" and r.sensitivity <= 1:
        best = best or (BASE_CATS, "P2-MANAGER")
    for role in s.roles:                          # P3-ROLE
        if domain ok and level <= role.max and clearance >= level \\
           and (purpose in role.purposes or level < 2):
            keep the candidate that discloses the most categories
    if best is None: return DENY  # R99-DEFAULT-DENY, with every failed path listed
    redact = resource.pii - best.allowed_pii      # obligation
    return ALLOW_REDACTED if redact else ALLOW`, 15));
add(h1("Appendix E. Synthetic Data Guardrails", false));
["National IDs are generated in the 9xx area range that is never issued as a real SSN.", "Emails use the reserved example.com / example.org domains; phones use fictional 555-01xx style numbers.", "Bank strings use the fake bank code SYNT; payment cards are Luhn-valid numbers from a test prefix.", "Names are generated from short lists; any resemblance to real people is coincidental.", "The generator is seeded (42), so every run is identical."].forEach((t) => add(bullet(t)));

// ======================= ASSEMBLY ===========================================================
const hdr = new Header({ children: [new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: C.gold, space: 4 } }, tabStops: [{ type: TabStopType.RIGHT, position: W }],
  children: [new TextRun({ text: "CLOUD DYNASTY", font: MONO, size: 14, color: C.gold, characterSpacing: 40 }), new TextRun({ text: "\tEnterprise Data Trust & Privacy Intelligence Graph", font: MONO, size: 14, color: C.muted })] })] });
const ftr = new Footer({ children: [new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: W }],
  children: [new TextRun({ text: "BEYOND BOUNDARIES. BEYOND TIME.", font: MONO, size: 14, color: C.muted, characterSpacing: 30 }), new TextRun({ children: ["\tPage ", PageNumber.CURRENT], font: MONO, size: 14, color: C.muted })] })] });

const doc = new Document({
  creator: "Cloud Dynasty", title: "Enterprise Data Trust & Privacy Intelligence Graph", description: "Technical delivery report (synthetic-data prototype)",
  styles: {
    default: { document: { run: { font: BODY, size: 20, color: C.text } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: HEAD, size: 44, bold: true, color: C.navy },
        paragraph: { spacing: { before: 0, after: 240 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: C.gold, space: 6 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: HEAD, size: 31, bold: true, color: C.blue },
        paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: BODY, size: 21, bold: true, color: C.violet },
        paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }, { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1000, hanging: 270 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 360 } } } }] },
  ] },
  sections: [
    coverSection,
    { properties: { type: SectionType.NEXT_PAGE, page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: 1300, bottom: 1200, left: 1440, right: 1440, header: 600, footer: 560 } } },
      headers: { default: hdr }, footers: { default: ftr }, children: kids },
  ],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync("out/Enterprise_Data_Trust_Privacy_Intelligence_Graph.docx", b); console.log("docx written", b.length); });
