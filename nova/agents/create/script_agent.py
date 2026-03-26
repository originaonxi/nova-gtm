"""
Script Agent — writes UGC-style scripts in authentic nurse voice.
30s, 60s, 3-min formats. ElevenLabs demos audio.
Model: GPT-4o | Active from: V2 Single Persona
"""
import json
import structlog
from typing import Any

from openai import OpenAI

from nova.agents.base import NovaAgent
from nova.brain.brain import NovaBrain
from nova.config import NovaConfig

log = structlog.get_logger()


class ScriptAgent(NovaAgent):
    name = "script_agent"
    family = "create"
    description = "Writes UGC scripts in nurse voice from approved briefs"
    model = "gpt-4o"
    version_required = "v2_single_persona"

    def __init__(self, brain: NovaBrain, config: NovaConfig):
        super().__init__(brain, config)
        self.openai = OpenAI(api_key=config.openai.api_key)

    async def execute(self, **kwargs) -> dict[str, Any]:
        brief = kwargs.get("brief", {})
        duration = kwargs.get("duration", "60s")
        persona = kwargs.get("persona", "nclex_prepper")

        response = self.openai.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "system",
                "content": f"""You are a script writer for SimpleNursing's #WhyNursingMoment.
Write scripts that sound like a REAL nurse talking to camera. Not corporate. Not polished.
Authentic, emotional, relatable. The kind of video that makes another nurse stop scrolling.
Target persona: {persona.replace('_', ' ')}. Duration: {duration}.""",
            }, {
                "role": "user",
                "content": f"""Write a {duration} UGC-style video script based on this brief:
Hook: {brief.get('hook', 'Share your nursing moment')}
Body: {brief.get('body', '')}
CTA: {brief.get('cta', 'Share your #WhyNursingMoment')}

Output JSON:
{{
  "script": {{
    "hook_line": "opening 3 seconds — must stop the scroll",
    "body_lines": ["line by line script with stage directions"],
    "cta_line": "closing call to action",
    "duration_estimate": "{duration}",
    "tone_notes": "how to deliver this",
    "visual_notes": "what the viewer should see"
  }}
}}""",
            }],
            max_tokens=1500,
        )

        try:
            result = json.loads(response.choices[0].message.content)
        except json.JSONDecodeError:
            result = {"script": {"raw": response.choices[0].message.content}}

        await self.remember(
            event_type="script_generated",
            content=f"Generated {duration} script for {persona}",
            metadata={"persona": persona, "duration": duration},
        )

        return {"script": result.get("script", {}), "persona": persona, "duration": duration}
