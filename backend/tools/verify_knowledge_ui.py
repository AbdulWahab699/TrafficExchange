"""One isolated browser replay. All edits are confined to the temporary M07 store."""

import base64
import json
import sys
from pathlib import Path

import httpx

from tools.command_center import URL
from tools.verify_dashboard import Page, verify


class LibraryPage(Page):
    def fill(self, selector: str, value: str) -> None:
        expression = "document.querySelector(" + json.dumps(selector) + ")"
        self.wait(expression + " && !" + expression + ".disabled")
        self.js(
            """(()=>{const el="""
            + expression
            + """;
        Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),'value').set.call(el,"""
            + json.dumps(value)
            + """);
        el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))
        })()"""
        )

    def revision(self, n: int) -> None:
        self.wait(f"document.querySelector('.kb')?.dataset.revision==='{n}'")

    def save(self, n: int) -> None:
        self.click(".editor .save")
        self.click("dialog .confirm")
        self.revision(n)

    def check(self, output: Path) -> None:
        self.size(1200, 675)
        self.call("Page.navigate", url=URL)
        self.wait("document.querySelector('main[data-connection=online] canvas')")
        kb = '[aria-label="Knowledge Base"]'
        home = '[aria-label="Command Center"]'
        eta = '[aria-label="condition 2 value"]'
        search = ".filters input"
        with httpx.Client(base_url=URL, timeout=15, trust_env=False) as client:

            def read() -> list[dict[str, object]]:
                page = client.get("/api/rules?page_size=420").json()
                return sorted(page["items"], key=lambda r: r["id"])

            before = read()
            assert len(before) == 410
            self.click(".play")
            self.wait("document.querySelector('.play').ariaLabel==='Pause'")
            self.click(kb)
            self.revision(1)
            self.wait("document.querySelector('.valid') && document.fonts.status==='loaded'")
            self.wait("""document.querySelectorAll('.krow').length===9 &&
                 document.querySelector('.krow[data-active=true]').dataset.id==='R267' &&
                 document.querySelector('.pager').textContent.includes('46') &&
                 document.querySelector('[data-id=R138] .ktoggle').ariaChecked==='true'""")
            self.wait("Number(document.querySelector('.kb').dataset.time)>0.5")
            self.size(1366, 768)
            self.wait("""document.documentElement.scrollWidth<=innerWidth &&
              document.querySelector('.editor').getBoundingClientRect().bottom<=innerHeight
         && document.querySelector('.pager').getBoundingClientRect().bottom<=innerHeight""")
            self.size(1200, 675)
            self.wait("document.querySelector('.editor').getBoundingClientRect().left<770")
            output.write_bytes(
                base64.b64decode(self.call("Page.captureScreenshot", format="png")["data"])
            )
            self.click(home)
            self.click('[aria-label="Pause"]')
            self.wait("document.querySelector('.play').ariaLabel==='Play'")
            self.click(kb)
            self.revision(1)
            self.click('[aria-label="Next page"]')
            self.wait("document.querySelector('.pager').textContent.startsWith('10')")
            self.click(".tabs button:nth-child(4)")
            self.fill(search, "r267")
            self.fill('[aria-label="Priority filter"]', "95")
            self.fill('[aria-label="Enabled filter"]', "true")
            self.wait("""document.querySelectorAll('.krow').length===1 &&
                     document.querySelector('.krow').dataset.id==='R267'""")
            self.fill(search, "")
            self.fill('[aria-label="Priority filter"]', "")
            self.fill('[aria-label="Enabled filter"]', "")
            self.click(".tabs button:first-child")
            self.fill(eta, "-1")
            self.wait(
                "document.querySelector('.invalid') && document.querySelector('.save').disabled"
            )
            self.click(home)
            self.click("dialog footer button:first-child")
            self.fill(eta, "5")
            self.save(2)
            assert (
                client.get("/api/rules?search=R267").json()["items"][0]["conditions"][1][
                    "value"
                ]
                == 5
            )
            self.fill(eta, "10")
            self.save(3)
            assert read() == before
            print("LIVE navigation, clock, filters, validation, R267 edit/restore passed")
            self.click(".khead button")
            self.fill(".rname", "Temporary integrity rule")
            self.fill('[aria-label="condition 1 value"]', "17")
            self.click(".lines:not(.then) .add")
            self.fill('[aria-label="Logic 1"]', "OR")
            self.click(".then .add")
            self.click('[aria-label="Remove action 2"]')
            self.click('[aria-label="Remove condition 2"]')
            self.save(4)
            self.fill(".rname", "Updated temporary rule")
            self.save(5)
            self.click('[data-id="R411"] .ktoggle')
            self.revision(6)
            self.call("Page.reload", ignoreCache=True)
            self.wait("document.querySelector('main[data-connection=online] canvas')")
            self.click(kb)
            self.revision(6)
            self.fill(search, "updated temporary")
            self.wait(
                "document.querySelector('[data-id=R411] .ktoggle')?.ariaChecked==='false'"
            )
            self.click("[data-id=R411] .cells")
            self.fill(".rname", "Unsaved draft")
            res = client.put(
                "/api/rules/R411", json={"expected_revision": 6, "draft": {"enabled": True}}
            )
            assert res.status_code == 200
            self.wait(
                "document.querySelector('.knotice button') && "
                "document.querySelector('.save').disabled"
            )
            assert self.js("document.querySelector('.rname').value") == "Unsaved draft"
            self.click(".knotice button")
            self.click("dialog .confirm")
            self.revision(7)
            self.fill(search, "R411")
            self.click("[data-id=R411] .cells")
            self.click(".editor .remove")
            self.click("dialog .confirm")
            self.revision(8)
            assert read() == before
            print("LIVE create, edit, toggle, reload, conflict, delete, 410 restored passed")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), LibraryPage)
