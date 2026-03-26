"""
NOVA Orchestrator — Master brain. Routes tasks. Holds campaign memory.
Runs 6AM planning + continuous event loop + 11PM nightly synthesis.

The daily cycle:
6:00 AM — Scout agents run. Trends pulled. Competitor gaps identified.
6:30 AM — Brief Writer produces 3 content angles with hooks, CTAs, hashtags.
7:00 AM — Reporter sends daily dashboard to Teams.
7:30 AM — All briefs sent to human review queue via Teams.
8:00 AM — Approved content scheduled. Reply Agent activates.
Throughout day — Reply Agent monitors. Lookalike Builder updates seeds.
Every 6 hours — Ads Strategist optimizes budget allocation.
11:00 PM — Memory Agent synthesizes. Tomorrow's brief adjusted.
"""
import asyncio
import structlog
from datetime import datetime, timezone
from typing import Any

from nova.brain.brain import NovaBrain
from nova.config import NovaConfig

# All agent families
from nova.agents.scout import SocialScout, TrendScout, CompetitorScout
from nova.agents.create import BriefWriter, ScriptAgent, StoryAmplifier, ReplyAgent, UGCRightsAgent, VisualAgent
from nova.agents.amplify import LookalikeBuilder, AdsStrategist, InfluencerAgent
from nova.agents.convert import LeadCapture, PersonaRouter, ScholarshipEngine
from nova.agents.learn import MemoryAgent, Reporter

from nova.integrations.teams import TeamsGateway

log = structlog.get_logger()


