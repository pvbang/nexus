"""Tests for the unified typed EventStream (app/core/event_stream.py)."""

from __future__ import annotations

import asyncio
import json
import unittest

from app.core.event_stream import EventCategory, EventEnvelope, EventStream, infer_event_category


class TestEventEnvelope(unittest.TestCase):
    def test_category_inference(self) -> None:
        self.assertEqual(infer_event_category("tool_start"), EventCategory.TOOL)
        self.assertEqual(infer_event_category("debate_proposal"), EventCategory.DEBATE)
        self.assertEqual(infer_event_category("thinking"), EventCategory.REASONING)
        self.assertEqual(infer_event_category("artifact_created"), EventCategory.ARTIFACT)
        self.assertEqual(infer_event_category("approval_required"), EventCategory.APPROVAL)
        self.assertEqual(infer_event_category("task_completed"), EventCategory.LIFECYCLE)

    def test_sse_and_db_roundtrip(self) -> None:
        env = EventEnvelope(
            event_type="tool_done",
            task_id="task-123",
            session_id="sess-456",
            sequence=7,
            category=EventCategory.TOOL,
            agent_id="agent-1",
            agent_name="Developer",
            payload={"tool": "read_file", "ok": True},
        )
        sse_frame = env.to_sse()
        self.assertIn("id: 7\n", sse_frame)
        self.assertIn("event: tool_done\n", sse_frame)
        data_line = [ln for ln in sse_frame.splitlines() if ln.startswith("data: ")][0]
        parsed = json.loads(data_line[len("data: ") :])
        self.assertEqual(parsed["sequence"], 7)
        self.assertEqual(parsed["data"]["tool"], "read_file")

        db_row = env.to_db_record()
        restored = EventEnvelope.from_db_record(db_row)
        self.assertEqual(restored.event_id, env.event_id)
        self.assertEqual(restored.sequence, 7)
        self.assertEqual(restored.category, EventCategory.TOOL)
        self.assertEqual(restored.payload["tool"], "read_file")
        self.assertEqual(restored.agent_name, "Developer")


class TestEventStream(unittest.IsolatedAsyncioTestCase):
    async def test_replay_and_live_subscription(self) -> None:
        persisted: list[EventEnvelope] = []
        stream = EventStream("task-1", "sess-1", on_persist=persisted.append)

        e1 = stream.emit("task_started", {"step": 1})
        e2 = stream.emit("tool_start", {"tool": "web_search"})
        self.assertEqual(e1.sequence, 1)
        self.assertEqual(e2.sequence, 2)
        self.assertEqual(len(persisted), 2)

        received: list[EventEnvelope] = []

        async def _consumer() -> None:
            async for ev in stream.subscribe(after_sequence=1):
                received.append(ev)

        consumer_task = asyncio.create_task(_consumer())
        await asyncio.sleep(0.01)
        stream.emit("tool_done", {"tool": "web_search"})
        stream.close()
        await consumer_task

        self.assertEqual([ev.sequence for ev in received], [2, 3])
        self.assertTrue(stream.closed)
        with self.assertRaises(RuntimeError):
            stream.emit("after_close")


if __name__ == "__main__":
    unittest.main()
