"""
Story Amplifier — scores every #WhyNursingMoment entry on authenticity,
emotional resonance, shareability, and nursing relevance.
Top 3 weekly become hero content. Winning stories ARE SimpleNursing's brand voice.
Model: Opus 4.6 + GPT-4o | Active from: V2 Single Persona
"""
import json
import structlog
from typing import Any

import anthropic

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig

log = structlog.get_logger()


class StoryAmplifier(NovaAgent):
    name = "story_amplifier"
    family = "create"
    description = "Scores entries and selects hero stories for amplification"
    model = "claude-opus-4-6"
    version_required = "v2_single_persona"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)

    async def execute(self, **kwargs) -> dict[str, Any]:
        days = kwargs.get("days", 7)

        # Get recent entries from warehouse
        entries = await self.brain.warehouse.execute(
            """SELECT * FROM nova_movement_entries
               WHERE detected_at >= DATEADD(day, -%s, CURRENT_TIMESTAMP())
               ORDER BY detected_at DESC LIMIT 100""",
            (days,),
        )

        if not entries:
            return {"entries_scored": 0, "hero_stories": []}

        # Query brain for patterns on what historically gets shared
        share_patterns = await self.brain.semantic.query(
            "Content patterns that achieve highest share rate and save rate",
            top_k=5,
            filter_dict={"category": "agent_discovery"},
        )

        entries_text = "\n".join(
            f"- Entry {e.get('ENTRY_ID', 'N/A')}: Platform={e.get('PLATFORM', '')}, "
            f"URL={e.get('CONTENT_URL', '')}, Organic={e.get('IS_ORGANIC', True)}"
            for e in entries[:50]
        )

        pattern_context = json.dumps([p.get("content", "")[:200] for p in share_patterns])

        response = self.claude.messages.create(
            model=self.config.anthropic.orchestrator_model,
            max_tokens=3000,
            messages=[{
                "role": "user",
                "content": f"""Score these #WhyNursingMoment entries and select the top 3 hero stories.

SCORING RUBRIC (each 0-10):
1. AUTHENTICITY: Does this feel like a real nurse's genuine story?
2. EMOTIONAL RESONANCE: Does this make you feel something?
3. SHAREABILITY: Would a nurse share this with colleagues?
4. NURSING RELEVANCE: Is this specifically about the nursing experience?
5. VISUAL POTENTIAL: Could this be amplified as video/image content?

BRAIN PATTERNS (what historically gets shared):
{pattern_context}

ENTRIES:
{entries_text}

Output JSON:
{{
  "scored_entries": [
    {{
      "entry_id": "...",
      "authenticity": 8,
      "emotional_resonance": 9,
      "shareability": 7,
      "nursing_relevance": 10,
      "visual_potential": 8,
      "total_score": 42,
      "amplification_recommendation": "hero_story|boost_candidate|archive",
      "reasoning": "why this entry scores this way"
    }}
  ],
  "hero_stories": ["top 3 entry_ids"],
  "amplification_plan": "what to do with the top stories"
}}"""
            }],
        )

        try:
            result = json.loads(response.content[0].text)
        except json.JSONDecodeError:
            result = {"scored_entries": [], "hero_stories": [], "raw": response.content[0].text}

        hero_stories = result.get("hero_stories", [])

        # Discover patterns for cross-agent learning
        if result.get("scored_entries"):
            top_entry = max(result["scored_entries"], key=lambda x: x.get("total_score", 0))
            await self.discover(
                discovery_type="high_scoring_content_pattern",
                discovery=f"Top scoring entry pattern: {top_entry.get('reasoning', '')}",
                evidence=top_entry,
            )

        await self.remember(
            event_type="entries_scored",
            content=f"Scored {len(entries)} entries, selected {len(hero_stories)} hero stories",
        )

        return {
            "entries_scored": len(entries),
            "hero_stories": hero_stories,
            "scored_entries": result.get("scored_entries", [])[:5],
        }