class NovaOrchestrator:
    """
    The NOVA orchestrator — coordinates all 17 agents across the daily cycle.
    Version-aware: only activates agents appropriate for the current version.
    """

    def __init__(self, config: NovaConfig):
        self.config = config
        self.brain = NovaBrain(config)
        self.teams = TeamsGateway(config.teams)

        # Initialize all agents with shared brain
        self.agents = {
            # Scout family
            "social_scout": SocialScout(self.brain, config),
            "trend_scout": TrendScout(self.brain, config),
            "competitor_scout": CompetitorScout(self.brain, config),
            # Create family
            "brief_writer": BriefWriter(self.brain, config),
            "script_agent": ScriptAgent(self.brain, config),
            "story_amplifier": StoryAmplifier(self.brain, config),
            "reply_agent": ReplyAgent(self.brain, config),
            "ugc_rights": UGCRightsAgent(self.brain, config),
            "visual_agent": VisualAgent(self.brain, config),
            # Amplify family
            "lookalike_builder": LookalikeBuilder(self.brain, config),
            "ads_strategist": AdsStrategist(self.brain, config),
            "influencer_agent": InfluencerAgent(self.brain, config),
            # Convert family
            "lead_capture": LeadCapture(self.brain, config),
            "persona_router": PersonaRouter(self.brain, config),
            "scholarship_engine": ScholarshipEngine(self.brain, config),
            # Learn family
            "memory_agent": MemoryAgent(self.brain, config),
            "reporter": Reporter(self.brain, config),
        }

        log.info(
            "orchestrator.initialized",
            version=config.version,
            total_agents=len(self.agents),
            active_agents=len(self.get_active_agents()),
        )

    def get_active_agents(self) -> dict[str, Any]:
        """Get only agents active in the current version."""
        return {
            name: agent for name, agent in self.agents.items()
            if agent.is_active_in_version(self.config.version)
        }

    async def run_agent(self, agent_name: str, **kwargs) -> dict:
        """Run a single agent by name."""
        agent = self.agents.get(agent_name)
        if not agent:
            return {"error": f"Unknown agent: {agent_name}"}
        return await agent.run(**kwargs)

    # --- Daily Cycle ---

    async def morning_cycle(self, persona: str = "nclex_prepper") -> dict:
        """6:00-7:30 AM cycle — scout, brief, report."""
        results = {}

        # Check brain is alive
        preflight = await self.brain.preflight()
        if not preflight.get("kill_switch_clear"):
            log.critical("orchestrator.killed")
            return {"status": "killed"}

        # 6:00 AM — Scout agents run in parallel
        log.info("orchestrator.morning.scouts_start")
        scout_tasks = []
        if self.agents["social_scout"].is_active_in_version(self.config.version):
            scout_tasks.append(self.run_agent("social_scout", since_hours=12))
        if self.agents["trend_scout"].is_active_in_version(self.config.version):
            scout_tasks.append(self.run_agent("trend_scout", persona=persona))
        if self.agents["competitor_scout"].is_active_in_version(self.config.version):
            scout_tasks.append(self.run_agent("competitor_scout", since_hours=24))

        if scout_tasks:
            scout_results = await asyncio.gather(*scout_tasks, return_exceptions=True)
            results["scouts"] = [r if not isinstance(r, Exception) else {"error": str(r)} for r in scout_results]

        # 6:30 AM — Brief Writer generates content
        log.info("orchestrator.morning.brief_start")
        results["briefs"] = await self.run_agent(
            "brief_writer",
            persona=persona,
            platform="tiktok",
            num_briefs=3,
        )

        # 7:00 AM — Reporter sends daily digest
        log.info("orchestrator.morning.report_start")
        results["report"] = await self.run_agent("reporter")

        log.info("orchestrator.morning.complete", results_keys=list(results.keys()))
        return results

    async def continuous_loop(self, interval_minutes: int = 15) -> None:
        """Throughout-day loop — Reply Agent + Lead Capture on every cycle."""
        log.info("orchestrator.continuous.start", interval=interval_minutes)

        while True:
            if not await self.brain.is_alive():
                log.warning("orchestrator.continuous.killed")
                break

            # Reply Agent — respond to all engagement
            if self.agents["reply_agent"].is_active_in_version(self.config.version):
                await self.run_agent("reply_agent", since_hours=0.5)

            # Social Scout — detect new entries
            if self.agents["social_scout"].is_active_in_version(self.config.version):
                entries_result = await self.run_agent("social_scout", since_hours=0.25)

                # For each new entry, run Lead Capture
                if entries_result.get("entries_detected", 0) > 0:
                    await self.run_agent("lead_capture")

            await asyncio.sleep(interval_minutes * 60)

    async def ad_optimization_cycle(self) -> dict:
        """Every 6 hours — Ads Strategist optimizes budget."""
        if not self.agents["ads_strategist"].is_active_in_version(self.config.version):
            return {"status": "inactive"}

        return await self.run_agent("ads_strategist", action="optimize")

    async def nightly_cycle(self) -> dict:
        """11:00 PM — Memory Agent synthesizes, brain updates for tomorrow."""
        results = {}

        # Story Amplifier — score the day's entries
        if self.agents["story_amplifier"].is_active_in_version(self.config.version):
            results["stories"] = await self.run_agent("story_amplifier", days=1)

        # Memory Agent — nightly synthesis
        log.info("orchestrator.nightly.synthesis_start")
        results["synthesis"] = await self.run_agent("memory_agent")

        log.info("orchestrator.nightly.complete")
        return results

    # --- Scale Gates ---

    async def check_pilot_gates(self) -> dict:
        """Check if pilot metrics pass the go gates."""
        metrics = await self.brain.warehouse.get_pilot_metrics()
        return {
            "metrics": metrics,
            "gate_1_organic": {
                "save_rate_gt_8pct": float(metrics.get("AVG_SAVE_RATE", 0)) > 0.08,
                "share_rate_gt_2pct": float(metrics.get("AVG_SHARE_RATE", 0)) > 0.02,
                "organic_entries_gte_3": int(metrics.get("ORGANIC_ENTRIES", 0)) >= 3,
            },
            "gate_2_paid": {
                "cpl_lt_15": float(metrics.get("AVG_CPL", 999)) < 15,
                "ctr_gt_1_2pct": float(metrics.get("AVG_CTR", 0)) > 0.012,
            },
        }

    async def check_scale_gates(self, target_phase: int) -> dict:
        """Check metrics for phase transitions."""
        return await self.brain.warehouse.get_scale_gate_metrics(target_phase)

    # --- Full Daily Run ---

    async def run_full_day(self, persona: str = "nclex_prepper") -> dict:
        """Run the complete daily cycle — morning, continuous, nightly."""
        results = {}
        results["morning"] = await self.morning_cycle(persona=persona)
        results["ad_optimization"] = await self.ad_optimization_cycle()
        results["nightly"] = await self.nightly_cycle()
        return results

    # --- Kill Switch ---

    async def kill(self, reason: str) -> None:
        """G0: Halt everything in 30 seconds."""
        await self.brain.working.activate_kill_switch(reason)
        await self.teams.send_kill_switch_alert(reason, "orchestrator")
        log.critical("orchestrator.kill_switch", reason=reason)

    async def resume(self) -> None:
        """Deactivate kill switch and resume operations."""
        await self.brain.working.deactivate_kill_switch()
        log.warning("orchestrator.resumed")

    def close(self):
        self.brain.close()
