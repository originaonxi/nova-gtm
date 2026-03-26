"""
NOVA V2 — SINGLE PERSONA FULL DEPLOYMENT
Unlocked after V1 pilot passes both go gates.
Budget: $5,000/month | Full NCLEX prepper campaign
New agents: Ads Strategist, Lookalike Builder, Story Amplifier, Influencer Agent,
            Persona Router, Competitor Scout, Script Agent, UGC Rights

Scale gate to V3: 300+ organic entries + 2,000+ verified nurse seed
"""
import asyncio
import structlog
from dotenv import load_dotenv

from nova.config import NovaConfig
from nova.orchestrator.engine import NovaOrchestrator

log = structlog.get_logger()


async def run_v2():
    """Run V2 — full NCLEX prepper deployment."""
    load_dotenv()

    config = NovaConfig(
        version="v2_single_persona",
        daily_budget_cap=170.0,  # ~$5K/month
    )
    orchestrator = NovaOrchestrator(config)

    active = list(orchestrator.get_active_agents().keys())
    log.info("v2.start", active_agents=active, count=len(active))

    print(f"\n=== NOVA V2 — SINGLE PERSONA FULL DEPLOYMENT ===")
    print(f"Active agents: {len(active)}")
    print(f"Budget: $5,000/month | Persona: NCLEX prepper")
    print(f"New: Ads Strategist, Lookalike Builder, Story Amplifier")
    print(f"     Influencer Agent, Persona Router, Competitor Scout\n")

    # Step 1: Build lookalike audiences from HubSpot seed
    log.info("v2.lookalike_build")
    lal_result = await orchestrator.run_agent(
        "lookalike_builder",
        rebuild="full",
        ratios=[0.01],  # 1% LAL
    )
    print(f"Lookalike seed: {lal_result.get('seed_size', 0)} nurses")

    # Step 2: Run full morning cycle
    morning = await orchestrator.morning_cycle(persona="nclex_prepper")

    # Step 3: Ad optimization cycle
    ad_result = await orchestrator.ad_optimization_cycle()

    # Step 4: Story amplifier — score week's entries
    story_result = await orchestrator.run_agent("story_amplifier", days=7)

    # Step 5: Nightly synthesis
    nightly = await orchestrator.nightly_cycle()

    # Check scale gate to V3
    gate_metrics = await orchestrator.check_scale_gates(target_phase=2)

    result = {
        "version": "v2_single_persona",
        "active_agents": len(active),
        "lookalike_seed": lal_result.get("seed_size", 0),
        "morning_cycle": "complete",
        "scale_gate_to_v3": gate_metrics,
    }

    orchestrator.close()
    return result


if __name__ == "__main__":
    asyncio.run(run_v2())
