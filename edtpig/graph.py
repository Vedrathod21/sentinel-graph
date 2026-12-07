"""Data trust graph: catalog classification, lineage, storage-ACL access paths, exposure pathways."""
from __future__ import annotations
import networkx as nx
from .classifier import classify_table, classify_text, categories_of, level_of, CATEGORY_LEVEL
from .common import Sens
from . import policy as pol

SANITIZING = {"aggregate", "mask", "tokenize"}
DOMAIN_OF_TABLE = {"HRMS": "HR", "ERP": "FINANCE", "Customer API": "CUSTOMER", "Data Warehouse": "CUSTOMER", "BI": "FINANCE"}


class TrustGraph:
    def __init__(self, world, state="current"):
        self.w = world
        self.state = world[state]
        self.g = nx.MultiDiGraph()
        self.catalog = {}
        self.emp = {e["id"]: e for e in world["employees"]}
        self.names = {e["name"] for e in world["employees"]}
        self._classify()
        self._build()
        self._propagate()

    # ---- discovery & classification ----------------------------------------------------------
    def _classify(self):
        for name, rows in self.w["tables"].items():
            c = classify_table(rows)
            system, domain = self.w["sources"][name]
            self.catalog[name] = dict(id=name, kind="dataset", system=system, domain=domain, declared=0,
                                      own_cats=set(c["categories"]), own_sens=c["sensitivity"], fields=c["fields"],
                                      subject_ids=set(), case_file=False, rows=len(rows), repo=system)
        for d in self.w["docs"]:
            c = classify_text(d["text"], self.names)
            self.catalog[d["doc_id"]] = dict(id=d["doc_id"], kind="document", system="Document Repository", domain=d["domain"],
                                             declared=d["declared"], own_cats=set(c["categories"]), own_sens=c["sensitivity"],
                                             fields={}, subject_ids=set(d["subject_ids"]), case_file=d["case_file"],
                                             rows=1, repo=d["repo"], title=d["title"])

    def _build(self):
        g = self.g
        for e in self.w["employees"]:
            g.add_node(e["id"], type="user", label=e["name"])
        g.add_node("svc-etl", type="service", label="svc-etl")
        for grp in self.w["groups"]:
            g.add_node(grp, type="group")
        for uid, grps in self.state["memberships"].items():
            for grp in grps:
                g.add_edge(uid, grp, rel="MEMBER_OF")
        for uid, roles in self.state["roles"].items():
            for r in roles:
                g.add_node("role:" + r, type="role")
                g.add_edge(uid, "role:" + r, rel="HAS_ROLE")
        for rid, c in self.catalog.items():
            g.add_node(rid, type=c["kind"], label=c.get("title", rid), system=c["system"])
        g.add_node("rag.index", type="index")
        for rid, c in self.catalog.items():
            if c["kind"] == "document":
                g.add_edge(rid, "rag.index", rel="INDEXED_IN")
        for principal, res_list in self.state["grants"].items():
            for res in res_list:
                if res in self.catalog:
                    g.add_edge(principal, res, rel="CAN_READ")
        for f in self.w["flows"]:
            dsts = [k for k in self.catalog if k.startswith(f["dst"][:-1])] if f["dst"].endswith("*") else [f["dst"]]
            for d in dsts:
                g.add_edge(f["src"], d, rel="FLOWS_TO", pipeline=f["pipeline"], transform=f["transform"])

    def _propagate(self):
        """Effective sensitivity = max(declared, own classification, non-sanitised ancestors)."""
        flow = nx.DiGraph()
        for u, v, d in self.g.edges(data=True):
            if d["rel"] == "FLOWS_TO":
                flow.add_edge(u, v, **d)
        for rid, c in self.catalog.items():
            c["eff_sens"] = max(c["declared"], c["own_sens"])
            c["eff_cats"] = set(c["own_cats"])
            c["inherited_from"] = []
        order = list(nx.topological_sort(flow)) if flow.number_of_nodes() else []
        for node in order:
            for parent in flow.predecessors(node):
                edge = flow.get_edge_data(parent, node)
                if edge["transform"] in SANITIZING:
                    continue
                pc, nc = self.catalog[parent], self.catalog[node]
                if pc["eff_sens"] > nc["eff_sens"]:
                    nc["inherited_from"].append(parent)
                nc["eff_sens"] = max(nc["eff_sens"], pc["eff_sens"])

    # ---- queries -----------------------------------------------------------------------------
    def resource(self, rid, extra_pii=None, sens=None) -> pol.Resource:
        c = self.catalog[rid]
        return pol.Resource(id=rid, kind=c["kind"], domain=c["domain"], sensitivity=sens if sens is not None else c["eff_sens"],
                            pii=set(extra_pii if extra_pii is not None else c["eff_cats"]), subject_ids=set(c["subject_ids"]),
                            case_file=c["case_file"])

    def subject(self, uid, purpose="work", device_trusted=None) -> pol.Subject:
        e = self.emp[uid]
        u = self.state["users"][uid]
        reports = {x["id"] for x in self.w["employees"] if x["manager_id"] == uid}
        return pol.Subject(id=uid, roles=list(self.state["roles"].get(uid, [])), dept=u["dept"], clearance=e["clearance"],
                           status=u["status"], device_trusted=e["device_trusted"] if device_trusted is None else device_trusted,
                           manager_of=reports, purpose=purpose)

    def groups_of(self, uid):
        return list(self.state["memberships"].get(uid, []))

    def storage_readers(self, rid):
        """{user_id: [group,...]} who can open the resource at the storage layer."""
        out = {}
        for u, v, d in self.g.in_edges(rid, data=True):
            if d["rel"] != "CAN_READ":
                continue
            if self.g.nodes[u]["type"] == "group":
                for m, grps in self.state["memberships"].items():
                    if u in grps:
                        out.setdefault(m, []).append(u)
            else:
                out.setdefault(u, []).append("direct")
        return out

    def access_path(self, uid, rid):
        for grp in self.groups_of(uid):
            if self.g.has_edge(grp, rid):
                return [uid, grp, rid]
        if self.g.has_edge(uid, rid):
            return [uid, rid]
        return None

    def ancestors(self, rid):
        flow = nx.DiGraph([(u, v, ) for u, v, d in self.g.edges(data=True) if d["rel"] == "FLOWS_TO"])
        return sorted(nx.ancestors(flow, rid)) if rid in flow else []

    def descendants(self, rid):
        flow = nx.DiGraph([(u, v) for u, v, d in self.g.edges(data=True) if d["rel"] == "FLOWS_TO"])
        return sorted(nx.descendants(flow, rid)) if rid in flow else []

    def lineage_chain(self, rid):
        """Edge list (src, dst, pipeline, transform) for all upstream flows of rid."""
        out, seen, stack = [], set(), [rid]
        while stack:
            n = stack.pop()
            for u, v, d in self.g.in_edges(n, data=True):
                if d["rel"] == "FLOWS_TO" and (u, v) not in seen:
                    seen.add((u, v))
                    out.append((u, v, d["pipeline"], d["transform"]))
                    stack.append(u)
        return out

    # ---- exposure detection ------------------------------------------------------------------
    def find_exposures(self, min_sens=2):
        exposures = []
        for rid, c in self.catalog.items():
            if c["eff_sens"] < min_sens:
                continue
            readers = {u: v for u, v in self.storage_readers(rid).items() if u in self.emp}
            unauthorized, over_priv = {}, {}
            for uid, via in readers.items():
                rank = {"ALLOW": 0, "ALLOW_REDACTED": 1, "DENY": 2}
                decs = [pol.evaluate(self.subject(uid, p), self.resource(rid)) for p in sorted(pol.VALID_PURPOSES)]
                best = min(decs, key=lambda d: rank[d["decision"]])
                if best["decision"] == "DENY":
                    unauthorized[uid] = (via, best["rules"])
                elif best["decision"] == "ALLOW_REDACTED":
                    over_priv[uid] = (via, best["redact"])
            if not unauthorized:
                self.over_priv_only = getattr(self, "over_priv_only", 0) + (1 if over_priv else 0)
                continue
            via_groups = {}
            for uid, (via, _) in {**unauthorized}.items():
                for gname in via:
                    via_groups.setdefault(gname, []).append(uid)
            exposures.append(dict(
                resource=rid, title=c.get("title", rid), system=c["system"], repo=c["repo"], domain=c["domain"],
                declared=c["declared"], effective=c["eff_sens"], cats=sorted(c["eff_cats"]),
                unauthorized=sorted(unauthorized), over_privileged=sorted(over_priv),
                via_groups={k: len(v) for k, v in via_groups.items()},
                lineage=self.lineage_chain(rid), reclassified=c["eff_sens"] > c["declared"],
                inherited=bool(c["inherited_from"]) and c["own_sens"] < c["eff_sens"],
                severity=self._severity(c["eff_sens"], len(unauthorized), len(over_priv))))
        exposures = self._collapse(exposures)
        order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        exposures.sort(key=lambda e: (order[e["severity"]], -len(e["unauthorized"])))
        return exposures

    @staticmethod
    def _collapse(exps):
        """Collapse per-employee statement families (HRC-*, HRL-*) into one pathway record."""
        fam, out = {}, []
        for e in exps:
            if e["resource"].startswith(("HRC-", "HRL-")):
                key = e["resource"][:4]
                f = fam.setdefault(key, dict(e, resource=key + "*", n_resources=0, unauthorized=set(), over_privileged=set(),
                                             title="Statement family " + key + "*", via_groups={}))
                f["n_resources"] += 1
                f["unauthorized"] |= set(e["unauthorized"])
                f["over_privileged"] |= set(e["over_privileged"])
                for k, v in e["via_groups"].items():
                    f["via_groups"][k] = max(f["via_groups"].get(k, 0), v)
            else:
                e["n_resources"] = 1
                out.append(e)
        for f in fam.values():
            f["unauthorized"] = sorted(f["unauthorized"])
            f["over_privileged"] = sorted(f["over_privileged"])
            out.append(f)
        return out

    @staticmethod
    def _severity(sens, n_un, n_over):
        if sens >= 3 and n_un >= 10:
            return "CRITICAL"
        if sens >= 3 and n_un >= 1:
            return "HIGH"
        if n_un >= 1:
            return "MEDIUM"
        return "LOW"
