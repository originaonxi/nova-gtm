"""
Segment CDP — Identity unification across all touchpoints.
One nurse = one profile across social, email, product, ads.
"""
import structlog
from typing import Any

import analytics

from nova.config import SegmentConfig

log = structlog.get_logger()


class SegmentCDP:
    """Twilio Segment — unified nurse identity graph."""

    def __init__(self, config: SegmentConfig):
        analytics.write_key = config.write_key
        self.space_id = config.space_id

    async def identify_nurse(
        self,
        nurse_id: str,
        traits: dict[str, Any],
    ) -> None:
        """Identify a nurse with unified traits across all systems."""
        analytics.identify(
            user_id=nurse_id,
            traits={
                "nova_movement_member": True,
                **traits,
            },
        )
        log.info("segment.identified", nurse_id=nurse_id)

    async def track_event(
        self,
        nurse_id: str,
        event: str,
        properties: dict[str, Any] | None = None,
    ) -> None:
        """Track a nurse event for cross-platform attribution."""
        analytics.track(
            user_id=nurse_id,
            event=event,
            properties=properties or {},
        )
        log.info("segment.tracked", nurse_id=nurse_id, event=event)

    async def track_movement_entry(
        self,
        nurse_id: str,
        platform: str,
        content_url: str,
        is_organic: bool,
    ) -> None:
        """Track a #WhyNursingMoment entry."""
        await self.track_event(nurse_id, "Movement Entry", {
            "platform": platform,
            "content_url": content_url,
            "is_organic": is_organic,
            "movement": "#WhyNursingMoment",
        })

    async def track_content_engagement(
        self,
        nurse_id: str,
        content_id: str,
        engagement_type: str,
        platform: str,
    ) -> None:
        """Track content engagement (save, share, comment, click)."""
        await self.track_event(nurse_id, "Content Engagement", {
            "content_id": content_id,
            "engagement_type": engagement_type,
            "platform": platform,
        })

    async def track_conversion(
        self,
        nurse_id: str,
        conversion_type: str,
        value: float = 0.0,
    ) -> None:
        """Track a conversion event."""
        await self.track_event(nurse_id, "Conversion", {
            "conversion_type": conversion_type,
            "value": value,
        })

    async def flush(self):
        analytics.flush()
