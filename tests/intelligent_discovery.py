"""Local-only discovery fixture; no live provider calls."""
import json, os
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect
import time

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        ctx = getattr(p, engine).launch_persistent_context(profile, executable_path=os.getenv("CHROMIUM_EXECUTABLE"), args=['--no-sandbox'] if engine=="chromium" else [], viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        page.click("#discoveryOpenDirectory")
        page.click("#discSettingsTab")
        fixture = {"format":"bearingsearch.discovery.v1","manufacturers":[],"searches":[{"query":"ZX-6205","maker":"Fixture Industrial","domain":"fixture.example","savedAt":int(time.time()*1000),"results":[{"title":"Distributor ZX-6205","url":"https://seller.example/part","content":"Bore 25 mm; Bore 30 mm; Width 15–20 mm."},{"title":"Fixture ZX-6205","url":"https://fixture.example/part","content":"Bore 25 mm; Outside diameter 52 mm; Width 15 mm; Dynamic rating 12 kN."}]}]}
        page.locator("#discImport").set_input_files({"name":"search.json","mimeType":"application/json","buffer":json.dumps(fixture).encode()})
        expect(page.locator("#discImportStatus")).to_contain_text("1 searches")
        page.click("#discIntegrate")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discSearchTab")
        page.fill("#discQuery","ZX-6205")
        page.click("#discSaved")
        expect(page.locator("#discResults a").first).to_have_text("Fixture ZX-6205")
        page.get_by_role("button",name="Review specifications",exact=True).first.click()
        page.select_option("#discReviewModule","bearings")
        page.click("#discExtract")
        expect(page.locator("#discReviewFields input")).to_have_count(4)
        page.click("#discReviewSave")
        expect(page.locator("#discReviewStatus")).to_contain_text("Select specifications")
        for field in page.locator("#discReviewFields input").all():
            field.check()
        expect(page.locator("#discReviewMatches")).to_contain_text("Local comparison leads")
        expect(page.locator("#discReviewMatches .product-image-preview").first).to_be_visible()
        page.locator("#discReviewConfirm").check()
        page.click("#discReviewSave")
        expect(page.locator("#discReviewStatus")).to_contain_text("Saved locally")
        refs=page.evaluate("JSON.parse(localStorage.getItem('bearingsearch.workspace.v1')).references")
        assert len(refs)==1 and len(refs[0]["specs"])==4 and refs[0]["provenance"]=="user-imported / unverified", refs
        page.locator("#discReviewConfirm").check()
        page.click("#discReviewSave")
        expect(page.locator("#discReviewStatus")).to_contain_text("Duplicate reference")
        page.click("#discReviewBack")
        page.get_by_role("button",name="Review specifications",exact=True).last.click()
        page.select_option("#discReviewModule","bearings")
        page.click("#discExtract")
        expect(page.locator("#discReviewFields input")).to_have_count(2)
        expect(page.locator("#discReviewFields")).to_contain_text("conflicting values")
        page.click("#discReviewBack")
        ctx.set_offline(True)
        page.reload()
        page.click("#discoveryOpenDirectory")
        page.click("#discSearchTab")
        page.fill("#discQuery","ZX-6205")
        page.click("#discSaved")
        expect(page.locator("#discResults")).to_contain_text("Fixture ZX-6205")
        page.get_by_role("button",name="Review specifications",exact=True).first.click()
        page.select_option("#discReviewModule","bearings")
        page.click("#discExtract")
        expect(page.locator("#discReviewMatches")).to_contain_text("Exact reference already exists")
        expect(page.locator("#discReviewMatches .visual-reference-card").first).to_be_visible()
        assert not errors, errors
        ctx.close()
finally:
    server.shutdown()
