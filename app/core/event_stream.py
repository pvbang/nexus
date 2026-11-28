"""
Nexus - Unified Typed Event Stream (WebSocket, SSE & DB Replay).

Provides a single canonical ``EventEnvelope`` and ``EventStream`` abstraction
so orchestration turns, tool calls, debates, and task lifecycle events share
identical sequence ordering, schema validation, and serialization across:
- Server-Sent Events (SSE) HTTP responses
- Real-time WebSocket broadcasts
- PostgreSQL ``task_events`` persistence and reconnect replay
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Callable, Optional


class EventCategory(str, Enum):
    """High-level event domains emitted during agent execution."""

    LIFECYCLE = "lifecycle"
    REASONING = "reasoning"
    TOOL = "tool"
    DEBATE = "debate"
    ARTIFACT = "artifact"
    APPROVAL = "approval"
    SYSTEM = "system"


@dataclass(slots=True)
class EventEnvelope:
    """Canonical event payload shared by SSE, WebSocket, and DB replay."""

    event_type: str
    task_id: str
    session_id: str
    payload: dict[str, Any] = field(default_factory=dict)
    sequence: int = 0
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    category: EventCategory = EventCategory.SYSTEM
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        """Serialize into a JSON-ready dictionary for WebSocket/REST transport."""
        data: dict[str, Any] = {
            "id": self.event_id,
            "type": self.event_type,
            "event_type": self.event_type,
            "category": self.category.value,
            "task_id": self.task_id,
            "session_id": self.session_id,
            "sequence": self.sequence,
            "timestamp": self.timestamp,
            "data": self.payload,
        }
        if self.agent_id:
            data["agent_id"] = self.agent_id
        if self.agent_name:
            data["agent_name"] = self.agent_name
        return data

    def to_sse(self) -> str:
        """Format as an RFC 8895 Server-Sent Event frame."""
        encoded = json.dumps(self.to_dict(), ensure_ascii=False, default=str)
        return f"id: {self.sequence}\nevent: {self.event_type}\ndata: {encoded}\n\n"

    def to_db_record(self) -> dict[str, Any]:
        """Serialize into column values matching ``TaskEventModel``."""
        return {
            "id": self.event_id,
            "task_id": self.task_id,
            "session_id": self.session_id,
            "event_type": self.event_type,
            "sequence": self.sequence,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "event_data": {
                **self.payload,
                "category": self.category.value,
                "timestamp": self.timestamp,
            },
        }

    @classmethod
    def from_db_record(cls, record: dict[str, Any]) -> "EventEnvelope":
        """Reconstruct a typed ``EventEnvelope`` from a persisted DB row."""
        raw_data = dict(record.get("event_data") or {})
        raw_cat = raw_data.pop("category", EventCategory.SYSTEM.value)
        ts = float(raw_data.pop("timestamp", time.time()))
        try:
            category = EventCategory(raw_cat)
        except ValueError:
            category = EventCategory.SYSTEM

        return cls(
            event_id=str(record.get("id") or uuid.uuid4()),
            event_type=str(record.get("event_type", "unknown")),
            task_id=str(record.get("task_id", "")),
            session_id=str(record.get("session_id", "")),
            sequence=int(record.get("sequence", 0)),
            category=category,
            agent_id=record.get("agent_id"),
            agent_name=record.get("agent_name"),
            timestamp=ts,
            payload=raw_data,
        )


def infer_event_category(event_type: str) -> EventCategory:
    """Infer an ``EventCategory`` from a canonical Nexus event type name."""
    lower = event_type.lower()
    if lower.startswith(("tool_", "mcp_")):
        return EventCategory.TOOL
    if lower.startswith(("debate_", "proposal", "rebuttal", "verdict")):
        return EventCategory.DEBATE
    if lower.startswith(("thinking", "plan_", "reflection", "divergent_", "metacognition")):
        return EventCategory.REASONING
    if lower.startswith(("artifact", "file_", "report_")):
        return EventCategory.ARTIFACT
    if lower.startswith(("approval", "decision", "authz_")):
        return EventCategory.APPROVAL
    if lower.startswith(("task_", "turn_", "done", "error", "cancel", "resume")):
        return EventCategory.LIFECYCLE
    return EventCategory.SYSTEM


class EventStream:
    """Per-task ordered fan-out stream supporting SSE, WebSocket, and replay."""

    def __init__(
        self,
        task_id: str,
        session_id: str,
        *,
        max_buffer: int = 500,
        on_persist: Optional[Callable[[EventEnvelope], Any]] = None,
    ) -> None:
        self.task_id = task_id
        self.session_id = session_id
        self._max_buffer = max_buffer
        self._on_persist = on_persist
        self._sequence = 0
        self._closed = False
        self._history: list[EventEnvelope] = []
        self._subscribers: set[asyncio.Queue[Optional[EventEnvelope]]] = set()

    @property
    def last_sequence(self) -> int:
        return self._sequence

    @property
    def closed(self) -> bool:
        return self._closed

    def emit(
        self,
        event_type: str,
        payload: Optional[dict[str, Any]] = None,
        *,
        category: Optional[EventCategory] = None,
        agent_id: Optional[str] = None,
        agent_name: Optional[str] = None,
    ) -> EventEnvelope:
        """Append a sequenced event and fan it out to all live subscribers."""
        if self._closed:
            raise RuntimeError(f"Cannot emit to closed EventStream for task {self.task_id}")

        self._sequence += 1
        envelope = EventEnvelope(
            event_type=event_type,
            task_id=self.task_id,
            session_id=self.session_id,
            payload=dict(payload or {}),
            sequence=self._sequence,
            category=category or infer_event_category(event_type),
            agent_id=agent_id,
            agent_name=agent_name,
        )

        self._history.append(envelope)
        if len(self._history) > self._max_buffer:
            self._history = self._history[-self._max_buffer :]

        if self._on_persist is not None:
            self._on_persist(envelope)

        for queue in list(self._subscribers):
            try:
                queue.put_nowait(envelope)
            except asyncio.QueueFull:
                pass

        return envelope

    def replay_since(self, after_sequence: int = 0) -> list[EventEnvelope]:
        """Return buffered events with ``sequence > after_sequence``."""
        return [ev for ev in self._history if ev.sequence > after_sequence]

    def close(self) -> None:
        """Close the stream and signal EOF to all active subscribers."""
        if self._closed:
            return
        self._closed = True
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(None)
            except asyncio.QueueFull:
                pass

    async def subscribe(
        self,
        *,
        after_sequence: int = 0,
        queue_size: int = 256,
    ) -> AsyncIterator[EventEnvelope]:
        """Yield missed buffered events followed by live events until stream closes."""
        queue: asyncio.Queue[Optional[EventEnvelope]] = asyncio.Queue(maxsize=queue_size)
        self._subscribers.add(queue)
        last_seen = after_sequence
        try:
            for past in self.replay_since(after_sequence):
                last_seen = max(last_seen, past.sequence)
                yield past

            if self._closed:
                return

            while True:
                item = await queue.get()
                if item is None:
                    break
                if item.sequence <= last_seen:
                    continue
                last_seen = item.sequence
                yield item
        finally:
            self._subscribers.discard(queue)
