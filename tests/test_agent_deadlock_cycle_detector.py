import contextlib
import io
import json
import os
import tempfile
import unittest
from agent_deadlock_cycle_detector import AgentDeadlockDetector, AgentEdge, DeadlockError
from agent_deadlock_cycle_detector.cli import main


class TestAgentDeadlockCycleDetector(unittest.TestCase):
    def test_acyclic_swarm_passes(self):
        edges = [
            AgentEdge("a", "b", "DELEGATES_TO"),
            AgentEdge("b", "c", "DELEGATES_TO"),
            AgentEdge("a", "c", "DELEGATES_TO"),
        ]
        report = AgentDeadlockDetector(edges).analyze()
        self.assertFalse(report.has_deadlock)
        self.assertEqual(report.findings, [])

    def test_resource_deadlock_and_delegation_cycle_classified(self):
        edges = [
            AgentEdge("w1", "w2", "WAITS_FOR", resource="lockA", priority=3),
            AgentEdge("w2", "w1", "WAITS_FOR", resource="lockB", priority=1),
            AgentEdge("p", "q", "DELEGATES_TO"),
            AgentEdge("q", "r", "DELEGATES_TO"),
            AgentEdge("r", "p", "DELEGATES_TO"),
        ]
        report = AgentDeadlockDetector(edges).analyze()
        self.assertTrue(report.has_deadlock)
        types = {f.cycle_type for f in report.findings}
        self.assertEqual(types, {"RESOURCE_DEADLOCK", "DELEGATION_CYCLE"})
        deadlock = [f for f in report.findings if f.cycle_type == "RESOURCE_DEADLOCK"][0]
        self.assertEqual(deadlock.severity, "critical")
        self.assertEqual(deadlock.recommended_break_edge["source"], "w2")

    def test_ping_pong_handoff_and_self_loop(self):
        edges = [
            AgentEdge("bot1", "bot2", "HANDOFF_TO", weight=5),
            AgentEdge("bot2", "bot1", "HANDOFF_TO", weight=5),
            AgentEdge("solo", "solo", "DELEGATES_TO"),
        ]
        report = AgentDeadlockDetector(edges).analyze()
        types = {f.cycle_type for f in report.findings}
        self.assertIn("PING_PONG_LOOP", types)
        self.assertIn("SELF_LOOP", types)

    def test_deep_chain_iterative_tarjan_no_recursion_error(self):
        n = 1500
        edges = [AgentEdge(f"n{i}", f"n{i + 1}", "DELEGATES_TO") for i in range(n)]
        edges.append(AgentEdge(f"n{n}", "n0", "DELEGATES_TO"))
        report = AgentDeadlockDetector(edges).analyze()
        self.assertTrue(report.has_deadlock)
        self.assertEqual(len(report.findings[0].nodes), n + 1)

    def test_invalid_edge_raises(self):
        with self.assertRaises(DeadlockError):
            AgentEdge("", "b", "DELEGATES_TO")
        with self.assertRaises(DeadlockError):
            AgentEdge("a", "b", "UNKNOWN_TYPE")

    def test_cli_demo_and_graph_file(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main([])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["has_deadlock"])
        self.assertEqual(data["finding_count"], 2)

        with tempfile.TemporaryDirectory() as tmp:
            fp = os.path.join(tmp, "graph.json")
            with open(fp, "w", encoding="utf-8") as fh:
                json.dump([
                    {"source": "a", "target": "b", "edge_type": "WAITS_FOR"},
                    {"source": "b", "target": "a", "edge_type": "WAITS_FOR"},
                ], fh)
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc2 = main(["--graph", fp])
            self.assertEqual(rc2, 1)
            self.assertEqual(json.loads(buf2.getvalue())["findings"][0]["cycle_type"], "RESOURCE_DEADLOCK")
