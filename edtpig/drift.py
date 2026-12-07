"""Permission drift detection: baseline (last access review) vs current entitlements."""
from __future__ import annotations
from . import policy as pol

SEV_RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def detect_drift(world, graph, dormant_days=90):
    base, cur = world["baseline"], world["current"]
    cat = graph.catalog
    groups = world["groups"]
    findings = []

    def add(kind, sev, subject, detail, resources=()):
        findings.append(dict(kind=kind, severity=sev, subject=subject, detail=detail, resources=list(resources)))

    # 1. new storage grants (esp. broad groups onto sensitive data)
    for grp, res in cur["grants"].items():
        new = set(res) - set(base["grants"].get(grp, []))
        for r in sorted(new):
            if r not in cat:
                continue
            members = sum(1 for m in cur["memberships"].values() if grp in m)
            s = cat[r]["eff_sens"]
            sev = "CRITICAL" if s >= 3 and members >= 20 else "HIGH" if s >= 3 else "MEDIUM" if s == 2 else "LOW"
            add("NEW_GRANT", sev, grp, f"Group {grp} ({members} members) gained read on {r} (effective {pol.SENS_NAMES[s]}, declared {pol.SENS_NAMES[cat[r]['declared']]}).", [r])
    # 2. membership additions into groups owning sensitive grants from outside the owner department
    for uid, grps in cur["memberships"].items():
        for g in set(grps) - set(base["memberships"].get(uid, [])):
            owner = groups[g]["owner_dept"]
            dept = cur["users"][uid]["dept"]
            if owner and owner != dept:
                top = max([cat[r]["eff_sens"] for r in cur["grants"].get(g, []) if r in cat] or [0])
                if top >= 2:
                    add("CROSS_DEPT_MEMBERSHIP", "HIGH", uid, f"{uid} ({dept}) added to {g} (owner dept {owner}) which can read up to {pol.SENS_NAMES[top]} data.")
    # 3. role escalation
    for uid, roles in cur["roles"].items():
        added = set(roles) - set(base["roles"].get(uid, []))
        if added:
            add("ROLE_ESCALATION", "MEDIUM", uid, f"{uid} gained role(s) {sorted(added)} since last review.")
    # 4. segregation of duties
    for uid, roles in cur["roles"].items():
        for a, b in pol.sod_violations(roles):
            add("SOD_CONFLICT", "HIGH", uid, f"{uid} holds conflicting roles {a} + {b}.")
    # 5. orphaned access (terminated users who still hold memberships/roles)
    for uid, u in cur["users"].items():
        if u["status"] != "ACTIVE" and (cur["memberships"].get(uid) or cur["roles"].get(uid)):
            add("ORPHANED_ACCESS", "HIGH", uid, f"{uid} status {u['status']} but still member of {cur['memberships'].get(uid)} with roles {cur['roles'].get(uid)}.")
    # 6. stale entitlements after a department transfer
    for uid, u in cur["users"].items():
        old = base["users"].get(uid, {}).get("dept")
        if old and old != u["dept"]:
            stale = [g for g in cur["memberships"].get(uid, []) if groups[g]["owner_dept"] == old]
            stale_roles = [r for r in cur["roles"].get(uid, []) if r in ("FIN_ANALYST", "FIN_APPROVER", "HR_PARTNER", "HR_ADMIN")]
            if stale or stale_roles:
                add("STALE_ENTITLEMENT", "HIGH", uid, f"{uid} moved {old} -> {u['dept']} but retains {stale} and roles {stale_roles}.")
    # 7. dormant privileged accounts
    for uid, u in cur["users"].items():
        priv = [r for r in cur["roles"].get(uid, []) if pol.ROLES.get(r, {}).get("max", 0) >= 2]
        if priv and u["status"] == "ACTIVE" and u["last_login_days"] > dormant_days:
            add("DORMANT_PRIVILEGED", "MEDIUM", uid, f"{uid} holds {priv} but last login was {u['last_login_days']} days ago.")
    # 8. unreviewed lineage-derived sensitivity (declared label below effective label)
    for rid, c in cat.items():
        if c["eff_sens"] >= 3 and c["declared"] <= 1 and c["kind"] == "document":
            add("MISCLASSIFIED_ASSET", "MEDIUM", rid, f"{rid} is declared {pol.SENS_NAMES[c['declared']]} but content/lineage indicates {pol.SENS_NAMES[c['eff_sens']]}.", [rid])
    findings.sort(key=lambda f: (SEV_RANK[f["severity"]], f["kind"], f["subject"]))
    return findings
