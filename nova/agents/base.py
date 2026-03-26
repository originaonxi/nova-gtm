"""
Base Agent — Every NOVA agent inherits from this.
Provides brain access, guardrail checks, logging, and lifecycle management.
"""
import time
import structlog
from abc import ABC, abstractmethod
from typing import Any

from nova.brain.brain import NovaBrain
from nova.config import NovaConfig

log = structlog.get_logger()


class NovaAgent(ABC):
    """
    Base class for all NOVA agents.

    Every agent:
    - Has access to the shared brain
    - Checks the kill switch before every run
    - Logs its runs to Snowflake
    - Reports its state to Redis
    - Records episodic memories
    """

    name: str = "base_agent"
    family: str = "base"  # scout | create | amplify | convert | learn
    description: str = ""
    model: str = ""  # AI model this agent primarily uses
    version_required: str = "v1_pilot"  # minimum version to activate

    VERSION_ORDER = {
        "v1_pilot": 1,
        "v2_single_persona": 2,
        "v3_all_personas": 3,
        "v4_autonomous": 4,
    }

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        self.brain = brain
        self.config = config
        self._log = log.bind(agent=self.name, family=self.family)

    def is_active_in_version(self, current_version: str) -> bool:
        """Check if this agent should be active in the current system version."""
        current = self.VERSION_ORDER.get(current_version, 0)
        required = self.VERSION_ORDER.get(self.version_required, 0)
        return current >= required

    async def run(self, **kwargs) -> dict[str, Any]:
        """Execute the agent's main loop with full lifecycle management."""
        start = time.time()

        # Check kill switch
        if not await self.brain.is_alive():
            self._log.warning("agent.killed", reason="kill switch active")
            return {"status": "killed", "reason": "kill switch active"}

        # Check version
        if not self.is_active_in_version(self.config.version):
            self._log.info("agent.inactive", current=self.config.version, required=self.version_required)
            return {"status": "inactive", "reason": f"requires {self.version_required}"}

        # Update state to running
        await self.brain.working.set_agent_state(self.name, {
            "status": "running",
            "started_at": time.time(),
            "kwargs": {k: str(v)[:100] for k, v in kwargs.items()},
        })

        try:
            self._log.info("agent.start")
            result = await self.execute(**kwargs)

            duration = time.time() - start

            # Log to warehouse
            await self.brain.warehouse.log_agent_run(
                agent_name=self.name,
                version=self.config.version,
                status="success",
                metrics=result,
                duration_seconds=duration,
            )

            # Update state to idle
            await self.brain.working.set_agent_state(self.name, {
                "status": "idle",
                "last_run": time.time(),
                "last_duration": duration,
                "last_result": {k: str(v)[:200] for k, v in result.items()},
            })

            self._log.info("agent.complete", duration=f"{duration:.1f}s")
            return {"status": "success", "duration": duration, **result}

        except Exception as e:
            duration = time.time() - start
            self._log.error("agent.failed", error=str(e), duration=f"{duration:.1f}s")

            await self.brain.warehouse.log_agent_run(
                agent_name=self.name,
                version=self.config.version,
                status="error",
                metrics={"error": str(e)},
                duration_seconds=duration,
            )

            await self.brain.working.set_agent_state(self.name, {
                "status": "error",
                "error": str(e),
                "failed_at": time.time(),
            })

            return {"status": "error", "error": str(e), "duration": duration}

    @abstractmethod
    async def execute(self, **kwargs) -> dict[str, Any]:
        """The agent's actual work. Override this in each agent."""
        ...

    # --- Convenience methods for subclasses ---

    async def remember(self, event_type: str, content: str, metadata: dict | None = None):
        """Record an episodic memory."""
        await self.brain.remember(self.name, event_type, content, metadata)

    async def recall(self, query: str, top_k: int = 10) -> dict:
        """Recall from the shared brain."""
        return await self.brain.recall(query, top_k=top_k)

    async def discover(self, discovery_type: str, discovery: str, evidence: dict):
        """Propagate a discovery to all other agents via the shared brain."""
        await self.brain.propagate_discovery(
            discovering_agent=self.name,
            discovery_type=discovery_type,
            discovery=discovery,
            evidence=evidence,
        )

    async def check_budget(self, required: float) -> bool:
        """Check if there's enough budget remaining."""
        remaining = await self.brain.get_budget_remaining()
        return remaining >= required
