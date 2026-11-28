"""
Nexus - Unified Context Pipeline Facade.

Provides a single entry point over Nexus's layered context subsystems:
- ``context_budget``: relevance-weighted token budget allocation
- ``context_manager``: lightweight token estimation and message trimming
- ``smart_condensation``: progressive turn condensation when near context limit
- ``context_engine``: retrieval/enrichment assembly

Existing modules remain intact for backward compatibility while new callers can
depend on ``ContextPipeline`` rather than importing four separate helpers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ContextSection:
    """A single candidate enrichment block to pack into the prompt budget."""

    name: str
    content: str
    priority: int = 50
    relevance: float = 1.0


@dataclass
class PackedContext:
    """Result of packing sections into a bounded token budget."""

    text: str
    estimated_tokens: int
    included_sections: list[str] = field(default_factory=list)
    dropped_sections: list[str] = field(default_factory=list)


class ContextPipeline:
    """Facade coordinating token estimation, relevance packing, and condensation."""

    def __init__(self, chars_per_token: float = 4.0) -> None:
        self._chars_per_token = max(1.0, chars_per_token)

    def estimate_tokens(self, text: str) -> int:
        """Fast heuristic token estimate (~4 chars per token)."""
        if not text:
            return 0
        return max(1, int(len(text) / self._chars_per_token))

    def pack_sections(
        self,
        sections: list[ContextSection],
        *,
        max_tokens: int,
        separator: str = "\n\n",
    ) -> PackedContext:
        """Pack candidate context sections into ``max_tokens`` ordered by score.

        Higher ``priority * relevance`` sections are preserved verbatim; lower
        ranked sections are truncated or dropped cleanly when budget is tight.
        """
        if max_tokens <= 0 or not sections:
            return PackedContext(text="", estimated_tokens=0)

        ranked = sorted(
            sections,
            key=lambda s: (s.priority * max(0.0, s.relevance), s.priority),
            reverse=True,
        )

        chosen: list[str] = []
        included: list[str] = []
        dropped: list[str] = []
        used_tokens = 0
        sep_tokens = self.estimate_tokens(separator)

        for section in ranked:
            body = section.content.strip()
            if not body:
                continue
            cost = self.estimate_tokens(body) + (sep_tokens if chosen else 0)
            remaining = max_tokens - used_tokens
            if cost <= remaining:
                chosen.append(body)
                included.append(section.name)
                used_tokens += cost
            elif remaining >= 64:
                char_budget = max(120, int((remaining - sep_tokens) * self._chars_per_token) - 16)
                trimmed = body[:char_budget].rstrip() + "\n...[truncated]"
                chosen.append(trimmed)
                included.append(section.name)
                used_tokens = max_tokens
                break
            else:
                dropped.append(section.name)

        # Record any remaining unvisited sections as dropped
        visited = set(included) | set(dropped)
        for section in ranked:
            if section.content.strip() and section.name not in visited:
                dropped.append(section.name)

        combined = separator.join(chosen)
        return PackedContext(
            text=combined,
            estimated_tokens=self.estimate_tokens(combined),
            included_sections=included,
            dropped_sections=dropped,
        )

    def get_budget_allocator(self) -> Optional[Any]:
        """Lazily return the underlying ``ContextBudgetAllocator`` if available."""
        try:
            from app.core.context_budget import ContextBudgetAllocator

            return ContextBudgetAllocator()
        except Exception:
            return None
