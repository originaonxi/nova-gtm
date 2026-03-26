"""
NOVA Dashboard API — FastAPI backend for the human command center.
Real-time brain state, agent activity, metrics, kill switch control.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

from nova.config import NovaConfig
from nova.orchestrator.engine import NovaOrchestrator

load_dotenv()

app = FastAPI(title="NOVA GTM Dashboard", version="1.0.0")

# Global orchestrator instance
config = NovaConfig()
orchestrator = NovaOrchestrator(config)


class KillRequest(BaseModel):
    reason: str


class AgentRunRequest(BaseModel):
    agent_name: str
    kwargs: dict = {}


# --- Dashboard Endpoints ---

@app.get("/")
async def root():
    return {
        "system": "NOVA GTM Agent System",
        "version": config.version,
        "status": "alive" if await orchestrator.brain.is_alive() else "killed",
        "movement": "#WhyNursingMoment",
    }


@app.get("/dashboard")
async def dashboard():
    """Real-time dashboard — metrics, agent states, budget."""
    return await orchestrator.brain.get_today_dashboard()


@app.get("/agents")
async def list_agents():
    """List all agents and their current status."""
    active = orchestrator.get_active_agents()
    all_agents = {}
    for name, agent in orchestrator.agents.items():
        state = await orchestrator.brain.working.get_agent_state(name)
        all_agents[name] = {
            "family": agent.family,
            "model": agent.model,
            "active": name in active,
            "version_required": agent.version_required,
            "state": state,
        }
    return all_agents


@app.post("/agents/run")
async def run_agent(req: AgentRunRequest):
    """Run a specific agent on demand."""
    result = await orchestrator.run_agent(req.agent_name, **req.kwargs)
    return result


@app.get("/brain/status")
async def brain_status():
    """Brain subsystem health check."""
    return await orchestrator.brain.preflight()


@app.get("/gates/pilot")
async def pilot_gates():
    """Check pilot go/no-go gates."""
    return await orchestrator.check_pilot_gates()


@app.get("/gates/scale/{phase}")
async def scale_gates(phase: int):
    """Check scale gates for a specific phase."""
    return await orchestrator.check_scale_gates(phase)


# --- Cycle Endpoints ---

@app.post("/cycle/morning")
async def morning_cycle(persona: str = "nclex_prepper"):
    """Trigger the morning cycle (6AM-7:30AM)."""
    return await orchestrator.morning_cycle(persona=persona)


@app.post("/cycle/nightly")
async def nightly_cycle():
    """Trigger the nightly synthesis (11PM)."""
    return await orchestrator.nightly_cycle()


@app.post("/cycle/full-day")
async def full_day(persona: str = "nclex_prepper"):
    """Run the complete daily cycle."""
    return await orchestrator.run_full_day(persona=persona)


# --- Kill Switch ---

@app.post("/kill")
async def kill_switch(req: KillRequest):
    """G0: Activate kill switch — halt ALL agent operations."""
    await orchestrator.kill(req.reason)
    return {"status": "killed", "reason": req.reason}


@app.post("/resume")
async def resume():
    """Deactivate kill switch and resume operations."""
    await orchestrator.resume()
    return {"status": "resumed"}


@app.on_event("shutdown")
async def shutdown():
    orchestrator.close()
