"""Targeted WCAG A/AA checks on the nine default screens. Not a full audit."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(offline=True, viewport={"width": 1440, "height": 960})
    page.goto(Path(os.getenv("UI_FILE", ROOT / "dist/index.html")).resolve().as_uri())
    page.add_script_tag(path=ROOT / "node_modules/axe-core/axe.min.js")
    violations = []
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 960 if width > 400 else 844})
        for theme in ("light", "dark"):
            if page.evaluate("document.documentElement.dataset.theme") != theme:
                page.get_by_label(theme.capitalize() + " mode", exact=True).click()
            for key in [
                "overview",
                "inventory",
                "alerts",
                "forecast",
                "lost-sales",
                "monitoring",
                "replenishment",
                "simulator",
                "history",
            ]:
                page.evaluate("key=>location.hash=key", key)
                page.wait_for_timeout(190)
                issues = page.evaluate(
                    """async ()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v=>[v.id,v.nodes.length,v.nodes.slice(0,2).map(n=>[n.target,n.failureSummary.slice(0,150)])])"""
                )
                if issues:
                    violations.append([width, theme, key, issues])
                    print(violations[-1], flush=True)
            print(width, theme, "checked", flush=True)
    browser.close()
    if violations:
        raise SystemExit(f"{len(violations)} screen states need review.")
    print("No violations reported by this scan. Manual review still required.")
