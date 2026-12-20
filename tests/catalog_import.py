"""Manufacturer catalog import: real UI, no external requests, Chromium and WebKit."""
import json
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
csv = ('Manufacturer,Part number,Description,Source URL,Rating (kN),Code\r\n'
       'Fixture,QA-CAT-A,"Quoted, multiline\nvalue",https://example.org/catalog,12.5,0001\r\n'
       'Fixture,QA-CAT-B,Second,https://example.org/catalog,2,0002\r\n'
       'NTN,UCP205-100D1,Built-in,https://example.org/catalog,3,0003\r\n'
       'fixture,qa-cat-a,Repeated,https://example.org/catalog,9,0004\r\n'
       'Fixture,QA-CAT-BAD,Invalid value,https://example.org/catalog,not a number,0005')
html = '''<!doctype html><html><body>
<table><tr><th colspan="2">Complex header</th></tr><tr><td>A</td><td>B</td></tr></table>
<table><tr><th>Part number</th><th>Source URL</th><th>Output</th></tr>
<tr><td>QA-HTML</td><td><a href="https://example.org/html-catalog">View</a></td><td>PNP<script>window.badCatalog=true</script><img src="https://example.org/unused.png"></td></tr>
</table></body></html>'''
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        engine = os.getenv("DOCUMENT_TEST_BROWSER","chromium")
        ctx = getattr(p, engine).launch_persistent_context(profile, viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        errors=[];external=[]
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.on("request",lambda request:external.append(request.url) if request.url.startswith("https://example.org") else None)
        page.goto(url)
        page.evaluate("document.querySelector('#importOpen').click()")
        expect(page.locator("#importDialog")).to_be_visible()
        def review():
            page.click("#importReview")
        def prepare():
            page.click("#importPrepare")
            expect(page.locator("#catalogMapping")).to_be_visible()
        def fill(text,format="auto"):
            page.select_option("#importFormat",format)
            page.fill("#importText",text)
        def count(n):
            assert page.evaluate("workspace.references.length")==n
        fill('Part number,Manufacturer\nABC') # malformed row cannot shift columns
        page.select_option("#importFormat","csv")
        page.click("#importPrepare")
        expect(page.locator("#importResult")).to_contain_text("Import rejected")
        expect(page.locator("#importApply")).to_be_disabled()
        fill(csv)
        prepare()
        assert page.input_value("#catalogPartCol")=="1"
        assert page.input_value("#catalogMakerCol")=="0"
        assert page.input_value("#catalogSourceCol")=="3"
        page.locator('[data-column="4"] .catalog-spec-type').select_option("number")
        review()
        expect(page.locator("#importResult")).to_contain_text("2 new references selected")
        expect(page.locator("#importResult")).to_contain_text("Duplicate or built-in")
        expect(page.locator("#importResult")).to_contain_text("Duplicate in this table")
        expect(page.locator("#importResult")).to_contain_text("Expected plain numeric value")
        expect(page.locator("#importApply")).to_be_disabled()
        page.get_by_label("Exclude 3 duplicate/invalid rows; import selected valid rows only").check()
        page.get_by_label("Include row 3 · Fixture QA-CAT-B").uncheck()
        expect(page.locator("#importResult")).to_contain_text("1 new references selected")
        expect(page.locator("#importApply")).to_be_enabled()
        # Mapping edits invalidate a prior acceptance.
        page.locator('[data-column="4"] .catalog-spec-unit').fill("kN")
        # Make a real change, not a no-op browser fill.
        page.locator('[data-column="4"] .catalog-spec-name').fill("Rated load")
        expect(page.locator("#importApply")).to_be_disabled()
        count(0)
        review()
        page.get_by_label("Exclude 3 duplicate/invalid rows; import selected valid rows only").check()
        page.get_by_label("Include row 3 · Fixture QA-CAT-B").uncheck()
        page.click("#importApply")
        expect(page.locator("#importResult")).to_contain_text("1 references imported locally")
        count(1)
        data=page.evaluate("workspace.references[0]")
        assert data["summary"]=="Quoted, multiline\nvalue"
        assert [v["value"] for v in data["specs"]]==[12.5,"0001"], data
        assert data["specs"][0]["unit"]=="kN" and data["provenance"]=="user-imported / unverified"
        # Tabular paste with defaults and leading-zero part number.
        fill("Part No\tBore (mm)\n0007\t15.25")
        prepare()
        page.fill("#catalogMaker","Fixture")
        page.fill("#catalogSource","https://example.org/table")
        page.locator('[data-column="1"] .catalog-spec-type').select_option("number")
        review()
        expect(page.locator("#importApply")).to_be_enabled()
        page.click("#importApply")
        count(2)
        assert page.evaluate("workspace.references[1].designation")=="0007"
        # HTML table selection; original markup remains inert.
        page.locator("#importFile").set_input_files({"name":"catalog.html","mimeType":"text/html","buffer":html.encode()})
        expect(page.locator("#importInputStatus")).to_contain_text("Loaded catalog.html")
        prepare()
        expect(page.locator("#catalogTableLabel")).to_be_visible()
        page.select_option("#catalogTable","0")
        expect(page.locator("#catalogShape")).to_contain_text("Merged or nested cells")
        expect(page.locator("#importApply")).to_be_disabled()
        page.select_option("#catalogTable","1")
        page.select_option("#catalogModule","sensors")
        page.fill("#catalogMaker","Fixture")
        page.fill("#catalogSource","")
        review()
        expect(page.locator("#importApply")).to_be_enabled()
        page.click("#importApply")
        count(3)
        assert page.evaluate("workspace.references[2].sources[0].url")=="https://example.org/html-catalog"
        assert page.evaluate("workspace.references[2].specs[0].value")=="PNP"
        assert page.evaluate("window.badCatalog") is None
        assert not external, external
        assert page.eval_on_selector("#importDialog","d=>d.scrollWidth<=d.clientWidth+1")
        # Portable JSON export, persisted references and imported-only search.
        with page.expect_download() as d:
            page.click("#importExport")
        exported=json.loads(d.value.path().read_text())
        assert exported["schema"]==1 and len(exported["records"])==3
        assert len(page.evaluate("backupPayload().workspace.references"))==3
        page.click("#importBrowse")
        expect(page.locator("#universalImported")).to_be_checked()
        expect(page.locator("#universalCount")).to_have_text("3 references")
        page.fill("#universalQuery","QA-CAT-A")
        expect(page.locator("#universalResults")).to_contain_text("Fixture QA-CAT-A")
        page.evaluate("async()=>{await navigator.serviceWorker.ready;}")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.reload()
        count(3)
        page.evaluate("openUniversal()")
        page.click("#lookupToolsOpen")
        page.check("#universalImported")
        page.get_by_role("button",name="Show results",exact=True).click()
        page.fill("#universalQuery","QA-HTML")
        expect(page.locator("#universalResults")).to_contain_text("Fixture QA-HTML")
        page.locator("#universalResults button[aria-label^='View details']").first.click()
        expect(page.locator("#referenceDetailBody")).to_contain_text("PNP")
        assert not errors, errors
        print("PASS:",engine,"CSV quote handling, row validation, duplicates, explicit selection, TSV mapping, leading zero, safe HTML table selection, export, backup, offline search")
        ctx.close()
finally:
    server.shutdown()
