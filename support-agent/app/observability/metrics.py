"""Simple metrics collection exposed as JSON (and optionally Prometheus)."""

from __future__ import annotations

import time
import threading
from typing import Any


class Metrics:
    """Thread-safe in-memory metrics store."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = {
            "requests_total": 0,
            "rag_retrievals_total": 0,
            "tool_calls_total": 0,
            "tool_errors_total": 0,
            "injection_blocked_total": 0,
            "disallowed_blocked_total": 0,
        }
        self._histograms: dict[str, list[float]] = {
            "request_duration_seconds": [],
            "retrieval_chunks_returned": [],
        }

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + amount

    def observe(self, name: str, value: float) -> None:
        with self._lock:
            if name not in self._histograms:
                self._histograms[name] = []
            self._histograms[name].append(value)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            result: dict[str, Any] = dict(self._counters)
            for name, values in self._histograms.items():
                if values:
                    result[f"{name}_count"] = len(values)
                    result[f"{name}_avg"] = sum(values) / len(values)
                    result[f"{name}_max"] = max(values)
                else:
                    result[f"{name}_count"] = 0
            return result

    def prometheus_format(self) -> str:
        """Render metrics in Prometheus text exposition format."""
        lines: list[str] = []
        snap = self.snapshot()
        for key, val in snap.items():
            prom_name = f"support_agent_{key}"
            lines.append(f"# TYPE {prom_name} gauge")
            lines.append(f"{prom_name} {val}")
        return "\n".join(lines) + "\n"


# Global singleton
app_metrics = Metrics()


class RequestTimer:
    """Context manager for timing requests."""

    def __init__(self) -> None:
        self._start: float = 0

    def __enter__(self) -> "RequestTimer":
        self._start = time.monotonic()
        return self

    def __exit__(self, *args: Any) -> None:
        duration = time.monotonic() - self._start
        app_metrics.observe("request_duration_seconds", duration)
