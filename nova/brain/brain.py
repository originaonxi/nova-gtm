"""
NOVA Shared Brain — One brain. Every agent. Always learning.

The unified interface that connects all memory layers:
- Episodic (Mem0): What happened, when, what worked, what flopped
- Semantic (Pinecone): Meaning-based search across all nurse content and behavior
- Working (Redis): Real-time campaign state, agent coordination, kill switch
- Warehouse (Snowflake): Persistent truth store, analytics, audit trail
- Events (Kafka): Real-time event streaming between all systems

Every agent reads from and writes to the brain.
The brain gets smarter every day the system runs.
"""
import structlog
from typing import Any

from nova.config import NovaConfig
from nova.brain.episodic import EpisodicMemory
from nova.brain.semantic import SemanticMemory
from nova.brain.working import WorkingMemory
from nova.brain.warehouse import DataWarehouse
from nova.brain.events import EventBus

log = structlog.get_logger()


class NovaBrain:
    """
    The shared brain — central nervous system of the NOVA agent family.

    Every agent receives a reference to this brain on initialization.
    The brain coordinates memory, state, events, and persistence.
    """

    def __init__(self, config: NovaConfig):
        self.config = config
        self.episodic = EpisodicMemory(config.mem0)
        self.semantic = SemanticMemory(config.pinecone, config.openai)
        self.working = WorkingMemory(config.redis)
        self.warehouse = DataWarehouse(config.snowflake)
        self.events = EventBus(config.kafka)
        log.info("brain.initialized", version=config.version)

    # --- Pre-flight checks ---

    async def is_alive(self) -> bool:
        """Check if the kill switch is NOT active."""
        return not await self.working.is_killed()

    async def preflight(self) -> dict[str, bool]:
        """Check all brain subsystems are operational."""
        checks = {}
        try:
            await self.working.get_metric("heartbeat")
            checks["redis"] = True
        except Exception:
            checks["redis"] = False
        try:
            self.warehouse._get_conn()
            checks["snowflake"] = True
        except Exception:
            checks["snowflake"] = False
        checks["kill_switch_clear"] = await self.is_alive()
        log.info("brain.preflight", checks=checks)
        return checks

    # --- Agent-facing convenience methods ---

    async def remember(
        self,
        agent_name: str,
        event_type: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Record something to both episodic memory and event bus."""
        await self.episodic.record_event(agent_name, event_type, content, metadata)
        await self.events.emit_agent_action(agent_name, event_type, {
            "content": content[:500],
            **(metadata or {}),
        })

    async def recall(self, query: str, top_k: int = 10) -> dict:
        """Recall from both episodic and semantic memory."""
        episodic_results = await self.episodic.recall(query, limit=top_k)
        semantic_results = await self.semantic.query(query, top_k=top_k)
        return {
            "episodic": episodic_results,
            "semantic": semantic_results,
        }

    async def learn_from_content(
        self,
        content_text: str,
        platform: str,
        persona: str,
        metrics: dict[str, float],
        agent_name: str,
    ) -> None:
        """
        The learning loop — store content performance in semantic memory
        so future queries return better results. This is what makes the
        brain compound: today's performance teaches tomorrow's Brief Writer.
        """
        # Store in semantic memory for future queries
        await self.semantic.store_content_performance(
            content_text, platform, persona, metrics,
        )
        # Store in warehouse for analytics
        await self.warehouse.update_content_metrics(
            content_id=f"{platform}_{hash(content_text)}",
            metrics=metrics,
        )
        # Record as episodic event
        await self.remember(
            agent_name=agent_name,
            event_type="content_performance_learned",
            content=f"Learned from {platform} content for {persona}: CTR={metrics.get('ctr', 0):.2%}",
            metadata={"platform": platform, "persona": persona, **metrics},
        )
        log.info("brain.learned", platform=platform, persona=persona)

    async def can_contact_nurse(self, nurse_id: str) -> bool:
        """Check the 4-hour cooldown — no agent contacts the same nurse twice."""
        return await self.working.can_contact_nurse(nurse_id)

    async def mark_nurse_contacted(self, nurse_id: str, agent_name: str) -> None:
        await self.working.mark_nurse_contacted(nurse_id, agent_name)

    async def get_budget_remaining(self) -> float:
        return await self.working.get_budget_remaining(self.config.daily_budget_cap)

    async def record_spend(self, amount: float, platform: str, agent_name: str) -> float:
        return await self.working.add_spend(amount, platform, agent_name)

    async def get_today_dashboard(self) -> dict:
        """Get real-time dashboard data for the human command center."""
        metrics = await self.working.get_today_metrics()
        agent_states = await self.working.get_all_agent_states()
        budget_remaining = await self.get_budget_remaining()
        return {
            "metrics": metrics,
            "agent_states": agent_states,
            "budget_remaining": budget_remaining,
            "budget_spent": self.config.daily_budget_cap - budget_remaining,
            "kill_switch_active": not await self.is_alive(),
        }

    # --- Cross-agent learning (the magic) ---

    async def propagate_discovery(
        self,
        discovering_agent: str,
        discovery_type: str,
        discovery: str,
        evidence: dict,
    ) -> None:
        """
        When one agent discovers something, propagate it to the brain
        so every other agent benefits. This is what makes the system alive.

        Example: Reply Agent discovers nurses respond 3x to
        "You said something that stayed with me..." → Brief Writer
        uses this hook in tomorrow's content brief.
        """
        # Store as semantic pattern
        await self.semantic.store(
            content=f"Discovery by {discovering_agent}: {discovery}",
            category="agent_discovery",
            metadata={
                "discovering_agent": discovering_agent,
                "discovery_type": discovery_type,
                **evidence,
            },
        )
        # Store as episodic event
        await self.remember(
            agent_name=discovering_agent,
            event_type="discovery",
            content=discovery,
            metadata={"discovery_type": discovery_type, **evidence},
        )
        # Publish to event bus so listening agents can react immediately
        await self.events.emit_brain_update("agent_discovery", {
            "discovering_agent": discovering_agent,
            "discovery_type": discovery_type,
            "discovery": discovery,
            "evidence": evidence,
        })
        log.info(
            "brain.discovery_propagated",
            agent=discovering_agent,
            type=discovery_type,
        )

    def close(self):
        self.warehouse.close()
