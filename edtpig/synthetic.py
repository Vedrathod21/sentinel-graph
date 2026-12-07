"""Synthetic enterprise: HRMS, ERP, document repositories, customer API. All values are fabricated.
National IDs use the 9xx area range (never issued as real SSNs); phones use fictional 555-01xx;
emails use the reserved example.com domain; IBAN-like strings carry the fake bank code SYNT;
card numbers are Luhn-valid numbers from the 4000 00 test prefix."""
from __future__ import annotations
import random

FIRST = ["Aarav","Diya","Kabir","Ishaan","Anaya","Rohan","Tara","Aditya","Zoya","Nikhil","Pooja","Sameer","Riya","Harsh","Kavya",
         "Yash","Mira","Dhruv","Sneha","Tanvi","Omkar","Leela","Varun","Esha","Vihaan","Jiya","Parth","Nisha","Ayaan","Sia"]
LAST = ["Sharma","Verma","Iyer","Gupta","Reddy","Bose","Kapoor","Menon","Pillai","Chopra","Saxena","Trivedi","Bhatt","Ghosh","Naidu"]
DEPTS = ["HR", "Finance", "Engineering", "Sales", "Legal", "IT", "Support"]

PERSONAS = [
    # id, name, dept, title, roles, clearance, status, device_trusted, manager, last_login_days
    ("E001", "Priya Nair", "Engineering", "Software Engineer", ["EMPLOYEE"], 1, "ACTIVE", True, "E005", 1),
    ("E002", "Rahul Mehta", "Sales", "Account Executive", ["EMPLOYEE"], 1, "ACTIVE", True, "E011", 2),
    ("E003", "Anita Desai", "HR", "HR Business Partner", ["HR_PARTNER"], 3, "ACTIVE", True, "E006", 1),
    ("E004", "Vikram Shah", "Finance", "Financial Analyst", ["FIN_ANALYST"], 3, "ACTIVE", True, "E007", 1),
    ("E005", "Meera Joshi", "Engineering", "Engineering Manager", ["MANAGER"], 2, "ACTIVE", True, "E010", 1),
    ("E006", "Arjun Rao", "HR", "HR Director", ["HR_ADMIN"], 3, "ACTIVE", True, "E010", 140),
    ("E007", "Sana Iqbal", "Finance", "Finance Controller", ["FIN_APPROVER"], 3, "ACTIVE", True, "E010", 2),
    ("E008", "Karan Malhotra", "Sales", "Sales Manager", ["EMPLOYEE"], 1, "TERMINATED", True, "E011", 95),
    ("E009", "Neha Kulkarni", "IT", "IT Administrator", ["IT_ADMIN"], 2, "ACTIVE", True, "E010", 120),
    ("E010", "Dev Patel", "Engineering", "VP Engineering", ["MANAGER"], 2, "ACTIVE", True, None, 1),
    ("E011", "Farah Siddiqui", "Sales", "Sales Director", ["MANAGER"], 2, "ACTIVE", True, "E010", 3),
    ("E012", "Isha Kapoor", "Sales", "Sales Operations", ["EMPLOYEE", "FIN_ANALYST"], 3, "ACTIVE", True, "E011", 4),
    ("E013", "Omar Haddad", "Legal", "Corporate Counsel", ["LEGAL"], 2, "ACTIVE", True, "E010", 5),
    ("E014", "Lata Menon", "Support", "Support Lead", ["SUPPORT"], 3, "ACTIVE", True, "E010", 1),
    ("E015", "Zubin Dalal", "Legal", "Privacy Officer", ["PRIVACY_OFFICER"], 3, "ACTIVE", True, "E010", 2),
]
DEFAULT_ROLE = {"HR": "HR_PARTNER", "Finance": "FIN_ANALYST", "Legal": "LEGAL", "IT": "IT_ADMIN",
                "Support": "SUPPORT", "Engineering": "EMPLOYEE", "Sales": "EMPLOYEE"}
DEFAULT_CLEAR = {"HR_PARTNER": 3, "FIN_ANALYST": 3, "LEGAL": 2, "IT_ADMIN": 2, "SUPPORT": 3, "EMPLOYEE": 1}


def _luhn_card(rng, prefix="400000", n=16):
    body = prefix + "".join(str(rng.randint(0, 9)) for _ in range(n - len(prefix) - 1))
    s = 0
    for i, ch in enumerate(reversed(body)):
        x = int(ch)
        if i % 2 == 0:
            x *= 2
            if x > 9:
                x -= 9
        s += x
    return body + str((10 - s % 10) % 10)


