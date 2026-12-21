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
        ctx = getattr(p, engine).launch_persistent_context(profile, executable_path=os.getenv("CHROMIUM_EXECUTABLE"),args=['--no-sandbox'] if engine=="chromium" else [], viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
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
        # Render the actual portal with synthetic transport, not a mocked UI.
        # No live Access login, customer data, or Tavily calls are used in CI.
        import json
        app_origin=url.rstrip("/")
        portal_origin="https://bearingsearch-discovery-preview.phillipstg.workers.dev"
        portal_code="""import {portal} from './search-worker/portal.mjs';
        const response=portal(process.argv[1]);
        console.log(JSON.stringify({body:await response.text(),headers:Object.fromEntries(response.headers)}));"""
        portal_response=json.loads(subprocess.check_output(["node","--input-type=module","-e",portal_code,app_origin],cwd=root,text=True))
        def mock_search(route):
            body=route.request.post_data_json
            assert body["query"] in ["Example Automation email fixture","Standalone fallback"]
            assert body["domain"]==""
            route.fulfill(status=200,json={"results":[{"title":"Email fixture result" if body["query"].endswith("email fixture") else "Fallback fixture result","url":"https://example.com/email","content":"Fixture"}]})
        ctx.route(portal_origin+"/email/",lambda route:route.fulfill(status=200,headers=portal_response["headers"],body=portal_response["body"]))
        ctx.route(portal_origin+"/email/search",mock_search)
        page.fill("#discQuery","email fixture")
        with page.expect_popup() as popup:
            page.click("#discRun")
        search_page=popup.value
        expect(search_page.locator("#query")).to_have_value("email fixture")
        expect(search_page.locator("#maker")).to_have_value("Example Automation")
        search_page.locator("#run").click()
        expect(search_page.locator("#results")).to_contain_text("Email fixture result")
        expect(page.locator("#discStatus")).to_contain_text("1 online results")
        expect(page.locator("#discResults")).to_contain_text("Email fixture result")
        search_page.close()
        # A standalone portal without an opener must still offer a valid backup.
        isolated=ctx.new_page()
        isolated.goto(portal_origin+"/email/")
        isolated.fill("#query","Standalone fallback")
        isolated.locator("#run").click()
        expect(isolated.locator("#results")).to_contain_text("Fallback fixture result")
        with isolated.expect_download() as file_download:
            isolated.locator("#save").click()
        imported=Path(file_download.value.path()).read_bytes()
        isolated.close()
        page.click("#discSettingsTab")
        page.locator("#discImport").set_input_files({"name":"fallback.json","mimeType":"application/json","buffer":imported})
        expect(page.locator("#discImportStatus")).to_contain_text("1 searches")
        page.click("#discIntegrate")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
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
        assert len(backup["manufacturers"])==3 and len(backup["searches"])==3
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
        page.fill("#discQuery","email fixture")
        page.click("#discSaved")
        expect(page.locator("#discResults")).to_contain_text("Email fixture result")
        page.fill("#discQuery","Standalone fallback")
        page.click("#discSaved")
        expect(page.locator("#discResults")).to_contain_text("Fallback fixture result")
        page.click("#discoveryBack")
        ctx.set_offline(False)
        assert not errors, errors
        # Simulate the production hostname locally: no network requests to production.
        # This fixture also confirms that stale preview preferences cannot enable legacy access.
        prod = getattr(p, engine).launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"),args=['--no-sandbox'] if engine=="chromium" else [])
        prod_ctx=prod.new_context(service_workers="block", viewport={"width":390,"height":844}, is_mobile=True,has_touch=True)
        production_url="https://5cxxpb2yrr-ui.github.io/BearingSearch/"
        production_portal="https://bearingsearch-discovery.phillipstg.workers.dev/email/"
        prod_ctx.route("**/*",lambda route:route.fulfill(status=200,content_type="text/html",body=(root/"index.html").read_text()) if route.request.url==production_url else route.abort())
        prod_ctx.add_init_script("""localStorage.setItem('bearingsearch.discovery.endpoint','https://gateway.example/search');
        localStorage.setItem('bearingsearch.discovery.auto','true');
        window.open=(url)=>{window.__portalFixture=url;return null;};""")
        prod_page=prod_ctx.new_page()
        prod_page.goto(production_url)
        prod_page.click("#discoveryOpenHome")
        expect(prod_page.locator("#discLegacyRun")).to_be_hidden()
        prod_page.fill("#discQuery","production fixture")
        prod_page.click("#discRun")
        assert prod_page.evaluate("window.__portalFixture")==production_portal
        prod_page.click("#discSettingsTab")
        expect(prod_page.locator("#discEmailPortal")).to_have_attribute("href",production_portal)
        expect(prod_page.locator("#discLegacySettings")).to_be_hidden()
        prod_ctx.close()
        prod.close()
        print(f"PASS email discovery {engine} fixture")
        ctx.close()
finally:
    server.shutdown()

