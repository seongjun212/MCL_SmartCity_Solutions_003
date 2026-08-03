import asyncio
from collections import defaultdict
from typing import Any


class RealtimeBus:
    def __init__(self) -> None:
        self._queues: dict[str, set[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]]] = defaultdict(set)

    def subscribe(self, zone_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        self._queues[zone_id].add((asyncio.get_running_loop(), queue))
        return queue

    def unsubscribe(self, zone_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._queues[zone_id] = {item for item in self._queues[zone_id] if item[1] is not queue}

    async def publish(self, zone_id: str, event: dict[str, Any]) -> None:
        for loop, queue in list(self._queues[zone_id]):
            def deliver(target: asyncio.Queue[dict[str, Any]] = queue) -> None:
                try:
                    target.put_nowait(event)
                except asyncio.QueueFull:
                    try:
                        target.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                    target.put_nowait({"event_type": "stream.resync_required", "zone_id": zone_id, "reason": "client_queue_overflow"})
            try:
                loop.call_soon_threadsafe(deliver)
            except RuntimeError:
                self.unsubscribe(zone_id, queue)
