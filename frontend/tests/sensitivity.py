"""Exercise the offline sheet and compare every exported field to DuckDB."""
import csv
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "aggregates"
HTML = ROOT / "frontend/dist/index.html"
with (OUT / "sensitivity.csv").open(encoding="utf-8") as f:
    expected = list(csv.DictReader(f))


def check_csv(path, city):
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    with path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    reference = [x for x in expected if int(x["scope_id"]) == city]
    assert len(rows) == len(reference) == 9
    for actual, target in zip(rows, reference, strict=True):
        assert actual.keys() == target.keys()
        for key, value in target.items():
            if key == "jaccard" and value:
                assert abs(float(actual[key]) - float(value)) < 1e-12
            else:
                assert actual[key] == (value or "N/A"), (key, actual, target)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(offline=True, reduced_motion="reduce", accept_downloads=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    page.goto(HTML.as_uri()+"#alerts")
    page.add_script_tag(path=ROOT/"frontend/node_modules/axe-core/axe.min.js")
    trigger = page.get_by_role("button", name="Rule sensitivity")
    sheet = page.get_by_role("dialog")
    cells = sheet.locator(".rule-grid button")

    def choose(city):
        page.get_by_role("combobox", name="Filter by city").click()
        page.get_by_role("option", name=f"City {city:02d}" if city>=0 else "All cities", exact=True).click()

    def dismiss():
        page.keyboard.press("Escape")
        expect(sheet).to_have_count(0)
        expect(trigger).to_be_focused()

    for width in (1440,1280,1024,768,390,320):
        page.set_viewport_size({"width":width,"height":960 if width>650 else 844})
        for theme in ("light","dark"):
            if page.evaluate("document.documentElement.dataset.theme") != theme:
                page.get_by_label(theme.capitalize()+" mode", exact=True).click()
            trigger.focus()
            page.keyboard.press("Enter")
            expect(cells).to_have_count(9)
            expect(cells.nth(4)).to_have_attribute("aria-pressed","true")
            page.keyboard.press("Tab")
            expect(cells.first).to_be_focused()
            page.keyboard.press("Space")
            expect(sheet).to_contain_text("15,347")
            assert page.evaluate("""() => [document.documentElement,...document.querySelectorAll(
                '.controls,.rule-grid,.rule-grid button,.drawer,.facts,.outlined'
            )].every(el=>el.scrollWidth<=el.clientWidth+1)"""), (width,theme)
            issues = page.evaluate("""async () => (await axe.run(document,{runOnly:{type:'tag',
                values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v=>[v.id,v.nodes[0].failureSummary])""")
            assert not issues, (width,theme,issues)
            if width in (1440,390,320):
                page.screenshot(path=ROOT/"docs"/f"sensitivity-{width}-{theme}.png")
            dismiss()
            expect(page.locator(".count")).to_have_text("173")
            print(width,theme,"sheet, keyboard, focus, overflow, axe OK",flush=True)
    for city in range(-1,18):
        if city >= 0:
            choose(city)
        trigger.click()
        if city == 8:
            cells.last.click()
            expect(sheet).to_contain_text("No rising pairs")
            expect(sheet).to_contain_text("0/3")
        with page.expect_download() as event:
            sheet.get_by_role("button",name="Export grid CSV").click()
        check_csv(event.value.path(),city)
        dismiss()
    assert not errors, errors
    print("All 171 exported cells matched SQL. City 08 empty state OK. Offline",browser.version)
    browser.close()

