"""
Reply Agent — responds to every comment/DM within 60 minutes.
Haiku handles volume at scale (<$0.001/reply). GPT-4o escalates emotional threads.
Mental health signals → human community manager within 5 minutes.
Model: Haiku 4.5 + GPT-4o | Active from: V1 Pilot
"""
import structlog
from typing import Any

import anthropic
from openai import OpenAI

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig
from nova.integrations.sprinklr import SprinklrClient
from nova.integrations.teams import TeamsGateway

log = structlog.get_logger()


class ReplyAgent(NovaAgent):
    name = "reply_agent"
    family = "create"
    description = "Replies to all nurse engagement within 60 min SLA, escalates crisis to humans"
    model = "claude-haiku-4-5-20251001"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)
        self.openai = OpenAI(api_key=config.openai.api_key)
        self.sprinklr = SprinklrClient(config.sprinklr)
        self.teams = TeamsGateway(config.teams)
        self.crisis_keywords = config.crisis_keywords

    def _is_crisis(self, text: str) -> list[str]:
        """Check for mental health crisis signals. Returns matched keywords."""
        text_lower = text.lower()
        matched = [kw for kw in self.crisis_keywords if kw in text_lower]
        return matched

    def _needs_escalation(self, text: str) -> bool:
        """Check if content needs GPT-4o emotional intelligence escalation."""
        emotional_signals = [
            "burnout", "exhausted", "can't do this", "quit nursing", "hate this job",
            "crying", "overwhelmed", "failed", "scared", "alone", "no one understands",
            "lost a patient", "death", "grief", "panic attack",
        ]
        text_lower = text.lower()
        return any(signal in text_lower for signal in emotional_signals)

    async def _generate_reply_haiku(self, message: str, nurse_name: str, platform: str) -> str:
        """Standard reply via Haiku — fast, cheap, positive."""
        # Check brain for past interactions with this nurse
        past = await self.brain.episodic.recall(f"interactions with {nurse_name}", limit=3)
        context = ""
        if past:
            context = f"\nPast interactions: {[p.get('memory', '')[:100] for p in past]}"

        response = self.claude.messages.create(
            model=self.config.anthropic.scale_model,
            max_tokens=300,
            messages=[{
                "role": "user",
                "content": f"""You are the SimpleNursing community voice for #WhyNursingMoment.
Reply to this nurse's message. Be warm, authentic, and positive.
Never sound corporate. Sound like a nurse who gets it.
Keep it under 100 words. Include encouragement.
If they shared a story, acknowledge it specifically.
{context}

Nurse: {nurse_name}
Platform: {platform}
Message: {message}

Reply:"""
            }],
        )
        return response.content[0].text.strip()

    async def _generate_reply_emotional(self, message: str, nurse_name: str, platform: str) -> str:
        """Emotional escalation via GPT-4o — deeper empathy, longer response."""
        response = self.openai.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "system",
                "content": "You are a compassionate nurse who works with SimpleNursing's "
                           "#WhyNursingMoment community. This nurse is expressing strong emotions. "
                           "Respond with genuine empathy. Acknowledge their feelings specifically. "
                           "If they're struggling, remind them they're not alone and the nursing "
                           "community sees them. Never minimize. Never give unsolicited advice. "
                           "Keep it under 150 words.",
            }, {
                "role": "user",
                "content": f"Nurse {nurse_name} on {platform} said: {message}",
            }],
            max_tokens=300,
        )
        return response.choices[0].message.content.strip()

    async def execute(self, **kwargs) -> dict[str, Any]:
        since_hours = kwargs.get("since_hours", 1)

        # Get all mentions needing reply
        mentions = await self.sprinklr.search_mentions(
            query=f"{self.config.movement_hashtag} OR {self.config.brand_handle}",
            since_hours=since_hours,
        )

        replies_sent = 0
        escalations = 0
        crisis_alerts = 0

        for mention in mentions:
            text = mention.get("text", "")
            nurse_id = mention.get("author", {}).get("id", "")
            nurse_name = mention.get("author", {}).get("screenName", "Nurse")
            platform = mention.get("channel", "unknown")
            message_id = mention.get("id", "")

            # Check contact cooldown
            if not await self.brain.can_contact_nurse(nurse_id):
                continue

            # CRISIS CHECK — immediate human handoff
            crisis_kws = self._is_crisis(text)
            if crisis_kws:
                crisis_alerts += 1
                await self.teams.send_crisis_alert(
                    nurse_id=nurse_id,
                    platform=platform,
                    content=text,
                    detected_keywords=crisis_kws,
                )
                await self.remember(
                    event_type="crisis_detected",
                    content=f"Crisis signal from {nurse_name} on {platform}: {crisis_kws}",
                    metadata={"nurse_id": nurse_id, "keywords": crisis_kws},
                )
                continue  # Do NOT send AI reply

            # EMOTIONAL ESCALATION — use GPT-4o
            if self._needs_escalation(text):
                reply = await self._generate_reply_emotional(text, nurse_name, platform)
                escalations += 1
            else:
                # STANDARD — use Haiku (fast, cheap)
                reply = await self._generate_reply_haiku(text, nurse_name, platform)

            # Send reply via Sprinklr
            await self.sprinklr.reply_to_message(message_id, reply, platform)

            # Mark nurse as contacted (4h cooldown)
            await self.brain.mark_nurse_contacted(nurse_id, self.name)

            # Track in brain
            await self.remember(
                event_type="reply_sent",
                content=f"Replied to {nurse_name} on {platform}",
                metadata={
                    "nurse_id": nurse_id,
                    "platform": platform,
                    "escalated": self._needs_escalation(text),
                },
            )

            # Check if reply language performs well — cross-agent learning
            # (This is measured later when engagement data comes back)

            replies_sent += 1
            await self.brain.working.increment_metric("replies_sent")

        return {
            "mentions_processed": len(mentions),
            "replies_sent": replies_sent,
            "emotional_escalations": escalations,
            "crisis_alerts": crisis_alerts,
        }
