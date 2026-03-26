"""
Working Memory — Redis
Live campaign state shared across all agents in real time.
No duplicate actions. No contradictions. Millisecond coordination.
"""
import json
import structlog
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis

from nova.config import RedisConfig

log = structlog.get_logger()

# Redis key prefixes
PREFIX_NURSE_CONTACT = "nova:contacted:"
PREFIX_BUDGET = "nova:budget:"
PREFIX_AGENT_STATE = "nova:agent:"
PREFIX_CAMPAIGN = "nova:campaign:"
PREFIX_RATE_LIMIT = "nova:ratelimit:"
PREFIX_KILL_SWITCH = "nova:kill"


class WorkingMemory:
    """Redis-backed working memory for real-time agent coordination."""

    def __init__(self, config: RedisConfig):
        self.redis = aioredis.from_url(config.url, decode_responses=True)
        self.ttl_contact = config.ttl_rate_limit
        self.ttl_working = config.ttl_working_memory
        self.ttl_budget = config.ttl_budget_state

    # --- Kill Switch (G0) ---

    async def activate_kill_switch(self, reason: str) -> None:
        """Halt all agent operations immediately."""
        await self.redis.set(
            PREFIX_KILL_SWITCH,
            json.dumps({"active": True, "reason": reason, "at": datetime.now(timezone.utc).isoformat()}),
        )
        log.critical("kill_switch.activated", reason=reason)

    async def deactivate_kill_switch(self) -> None:
        await self.redis.delete(PREFIX_KILL_SWITCH)
        log.warning("kill_switch.deactivated")

    async def is_killed(self) -> bool:
        val = await self.redis.get(PREFIX_KILL_SWITCH)
        if val:
            data = json.loads(val)
            return data.get("active", False)
        return False

    # --- Nurse Contact Cooldown ---

    async def mark_nurse_contacted(self, nurse_id: str, agent_name: str) -> None:
        """Mark a nurse as recently contacted — prevents other agents from contacting her."""
        key = f"{PREFIX_NURSE_CONTACT}{nurse_id}"
        await self.redis.setex(
            key,
            self.ttl_contact,
            json.dumps({"agent": agent_name, "at": datetime.now(timezone.utc).isoformat()}),
        )

    async def can_contact_nurse(self, nurse_id: str) -> bool:
        """Check if a nurse can be contacted (not in cooldown)."""
        key = f"{PREFIX_NURSE_CONTACT}{nurse_id}"
        return not await self.redis.exists(key)

    async def get_nurse_last_contact(self, nurse_id: str) -> dict | None:
        key = f"{PREFIX_NURSE_CONTACT}{nurse_id}"
        val = await self.redis.get(key)
        return json.loads(val) if val else None

    # --- Budget Tracking ---

    async def get_daily_spend(self, date: str | None = None) -> float:
        target = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"{PREFIX_BUDGET}{target}"
        val = await self.redis.get(key)
        return float(val) if val else 0.0

    async def add_spend(self, amount: float, platform: str, agent_name: str) -> float:
        """Record spend and return new daily total."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"{PREFIX_BUDGET}{today}"
        new_total = await self.redis.incrbyfloat(key, amount)
        await self.redis.expire(key, self.ttl_budget)
        # Store breakdown
        breakdown_key = f"{PREFIX_BUDGET}{today}:breakdown"
        await self.redis.hincrbyfloat(breakdown_key, f"{platform}:{agent_name}", amount)
        await self.redis.expire(breakdown_key, self.ttl_budget)
        log.info("budget.spend", amount=amount, platform=platform, total=new_total)
        return float(new_total)

    async def get_budget_remaining(self, daily_cap: float) -> float:
        spent = await self.get_daily_spend()
        return max(0.0, daily_cap - spent)

    # --- Agent State ---

    async def set_agent_state(self, agent_name: str, state: dict[str, Any]) -> None:
        key = f"{PREFIX_AGENT_STATE}{agent_name}"
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        await self.redis.setex(key, self.ttl_working, json.dumps(state))

    async def get_agent_state(self, agent_name: str) -> dict | None:
        key = f"{PREFIX_AGENT_STATE}{agent_name}"
        val = await self.redis.get(key)
        return json.loads(val) if val else None

    async def get_all_agent_states(self) -> dict[str, dict]:
        """Get all active agent states for the dashboard."""
        states = {}
        async for key in self.redis.scan_iter(f"{PREFIX_AGENT_STATE}*"):
            agent_name = key.replace(PREFIX_AGENT_STATE, "")
            val = await self.redis.get(key)
            if val:
                states[agent_name] = json.loads(val)
        return states

    # --- Campaign Metrics (real-time) ---

    async def increment_metric(self, metric: str, amount: int = 1) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"{PREFIX_CAMPAIGN}{today}:{metric}"
        new_val = await self.redis.incrby(key, amount)
        await self.redis.expire(key, self.ttl_working)
        return new_val

    async def get_metric(self, metric: str, date: str | None = None) -> int:
        target = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"{PREFIX_CAMPAIGN}{target}:{metric}"
        val = await self.redis.get(key)
        return int(val) if val else 0

    async def get_today_metrics(self) -> dict[str, int]:
        """Get all campaign metrics for today."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        metrics = {}
        async for key in self.redis.scan_iter(f"{PREFIX_CAMPAIGN}{today}:*"):
            metric_name = key.split(":")[-1]
            val = await self.redis.get(key)
            metrics[metric_name] = int(val) if val else 0
        return metrics

    # --- Pub/Sub for real-time agent coordination ---

    async def publish_event(self, channel: str, event: dict) -> None:
        """Publish an event for other agents to react to."""
        event["published_at"] = datetime.now(timezone.utc).isoformat()
        await self.redis.publish(f"nova:{channel}", json.dumps(event))

    def subscribe(self, *channels: str):
        """Subscribe to event channels. Returns async iterator."""
        pubsub = self.redis.pubsub()
        return pubsub.subscribe(*[f"nova:{ch}" for ch in channels])
