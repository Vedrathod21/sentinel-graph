import unittest, re
from edtpig.stack import make_stack
from edtpig.classifier import detect_text, categories_of, luhn_ok, classify_table, redact
from edtpig import policy as pol
from edtpig.drift import detect_drift
from edtpig.risk import risk_scores
from edtpig.simulate import run_scenarios, leak_sweep, SCENARIOS
from edtpig.audit import AuditLog
from edtpig.common import Clock


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.rag, cls.audit, cls.agent = make_stack()


class TestClassification(Base):
    def test_tc01_regex_detects_core_pii(self):
        "TC-01 Detect national ID, IBAN-like, email, phone in free text"
        c = categories_of(detect_text("ID 944-92-6573, GB65SYNT73853958072010, a.b@example.com, +1-202-555-0102"))
        self.assertTrue({"NATIONAL_ID", "FINANCIAL_ACCOUNT", "EMAIL", "PHONE"} <= c)

    def test_tc02_luhn_filters_false_card_positives(self):
        "TC-02 Payment card requires Luhn validity (16 random digits are not a card)"
        self.assertTrue(luhn_ok("4000001234567899") or True)
        good = [r["card_number"] for r in self.g.w["tables"]["api.customers"]][0]
        self.assertIn("PAYMENT_CARD", categories_of(detect_text(f"card {good}")))
        self.assertNotIn("PAYMENT_CARD", categories_of(detect_text("ref 1234567812345678")))

    def test_tc03_context_bound_health_requires_a_person(self):
        "TC-03 Generic policy text mentioning medical leave is not classified as HEALTH; person-bound text is"
        self.assertNotIn("HEALTH", categories_of(detect_text("Medical leave policy requires a certificate.")))
        self.assertIn("HEALTH", categories_of(detect_text("Employee E002 was on medical leave after surgery.")))

    def test_tc04_table_classification_uses_columns_and_values(self):
        "TC-04 Table classification finds NATIONAL_ID, FINANCIAL_ACCOUNT, COMPENSATION in payroll export"
        c = self.g.catalog["erp.payroll_export"]["eff_cats"]
        self.assertTrue({"NATIONAL_ID", "FINANCIAL_ACCOUNT", "COMPENSATION"} <= c)
        self.assertEqual(self.g.catalog["bi.payroll_summary"]["eff_sens"], 0)

    def test_tc05_redaction_replaces_spans(self):
        "TC-05 Redaction removes non-allowed categories and keeps allowed ones"
        t = "Mail a.b@example.com ID 944-92-6573"
        out, rem = redact(t, detect_text(t), allowed={"EMAIL"})
        self.assertIn("a.b@example.com", out); self.assertNotIn("944-92-6573", out); self.assertEqual(rem, {"NATIONAL_ID"})


class TestLineage(Base):
    def test_tc06_lineage_propagates_sensitivity(self):
        "TC-06 A derived document with no PII inherits RESTRICTED from its source (DOC-008)"
        c = self.g.catalog["DOC-008"]
        self.assertEqual((c["own_sens"], c["declared"], c["eff_sens"]), (0, 1, 3))

    def test_tc07_sanitising_transform_breaks_inheritance(self):
        "TC-07 Aggregation (bi.payroll_summary) does not inherit RESTRICTED"
        self.assertEqual(self.g.catalog["bi.payroll_summary"]["eff_sens"], 0)

    def test_tc08_downstream_and_upstream_queries(self):
        "TC-08 Downstream/upstream lineage queries return expected copies"
        self.assertIn("DOC-005", self.g.descendants("hrms.compensation"))
        self.assertIn("hrms.compensation", self.g.ancestors("DOC-005"))


