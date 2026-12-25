# Static hosting after review

The approved site consists of [index.html](../publish/index.html), [NOTICE.md](../publish/NOTICE.md) and [third-party notices](../publish/THIRD_PARTY_NOTICES.txt). Serve these three files together. No build server, secrets, API, rewrite rules or database are required.

## Local preview

From the repository root run `python -m http.server 8000 --bind 127.0.0.1 --directory publish`. Open [the simulator](http://127.0.0.1:8000/#simulator), refresh and navigate back to the overview. Run [the static test](../tests/static.py) for root and subdirectory coverage.

## Optional free GitHub Pages deployment

After publication approval, use a public repository. Create a dedicated Pages branch containing only the contents of `publish/` at its root. Under **Settings → Pages**, select **Deploy from a branch**, that branch and **/(root)**. Save and use the URL GitHub actually reports. The verification workflow never deploys.

For a project site, append `#monitoring` or `#simulator` after the trailing slash. The fragment stays client-side. Check direct navigation and reload, a mobile menu transition, theme persistence and a CSV export on the real origin.

For offline use, download the raw HTML file and open it locally. Include both notices when sharing. Browser storage may differ by origin, profile and file location. Export decisions before moving the file. There is no synchronization service.
