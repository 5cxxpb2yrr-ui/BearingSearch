"""Mobile/desktop visual contract for the industrial UI; no external services."""
import os
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        ctx = getattr(p, engine).launch_persistent_context(profile, viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        expect(page.locator("#homeQuery")).to_be_visible()
        assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(11, 15, 20)"
        assert page.locator(".tabs button").count() == 5
        for size in (320, 390, 430, 1280):
            page.set_viewport_size({"width": size, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"Home overflow at {size}"
            for selector in ("#homeQuery", "#home-library", "#home-workspace", ".tabs button"):
                assert page.locator(selector).first.bounding_box()["height"] >= 44, selector
        page.set_viewport_size({"width":390,"height":844})
        for id in ("bore","od","width"):
            expect(page.locator("#"+id)).to_have_attribute("inputmode","decimal")
        page.locator("#homeQuery").fill("Omron E2E-X2F1 2M")
        page.locator("#homeQuery").press("Enter")
        expect(page.locator("#universalSuggestedDecode")).to_be_visible()
        expect(page.locator("#universalResults .badge--verified").first).to_be_visible()
        page.locator("#universalSuggestedDecode").click()
        result = page.locator("#componentDecodeResult")
        expect(result.locator(".badge--verified")).to_contain_text("Exact offline catalog match")
        expect(result.locator(".segment-token").first).to_be_visible()
        page.locator("#componentDecodePart").fill("E2E-X2F1 5M")
        page.locator("#componentDecodeRun").click()
        expect(result.locator(".badge--caution")).to_contain_text("Partial identification")
        expect(result.locator(".decoder-unresolved")).to_contain_text("5M")
        assert result.evaluate("(el)=>el.scrollWidth <= el.clientWidth+1")
        page.locator('#componentDecodeDialog [data-close-modal]').click()
        page.locator('#universalClose').click()
        page.locator("#home-workspace").click()
        expect(page.locator("#workspaceStorageMeter")).to_be_visible()
        expect(page.locator("#workspaceStorageMeter")).to_have_attribute("aria-valuenow","0")
        expect(page.locator("#workspaceImportMeterText")).to_contain_text("0 / 500 records")
        page.locator("#offlineCenterWorkspace").click()
        expect(page.locator("#offlineStorageMeter")).to_be_visible()
        expect(page.locator("#offlineStorageMeter")).to_have_attribute("aria-valuemax","75")
        expect(page.locator("#offlineImportMeter")).to_have_attribute("aria-valuemax","500")
        page.evaluate("updateQuota($('offlineStorageMeter'),60,75,'MB')")
        expect(page.locator("#offlineStorageMeter")).to_have_class("quota-meter is-warn")
        page.evaluate("updateQuota($('offlineStorageMeter'),72,75,'MB')")
        expect(page.locator("#offlineStorageMeter")).to_have_class("quota-meter is-full")
        page.evaluate("updateQuota($('offlineStorageMeter'),0,75,'MB')")
        expect(page.locator("#offlineStorageMeter")).to_have_class("quota-meter")
        assert not errors, errors
        ctx.close()
        print(f"UI polish contract passed on {engine}")
finally:
    server.shutdown()
