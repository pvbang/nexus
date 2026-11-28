"""Tests for the unified ContextPipeline facade (app/core/context_pipeline.py)."""

from __future__ import annotations

import unittest

from app.core.context_pipeline import ContextPipeline, ContextSection


class TestContextPipeline(unittest.TestCase):
    def test_ranks_by_priority_and_relevance_within_budget(self) -> None:
        pipeline = ContextPipeline(chars_per_token=4.0)
        sections = [
            ContextSection(name="low", content="L" * 800, priority=10, relevance=0.5),
            ContextSection(name="high", content="H" * 160, priority=90, relevance=1.0),
            ContextSection(name="mid", content="M" * 200, priority=50, relevance=0.9),
        ]

        packed = pipeline.pack_sections(sections, max_tokens=110)
        self.assertIn("high", packed.included_sections)
        self.assertIn("mid", packed.included_sections)
        self.assertIn("low", packed.dropped_sections)
        self.assertLessEqual(packed.estimated_tokens, 120)

    def test_empty_or_zero_budget_returns_empty(self) -> None:
        pipeline = ContextPipeline()
        res = pipeline.pack_sections(
            [ContextSection(name="x", content="hello world")],
            max_tokens=0,
        )
        self.assertEqual(res.text, "")
        self.assertEqual(res.estimated_tokens, 0)


if __name__ == "__main__":
    unittest.main()
