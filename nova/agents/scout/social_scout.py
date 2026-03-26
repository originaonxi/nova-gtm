"""
Social Scout — monitors all 7 platforms for #WhyNursingMoment tags within 4 minutes.
Feeds entry log, engagement signals, and viral alerts to orchestrator in real time.
Model: Grok 3 + GPT-4o | Active from: V1 Pilot
"""
import uuid
import structlog
from typing import Any

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.sprinklr import SprinklrClient

log = structlog.get_logger()


class SocialScout(NovaAgent):
    name = "social_scout"
    family = "scout"
    description = "Monitors all platforms for #WhyNursingMoment tags and nurse engagement signals"
    model = "grok-3"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.sprinklr = SprinklrClient(config.sprinklr)

    async def execute(self, **kwargs) -> dict[str, Any]:
        since_hours = kwargs.get("since_hours", 1)

        # Detect new #WhyNursingMoment entries
        entries = await self.sprinklr.detect_movement_entries(
            hashtag=self.config.movement_hashtag,
            brand_handle=self.config.brand_handle,
            since_hours=since_hours,
        )

        new_entries = 0
        organic_entries = 0
        viral_alerts = 0

        for entry in entries:
            entry_id = str(uuid.uuid4())

            # Store in warehouse
            await self.brain.warehouse.store_entry(
                entry_id=entry_id,
                nurse_id=entry["author_id"],
                platform=entry["platform"],
                content_url=entry["url"],
                detected_by=self.name,
                is_organic=True,  # All social scout detections are organic
            )
            new_entries += 1
            organic_entries += 1

            # Emit event to Kafka so other agents can react
            await self.brain.events.emit_social_event(
                platform=entry["platform"],
                event_type="movement_entry_detected",
                data={
                    "entry_id": entry_id,
                    "nurse_id": entry["author_id"],
                    "author": entry["author"],
                    "text": entry["text"][:500],
                    "url": entry["url"],
                    "engagement": entry["engagement"],
                    "sentiment": entry["sentiment"],
                },
            )

            # Check for viral content (high engagement)
            if entry["engagement"] > 1000:
                viral_alerts += 1
                await self.remember(
                    event_type="viral_alert",
                    content=f"Viral entry detected: {entry['author']} on {entry['platform']} "
                            f"with {entry['engagement']} engagement",
                    metadata=entry,
                )

            # Update real-time metrics
            await self.brain.working.increment_metric("entries_detected")
            await self.brain.working.increment_metric("organic_entries")

        # Record what we learned to episodic memory
        await self.remember(
            event_type="scan_complete",
            content=f"Scanned {since_hours}h window: {new_entries} new entries, "
                    f"{organic_entries} organic, {viral_alerts} viral alerts",
        )

        return {
            "entries_detected": new_entries,
            "organic_entries": organic_entries,
            "viral_alerts": viral_alerts,
            "window_hours": since_hours,
        }
