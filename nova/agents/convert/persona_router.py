"""
Persona Router — auto-detects entry from social tag, reads 6 signals to assign persona.
Fires correct email+SMS sequence within 15 min. Concierge offer at conversion moment.
Model: Sonnet 4.6 + Segment | Active from: V2 Single Persona
"""
import structlog
from typing import Any

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.klaviyo import KlaviyoClient
from nova.integrations.segment import SegmentCDP

log = structlog.get_logger()


class PersonaRouter(NovaAgent):
    name = "persona_router"
    family = "convert"
    description = "Routes nurses to the correct nurture sequence by persona"
    model = "claude-sonnet-4-6"
    version_required = "v2_single_persona"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.klaviyo = KlaviyoClient(config.klaviyo)
        self.segment = SegmentCDP(config.segment)

    async def execute(self, **kwargs) -> dict[str, Any]:
        nurse_id = kwargs.get("nurse_id", "")
        email = kwargs.get("email", "")
        persona = kwargs.get("persona", "")

        if not persona or not email:
            return {"status": "missing_data"}

        # Start the persona-specific nurture sequence
        await self.klaviyo.start_persona_sequence(
            email=email,
            persona=persona,
            entry_data=kwargs.get("entry_data", {}),
        )

        # Track in Segment
        await self.segment.identify_nurse(
            nurse_id=nurse_id,
            traits={"persona": persona, "nurture_started": True},
        )

        # Check propensity score — if >85, fire concierge offer immediately
        nurse_profile = await self.brain.warehouse.get_nurse_profile(nurse_id)
        if nurse_profile and float(nurse_profile.get("PROPENSITY_SCORE", 0)) > 85:
            await self.klaviyo.send_concierge_offer(email, nurse_profile.get("FIRSTNAME", "Nurse"))
            await self.remember(
                event_type="concierge_offer_fired",
                content=f"High propensity ({nurse_profile.get('PROPENSITY_SCORE')}) — "
                        f"fired concierge offer to {email}",
            )

        # Cross-agent learning: track which personas convert
        await self.discover(
            discovery_type="persona_routing_pattern",
            discovery=f"Routed {persona} nurse from {kwargs.get('platform', 'unknown')}",
            evidence={"persona": persona, "nurse_id": nurse_id},
        )

        return {"nurse_id": nurse_id, "persona": persona, "sequence_started": True}
