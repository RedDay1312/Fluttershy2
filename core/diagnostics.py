"""Кольцевая диагностика последней обработки сообщений."""

from collections import deque
from contextvars import ContextVar
from datetime import datetime
from itertools import count
from threading import RLock
import time


class DiagnosticStore:
    def __init__(self, max_traces=50, max_events=100):
        self.max_traces = max(1, int(max_traces))
        self.max_events = max(1, int(max_events))
        self._traces = deque(maxlen=self.max_traces)
        self._counter = count(1)
        self._lock = RLock()
        self._current_trace = ContextVar(f"diagnostic_trace_{id(self)}", default=None)

    def begin(self, text="", user_id=None, peer_id=None, username=None):
        trace_id = next(self._counter)
        item = {
            "id": trace_id,
            "started_at": time.time(),
            "finished_at": None,
            "duration_ms": None,
            "user_id": str(user_id) if user_id is not None else None,
            "peer_id": str(peer_id) if peer_id is not None else None,
            "username": str(username or ""),
            "input_length": len(str(text or "")),
            "events": deque(maxlen=self.max_events),
            "result": None,
        }
        with self._lock:
            self._traces.append(item)
        self._current_trace.set(trace_id)
        self.event("input", "received", {
            "length": item["input_length"],
            "has_question_mark": "?" in str(text or ""),
        }, trace_id=trace_id)
        return trace_id

    def event(self, stage, status="ok", details=None, trace_id=None):
        with self._lock:
            item = None
            active_trace_id = trace_id if trace_id is not None else self._current_trace.get()
            if active_trace_id is not None:
                item = next((entry for entry in reversed(self._traces) if entry["id"] == active_trace_id), None)
            if item is None:
                return False
            item["events"].append({
                "time": time.time(),
                "stage": str(stage),
                "status": str(status),
                "details": details or {},
            })
            return True

    def finish(self, trace_id, result, details=None):
        with self._lock:
            item = next((entry for entry in reversed(self._traces) if entry["id"] == trace_id), None)
            if item is None:
                return False
            item["finished_at"] = time.time()
            item["duration_ms"] = round((item["finished_at"] - item["started_at"]) * 1000, 2)
            item["result"] = str(result)
            item["events"].append({
                "time": item["finished_at"],
                "stage": "finish",
                "status": str(result),
                "details": details or {},
            })
            if self._current_trace.get() == trace_id:
                self._current_trace.set(None)
            return True

    def finish_current(self, result, details=None):
        trace_id = self._current_trace.get()
        if trace_id is None:
            return False
        return self.finish(trace_id, result, details)

    def latest(self, limit=1):
        try:
            limit = max(1, min(int(limit), self.max_traces))
        except (TypeError, ValueError):
            limit = 1
        with self._lock:
            items = list(self._traces)[-limit:]
            return [
                {
                    "id": item["id"],
                    "started_at": item["started_at"],
                    "finished_at": item["finished_at"],
                    "duration_ms": item["duration_ms"],
                    "user_id": item["user_id"],
                    "peer_id": item["peer_id"],
                    "username": item["username"],
                    "input_length": item["input_length"],
                    "result": item["result"],
                    "events": [dict(event, details=dict(event["details"])) for event in item["events"]],
                }
                for item in reversed(items)
            ]

    def log(self, message):
        self.event("runtime", "debug", {"message": str(message)[:500]})


diagnostics = DiagnosticStore()
