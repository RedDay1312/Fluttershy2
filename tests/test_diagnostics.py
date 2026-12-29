import unittest

from core.diagnostics import DiagnosticStore


class DiagnosticStoreTests(unittest.TestCase):
    def test_trace_records_stages_and_completion(self):
        store = DiagnosticStore(max_traces=5)
        trace_id = store.begin("Привет", user_id=12, peer_id=2000000003, username="Александр")
        store.event("reaction_engine", "reply", {"reason": "direct_address"})
        store.event("dialogue_router", "selected", {"route": "topic_reactions"})
        self.assertTrue(store.finish(trace_id, "replied", {"response_length": 42}))

        trace = store.latest(1)[0]
        self.assertEqual(trace["id"], trace_id)
        self.assertEqual(trace["result"], "replied")
        self.assertGreaterEqual(trace["duration_ms"], 0)
        self.assertEqual(
            [event["stage"] for event in trace["events"]],
            ["input", "reaction_engine", "dialogue_router", "finish"],
        )

    def test_trace_buffer_is_bounded(self):
        store = DiagnosticStore(max_traces=2)
        first = store.begin("one")
        store.finish(first, "ignored")
        second = store.begin("two")
        store.finish(second, "ignored")
        third = store.begin("three")
        store.finish(third, "ignored")

        traces = store.latest(10)
        self.assertEqual(len(traces), 2)
        self.assertEqual([item["id"] for item in traces], [third, second])

    def test_finish_current_closes_active_trace(self):
        store = DiagnosticStore()
        trace_id = store.begin("failed message")
        self.assertTrue(store.finish_current("error", {"error": "test"}))
        trace = store.latest(1)[0]
        self.assertEqual(trace["id"], trace_id)
        self.assertEqual(trace["result"], "error")
        self.assertFalse(store.event("late_event", "ignored"))

    def test_events_after_finish_do_not_modify_completed_trace(self):
        store = DiagnosticStore()
        trace_id = store.begin("test")
        store.finish(trace_id, "ignored")
        self.assertFalse(store.event("late_stage", "unexpected"))
        self.assertNotIn("late_stage", [event["stage"] for event in store.latest(1)[0]["events"]])


if __name__ == "__main__":
    unittest.main()