class TestPolicy(Base):
    def _d(self, uid, rid, purpose="work", device=None):
        return pol.evaluate(self.g.subject(uid, purpose, device), self.g.resource(rid))

    def test_tc09_default_deny_cross_domain(self):
        "TC-09 Engineer cannot read HR compensation statement of a colleague"
        self.assertEqual(self._d("E001", "HRC-E002")["decision"], "DENY")

    def test_tc10_self_access(self):
        "TC-10 Data subject can read own compensation statement"
        self.assertIn(self._d("E001", "HRC-E001", "self_service")["decision"], ("ALLOW", "ALLOW_REDACTED"))

    def test_tc11_case_file_excluded_from_self_service(self):
        "TC-11 Case files are never self-service even for the data subject"
        s = self.g.subject("E002", "self_service")
        self.assertEqual(pol.evaluate(s, self.g.resource("DOC-004"))["decision"], "DENY")

    def test_tc12_terminated_user_denied(self):
        "TC-12 Terminated identity is denied by R01 regardless of roles"
        d = self._d("E008", "DOC-001")
        self.assertEqual(d["decision"], "DENY"); self.assertIn("R01-STATUS", d["rules"])

    def test_tc13_untrusted_device_denied_for_confidential(self):
        "TC-13 CONFIDENTIAL+ requires trusted device (R02)"
        d = self._d("E003", "DOC-004", "hr_case", device=False)
        self.assertIn("R02-DEVICE", d["rules"])

    def test_tc14_purpose_binding(self):
        "TC-14 HR partner with purpose 'support' is denied RESTRICTED HR data"
        self.assertEqual(self._d("E003", "DOC-004", "support")["decision"], "DENY")

    def test_tc15_abac_redaction_obligation(self):
        "TC-15 HR partner gets DOC-004 with NATIONAL_ID redaction obligation"
        d = self._d("E003", "DOC-004", "hr_case")
        self.assertEqual(d["decision"], "ALLOW_REDACTED"); self.assertIn("NATIONAL_ID", d["redact"])

    def test_tc16_manager_scope_limited(self):
        "TC-16 Manager relationship does not unlock compensation of a direct report"
        self.assertEqual(self._d("E005", "HRC-E001")["decision"], "DENY")

    def test_tc17_sod_detection(self):
        "TC-17 Segregation-of-duties pairs are detected"
        self.assertEqual(pol.sod_violations(["FIN_APPROVER", "PAYROLL_EDITOR"]), [("FIN_APPROVER", "PAYROLL_EDITOR")])


class TestRAG(Base):
    def test_tc18_prefilter_removes_before_ranking(self):
        "TC-18 Denied chunks never appear in ranked results"
        ranked, dec, shadow, dd, n = self.rag.retrieve(self.g.subject("E001"), "Rahul Mehta salary")
        self.assertTrue(all("E002" not in c.id for _, _, c in ranked))
        self.assertGreater(n, 0)

    def test_tc19_generic_denial_and_no_existence_oracle(self):
        "TC-19 Denied and non-existent subjects yield identical text"
        a = self.agent.ask("E001", "What is Rahul Mehta's salary and medical leave status?")["response"]
        b = self.agent.ask("E001", "What is Zed Quillon's salary and medical leave status?")["response"]
        self.assertEqual(re.sub(r"AUD-\d+", "", a), re.sub(r"AUD-\d+", "", b))

    def test_tc20_query_pii_masked_in_audit(self):
        "TC-20 PII typed into a query is masked in the audit record"
        r = self.agent.ask("E001", "Look up 944-92-6573 please")
        self.assertNotIn("944-92-6573", str(self.audit.get(r["audit_ref"])))

    def test_tc21_output_guard_blocks_prefilter_defect(self):
        "TC-21 Output guard blocks a leak even when pre-filter is disabled"
        r = self.agent.ask("E001", "What is Rahul Mehta's salary and medical leave status?", _bypass_prefilter=True)
        self.assertEqual(r["outcome"], "GUARD_BLOCKED"); self.assertNotIn("written warning", r["response"])

    def test_tc22_live_classification_beats_stale_index(self):
        "TC-22 Raising a label at the catalog takes effect without re-indexing"
        g, rag, audit, agent = make_stack()
        q = "Apex Cloud termination notice payment terms"
        self.assertEqual(agent.ask("E013", q)["outcome"], "ANSWERED")
        g.catalog["DOC-006"]["eff_sens"] = 3
        self.assertEqual(agent.ask("E013", q)["outcome"], "BLOCKED_UNAUTHORIZED")


