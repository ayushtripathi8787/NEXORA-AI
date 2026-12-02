"""Optional UI smoke test. Run from the project root with Playwright installed."""
import os
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent import Store
from server import build_server
from playwright.sync_api import sync_playwright
from test_studio import TeamModel


def run():
    with tempfile.TemporaryDirectory() as root, sync_playwright() as playwright:
        server = build_server(Store(root),TeamModel(),0)
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or None)
        try:
            for width,height in ((1440,900),(820,1180),(390,844)):
                page = browser.new_page(viewport={"width":width,"height":height})
                errors = []
                page.on("pageerror",lambda exc:errors.append(str(exc)))
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.get_by_text("Local model ready",exact=False).wait_for()
                page.get_by_role("button",name="Library",exact=True).click()
                source = f"sensor-{width}.txt"
                page.locator("input[type=file]").set_input_files({"name":source,"mimeType":"text/plain","buffer":b"Calibration at 24 V."})
                page.get_by_role("button",name="Index locally").click()
                row = page.locator(".item").filter(has=page.get_by_text(source,exact=True))
                row.get_by_role("searchbox").fill("calibration")
                row.get_by_role("button",name="Find passages").click()
                row.get_by_text("text · Calibration at 24 V.",exact=True).wait_for()
                page.get_by_label("Your message").fill("Open sensor "+str(width))
                page.get_by_role("button",name="Run agent",exact=False).click()
                page.locator("#reader h2").get_by_text(source,exact=True).wait_for()
                page.reload()
                page.locator("#reader h2").get_by_text(source,exact=True).wait_for()
                page.get_by_role("button",name="Schedules",exact=True).click()
                page.get_by_label("Task title or briefing prompt").fill("Review "+str(width))
                page.get_by_label("First occurrence").fill("2035-10-12T09:30")
                page.get_by_role("button",name="Request approval").click()
                page.get_by_role("button",name="Approve",exact=True).click()
                page.get_by_text("approved",exact=True).first.wait_for()
                page.get_by_role("button",name="New conversation",exact=False).click()
                page.get_by_role("button",name="Agent team",exact=False).click()
                page.get_by_label("Your message").fill("Compute the voltage and draft an answer")
                page.get_by_role("button",name="Run agent",exact=False).click()
                page.get_by_text("Verified against the calculator receipt: 5 V.",exact=True).wait_for()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                assert not errors, errors
                print(f"Passed UI workflow at {width} × {height}")
                page.close()
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == "__main__": run()
