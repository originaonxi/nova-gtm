"""
Trend Scout — reads what nurses are talking about TODAY via Perplexity Sonar Pro.
Grounded real-time web intelligence with citations. Not trend labels — actual conversations.
Model: Perplexity Sonar Pro | Active from: V1 Pilot
"""
import structlog
from typing import Any

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.perplexity import PerplexityClient

log = structlog.get_logger()


class TrendScout(NovaAgent):
    name = "trend_scout"
    family = "scout"
    description = "Real-time nursing trend intelligence from the web"
    model = "perplexity-sonar-pro"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.perplexity = PerplexityClient(config.perplexity)

    async def execute(self, **kwargs) -> dict[str, Any]:
        focus_persona = kwargs.get("persona", "nclex_prepper")

        # Get general nursing trends
        nursing_trends = await self.perplexity.get_nursing_trends_today()

        # Get persona-specific trends
        if focus_persona == "nclex_prepper":
            persona_trends = await self.perplexity.get_nclex_trends()
        else:
            persona_trends = await self.perplexity.search(
                f"What are {focus_persona.replace('_', ' ')} nurses "
                f"talking about on social media today? Cite sources."
            )

        # Get competitor intelligence
        competitor_news = await self.perplexity.get_competitor_news()

        # Store trends in semantic memory for Brief Writer to query
        await self.brain.semantic.store(
            content=f"Nursing trends today: {nursing_trends['answer'][:2000]}",
            category="daily_trends",
            metadata={
                "citations": nursing_trends.get("citations", [])[:10],
                "focus_persona": focus_persona,
            },
        )

        await self.brain.semantic.store(
            content=f"Persona trends ({focus_persona}): {persona_trends['answer'][:2000]}",
            category="persona_trends",
            metadata={
                "persona": focus_persona,
                "citations": persona_trends.get("citations", [])[:10],
            },
        )

        await self.brain.semantic.store(
            content=f"Competitor news: {competitor_news['answer'][:2000]}",
            category="competitor_intelligence",
            metadata={
                "citations": competitor_news.get("citations", [])[:10],
            },
        )

        # Emit to Kafka for Brief Writer
        await self.brain.events.emit_agent_action(self.name, "trends_ready", {
            "nursing_trends_summary": nursing_trends["answer"][:500],
            "persona_trends_summary": persona_trends["answer"][:500],
            "competitor_summary": competitor_news["answer"][:500],
            "total_citations": (
                len(nursing_trends.get("citations", []))
                + len(persona_trends.get("citations", []))
                + len(competitor_news.get("citations", []))
            ),
        })

        await self.remember(
            event_type="trends_analyzed",
            content=f"Analyzed trends for {focus_persona}: "
                    f"{len(nursing_trends.get('citations', []))} nursing citations, "
                    f"{len(persona_trends.get('citations', []))} persona citations, "
                    f"{len(competitor_news.get('citations', []))} competitor citations",
        )

        return {
            "nursing_trends": nursing_trends["answer"][:300],
            "persona_trends": persona_trends["answer"][:300],
            "competitor_news": competitor_news["answer"][:300],
            "total_citations": (
                len(nursing_trends.get("citations", []))
                + len(persona_trends.get("citations", []))
                + len(competitor_news.get("citations", []))
            ),
        }
