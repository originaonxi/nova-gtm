"""
HubSpot CRM Integration
Millions of nurse records. The seed the entire system is built on.
"""
import structlog
from typing import Any

from hubspot import HubSpot
from hubspot.crm.contacts import SimplePublicObjectInputForCreate, Filter, FilterGroup, PublicObjectSearchRequest

from nova.config import HubSpotConfig

log = structlog.get_logger()


class HubSpotCRM:
    """HubSpot CRM — SimpleNursing's nurse contact database."""

    def __init__(self, config: HubSpotConfig):
        self.client = HubSpot(access_token=config.api_key)
        self.portal_id = config.portal_id

    async def get_nurse_by_email(self, email: str) -> dict | None:
        """Look up a nurse by email."""
        try:
            filter_ = Filter(property_name="email", operator="EQ", value=email)
            filter_group = FilterGroup(filters=[filter_])
            request = PublicObjectSearchRequest(filter_groups=[filter_group])
            result = self.client.crm.contacts.search_api.do_search(public_object_search_request=request)
            if result.results:
                contact = result.results[0]
                return {"id": contact.id, **contact.properties}
            return None
        except Exception as e:
            log.error("hubspot.lookup_failed", email=email, error=str(e))
            return None

    async def create_or_update_nurse(
        self,
        email: str,
        properties: dict[str, str],
    ) -> str:
        """Create or update a nurse contact in HubSpot."""
        existing = await self.get_nurse_by_email(email)
        if existing:
            self.client.crm.contacts.basic_api.update(
                contact_id=existing["id"],
                simple_public_object_input={"properties": properties},
            )
            log.info("hubspot.updated", email=email)
            return existing["id"]
        else:
            properties["email"] = email
            result = self.client.crm.contacts.basic_api.create(
                simple_public_object_input_for_create=SimplePublicObjectInputForCreate(
                    properties=properties
                ),
            )
            log.info("hubspot.created", email=email, id=result.id)
            return result.id

    async def tag_nurse_persona(self, contact_id: str, persona: str) -> None:
        """Tag a nurse with their NOVA persona."""
        self.client.crm.contacts.basic_api.update(
            contact_id=contact_id,
            simple_public_object_input={"properties": {
                "nova_persona": persona,
                "nova_movement_member": "true",
            }},
        )

    async def get_nurses_by_persona(
        self,
        persona: str,
        limit: int = 100,
    ) -> list[dict]:
        """Get all nurses tagged with a specific persona."""
        filter_ = Filter(property_name="nova_persona", operator="EQ", value=persona)
        filter_group = FilterGroup(filters=[filter_])
        request = PublicObjectSearchRequest(
            filter_groups=[filter_group],
            limit=limit,
            properties=["email", "firstname", "lastname", "nova_persona",
                        "lifecyclestage", "nova_propensity_score"],
        )
        result = self.client.crm.contacts.search_api.do_search(public_object_search_request=request)
        return [{"id": c.id, **c.properties} for c in result.results]

    async def get_nclex_preppers(self, limit: int = 1000) -> list[dict]:
        """Get NCLEX preppers — the pilot persona."""
        return await self.get_nurses_by_persona("nclex_prepper", limit=limit)

    async def get_all_nurse_emails_for_seed(self, limit: int = 100000) -> list[str]:
        """Export nurse emails for Meta/TikTok Custom Audience seed."""
        emails = []
        after = None
        while len(emails) < limit:
            result = self.client.crm.contacts.basic_api.get_page(
                limit=100,
                after=after,
                properties=["email"],
            )
            for contact in result.results:
                email = contact.properties.get("email")
                if email:
                    emails.append(email)
            if not result.paging or not result.paging.next:
                break
            after = result.paging.next.after
        log.info("hubspot.exported_emails", count=len(emails))
        return emails

    async def update_propensity_score(self, contact_id: str, score: float) -> None:
        """Update a nurse's SageMaker propensity score."""
        self.client.crm.contacts.basic_api.update(
            contact_id=contact_id,
            simple_public_object_input={"properties": {
                "nova_propensity_score": str(round(score, 2)),
            }},
        )

    async def trigger_workflow(self, contact_id: str, workflow_id: str) -> None:
        """Enroll a contact in a HubSpot workflow (nurture sequence)."""
        self.client.automation.actions_api.enroll(
            workflow_id=workflow_id,
            contact_id=contact_id,
        )
