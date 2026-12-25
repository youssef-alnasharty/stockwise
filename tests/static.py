"""Exercise the actual static distribution at two URL depths."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright

release = Path(__file__).resolve().parents[1] / "publish"
with TemporaryDirectory() as tmp, sync_playwright() as pw:
    copytree(release, tmp, dirs_exist_ok=True)
    copytree(release, Path(tmp) / "stockwise")
    handler = partial(SimpleHTTPRequestHandler, directory=tmp)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for path in ("/", "/stockwise/"):
            url = f"http://127.0.0.1:{server.server_port}{path}"
            page = browser.new_page(reduced_motion="reduce")
            page.set_default_timeout(8000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("requestfailed", lambda r: errors.append(r.url))
            page.goto(url + "#monitoring")
            page.locator(".archive summary").wait_for()
            page.reload()
            page.locator(".archive summary").wait_for()
            page.goto(url + "#overview")
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            button("Dark mode").click()
            page.reload()
            button("Light mode").wait_for()
            assert page.evaluate("localStorage.getItem('stockwise.portfolio.theme')") == "dark"
            with page.expect_download() as download:
                button("Export").click()
            assert download.value.suggested_filename.endswith(".csv")
            assert len(download.value.path().read_text(encoding="utf-8-sig").splitlines()) > 1
            page.set_viewport_size({"width": 390, "height": 844})
            button("Open navigation").click()
            page.get_by_role("dialog").get_by_role("button", name="Inventory explorer").click()
            page.get_by_role("heading", name="Inventory explorer", level=1).wait_for()
            assert page.url.endswith("#inventory") and not errors, errors
            file = Path(tmp) / "download.html"
            file.write_bytes(page.request.get(url + "index.html").body())
            assert file.read_bytes() == (release / "index.html").read_bytes()
            page.context.set_offline(True)
            page.goto(file.as_uri() + "#simulator")
            page.locator(".trade").wait_for()
            assert not errors, errors
            page.close()
            print(path, "navigation, refresh, theme, storage, CSV and offline copy passed")
        browser.close()
        server.shutdown()
