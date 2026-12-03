import asyncio
from collections import defaultdict
from typing import Any, AsyncGenerator
from uuid import UUID

from app.db.session import AsyncSessionLocal
from app.models import AgentEvent


class EventBus:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)

    def subscribe(self, run_id: UUID) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._queues[str(run_id)].append(q)
        return q

    def unsubscribe(self, run_id: UUID, q: asyncio.Queue[dict[str, Any]]) -> None:
        key = str(run_id)
        if q in self._queues[key]:
            self._queues[key].remove(q)

    async def emit(self, run_id: UUID, agent_name: str, event_type: str, payload: dict[str, Any]) -> None:
        async with AsyncSessionLocal() as db:
            ev = AgentEvent(
                run_id=run_id,
                agent_name=agent_name,
                event_type=event_type,
                payload=payload,
            )
            db.add(ev)
            await db.commit()

        message = {
            "run_id": str(run_id),
            "agent_name": agent_name,
            "event_type": event_type,
            "payload": payload,
        }
        for q in self._queues.get(str(run_id), []):
            await q.put(message)


event_bus = EventBus()


async def sse_generator(run_id: UUID) -> AsyncGenerator[dict[str, Any], None]:
    q = event_bus.subscribe(run_id)
    try:
        while True:
            msg = await q.get()
            yield {"event": msg["event_type"], "data": msg}
            if msg["event_type"] in ("run_completed", "run_failed"):
                break
    finally:
        event_bus.unsubscribe(run_id, q)
