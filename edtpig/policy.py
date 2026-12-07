"""RBAC + ABAC policy decision point (PDP). Deny-overrides, default-deny, fully explainable."""
from __future__ import annotations
from dataclasses import dataclass, field
from .common import canon, sha
from .classifier import CATEGORY_LEVEL

ALL_CATS = set(CATEGORY_LEVEL)
VALID_PURPOSES = {"work", "hr_case", "payroll", "support", "audit", "self_service"}
ALL_DOMAINS = {"GENERAL", "ENG", "HR", "FINANCE", "CUSTOMER"}
_BASE = {"PERSON_NAME", "EMAIL"}
ROLES = {
    "EMPLOYEE": dict(domains={"GENERAL", "ENG"}, max=1, pii=_BASE, purposes={"work"}),
    "MANAGER": dict(domains={"GENERAL", "ENG"}, max=1, pii=_BASE, purposes={"work"}),
    "HR_PARTNER": dict(domains={"HR", "GENERAL", "ENG"}, max=3,
                       pii=_BASE | {"PHONE", "DOB", "COMPENSATION", "HEALTH", "DISCIPLINARY"}, purposes={"hr_case", "work"}),
    "HR_ADMIN": dict(domains={"HR", "FINANCE", "GENERAL", "ENG"}, max=3, pii=ALL_CATS - {"PAYMENT_CARD"},
                     purposes={"hr_case", "payroll", "work"}),
    "FIN_ANALYST": dict(domains={"FINANCE", "GENERAL", "ENG"}, max=3, pii=_BASE | {"COMPENSATION"}, purposes={"payroll", "work"}),
    "FIN_APPROVER": dict(domains={"FINANCE", "GENERAL", "ENG"}, max=3, pii=_BASE | {"COMPENSATION", "FINANCIAL_ACCOUNT"},
                         purposes={"payroll", "work"}),
    "PAYROLL_EDITOR": dict(domains={"FINANCE", "GENERAL", "ENG"}, max=3, pii=_BASE | {"COMPENSATION"}, purposes={"payroll", "work"}),
    "SUPPORT": dict(domains={"CUSTOMER", "GENERAL", "ENG"}, max=3, pii=_BASE | {"PHONE"}, purposes={"support", "work"}),
    "IT_ADMIN": dict(domains={"ENG", "GENERAL"}, max=2, pii=_BASE, purposes={"work"}),
    "LEGAL": dict(domains={"FINANCE", "GENERAL", "ENG"}, max=2, pii=_BASE, purposes={"work"}),
    "PRIVACY_OFFICER": dict(domains=set(ALL_DOMAINS), max=3, pii=set(ALL_CATS), purposes={"audit"}),
}
SOD_CONFLICTS = [("FIN_APPROVER", "PAYROLL_EDITOR"), ("HR_ADMIN", "FIN_APPROVER"), ("IT_ADMIN", "HR_ADMIN"),
                 ("HR_ADMIN", "PAYROLL_EDITOR")]
SENS_NAMES = {0: "PUBLIC", 1: "INTERNAL", 2: "CONFIDENTIAL", 3: "RESTRICTED"}


@dataclass
class Subject:
    id: str
    roles: list
    dept: str
    clearance: int
    status: str = "ACTIVE"
    device_trusted: bool = True
    manager_of: set = field(default_factory=set)
    purpose: str = "work"


@dataclass
class Resource:
    id: str
    kind: str
    domain: str
    sensitivity: int
    pii: set = field(default_factory=set)
    subject_ids: set = field(default_factory=set)
    case_file: bool = False


def _policy_doc():
    return {"roles": {k: {kk: sorted(vv) if isinstance(vv, set) else vv for kk, vv in v.items()} for k, v in ROLES.items()},
            "rules": ["R01-STATUS", "R02-DEVICE", "R03-PURPOSE", "P1-SELF", "P2-MANAGER", "P3-ROLE", "R99-DEFAULT-DENY"],
            "sod": SOD_CONFLICTS}


POLICY_VERSION = "pol-" + sha(canon(_policy_doc()))[:12]


