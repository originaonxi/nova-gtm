"""
Microsoft Teams Integration — Human Gates
All human approvals flow through Teams Adaptive Cards.
Content approval, budget gates, scholarship, crisis alerts, kill switch.
"""
import json
import structlog
from datetime import datetime, timezone
from typing import Any

import httpx

from nova.config import TeamsConfig

log = structlog.get_logger()


class TeamsGateway:
    """Microsoft Teams webhook integration for human approval gates."""

    def __init__(self, config: TeamsConfig):
        self.config = config
        self._client = httpx.AsyncClient(timeout=30.0)

    async def _send_card(self, webhook_url: str, card: dict) -> bool:
        """Send an Adaptive Card to a Teams channel."""
        payload = {
            "type": "message",
            "attachments": [{
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": card,
            }],
        }
        try:
            resp = await self._client.post(webhook_url, json=payload)
            resp.raise_for_status()
            log.info("teams.card_sent", webhook=webhook_url[:50])
            return True
        except Exception as e:
            log.error("teams.send_failed", error=str(e))
            return False

    # --- G2: Content Approval Gate ---

    async def request_content_approval(
        self,
        content_id: str,
        content_text: str,
        platform: str,
        persona: str,
        agent_name: str,
        hook: str,
        cta: str,
    ) -> bool:
        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "NOVA Content Approval Required",
                    "weight": "Bolder",
                    "size": "Large",
                    "color": "Accent",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Agent", "value": agent_name},
                        {"title": "Platform", "value": platform},
                        {"title": "Persona", "value": persona},
                        {"title": "Content ID", "value": content_id},
                        {"title": "Time", "value": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")},
                    ],
                },
                {"type": "TextBlock", "text": "Hook:", "weight": "Bolder", "spacing": "Medium"},
                {"type": "TextBlock", "text": hook, "wrap": True, "color": "Good"},
                {"type": "TextBlock", "text": "Full Content:", "weight": "Bolder", "spacing": "Medium"},
                {"type": "TextBlock", "text": content_text[:500], "wrap": True},
                {"type": "TextBlock", "text": f"CTA: {cta}", "weight": "Bolder", "color": "Accent"},
                {
                    "type": "TextBlock",
                    "text": "G2 Guardrail: No content publishes without human approval.",
                    "isSubtle": True,
                    "size": "Small",
                    "spacing": "Large",
                },
            ],
            "actions": [
                {"type": "Action.Submit", "title": "Approve", "data": {"action": "approve", "content_id": content_id}},
                {"type": "Action.Submit", "title": "Reject", "data": {"action": "reject", "content_id": content_id}},
                {"type": "Action.Submit", "title": "Request Edit", "data": {"action": "edit", "content_id": content_id}},
            ],
        }
        return await self._send_card(self.config.webhook_content_approval, card)

    # --- G3: Budget Gate ---

    async def request_budget_approval(
        self,
        agent_name: str,
        platform: str,
        amount: float,
        reason: str,
        current_daily_spend: float,
    ) -> bool:
        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "NOVA Budget Gate — Approval Required",
                    "weight": "Bolder",
                    "size": "Large",
                    "color": "Warning",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Agent", "value": agent_name},
                        {"title": "Platform", "value": platform},
                        {"title": "Requested Amount", "value": f"${amount:,.2f}"},
                        {"title": "Today's Spend", "value": f"${current_daily_spend:,.2f}"},
                        {"title": "Reason", "value": reason},
                    ],
                },
                {
                    "type": "TextBlock",
                    "text": "G3 Guardrail: Budget increase >$500/day needs human sign-off.",
                    "isSubtle": True,
                    "size": "Small",
                },
            ],
            "actions": [
                {"type": "Action.Submit", "title": "Approve Spend", "data": {"action": "approve_budget", "amount": amount}},
                {"type": "Action.Submit", "title": "Deny", "data": {"action": "deny_budget"}},
            ],
        }
        return await self._send_card(self.config.webhook_budget_gate, card)

    # --- G4: Scholarship Finalists ---

    async def present_scholarship_finalists(
        self,
        month: str,
        finalists: list[dict],
    ) -> bool:
        finalist_blocks = []
        for i, f in enumerate(finalists[:10], 1):
            finalist_blocks.append({
                "type": "ColumnSet",
                "columns": [
                    {"type": "Column", "width": "auto", "items": [
                        {"type": "TextBlock", "text": f"#{i}", "weight": "Bolder"},
                    ]},
                    {"type": "Column", "width": "stretch", "items": [
                        {"type": "TextBlock", "text": f.get("nurse_name", "Anonymous"), "weight": "Bolder"},
                        {"type": "TextBlock", "text": f"Shares: {f.get('shares', 0)} | Platform: {f.get('platform', 'N/A')}", "isSubtle": True, "size": "Small"},
                        {"type": "TextBlock", "text": f.get("story_excerpt", "")[:200], "wrap": True, "size": "Small"},
                    ]},
                ],
            })

        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": f"#WhyNursingMoment Scholarship Finalists — {month}",
                    "weight": "Bolder",
                    "size": "Large",
                    "color": "Good",
                },
                {
                    "type": "TextBlock",
                    "text": "G4 Guardrail: Humans pick the $10K winner. NOVA surfaces finalists only.",
                    "isSubtle": True,
                    "size": "Small",
                },
                *finalist_blocks,
            ],
        }
        return await self._send_card(self.config.webhook_scholarship, card)

    # --- Daily Report ---

    async def send_daily_report(self, report: dict[str, Any]) -> bool:
        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "NOVA Daily Intelligence Report",
                    "weight": "Bolder",
                    "size": "Large",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Reach Today", "value": str(report.get("reach", 0))},
                        {"title": "New Entries", "value": str(report.get("entries", 0))},
                        {"title": "Organic Entries", "value": str(report.get("organic_entries", 0))},
                        {"title": "Spend Today", "value": f"${report.get('spend', 0):,.2f}"},
                        {"title": "Leads Captured", "value": str(report.get("leads", 0))},
                        {"title": "Replies Sent", "value": str(report.get("replies", 0))},
                        {"title": "Top Story", "value": report.get("top_story", "None yet")},
                        {"title": "Brain Learnings", "value": str(report.get("brain_learnings", 0))},
                        {"title": "Anomalies", "value": str(report.get("anomalies", 0))},
                    ],
                },
            ],
        }
        return await self._send_card(self.config.webhook_daily_report, card)

    # --- Crisis Alert ---

    async def send_crisis_alert(
        self,
        nurse_id: str,
        platform: str,
        content: str,
        detected_keywords: list[str],
    ) -> bool:
        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "CRISIS ALERT — Human Takeover Required",
                    "weight": "Bolder",
                    "size": "Large",
                    "color": "Attention",
                },
                {
                    "type": "TextBlock",
                    "text": "A nurse's message contains crisis signals. All AI responses HALTED. Human community manager must take over immediately.",
                    "wrap": True,
                    "color": "Attention",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Nurse ID", "value": nurse_id},
                        {"title": "Platform", "value": platform},
                        {"title": "Detected Keywords", "value": ", ".join(detected_keywords)},
                    ],
                },
                {"type": "TextBlock", "text": "Content:", "weight": "Bolder"},
                {"type": "TextBlock", "text": content[:500], "wrap": True},
            ],
        }
        return await self._send_card(self.config.webhook_crisis_alert, card)

    # --- Kill Switch ---

    async def send_kill_switch_alert(self, reason: str, activated_by: str) -> bool:
        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "G0 KILL SWITCH ACTIVATED",
                    "weight": "Bolder",
                    "size": "Large",
                    "color": "Attention",
                },
                {
                    "type": "TextBlock",
                    "text": "All NOVA agent operations have been halted.",
                    "color": "Attention",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Reason", "value": reason},
                        {"title": "Activated By", "value": activated_by},
                        {"title": "Time", "value": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")},
                    ],
                },
            ],
        }
        return await self._send_card(self.config.webhook_kill_switch, card)

    async def close(self):
        await self._client.aclose()
