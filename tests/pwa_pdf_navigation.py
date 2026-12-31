import base64
import re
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
            # Simulate a prior-version v2 offline document DB and a legacy localStorage note.
            (site/"seed.html").write_text("<!doctype html><title>Private migration fixture</title>")
            page.goto(url+"seed.html")
            page.evaluate("""async()=>{await new Promise((resolve,reject)=>{const req=indexedDB.open('bearingsearch.componentFiles',2);req.onupgradeneeded=()=>req.result.createObjectStore('documents',{keyPath:'id'});req.onsuccess=()=>{req.result.close();resolve();};req.onerror=()=>reject(req.error);});localStorage.setItem('bearingsearch.workspace.v1',JSON.stringify({notes:[{id:'legacy-note',component:null,title:'Legacy private note',asset:'Fixture',serial:'',body:'Migration fixture',createdAt:'2026-01-01T00:00:00.000Z',updatedAt:'2026-01-01T00:00:00.000Z'}]}));}""")
            page.goto(url);expect(page.locator("#homeQuery")).to_be_visible()
            page.wait_for_function("notesReady")
            assert page.evaluate("async()=> (await privateNotesTransaction())[0].id==='legacy-note' && !Object.hasOwn(JSON.parse(localStorage.getItem(STORE)),'notes')")
            page.click("#savedTab");page.click("#savedNotesOpen")
            expect(page.locator("#equipmentNotesList")).to_contain_text("Legacy private note")
            page.get_by_role("button",name="View / edit note").click()
            page.once("dialog",lambda d:d.accept());page.click("#equipmentNoteDelete")
            expect(page.locator("#equipmentNotesCount")).to_have_text("0 notes")
            page.click("#equipmentNotesDialog-home")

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
            # Component-linked notes remain distinct for two installed units of the same model.
            for location,serial in (("Test line A","QA-001"),("Test line B","QA-002")):
                page.locator("#referenceDetailBody").get_by_role("button",name="Add note",exact=True).click()
                expect(page.locator("#equipmentNoteLink")).to_contain_text("AEPY6188-07P2")
                page.fill("#equipmentNoteName","Inspection")
                page.fill("#equipmentNoteAsset",location)
                page.fill("#equipmentNoteSerial",serial)
                page.fill("#equipmentNoteBody","Observed normal operation <test>.")
                page.click("#equipmentNoteSave")
                expect(page.locator("#equipmentNoteDialog")).not_to_be_visible()
            page.locator("#referenceDetailBody").get_by_role("button",name="Notes (2)",exact=True).click()
            expect(page.locator("#equipmentNotesCount")).to_have_text("2 notes")
            page.fill("#equipmentNotesQuery","QA-002")
            expect(page.locator("#equipmentNotesCount")).to_have_text("1 note")
            page.get_by_role("button",name="View / edit note").click()
            expect(page.locator("#equipmentNoteAsset")).to_have_value("Test line B")
            page.fill("#equipmentNoteBody","Follow-up inspection planned.")
            page.click("#equipmentNoteSave")
            expect(page.locator("#equipmentNotesList")).to_contain_text("Follow-up inspection planned.")
            page.locator('[data-close-modal="equipmentNotesDialog"]').click()
            expect(page.locator("#referenceDetailDialog")).to_be_visible()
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
            # Local nameplate reader: genuine OCR of a synthetic, non-private label while offline.
            assert page.evaluate("async()=>!!(await caches.match('vendor/tesseract-7.0.0/tesseract-core-lstm.wasm'))&&!!(await caches.match('vendor/tesseract-7.0.0/eng.traineddata.gz'))")
            label=page.evaluate('''() => {
              const c=document.createElement('canvas');c.width=1700;c.height=960;const ctx=c.getContext('2d');
              ctx.fillStyle='#38424a';ctx.fillRect(0,0,c.width,c.height);
              const plate=document.createElement('canvas');plate.width=1400;plate.height=520;const x=plate.getContext('2d');
              x.fillStyle='#fff';x.fillRect(0,0,plate.width,plate.height);x.fillStyle='#111';x.font='bold 48px sans-serif';
              ['SEW-EURODRIVE','Type K67 MT80N8/TH/ASB8','3 Phase TEFC IP54','V 480 Y   A 0.31   Hz 60','rpm 900/12   i 76.37:1','IM M6B'].forEach((t,i)=>x.fillText(t,45,75+i*77));ctx.transform(1,-.12,.04,1,110,250);ctx.drawImage(plate,0,0);
              return c.toDataURL('image/png').split(',')[1];
            }''')
            ctx.set_offline(True)
            page.locator("#nameplateScanOpen").click()
            assert page.locator("#npCameraInput").get_attribute("capture")=="environment"
            assert page.locator("#npPhotoInput").get_attribute("capture") is None
            page.locator("#npPhotoInput").set_input_files({"name":"synthetic-plate.png","mimeType":"image/png","buffer":base64.b64decode(label)})
            expect(page.locator("#npImagePanel")).to_be_visible()
            expect(page.locator("#npAlignStatus")).to_contain_text("aligned automatically")
            assert page.evaluate("()=>npQuadValid(npQuad)&&npQuad[0][0]<.15&&npQuad[1][1]<.2")
            page.click("#npResetCrop")
            expect(page.locator("#npAlignStatus")).to_contain_text("Original image restored")
            page.click("#npManualAlign")
            expect(page.locator("#npCornerPanel")).to_be_visible()
            for x,y in [(110/1700,250/960),(1510/1700,82/960),(1530.8/1700,602/960),(130.8/1700,770/960)]:
                page.locator("#npCornerCanvas").evaluate("(el,p)=>{const r=el.getBoundingClientRect();el.dispatchEvent(new MouseEvent('click',{clientX:r.left+p[0]*r.width,clientY:r.top+p[1]*r.height,bubbles:true}));}",[x,y])
            expect(page.locator("#npAlignStatus")).to_contain_text("four selected corners")
            expect(page.locator("#npCornerPanel")).to_be_hidden()
            page.click("#npAutoAlign")
            expect(page.locator("#npAlignStatus")).to_contain_text("aligned automatically")
            expect(page.locator("#npLayout")).to_have_value("auto")
            page.click("#npScan")
            expect(page.locator("#npReview")).to_be_visible(timeout=130000)
            expect(page.locator("#npRaw")).to_have_value(re.compile("480"))
            expect(page.locator("#npReadings")).to_be_visible(timeout=130000)
            assert page.locator("#npReadingList details").count()==3
            expect(page.locator("#npReadingList")).to_contain_text("Upper-left identity area (partial)")
            # Complete structured serial is preserved even when OCR omitted its label.
            assert page.evaluate("()=>npParseText('SEW-EURODRIVE\\n01.1234567890.0001X08').values.serial")=="01.1234567890.0001X08"
            expect(page.locator("#npFind")).to_be_disabled()
            # Parser exercise is deterministic using a synthetic text label. OCR output is independent.
            page.fill("#npRaw","SEW-EURODRIVE\nType K67 MT80N8/TH/ASB8 3 Phase TEFC IP54\nSerial: 01.1234567890.0001X08\nrpm 900/12 i 76,37 :1\nMa Nm 0,80/S1 V 480 Y A 0,31\nHz 60\nIM M6B kg 42.188 Ins.Cl.F\nPower fact. 0,71\nLubricant CLP 220 MINER.OIL/2,60 L")
            page.click("#npParse")
            expect(page.locator("#npModel")).to_have_value("K67 MT80N8/TH/ASB8")
            expect(page.locator("#npKind")).to_have_value("gearboxes")
            expect(page.locator("#npField-voltage")).to_have_value("480")
            expect(page.locator("#npField-output_speed")).to_have_value("12")
            expect(page.locator("#npField-plate_torque")).to_have_value("0,80/S1")
            expect(page.locator("#npField-oil_volume")).to_have_value("2.60")
            expect(page.locator("#npFind")).to_be_disabled()
            expect(page.locator("#npNote")).to_be_disabled()
            expect(page.locator("#npField-serial")).to_have_value("01.1234567890.0001X08")
            page.check("#npConfirmed")
            page.locator('#npFields [data-oem-field="mounting"]').click()
            expect(page.locator("#oemFieldBody [data-position]")).to_have_count(6)
            expect(page.locator("#oemFieldBody [data-installed=true]")).to_contain_text("M6")
            expect(page.locator("#oemFieldBody")).to_contain_text("Suffix B")
            page.locator('[data-close-modal="oemFieldDialog"]').click()
            page.locator('#npFields [data-oem-field="lubricant"]').click()
            expect(page.locator("#oemLubricantProducts")).to_contain_text("Mobilgear 600 XP 220")
            expect(page.locator("#oemLubricantProducts")).to_contain_text("Omala S2 GX Plus 220")
            expect(page.locator("#oemFieldBody")).to_contain_text("2.60 L")
            expect(page.locator("#oemLubricantProducts article")).to_have_count(8)
            page.locator('[data-close-modal="oemFieldDialog"]').click()
            page.locator('#npFields [data-oem-field="serial"]').click()
            assert "01.1234567890.0001X08" in page.locator("#oemFieldBody").get_by_role("link",name="Open serial-specific SEW product result").get_attribute("href")
            page.fill("#oemResultPaste","Wrong serial")
            page.get_by_role("button",name="Save result locally").click()
            expect(page.locator("#oemResultStatus")).to_contain_text("Nothing saved")
            page.fill("#oemResultPaste","Fixture OEM result 01.1234567890.0001X08\nRated voltage: 480 V")
            page.get_by_role("button",name="Save result locally").click()
            expect(page.locator("#oemSavedResults")).to_contain_text("Fixture OEM result")
            assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.lookupSource==='SEW-EURODRIVE')&&!Object.hasOwn(JSON.parse(localStorage.getItem(STORE)),'notes')")
            page.locator('[data-close-modal="oemFieldDialog"]').click()
            page.locator('#npFields [data-oem-field="serial"]').click()
            expect(page.locator("#oemSavedResults")).to_contain_text("Fixture OEM result")
            page.locator("#oemSavedResults").get_by_role("button",name="View saved note").click()
            page.once("dialog",lambda d:d.accept());page.click("#equipmentNoteDelete")
            expect(page.locator("#equipmentNoteDialog")).not_to_be_visible()
            page.locator('[data-close-modal="oemFieldDialog"]').click()
            page.click("#npNote")
            expect(page.locator("#equipmentNoteSerial")).to_have_value("01.1234567890.0001X08")
            expect(page.locator("#equipmentNoteLink")).to_contain_text("Nameplate transcription")
            page.fill("#equipmentNoteName","Label inspection")
            page.fill("#equipmentNoteAsset","Test machine")
            page.fill("#equipmentNoteBody","Reviewed plate while offline.")
            page.click("#equipmentNoteSave")
            expect(page.locator("#equipmentNoteDialog")).not_to_be_visible()
            page.click("#npTell")
            assert "01.1234567890.0001X08" in page.locator("#npDetails").get_by_role("link",name="Factory product data").get_attribute("href")
            expect(page.locator("#npDetails")).to_contain_text("Legacy SEW torque-motor designation")
            expect(page.locator("#npDetails")).to_contain_text("Bimetallic thermal motor protection")
            page.locator('[data-close-modal="nameplateDetailsDialog"]').click()
            page.click("#npFind")
            expect(page.locator("#nameplateAlternativesDialog")).to_be_visible()
            expect(page.locator("#nameplateAlternativesDialog")).to_contain_text("not proof of fit")
            page.locator("#nameplateAlternativesDialog-home").click()
            assert page.locator("dialog[open]").count()==0
            assert page.evaluate("workspace.references.length")==0
            # Offline reload, independent scoped notes, general note, delete, and reviewed restore.
            page.reload();expect(page.locator("#homeView")).to_be_visible()
            page.click("#savedTab")
            expect(page.locator("#savedNotesOpen")).to_contain_text("3")
            page.click("#savedNotesOpen")
            page.fill("#equipmentNotesQuery","test machine")
            expect(page.locator("#equipmentNotesCount")).to_have_text("1 note")
            page.get_by_role("button",name="View / edit note").click()
            expect(page.locator("#equipmentNoteLink")).to_contain_text("K67 MT80N8")
            page.locator("#equipmentNoteLink summary").click()
            expect(page.locator("#equipmentNoteLink")).to_contain_text("480")
            page.click("#equipmentNoteBack")
            page.fill("#equipmentNotesQuery","")
            page.click("#equipmentNoteNew")
            page.fill("#equipmentNoteName","General test")
            page.fill("#equipmentNoteBody","Temporary note")
            page.click("#equipmentNoteSave")
            expect(page.locator("#equipmentNotesCount")).to_have_text("4 notes")
            # WebKit may restore focus after a nested dialog closes.
            expect(page.locator("#equipmentNoteDialog")).to_be_hidden()
            query=page.locator("#equipmentNotesQuery")
            query.click()
            expect(query).to_be_focused()
            expect(query).to_have_value("")
            query.press_sequentially("General test")
            expect(query).to_have_value("General test")
            expect(page.locator("#equipmentNotesCount")).to_have_text("1 note")
            row=page.locator("#equipmentNotesList article").filter(has_text="General test")
            expect(row).to_have_count(1)
            row.get_by_role("button",name="View / edit note",exact=True).click()
            page.once("dialog",lambda d:d.accept());page.click("#equipmentNoteDelete")
            expect(page.locator("#equipmentNotesCount")).to_have_text("0 notes")
            page.fill("#equipmentNotesQuery","")
            # Export the actual notes-only file, then import it and confirm deduplication.
            with page.expect_download() as exported:
                page.click("#equipmentNotesExport")
            note_file=exported.value.path()
            payload=json.loads(Path(note_file).read_text())
            assert payload["format"]=="BearingSearch.notes" and len(payload["notes"])==3
            page.once("dialog",lambda d:d.accept())
            page.locator("#equipmentNotesFile").set_input_files(str(note_file))
            expect(page.locator("#equipmentNotesStatus")).to_contain_text("Imported 0 notes")
            assert page.evaluate("async()=> (await privateNotesTransaction()).length===3 && !Object.hasOwn(JSON.parse(localStorage.getItem(STORE)),'notes')")
            duplicate=json.loads(json.dumps(payload));duplicate["notes"][0]["body"]="Conflicting fixture"
            page.locator("#equipmentNotesFile").set_input_files({"name":"conflict.json","mimeType":"application/json","buffer":json.dumps(duplicate).encode()})
            expect(page.locator("#equipmentNotesStatus")).to_contain_text("Import rejected")
            payload["notes"]=[{"id":"new-import-fixture","component":None,"title":"Imported fixture","asset":"","serial":"","body":"Another private note","createdAt":"2026-01-01T00:00:00.000Z","updatedAt":"2026-01-01T00:00:00.000Z"}]
            page.once("dialog",lambda d:d.accept())
            page.locator("#equipmentNotesFile").set_input_files({"name":"new.json","mimeType":"application/json","buffer":json.dumps(payload).encode()})
            expect(page.locator("#equipmentNotesStatus")).to_contain_text("Imported 1 notes")
            page.fill("#equipmentNotesQuery","Imported fixture")
            page.get_by_role("button",name="View / edit note").click()
            page.once("dialog",lambda d:d.accept());page.click("#equipmentNoteDelete")
            expect(page.locator("#equipmentNotesCount")).to_have_text("0 notes")
            page.click("#equipmentNotesDialog-home")
            assert page.evaluate("""() => {
              const backup=backupPayload(), old=JSON.parse(JSON.stringify(backup)); delete old.workspace.notes;
              const bad=JSON.parse(JSON.stringify(backup));bad.workspace.notes.push(bad.workspace.notes[0]);
              let rejected=false;try{validateBackup(bad)}catch{rejected=true}
              return validateBackup(backup).notes.length===3 && validateBackup(old).notes.length===3 && rejected && workspace.notes.every(n=>n.component);
            }""")
            # Exercise the actual reviewed restore, including legacy backups without notes.
            page.click("#home-workspace");page.click("#backupOpen")
            backup=page.evaluate("backupPayload()")
            backup["workspace"]["notes"][0]["body"]="Restored note from backup"
            page.locator("#backupFile").set_input_files({"name":"notes.json","mimeType":"application/json","buffer":json.dumps(backup).encode()})
            expect(page.locator("#backupReview")).to_contain_text("Saved notes: 3 → 3")
            page.check("#backupConfirm");page.click("#backupApply")
            expect(page.locator("#backupStatus")).to_contain_text("restored")
            assert page.evaluate("workspace.notes[0].body")=="Restored note from backup"
            legacy=page.evaluate("backupPayload()");del legacy["workspace"]["notes"]
            page.locator("#backupFile").set_input_files({"name":"legacy.json","mimeType":"application/json","buffer":json.dumps(legacy).encode()})
            expect(page.locator("#backupReview")).to_contain_text("Existing notes will be retained")
            page.check("#backupConfirm");page.click("#backupApply")
            expect(page.locator("#backupStatus")).to_contain_text("restored")
            assert page.evaluate("workspace.notes.length")==3
            page.click("#backupDialog-home")
            # Label conflicts cannot silently select a reading.
            assert page.evaluate(r'''() => {
              const r=npParseText("Model: TEST-A\nVoltage: 460 V\nVoltage: 480 V\nCurrent: 2.2 A\n60 Hz\nRated speed: 1750 rpm\n3 phase TEFC IP55");
              return r.values.voltage==='' && r.values.current==='2.2' && r.values.speed==='1750' && r.values.frequency==='60';
            }''')
            ctx.set_offline(False)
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
            # First installation is not a manually applied update. New users see
            # clear email verification guidance, but no fabricated sign-in status.
            expect(page.locator("#homeInternetCard")).to_be_visible()
            expect(page.locator("#homeInternetStatus")).to_contain_text("Sign-in status unknown")
            expect(page.locator("#homeInternetSteps")).to_contain_text("one-time code")
            expect(page.locator("#homeInternetLogin")).to_have_attribute("href","https://bearingsearch-discovery-preview.phillipstg.workers.dev/email/")
            expect(page.locator("#updateWhatsNew")).to_be_hidden()
            expect(page.locator("#updateBanner")).to_be_hidden()
            ctx.set_offline(True)
            expect(page.locator("#homeInternetStatus")).to_contain_text("Offline")
            expect(page.locator("#homeInternetLogin")).to_be_hidden()
            page.locator("#checkUpdate").click()
            expect(page.locator("#pwaHomeStatus")).to_contain_text("Could not check for an update")
            expect(page.locator("#updateBanner")).to_be_hidden()
            expect(page.locator("#updateWhatsNew")).to_be_hidden()
            ctx.set_offline(False)
            # Simulate a deployment race: the newer worker may not install
            # against mismatched HTML. It must not offer Apply or claim success.
            time.sleep(1.2)
            old=(site/"index.html").read_text()
            old_sw=(site/"sw.js").read_text()
            new_sw=old_sw.replace("6.6.10","6.6.11")
            (site/"sw.js").write_text(new_sw)
            page.locator("#checkUpdate").click()
            expect(page.locator("#checkUpdate")).to_be_enabled(timeout=60000)
            expect(page.locator("#updateBanner")).to_be_hidden()
            expect(page.locator("#updateWhatsNew")).to_be_hidden()
            expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content","6.6.10")
            # Correct cache-consistent release, then manually apply offline from
            # the fully downloaded waiting worker. The old controller retains
            # old HTML until explicit activation.
            new=old.replace("6.6.10","6.6.11").replace("Updates appear at the top of the app, with a verified What’s New card after applying.","Synthetic release one: improved update notice.")
            assert old!=new
            (site/"index.html").write_text(new)
            (site/"sw.js").write_text(new_sw+"\n// corrected matching bundle\n")
            page.locator("#checkUpdate").click()
            expect(page.locator("#updateBanner")).to_be_visible(timeout=60000)
            expect(page.locator("#updateBannerTitle")).to_have_text("Update available · V6.6.11")
            expect(page.locator("#applyUpdate")).to_be_visible()
            assert page.evaluate("document.querySelector('main').firstElementChild.id")== "updateBanner"
            expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content","6.6.10")
            ctx.set_offline(True)
            page.locator("#applyUpdate").click()
            expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content","6.6.11",timeout=60000)
            expect(page.locator("#updateWhatsNewTitle")).to_contain_text("Updated to V6.6.11")
            expect(page.locator("#updateWhatsNewList")).to_contain_text("Synthetic release one")
            expect(page.locator("#updateBanner")).to_be_hidden()
            expect(page.locator("#homeQuery")).to_be_visible()
            assert page.evaluate("workspace.references.length")==3
            page.wait_for_function("notesReady && workspace.notes.length===3")
            page.locator("#dismissUpdateWhatsNew").click()
            expect(page.locator("#updateWhatsNew")).to_be_hidden()
            page.reload()
            expect(page.locator("#homeQuery")).to_be_visible()
            expect(page.locator("#updateWhatsNew")).to_be_hidden()
            ctx.set_offline(False)
            # A distinct later release gets its own accurate notice, not the
            # previous release's contents.
            time.sleep(1.2)
            (site/"index.html").write_text(new.replace("6.6.11","6.6.12").replace("Synthetic release one: improved update notice.","Synthetic release two: latest verified changes."))
            (site/"sw.js").write_text(new_sw.replace("6.6.11","6.6.12")+"\n// next version\n")
            page.locator("#checkUpdate").click()
            expect(page.locator("#updateBannerTitle")).to_have_text("Update available · V6.6.12",timeout=60000)
            page.locator("#applyUpdate").click()
            expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content","6.6.12",timeout=60000)
            expect(page.locator("#updateWhatsNewTitle")).to_contain_text("Updated to V6.6.12")
            expect(page.locator("#updateWhatsNewList")).to_contain_text("Synthetic release two")
            expect(page.locator("#updateWhatsNewList")).not_to_contain_text("Synthetic release one")
            page.reload()
            expect(page.locator("#updateWhatsNew")).to_be_hidden()
            assert not errors,errors
            print("PASS:",engine,"install guidance, nested Home, Sumitomo motor records, offline PDF table and single reference, blank PDF, explicit update and workspace retention")
            ctx.close()
    finally:
        server.shutdown()
