"""Capture real screens of the running dashboard for the launch video (python capture.py [port])."""
import sys, pathlib
from playwright.sync_api import sync_playwright
port = sys.argv[1] if len(sys.argv) > 1 else "8765"
out = pathlib.Path(__file__).resolve().parent / "assets"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=2)
    pg.goto(f"http://127.0.0.1:{port}/")
    pg.wait_for_timeout(2500)
    pg.screenshot(path=str(out / "listings.png"))
    pg.mouse.wheel(0, 700); pg.wait_for_timeout(1200)
    pg.screenshot(path=str(out / "sheets.png"))
    for name in ["Apply", "Sources", "Use Claude"]:
        pg.get_by_role("button", name=name, exact=True).first.click()
        pg.wait_for_timeout(2200)
        pg.evaluate("scrollTo(0,0)"); pg.wait_for_timeout(600)
        pg.screenshot(path=str(out / (name.lower().replace(" ", "_") + ".png")))
        pg.screenshot(path=str(out / (name.lower().replace(" ", "_") + "_full.png")), full_page=True)
    b.close()
print("ok")
