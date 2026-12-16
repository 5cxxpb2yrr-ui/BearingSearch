from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width":320,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.wait_for_selector("#homeView")
        assert page.locator(".tabs button").count() == 5
        for width in (320,390,430,1280):
            page.set_viewport_size({"width":width,"height":844})
            boxes = [b.bounding_box() for b in page.locator(".tabs button").all()]
            assert all(b and b["x"] >= 0 and b["x"] + b["width"] <= width + 1 and b["height"] >= 44 for b in boxes), boxes
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":390,"height":844})
        page.fill("#homeQuery","6205")
        page.locator("#homeForm button").click()
        assert page.locator("#searchView").is_visible()
        assert page.locator("#cards article").count() > 1
        page.locator("#cards button[data-picture]").first.click()
        assert page.locator("#fullSpecs .spec-line").count() == 17
        page.click("#detailFavorite")
        page.click("#closePicture")
        page.locator("#cards button[data-key]").nth(0).click()
        page.locator("#cards button[data-key]").nth(1).click()
        page.click("#compareTab")
        page.click("#saveComparison")
        assert page.locator("#savedView").is_visible()
        assert page.locator("#savedList .library-row").count() == 1
        assert page.locator("#snapshotList .library-row").count() == 1
        assert page.locator("#historyList button").first.inner_text() == "6205"
        page.reload()
        page.click("#savedTab")
        assert page.locator("#savedList .library-row").count() == 1
        assert page.locator("#snapshotList .library-row").count() == 1
        assert page.locator("#navCompareCount").inner_text() == "2"
        page.locator("#snapshotList button").first.click()
        assert page.locator("#compareView").is_visible()
        page.click("#homeTab")
        page.click("#scanOpen")
        page.locator("#photoInput").set_input_files({"name":"sample.svg","mimeType":"image/svg+xml","buffer":b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><text x="10" y="40">6205</text></svg>'})
        page.wait_for_selector("#photoPreview")
        page.fill("#markingText","6205")
        assert page.locator("#scanCandidates button").count() > 0
        page.locator("#scanForm button[type=submit]").click()
        assert page.locator("#query").input_value() == "6205"
        page.click("#searchTab")
        page.click("#reset")
        assert "185 of 185" in page.locator("#count").inner_text()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        ctx.set_offline(True)
        page.reload()
        page.wait_for_selector("#homeView")
        page.click("#savedTab")
        assert page.locator("#savedList .library-row").count() == 1
        page.click("#searchTab")
        assert "185 of 185" in page.locator("#count").inner_text()
        assert not errors, errors
        print("PASS: navigation, details, favorites, comparisons, history, photo confirmation, persistent storage and offline reload")
        browser.close()
finally:
    server.shutdown()
    server.server_close()
