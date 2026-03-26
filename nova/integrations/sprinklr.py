"""
Sprinklr Integration — Social Monitoring + Publishing
Fortune 500 standard for listening across all 7 platforms.
Detects #WhyNursingMoment tags, competitor mentions, nurse conversations.
"""
import structlog
from datetime import datetime, timezone
from typing import Any

import httpx

from nova.config import SprinklrConfig

log = structlog.get_logger()

BASE_URL = "https://api2.sprinklr.com/api/v2"


class SprinklrClient:
    """Sprinklr — social listening + publishing at enterprise scale."""

    def __init__(self, config: SprinklrConfig):
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={
                "Authorization": f"Bearer {config.api_key}",
                "Key": config.api_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    # --- Social Listening ---

    async def search_mentions(
        self,
        query: str,
        platforms: list[str] | None = None,
        since_hours: int = 24,
        limit: int = 100,
    ) -> list[dict]:
        """Search for social mentions matching a query."""
        payload = {
            "query": query,
            "sinceTime": int((datetime.now(timezone.utc).timestamp() - since_hours * 3600) * 1000),
            "rows": limit,
        }
        if platforms:
            payload["channels"] = platforms
        resp = await self._client.post("/listening/search", json=payload)
        resp.raise_for_status()
        data = resp.json()
        mentions = data.get("data", {}).get("messages", [])
        log.info("sprinklr.search", query=query[:50], results=len(mentions))
        return mentions

    async def detect_movement_entries(
        self,
        hashtag: str = "#WhyNursingMoment",
        brand_handle: str = "@SimpleNursing",
        since_hours: int = 1,
    ) -> list[dict]:
        """Detect new #WhyNursingMoment entries across all platforms."""
        mentions = await self.search_mentions(
            query=f"{hashtag} OR {brand_handle}",
            since_hours=since_hours,
        )
        entries = []
        for m in mentions:
            text = m.get("text", "").lower()
            if hashtag.lower() in text or brand_handle.lower() in text:
                entries.append({
                    "platform": m.get("channel", "unknown"),
                    "author": m.get("author", {}).get("screenName", ""),
                    "author_id": m.get("author", {}).get("id", ""),
                    "text": m.get("text", ""),
                    "url": m.get("permalink", ""),
                    "engagement": m.get("metrics", {}).get("engagement", 0),
                    "sentiment": m.get("sentiment", "neutral"),
                    "detected_at": datetime.now(timezone.utc).isoformat(),
                })
        log.info("sprinklr.entries_detected", count=len(entries))
        return entries

    async def get_competitor_activity(
        self,
        competitors: list[str] | None = None,
        since_hours: int = 24,
    ) -> list[dict]:
        """Monitor competitor social activity."""
        competitors = competitors or ["ATI", "UWorld", "Kaplan Nursing", "NurseTim", "Archer Review"]
        all_activity = []
        for comp in competitors:
            mentions = await self.search_mentions(comp, since_hours=since_hours, limit=20)
            for m in mentions:
                all_activity.append({
                    "competitor": comp,
                    "platform": m.get("channel", ""),
                    "text": m.get("text", ""),
                    "engagement": m.get("metrics", {}).get("engagement", 0),
                    "url": m.get("permalink", ""),
                })
        return all_activity

    async def get_sentiment_analysis(
        self,
        query: str,
        since_hours: int = 168,  # 7 days
    ) -> dict:
        """Get sentiment breakdown for a topic."""
        mentions = await self.search_mentions(query, since_hours=since_hours, limit=500)
        sentiments = {"positive": 0, "negative": 0, "neutral": 0}
        for m in mentions:
            s = m.get("sentiment", "neutral").lower()
            sentiments[s] = sentiments.get(s, 0) + 1
        total = sum(sentiments.values()) or 1
        return {
            "total_mentions": total,
            "positive_pct": sentiments["positive"] / total,
            "negative_pct": sentiments["negative"] / total,
            "neutral_pct": sentiments["neutral"] / total,
        }

    # --- Social Publishing ---

    async def publish_content(
        self,
        text: str,
        platform: str,
        media_urls: list[str] | None = None,
        scheduled_time: str | None = None,
    ) -> dict:
        """Publish content to a social platform."""
        payload = {
            "message": text,
            "channel": platform,
        }
        if media_urls:
            payload["mediaUrls"] = media_urls
        if scheduled_time:
            payload["scheduledTime"] = scheduled_time
        resp = await self._client.post("/publishing/post", json=payload)
        resp.raise_for_status()
        result = resp.json()
        log.info("sprinklr.published", platform=platform)
        return result

    async def reply_to_message(
        self,
        message_id: str,
        reply_text: str,
        platform: str,
    ) -> dict:
        """Reply to a social message."""
        payload = {
            "parentMessageId": message_id,
            "message": reply_text,
            "channel": platform,
        }
        resp = await self._client.post("/publishing/reply", json=payload)
        resp.raise_for_status()
        return resp.json()

    async def close(self):
        await self._client.aclose()
