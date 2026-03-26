"""
NOVA V3 — ALL 6 PERSONAS ACTIVE
Unlocked after V2: 300+ organic entries + 2,000+ nurse seed
Budget: $15,000/month | All 17 agents at full power
New agents: Scholarship Engine, Visual Agent, PR Agent
Monthly scholarship cycle begins. Concierge Activator ready.

Scale gate to V4: 5,000+ total entries + ROAS >2.5x + first winner announced
"""
import asyncio
import structlog
from dotenv import load_dotenv

from nova.config import NovaConfig
from nova.orchestrator.engine import NovaOrchestrator

log = structlog.get_logger()

ALL_PERSONAS = [
    "nclex_prepper",
    "nursing_student",
    "pre_nursing",
    "new_grad_rn",
    "experienced_rn",
    "travel_nurse",
]


async def run_v3():
    """Run V3 — all personas, all agents."""
    load_dotenv()

    config = NovaConfig(
        version="v3_all_personas",
        daily_budget_cap=500.0,  # ~$15K/month
    )
    orchestrator = NovaOrchestrator(config)

    active = list(orchestrator.get_active_agents().keys())
    log.info("v3.start", active_agents=active, count=len(active))

    print(f"\n=== NOVA V3 — ALL 6 PERSONAS ===")
    print(f"All {len(active)} agents active")
    print(f"Budget: $15,000/month")
    print(f"Personas: {', '.join(ALL_PERSONAS)}")
    print(f"Scholarship Engine: ACTIVE\n")

    # Run morning cycle for each persona in parallel
    morning_tasks = [
        orchestrator.morning_cycle(persona=persona)
        for persona in ALL_PERSONAS
    ]
    morning_results = await asyncio.gather(*morning_tasks, return_exceptions=True)

    # Lookalike rebuild with expanded ratios
    lal_result = await orchestrator.run_agent(
        "lookalike_builder",
        rebuild="full",
        ratios=[0.01, 0.02, 0.05],  # 1%, 2%, 5% LALs
    )

    # Monthly scholarship scoring
    scholarship_result = await orchestrator.run_agent(
        "scholarship_engine",
        action="score",
    )

    # Nightly synthesis
    nightly = await orchestrator.nightly_cycle()

    orchestrator.close()
    return {
        "version": "v3_all_personas",
        "active_agents": len(active),
        "personas_running": len(ALL_PERSONAS),
        "scholarship_status": scholarship_result.get("status", "scored"),
    }


if __name__ == "__main__":
    asyncio.run(run_v3())
