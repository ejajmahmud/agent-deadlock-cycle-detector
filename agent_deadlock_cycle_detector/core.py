"""Core iterative Tarjan SCC analyzer for multi-agent deadlocks, delegation cycles, and ping-pong loops."""
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


VALID_EDGE_TYPES = frozenset({"DELEGATES_TO", "WAITS_FOR", "HANDOFF_TO"})


class DeadlockError(ValueError):
    """Raised on invalid swarm graph edges or types."""


@dataclass(frozen=True)
class AgentEdge:
    """Directed dependency, lock-wait, or handoff edge in a multi-agent swarm."""

    source: str
    target: str
    edge_type: str = "DELEGATES_TO"
    resource: Optional[str] = None
    weight: int = 1
    priority: int = 1

    def __post_init__(self) -> None:
        if not self.source or not self.target:
            raise DeadlockError("AgentEdge source and target must be non-empty")
        if self.edge_type not in VALID_EDGE_TYPES:
            raise DeadlockError(f"Unsupported edge_type {self.edge_type!r}; expected one of {sorted(VALID_EDGE_TYPES)}")


@dataclass
class CycleFinding:
    """Detected cyclic component or self-loop within the swarm."""

    cycle_type: str  # RESOURCE_DEADLOCK | DELEGATION_CYCLE | PING_PONG_LOOP | MIXED_WAIT_CYCLE | SELF_LOOP
    severity: str
    nodes: List[str]
    edges: List[Dict[str, Any]]
    sample_cycle: List[str]
    recommended_break_edge: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cycle_type": self.cycle_type,
            "severity": self.severity,
            "nodes": self.nodes,
            "sample_cycle": self.sample_cycle,
            "recommended_break_edge": self.recommended_break_edge,
            "edges": self.edges,
        }


@dataclass
class DeadlockReport:
    """Swarm cycle analysis report."""

    has_deadlock: bool
    node_count: int
    edge_count: int
    findings: List[CycleFinding] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "has_deadlock": self.has_deadlock,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "finding_count": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
        }


