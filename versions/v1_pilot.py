"""
NOVA V1 — PILOT MICROTEST
$2,500 | 14 days | 1 persona (NCLEX prepper) | 1 platform (TikTok)
4 agents: Social Scout, Brief Writer, Reply Agent, Lead Capture

3 questions to answer:
1. Does positive nursing content get shared? (save rate >8%, share rate >2%)
2. Does the #WhyNursingMoment tag generate organic entries?
3. Does the concierge offer ($10K + lifetime + 24/7 tutors) convert?

Go Gates:
- Gate 1 (Day 8): Organic signal — save >8% OR share >2% OR 3+ organic entries
- Gate 2 (Day 11): Paid signal — CPL <$15 AND CTR >1.2% from $500 Spark Ad
- Kill: CPL >$30 AND share <1% AND zero entries after 14 days → do not scale

Demo: Run this to show the pilot in action with real API calls.
"""
import asyncio
import structlog
from dotenv import load_dotenv

from nova.config import NovaConfig
from nova.orchestrator.engine import NovaOrchestrator

log = structlog.get_logger()


async def run_pilot():
    """Run the V1 Pilot — 4 agents, NCLEX prepper persona, TikTok only."""
    load_dotenv()

    config = NovaConfig(version="v1_pilot")
    orchestrator = NovaOrchestrator(config)

    log.info("v1_pilot.start", active_agents=list(orchestrator.get_active_agents().keys()))

    # Preflight check
    preflight = await orchestrator.brain.preflight()
    log.info("v1_pilot.preflight", checks=preflight)

    # --- DAY 1-2: SETUP ---
    # Brain starts recording from minute one
    log.info("v1_pilot.phase", phase="setup", days="1-2")

    # --- DAY 3-5: ORGANIC SEEDING ---
    # Brief Writer generates 5 NCLEX content pieces
    log.info("v1_pilot.phase", phase="organic_seeding", days="3-5")
    briefs = await orchestrator.run_agent(
        "brief_writer",
        persona="nclex_prepper",
        platform="tiktok",
        num_briefs=5,
    )
    log.info("v1_pilot.briefs_generated", count=briefs.get("briefs_generated", 0))

    # --- DAY 3-8: CONTINUOUS MONITORING ---
    # Social Scout + Reply Agent run continuously
    log.info("v1_pilot.phase", phase="monitoring", days="3-8")

    # Run one cycle of monitoring
    scout_result = await orchestrator.run_agent("social_scout", since_hours=24)
    log.info("v1_pilot.scout", entries=scout_result.get("entries_detected", 0))

    reply_result = await orchestrator.run_agent("reply_agent", since_hours=24)
    log.info("v1_pilot.replies", sent=reply_result.get("replies_sent", 0))

    # --- DAY 8: GO GATE 1 ---
    log.info("v1_pilot.phase", phase="go_gate_1", day=8)
    gates = await orchestrator.check_pilot_gates()
    gate_1 = gates.get("gate_1_organic", {})
    gate_1_pass = any(gate_1.values())
    log.info("v1_pilot.gate_1", result="PASS" if gate_1_pass else "FAIL", signals=gate_1)

    if not gate_1_pass:
        log.warning("v1_pilot.gate_1_failed", action="Brief Writer revises content angles")
        # Brief Writer generates 3 new angles
        await orchestrator.run_agent("brief_writer", persona="nclex_prepper", platform="tiktok", num_briefs=3)
        return {"phase": "gate_1_retest", "gates": gates}

    # --- DAY 9-11: $500 SPARK AD ---
    log.info("v1_pilot.phase", phase="paid_microtest", days="9-11")
    spark_result = await orchestrator.run_agent(
        "ads_strategist",
        action="create_spark_ad",
        platform="tiktok",
        daily_budget=50.0,  # $500 over ~10 days
    )
    log.info("v1_pilot.spark_ad", result=spark_result)

    # --- DAY 11: GO GATE 2 ---
    log.info("v1_pilot.phase", phase="go_gate_2", day=11)
    gates = await orchestrator.check_pilot_gates()
    gate_2 = gates.get("gate_2_paid", {})
    gate_2_pass = all(gate_2.values())
    log.info("v1_pilot.gate_2", result="PASS" if gate_2_pass else "FAIL", signals=gate_2)

    # --- DAY 12-13: CONCIERGE OFFER TEST ---
    log.info("v1_pilot.phase", phase="concierge_test", days="12-13")
    # Lead Capture triggers Klaviyo email sequences with concierge offer

    # --- DAY 14: READ THE BRAIN ---
    log.info("v1_pilot.phase", phase="brain_read", day=14)
    nightly = await orchestrator.nightly_cycle()
    daily_report = await orchestrator.run_agent("reporter")

    final_gates = await orchestrator.check_pilot_gates()

    result = {
        "version": "v1_pilot",
        "status": "complete",
        "gates": final_gates,
        "gate_1_pass": gate_1_pass,
        "gate_2_pass": gate_2_pass,
        "recommendation": "SCALE to V2" if (gate_1_pass and gate_2_pass) else "RETEST",
        "nightly_synthesis": nightly,
    }

    log.info("v1_pilot.complete", recommendation=result["recommendation"])
    orchestrator.close()
    return result


async def demo():
    """Quick demo — runs one morning cycle to show the system working."""
    load_dotenv()

    config = NovaConfig(version="v1_pilot")
    orchestrator = NovaOrchestrator(config)

    print("\n=== NOVA V1 PILOT — DEMO ===")
    print(f"Active agents: {list(orchestrator.get_active_agents().keys())}")
    print(f"Persona: NCLEX prepper | Platform: TikTok")
    print(f"Budget: $2,500 | Duration: 14 days\n")

    # Run morning cycle
    result = await orchestrator.morning_cycle(persona="nclex_prepper")

    print(f"\nMorning cycle complete:")
    for key, val in result.items():
        if isinstance(val, dict):
            print(f"  {key}: {val.get('status', val.get('briefs_generated', 'done'))}")
        elif isinstance(val, list):
            print(f"  {key}: {len(val)} results")

    orchestrator.close()
    return result


if __name__ == "__main__":
    asyncio.run(demo())
