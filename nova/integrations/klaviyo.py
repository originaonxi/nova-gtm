"""
Klaviyo Integration — Email/SMS for nurse nurture sequences.
6 persona sequences. Concierge offer at conversion moment.
"""
import structlog
from typing import Any

import httpx

from nova.config import KlaviyoConfig

log = structlog.get_logger()

BASE_URL = "https://a.]klaviyo.com/api"


class KlaviyoClient:
    """Klaviyo — nurse email/SMS nurture engine."""

    def __init__(self, config: KlaviyoConfig):
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={
                "Authorization": f"Klaviyo-API-Key {config.api_key}",
                "Content-Type": "application/json",
                "revision": "2024-10-15",
            },
            timeout=30.0,
        )

    # Persona → Klaviyo Flow mapping
    PERSONA_FLOWS = {
        "pre_nursing": "pre_nursing_nurture",
        "nursing_student": "nursing_student_nurture",
        "nclex_prepper": "nclex_prepper_nurture",
        "new_grad_rn": "new_grad_rn_nurture",
        "experienced_rn": "experienced_rn_nurture",
        "travel_nurse": "travel_nurse_nurture",
    }

    async def create_or_update_profile(
        self,
        email: str,
        properties: dict[str, Any],
    ) -> str:
        """Create or update a nurse profile in Klaviyo."""
        payload = {
            "data": {
                "type": "profile",
                "attributes": {
                    "email": email,
                    "properties": {
                        "nova_persona": properties.get("persona", ""),
                        "nova_movement_member": True,
                        "nova_entry_platform": properties.get("platform", ""),
                        "nova_propensity_score": properties.get("propensity_score", 0),
                        **properties,
                    },
                },
            },
        }
        resp = await self._client.post("/profiles/", json=payload)
        if resp.status_code == 409:
            # Profile exists, update instead
            resp = await self._client.patch("/profiles/", json=payload)
        resp.raise_for_status()
        profile_id = resp.json()["data"]["id"]
        log.info("klaviyo.profile_upserted", email=email, id=profile_id)
        return profile_id

    async def add_to_list(self, list_id: str, profile_ids: list[str]) -> None:
        """Add profiles to a Klaviyo list."""
        payload = {
            "data": [{"type": "profile", "id": pid} for pid in profile_ids],
        }
        resp = await self._client.post(f"/lists/{list_id}/relationships/profiles/", json=payload)
        resp.raise_for_status()
        log.info("klaviyo.added_to_list", list_id=list_id, count=len(profile_ids))

    async def trigger_flow(self, email: str, flow_trigger: str, properties: dict | None = None) -> None:
        """Trigger a Klaviyo flow (nurture sequence) for a nurse."""
        payload = {
            "data": {
                "type": "event",
                "attributes": {
                    "profile": {"$email": email},
                    "metric": {"name": flow_trigger},
                    "properties": properties or {},
                },
            },
        }
        resp = await self._client.post("/events/", json=payload)
        resp.raise_for_status()
        log.info("klaviyo.flow_triggered", email=email, flow=flow_trigger)

    async def start_persona_sequence(self, email: str, persona: str, entry_data: dict | None = None) -> None:
        """Start the correct nurture sequence based on persona."""
        flow_name = self.PERSONA_FLOWS.get(persona, "general_nurture")
        await self.trigger_flow(
            email=email,
            flow_trigger=f"nova_{flow_name}_start",
            properties={
                "persona": persona,
                "movement": "#WhyNursingMoment",
                **(entry_data or {}),
            },
        )

    async def send_concierge_offer(self, email: str, nurse_name: str) -> None:
        """Send the concierge offer — $10K + lifetime + 24/7 tutors."""
        await self.trigger_flow(
            email=email,
            flow_trigger="nova_concierge_offer",
            properties={
                "nurse_name": nurse_name,
                "offer": "$10K scholarship + Lifetime SimpleNursing Premium + 24/7 Live E-Tutor Concierge",
            },
        )

    async def track_email_event(
        self,
        email: str,
        event_name: str,
        properties: dict | None = None,
    ) -> None:
        """Track a custom event for analytics."""
        payload = {
            "data": {
                "type": "event",
                "attributes": {
                    "profile": {"$email": email},
                    "metric": {"name": event_name},
                    "properties": properties or {},
                },
            },
        }
        resp = await self._client.post("/events/", json=payload)
        resp.raise_for_status()

    async def get_flow_metrics(self, flow_id: str) -> dict:
        """Get performance metrics for a flow."""
        resp = await self._client.get(f"/flows/{flow_id}/flow-actions/")
        resp.raise_for_status()
        return resp.json()

    async def close(self):
        await self._client.aclose()
