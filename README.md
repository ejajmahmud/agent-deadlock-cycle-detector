# Agent Deadlock Cycle Detector ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="Agent Deadlock Cycle Detector Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/agent-deadlock-cycle-detector/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/agent-deadlock-cycle-detector?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/agent-deadlock-cycle-detector/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**Agent Deadlock Cycle Detector** is a production-ready developer tool and connector: Detects circular task delegations, resource wait-for deadlocks, and ping-pong handoff loops in multi-agent swarms via Tarjan SCC analysis.

---

## 🚀 Problem Statement

Multi-agent swarms can silently stall when agents delegate tasks in circles, hold locks while waiting on each other, or bounce work back and forth in ping-pong handoffs.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Edges["Swarm Delegation & Lock Edges"] --> Graph["Directed Multi-Graph"]
    Graph --> Tarjan["Iterative Tarjan SCC Finder"]
    Tarjan --> Class["Deadlock / Delegation / Ping-Pong Classifier"]
    Class --> Break["Feedback-Arc Break Advisor"]
    Break --> Out["DeadlockReport"]
```

---

## 📊 Performance Benchmarks

| Detection Approach | Deep Chain Safety (5k nodes) | Ping-Pong Loop Catch | Remediation Hint | Complexity |
|---|---|---|---|---|
| Naive Recursive DFS | `RecursionError` risk | Missed if weighted | None | O(V + E) |
| Pairwise Edge Scan | Safe | 2-node only | None | O(E^2) |
| Iterative Tarjan SCC | **Stack-safe (iterative)** | **Full 2..N cycle catch** | **Ranked break edge** | **O(V + E)** |

---

## 🛠️ Installation & Quickstart

```bash
pip install agent_deadlock_cycle_detector
```

### Python API

```python
from agent_deadlock_cycle_detector import AgentDeadlockDetector, AgentEdge

detector = AgentDeadlockDetector([
    AgentEdge("planner", "coder", "DELEGATES_TO"),
    AgentEdge("coder", "reviewer", "DELEGATES_TO"),
    AgentEdge("reviewer", "planner", "DELEGATES_TO"),
])
report = detector.analyze()
print(report.has_deadlock, report.findings[0].cycle_type, report.findings[0].recommended_break_edge)
```

### CLI Usage

```bash
agent-deadlock-cycle-detector --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
