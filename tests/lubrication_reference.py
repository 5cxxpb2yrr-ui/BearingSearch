"""Source-oriented lubrication guide, actual mobile entry points and private notes."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
engine=os.getenv("DOCUMENT_TEST_BROWSER","chromium")
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        ctx=getattr(p,engine).launch_persistent_context(profile,viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        external=[];errors=[]
        page.on("request",lambda r:external.append(r.url) if r.url.startswith("https://") else None)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        ctx.set_offline(True)
        page.reload()
        page.click("#home-library")
        page.click("#lubricationOpen")
        expect(page.locator("#lubricationDialog")).to_be_visible()
        expect(page.locator("#lubricationScope")).to_have_value("gear")
        expect(page.locator("#lubricationFamily")).to_have_value("")
        expect(page.locator("#lubricationBody")).to_contain_text("Never infer equivalence")
        expect(page.locator("#lubricationBody a")).to_have_count(2)
        for family,anchor in [("rfk7","17941075979"),("k9","17941078667"),("s","17941080587"),("w","17941082507")]:
            page.select_option("#lubricationFamily",family)
            expect(page.locator("#lubricationBody a")).to_have_count(3)
            expect(page.locator("#lubricationBody a").nth(1)).to_have_attribute("href","https://download.sew-eurodrive.com/download/html/33346739/en-EN/"+anchor+".html")
            expect(page.locator("#lubricationBody")).to_contain_text("OEM quantity")
        page.select_option("#lubricationScope","bearing")
        expect(page.locator("#lubricationFamilyWrap")).to_be_hidden()
        expect(page.locator("#lubricationBody")).to_contain_text("NLGI grade is not an interchange approval")
        expect(page.locator("#lubricationBody a")).to_have_attribute("href","https://www.skf.com/au/products/rolling-bearings/principles-of-rolling-bearing-selection/bearing-selection-process/lubrication/selecting-a-suitable-grease")
        page.select_option("#lubricationScope","seal")
        expect(page.locator("#lubricationBody a")).to_have_count(3)
        expect(page.locator("#lubricationBody")).to_contain_text("not fit or service approval")
        page.click('[data-close-modal="lubricationDialog"]')
        page.click('[data-close-modal="homeGroup-library"]')
        page.click("#home-gearboxes")
        page.click("#gearServiceOpen")
        page.get_by_role("button",name="Lubrication reference",exact=True).click()
        expect(page.locator("#lubricationScope")).to_have_value("gear")
        expect(page.locator("#lubricationFamily")).to_have_value("")
        page.click("#lubricationDialog-home")
        # An exact local seal record supplies context, not an assumed fluid or compound.
        page.fill("#homeQuery","P-16")
        page.locator("#homeQuery").press("Enter")
        page.get_by_role("button",name="View details: JIS B2401 P-16",exact=True).click()
        page.locator("#referenceDetailBody").get_by_role("button",name="Lubrication reference",exact=True).click()
        expect(page.locator("#lubricationContext")).to_contain_text("JIS B2401 P-16")
        expect(page.locator("#lubricationScope")).to_have_value("seal")
        before=page.evaluate("async()=> (await privateNotesTransaction()).length")
        page.click("#lubricationNote")
        expect(page.locator("#equipmentNoteDialog")).to_be_visible()
        expect(page.locator("#equipmentNoteLink")).to_contain_text("JIS B2401 P-16")
        expect(page.locator("#equipmentNoteBody")).to_have_value(__import__("re").compile("Observed/verified result: "))
        assert page.evaluate("async()=> (await privateNotesTransaction()).length")==before
        page.fill("#equipmentNoteBody",page.locator("#equipmentNoteBody").input_value()+"Fixture observation only")
        page.click("#equipmentNoteSave")
        expect(page.locator("#equipmentNoteDialog")).to_be_hidden()
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.component?.id==='oring:jis-p16'&&n.body.includes('Fixture observation only')&&n.body.includes('applerubber.com'))")
        page.click("#lubricationDialog-home")
        page.reload()
        page.wait_for_function("notesReady")
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.component?.id==='oring:jis-p16'&&n.body.includes('Fixture observation only'))")
        assert not external,external
        assert not errors,errors
        print("PASS:",engine,"lubrication reference categories, exact OEM source paths, offline note draft and retained scoped result")
        ctx.close()
finally:
    server.shutdown()
