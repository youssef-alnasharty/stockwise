"""Exercise the stand-alone UI and optionally regenerate the visual handbook screens."""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML = Path(os.environ.get("UI_FILE", ROOT / "dist/index.html")).resolve()
OUT = ROOT.parent / "build/p4/screens"
SHOTS = "--screens" in sys.argv
PAGES = {
    "overview": "Inventory overview",
    "inventory": "Inventory explorer",
    "alerts": "Alerts",
    "forecast": "Demand forecast",
    "lost-sales": "Lost sales",
    "monitoring": "Model monitoring",
    "replenishment": "Replenishment",
    "simulator": "Scenario simulator",
    "history": "Decision log",
}


def check(b):
    errors = []
    outbound = []
    p = b.new_page(viewport={"width": 1440, "height": 960}, accept_downloads=True, offline=True)
    p.set_default_timeout(4500)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on(
        "console", lambda e: errors.append(e.text[:250]) if e.type == "error" else None
    )
    p.on(
        "request",
        lambda r: outbound.append(r.url) if r.url.startswith("http") else None,
    )
    p.goto(HTML.as_uri())
    p.evaluate("document.fonts.ready")

    def button(s):
        return p.get_by_role("button", name=s, exact=True).first

    def click(s):
        button(s).click()

    def pick(name, option):
        p.get_by_role("combobox", name=name, exact=True).click()
        p.get_by_role("option", name=option, exact=True).click()

    def go(key):
        p.evaluate("key=>location.hash=key", key)
        p.get_by_role("heading", name=PAGES[key], exact=True, level=1).wait_for()
        p.wait_for_timeout(95)

    def contains(s):
        p.wait_for_function("s => document.body.innerText.includes(s)", arg=s)

    def capture(mode, key):
        if not SHOTS:
            return
        p.wait_for_timeout(140)
        dest = OUT / mode / f"{key}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        p.screenshot(path=str(dest))

    def no_overflow():
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (
            p.url,
            p.viewport_size,
            "page overflow",
        )
        assert "NaN" not in p.locator("body").inner_text()
        assert not errors, errors

    contains("19.88%")
    contains("44.27%")
    contains("4.04%")
    assert p.locator(".chart svg").count() >= 2
    click("Days")
    contains("73.82%")
    click("Hours")
    click("View data")
    contains("28 Mar")
    p.keyboard.press("Escape")
    pick("Filter by city", "City 03")
    contains("22.56%")
    pick("Filter by city", "All cities")
    pick("Reporting window", "19 – 25 Jun")
    contains("18.57%")
    with p.expect_download() as d:
        click("Export")
    assert len(d.value.path().read_text(encoding="utf-8-sig").splitlines()) == 8
    pick("Reporting window", "28 Mar – 25 Jun")
    click("Toggle sidebar")
    click("Toggle sidebar")
    print("Overview, table, filters, CSV and navigation OK", flush=True)
    click("Investigate case")
    contains("4 / 4 stores")
    contains("SKU 751 · Store 636")
    capture("desktop", "case")
    click("Review decision")
    p.locator("textarea").wait_for()
    assert button("Save review").is_disabled()
    p.locator("textarea").fill(
        "Demo · Check active listing dates across all four sampled stores."
    )
    click("Save review")
    contains("Latest action")
    pick("Next action", "Flag data issue")
    p.locator("textarea").fill(
        "Demo · Compare the listing calendar with recorded status updates."
    )
    click("Save review")
    click("Open decision log")
    contains("Flag data issue")
    p.locator(".records-wrap tbody button").first.click()
    assert "Verify listing" in p.get_by_role("dialog").inner_text()
    click("Revisit case")
    p.locator("textarea").wait_for()
    print("Evidence and local decisions OK", flush=True)
    go("simulator")
    click("Single-day Sandbox")
    contains("80.0%")
    p.get_by_role("slider", name="Incoming quantity").press("ArrowRight")
    contains("83.3%")
    click("Save scenario")
    p.get_by_label("Scenario name").fill("Demo · Evening delivery")
    click("Save to log")
    click("Reset")
    contains("80.0%")
    go("history")
    p.reload()
    contains("Demo · Evening delivery")
    p.locator(".records-wrap tbody button").first.click()
    click("Replay scenario")
    p.get_by_role("slider", name="Incoming quantity").wait_for()
    contains("83.3%")
    click("Reset")
    print("Scenario replay and persistence OK", flush=True)
    go("inventory")
    search = p.get_by_placeholder("Search store or SKU")
    search.fill("SKU 751")
    assert p.locator(".records-table tbody tr").count() == 4
    search.fill("999999")
    contains("No matching items")
    search.fill("")
    click("Next page")
    contains("11–20")
    click("Previous page")
    pick("Sort results", "Largest increase")
    click("Reset filters")
    go("alerts")
    for tab, expected in [
        ("Persistent", "350"),
        ("Both rules", "39"),
        ("All alerts", "8,582"),
        ("Rising", "8,271"),
        ("Shortlist", "173"),
    ]:
        p.locator(".alert-stats button").filter(has_text=tab).first.click()
        assert p.locator(".count").inner_text() == expected
    pick("Review type", "Check listing")
    assert p.locator(".count").inner_text() == "41"
    click("Reset filters")
    p.keyboard.press("Control+k")
    p.get_by_placeholder("Try SKU 751, Store 636 or 636-751").fill("636-751")
    p.locator(".results button").first.click()
    contains("4 / 4 stores")
    p.keyboard.press("Escape")
    click("Quick tour")
    contains("90-second walkthrough")
    p.keyboard.press("Escape")
    click("Methodology")
    contains("FreshRetailNet-50K · Historical analysis")
    p.keyboard.press("Escape")
    go("forecast")
    p.locator(".archive summary").click()
    contains("Forecast replay")
    assert p.locator(".p3 tbody tr").count() == 7
    click("Same weekday")
    click("7-day mean")
    contains("Same level on all days")
    go("lost-sales")
    contains("0.17025")
    p.get_by_role("slider").press("Home")
    contains("0.0")
    go("monitoring")
    p.locator(".archive summary").click()
    contains("33.81%")
    click("Fixed week")
    contains("opening history")
    click("Next day")
    contains("43.68%")
    contains("35.19%")
    pick("Scoring cohort", "Clear windows")
    assert "1,050,000" not in p.locator(".three").inner_text()
    print(
        "Explorer, alert cohorts, commands, forecast, exposure and monitoring OK",
        flush=True,
    )
    for w in [1440, 1280, 1024, 768, 390, 320]:
        for mode in (
            ["desktop", "dark"] if w == 1440 else ["mobile", "mobile-dark"] if w == 390 else ["check", "check-dark"]
        ):
            theme = "dark" if mode.endswith("dark") else "light"
            if p.evaluate("document.documentElement.dataset.theme") != theme:
                click(theme.capitalize() + " mode")
            p.set_viewport_size({"width": w, "height": 844 if w < 650 else 960})
            for key in PAGES:
                go(key)
                no_overflow()
                if mode in ["desktop", "dark"]:
                    h = max(960, p.evaluate("document.documentElement.scrollHeight"))
                    p.set_viewport_size({"width": w, "height": h})
                    p.wait_for_timeout(90)
                    capture(mode, key)
                    p.set_viewport_size({"width": w, "height": 960})
                if mode.startswith("mobile"):
                    capture(mode, key)
            print(mode, w, "9 pages OK", flush=True)
    click("Light mode")
    click("Open navigation")
    p.get_by_role("dialog").get_by_role("button", name="Inventory explorer").click()
    p.locator(".mobile-list button").first.click()
    contains("Evidence behind this case")
    p.keyboard.press("Escape")
    p.locator(".bottom-nav button").first.click()
    p.get_by_role("heading", name="Stockout trend", exact=True).wait_for()
    assert not errors and not outbound, (errors, outbound)
    print("Mobile case flow OK. No console errors or remote requests.", flush=True)
    p.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    check(browser)
    browser.close()


