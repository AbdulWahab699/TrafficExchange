"""Exercise the production bundle in an isolated headless browser on loopback."""

import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Thread
from time import monotonic, sleep
from typing import Any

import httpx
from websockets.sync.client import connect
from websockets.sync.connection import Connection

from app.knowledge.persistence import Store
from tools.command_center import URL, create_server


def browser() -> Path:
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if env in os.environ:
            for name in (
                "Microsoft/Edge/Application/msedge.exe",
                "Google/Chrome/Application/chrome.exe",
            ):
                path = Path(os.environ[env]) / name
                if path.is_file():
                    return path
    for exe in ("msedge", "chrome", "chromium"):
        hit = shutil.which(exe)
        if hit:
            return Path(hit)
    raise RuntimeError("Edge or Chrome required for the browser test")


class Page:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn
        self.index = 0

    def call(self, method: str, **params: Any) -> dict[str, Any]:
        self.index += 1
        self.conn.send(json.dumps(dict(id=self.index, method=method, params=params)))
        until = monotonic() + 15
        while True:
            msg = json.loads(self.conn.recv(timeout=max(0.0, until - monotonic())))
            if msg.get("id") == self.index:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"]))
                return dict(msg["result"])

    def js(self, expr: str) -> Any:
        res = self.call(
            "Runtime.evaluate", expression=expr, returnByValue=True, userGesture=True
        )
        if "exceptionDetails" in res:
            raise RuntimeError(str(res["exceptionDetails"])[:300])
        return res["result"].get("value")

    def wait(self, expr: str) -> None:
        end = monotonic() + 25
        while monotonic() < end:
            if self.js("Boolean(" + expr + ")"):
                return
            sleep(0.12)
        raise RuntimeError(
            "Browser timeout: " + expr + " / " + str(self.js("document.body.innerText"))[:360]
        )

    def click(self, selector: str) -> None:
        el = "document.querySelector(" + json.dumps(selector) + ")"
        self.wait(el + " && !" + el + ".disabled")
        self.js(el + ".click()")

    def size(self, width: int, height: int) -> None:
        self.call(
            "Emulation.setDeviceMetricsOverride",
            width=width,
            height=height,
            deviceScaleFactor=1,
            mobile=False,
        )

    def check(self, output: Path) -> None:
        self.size(1200, 675)
        self.call("Page.navigate", url=URL)
        self.wait("""document.querySelector('main[data-connection=online] canvas') &&
            document.querySelectorAll('.card').length===4 &&
            document.querySelectorAll('.metrics strong').length===5 &&
            document.fonts.status==='loaded'""")
        self.click('[aria-label="Select I-03"]')
        self.wait("document.querySelector('.selector b').innerText==='I-03'")
        self.click(".reason")
        self.wait(
            "document.querySelector('.inspector ol') && "
            "document.querySelector('.inspect-grid').dataset.junction==='I-03'"
        )
        self.click('[aria-label="Command Center"]')
        self.click(".ai")
        self.wait("document.querySelector('.ai').ariaChecked==='false'")
        self.click(".ai")
        self.wait("document.querySelector('.ai').ariaChecked==='true'")
        self.js("""(()=>{
           const el=document.querySelector('.density input')
           Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,'60')
           el.dispatchEvent(new Event('input',{bubbles:true}))
           el.dispatchEvent(new Event('pointerup',{bubbles:true}))
        })()""")
        self.wait("document.querySelector('.density b').innerText==='60%'")
        self.click(".actions button:nth-child(2)")
        self.click("dialog form button")
        self.wait(
            "!document.querySelector('dialog') && "
            "!document.querySelector('.actions button:last-child').disabled"
        )
        self.click(".actions button:last-child")
        self.click("dialog form button")
        self.wait(
            "!document.querySelector('dialog') && "
            "document.querySelector('.actions button:last-child').disabled"
        )
        self.click('[aria-label="Select I-02"]')
        self.click(".actions button:first-child")
        self.click("dialog form button")
        self.wait("!document.querySelector('dialog')")
        self.click(".speed:nth-child(5)")
        self.wait(
            "document.querySelector('.speed:nth-child(5)').getAttribute('aria-pressed')==='true'"
        )
        self.click(".play")
        self.wait(
            "Number(document.querySelector('.cars').dataset.cars)>0 && "
            "document.querySelector('polyline')"
        )
        self.wait("Number(document.querySelector('.cars').dataset.cars)>3")
        self.click(".play")
        self.wait("document.querySelector('.play').ariaLabel==='Play'")
        for width, height in ((1200, 675), (1366, 768), (1440, 900)):
            self.size(width, height)
            self.wait("""document.documentElement.scrollWidth<=innerWidth &&
              document.documentElement.scrollHeight<=innerHeight &&
              ['.metrics','.controls','.top','nav','.feed'].every(s=>{
              const b=document.querySelector(s).getBoundingClientRect()
              return b.left>=0&&b.top>=0&&b.right<=innerWidth&&b.bottom<=innerHeight
              }) && document.querySelector('.controls').getBoundingClientRect().right <
              document.querySelector('aside').getBoundingClientRect().left""")
            if width == 1366:
                data = self.call("Page.captureScreenshot", format="png")
                output.write_bytes(base64.b64decode(data["data"]))
        self.click(".reset")
        self.click("dialog form button")
        self.wait(
            "document.querySelector('.cars').dataset.cars==='0' && "
            "!document.querySelector('dialog')"
        )
        print("LIVE map, trace, AI, incidents, ambulance, speed, play, pause, reset passed")
        print("LIVE layout checks 1200x675, 1366x768, 1440x900 passed")
        print("LIVE screenshot " + str(output))


def exercise(profile: Path, output: Path, page_type: type[Page] = Page) -> None:
    args = [
        str(browser()),
        "--headless",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        "--disable-extensions",
        "--disable-sync",
        "--remote-debugging-port=0",
        "--user-data-dir=" + str(profile),
        "about:blank",
    ]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        until = monotonic() + 25
        with httpx.Client(trust_env=False, timeout=3) as client:
            while monotonic() < until:
                if proc.poll() is not None:
                    raise RuntimeError("Browser stopped before startup")
                sleep(0.15)
                portfile = profile / "DevToolsActivePort"
                if not portfile.exists():
                    continue
                try:
                    port = int(portfile.read_text().splitlines()[0])
                    tabs = client.get(f"http://127.0.0.1:{port}/json/list").json()
                    tab = next(t for t in tabs if t["type"] == "page")
                except (IndexError, ValueError, httpx.HTTPError, StopIteration):
                    continue
                with connect(
                    tab["webSocketDebuggerUrl"], proxy=None, max_size=8_000_000
                ) as conn:
                    page = page_type(conn)
                    page.check(output)
                    conn.send(json.dumps({"id": 999999, "method": "Browser.close"}))
                return
        raise RuntimeError("Browser startup timed out")
    finally:
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)


def verify(output: Path, page_type: type[Page] = Page) -> None:
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp,
        socket.socket() as sock,
    ):
        folder = Path(temp)
        store = Store(folder / "knowledge")
        store.initialize()
        sock.bind(("127.0.0.1", 8000))
        server = create_server(store)
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            until = monotonic() + 20
            while not server.started:
                if not worker.is_alive() or monotonic() > until:
                    raise RuntimeError("Server startup failed")
                sleep(0.1)
            exercise(folder / "browser", output, page_type)
        finally:
            server.should_exit = True
            worker.join(10)
            if worker.is_alive():
                raise RuntimeError("Shutdown timeout")
    print("LIVE isolated server stopped")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
