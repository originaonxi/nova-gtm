"""
TikTok Marketing API — Ads, Custom Audiences, Events API, Spark Ads
Direct API access for the #1 nurse discovery platform.
"""
import hashlib
import structlog
from typing import Any

import httpx

from nova.config import TikTokAdsConfig

log = structlog.get_logger()

BASE_URL = "https://business-api.tiktok.com/open_api/v1.3"


class TikTokAdsClient:
    """TikTok Marketing API — where nurses discover #WhyNursingMoment."""

    def __init__(self, config: TikTokAdsConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Access-Token": config.access_token, "Content-Type": "application/json"},
            timeout=30.0,
        )

    async def create_custom_audience(self, name: str, emails: list[str]) -> str:
        """Create a Custom Audience from nurse emails."""
        hashed = [hashlib.sha256(e.lower().strip().encode()).hexdigest() for e in emails]
        resp = await self._client.post("/dmp/custom_audience/create/", json={
            "advertiser_id": self.config.advertiser_id,
            "custom_audience_name": name,
            "file_paths": [],
            "calculate_type": "UPLOAD",
            "audience_sub_type": "ENGAGEMENT_ORGANIC",
        })
        resp.raise_for_status()
        audience_id = resp.json()["data"]["custom_audience_id"]
        # Upload emails
        for i in range(0, len(hashed), 10000):
            batch = hashed[i:i + 10000]
            await self._client.post("/dmp/custom_audience/update/", json={
                "advertiser_id": self.config.advertiser_id,
                "custom_audience_id": audience_id,
                "action": "APPEND",
                "id_type": "EMAIL_SHA256",
                "id_list": batch,
            })
        log.info("tiktok.audience_created", name=name, emails=len(emails))
        return audience_id

    async def create_lookalike(
        self,
        source_audience_id: str,
        name: str,
        ratio: str = "narrow",  # narrow | balanced | broad
    ) -> str:
        resp = await self._client.post("/dmp/custom_audience/lookalike/create/", json={
            "advertiser_id": self.config.advertiser_id,
            "custom_audience_name": name,
            "lookalike_spec": {
                "source_audience_id": source_audience_id,
                "location_ids": ["6252001"],  # US
                "audience_size": ratio,
            },
        })
        resp.raise_for_status()
        lal_id = resp.json()["data"]["custom_audience_id"]
        log.info("tiktok.lookalike_created", name=name, id=lal_id)
        return lal_id

    async def send_event(
        self,
        event: str,
        email: str,
        properties: dict | None = None,
    ) -> None:
        """Send a server-side event via TikTok Events API."""
        hashed_email = hashlib.sha256(email.lower().strip().encode()).hexdigest()
        payload = {
            "pixel_code": self.config.pixel_id,
            "event": event,
            "timestamp": __import__("time").time(),
            "context": {"user": {"email": hashed_email}},
            "properties": properties or {},
        }
        resp = await self._client.post("/event/track/", json={
            "advertiser_id": self.config.advertiser_id,
            "data": [payload],
        })
        resp.raise_for_status()
        log.info("tiktok.event_sent", event=event)

    async def create_spark_ad(
        self,
        post_id: str,
        audience_id: str,
        daily_budget: float = 50.0,
        name: str = "NOVA Spark Ad",
    ) -> str:
        """Create a Spark Ad from an organic TikTok post."""
        # Create campaign
        camp_resp = await self._client.post("/campaign/create/", json={
            "advertiser_id": self.config.advertiser_id,
            "campaign_name": f"{name} Campaign",
            "objective_type": "TRAFFIC",
            "budget_mode": "BUDGET_MODE_DAY",
            "budget": daily_budget,
        })
        camp_resp.raise_for_status()
        campaign_id = camp_resp.json()["data"]["campaign_id"]

        # Create ad group targeting nurse audience
        adgroup_resp = await self._client.post("/adgroup/create/", json={
            "advertiser_id": self.config.advertiser_id,
            "campaign_id": campaign_id,
            "adgroup_name": f"{name} AdGroup",
            "placement_type": "PLACEMENT_TYPE_AUTOMATIC",
            "budget_mode": "BUDGET_MODE_DAY",
            "budget": daily_budget,
            "schedule_type": "SCHEDULE_FROM_NOW",
            "optimization_goal": "CLICK",
            "bid_type": "BID_TYPE_NO_BID",
            "audience_ids": [audience_id],
            "location_ids": ["6252001"],  # US
            "age_groups": ["AGE_18_24", "AGE_25_34", "AGE_35_44"],
        })
        adgroup_resp.raise_for_status()
        adgroup_id = adgroup_resp.json()["data"]["adgroup_id"]

        # Create Spark Ad
        ad_resp = await self._client.post("/ad/create/", json={
            "advertiser_id": self.config.advertiser_id,
            "adgroup_id": adgroup_id,
            "ad_name": name,
            "ad_format": "SINGLE_VIDEO",
            "tiktok_item_id": post_id,
            "identity_type": "CUSTOMIZED_USER",
        })
        ad_resp.raise_for_status()
        ad_id = ad_resp.json()["data"]["ad_id"]
        log.info("tiktok.spark_ad_created", ad_id=ad_id)
        return ad_id

    async def get_ad_insights(self, ad_id: str) -> dict:
        resp = await self._client.get("/report/integrated/get/", params={
            "advertiser_id": self.config.advertiser_id,
            "report_type": "BASIC",
            "data_level": "AUCTION_AD",
            "dimensions": '["ad_id"]',
            "metrics": '["spend","impressions","clicks","ctr","cpc","conversion","cost_per_conversion"]',
            "filters": f'[{{"field_name":"ad_id","filter_type":"IN","filter_value":"[\\"{ad_id}\\"]"}}]',
        })
        resp.raise_for_status()
        data = resp.json().get("data", {}).get("list", [])
        return data[0].get("metrics", {}) if data else {}

    async def close(self):
        await self._client.aclose()
