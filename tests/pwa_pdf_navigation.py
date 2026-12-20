"""Install/update flow, modal Home, Sumitomo and offline PDF import."""
import os, shutil, time, tempfile, json
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
engine=os.getenv("DOCUMENT_TEST_BROWSER","chromium")
def pdf_fixture(pages):
    # Minimal valid text-only PDF with independent positioned text runs.
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",None,b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids=[]
    for runs in pages:
        page=len(objs)+1;stream=page+1;kids.append(f"{page} 0 R")
        cmds=[]
        for x,y,value in runs:
            value=value.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
            cmds.append(f"BT /F1 12 Tf 1 0 0 1 {x} {y} Tm ({value}) Tj ET")
        data="\n".join(cmds).encode()
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {stream} 0 R >>".encode())
        objs.append(f"<< /Length {len(data)} >>\nstream\n".encode()+data+b"\nendstream")
    objs[1]=f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    output=bytearray(b"%PDF-1.4\n");offsets=[0]
    for n,obj in enumerate(objs,1):
        offsets.append(len(output));output.extend(f"{n} 0 obj\n".encode()+obj+b"\nendobj\n")
    xref=len(output);output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(output)
pdf=pdf_fixture([
 [(40,740,"Manufacturer"),(200,740,"Part number"),(350,740,"Rating (kN)"),
  (40,710,"Fixture"),(200,710,"QA-PDF-A"),(350,710,"12.5"),
  (40,680,"Fixture"),(200,680,"QA-PDF-B"),(350,680,"7.2")],
 [(40,740,"Voltage: 460 V"),(40,710,"Enclosure: TEFC")],
 []
])