class AgentDeadlockDetector:
    """Finds deadlocks, circular delegations, and ping-pong handoff loops via iterative Tarjan SCC."""

    def __init__(self, edges: Iterable[AgentEdge] = (), ping_pong_weight_threshold: int = 1) -> None:
        self.edges: List[AgentEdge] = list(edges)
        self.ping_pong_weight_threshold = max(1, ping_pong_weight_threshold)

    def add_edge(self, edge: AgentEdge) -> None:
        self.edges.append(edge)

    def _tarjan_scc_iterative(self, nodes: List[str], adj: Dict[str, List[str]]) -> List[List[str]]:
        index_counter = 0
        indices: Dict[str, int] = {}
        lowlink: Dict[str, int] = {}
        on_stack: Set[str] = set()
        tarjan_stack: List[str] = []
        sccs: List[List[str]] = []

        for start in nodes:
            if start in indices:
                continue
            call_stack: List[Tuple[str, int]] = [(start, 0)]
            indices[start] = index_counter
            lowlink[start] = index_counter
            index_counter += 1
            tarjan_stack.append(start)
            on_stack.add(start)

            while call_stack:
                v, ni = call_stack[-1]
                neighbors = adj.get(v, [])
                if ni < len(neighbors):
                    call_stack[-1] = (v, ni + 1)
                    w = neighbors[ni]
                    if w not in indices:
                        indices[w] = index_counter
                        lowlink[w] = index_counter
                        index_counter += 1
                        tarjan_stack.append(w)
                        on_stack.add(w)
                        call_stack.append((w, 0))
                    elif w in on_stack:
                        lowlink[v] = min(lowlink[v], indices[w])
                else:
                    call_stack.pop()
                    if call_stack:
                        parent = call_stack[-1][0]
                        lowlink[parent] = min(lowlink[parent], lowlink[v])
                    if lowlink[v] == indices[v]:
                        comp: List[str] = []
                        while True:
                            w = tarjan_stack.pop()
                            on_stack.remove(w)
                            comp.append(w)
                            if w == v:
                                break
                        sccs.append(sorted(comp))
        return sccs

    def _find_sample_cycle(self, scc_nodes: Set[str], adj: Dict[str, List[str]]) -> List[str]:
        start = min(scc_nodes)
        stack: List[Tuple[str, List[str]]] = [(start, [start])]
        visited_in_path: Set[Tuple[str, int]] = set()
        while stack:
            curr, path = stack.pop()
            for nxt in adj.get(curr, []):
                if nxt not in scc_nodes:
                    continue
                if nxt == start:
                    return path + [start]
                if nxt not in path and (nxt, len(path)) not in visited_in_path:
                    visited_in_path.add((nxt, len(path)))
                    stack.append((nxt, path + [nxt]))
        return [start, start]

    def _classify_scc(self, scc_nodes: List[str], internal_edges: List[AgentEdge]) -> Tuple[str, str]:
        types = {e.edge_type for e in internal_edges}
        if len(scc_nodes) == 1:
            return "SELF_LOOP", "high"
        if types == {"WAITS_FOR"}:
            return "RESOURCE_DEADLOCK", "critical"
        if types == {"HANDOFF_TO"}:
            max_w = max((e.weight for e in internal_edges), default=1)
            sev = "high" if (len(scc_nodes) == 2 or max_w >= self.ping_pong_weight_threshold) else "medium"
            return "PING_PONG_LOOP", sev
        if types == {"DELEGATES_TO"}:
            return "DELEGATION_CYCLE", "high"
        return "MIXED_WAIT_CYCLE", "critical"

    def analyze(self) -> DeadlockReport:
        """Run Tarjan SCC analysis and classify all swarm cycles and deadlocks."""
        node_set: Set[str] = set()
        adj_set: Dict[str, Set[str]] = {}
        for e in self.edges:
            node_set.add(e.source)
            node_set.add(e.target)
            adj_set.setdefault(e.source, set()).add(e.target)

        nodes = sorted(node_set)
        adj = {n: sorted(adj_set.get(n, set())) for n in nodes}
        sccs = self._tarjan_scc_iterative(nodes, adj)

        findings: List[CycleFinding] = []
        for comp in sccs:
            comp_set = set(comp)
            internal_edges = [e for e in self.edges if e.source in comp_set and e.target in comp_set]
            is_self_loop = len(comp) == 1 and any(e.source == e.target for e in internal_edges)
            if len(comp) < 2 and not is_self_loop:
                continue

            cycle_type, severity = self._classify_scc(comp, internal_edges)
            sample_cycle = self._find_sample_cycle(comp_set, adj)
            # Recommend severing the lowest-priority (or highest-weight handoff) edge participating in the sample cycle
            cycle_pairs = set(zip(sample_cycle[:-1], sample_cycle[1:]))
            cand_edges = [e for e in internal_edges if (e.source, e.target) in cycle_pairs] or internal_edges
            break_edge = min(cand_edges, key=lambda e: (e.priority, -e.weight, e.source, e.target))

            findings.append(
                CycleFinding(
                    cycle_type=cycle_type,
                    severity=severity,
                    nodes=comp,
                    edges=[
                        {
                            "source": e.source,
                            "target": e.target,
                            "edge_type": e.edge_type,
                            "resource": e.resource,
                            "weight": e.weight,
                        }
                        for e in internal_edges
                    ],
                    sample_cycle=sample_cycle,
                    recommended_break_edge={
                        "source": break_edge.source,
                        "target": break_edge.target,
                        "edge_type": break_edge.edge_type,
                        "priority": break_edge.priority,
                    },
                )
            )

        findings.sort(key=lambda f: (f.severity != "critical", f.cycle_type, f.nodes))
        return DeadlockReport(
            has_deadlock=len(findings) > 0,
            node_count=len(nodes),
            edge_count=len(self.edges),
            findings=findings,
        )
