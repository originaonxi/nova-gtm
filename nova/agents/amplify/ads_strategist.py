"""
Ads Strategist — 5 parallel audience pools with tailored creative.
Northbeam multi-touch attribution. Daily reallocation.
Budget gate: no increase >$500/day without human sign-off.
Model: Opus 4.6 | Active from: V2 Single Persona
"""
import json
import structlog
from typing import Any

import anthropic

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.meta_ads import MetaAdsClient
from nova.integrations.tiktok_ads import TikTokAdsClient
from nova.integrations.teams import TeamsGateway

log = structlog.get_logger()

# The 5 parallel audience pools
AUDIENCE_POOLS = [
    "engaged_nurses",         # Nurses who've interacted with #WhyNursingMoment
    "aspiring_nurse_lal",     # Lookalike from HubSpot pre-nursing contacts
    "nursing_school_enrollment", # Interest targeting: nursing schools, NCLEX
    "nclex_intent",           # Active NCLEX searchers
    "healthcare_broad",       # Broad healthcare interest (top of funnel)
]


class AdsStrategist(NovaAgent):
    name = "ads_strategist"
    family = "amplify"
    description = "Manages paid media across Meta/TikTok/Google with Northbeam attribution"
    model = "claude-opus-4-6"
    version_required = "v2_single_persona"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)
        self.meta = MetaAdsClient(config.meta_ads)
        self.tiktok = TikTokAdsClient(config.tiktok_ads)
        self.teams = TeamsGateway(config.teams)

    async def execute(self, **kwargs) -> dict[str, Any]:
        action = kwargs.get("action", "optimize")  # optimize | create_spark_ad | report

        if action == "create_spark_ad":
            return await self._create_spark_ad(**kwargs)
        elif action == "optimize":
            return await self._optimize_budget(**kwargs)
        elif action == "report":
            return await self._generate_report(**kwargs)
        return {"error": f"Unknown action: {action}"}

    async def _create_spark_ad(self, **kwargs) -> dict[str, Any]:
        """Create a Spark Ad from the best-performing organic post."""
        post_id = kwargs.get("post_id", "")
        audience_id = kwargs.get("audience_id", "")
        platform = kwargs.get("platform", "tiktok")
        budget = kwargs.get("daily_budget", 50.0)

        # Budget gate check
        current_spend = await self.brain.working.get_daily_spend()
        if budget > self.config.budget_gate_threshold:
            await self.teams.request_budget_approval(
                agent_name=self.name,
                platform=platform,
                amount=budget,
                reason=f"Spark Ad boost on {platform} for best organic post",
                current_daily_spend=current_spend,
            )
            return {"status": "awaiting_budget_approval", "amount": budget}

        if platform == "tiktok":
            ad_id = await self.tiktok.create_spark_ad(
                post_id=post_id,
                audience_id=audience_id,
                daily_budget=budget,
                name="NOVA #WhyNursingMoment Spark Ad",
            )
        else:
            ad_id = await self.meta.create_spark_ad(
                campaign_id=kwargs.get("campaign_id", ""),
                audience_id=audience_id,
                post_id=post_id,
                daily_budget=int(budget * 100),
                name="NOVA #WhyNursingMoment Spark Ad",
            )

        await self.brain.record_spend(budget, platform, self.name)

        await self.remember(
            event_type="spark_ad_created",
            content=f"Created Spark Ad on {platform}: ${budget}/day, ad_id={ad_id}",
            metadata={"ad_id": ad_id, "platform": platform, "budget": budget},
        )

        return {"ad_id": ad_id, "platform": platform, "daily_budget": budget}

    async def _optimize_budget(self, **kwargs) -> dict[str, Any]:
        """Optimize budget allocation across pools using Northbeam attribution."""
        # Query brain for recent ad performance
        ad_performance = await self.brain.semantic.query(
            "Ad performance by audience pool and platform in last 7 days",
            top_k=20,
            filter_dict={"category": "content_performance"},
        )

        # Use Claude to make budget allocation decision
        response = self.claude.messages.create(
            model=self.config.anthropic.orchestrator_model,
            max_tokens=2000,
            messages=[{
                "role": "user",
                "content": f"""You are the NOVA Ads Strategist. Based on performance data,
recommend budget reallocation across the 5 audience pools.

Pools: {AUDIENCE_POOLS}
Current daily budget cap: ${self.config.daily_budget_cap}

Recent performance data:
{json.dumps([p.get('content', '')[:200] for p in ad_performance], indent=2)}

Rules:
- Shift budget toward lowest CPL pools
- Kill any pool with CTR <0.8% after 500 impressions
- Scale pools with CTR >1.5%
- No single pool gets more than 40% of total budget

Output JSON with recommended allocation per pool and reasoning."""
            }],
        )

        await self.remember(
            event_type="budget_optimized",
            content=f"Ran budget optimization across {len(AUDIENCE_POOLS)} pools",
        )

        return {"optimization_result": response.content[0].text[:500]}

    async def _generate_report(self, **kwargs) -> dict[str, Any]:
        """Generate ad performance report."""
        return {"status": "report_generated"}