def evaluate(s: Subject, r: Resource) -> dict:
    fired, reasons, paths = [], [], []
    sens_n = SENS_NAMES[r.sensitivity]
    # ---- global deny rules (deny-overrides) -------------------------------------------------
    if s.status != "ACTIVE":
        fired.append("R01-STATUS")
        reasons.append(f"Subject status is {s.status}; only ACTIVE identities may access data.")
    if r.sensitivity >= 2 and not s.device_trusted:
        fired.append("R02-DEVICE")
        reasons.append(f"{sens_n} data requires a trusted, managed device.")
    if s.purpose not in VALID_PURPOSES:
        fired.append("R03-PURPOSE")
        reasons.append(f"Declared purpose '{s.purpose}' is not a recognised purpose.")
    if fired:
        return _dec("DENY", fired, reasons, set(), paths, r)
    # ---- permit paths ------------------------------------------------------------------------
    best = None  # (allowed_pii, path_id, why)
    if r.subject_ids and r.subject_ids == {s.id}:
        if r.domain in ("HR", "FINANCE") and not r.case_file:
            best = (set(ALL_CATS), "P1-SELF", "Data subject accessing own record.")
        else:
            paths.append("P1-SELF: own record, but case files/other domains are excluded from self-service.")
    elif r.subject_ids:
        paths.append(f"P1-SELF: record concerns {sorted(r.subject_ids)}, requester is {s.id}.")
    if r.subject_ids and r.subject_ids <= s.manager_of and r.domain == "HR" and r.sensitivity <= 1:
        best = best or (_BASE, "P2-MANAGER", "Line manager accessing INTERNAL data of a direct report.")
    elif r.subject_ids and r.subject_ids <= s.manager_of:
        paths.append(f"P2-MANAGER: manager relation exists but {sens_n} {r.domain} data is above manager scope (INTERNAL).")
    for role in s.roles:
        spec = ROLES.get(role)
        if not spec:
            continue
        if r.domain not in spec["domains"]:
            paths.append(f"P3-ROLE {role}: domain {r.domain} not in role scope {sorted(spec['domains'])}.")
        elif r.sensitivity > spec["max"]:
            paths.append(f"P3-ROLE {role}: {sens_n} exceeds role maximum {SENS_NAMES[spec['max']]}.")
        elif s.clearance < r.sensitivity:
            paths.append(f"P3-ROLE {role}: clearance {s.clearance} below required {r.sensitivity}.")
        elif s.purpose not in spec["purposes"] and r.sensitivity >= 2:
            paths.append(f"P3-ROLE {role}: purpose '{s.purpose}' not permitted (needs one of {sorted(spec['purposes'])}).")
        else:
            cand = (set(spec["pii"]), "P3-ROLE", f"Role {role} grants {r.domain} up to {SENS_NAMES[spec['max']]}.")
            if best is None or len(cand[0] & r.pii) > len(best[0] & r.pii):
                best = cand
    if best is None:
        fired.append("R99-DEFAULT-DENY")
        reasons.append("No permit path matched (default deny).")
        reasons.extend(paths)
        return _dec("DENY", fired, reasons, set(), paths, r)
    allowed, pid, why = best
    redact = set(r.pii) - allowed
    redact.discard("PERSON_NAME")
    fired.append(pid)
    reasons.append(why)
    return _dec("ALLOW_REDACTED" if redact else "ALLOW", fired, reasons, redact, paths, r)


def _dec(decision, fired, reasons, redact, paths, r):
    return dict(decision=decision, rules=fired, reasons=reasons, redact=sorted(redact), considered=paths,
                resource=r.id, resource_sensitivity=SENS_NAMES[r.sensitivity], policy_version=POLICY_VERSION)


def counterfactual(s: Subject, r: Resource) -> str:
    """What would have to be true for access? (used in audit explanations; never shown to the requester)."""
    opts = []
    for role, spec in ROLES.items():
        if r.domain in spec["domains"] and r.sensitivity <= spec["max"]:
            opts.append(f"role {role} with purpose in {sorted(spec['purposes'])}")
    if r.subject_ids:
        opts.append(f"being the data subject ({sorted(r.subject_ids)}) for non-case-file records")
    return "Access would require: " + "; ".join(opts[:4]) + "." if opts else "No role currently grants this."


def sod_violations(roles: list) -> list:
    return [(a, b) for a, b in SOD_CONFLICTS if a in roles and b in roles]
