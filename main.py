"""
Covemind — Main Entry Point
Production CLI for the Covemind AI Operating System.

Usage:
    python main.py                  # Interactive text mode (default)
    python main.py --voice          # Voice interaction mode
    python main.py --task "..."     # Execute a single autonomous task
    python main.py --api            # Start the FastAPI backend server
    python main.py --status         # Print system status and exit
"""

import os
import sys
import subprocess
from pathlib import Path

# Auto-switch to workspace virtual environment if launched with system Python
_workspace_dir = Path(__file__).parent.resolve()
_venv_python = _workspace_dir / "venv" / "Scripts" / "python.exe"
if _venv_python.exists() and sys.executable.lower() != str(_venv_python).lower():
    sys.exit(subprocess.call([str(_venv_python)] + sys.argv))

import argparse
import signal
from datetime import datetime

# ─── Environment ──────────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv()

# ─── Core Modules ─────────────────────────────────────────────────────────────
from core.logger   import log
from core.config   import get_api_key, get_model_name
from core.brain    import JarvisBrain
from core.memory   import JarvisMemory
from core.voice    import VoiceInterface
from core.security import owner_auth, guard
from core.daemon   import ProactiveDaemon


def _dashboard_url() -> str:
    """Browser UI address carrying this launch's local sign-in token in the fragment (never sent over HTTP)."""
    from api.auth import ensure_local_token
    from core.config import get_api_port
    return f"http://localhost:{get_api_port()}/#local={ensure_local_token()}"


# ─── Banner ───────────────────────────────────────────────────────────────────
BANNER = r"""
     ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
     ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
     ██║███████║██████╔╝██║   ██║██║███████╗
██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
 ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
  Just A Rather Very Intelligent System  v2.0
"""


# ─── Graceful Shutdown ────────────────────────────────────────────────────────
_SHUTDOWN = False

def _signal_handler(sig, frame):
    global _SHUTDOWN
    _SHUTDOWN = True
    print("\n\n[Covemind] Emergency Dead-Man's Switch activated! Halting all digital hands and closing systems gracefully...")
    try:
        from tools.automation_tools import trigger_emergency_stop
        trigger_emergency_stop()
    except Exception:
        pass

