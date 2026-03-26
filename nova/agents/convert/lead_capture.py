"""
Lead Capture — auto-detects entries from social, no form required.
Routes to HubSpot CRM → Segment CDP → Klaviyo persona sequence.
Model: Sonnet 4.6 | Active from: V1 Pilot
"""
import structlog
from typing import Any

import anthropic

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.hubspot import HubSpotCRM
from nova.integrations.segment import SegmentCDP
from nova.integrations.klaviyo import KlaviyoClient

log = structlog.get_logger()


class LeadCapture(NovaAgent):
    name = "lead_capture"
    family = "convert"
    description = "Captures nurse leads from social entries into HubSpot + Klaviyo"
    model = "claude-sonnet-4-6"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)
        self.hubspot = HubSpotCRM(config.hubspot)
        self.segment = SegmentCDP(config.segment)
        self.klaviyo = KlaviyoClient(config.klaviyo)

    async def execute(self, **kwargs) -> dict[str, Any]:
        """Process a social entry and capture the nurse as a lead."""
        entry = kwargs.get("entry", {})
        nurse_handle = entry.get("author", "")
        nurse_id = entry.get("nurse_id", entry.get("author_id", ""))
        platform = entry.get("platform", "")
        content_url = entry.get("url", "")
        entry_text = entry.get("text", "")

        if not nurse_id:
            return {"status": "no_nurse_id"}

        # Step 1: Detect persona from entry content using Claude
        persona_response = self.claude.messages.create(
            model=self.config.anthropic.mid_tier_model,
            max_tokens=100,
            messages=[{
                "role": "user",
                "content": f"""Classify this nurse's persona from their #WhyNursingMoment post.
Choose exactly one: pre_nursing, nursing_student, nclex_prepper, new_grad_rn, experienced_rn, travel_nurse

Post: {entry_text[:500]}
Author: {nurse_handle}
Platform: {platform}

Output only the persona key, nothing else."""
            }],
        )
        persona = persona_response.content[0].text.strip().lower()
        if persona not in self.config.personas:
            persona = "nursing_student"  # safe default

        # Step 2: Create/update in HubSpot
        contact_id = await self.hubspot.create_or_update_nurse(
            email=f"{nurse_handle}@{platform}.nova",  # Placeholder until real email captured
            properties={
                "firstname": nurse_handle,
                "nova_persona": persona,
                "nova_entry_platform": platform,
                "nova_entry_url": content_url,
                "nova_movement_member": "true",
                "lifecyclestage": "lead",
            },
        )

        # Step 3: Track in Segment CDP (identity unification)
        await self.segment.track_movement_entry(
            nurse_id=nurse_id,
            platform=platform,
            content_url=content_url,
            is_organic=True,
        )

        # Step 4: Start Klaviyo persona sequence
        await self.klaviyo.trigger_flow(
            email=f"{nurse_handle}@{platform}.nova",
            flow_trigger=f"nova_{persona}_nurture_start",
            properties={
                "persona": persona,
                "entry_platform": platform,
                "entry_url": content_url,
            },
        )

        # Step 5: Update brain
        await self.brain.working.increment_metric("leads_captured")
        await self.remember(
            event_type="lead_captured",
            content=f"Captured {nurse_handle} from {platform} as {persona}",
            metadata={
                "nurse_id": nurse_id,
                "persona": persona,
                "platform": platform,
                "hubspot_id": contact_id,
            },
        )

        return {
            "nurse_id": nurse_id,
            "persona": persona,
            "platform": platform,
            "hubspot_contact_id": contact_id,
            "status": "captured",
        }
