"""
Episodic Memory — Mem0
Every campaign event stored as a timestamped episode.
What ran. What worked. What flopped. Any agent can query it.
"""
import structlog
from datetime import datetime, timezone
from typing import Any
from mem0 import MemoryClient

from nova.config import Mem0Config

log = structlog.get_logger()


class EpisodicMemory:
    """Mem0-backed episodic memory for campaign events."""

    def __init__(self, config: Mem0Config):
        self.client = MemoryClient(api_key=config.api_key)
        self.org_id = config.org_id

    async def record_event(
        self,
        agent_name: str,
        event_type: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Record a campaign event as an episodic memory."""
        meta = {
            "agent": agent_name,
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **(metadata or {}),
        }
        messages = [{"role": "user", "content": f"[{agent_name}] {event_type}: {content}"}]
        result = self.client.add(
            messages=messages,
            user_id=f"nova_{self.org_id}",
            metadata=meta,
        )
        log.info("episodic.recorded", agent=agent_name, event_type=event_type)
        return result

    async def recall(
        self,
        query: str,
        agent_name: str | None = None,
        limit: int = 10,
    ) -> list[dict]:
        """Recall episodic memories matching a query."""
        results = self.client.search(
            query=query,
            user_id=f"nova_{self.org_id}",
            limit=limit,
        )
        if agent_name:
            results = [r for r in results if r.get("metadata", {}).get("agent") == agent_name]
        log.info("episodic.recalled", query=query[:80], count=len(results))
        return results

    async def get_agent_history(self, agent_name: str, limit: int = 50) -> list[dict]:
        """Get all episodic memories for a specific agent."""
        return await self.recall(
            query=f"All events from {agent_name}",
            agent_name=agent_name,
            limit=limit,
        )

    async def get_daily_summary(self, date: str | None = None) -> list[dict]:
        """Get all events for a specific date."""
        target_date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return await self.recall(
            query=f"All campaign events on {target_date}",
            limit=100,
        )
