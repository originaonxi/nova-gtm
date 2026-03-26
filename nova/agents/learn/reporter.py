"""
Reporter — 7AM daily Teams digest.
Reach, entries, spend, top story, agent activity, brain learnings.
Model: Sonnet 4.6 | Active from: V1 Pilot
"""
import structlog
from typing import Any

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.teams import TeamsGateway

log = structlog.get_logger()


class Reporter(NovaAgent):
    name = "reporter"
    family = "learn"
    description = "Generates and sends the daily intelligence report via Teams"
    model = "claude-sonnet-4-6"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.teams = TeamsGateway(config.teams)

    async def execute(self, **kwargs) -> dict[str, Any]:
        # Gather dashboard data from brain
        dashboard = await self.brain.get_today_dashboard()
        metrics = dashboard["metrics"]

        report = {
            "reach": metrics.get("reach", 0),
            "entries": metrics.get("entries_detected", 0),
            "organic_entries": metrics.get("organic_entries", 0),
            "spend": dashboard["budget_spent"],
            "leads": metrics.get("leads_captured", 0),
            "replies": metrics.get("replies_sent", 0),
            "top_story": "Pending first entry",
            "brain_learnings": metrics.get("brain_learnings", 0),
            "anomalies": metrics.get("anomalies", 0),
        }

        # Send to Teams
        await self.teams.send_daily_report(report)

        await self.remember(
            event_type="daily_report_sent",
            content=f"Daily report: {report['entries']} entries, "
                    f"${report['spend']:.0f} spent, {report['leads']} leads",
        )

        return report
