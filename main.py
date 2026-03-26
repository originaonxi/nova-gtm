"""
NOVA GTM Agent System — Main Entry Point
SimpleNursing #WhyNursingMoment Engine

Usage:
    python main.py pilot        # Run V1 Pilot demo
    python main.py v2           # Run V2 Single Persona
    python main.py v3           # Run V3 All Personas
    python main.py v4           # Run V4 Autonomous demo
    python main.py v4-live      # Run V4 in production mode (runs forever)
    python main.py dashboard    # Start the FastAPI dashboard
    python main.py kill REASON  # Activate kill switch
    python main.py resume       # Deactivate kill switch
"""
import sys
import asyncio
import uvicorn
from dotenv import load_dotenv


def main():
    load_dotenv()

    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    command = sys.argv[1].lower()

    if command == "pilot":
        from versions.v1_pilot import demo
        asyncio.run(demo())

    elif command == "pilot-full":
        from versions.v1_pilot import run_pilot
        asyncio.run(run_pilot())

    elif command == "v2":
        from versions.v2_single_persona import run_v2
        asyncio.run(run_v2())

    elif command == "v3":
        from versions.v3_all_personas import run_v3
        asyncio.run(run_v3())

    elif command == "v4":
        from versions.v4_autonomous import run_v4
        asyncio.run(run_v4())

    elif command == "v4-live":
        from versions.v4_autonomous import run_forever
        asyncio.run(run_forever())

    elif command == "dashboard":
        uvicorn.run(
            "nova.dashboard.api:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
        )

    elif command == "kill":
        reason = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "Manual kill switch"
        from nova.config import NovaConfig
        from nova.orchestrator.engine import NovaOrchestrator

        async def do_kill():
            config = NovaConfig()
            orch = NovaOrchestrator(config)
            await orch.kill(reason)
            print(f"Kill switch activated: {reason}")
            orch.close()

        asyncio.run(do_kill())

    elif command == "resume":
        from nova.config import NovaConfig
        from nova.orchestrator.engine import NovaOrchestrator

        async def do_resume():
            config = NovaConfig()
            orch = NovaOrchestrator(config)
            await orch.resume()
            print("Kill switch deactivated. NOVA resumed.")
            orch.close()

        asyncio.run(do_resume())

    else:
        print(f"Unknown command: {command}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
