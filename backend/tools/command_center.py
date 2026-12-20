"""Serve the local production bundle and the API together."""

import sys
import webbrowser
from pathlib import Path
from threading import Thread
from time import sleep

import uvicorn
from fastapi.staticfiles import StaticFiles

from app.api.server import create_app
from app.knowledge.persistence import Store

ROOT = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:8000"


def create_server(store: Store | None = None) -> uvicorn.Server:
    dist = ROOT / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise RuntimeError("Build frontend first")
    app = create_app(store)
    app.mount("/", StaticFiles(directory=dist, html=True), name="command-center")
    return uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=8000,
            ws="websockets-sansio",
            workers=1,
            access_log=False,
            timeout_graceful_shutdown=4,
        )
    )


def main() -> None:
    server = create_server()

    def launch() -> None:
        for _ in range(300):
            if server.started:
                print("TrafficMind is ready at " + URL + ". Press Ctrl+C to stop.")
                webbrowser.open(URL)
                break
            sleep(0.1)

    if "--no-browser" not in sys.argv:
        Thread(target=launch, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
