"""
Competitor Scout — tracks ATI, UWorld, Kaplan daily for content gaps.
Detects viral competitor content in 2 hours. Flags content gaps. Weekly competitive brief.
Model: Claude Sonnet 4.6 | Active from: V2 Single Persona
"""
import structlog
from typing import Any

import anthropic

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.sprinklr import SprinklrClient

log = structlog.get_logger()

COMPETITORS = ["ATI", "UWorld", "Kaplan Nursing", "NurseTim", "Archer Review", "Hurst Review"]


class CompetitorScout(NovaAgent):
    name = "competitor_scout"
    family = "scout"
    description = "Tracks competitor activity and identifies content gaps"
    model = "claude-sonnet-4-6"
    version_required = "v2_single_persona"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.sprinklr = SprinklrClient(config.sprinklr)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)

    async def execute(self, **kwargs) -> dict[str, Any]:
        since_hours = kwargs.get("since_hours", 24)

        # Pull competitor social activity
        activity = await self.sprinklr.get_competitor_activity(
            competitors=COMPETITORS,
            since_hours=since_hours,
        )

        # Analyze with Claude to find gaps
        activity_text = "\n".join(
            f"- {a['competitor']} on {a['platform']}: {a['text'][:200]} (engagement: {a['engagement']})"
            for a in activity[:50]
        )

        response = self.claude.messages.create(
            model=self.config.anthropic.mid_tier_model,
            max_tokens=2000,
            messages=[{
                "role": "user",
                "content": f"""Analyze this competitor social media activity from the last {since_hours} hours
in the NCLEX/nursing education space. Identify:

1. CONTENT GAPS: Topics competitors are NOT covering that nurses care about
2. VIRAL CONTENT: Any competitor content getting unusual engagement (>500)
3. COUNTER-PROGRAMMING: Opportunities for SimpleNursing #WhyNursingMoment to fill gaps
4. PRICING/OFFER CHANGES: Any mention of pricing changes or new offers
5. WEAKNESS SIGNALS: Complaints, negative sentiment about competitors

Competitor activity:
{activity_text}

Output as structured JSON with keys: content_gaps, viral_alerts, counter_opportunities, pricing_changes, weakness_signals"""
            }],
        )

        analysis = response.content[0].text

        # Store analysis in brain
        await self.brain.semantic.store(
            content=f"Competitor analysis: {analysis[:2000]}",
            category="competitor_analysis",
            metadata={"competitors_tracked": len(COMPETITORS), "window_hours": since_hours},
        )

        # Check for viral competitor content
        viral = [a for a in activity if a.get("engagement", 0) > 500]
        if viral:
            for v in viral:
                await self.brain.events.emit_agent_action(self.name, "competitor_viral_alert", {
                    "competitor": v["competitor"],
                    "platform": v["platform"],
                    "engagement": v["engagement"],
                    "text": v["text"][:300],
                })

        await self.remember(
            event_type="competitor_scan",
            content=f"Scanned {len(COMPETITORS)} competitors, {len(activity)} posts, "
                    f"{len(viral)} viral alerts",
        )

        return {
            "competitors_tracked": len(COMPETITORS),
            "posts_analyzed": len(activity),
            "viral_alerts": len(viral),
            "analysis_summary": analysis[:500],
        }