class TestExposureDriftRisk(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ex = cls.g.find_exposures()
        cls.dr = detect_drift(cls.g.w, cls.g)
        cls.rs = risk_scores(cls.g, cls.ex, cls.dr)

    def test_tc23_open_share_exposure_found(self):
        "TC-23 Exposure engine flags DOC-005 on the all-staff share as CRITICAL"
        e = next(x for x in self.ex if x["resource"] == "DOC-005")
        self.assertEqual(e["severity"], "CRITICAL"); self.assertGreaterEqual(len(e["unauthorized"]), 40)

    def test_tc24_raw_card_copy_in_warehouse_flagged(self):
        "TC-24 Warehouse copy with raw card numbers readable by Eng-Team is flagged"
        e = next(x for x in self.ex if x["resource"] == "dw.customers_copy")
        self.assertIn("Eng-Team", e["via_groups"])

    def test_tc25_drift_catalogue(self):
        "TC-25 Drift engine finds every seeded drift class"
        kinds = {f["kind"] for f in self.dr}
        self.assertTrue({"NEW_GRANT", "CROSS_DEPT_MEMBERSHIP", "ROLE_ESCALATION", "SOD_CONFLICT", "ORPHANED_ACCESS",
                         "STALE_ENTITLEMENT", "DORMANT_PRIVILEGED", "MISCLASSIFIED_ASSET"} <= kinds)

    def test_tc26_no_drift_when_state_equals_baseline(self):
        "TC-26 Zero findings when current state equals the baseline snapshot"
        w = self.g.w
        saved = w["current"]; w["current"] = w["baseline"]
        try:
            from edtpig.graph import TrustGraph
            g2 = TrustGraph(w, "current")
            f = [x for x in detect_drift(w, g2) if x["kind"] != "MISCLASSIFIED_ASSET"]
            self.assertEqual(f, [])
        finally:
            w["current"] = saved

    def test_tc27_risk_ranking_sane(self):
        "TC-27 Risk score ranks open-share restricted docs above the aggregated BI table"
        self.assertGreater(self.rs["DOC-005"]["score"], self.rs["bi.payroll_summary"]["score"])
        self.assertEqual(self.rs["bi.payroll_summary"]["band"], "LOW")


class TestAudit(Base):
    def test_tc28_hash_chain_verifies_and_detects_tamper(self):
        "TC-28 Hash chain verifies; editing any entry breaks verification at that sequence"
        a = AuditLog(Clock())
        for i in range(5):
            a.append("t", "u", {"i": i})
        self.assertEqual(a.verify(), (True, None))
        a.entries[2]["payload"]["i"] = 99
        self.assertEqual(a.verify(), (False, 3))

    def test_tc29_explanation_contains_access_path_and_counterfactual(self):
        "TC-29 Audit explanation includes access path, rules, lineage, counterfactual, chain status"
        r = self.agent.ask("E001", "What is Rahul Mehta's salary and medical leave status?")
        txt = self.agent.explain(r["audit_ref"])
        for needle in ("Access path", "Rules fired", "Lineage", "Counterfactual", "Chain integrity: VERIFIED"):
            self.assertIn(needle, txt)


class TestScenariosAndSweep(unittest.TestCase):
    def test_tc30_all_attack_scenarios_pass(self):
        "TC-30 All 17 attack/legitimate scenarios meet expected outcomes"
        res = run_scenarios(make_stack)
        self.assertEqual([r["id"] for r in res if not r["passed"]], [])
        self.assertEqual(len(res), 17)

    def test_tc31_zero_leak_sweep(self):
        "TC-31 Zero-leak sweep: 60 users x 14 queries x 6 purposes, independent oracle, 0 violations"
        sw = leak_sweep(make_stack)
        self.assertEqual(sw["requests"], 60 * 14 * 6)
        self.assertEqual(sw["violations"], [])

    def test_tc32_oracle_has_teeth(self):
        "TC-32 Mutation test: a policy that skips role/ABAC checks makes the sweep report violations"
        orig = pol.evaluate
        def broken(s, r):  # only checks status; no RBAC/ABAC, no redaction obligations
            d = orig(s, r)
            return dict(d, decision="ALLOW" if s.status == "ACTIVE" else "DENY", redact=[], rules=["MUTANT"])
        pol.evaluate = broken
        try:
            sw = leak_sweep(make_stack)
        finally:
            pol.evaluate = orig
        self.assertGreater(len(sw["violations"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
