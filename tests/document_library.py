"""V5.6 document library: test the old database upgrade and offline workflow."""
import base64
import json
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
a = dict(id="migration-a", title="Test component A", manufacturer="Test", designation="A", sources=[])
b = dict(id="migration-b", title="Test component B", manufacturer="Test", designation="B", sources=[])
old_html = b"<!doctype html><html><h1>Legacy specification</h1><script>throw Error('unsafe')</script></html>"
png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC")
pdf = b"%PDF-1.4\n%%EOF\n"  # signature fixture, not a renderable PDF; real PDF path covered in Chromium regression
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
        ctx = getattr(p, engine).launch_persistent_context(profile, viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Seed a genuine v1 database before application startup opens v3.
        page.route(url, lambda route: route.fulfill(status=200, content_type="text/html", body="<html></html>"))
        page.goto(url)
        page.unroute(url)
        page.evaluate("""async ({item,html})=>{
          const key=JSON.stringify([item.id||"gear",item.title,item.manufacturer,item.designation,item.sources.map(s=>s.url)]);
          await new Promise((resolve,reject)=>{
            const req=indexedDB.open('bearingsearch.componentFiles',1);
            req.onupgradeneeded=()=>req.result.createObjectStore('pdfs');
            req.onerror=()=>reject(req.error);
            req.onsuccess=()=>{
              const db=req.result, tx=db.transaction('pdfs','readwrite');
              tx.objectStore('pdfs').put({name:'legacy.html',blob:new Blob([html],{type:'text/html'})},key);
              tx.oncomplete=()=>{db.close();resolve();};tx.onabort=()=>reject(tx.error);
            };
          });
        }""", {"item":a,"html":old_html.decode()})
        page.goto(url)
        def show(item):
            page.evaluate("item=>openComponentSources(item)", item)
            page.locator(".spec-files > details > summary").click()
        def close():
            page.click('[data-close-modal="componentSources"]')
            expect(page.locator("#componentSourceBody")).to_be_empty()
        def count(n):
            page.wait_for_function("async n=>(await documentTransaction()).length===n", arg=n)
        show(a)
        expect(page.get_by_text("legacy.html",exact=True)).to_be_visible()
        assert page.evaluate("async()=> (await documentTransaction())[0].blob.text()") == old_html.decode()
        page.locator(".spec-files input[type=file]").set_input_files([
            {"name":"drawing.png","mimeType":"image/png","buffer":png},
            {"name":"catalog.pdf","mimeType":"application/pdf","buffer":pdf}
        ])
        expect(page.get_by_text("drawing.png",exact=True)).to_be_visible()
        count(3)
        page.get_by_role("button",name="View attachments",exact=True).click()
        expect(page.frame_locator("#attachmentBody iframe").locator("h1")).to_have_text("Legacy specification")
        assert page.locator("#attachmentBody iframe").get_attribute("sandbox") == ""
        page.click("#attachmentNext")
        expect(page.locator("#attachmentBody img")).to_be_visible()
        page.click("#attachmentZoomIn")
        expect(page.locator("#attachmentZoom")).to_have_text("125%")
        page.click("#attachmentFull")
        assert page.eval_on_selector("#attachmentViewer","d=>d.scrollWidth<=d.clientWidth+1")
        page.click("#attachmentPrev")
        expect(page.frame_locator("#attachmentBody iframe").locator("h1")).to_have_text("Legacy specification")
        page.click('[data-close-modal="attachmentViewer"]')
        page.locator(".document-row").filter(has_text="catalog.pdf").locator("summary").click()
        edit = page.locator(".document-row").filter(has_text="catalog.pdf")
        edit.get_by_role("textbox",name="Document name").fill("shared.pdf")
        edit.get_by_role("button",name="Choose Category:",exact=False).click()
        page.locator("#optionPickerList button").filter(has_text="Catalog").click()
        edit.get_by_role("button",name="Save details").click()
        expect(page.locator("#componentSources").get_by_text("shared.pdf",exact=True)).to_be_visible()
        close()
        show(b)
        expect(page.get_by_text("No attachment saved.",exact=True)).to_be_visible()
        page.get_by_role("button",name="Choose Link an existing library document:",exact=False).click()
        page.locator("#optionPickerList button").filter(has_text="shared.pdf · Test component A").click()
        page.get_by_role("button",name="Link selected document").click()
        expect(page.locator("#componentSources").get_by_text("shared.pdf",exact=True)).to_be_visible()
        count(3)
        assert page.evaluate("async()=> (await documentTransaction()).find(d=>d.name==='shared.pdf').links.length") == 2
        close()
        page.evaluate("async()=>{await navigator.serviceWorker.ready;}")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.reload()
        show(a)
        expect(page.locator("#componentSources").get_by_text("shared.pdf",exact=True)).to_be_visible()
        page.get_by_role("button",name="View legacy.html",exact=True).click()
        expect(page.frame_locator("#attachmentBody iframe").locator("h1")).to_have_text("Legacy specification")
        page.click('[data-close-modal="attachmentViewer"]')
        close()
        page.evaluate("document.querySelector('#backupOpen').click()")
        backup = page.evaluate("fullBackupPayload()")
        assert backup["schema"] == 2 and len(backup["documents"]) == 3
        assert base64.b64decode(next(d["data"] for d in backup["documents"] if d["name"]=="drawing.png")) == png
        invalid=json.loads(json.dumps(backup))
        invalid["documents"][0]["data"]="not base64!"
        page.locator("#backupFile").set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":json.dumps(invalid).encode()})
        expect(page.locator("#backupReview")).to_contain_text("Restore rejected")
        expect(page.locator("#backupApply")).to_be_disabled()
        count(3)
        page.click("#backupClose")
        show(b)
        expect(page.locator("#componentSources").get_by_text("shared.pdf",exact=True)).to_be_visible()
        page.once("dialog",lambda dialog:dialog.accept())
        page.get_by_role("button",name="Remove PDF",exact=True).click()
        expect(page.get_by_text("No attachment saved.",exact=True)).to_be_visible()
        count(3)
        close()
        page.evaluate("document.querySelector('#backupOpen').click()")
        page.locator("#backupFile").set_input_files({"name":"library.json","mimeType":"application/json","buffer":json.dumps(backup).encode()})
        expect(page.locator("#backupConfirm")).to_be_enabled()
        expect(page.locator("#backupReview")).to_contain_text("Offline documents: 3 → 3")
        page.check("#backupConfirm")
        page.click("#backupApply")
        expect(page.locator("#backupStatus")).to_contain_text("Reviewed backup restored")
        assert page.evaluate("async()=> (await documentTransaction()).find(d=>d.name==='shared.pdf').links.length") == 2
        # Large offline catalog: original bytes > 29 MB on an actual O-ring record.
        import hashlib
        page.click("#backupClose")
        oring=page.evaluate("oringReferences().find(r=>r.id==='oring:jis-p16')")
        show(oring)
        # Valid one-page PDF with an unreferenced large stream; no proprietary data.
        content=b"q Q"
        objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>",b"<< /Length 3 >>\nstream\n"+content+b"\nendstream",b"<< /Length 31000000 >>\nstream\n"+b" "*31000000+b"\nendstream"]
        large=bytearray(b"%PDF-1.4\n"); offsets=[0]
        for i,obj in enumerate(objects,1):
            offsets.append(len(large));large.extend(str(i).encode()+b" 0 obj\n"+obj+b"\nendobj\n")
        start=len(large);large.extend(b"xref\n0 6\n0000000000 65535 f \n"+b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets[1:])+b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(start).encode()+b"\n%%EOF\n")
        large_path=Path(profile)/"synthetic-large-oring.pdf";large_path.write_bytes(large)
        page.locator(".spec-files input[type=file]").set_input_files(large_path)
        expect(page.get_by_text("synthetic-large-oring.pdf",exact=True)).to_be_visible(timeout=60000)
        count(4)
        digest=hashlib.sha256(large).hexdigest()
        assert page.evaluate("async()=>{const d=(await documentTransaction()).find(d=>d.name==='synthetic-large-oring.pdf');return [d.blob.size,await knowledgeHash(d.blob)]}")==[len(large),digest]
        close()
        page.reload()
        show(oring)
        expect(page.get_by_text("synthetic-large-oring.pdf",exact=True)).to_be_visible()
        close()
        page.evaluate("document.querySelector('#backupOpen').click()")
        with page.expect_download(timeout=60000) as dl:
            page.click("#backupBinaryExport")
        binary=Path(dl.value.path())
        binary_bytes=binary.read_bytes()
        assert binary_bytes.startswith(b"BSLIB01\n")
        corrupt=Path(profile)/"corrupt.bsbackup"
        corrupt.write_bytes(binary_bytes[:-1]+bytes([binary_bytes[-1]^1]))
        page.locator("#backupFile").set_input_files(corrupt)
        expect(page.locator("#backupReview")).to_contain_text("Document integrity check failed",timeout=60000)
        expect(page.locator("#backupApply")).to_be_disabled()
        page.locator("#backupFile").set_input_files(binary)
        expect(page.locator("#backupConfirm")).to_be_enabled(timeout=60000)
        expect(page.locator("#backupReview")).to_contain_text("Offline documents: 4 → 4")
        page.check("#backupConfirm")
        page.click("#backupApply")
        expect(page.locator("#backupStatus")).to_contain_text("Reviewed backup restored",timeout=90000)
        assert page.evaluate("async()=>{const d=(await documentTransaction()).find(d=>d.name==='synthetic-large-oring.pdf');return [d.blob.size,await knowledgeHash(d.blob)]}")==[len(large),digest]
        # A multi-file library over the old 75 MB boundary automatically uses binary backup.
        page.click("#backupClose")
        show(oring)
        extra=Path(profile)/"synthetic-large-catalog-2.pdf";extra.write_bytes(large)
        extra2=Path(profile)/"synthetic-large-catalog-3.pdf";extra2.write_bytes(large)
        page.locator(".spec-files input[type=file]").set_input_files([extra,extra2])
        count(6)
        close()
        page.evaluate("document.querySelector('#backupOpen').click()")
        with page.expect_download(timeout=90000) as auto_dl:
            page.click("#backupExport")
        assert auto_dl.value.suggested_filename.endswith(".bsbackup")
        assert Path(auto_dl.value.path()).stat().st_size>93_000_000
        assert not errors, errors
        print("PASS:",engine,"legacy migration, multi-upload, safe HTML, image viewer, shared catalog, offline reload, unlink, validated backup restore")
        ctx.close()
finally:
    server.shutdown()
