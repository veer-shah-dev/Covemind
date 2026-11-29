"""
Entry point of the packaged Covemind backend (covemind-backend.exe).

The desktop app starts this process, passes JARVIS_LOCAL_TOKEN in the environment and talks to
it on 127.0.0.1:7799. Data lives in %LOCALAPPDATA%\Covemind (see core/paths.py).
"""

import multiprocessing
import os
import sys


def _exit_when_parent_dies() -> None:
    """If the desktop app crashes without stopping us, exit so we don't hold the port forever."""
    try:
        parent = int(os.environ.get("JARVIS_PARENT_PID", "0"))
    except ValueError:
        return
    if parent <= 0:
        return
    import threading
    import time

    import psutil

    def watch() -> None:
        while True:
            time.sleep(3)
            if not psutil.pid_exists(parent):
                os._exit(0)

    threading.Thread(target=watch, name="parent-watchdog", daemon=True).start()


def main() -> None:
    multiprocessing.freeze_support()
    _exit_when_parent_dies()
    # Bundled UI (same React build the desktop window loads) for browser access.
    if getattr(sys, "frozen", False):
        os.environ.setdefault("JARVIS_UI_DIR", os.path.join(sys._MEIPASS, "ui"))  # type: ignore[attr-defined]
    import uvicorn
    from api.server import app
    from core.config import get_api_host, get_api_port

    uvicorn.run(app, host=get_api_host(), port=get_api_port(), log_level="info")


if __name__ == "__main__":
    main()
