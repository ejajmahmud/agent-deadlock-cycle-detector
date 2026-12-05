"""Agent Deadlock Cycle Detector: iterative Tarjan SCC deadlock and ping-pong loop analyzer."""
from .core import (
    AgentDeadlockDetector,
    AgentEdge,
    CycleFinding,
    DeadlockError,
    DeadlockReport,
)

__version__ = "0.1.0"
__all__ = [
    "AgentDeadlockDetector",
    "AgentEdge",
    "CycleFinding",
    "DeadlockError",
    "DeadlockReport",
]