signal.signal(signal.SIGINT,  _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


# ─── System Bootstrap ─────────────────────────────────────────────────────────

def bootstrap() -> tuple[JarvisBrain, JarvisMemory, VoiceInterface]:
    """
    Initialize all Covemind subsystems in order and return them.
    """
    print(BANNER)
    print("=" * 55)
    print(f"  Initializing Systems — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 55)

    # 1. Validate API key
    api_key = get_api_key()
    if not api_key:
        print("\n[ERROR] GEMINI_API_KEY is not set.")
        print("  Please edit your .env file and add:")
        print("  GEMINI_API_KEY=your_key_here\n")
        sys.exit(1)

    # 2. Memory
    print("[1/4] Memory System...", end=" ", flush=True)
    memory = JarvisMemory()
    print("ONLINE ✅")

    # 3. Brain
    print(f"[2/4] AI Brain ({get_model_name()})...", end=" ", flush=True)
    brain = JarvisBrain(api_key=api_key, memory=memory)
    print("ONLINE ✅")

    # 4. Voice
    print("[3/3] Voice Interface...", end=" ", flush=True)
    voice = VoiceInterface()
    print("ONLINE ✅")

    mem_stats = memory.stats()
    print("=" * 55)
    print(f"  All systems operational.")
    print(f"  Memory: {mem_stats['long_term_memories']} stored memories")
    print(f"  Type 'exit', 'quit', or press Ctrl+C to shutdown")
    print("=" * 55)
    log.info("Covemind bootstrap complete.")
    return brain, memory, voice


# ─── Interaction Modes ────────────────────────────────────────────────────────

def init_project_brain() -> None:
    """Initialize a Project Brain compliant memory structure in the current directory."""
    import os
    from pathlib import Path
    
    brain_dir = Path(os.getcwd()) / "brain"
    brain_dir.mkdir(parents=True, exist_ok=True)
    
    files = {
        "master-memory.md": "# Project Brain — Master Memory\n\n- Key Architecture:\n- Decisions:\n- Patterns:\n- Known Issues:\n- Roadmap Snapshot:\n",
        "memory.md": "# Project Brain — Central Memory\n\n- Project Summary:\n- Key Features:\n- Current State:\n- Active Work:\n",
        "architecture.md": "# Project Brain — Architecture Reference\n\n- Frontend:\n- Backend:\n- Database:\n- Services:\n- Integrations:\n",
        "patterns.md": "# Project Brain — Patterns\n\n- Coding & design patterns used in the codebase:\n",
        "decisions.md": "# Project Brain — Decisions Log\n\n- Architectural decisions and rationales:\n",
        "mistakes.md": "# Project Brain — Mistakes Log\n\n- Pitfalls to avoid and previous bug fixes:\n",
        "roadmap.md": "# Project Brain — Roadmap\n\n- Future milestones and phases:\n",
        "glossary.md": "# Project Brain — Glossary\n\n- Terms and definitions:\n",
        "dependency-graph.md": "# Project Brain — Dependency Graph\n\n- Module and file relationship mappings:\n",
        "feature-map.md": "# Project Brain — Feature Map\n\n- Mapping features to files and code coordinates:\n"
    }
    
    created = []
    skipped = []
    
    for filename, content in files.items():
        filepath = brain_dir / filename
        if not filepath.exists():
            filepath.write_text(content, encoding="utf-8")
            created.append(filename)
        else:
            skipped.append(filename)
            
    agents_file = Path(os.getcwd()) / "AGENTS.md"
    if not agents_file.exists():
        agents_file.write_text("# Agent Architecture\n\n- Roles and responsibilities of specialized agents:\n", encoding="utf-8")
        created.append("AGENTS.md")
    else:
        skipped.append("AGENTS.md")
        
    print(f"\n[Project Brain] Scaffold complete in {brain_dir.parent.resolve()}")
    if created:
        print(f"  Created: {', '.join(created)}")
    if skipped:
        print(f"  Skipped (already exists): {', '.join(skipped)}")


def run_text_mode(brain: JarvisBrain, voice: VoiceInterface) -> None:
    """Interactive text-based CLI loop."""
    print("\n[MODE] Text Interaction — Type your command below.\n")

    while not _SHUTDOWN:
        try:
            user_input = input("YOU  ▶  ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input:
            continue

        # Built-in commands
        cmd = user_input.lower()
        if cmd in ("exit", "quit", "shutdown", "goodbye"):
            voice.speak("Shutting down all systems. Goodbye, sir.")
            break
        elif cmd in ("status", "sys status"):
            _print_status(brain)
            continue
        elif cmd.startswith("task:"):
            task_desc = user_input[5:].strip()
            print(f"\n[Covemind] Starting autonomous task execution: {task_desc}")
            result = brain.execute_task(task_desc)
            print(result)
            continue
        elif cmd in ("reset", "reset chat"):
            print(brain.reset_chat())
            continue
        elif cmd in ("memory stats", "memory"):
            if brain._memory:
                print(f"\nMemory Stats: {brain._memory.stats()}")
            else:
                print("Memory system not attached.")
            continue
        elif cmd == "brain init":
            init_project_brain()
            continue
        elif cmd == "brain update":
            print("\n[Covemind] Running Project Brain auto-update cycle...")
            from core.agents.base_agent import create_system_message
            msg = create_system_message(sender="cli", recipient="memory", content="", metadata={"action": "update_project_brain"})
            res = brain._memory_agent.process(msg)
            print(f"\n[Covemind] Update result: {res.content}")
            continue

        # Normal AI response
        response = brain.process_input(user_input)
        voice.speak(response)


def run_voice_mode(brain: JarvisBrain, voice: VoiceInterface) -> None:
    """Continuous voice interaction loop."""
    print("\n[MODE] Voice Interaction — Speak to Covemind.\n")
    voice.speak("Voice systems online. I am listening, sir.")

    while not _SHUTDOWN:
        try:
            user_input = voice.listen(wait_for_wake_word=True)
        except KeyboardInterrupt:
            break

        if not user_input:
            continue

        user_input_lower = user_input.lower().strip()

        # Voice exit commands
        if any(kw in user_input_lower for kw in ("shut down", "shutdown", "goodbye", "exit")):
            voice.speak("Shutting down systems. Goodbye, sir.")
            break

        # Task mode trigger
        if user_input_lower.startswith("execute task"):
            task_desc = user_input[12:].strip()
            voice.speak(f"Understood. Executing task: {task_desc}")
            result = brain.execute_task(task_desc)
            # Speak a short summary
            voice.speak("Task execution complete. See console for full report.")
            print(result)
            continue

        print(f"\nYOU (Voice): {user_input}")
        response = brain.process_input(user_input)
        voice.speak(response)


def run_unified_mode(brain: JarvisBrain, memory: JarvisMemory, voice: VoiceInterface) -> None:
    """
    Unified All-in-One Mode:
    - Starts the Web Dashboard & API server in background and opens the browser.
    - Runs the Voice Listener (Microphone) in background with Wake Word & PTT support.
    - Runs the Terminal CLI in foreground so you can also type commands anytime.
    """
    import threading
    import webbrowser
    import time

    print("\n" + "=" * 60)
    print("  🚀 Covemind UNIFIED OPERATING SYSTEM ACTIVE")
    print("  - Web Dashboard:  http://localhost:7799 (Opening in browser...)")
    print("  - Voice Engine:   Microphone active (Speak or press F9)")
    print("  - Terminal CLI:   Type commands below anytime")
    print("=" * 60 + "\n")

    # 1. Start Web Dashboard API in background
    def start_api():
        try:
            from api.server import app, set_server_brain
            set_server_brain(brain, memory)
            import uvicorn
            from core.config import get_api_host, get_api_port
            uvicorn.run(app, host=get_api_host(), port=get_api_port(), log_level="warning")
        except Exception as e:
            log.warning(f"Could not start Web Dashboard API: {e}")

    api_thread = threading.Thread(target=start_api, daemon=True)
    api_thread.start()

    # 2. Auto-launch browser to Dashboard
    def open_browser():
        time.sleep(2.0)
        try:
            webbrowser.open(_dashboard_url())
        except Exception:
            pass
    threading.Thread(target=open_browser, daemon=True).start()

    # 3. Voice listener background worker
    def voice_loop():
        time.sleep(1.0)
        try:
            voice.speak("Covemind unified operating system online. I am listening, sir.")
        except Exception:
            pass
        while not _SHUTDOWN:
            try:
                spoken = voice.listen(wait_for_wake_word=True)
                if spoken and not _SHUTDOWN:
                    print(f"\n[🎙️ VOICE] YOU: {spoken}")
                    spoken_lower = spoken.lower().strip()
                    if any(kw in spoken_lower for kw in ("shut down", "shutdown", "goodbye", "exit")):
                        voice.speak("Shutting down systems. Goodbye, sir.")
                        break
                    elif spoken_lower.startswith("execute task"):
                        task_desc = spoken[12:].strip()
                        voice.speak(f"Understood. Executing task: {task_desc}")
                        res = brain.execute_task(task_desc)
                        voice.speak("Task execution complete.")
                        print(res)
                    else:
                        resp = brain.process_input(spoken)
                        print(f"\nCovemind: {resp}\nYOU  ▶  ", end="", flush=True)
                        voice.speak(resp)
            except Exception as e:
                log.debug(f"Voice loop error: {e}")
                time.sleep(1.0)

    voice_thread = threading.Thread(target=voice_loop, daemon=True)
    voice_thread.start()

    # 4. Foreground Terminal CLI
    run_text_mode(brain, voice)


def run_single_task(brain: JarvisBrain, task: str) -> None:
    """Execute one autonomous task and exit."""
    print(f"\n[Covemind] Autonomous Task Mode: {task}\n")
    result = brain.execute_task(task)
    print(result)


def run_api_server(open_browser_tab: bool = True) -> None:
    """Start the FastAPI backend server."""
    try:
        import uvicorn
        import threading
        import webbrowser
        
        print("\n[Covemind] Starting API Server on http://localhost:7799\n")
        
        # Auto-open the UI in the default browser after a short delay to let server start
        def open_browser():
            print("\n[Covemind] Launching Dashboard UI in your default browser...")
            webbrowser.open(_dashboard_url())
            
        if open_browser_tab:
            threading.Timer(1.5, open_browser).start()
        
        from core.config import get_api_host, get_api_port
        uvicorn.run(
            "api.server:app",
            host=get_api_host(),
            port=get_api_port(),
            reload=False,
            log_level="info",
        )
    except ImportError:
        print("[ERROR] uvicorn is not installed. Run: pip install uvicorn")
        sys.exit(1)


def _print_status(brain: JarvisBrain) -> None:
    """Print system status summary."""
    status = brain.status()
    print("\n── Covemind System Status ──────────────────────")
    for k, v in status.items():
        print(f"  {k:<20}: {v}")
    print("─────────────────────────────────────────────\n")


# ─── CLI Entry Point ─────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Covemind — Personal AI Operating System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--voice",  action="store_true", help="Run in voice interaction mode")
    parser.add_argument("--text",   action="store_true", help="Run in text interaction mode (default)")
    parser.add_argument("--task",   type=str,            help="Execute a single autonomous task")
    parser.add_argument("--api",    action="store_true", help="Start the FastAPI backend server")
    parser.add_argument("--no-browser", action="store_true", help="With --api: do not open a browser tab")
    parser.add_argument("--status", action="store_true", help="Print system status and exit")
    parser.add_argument("--offline", action="store_true", help="Run in local offline mode (requires Ollama)")
    parser.add_argument("--brain-init", action="store_true", help="Initialize the Project Brain documentation templates")
    parser.add_argument("--brain-update", action="store_true", help="Analyze memory logs and update Project Brain files")
    args = parser.parse_args()

    if args.offline:
        os.environ["JARVIS_OFFLINE"] = "1"

    # Project Brain Init (does not require full system bootstrap)
    if args.brain_init:
        init_project_brain()
        return

    # API server doesn't need full bootstrap
    if args.api:
        if args.voice:
            os.environ["JARVIS_VOICE_MODE"] = "1"
        run_api_server(open_browser_tab=not args.no_browser)
        return

    # Bootstrap all systems
    try:
        brain, memory, voice = bootstrap()
    except Exception as e:
        print(f"\n[FATAL] Covemind failed to start: {e}")
        log.critical(f"Bootstrap failed: {e}")
        sys.exit(1)

    # Project Brain Update
    if args.brain_update:
        print("\n[Covemind] Running Project Brain auto-update cycle...")
        from core.agents.base_agent import create_system_message
        msg = create_system_message(sender="cli", recipient="memory", content="", metadata={"action": "update_project_brain"})
        res = brain._memory_agent.process(msg)
        print(f"\n[Covemind] Update result: {res.content}")
        return

    # Status-only mode
    if args.status:
        _print_status(brain)
        return

    # Single task mode
    if args.task:
        run_single_task(brain, args.task)
        return

    # Initialize background proactive daemon
    def proactive_notifier(msg: str):
        print(f"\n[Covemind Proactive Alert] 🔔 {msg}\n")
        try:
            voice.speak(msg)
        except Exception:
            pass

    daemon = ProactiveDaemon(notify_fn=proactive_notifier)
    from core.daemon_instance import set_daemon
    set_daemon(daemon)
    daemon.start()

    # Interactive modes
    try:
        if args.text:
            run_text_mode(brain, voice)
        elif args.voice:
            run_voice_mode(brain, voice)
        else:
            # Default: Unified Mode (Dashboard + Voice + Terminal)
            run_unified_mode(brain, memory, voice)
    finally:
        daemon.stop()

    print("\n[Covemind] Systems offline. Goodbye.")
    log.info("Covemind shutdown complete.")


if __name__ == "__main__":
    main()
