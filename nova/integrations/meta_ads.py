"""
Meta Marketing API — Ads, Custom Audiences, CAPI, Lookalikes
Direct API access. No middleman. The Ads Strategist and Lookalike Builder use this.
"""
import hashlib
import structlog
from typing import Any

import httpx

from nova.config import MetaAdsConfig

log = structlog.get_logger()

GRAPH_URL = "https://graph.facebook.com/v21.0"


class MetaAdsClient:
    """Meta Marketing API — ads, audiences, CAPI."""

    def __init__(self, config: MetaAdsConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            base_url=GRAPH_URL,
            params={"access_token": config.access_token},
            timeout=30.0,
        )
        self.ad_account = f"act_{config.ad_account_id}"

    # --- Custom Audiences (the seed weapon) ---

    async def create_custom_audience(
        self,
        name: str,
        description: str,
    ) -> str:
        """Create a custom audience for nurse email upload."""
        resp = await self._client.post(
            f"/{self.ad_account}/customaudiences",
            json={
                "name": name,
                "description": description,
                "subtype": "CUSTOM",
                "customer_file_source": "USER_PROVIDED_ONLY",
            },
        )
        resp.raise_for_status()
        audience_id = resp.json()["id"]
        log.info("meta.audience_created", name=name, id=audience_id)
        return audience_id

    async def upload_nurse_emails(
        self,
        audience_id: str,
        emails: list[str],
    ) -> dict:
        """Upload hashed nurse emails to a Custom Audience. Privacy-safe."""
        hashed = [hashlib.sha256(e.lower().strip().encode()).hexdigest() for e in emails]
        # Upload in batches of 10,000
        total_uploaded = 0
        for i in range(0, len(hashed), 10000):
            batch = hashed[i:i + 10000]
            payload = {
                "payload": {
                    "schema": ["EMAIL_SHA256"],
                    "data": [[h] for h in batch],
                },
            }
            resp = await self._client.post(
                f"/{audience_id}/users",
                json=payload,
            )
            resp.raise_for_status()
            total_uploaded += len(batch)

        log.info("meta.emails_uploaded", audience_id=audience_id, count=total_uploaded)
        return {"audience_id": audience_id, "uploaded": total_uploaded}

    async def create_lookalike(
        self,
        source_audience_id: str,
        name: str,
        country: str = "US",
        ratio: float = 0.01,  # 1% lookalike
    ) -> str:
        """Create a Lookalike Audience from a seed Custom Audience."""
        resp = await self._client.post(
            f"/{self.ad_account}/customaudiences",
            json={
                "name": name,
                "subtype": "LOOKALIKE",
                "origin_audience_id": source_audience_id,
                "lookalike_spec": {
                    "country": country,
                    "ratio": ratio,
                    "type": "similarity",
                },
            },
        )
        resp.raise_for_status()
        lal_id = resp.json()["id"]
        log.info("meta.lookalike_created", name=name, ratio=ratio, id=lal_id)
        return lal_id

    # --- Conversions API (CAPI) ---

    async def send_conversion_event(
        self,
        event_name: str,
        email: str,
        event_data: dict[str, Any] | None = None,
    ) -> None:
        """Send a server-side conversion event via CAPI."""
        hashed_email = hashlib.sha256(email.lower().strip().encode()).hexdigest()
        payload = {
            "data": [{
                "event_name": event_name,
                "event_time": int(__import__("time").time()),
                "user_data": {"em": [hashed_email]},
                "action_source": "website",
                **({"custom_data": event_data} if event_data else {}),
            }],
        }
        resp = await self._client.post(
            f"/{self.config.pixel_id}/events",
            json=payload,
        )
        resp.raise_for_status()
        log.info("meta.capi_event", event=event_name)

    # --- Ad Management ---

    async def create_campaign(
        self,
        name: str,
        objective: str = "OUTCOME_ENGAGEMENT",
        daily_budget: int = 5000,  # cents
        status: str = "PAUSED",
    ) -> str:
        resp = await self._client.post(
            f"/{self.ad_account}/campaigns",
            json={
                "name": name,
                "objective": objective,
                "status": status,
                "special_ad_categories": [],
            },
        )
        resp.raise_for_status()
        campaign_id = resp.json()["id"]
        log.info("meta.campaign_created", name=name, id=campaign_id)
        return campaign_id

    async def create_spark_ad(
        self,
        campaign_id: str,
        audience_id: str,
        post_id: str,
        daily_budget: int = 5000,  # cents
        name: str = "NOVA Spark Ad",
    ) -> str:
        """Boost an existing organic post as a Spark-style ad."""
        # Create ad set
        adset_resp = await self._client.post(
            f"/{self.ad_account}/adsets",
            json={
                "name": f"{name} - AdSet",
                "campaign_id": campaign_id,
                "daily_budget": daily_budget,
                "billing_event": "IMPRESSIONS",
                "optimization_goal": "POST_ENGAGEMENT",
                "targeting": {"custom_audiences": [{"id": audience_id}]},
                "status": "PAUSED",
            },
        )
        adset_resp.raise_for_status()
        adset_id = adset_resp.json()["id"]

        # Create ad using existing post
        ad_resp = await self._client.post(
            f"/{self.ad_account}/ads",
            json={
                "name": name,
                "adset_id": adset_id,
                "creative": {"object_story_id": post_id},
                "status": "PAUSED",
            },
        )
        ad_resp.raise_for_status()
        ad_id = ad_resp.json()["id"]
        log.info("meta.spark_ad_created", ad_id=ad_id)
        return ad_id

    async def get_ad_insights(
        self,
        ad_id: str,
        date_preset: str = "today",
    ) -> dict:
        """Get performance metrics for an ad."""
        resp = await self._client.get(
            f"/{ad_id}/insights",
            params={
                "date_preset": date_preset,
                "fields": "impressions,clicks,spend,ctr,cpc,actions,cost_per_action_type",
            },
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])
        return data[0] if data else {}

    async def close(self):
        await self._client.aclose()
