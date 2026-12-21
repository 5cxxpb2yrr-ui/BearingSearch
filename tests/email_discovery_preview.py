"""Exercise discovery, email portal handoff, legacy fallback and offline retention with synthetic results."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect
import re
import subprocess

root = Path(__file__).resolve().parents[1]
subprocess.run(["node", "--test", str(root / "search-worker/test.mjs")], check=True)
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        ctx = getattr(p, engine).launch_persistent_context(profile, executable_path=os.getenv("CHROMIUM_EXECUTABLE"),args=['--no-sandbox'], viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        # V6 discovery uses synthetic examples only; no private directory is committed.
        page.click("#discoveryOpenDirectory")
        page.click("#discSettingsTab")
        page.locator("#discImport").set_input_files({"name":"seed.csv","mimeType":"text/csv","buffer":b'manufacturer,source_aliases,verification_status\nExample Automation,Example Alias,unverified\nFixture Brand,Fixture Alias,unverified\n'})
        expect(page.locator("#discImportStatus")).to_contain_text("2 manufacturers")
        page.click("#discIntegrate")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discDirectoryTab")
        page.fill("#discFilter","Example Alias")
        expect(page.locator("#discDirectoryCount")).to_contain_text("2 private manufacturers")
        page.get_by_role("button", name="Browse product families", exact=True).click()
        expect(page.locator("#discMaker")).to_have_value("Example Automation")
        expect(page.locator("#discQuery")).to_have_value("product families catalog")
        page.click("#discSettingsTab")
        page.fill("#discEndpoint","https://gateway.example/search")
        page.fill("#discToken","session-secret-fixture")
        page.click("#discConnect")
        expect(page.locator("#discConnectionStatus")).to_contain_text("Connection saved")
        # Stub the external service only; all IndexedDB and UI flows are real.
        page.evaluate("""() => {
          const nativeFetch=window.fetch.bind(window);
          window.fetch=(url, options)=>{
            if(url!=='https://gateway.example/search')return nativeFetch(url,options);
            const body=JSON.parse(options.body);
            if(body.query!=='Example Automation product families catalog'||options.headers.Authorization!=='Bearer session-secret-fixture')throw Error('Unexpected outbound data');
            return Promise.resolve(new Response(JSON.stringify({results:[{title:'Fixture product catalog',url:'https://example.com/catalog',content:'A synthetic source.'},{title:'Unsafe fixture',url:'javascript:alert(1)',content:'Ignored'}]}),{status:200}));
          };
        }""")
        page.click("#discSearchTab")
        page.click("#discLegacyRun")
        expect(page.locator("#discStatus")).to_contain_text("1 online results")
        expect(page.locator("#discResults")).to_contain_text("Fixture product catalog")
        expect(page.locator("#discResults")).not_to_contain_text("Unsafe fixture")
        # Simulate an already-authenticated top-level portal, never call live Tavily.
        import json
        app_origin=url.rstrip("/")
        fixture_script="""<script>
        const origin=ORIGIN;
        window.addEventListener('message',e=>{
          if(e.origin!==origin||e.source!==window.opener||e.data?.type!=='bearingsearch-query')return;
          const r={query:e.data.query,maker:e.data.maker,domain:e.data.domain,savedAt:Date.now(),results:[{title:'Email fixture result',url:'https://example.com/email',content:'Fixture'}]};
          window.opener.postMessage({type:'bearingsearch-results',id:'wrong-id',record:r},origin);
          window.opener.postMessage({type:'bearingsearch-results',id:e.data.id,record:r},origin);
        });
        window.opener.postMessage({type:'bearingsearch-ready'},origin);
        </script>""".replace("ORIGIN",json.dumps(app_origin))
        ctx.route("https://bearingsearch-discovery-preview.phillipstg.workers.dev/email/",lambda route:route.fulfill(status=200,content_type="text/html",body=fixture_script))
        page.fill("#discQuery","email fixture")
        with page.expect_popup() as popup:
            page.click("#discRun")
        expect(page.locator("#discStatus")).to_contain_text("1 online results")
        expect(page.locator("#discResults")).to_contain_text("Email fixture result")
        popup.value.close()
        page.click("#discSettingsTab")
        page.locator("#discImport").set_input_files({"name":"more.csv","mimeType":"text/csv","buffer":b'manufacturer,source_aliases,verification_status\nExample Automation,New Alias,unverified\nThird Example,,unverified\n'})
        page.click("#discIntegrate")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discDirectoryTab")
        page.fill("#discFilter","New Alias")
        expect(page.locator("#discDirectoryCount")).to_have_text("3 private manufacturers · 1 matching entries")
        page.click("#discSettingsTab")
        with page.expect_download() as download:
            page.click("#discExport")
        import json
        backup=json.loads(Path(download.value.path()).read_text())
        assert len(backup["manufacturers"])==3 and len(backup["searches"])==2
        assert "session-secret-fixture" not in json.dumps(backup)
        page.locator("#discImport").set_input_files({"name":"replacement.csv","mimeType":"text/csv","buffer":b'manufacturer,source_aliases,verification_status\nReplacement Example,,unverified\n'})
        page.once("dialog",lambda d:d.accept())
        page.click("#discOverwrite")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discDirectoryTab")
        page.fill("#discFilter","Replacement")
        expect(page.locator("#discDirectoryCount")).to_have_text("1 private manufacturers · 1 matching entries")
        page.click("#discoveryBack")
        ctx.set_offline(True)
        page.reload()
        page.click("#discoveryOpenHome")
        page.fill("#discQuery","product families catalog")
        page.click("#discSaved")
        expect(page.locator("#discResults")).to_contain_text("Fixture product catalog")
        page.click("#discRun")
        expect(page.locator("#discStatus")).to_contain_text("Offline")
        expect(page.locator("#discResults")).to_contain_text("Fixture product catalog")
        page.click("#discoveryBack")
        ctx.set_offline(False)
        assert not errors, errors
        print("PASS email discovery Chromium fixture")
        ctx.close()
finally:
    server.shutdown()

