"""
BigBachat — Central Calculation Traceability & Inspection Service
Phase 19: Deterministic Calculations & Numerical Trust

Maintains indexed registry of calculation traces allowing end-users
and auditors to inspect how every important number was derived.
"""

from __future__ import annotations
from typing import Dict, Any, List, Optional
from collections import OrderedDict
from schemas.numerical_result import CalculationTrace


class CalculationTraceabilityRegistry:
    """
    In-memory FIFO registry of calculation traces with lookup by trace_id.
    """
    def __init__(self, capacity: int = 500):
        self._capacity = capacity
        self._traces: OrderedDict[str, CalculationTrace] = OrderedDict()

    def register(self, trace: CalculationTrace) -> CalculationTrace:
        if len(self._traces) >= self._capacity:
            self._traces.popitem(last=False)
        self._traces[trace.trace_id] = trace
        return trace

    def get(self, trace_id: str) -> Optional[CalculationTrace]:
        return self._traces.get(trace_id)

    def list_recent(self, limit: int = 50) -> List[CalculationTrace]:
        traces = list(self._traces.values())
        return traces[-limit:][::-1]

    def clear(self) -> None:
        self._traces.clear()


# Global singleton trace registry
trace_registry = CalculationTraceabilityRegistry()


def register_trace(trace: CalculationTrace) -> CalculationTrace:
    return trace_registry.register(trace)


def get_trace(trace_id: str) -> Optional[CalculationTrace]:
    return trace_registry.get(trace_id)


def list_recent_traces(limit: int = 50) -> List[CalculationTrace]:
    return trace_registry.list_recent(limit=limit)
