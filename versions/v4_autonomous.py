"""
NOVA V4 — AUTONOMOUS MODE
The final form. Human approves. Agent does everything else.
Budget: $50,000-$120,000/month
365-day compound intelligence. No competitor can replicate this dataset.

Humans only needed for:
- Monthly scholarship winner selection (G4)
- Budget increases >$500/day (G3)
- Content approval (G2) — can be relaxed to spot-check mode
- Crisis response (always human)

The system runs the 5 living loops:
1. Content loop (24h) — scout → brief → create → publish → measure → learn
2. Identity loop (real-time) — every nurse touch → unified profile → propensity score
3. Ad loop (6h) — Northbeam attribution → budget reallocation → creative rotation
4. Learning loop (nightly) — synthesis → vector update → persona model revision
5. Movement loop (monthly) — scholarship → winner → hero content → new entries → compound
"""
import asyncio
import structlog
from datetime import datetime, timezone
from dotenv import load_dotenv

from nova.config import NovaConfig
from nova.orchestrator.engine import NovaOrchestrator

log = structlog.get_logger()


async def run_v4():
    """Run V4 — fully autonomous with human approval gates only."""
    load_dotenv()

    config = NovaConfig(
        version="v4_autonomous",
        daily_budget_cap=4000.0,  # ~$120K/month
    )
    orchestrator = NovaOrchestrator(config)

    active = list(orchestrator.get_active_agents().keys())
    log.info("v4.start", active_agents=active, count=len(active))

    print(f"\n{'='*60}")
    print(f"  NOVA V4 — AUTONOMOUS MODE")
    print(f"  The first GTM agent that runs itself.")
    print(f"{'='*60}")
    print(f"\n  Active agents: {len(active)}")
    print(f"  Budget: $120,000/month")
    print(f"  Personas: all 6")
    print(f"  Brain age: 365+ days of compound intelligence")
    print(f"  Human role: approve content, pick winners, handle crises")
    print(f"\n  5 Living Loops:")
    print(f"    1. Content loop    — every 24 hours")
    print(f"    2. Identity loop   — real-time (every event)")
    print(f"    3. Ad loop         — every 6 hours")
    print(f"    4. Learning loop   — every night at 11PM")
    print(f"    5. Movement loop   — every month")
    print(f"{'='*60}\n")

    # In V4, the orchestrator runs continuously with scheduled cycles
    personas = config.personas

    # --- THE 5 LIVING LOOPS ---

    # Loop 1: Content loop (morning cycle for all personas)
    log.info("v4.loop1.content")
    for persona in personas:
        await orchestrator.morning_cycle(persona=persona)

    # Loop 2: Identity loop (continuous — Reply Agent + Lead Capture + Persona Router)
    # In production, this runs as a background async task
    log.info("v4.loop2.identity")
    scout_result = await orchestrator.run_agent("social_scout", since_hours=1)
    if scout_result.get("entries_detected", 0) > 0:
        await orchestrator.run_agent("lead_capture")

    # Loop 3: Ad loop (every 6 hours)
    log.info("v4.loop3.ads")
    await orchestrator.ad_optimization_cycle()

    # Loop 4: Learning loop (nightly)
    log.info("v4.loop4.learning")
    nightly = await orchestrator.nightly_cycle()

    # Loop 5: Movement loop (monthly check)
    log.info("v4.loop5.movement")
    now = datetime.now(timezone.utc)
    if now.day >= 21:  # Week 3+: scholarship finalists
        await orchestrator.run_agent("scholarship_engine", action="finalists")

    # Brain dashboard
    dashboard = await orchestrator.brain.get_today_dashboard()

    print(f"\n  Today's Dashboard:")
    print(f"    Entries detected: {dashboard['metrics'].get('entries_detected', 0)}")
    print(f"    Leads captured:   {dashboard['metrics'].get('leads_captured', 0)}")
    print(f"    Replies sent:     {dashboard['metrics'].get('replies_sent', 0)}")
    print(f"    Budget spent:     ${dashboard['budget_spent']:.0f}")
    print(f"    Budget remaining: ${dashboard['budget_remaining']:.0f}")
    print(f"    Kill switch:      {'ACTIVE' if dashboard['kill_switch_active'] else 'clear'}")
    print(f"\n  Brain state:")
    print(f"    Active agents:    {len(dashboard['agent_states'])}")
    print(f"    Learnings today:  {dashboard['metrics'].get('brain_learnings', 0)}")

    orchestrator.close()
    return {
        "version": "v4_autonomous",
        "status": "autonomous",
        "active_agents": len(active),
        "dashboard": dashboard,
    }


async def run_forever():
    """Production mode — runs all 5 loops on their natural schedules."""
    load_dotenv()

    config = NovaConfig(version="v4_autonomous", daily_budget_cap=4000.0)
    orchestrator = NovaOrchestrator(config)

    log.info("v4.production.start")

    while True:
        now = datetime.now(timezone.utc)
        hour = now.hour

        try:
            if not await orchestrator.brain.is_alive():
                log.critical("v4.killed")
                await asyncio.sleep(60)
                continue

            # 6:00 AM — Morning cycle
            if hour == 6:
                for persona in config.personas:
                    await orchestrator.morning_cycle(persona=persona)

            # Every 15 min — Continuous monitoring
            await orchestrator.run_agent("social_scout", since_hours=0.25)
            await orchestrator.run_agent("reply_agent", since_hours=0.25)

            # Every 6 hours — Ad optimization
            if hour in [0, 6, 12, 18]:
                await orchestrator.ad_optimization_cycle()

            # 11:00 PM — Nightly synthesis
            if hour == 23:
                await orchestrator.nightly_cycle()

            await asyncio.sleep(900)  # 15 minutes

        except Exception as e:
            log.error("v4.loop_error", error=str(e))
            await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(run_v4())
