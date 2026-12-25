import os
from pathlib import Path
import json, time, statistics
from playwright.sync_api import sync_playwright,expect

root=Path(__file__).resolve().parents[1]
work=root/"docs"
html=(root/"publish/index.html").as_uri()
out = work / "web-png"
out.mkdir(exist_ok=True)
pages = {
    "overview": "Inventory overview", "inventory": "Inventory explorer",
    "alerts": "Alerts", "forecast": "Demand forecast", "lost-sales": "Lost sales",
    "monitoring": "Model monitoring", "replenishment": "Replenishment",
    "simulator": "Scenario simulator", "history": "Decision log",
}
profiles=[(str(w)+"-"+("dark" if d else "light"),w,h,d) for w,h in [(390,844),(1366,768),(320,568),(360,800),(430,932),(768,1024),(1024,768),(1440,900),(1920,1080),(683,384)] for d in (False,True)]
browser_exe = os.getenv('CHROMIUM_PATH')
results = {"pages": [], "interactions": {}, "errors": [], "network": [], "cold_overview": []}
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=browser_exe)
    results["chromium"] = browser.version
    def context(w=1440, h=960, dark=False, init=""):
        ctx = browser.new_context(viewport={"width":w,"height":h}, offline=True, accept_downloads=True, reduced_motion="reduce")
        ctx.add_init_script("localStorage.setItem('stockwise.portfolio.theme', " + json.dumps("dark" if dark else "light") + ");" + init)
        p = ctx.new_page()
        p.set_default_timeout(4000)
        p.on("pageerror", lambda e: results["errors"].append(str(e)))
        p.on("console", lambda e: results["errors"].append(e.text[:400]) if e.type == "error" else None)
        p.on("request", lambda r: results["network"].append(r.url) if r.url.startswith(("http:", "https:")) else None)
        return ctx,p
    def go(p, name, query=""):
        target = html + "#" + name + query
        already_open = p.url.startswith(html)
        p.goto(target, wait_until="load")
        if already_open:
            p.reload(wait_until="load")
        p.get_by_role("heading", name=pages[name], level=1, exact=True).wait_for()
        p.evaluate("document.fonts.ready")
    def shot(p, name, full=False):
        f = out / (name + ".png")
        f.parent.mkdir(parents=True, exist_ok=True)
        p.wait_for_timeout(95)
        p.screenshot(path=str(f), animations="disabled", full_page=full, timeout=12000)
    for profile,w,h,dark in ([] if "interactions" in __import__("sys").argv else profiles):
        ctx,p = context(w,h,dark)
        for route,title in pages.items():
            go(p, route)
            dims = p.evaluate("""() => ({
                width:innerWidth, height:innerHeight, scrollWidth:document.documentElement.scrollWidth,
                scrollHeight:document.documentElement.scrollHeight, theme:document.documentElement.dataset.theme,
                innerScroll:[...document.querySelectorAll('main *')].filter(e=>e.clientWidth>0 &&
                  e.scrollWidth>e.clientWidth+8 && /auto|scroll/.test(getComputedStyle(e).overflowX))
                  .map(e=>e.className).filter(s=>typeof s==='string').slice(0,12)
            })""")
            assert dims["width"]==w and dims["theme"]==("dark" if dark else "light"),dims
            if route=="overview":
                box=p.get_by_role("button",name="Investigate case",exact=True).bounding_box()
                dims["ctaBottom"]=box["y"]+box["height"]
                dims["visibleCTA"]=p.get_by_role("button",name="Investigate case",exact=True).evaluate("(b)=>{let r=b.getBoundingClientRect();return b.contains(document.elementFromPoint(r.x+5,r.bottom-4))}")
            shot(p,profile+"/"+route,True)
            results["pages"].append({"profile":profile,"route":route,**dims})
        ctx.close()
        print(profile, "9 screenshots", flush=True)
    for _ in range(5):
        ctx,p = context()
        start=time.perf_counter()
        go(p,"overview")
        p.locator(".chart svg").first.wait_for()
        timing=p.evaluate("""() => {const n=performance.getEntriesByType('navigation')[0];
          return {load_ms: Math.round(n.loadEventEnd), paints: performance.getEntriesByType('paint')
            .map(({name,startTime})=>({name,ms:Math.round(startTime)}))};}""")
        results["cold_overview"].append({"elapsed_ms":round((time.perf_counter()-start)*1000), **timing})
        ctx.close()

    ctx,p=context()
    def b(label):
        return p.get_by_role("button",name=label,exact=True).first
    def combobox(label):
        return p.get_by_role("combobox",name=label,exact=True).first
    def choose(label,option):
        combobox(label).click()
        p.get_by_role("option",name=option,exact=True).click()
    def visible(s):
        p.get_by_text(s,exact=False).filter(visible=True).first.wait_for()
    def esc():
        p.keyboard.press("Escape")
    def save(name, full=False):
        shot(p,"interactions/"+name,full)
    def flow(name,callback):
        try:
            callback()
            results["interactions"][name]="passed"
        except Exception as exc:
            results["interactions"][name]=repr(exc)
        print(name,results["interactions"][name][:190],flush=True)
    def navigation():
        go(p,"overview")
        p.set_viewport_size({"width":390,"height":844})
        b("Open navigation").click()
        p.get_by_role("dialog").wait_for()
        save("01-mobile-navigation")
        p.get_by_role("dialog").get_by_role("button",name="Inventory explorer").click()
        p.get_by_role("heading",name="Inventory explorer",level=1).wait_for()
        p.set_viewport_size({"width":1440,"height":960})
    flow("mobile navigation",navigation)
    def search():
        go(p,"overview")
        p.keyboard.press("Control+k")
        p.get_by_placeholder("Try SKU 751, Store 636 or 636-751").fill("636-751")
        p.locator(".results button").first.wait_for()
        save("02-global-search")
        p.locator(".results button").first.click()
        visible("Evidence behind this case")
        save("03-case-details-drawer")
        esc()
    flow("global search and case detail",search)
    def filters():
        go(p,"overview")
        combobox("Filter by city").click()
        p.get_by_role("option",name="City 03",exact=True).wait_for()
        save("04-city-dropdown")
        p.get_by_role("option",name="City 03",exact=True).click()
        choose("Reporting window","19 – 25 Jun")
        save("05-city-date-filter",True)
        with p.expect_download() as d:
            b("Export").click()
        assert len(d.value.path().read_text(encoding="utf-8-sig").splitlines())==8
    flow("dropdowns, applied filters and export",filters)
    def empty():
        go(p,"inventory")
        q=p.get_by_placeholder("Search store or SKU")
        q.fill("SKU 751")
        assert p.locator(".records-table tbody tr").count()==4
        save("06-inventory-search",True)
        q.fill("999999")
        visible("No matching items")
        save("07-empty-inventory",True)
        go(p,"history")
        save("08-empty-decision-log",True)
    flow("inventory search and empty states",empty)
    def alerts():
        go(p,"alerts")
        choose("Review type","Check listing")
        expect(p.locator(".count")).to_have_text("41")
        save("09-alert-review-type",True)
        p.locator(".records-table tbody button").first.click()
        visible("Evidence behind this case")
        save("10-alert-investigation")
        esc()
        b("Rule sensitivity").click()
        p.locator(".rule-grid tbody button").last.click()
        visible("5+ days")
        save("11-rule-sensitivity")
        p.keyboard.press("Escape")
        expect(b("Rule sensitivity")).to_be_focused(timeout=1500)
    flow("alert investigation and rule sensitivity",alerts)
    def compare():
        go(p,"simulator")
        b("Development Replay").click()
        choose("Life","Life · 1 d")
        b("Quantile").click()
        choose("Daily metric","Unmet")
        choose("Demand or cost scenario","Spike · ×3 on 14 Jun")
        visible("Daily values · Unmet")
        save("12-scenario-policy-comparison",True)
        p.get_by_text("Daily values · Unmet",exact=False).first.click()
        save("13-scenario-daily-values",True)
        b("Single-day Sandbox").click()
        b("Save scenario").click()
        p.get_by_label("Scenario name").fill("Demo · Evening delivery")
        save("14-scenario-save-modal")
        b("Save to log").click()
        go(p,"history")
        visible("Demo · Evening delivery")
        p.locator(".records-wrap tbody button").first.click()
        save("15-scenario-log-detail")
        b("Replay scenario").click()
        p.get_by_role("slider",name="Incoming quantity").wait_for()
    flow("scenario comparison, save and replay",compare)
    def review():
        go(p,"overview")
        b("Investigate case").click()
        visible("4 / 4 stores")
        b("Review decision").click()
        p.locator("textarea").wait_for()
        assert b("Save review").is_disabled()
        save("16-review-required-input")
        p.locator("textarea").fill("Demo · Verify listing dates across the four sampled stores.")
        save("17-review-decision",True)
        b("Save review").click()
        visible("Latest action")
        b("Open decision log").click()
        visible("Demo · Verify listing dates")
        p.locator(".records-wrap tbody button").first.click()
        p.get_by_role("dialog").wait_for()
        save("18-saved-review-detail")
        esc()
        with p.expect_download() as d:
            b("Export CSV").click()
        assert "Demo" in d.value.path().read_text(encoding="utf-8-sig")
    flow("review decision validation, save and CSV",review)
    def extras():
        go(p,"overview")
        p.locator("button.hint").first.hover()
        p.locator(".tip").wait_for()
        save("19-tooltip")
        b("Quick tour").click()
        visible("90-second walkthrough")
        save("20-quick-tour-modal")
        esc()
        b("Methodology").click()
        visible("FreshRetailNet-50K · Historical analysis")
        save("21-methodology-drawer")
        esc()
        p.set_viewport_size({"width":390,"height":844})
        go(p,"overview")
        b("Investigate case").click()
        visible("4 / 4 stores")
        save("22-mobile-case-drawer")
    flow("tooltips, tour and methodology",extras)
    ctx.close()
    def storage_warning():
        fault='localStorage.setItem("stockwise.2024-06-25.events.portfolio", "{invalid");'
        c,q=context(init=fault)
        try:
            go(q,"history")
            q.get_by_text("Session only · storage unavailable, export before leaving",exact=True).wait_for()
            shot(q,"interactions/23-storage-error-fallback",True)
        finally:
            c.close()
    flow("error state with corrupt isolated local journal",storage_warning)
    def stale_write():
        c,q=context()
        try:
            go(q,"replenishment","?pair=636-751")
            q.locator("textarea").fill("Demo · Verify listing.")
            q.evaluate("""localStorage.setItem('stockwise.2024-06-25.events.portfolio','{changed elsewhere')""")
            q.get_by_role("button",name="Save review",exact=True).click()
            q.get_by_text("Storage changed in another tab. Reload before saving.",exact=True).wait_for()
            shot(q,"interactions/24-review-stale-storage-error")
        finally:
            c.close()
    flow("stale journal error on save",stale_write)
    ctx,p=context()
    def evidence():
        go(p,"overview")
        b("View evaluation results").click()
        visible("17.22%")
        for route in ["forecast","monitoring"]:
            go(p,route)
            for phase in ["Development","Final Holdout"]:
                b(phase).click()
                for track in ["Frozen","Rolling"]:
                    b(track).click()
                    assert p.locator(".scoreRows>div").count()==4
                    if phase=="Final Holdout": assert "RMSE" not in p.locator("main").inner_text()
            choose("Filter by city","City 03")
            visible("52.78%")
            p.locator(".evidence summary").click()
            assert p.locator(".evidence tbody tr").count()==18
            if route=="monitoring":choose("Scoring cohort","Clear windows")
            p.locator(".archive summary").click()
            save("expanded-"+route,True)
    flow("forecast periods, origins, cohort and cities",evidence)
    def grid():
        go(p,"simulator")
        visible("46.56%")
        choose("Comparison policy","MA7")
        choose("Shelf Life","1 day")
        choose("Shortage Weight","1 point")
        choose("Disposal Weight","0.5 points")
        choose("Comparison policy","Quantile")
        choose("Lead Time","2 days")
        visible("Status unavailable")
        visible("Quantile unavailable")
        visible("Comparing Buffer")
        choose("Lead Time","1 day")
        choose("Comparison policy","Status")
        choose("Lead Time","2 days")
        visible("Comparing Buffer")
        b("Reset to primary scenario").click()
        visible("46.56%")
        with p.expect_download() as d:b("Export scenario").click()
        assert "MA7" in d.value.path().read_text()
        b("Development Replay").click()
        choose("Demand or cost scenario","Extra opening · two days")
        visible("Status excluded")
        assert "Status" not in p.locator(".lab table").first.inner_text()
        with p.expect_download() as d:b("Export 21 days").click()
        content=d.value.path().read_text()
        assert "Status" not in content and len(content.splitlines())==85
        save("fair-comparison",True)
    flow("simulation controls and fair opening",grid)
    ctx.close()
    browser.close()
(work/("interaction-results.json" if "interactions" in __import__("sys").argv else "web-results.json")).write_text(json.dumps(results,indent=2),encoding="utf-8")



assert not results["errors"] and not results["network"] and set(results["interactions"].values())=={"passed"}
assert all(p["width"]==p["scrollWidth"] for p in results["pages"])