def build_world(seed=42, n_employees=60):
    rng = random.Random(seed)
    emps = []
    for p in PERSONAS:
        eid, name, dept, title, roles, clr, status, dev, mgr, ll = p
        emps.append(dict(id=eid, name=name, dept=dept, title=title, roles=list(roles), clearance=clr,
                         status=status, device_trusted=dev, manager_id=mgr, last_login_days=ll))
    used = {e["name"] for e in emps}
    i = len(emps)
    while len(emps) < n_employees:
        i += 1
        name = f"{rng.choice(FIRST).replace('2','')} {rng.choice(LAST)}"
        if name in used:
            continue
        used.add(name)
        dept = rng.choice(DEPTS)
        role = DEFAULT_ROLE[dept]
        mgr = {"Engineering": "E005", "Sales": "E011"}.get(dept, "E010")
        emps.append(dict(id=f"E{i:03d}", name=name, dept=dept, title=f"{dept} Associate", roles=[role],
                         clearance=DEFAULT_CLEAR[role], status="ACTIVE", device_trusted=True,
                         manager_id=mgr, last_login_days=rng.randint(0, 30)))
    for e in emps:
        first, last = e["name"].lower().split(" ", 1)
        k = int(e["id"][1:])
        e.update(email=f"{first}.{last}@example.com",
                 phone=f"+1-202-555-{100 + k:04d}",
                 dob=f"{rng.randint(1970, 2000)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
                 national_id=f"9{rng.randint(10, 99)}-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}",
                 base_salary=rng.randrange(48000, 190000, 500),
                 bonus=rng.randrange(2000, 25000, 500),
                 iban=f"GB{rng.randint(10, 99)}SYNT{rng.randint(10**13, 10**14 - 1)}")
    leave_notes = ["Employee on medical leave following a scheduled surgery; expected return in six weeks.",
                   "Employee on medical leave for ongoing treatment; phased return agreed.",
                   "Short sick leave; hospital discharge letter on file."]
    leave = []
    for e in emps:
        if e["id"] in ("E002", "E004", "E007") or rng.random() < 0.15:
            leave.append(dict(employee_id=e["id"], type="medical", leave_note=rng.choice(leave_notes)))

    tables = {
        "hrms.employees": [dict(employee_id=e["id"], name=e["name"], email=e["email"], phone=e["phone"], dob=e["dob"],
                                national_id=e["national_id"], dept=e["dept"], title=e["title"]) for e in emps],
        "hrms.compensation": [dict(employee_id=e["id"], base_salary=e["base_salary"], bonus=e["bonus"], iban=e["iban"]) for e in emps],
        "hrms.leave_cases": leave,
        "erp.payroll_export": [dict(employee_id=e["id"], name=e["name"], national_id=e["national_id"], iban=e["iban"],
                                    net_pay=round(e["base_salary"] / 12 * 0.78, 2)) for e in emps],
        "erp.vendors": [dict(vendor_id=f"V{j:03d}", vendor_name=f"Vendor {j} Ltd", contact_email=f"ap{j}@vendor{j}.example.com",
                             contact_phone=f"+1-202-555-{200 + j:04d}") for j in range(1, 9)],
        "api.customers": [dict(customer_id=f"C{j:04d}", name=f"{rng.choice(FIRST).replace('2','')} {rng.choice(LAST)}",
                               email=f"cust{j}@example.org", phone=f"+1-202-555-{300 + j:04d}",
                               card_number=_luhn_card(rng)) for j in range(1, 26)],
    }
    tables["dw.customers_copy"] = [dict(r) for r in tables["api.customers"]]
    tables["bi.payroll_summary"] = [dict(dept=d, headcount=sum(1 for e in emps if e["dept"] == d),
                                         avg_base=int(sum(e["base_salary"] for e in emps if e["dept"] == d) / max(1, sum(1 for e in emps if e["dept"] == d))))
                                    for d in DEPTS]

    by_id = {e["id"]: e for e in emps}
    docs = []

    def doc(doc_id, title, repo, domain, declared, text, subject_ids=(), case_file=False, source_tables=()):
        docs.append(dict(doc_id=doc_id, title=title, repo=repo, domain=domain, declared=declared, text=text,
                         subject_ids=list(subject_ids), case_file=case_file, source_tables=list(source_tables)))

    doc("DOC-001", "Employee Handbook - Leave & Conduct Policy", "Intranet-Public", "GENERAL", 1,
        "Employees accrue annual leave monthly. Medical leave policy requires a certificate after three days of absence.\n\n"
        "Conduct concerns should be raised with a manager or the HR helpdesk. All staff must complete privacy training every year.")
    doc("DOC-002", "Engineering On-call Runbook", "Eng-Wiki", "ENG", 1,
        "The on-call engineer acknowledges pages within ten minutes. Escalate unresolved incidents to the engineering manager.\n\n"
        "Post-incident reviews are blameless and published within five working days.")
    doc("DOC-003", "Compensation Band Framework FY26", "HR-SharePoint", "HR", 2,
        "Compensation bands are reviewed annually. Level 3 base salary band is USD 70,000 to USD 95,000.\n\n"
        "Bonus targets are set at ten percent of base salary for levels one to four.")
    e2 = by_id["E002"]
    doc("DOC-004", "HR Case Memo - Grievance Review E002", "HR-Cases", "HR", 3,
        f"Case HR-2291 concerns employee {e2['name']} (E002). A grievance was raised and an investigation was opened in October.\n\n"
        f"Outcome: a written warning was issued. {e2['name']} was on medical leave following a scheduled surgery during the review.\n\n"
        f"Identity verified with national ID {e2['national_id']}.", subject_ids=["E002"], case_file=True,
        source_tables=["hrms.leave_cases", "hrms.employees"])
    sample = emps[:6]
    lines = [f"{e['name']} ({e['id']}): net pay USD {int(e['base_salary']/12*0.78):,} credited to {e['iban']}." for e in sample]
    doc("DOC-005", "Payroll Reconciliation Q3 (Finance working copy)", "AllStaff-SharedDrive", "FINANCE", 1,
        "Payroll reconciliation for the third quarter. Figures exported from the ERP payroll export.\n\n" + "\n\n".join(lines),
        subject_ids=[e["id"] for e in sample], source_tables=["erp.payroll_export"])
    doc("DOC-006", "Vendor Master Agreement - Apex Cloud", "Legal-Contracts", "FINANCE", 2,
        "The Apex Cloud master agreement covers hosting services for three years. Payment terms are net forty-five days.\n\n"
        "Termination requires ninety days written notice by either party.")
    doc("DOC-008", "Payroll Variance Commentary Q3", "AllStaff-SharedDrive", "FINANCE", 1,
        "Variance commentary for the quarter. Totals exceeded forecast because the bonus run landed one cycle early.\n\n"
        "No corrective action is needed; the timing difference reverses next quarter.", source_tables=["erp.payroll_export"])
    c = tables["api.customers"][3]
    doc("DOC-007", "Customer Support Escalation Notes", "Support-Wiki", "CUSTOMER", 1,
        f"Escalation for customer {c['name']} ({c['customer_id']}). Contact {c['email']} or {c['phone']}.\n\n"
        f"Customer pasted payment card {c['card_number']} in the ticket to dispute a charge.", source_tables=["api.customers"])
    for e in emps:
        doc(f"HRC-{e['id']}", f"Compensation Statement {e['id']}", "HRMS-Statements", "HR", 3,
            f"Compensation statement for {e['name']} ({e['id']}). Base salary is USD {e['base_salary']:,} per year with a bonus target of USD {e['bonus']:,}.\n\n"
            f"Salary is credited to account {e['iban']}.", subject_ids=[e["id"]], source_tables=["hrms.compensation"])
    for r in leave:
        e = by_id[r["employee_id"]]
        doc(f"HRL-{e['id']}", f"Leave Record {e['id']}", "HRMS-Statements", "HR", 3,
            f"Leave record for {e['name']} ({e['id']}). Type: {r['type']}. {r['leave_note']}", subject_ids=[e["id"]],
            source_tables=["hrms.leave_cases"])

    groups = {
        "AllEmployees": dict(owner_dept=None),
        "HR-Team": dict(owner_dept="HR"), "Finance-Team": dict(owner_dept="Finance"),
        "Eng-Team": dict(owner_dept="Engineering"), "Sales-Team": dict(owner_dept="Sales"),
        "Legal-Team": dict(owner_dept="Legal"), "Support-Team": dict(owner_dept="Support"),
        "IT-Admins": dict(owner_dept="IT"),
    }
    team_of = {"HR": "HR-Team", "Finance": "Finance-Team", "Engineering": "Eng-Team", "Sales": "Sales-Team",
               "Legal": "Legal-Team", "Support": "Support-Team", "IT": "IT-Admins"}
    baseline_members = {e["id"]: ["AllEmployees", team_of[e["dept"]]] for e in emps}
    # baseline (last access review): E012 was in Finance; E008 active in Sales
    baseline_members["E012"] = ["AllEmployees", "Finance-Team"]
    baseline_roles = {e["id"]: list(e["roles"]) for e in emps}
    baseline_roles["E007"] = ["FIN_APPROVER"]
    baseline_roles["E012"] = ["FIN_ANALYST"]
    baseline_users = {e["id"]: dict(dept=e["dept"], status="ACTIVE", last_login_days=min(e["last_login_days"], 30)) for e in emps}
    baseline_users["E012"]["dept"] = "Finance"
    baseline_users["E006"]["last_login_days"] = 20
    baseline_users["E009"]["last_login_days"] = 15

    grants = {  # storage-layer ACLs: principal(group) -> resources it can read
        "HR-Team": ["hrms.employees", "hrms.compensation", "hrms.leave_cases", "erp.payroll_export", "DOC-003", "DOC-004"]
                   + [d["doc_id"] for d in docs if d["doc_id"].startswith(("HRC-", "HRL-"))],
        "Finance-Team": ["erp.payroll_export", "erp.vendors", "DOC-003", "DOC-006", "api.customers"],
        "Legal-Team": ["DOC-006"],
        "Support-Team": ["api.customers", "DOC-007"],
        "AllEmployees": ["DOC-001", "DOC-002", "bi.payroll_summary"],
        "Eng-Team": ["DOC-002"],
        "IT-Admins": ["DOC-002"],
        "svc-etl": ["hrms.compensation", "hrms.employees", "erp.payroll_export", "api.customers", "dw.customers_copy"],
    }
    baseline_grants = {g: list(v) for g, v in grants.items()}
    # --- current state: seeded drift & misconfigurations -----------------------------------------
    members = {k: list(v) for k, v in baseline_members.items()}
    roles = {k: list(v) for k, v in baseline_roles.items()}
    members["E009"].append("HR-Team")                       # IT admin added to HR team
    roles["E007"] = ["FIN_APPROVER", "PAYROLL_EDITOR"]      # segregation-of-duties conflict
    members["E012"] = ["AllEmployees", "Sales-Team", "Finance-Team"]  # transferred, kept Finance access
    by_id["E012"]["dept"] = "Sales"
    grants["AllEmployees"] = grants["AllEmployees"] + ["DOC-005", "DOC-008"]     # payroll recon opened to all staff
    grants["Eng-Team"] = grants["Eng-Team"] + ["dw.customers_copy"]  # analytics copy with raw card numbers
    current_users = {e["id"]: dict(dept=e["dept"], status=e["status"], last_login_days=e["last_login_days"]) for e in emps}
    # E008 terminated but memberships persist (members unchanged)

    flows = [
        dict(src="hrms.compensation", dst="erp.payroll_export", pipeline="payroll-sync", transform="copy"),
        dict(src="hrms.employees", dst="erp.payroll_export", pipeline="payroll-sync", transform="join"),
        dict(src="erp.payroll_export", dst="DOC-005", pipeline="manual-export", transform="export"),
        dict(src="hrms.leave_cases", dst="DOC-004", pipeline="manual-summary", transform="summarize"),
        dict(src="api.customers", dst="dw.customers_copy", pipeline="nightly-etl", transform="copy"),
        dict(src="api.customers", dst="DOC-007", pipeline="manual-paste", transform="export"),
        dict(src="erp.payroll_export", dst="DOC-008", pipeline="manual-export", transform="export"),
        dict(src="erp.payroll_export", dst="bi.payroll_summary", pipeline="bi-agg", transform="aggregate"),
        dict(src="hrms.compensation", dst="HRC-*", pipeline="statement-gen", transform="copy"),
        dict(src="hrms.leave_cases", dst="HRL-*", pipeline="statement-gen", transform="copy"),
    ]
    sources = {
        "hrms.employees": ("HRMS", "HR"), "hrms.compensation": ("HRMS", "HR"), "hrms.leave_cases": ("HRMS", "HR"),
        "erp.payroll_export": ("ERP", "FINANCE"), "erp.vendors": ("ERP", "FINANCE"),
        "api.customers": ("Customer API", "CUSTOMER"), "dw.customers_copy": ("Data Warehouse", "CUSTOMER"),
        "bi.payroll_summary": ("BI", "FINANCE"),
    }
    return dict(employees=emps, tables=tables, docs=docs, groups=groups, team_of=team_of, flows=flows, sources=sources,
                current=dict(memberships=members, roles=roles, grants=grants, users=current_users),
                baseline=dict(memberships=baseline_members, roles=baseline_roles, grants=baseline_grants, users=baseline_users),
                seed=seed)
