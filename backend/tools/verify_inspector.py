"""One browser replay against a disposable knowledge store and real inference server."""

import base64
import sys
from pathlib import Path
from uuid import uuid4

import httpx

from tools.command_center import URL
from tools.verify_dashboard import verify
from tools.verify_knowledge_ui import LibraryPage


class InspectorPage(LibraryPage):
    def check(self, output: Path) -> None:
        self.size(1200, 675)
        self.call("Page.navigate", url=URL)
        self.wait("document.querySelector('main[data-connection=online] canvas')")
        grid = "document.querySelector('.inspect-grid')"
        stage = "document.querySelector('.inspector')"
        inspect = '[aria-label="AI Inspector"]'
        self.click('[aria-label="Select I-01"]')
        self.click(".reason")
        self.wait(
            grid + "?.dataset.junction==='I-01' && " + stage + ".dataset.mode==='history'"
        )
        self.click('[aria-label="Resume live"]')
        with httpx.Client(base_url=URL, timeout=12, trust_env=False) as client:
            run = client.get("/api/health").json()["run_id"]

            def command(kind: str, **payload: object) -> None:
                client.post(
                    "/api/commands",
                    json=dict(kind=kind, command_id=str(uuid4()), run_id=run, payload=payload),
                ).raise_for_status()

            command("SET_DENSITY", density=0)
            command("SPAWN_AMBULANCE", route="HOSPITAL")
            command("PLAY")
            self.wait(
                stage + ".dataset.time>=2.1 && "
                "document.querySelector('[data-id=R267] [data-status=SELECTED]')"
            )
            command("PAUSE")
            self.wait(
                grid
                + ".dataset.cycle==="
                + stage
                + ".dataset.live && document.querySelectorAll('.reasoning li').length===6"
            )
            self.click('[aria-label="Freeze cycle"]')
            self.wait(
                grid + "?.dataset.revision==='1' && " + stage + ".dataset.mode==='history'"
            )
            cycle = int(self.js(grid + ".dataset.cycle"))
            path = f"/api/trace/{run}/{cycle}/I-01"
            old = client.get(path).raise_for_status().json()
            assert old["selected"]["rule_id"] == "R267" and old["revision"] == 1
            row = next(
                a for a in old["approaches"] if a["approach"] == old["selected"]["approach"]
            )
            winner = next(c for c in row["candidates"] if c["status"] == "SELECTED")
            assert self.js(grid + ".dataset.approach") == row["approach"]
            assert (
                self.js(
                    "Array.from(document.querySelectorAll('.reasoning li p'),e=>e.textContent)"
                )
                == old["steps"]
            )
            assert old["feedback"].capitalize() in self.js(
                "document.querySelector('.decision').innerText"
            )
            assert len(row["facts"]) <= self.js(
                "document.querySelectorAll('[data-fact]').length"
            )
            rendered = self.js(
                "Array.from(document.querySelectorAll('.operand'),e=>e.innerText)"
            )
            actuals = self.js(
                "Array.from(document.querySelectorAll('.operand'),"
                "e=>JSON.parse(e.dataset.actual))"
            )
            assert actuals == [o["actual"] for o in winner["operands"]]
            assert len(rendered) == len(winner["operands"])
            for text, op in zip(rendered, winner["operands"], strict=True):
                assert op["fact"] in text and str(op["expected"]) in text and "Actual: " in text
            assert self.js("document.querySelectorAll('.agenda button').length") == len(
                row["candidates"]
            )
            for width, height in [(1366, 768), (1440, 900), (1200, 675)]:
                self.size(width, height)
                self.wait(
                    "document.fonts.status==='loaded' && "
                    "document.documentElement.scrollWidth<=innerWidth && "
                    "Array.from(document.querySelectorAll('.inspect-grid section'))"
                    ".every(e=>e.getBoundingClientRect().bottom<=innerHeight && "
                    "e.scrollWidth<=e.clientWidth+1)"
                )
            output.write_bytes(
                base64.b64decode(self.call("Page.captureScreenshot", format="png")["data"])
            )
            self.click("[data-id=R241]")
            self.wait("document.querySelector('.operands h3').textContent.includes('R241')")
            self.fill('[aria-label="Approach"]', "NB")
            self.wait(grid + ".dataset.approach==='NB'")
            self.fill('[aria-label="Intersection"]', "I-02")
            self.wait(
                grid + "?.dataset.junction==='I-02' && " + grid + f".dataset.cycle==='{cycle}'"
            )
            self.fill('[aria-label="Intersection"]', "I-01")
            self.wait("document.querySelector('[data-id=R267]')")
            command("PLAY")
            self.wait(stage + f".dataset.live>{cycle + 1}")
            command("PAUSE")
            assert int(self.js(grid + ".dataset.cycle")) == cycle
            self.click('[aria-label="Previous cycle"]')
            self.wait(grid + f"?.dataset.cycle==='{cycle - 1}'")
            self.click('[aria-label="Next cycle"]')
            self.wait(grid + f"?.dataset.cycle==='{cycle}'")
            print("LIVE R267 operands, agenda, six steps, freeze, history, layout passed")
            self.click('[aria-label="Knowledge Base"]')
            self.revision(1)
            self.fill('[aria-label="condition 2 value"]', "5")
            self.save(2)
            self.click(inspect)
            self.wait(
                grid + "?.dataset.revision==='1' && document.querySelector('.operands')"
                ".innerText.includes('ambulance_eta <= 10')"
            )
            assert client.get(path).json() == old
            self.click('[aria-label="Resume live"]')
            self.wait(
                grid
                + "?.dataset.revision==='2' && "
                + grid
                + ".dataset.cycle==="
                + stage
                + ".dataset.live"
            )
            self.click('[aria-label="Knowledge Base"]')
            self.revision(2)
            self.fill('[aria-label="condition 2 value"]', "10")
            self.save(3)
            self.click(inspect)
            self.wait(grid + "?.dataset.revision==='3'")
            self.click('[aria-label="Freeze cycle"]')
            self.wait(
                grid + "?.dataset.revision==='3' && " + stage + ".dataset.mode==='history'"
            )
            command("RESET")
            self.wait(
                grid
                + f"?.dataset.run && {grid}.dataset.run!=='{run}' && "
                + stage
                + ".dataset.mode==='live'"
            )
            assert client.get(path).status_code == 410
            print("LIVE history preserved, resume, ETA restore, reset and expiry passed")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), InspectorPage)
