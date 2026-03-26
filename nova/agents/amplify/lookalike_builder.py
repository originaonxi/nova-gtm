"""
Lookalike Builder — every nurse who touches the movement seeds the model.
Rebuilds 1%/2%/5% LAL daily on Meta + TikTok. Segment CDP unifies identity.
By Month 12: the model IS the US nursing population.
Model: Opus 4.6 + Meta CAPI | Active from: V2 Single Persona
"""
import structlog
from typing import Any

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.hubspot import HubSpotCRM
from nova.integrations.meta_ads import MetaAdsClient
from nova.integrations.tiktok_ads import TikTokAdsClient
from nova.integrations.segment import SegmentCDP

log = structlog.get_logger()


class LookalikeBuilder(NovaAgent):
    name = "lookalike_builder"
    family = "amplify"
    description = "Builds and rebuilds lookalike audiences daily from nurse seed data"
    model = "claude-opus-4-6"
    version_required = "v2_single_persona"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.hubspot = HubSpotCRM(config.hubspot)
        self.meta = MetaAdsClient(config.meta_ads)
        self.tiktok = TikTokAdsClient(config.tiktok_ads)
        self.segment = SegmentCDP(config.segment)

    async def execute(self, **kwargs) -> dict[str, Any]:
        rebuild_type = kwargs.get("rebuild", "daily")  # daily | full
        lal_ratios = kwargs.get("ratios", [0.01])  # 1% by default, scale to [0.01, 0.02, 0.05]

        # Step 1: Export nurse emails from HubSpot (the seed weapon)
        emails = await self.hubspot.get_all_nurse_emails_for_seed(limit=100000)
        seed_size = len(emails)

        if seed_size < 100:
            return {"status": "insufficient_seed", "seed_size": seed_size}

        # Step 2: Upload to Meta Custom Audience
        meta_audience_name = f"NOVA Nurse Seed - {seed_size} nurses"
        meta_audience_id = await self.meta.create_custom_audience(
            name=meta_audience_name,
            description="SimpleNursing HubSpot nurse database — movement seed",
        )
        await self.meta.upload_nurse_emails(meta_audience_id, emails)

        # Step 3: Build Meta Lookalikes
        meta_lals = []
        for ratio in lal_ratios:
            lal_id = await self.meta.create_lookalike(
                source_audience_id=meta_audience_id,
                name=f"NOVA {int(ratio*100)}% LAL - US Nurses",
                ratio=ratio,
            )
            meta_lals.append({"ratio": ratio, "id": lal_id})

        # Step 4: Upload to TikTok Custom Audience
        tiktok_audience_id = await self.tiktok.create_custom_audience(
            name=meta_audience_name,
            emails=emails,
        )

        # Step 5: Build TikTok Lookalikes
        tiktok_lals = []
        for ratio_name in (["narrow"] if len(lal_ratios) == 1 else ["narrow", "balanced", "broad"]):
            lal_id = await self.tiktok.create_lookalike(
                source_audience_id=tiktok_audience_id,
                name=f"NOVA {ratio_name} LAL - US Nurses",
                ratio=ratio_name,
            )
            tiktok_lals.append({"ratio": ratio_name, "id": lal_id})

        # Step 6: Track in Segment for identity unification
        for email in emails[:1000]:  # Identify sample for Segment
            await self.segment.identify_nurse(
                nurse_id=email,
                traits={"lookalike_seed": True, "seed_date": "2026-03-26"},
            )

        await self.remember(
            event_type="lookalike_rebuilt",
            content=f"Rebuilt LAL audiences: seed={seed_size}, "
                    f"Meta LALs={len(meta_lals)}, TikTok LALs={len(tiktok_lals)}",
            metadata={
                "seed_size": seed_size,
                "meta_lals": meta_lals,
                "tiktok_lals": tiktok_lals,
            },
        )

        return {
            "seed_size": seed_size,
            "meta_custom_audience": meta_audience_id,
            "meta_lookalikes": meta_lals,
            "tiktok_custom_audience": tiktok_audience_id,
            "tiktok_lookalikes": tiktok_lals,
        }
