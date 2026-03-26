"""
Memory Agent — nightly synthesis. Reads all day's outcome data.
Updates vector store, revises persona models, writes tomorrow's intelligence brief.
By 6AM next day, every agent wakes up smarter than yesterday.
Model: Opus 4.6 + Pinecone | Active from: V1 Pilot
"""
import json
import structlog
from typing import Any

import anthropic

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig

log = structlog.get_logger()


class MemoryAgent(NovaAgent):
    name = "memory_agent"
    family = "learn"
    description = "Nightly synthesis — makes every agent smarter by morning"
    model = "claude-opus-4-6"
    version_required = "v1_pilot"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.claude = anthropic.Anthropic(api_key=config.anthropic.api_key)

    async def execute(self, **kwargs) -> dict[str, Any]:
        """Run the nightly learning loop."""

        # Step 1: Gather all day's data from the brain
        today_metrics = await self.brain.working.get_today_metrics()
        daily_events = await self.brain.episodic.get_daily_summary()
        agent_states = await self.brain.working.get_all_agent_states()

        # Step 2: Use Claude to synthesize learnings
        response = self.claude.messages.create(
            model=self.config.anthropic.orchestrator_model,
            max_tokens=4000,
            messages=[{
                "role": "user",
                "content": f"""You are the NOVA Memory Agent. It's 11PM. Synthesize today's data
into actionable learnings for tomorrow.

TODAY'S METRICS:
{json.dumps(today_metrics, indent=2)}

TODAY'S EVENTS (episodic):
{json.dumps([e.get('memory', '')[:200] for e in daily_events[:30]], indent=2)}

AGENT STATES:
{json.dumps({k: str(v)[:200] for k, v in agent_states.items()}, indent=2)}

Produce a JSON synthesis with:
1. "content_learnings": What content performed best? What hooks worked? What flopped?
2. "persona_insights": New patterns about nurse personas
3. "cross_agent_discoveries": What one agent learned that others should know
4. "tomorrow_recommendations": 3 specific things to do differently tomorrow
5. "anomalies": Anything unexpected that needs human attention
6. "brain_updates": Specific patterns to store in semantic memory"""
            }],
        )

        synthesis_text = response.content[0].text
        try:
            synthesis = json.loads(synthesis_text)
        except json.JSONDecodeError:
            synthesis = {"raw": synthesis_text}

        # Step 3: Store learnings in semantic memory
        for learning_type in ["content_learnings", "persona_insights", "cross_agent_discoveries"]:
            content = synthesis.get(learning_type)
            if content:
                await self.brain.semantic.store(
                    content=f"Nightly learning ({learning_type}): {json.dumps(content)[:1500]}",
                    category="nightly_learning",
                    metadata={"learning_type": learning_type},
                )

        # Step 4: Store brain updates as patterns
        for update in synthesis.get("brain_updates", []):
            if isinstance(update, str):
                await self.brain.semantic.store(
                    content=update,
                    category="behavioral_pattern",
                )

        # Step 5: Propagate cross-agent discoveries
        for discovery in synthesis.get("cross_agent_discoveries", []):
            if isinstance(discovery, str):
                await self.brain.propagate_discovery(
                    discovering_agent=self.name,
                    discovery_type="nightly_synthesis",
                    discovery=discovery,
                    evidence={"source": "nightly_synthesis"},
                )

        learnings_count = sum(
            len(synthesis.get(k, [])) if isinstance(synthesis.get(k), list) else (1 if synthesis.get(k) else 0)
            for k in ["content_learnings", "persona_insights", "cross_agent_discoveries", "brain_updates"]
        )

        await self.remember(
            event_type="nightly_synthesis",
            content=f"Nightly synthesis complete: {learnings_count} learnings stored, "
                    f"{len(synthesis.get('tomorrow_recommendations', []))} recommendations",
        )

        return {
            "learnings_stored": learnings_count,
            "recommendations": synthesis.get("tomorrow_recommendations", []),
            "anomalies": synthesis.get("anomalies", []),
        }
