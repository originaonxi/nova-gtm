"""
Brief Writer — 3 content angles daily from yesterday's nurse conversations.
Hook, format, platform-specific CTA, post time, A/B variants.
Draws from 365-day memory of what worked.
Model: Claude Opus 4.6 | Active from: V1 Pilot
"""
import json
import structlog
from typing import Any

import anthropic

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig

log = structlog.get_logger()


class BriefWriter(NovaAgent):
    name = "brief_writer"
    family = "create"
    description = "Generates daily content briefs informed by brain memory"
    model = "claude-opus-4-6"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)

    async def execute(self, **kwargs) -> dict[str, Any]:
        persona = kwargs.get("persona", "nclex_prepper")
        platform = kwargs.get("platform", "tiktok")
        num_briefs = kwargs.get("num_briefs", 3)

        # Query the brain for intelligence
        # 1. Best-performing hooks from semantic memory
        best_hooks = await self.brain.semantic.find_best_hooks(
            persona=persona,
            platform=platform,
            days=30,
            top_k=5,
        )

        # 2. Today's trends from episodic memory
        trend_recall = await self.brain.episodic.recall(
            query=f"Nursing trends today for {persona}",
            limit=5,
        )

        # 3. Agent discoveries (cross-agent learning)
        discoveries = await self.brain.semantic.query(
            query=f"Agent discoveries about {persona} content engagement",
            top_k=5,
            filter_dict={"category": "agent_discovery"},
        )

        # 4. Competitor gaps
        competitor_intel = await self.brain.semantic.query(
            query="Competitor content gaps and opportunities",
            top_k=3,
            filter_dict={"category": "competitor_analysis"},
        )

        # Build context for Claude
        brain_context = f"""BRAIN INTELLIGENCE (from shared memory):

BEST-PERFORMING HOOKS (last 30 days on {platform} for {persona}):
{json.dumps([h.get('content', '')[:200] for h in best_hooks], indent=2)}

TODAY'S NURSING TRENDS:
{json.dumps([t.get('memory', '')[:200] for t in trend_recall], indent=2)}

CROSS-AGENT DISCOVERIES:
{json.dumps([d.get('content', '')[:200] for d in discoveries], indent=2)}

COMPETITOR GAPS:
{json.dumps([c.get('content', '')[:200] for c in competitor_intel], indent=2)}"""

        response = self.claude.messages.create(
            model=self.config.anthropic.orchestrator_model,
            max_tokens=4000,
            messages=[{
                "role": "user",
                "content": f"""You are the NOVA Brief Writer for SimpleNursing.com's #WhyNursingMoment movement.

Generate exactly {num_briefs} content briefs for {platform}, targeting the {persona.replace('_', ' ')} persona.

{brain_context}

RULES:
- Every brief must be POSITIVE nursing content (71.4% of nurse posts are negative — we own the positive space)
- Algorithm-first: will this get saved? Will this get shared? If not, rewrite.
- The concierge offer ($10K scholarship + lifetime access + 24/7 live e-tutors) is the conversion hook
- Use brain intelligence to inform hooks — don't guess, use what the data says works
- Include specific #WhyNursingMoment hashtag and @SimpleNursing tag

For each brief, output this exact JSON structure:
{{
  "briefs": [
    {{
      "brief_id": "unique_id",
      "hook": "the opening line — this is the single most important element",
      "body": "full content text (platform-appropriate length)",
      "cta": "specific call-to-action",
      "hashtags": ["list", "of", "hashtags"],
      "platform": "{platform}",
      "persona": "{persona}",
      "format": "video|carousel|static|story|reel",
      "optimal_post_time": "HH:MM EST with reasoning",
      "hook_type": "pain|question|stat|social_proof|emotional|story",
      "emotional_appeal": "hope|pride|community|relief|determination",
      "ab_variant": "alternative hook for A/B testing",
      "evidence": "which brain intelligence informed this brief"
    }}
  ]
}}

Only output valid JSON. No markdown."""
            }],
        )

        briefs_text = response.content[0].text
        try:
            briefs_data = json.loads(briefs_text)
        except json.JSONDecodeError:
            briefs_data = {"briefs": [], "raw": briefs_text}

        briefs = briefs_data.get("briefs", [])

        # Store each brief in warehouse for approval tracking
        for brief in briefs:
            await self.brain.warehouse.store_content(
                content_id=brief.get("brief_id", f"brief_{hash(brief.get('hook', ''))}"),
                content_text=brief.get("body", ""),
                platform=platform,
                persona=persona,
                content_type=brief.get("format", "video"),
                created_by=self.name,
                status="pending_approval",
            )

        # Send to Teams for human approval
        await self.brain.events.emit_agent_action(self.name, "briefs_ready", {
            "persona": persona,
            "platform": platform,
            "num_briefs": len(briefs),
            "briefs": briefs,
        })

        await self.remember(
            event_type="briefs_generated",
            content=f"Generated {len(briefs)} briefs for {persona} on {platform}. "
                    f"Brain inputs: {len(best_hooks)} hooks, {len(trend_recall)} trends, "
                    f"{len(discoveries)} discoveries",
            metadata={"persona": persona, "platform": platform},
        )

        return {
            "briefs_generated": len(briefs),
            "persona": persona,
            "platform": platform,
            "brain_inputs_used": {
                "hooks": len(best_hooks),
                "trends": len(trend_recall),
                "discoveries": len(discoveries),
                "competitor_intel": len(competitor_intel),
            },
            "briefs": briefs,
        }
