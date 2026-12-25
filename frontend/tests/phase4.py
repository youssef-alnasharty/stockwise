from pathlib import Path
import os, json, csv
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    p = b.new_page(offline=True)
    p.set_default_timeout(5000)
    url = (root / "dist/index.html").as_uri()
    pairs = json.loads((root / "src/generated/snapshot.json").read_text())["pairs"]
    city, s, k, *_ = next(
        row
        for row in pairs
        if row[-1] and row[-3] > 0 and row[-2] >= 4 and row[4][-7:].count("Q") < 5
    )
    p.goto(url + f"#replenishment?pair={s}-{k}")

    def choose(label, value):
        p.get_by_role("combobox", name=label, exact=True).click()
        p.get_by_role("option", name=value, exact=True).click()

    for a in ("Accept", "Override", "Defer", "Reject"):
        choose("Next action", a)
        if a == "Override":
            p.get_by_role("spinbutton").fill("-1")
            assert p.get_by_text("Save review", exact=True).is_disabled()
            p.get_by_role("spinbutton").fill("2.25")
        p.locator("textarea").fill("Demo · " + a)
        p.get_by_text("Save review", exact=True).click()
        p.get_by_text("Latest action · " + a).wait_for()
    p.reload()
    p.get_by_text("Open decision log", exact=True).click()
    with p.expect_download() as d:
        p.get_by_text("Export CSV", exact=True).click()
    with d.value.path().open(encoding="utf-8-sig") as f:
        events = [json.loads(r["audit_json"]) for r in csv.DictReader(f)]
    assert [r["value"] for r in events[:3]] == [None, 2.25, 2.25]
    assert events[2]["old"] == events[3]["value"]
    print("Accept, negative guard, override, defer, reject, reload, CSV OK")
    p.goto(url + "#simulator")
    p.get_by_text("Development Replay", exact=True).click()
    choose("Life", "Life · 1 d")
    p.get_by_text("Quantile", exact=True).click()
    choose("Daily metric", "Unmet")
    choose("Demand or cost scenario", "Spike · ×3 on 14 Jun")
    p.get_by_text("Daily values · Unmet").click()
    with p.expect_download() as d:
        p.get_by_text("Export 21 days").click()
    assert len(d.value.path().read_text().splitlines()) == 106
    print("Policy, daily metric, path and 105 policy-day export OK")
    b.close()
