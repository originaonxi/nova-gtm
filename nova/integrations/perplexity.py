"""
Perplexity Sonar Pro — Real-time web intelligence with citations.
What nurses are reading TODAY, not last week.
"""
import structlog

import httpx

from nova.config import PerplexityConfig

log = structlog.get_logger()


class PerplexityClient:
    """Perplexity Sonar Pro — grounded real-time nurse trend intelligence."""

    def __init__(self, config: PerplexityConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            base_url="https://api.perplexity.ai",
            headers={
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
            },
            timeout=60.0,
        )

    async def search(self, query: str, focus: str = "internet") -> dict:
        """Search with Perplexity Sonar for real-time intelligence."""
        resp = await self._client.post("/chat/completions", json={
            "model": self.config.model,
            "messages": [{"role": "user", "content": query}],
            "search_focus": focus,
            "return_citations": True,
        })
        resp.raise_for_status()
        data = resp.json()
        result = {
            "answer": data["choices"][0]["message"]["content"],
            "citations": data.get("citations", []),
        }
        log.info("perplexity.searched", query=query[:60])
        return result

    async def get_nursing_trends_today(self) -> dict:
        """What are nurses talking about RIGHT NOW?"""
        return await self.search(
            "What are the most discussed topics among nurses on social media today? "
            "Include specific articles, Reddit threads, TikTok trends, and Twitter/X discussions. "
            "Focus on: NCLEX, nursing school, burnout, travel nursing, nurse salary, "
            "nursing legislation, and nursing education. Cite sources."
        )

    async def get_nclex_trends(self) -> dict:
        """NCLEX-specific trends for the pilot persona."""
        return await self.search(
            "What are nursing students saying about NCLEX preparation today? "
            "Include Reddit r/NCLEX discussions, TikTok study tips, anxiety posts, "
            "pass/fail stories from the last 48 hours. Cite sources."
        )

    async def get_competitor_news(self, competitors: list[str] | None = None) -> dict:
        """Latest news about nursing prep competitors."""
        comps = competitors or ["UWorld", "ATI", "Kaplan Nursing", "Archer Review", "Hurst Review"]
        return await self.search(
            f"What is the latest news about these NCLEX prep companies: {', '.join(comps)}? "
            "Include pricing changes, new features, social media activity, reviews, "
            "and any complaints from nursing students. Last 7 days only."
        )

    async def close(self):
        await self._client.aclose()
