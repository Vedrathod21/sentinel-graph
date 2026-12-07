from .synthetic import build_world
from .graph import TrustGraph
from .rag import PermissionAwareRAG
from .audit import AuditLog
from .agent import TrustAgent
from .common import Clock


def make_stack(seed=42):
    w = build_world(seed)
    g = TrustGraph(w)
    rag = PermissionAwareRAG(g)
    audit = AuditLog(Clock())
    return g, rag, audit, TrustAgent(g, rag, audit)