with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as profile:
    site=Path(tmp)
    for f in ("index.html","sw.js","manifest.webmanifest","icon.svg","icon-180.png","icon-192.png","icon-512.png"):
        shutil.copy(root/f,site/f)
    shutil.copytree(root/"vendor",site/"vendor")
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(site)))
    Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as p:
            ctx=getattr(p,engine).launch_persistent_context(profile,viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            errors=[];external=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:external.append(r.url) if r.url.startswith("https://") else None)
            page.goto(url);expect(page.locator("#homeQuery")).to_be_visible()
            page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
            # Install help is always reachable, even without a native install prompt.
            page.evaluate("installPrompt=null")
            page.locator("#installApp").click()
            expect(page.locator("#installHelpDialog")).to_contain_text("Add to Home Screen")
            expect(page.locator("#installHelpDialog")).to_contain_text("Edit Actions")
            page.locator("#installHelpDialog-home").click()
            expect(page.locator("#homeView")).to_be_visible()
            assert page.locator("dialog[open]").count()==0
            assert page.evaluate("Array.from(document.querySelectorAll('dialog.bearing-dialog')).every(d=>d.querySelector(':scope > .row:first-child > .modal-home'))")
            # Sumitomo model records and separate family sources, no induction tool for HPS.
            page.locator("#home-motors").click()
            page.locator("#sumitomoMotorOpen").click()
            expect(page.locator("#motorCount")).to_have_text("10 of 10 references")
            page.locator("#motorQuery").fill("AEPY6188-07P2")
            expect(page.locator("#motorCount")).to_have_text("1 of 10 references")
            page.locator("#motorResults button[aria-label^='View details']").first.click()
            expect(page.locator("#referenceDetailBody")).to_contain_text("VFD required")
            expect(page.locator("#referenceDetailBody")).to_contain_text("0.75 kW")
            expect(page.locator("#referenceDetailBody").get_by_role("button",name="Motor calculations")).to_have_count(0)
            page.locator("#referenceDetailBody").get_by_role("button",name="Open in part builder").click()
            expect(page.locator("#orderFamily")).to_have_value("sumitomoMotor")
            expect(page.locator("#orderNumber")).to_have_text("AEPY6188-07P2")
            page.locator('[data-close-modal="orderDialog"]').click()
            page.locator("#referenceDetailBody .component-references").click()
            for width in (320,390,1280):
                page.set_viewport_size({"width":width,"height":844})
                assert page.locator("#componentSources").evaluate("el=>el.scrollWidth<=el.clientWidth+1"),width
                assert page.locator("#componentSources-home").bounding_box()["height"]>=44
            page.locator("#componentSources-home").click()
            assert page.locator("dialog[open]").count()==0
            expect(page.locator("#homeView")).to_be_visible()
            page.set_viewport_size({"width":390,"height":844})
            page.locator("#home-motors").click();page.locator("#sumitomoMotorOpen").click()
            page.locator("#motorQuery").fill("IE3")
            expect(page.locator("#motorCount")).to_have_text("2 of 10 references")
            page.locator("#motorDialog-home").click()
            # PDF parser and worker must be available from the service-worker cache.
            assert page.evaluate("async()=>!!(await caches.match('vendor/pdfjs-5.6.205/pdf.min.mjs'))&&!!(await caches.match('vendor/pdfjs-5.6.205/pdf.worker.min.mjs'))")
            ctx.set_offline(True)
            page.locator("#home-library").click();page.locator("#importOpen").click()
            def select_pdf(first,last):
                page.locator("#importFile").set_input_files([])
                page.locator("#importFile").set_input_files({"name":"fixture.pdf","mimeType":"application/pdf","buffer":pdf})
                expect(page.locator("#pdfImportPanel")).to_be_visible()
                page.locator("#pdfFirstPage").fill(str(first));page.locator("#pdfLastPage").fill(str(last))
                page.locator("#pdfExtract").click()
            select_pdf(1,1)
            expect(page.locator("#pdfExtractStatus")).to_contain_text("Extracted 3 approximate rows",timeout=60000)
            expect(page.locator("#importText")).to_have_value("Manufacturer\tPart number\tRating (kN)\nFixture\tQA-PDF-A\t12.5\nFixture\tQA-PDF-B\t7.2")
            assert page.evaluate("workspace.references.length")==0
            page.locator("#importPrepare").click()
            expect(page.locator("#catalogMapping")).to_be_visible()
            page.locator("#catalogSource").fill("https://example.org/fixture-catalog.pdf")
            page.locator('[data-column="2"] .catalog-spec-type').select_option("number")
            page.locator("#importReview").click()
            expect(page.locator("#importApply")).to_be_enabled()
            page.locator("#importApply").click()
            assert page.evaluate("workspace.references.length")==2
            assert page.evaluate("workspace.references[0].specs[0].value")==12.5
            select_pdf(2,2)
            expect(page.locator("#pdfExtractStatus")).to_contain_text("Extracted 2 approximate rows",timeout=60000)
            page.locator("#pdfDraftDetails summary").click()
            page.locator("#pdfDraftModule").select_option("motors")
            page.locator("#pdfDraftMaker").fill("Fixture")
            page.locator("#pdfDraftPart").fill("QA-PDF-MOTOR")
            page.locator("#pdfDraftSource").fill("https://example.org/motor.pdf")
            page.locator("#pdfDraftCreate").click()
            expect(page.locator("#pdfExtractStatus")).to_contain_text("Created editable JSON with 2 proposed fields")
            page.locator("#importReview").click()
            expect(page.locator("#importApply")).to_be_enabled()
            page.locator("#importApply").click()
            assert page.evaluate("workspace.references.length")==3
            assert page.evaluate("workspace.references[2].specs[0].value")=="460 V"
            select_pdf(3,3)
            expect(page.locator("#pdfExtractStatus")).to_contain_text("No readable text",timeout=60000)
            expect(page.locator("#importApply")).to_be_disabled()
            assert page.evaluate("workspace.references.length")==3
            assert not external,external
            page.locator("#importDialog-home").click()
            expect(page.locator("#homeView")).to_be_visible()
            ctx.set_offline(False)
            # Serve a synthetic, newer release on this isolated test server only.
            # A controlled navigation must retain the old HTML until explicit update.
            time.sleep(1.2)
            old=(site/"index.html").read_text()
            new=old.replace("5.26.0","5.26.1")
            assert old!=new
            (site/"index.html").write_text(new)
            (site/"sw.js").write_text((site/"sw.js").read_text().replace("5.26.0","5.26.1"))
            page.locator("#checkUpdate").click()
            expect(page.locator("#applyUpdate")).to_be_visible(timeout=60000)
            expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content","5.26.0")
            page.locator("#applyUpdate").click()
            expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content","5.26.1",timeout=60000)
            expect(page.locator("#homeQuery")).to_be_visible()
            assert page.evaluate("workspace.references.length")==3
            assert not errors,errors
            print("PASS:",engine,"install guidance, nested Home, Sumitomo motor records, offline PDF table and single reference, blank PDF, explicit update and workspace retention")
            ctx.close()
    finally:
        server.shutdown()
