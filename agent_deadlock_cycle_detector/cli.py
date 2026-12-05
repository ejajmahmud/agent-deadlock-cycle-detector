"""CLI for Agent Deadlock Cycle Detector."""
import argparse
import json
from typing import List, Optional
from .core import AgentDeadlockDetector, AgentEdge, DeadlockError


def _demo_edges() -> List[AgentEdge]:
    return [
        AgentEdge("agent_a", "agent_b", "WAITS_FOR", resource="db_lock_1", priority=2),
        AgentEdge("agent_b", "agent_a", "WAITS_FOR", resource="db_lock_2", priority=1),
        AgentEdge("triage", "reviewer", "HANDOFF_TO", weight=4, priority=1),
        AgentEdge("reviewer", "triage", "HANDOFF_TO", weight=4, priority=2),
        AgentEdge("ingest", "enrich", "DELEGATES_TO"),
        AgentEdge("enrich", "publish", "DELEGATES_TO"),
    ]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Detect circular delegations, lock deadlocks, and ping-pong loops in swarms")
    parser.add_argument("--graph", help="Path to JSON file containing list of edge objects")
    args = parser.parse_args(argv)

    try:
        if args.graph:
            with open(args.graph, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            edges = [AgentEdge(**item) for item in raw]
        else:
            edges = _demo_edges()
        report = AgentDeadlockDetector(edges).analyze()
        print(json.dumps(report.to_dict(), indent=2))
        if args.graph:
            return 1 if report.has_deadlock else 0
        return 0
    except (DeadlockError, OSError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
