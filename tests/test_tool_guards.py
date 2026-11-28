"""Tests for loop/repetition/mistake tool guards (app/core/tool_guards.py)."""

from __future__ import annotations

import unittest

from tests._compat import ensure_structlog, load_module_from_path

ensure_structlog()
tool_guards = load_module_from_path("nexus_test_tool_guards", "app/core/tool_guards.py")


class TestToolGuards(unittest.TestCase):
    def test_repetition_detector_safe_defaults(self) -> None:
        detector = tool_guards.ToolRepetitionDetector()
        self.assertEqual(detector._max_repetitions, 5)
        self.assertEqual(detector._window_size, 30)

    def test_repetition_detector_blocks_identical_loop(self) -> None:
        detector = tool_guards.ToolRepetitionDetector(max_repetitions=3, window_size=10)
        r1 = detector.record_call("read_file", {"path": "README.md"})
        r2 = detector.record_call("read_file", {"path": "README.md"})
        r3 = detector.record_call("read_file", {"path": "README.md"})

        self.assertEqual(r1, tool_guards.RepetitionAction.ALLOW)
        self.assertIsNotNone(r2)
        self.assertNotEqual(r3, tool_guards.RepetitionAction.ALLOW)

    def test_consecutive_mistake_tracker(self) -> None:
        tracker = tool_guards.ConsecutiveMistakeTracker(max_consecutive=2)
        a1 = tracker.record_mistake("syntax error")
        a2 = tracker.record_mistake("syntax error")
        self.assertIsNotNone(a1)
        self.assertNotEqual(a2, tool_guards.MistakeAction.CONTINUE)
        self.assertEqual(tracker.consecutive_count, 2)

        tracker.record_success()
        self.assertEqual(tracker.consecutive_count, 0)


if __name__ == "__main__":
    unittest.main()
