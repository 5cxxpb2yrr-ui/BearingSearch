"""Local knowledge package review, merge, conflict handling and recovery regression."""
import base64
import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SERVER = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
Thread(target=SERVER.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{SERVER.server_port}/"
NOW = "2026-12-20T12:00:00.000Z"


def reference(summary, extra_specs=None):
    return {
        "module": "motors",
        "kind": "component",
        "title": "QA Fixture Motor",
        "manufacturer": "Fictional Fixture Systems",
        "designation": "QA-MOTOR-01",
        "summary": summary,
        "provenance": "synthetic browser fixture",
        "checked": None,
        "specs": [
            {"key": "power", "label": "Power", "value": 0.75, "unit": "kW"},
            *(extra_specs or []),
        ],
        "sources": [{"title": "Fixture source", "url": "https://example.org/fixture"}],
        "caution": "",
    }


def note(note_id, body):
    return {
        "id": note_id,
        "component": None,
        "title": "Synthetic inspection",
        "asset": "QA fixture line",
        "serial": "QA-SERIAL-001",
        "body": body,
        "createdAt": NOW,
        "updatedAt": NOW,
    }


def package(records, notes=None, *, schema=1, categories=None, documents=None):
    workspace = {
        "favorites": [],
        "history": [],
        "comparison": [],
        "snapshots": [],
        "references": records,
        "bookmarks": [],
        "componentReports": [],
        "notes": notes or [],
    }
    backup = {
        "format": "BearingSearch.workspace",
        "schema": schema,
        "release": "5.30.0",
        "exportedAt": NOW,
        "workspace": workspace,
    }
    if schema == 2:
        backup["documents"] = documents or []
    return {
        "format": "BearingSearch.knowledge",
        "schema": 1,
        "release": "5.30.0",
        "exportedAt": NOW,
        "attribution": {"technician": "QA Technician", "initials": "QT", "team": "Synthetic QA"},
        "manifest": {
            "categories": categories or ["references", "notes"],
            "scope": "manual",
            "recordCount": len(records) + len(notes or []) + len(documents or []),
            "hashes": [],
        },
        "backup": backup,
    }


upload_number = 0


def upload(page, payload, expected="Package review"):
    global upload_number
    upload_number += 1
    page.locator("#knowledgeFile").set_input_files(
        {"name": f"fixture-knowledge-{upload_number}.json", "mimeType": "application/json", "buffer": json.dumps(payload).encode()}
    )
    expect(page.locator("#knowledgeReview")).to_contain_text(expected)


try:
    engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
    with sync_playwright() as playwright, TemporaryDirectory() as profile:
        context = getattr(playwright, engine).launch_persistent_context(
            profile, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        page = context.pages[0] if context.pages else context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route(URL, lambda route: route.fulfill(status=200, content_type="text/html", body="<!doctype html><title>Fixture seed</title>"))
        page.goto(URL)
        page.evaluate(
            """async()=>{
              const req=indexedDB.open('bearingsearch.componentFiles',3);
              await new Promise((resolve,reject)=>{
                req.onupgradeneeded=()=>{
                  const db=req.result;
                  db.createObjectStore('documents',{keyPath:'id'});
                  db.createObjectStore('equipmentNotes');
                };
                req.onerror=()=>reject(req.error);
                req.onsuccess=()=>{
                  const db=req.result,tx=db.transaction(['documents','equipmentNotes'],'readwrite');
                  tx.objectStore('documents').put({
                    id:'fixture-existing-doc',byteRevision:'fixture-v530-bytes',name:'existing-fixture.html',
                    category:'Manual',createdAt:1,links:[JSON.stringify(['fixture-component','QA Fixture Motor','Fictional Fixture Systems','QA-MOTOR-01',['https://example.org/fixture']])],
                    blob:new Blob(['<!doctype html><p>fixture</p>'],{type:'text/html'})
                  });
                  tx.objectStore('equipmentNotes').put([{
                    id:'fixture-existing-note',component:null,title:'Existing fixture note',asset:'QA fixture',
                    serial:'',body:'Keep this private fixture',createdAt:'2026-12-20T10:00:00.000Z',
                    updatedAt:'2026-12-20T10:00:00.000Z'
                  }],'collection');
                  tx.oncomplete=()=>{db.close();resolve();};tx.onabort=()=>reject(tx.error);
                };
              });
            }"""
        )
        page.unroute(URL)
        page.goto(URL+"?fixture=application")
        expect(page.locator("#homeQuery")).to_be_visible()
        expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content", "5.33.0")
        page.wait_for_function("notesReady")
        assert page.evaluate("openDocumentDB().then(db=>{const version=db.version;db.close();return version})") == 4
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-existing-note')")
        assert page.evaluate("async()=> (await documentTransaction()).some(d=>d.id==='fixture-existing-doc')")

        page.click("#home-workspace")
        expect(page.locator("#homeGroup-workspace")).to_be_visible()
        page.click("#knowledgeShareOpen")
        expect(page.locator("#knowledgeDialog")).to_be_visible()
        page.click("#knowledgeImportOpen")

        first = package([reference("Original synthetic summary")], [note("fixture-import-note", "Imported local note")])
        upload(page, first)
        expect(page.locator("#knowledgeReview")).to_contain_text("New records / attachments: 2")
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("workspace.references.some(r=>r.designation==='QA-MOTOR-01')")
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-import-note')")
        assert page.evaluate("async()=> (await documentTransaction()).some(d=>d.id==='fixture-existing-doc')")

        # Re-import is idempotent and uses normalized identity without stripping suffix fields.
        page.locator("#knowledgeFile").set_input_files(
            {"name": "same.json", "mimeType": "application/json", "buffer": json.dumps(first).encode()}
        )
        expect(page.locator("#knowledgeReview")).to_contain_text("Identical: 2")
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("workspace.references.filter(r=>r.designation==='QA-MOTOR-01').length") == 1

        def prepare_conflict(payload):
            upload(page, payload)
            page.wait_for_function("knowledgeCandidate && knowledgeCandidate.conflicts.length===1 && !document.querySelector('#knowledgeReviewConflicts').disabled")
            page.click("#knowledgeReviewConflicts")
            expect(page.locator("#knowledgeConflicts")).to_be_visible()

        conflict = package([reference("Changed imported summary")], categories=["references"])
        prepare_conflict(conflict)
        page.get_by_role("button", name="Keep Local").click()
        page.click("#knowledgeConflictsClose")
        page.click("#knowledgeApply")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("workspace.references.find(r=>r.designation==='QA-MOTOR-01').summary") == "Original synthetic summary"

        for action_name, expected_count in [
            ("Use Imported", 1),
            ("Keep Both", 2),
            ("Merge Compatible Fields", 2),
        ]:
            incoming = reference("Imported revision " + action_name, [
                {"key": "service_factor", "label": "Service factor", "value": 1.2, "unit": ""}
            ])
            prepare_conflict(package([incoming], categories=["references"]))
            page.get_by_role("button", name=action_name).click()
            page.click("#knowledgeConflictsClose")
            page.click("#knowledgeApply")
            expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
            page.wait_for_function("!knowledgeImportBusy")
            assert page.evaluate("workspace.references.filter(r=>r.designation==='QA-MOTOR-01').length") == expected_count
            if action_name == "Merge Compatible Fields":
                assert page.evaluate("workspace.references.find(r=>r.designation==='QA-MOTOR-01').specs.some(s=>s.key==='service_factor')")

        # Review Later must leave Apply disabled; cancel clears the staged package.
        prepare_conflict(package([reference("Later revision")], categories=["references"]))
        page.get_by_role("button", name="Review Later").click()
        page.click("#knowledgeConflictsClose")
        expect(page.locator("#knowledgeApply")).to_be_disabled()
        page.click("#knowledgeCancel")

        # Invalid input is rejected before writes and an overwrite requires its recovery export.
        count_before = page.evaluate("workspace.references.length")
        bad = package([reference("Rejected")])
        bad["schema"] = 99
        upload(page,bad,"Import rejected")
        expect(page.locator("#knowledgeReview")).to_contain_text("Import rejected")
        assert page.evaluate("workspace.references.length") == count_before

        stale_record = reference("Stale review")
        stale_record["designation"] = "QA-MOTOR-STALE"
        stale = package([stale_record], categories=["references"])
        upload(page, stale)
        page.evaluate("localStorage.setItem(STORE,localStorage.getItem(STORE)+' ')")
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Local data changed after review")
        page.wait_for_function("!knowledgeImportBusy")
        page.evaluate("localStorage.setItem(STORE,workspaceStorageJSON(workspace))")
        page.click("#knowledgeCancel")

        overwrite = package([reference("Explicit overwrite")], categories=["references"])
        page.locator("#knowledgeMode").select_option("overwrite")
        upload(page, overwrite)
        expect(page.locator("#knowledgeOverwriteWarning")).to_be_visible()
        page.on("dialog", accept_dialog := lambda dialog: dialog.accept())
        with page.expect_download() as download:
            page.click("#knowledgeApply")
        assert "BearingSearch-recovery-" in download.value.suggested_filename
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Selected package categories were replaced")
        page.remove_listener("dialog", accept_dialog)
        assert page.evaluate("async()=> (await documentTransaction()).some(d=>d.id==='fixture-existing-doc')")
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-existing-note')")
        assert page.evaluate("async()=> (await knowledgeJournalList()).length>=1")

        # A second tab writes after the initial review and before commit.
        peer = context.new_page()
        peer.goto(URL+"?fixture=peer")
        peer.wait_for_function("notesReady")
        racing = reference("Race fixture")
        racing["designation"] = "QA-RACE"
        page.locator("#knowledgeMode").select_option("integrate")
        upload(page, package([racing], categories=["references"]))
        page.evaluate("""()=>{
          window.qaOriginalJournal=knowledgeWriteJournal;
          knowledgeWriteJournal=async(...args)=>{
            const entry=await window.qaOriginalJournal(...args);
            await new Promise(resolve=>{window.qaReleaseJournal=resolve;});
            return entry;
          };
        }""")
        page.click("#knowledgeApply")
        page.wait_for_function("typeof window.qaReleaseJournal==='function'")
        peer.evaluate("""async()=>{
          const notes=await refreshPrivateNotes();
          await persistEquipmentNotes([...notes,{
            id:'fixture-peer-race',component:null,title:'Concurrent fixture note',asset:'',serial:'',
            body:'Must survive import',createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()
          }]);
        }""")
        page.evaluate("window.qaReleaseJournal()")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Local data changed after review")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-peer-race')")
        assert not page.evaluate("workspace.references.some(r=>r.designation==='QA-RACE')")
        page.evaluate("()=>{knowledgeWriteJournal=window.qaOriginalJournal;}")
        peer.close()
        page.click("#knowledgeCancel")

        # Union, not only the incoming package, must satisfy reference limits.
        over_limit=[]
        for i in range(500):
            r=reference("Limit fixture")
            r["designation"]=f"QA-LIMIT-{i:03d}"
            over_limit.append(r)
        upload(page,package(over_limit,categories=["references"]))
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Maximum 500")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("workspace.references.length") == 1
        page.click("#knowledgeCancel")

        # Schema-2 package attachments use content hashes; identical bytes add links, not duplicate blobs.
        component_link = page.evaluate("componentFileKey(workspace.references.find(r=>r.designation==='QA-MOTOR-01'))")
        page.locator("#knowledgeMode").select_option("integrate")
        html_bytes = b"<!doctype html><html><body><h1>Unique synthetic attachment</h1></body></html>"
        attachment = {
            "id": "fixture-schema2-doc", "name": "synthetic-import.html", "category": "Manual",
            "createdAt": 100, "revision": "", "links": [component_link],
            "source": None, "data": base64.b64encode(html_bytes).decode(),
        }
        schema2 = package([], schema=2, categories=["documents"], documents=[attachment])
        upload(page, schema2)
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("async()=> (await documentTransaction()).some(d=>d.id==='fixture-schema2-doc')")
        duplicate = dict(attachment, id="fixture-schema2-duplicate", name="same-bytes.html")
        upload(page, package([], schema=2, categories=["documents"], documents=[duplicate]))
        expect(page.locator("#knowledgeReview")).to_contain_text("Duplicate attachments: 1")
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("async()=> (await documentTransaction()).filter(d=>d.blob.size===%s).length===1" % len(html_bytes))

        # Same document ID, different content must be reviewable.
        different = dict(attachment, data=base64.b64encode(b"<!doctype html><p>Different fixture bytes</p>").decode())
        upload(page, package([], schema=2, categories=["documents"], documents=[different]))
        expect(page.locator("#knowledgeReview")).to_contain_text("Conflicting: 1")
        page.click("#knowledgeReviewConflicts")
        page.get_by_role("button", name="Keep Local", exact=True).click()
        page.click("#knowledgeConflictsClose")
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("async()=> (await documentTransaction()).find(d=>d.id==='fixture-schema2-doc').blob.text()") == html_bytes.decode()

        # Cancelled Web Share does not advance the incremental export checkpoint.
        page.click("#knowledgeExportOpen")
        page.locator("#knowledgeIncludeAttachments").check()
        assert not page.locator("#knowledgeIncludeNotes").is_checked()
        page.evaluate("""()=>{
          Object.defineProperty(navigator,'canShare',{configurable:true,value:()=>true});
          Object.defineProperty(navigator,'share',{configurable:true,value:async()=>{throw new DOMException('cancelled','AbortError');}});
        }""")
        assert page.evaluate("async()=>await knowledgeMeta('exportCheckpoint')") is None
        page.click("#knowledgeExport")
        expect(page.locator("#knowledgeExportPreview")).to_contain_text("Share cancelled")
        assert page.evaluate("async()=>await knowledgeMeta('exportCheckpoint')") is None
        page.evaluate("""()=>{
          Object.defineProperty(navigator,'share',{configurable:true,value:async data=>{window.sharedKnowledge=await data.files[0].text();}});
        }""")
        page.click("#knowledgeExport")
        expect(page.locator("#knowledgeExportPreview")).to_contain_text("Export completed")
        exported = json.loads(page.evaluate("window.sharedKnowledge"))
        assert exported["format"] == "BearingSearch.knowledge"
        assert exported["manifest"]["hashes"]
        assert "documents" in exported["manifest"]["categories"]
        checkpoint = page.evaluate("async()=>await knowledgeMeta('exportCheckpoint')")
        assert checkpoint is not None
        assert exported["backup"]["workspace"]["notes"] == []
        page.locator("#knowledgeExportScope").select_option("since")
        page.locator("#knowledgeIncludeNotes").check()
        page.click("#knowledgeExport")
        expect(page.locator("#knowledgeExportPreview")).to_contain_text("Export completed")
        unshared = json.loads(page.evaluate("window.sharedKnowledge"))
        assert any(n["id"]=="fixture-existing-note" for n in unshared["backup"]["workspace"]["notes"])
        assert unshared["backup"]["workspace"]["references"] == []
        assert unshared["backup"]["documents"] == []

        page.evaluate("""async()=>{
          const notes=await refreshPrivateNotes();
          await persistEquipmentNotes([...notes,{
            id:'fixture-after-checkpoint',component:null,title:'Incremental fixture note',
            asset:'QA fixture line',serial:'QA-SERIAL-002',body:'Only this new note is incremental',
            createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()
          }]);
        }""")
        page.locator("#knowledgeExportScope").select_option("since")
        page.locator("#knowledgeIncludeAttachments").uncheck()
        page.click("#knowledgeExport")
        expect(page.locator("#knowledgeExportPreview")).to_contain_text("Export completed")
        incremental = json.loads(page.evaluate("window.sharedKnowledge"))
        assert incremental["backup"]["workspace"]["references"] == []
        assert [item["id"] for item in incremental["backup"]["workspace"]["notes"]] == ["fixture-after-checkpoint"]
        assert incremental["backup"]["documents"] == []

        # Profile/revision history stays local; mobile modal includes Back/Home controls.
        page.click("#knowledgeProfileOpen")
        page.fill("#knowledgeDisplayName", "QA Technician")
        page.fill("#knowledgeInitials", "QT")
        page.fill("#knowledgeTeam", "Synthetic QA")
        page.click("#knowledgeProfileSave")
        expect(page.locator("#knowledgeProfileStatus")).to_contain_text("saved on this device")
        assert page.locator("#knowledgeDialog-home").is_visible()
        assert page.locator("#knowledgeDialog .modal-back").is_visible()

        page.click("#knowledgeHistoryOpen")
        expect(page.locator("#knowledgeHistory")).to_contain_text("Imported record revision")
        expect(page.locator("#knowledgeHistory details summary").first).to_contain_text("Inspect record content")
        page.get_by_role("button", name="Restore as new revision").first.click()
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Restored as a new local revision")

        page.evaluate("""async()=>{
          const notes=await refreshPrivateNotes();
          await persistEquipmentNotes([...notes,{
            id:'fixture-post-recovery-snapshot',component:null,title:'Post snapshot fixture',
            asset:'QA fixture line',serial:'QA-SERIAL-003',body:'Should be removed by recovery',
            createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()
          }]);
        }""")
        page.click("#knowledgeRecoveryOpen")
        expect(page.locator("#knowledgeRecovery")).to_contain_text("Restore snapshot")
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#knowledgeRecovery").get_by_role("button", name="Restore snapshot").first.click()
        expect(page.locator("#knowledgeRecoveryStatus")).to_contain_text("restored and verified")
        assert not page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-post-recovery-snapshot')")
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-existing-note')")
        # Installed equipment grouping and universal notes search work after an offline restart.
        page.evaluate("""async()=>{
          const notes=await refreshPrivateNotes(),t=new Date().toISOString();
          const fixture=(id,title,serial,body)=>({id,component:null,title,asset:'QA Conveyor 42',serial,body,createdAt:t,updatedAt:t});
          await persistEquipmentNotes([...notes,
            fixture('qa-asset-note-a','Fixture inspection A','QA-ASSET-001','Fictional lubricant observation'),
            fixture('qa-asset-note-b','Fixture inspection B','QA-ASSET-001','Fictional vibration observation'),
            fixture('qa-asset-note-c','Fixture other serial','QA-ASSET-002','Separate unit')
          ]);
        }""")
        page.wait_for_function("navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        page.reload()
        page.wait_for_function("notesReady")
        page.fill("#homeQuery","QAASSET001")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        expect(page.locator("#privateSearchPanel")).to_be_visible()
        expect(page.locator("#privateSearchStatus")).to_contain_text("2 private notes")
        expect(page.locator("#privateSearchResults")).not_to_contain_text("Fixture other serial")
        assert not page.evaluate("workspace.history.includes('QAASSET001')")
        page.locator("#privateSearchResults").get_by_role("button",name="Fixture inspection A",exact=True).click()
        expect(page.locator("#equipmentNoteBody")).to_have_value("Fictional lubricant observation")
        page.click("#equipmentNoteBack")
        expect(page.locator("#universalDialog")).to_be_visible()
        page.click("#privateSearchBrowse")
        expect(page.locator("#equipmentRegisterStatus")).to_contain_text("1 recorded group")
        page.locator("#equipmentRegisterResults").get_by_role("button",name="QA Conveyor 42",exact=True).click()
        expect(page.locator("#equipmentGroupStatus")).to_contain_text("2 observations")
        expect(page.locator("#equipmentGroupIdentity")).to_contain_text("QA-ASSET-001")
        page.click("#equipmentGroupAdd")
        expect(page.locator("#equipmentNoteAsset")).to_have_value("QA Conveyor 42")
        expect(page.locator("#equipmentNoteSerial")).to_have_value("QA-ASSET-001")
        page.fill("#equipmentNoteName","Fixture new observation")
        page.fill("#equipmentNoteBody","Saved offline")
        page.click("#equipmentNoteSave")
        expect(page.locator("#equipmentGroupStatus")).to_contain_text("3 observations")
        page.once("dialog",lambda dialog:dialog.accept())
        with page.expect_download() as group_download:
            page.click("#equipmentGroupExport")
        group_package=json.loads(Path(group_download.value.path()).read_text())
        assert group_package["manifest"]["categories"]==["notes"]
        assert len(group_package["backup"]["workspace"]["notes"])==3
        assert group_package["backup"]["documents"]==[]
        assert all(n["serial"]=="QA-ASSET-001" for n in group_package["backup"]["workspace"]["notes"])
        # Navigation back keeps the register available; clearing the query reveals distinct serial groups.
        page.click("#equipmentGroupBack")
        expect(page.locator("#equipmentRegisterDialog")).to_be_visible()
        page.fill("#equipmentRegisterQuery","QA Conveyor 42")
        expect(page.locator("#equipmentRegisterStatus")).to_contain_text("2 recorded groups")
        expect(page.locator("#equipmentRegisterResults")).to_contain_text("QA-ASSET-002")
        page.click("#equipmentRegisterDialog-home")
        expect(page.locator("#homeQuery")).to_be_visible()
        # Reintegrating the exact exported notes is idempotent, irrespective of transport attribution.
        page.click("#home-workspace")
        page.click("#knowledgeShareOpen")
        page.click("#knowledgeImportOpen")
        upload(page,group_package)
        expect(page.locator("#knowledgeReview")).to_contain_text("Identical: 3")
        page.click("#knowledgeApply")
        expect(page.locator("#knowledgeImportStatus")).to_contain_text("Import applied")
        page.wait_for_function("!knowledgeImportBusy")
        assert page.evaluate("async()=> (await privateNotesTransaction()).filter(n=>n.serial==='QA-ASSET-001').length")==3
        # V5.33: Direct serial lookup, local result retention, and advanced navigation offline.
        page.evaluate("goHomeFromModal()")
        serial="01.0000000000.0001X99"
        page.fill("#homeQuery","SEW "+serial)
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        expect(page.locator("#lookupSerialResult")).to_be_visible()
        expect(page.locator("#lookupSerialResult")).to_contain_text("model not verified")
        expect(page.locator("#universalModule")).not_to_be_visible()
        expect(page.locator("#universalCompareOpen")).not_to_be_visible()
        page.click("#lookupToolsOpen")
        expect(page.locator("#lookupToolsDialog")).to_be_visible()
        expect(page.locator("#universalCompareOpen")).to_be_visible()
        page.get_by_role("button",name="Show results",exact=True).click()
        expect(page.locator("#lookupToolsDialog")).not_to_be_visible()
        page.locator("#lookupSerialResult").get_by_role("button",name="View saved results / factory lookup").click()
        expect(page.locator("#oemSavedResults")).to_contain_text("No saved OEM lookup result")
        assert serial in page.locator("#oemFieldBody").get_by_role("link",name="Open serial-specific SEW product result").get_attribute("href")
        page.fill("#oemResultPaste","Synthetic factory result "+serial)
        page.locator("#oemFieldBody").get_by_role("button",name="Save result locally").click()
        expect(page.locator("#oemSavedResults")).to_contain_text("Synthetic factory result")
        page.reload()
        page.wait_for_function("notesReady")
        page.fill("#homeQuery",serial)
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        page.locator("#lookupSerialResult").get_by_role("button",name="View saved results / factory lookup").click()
        expect(page.locator("#oemSavedResults")).to_contain_text("Synthetic factory result")
        assert page.evaluate("async()=> (await privateNotesTransaction()).some(n=>n.id==='fixture-existing-note')")
        assert not page.evaluate("(s)=>workspace.history.some(q=>q.includes(s))",serial)
        context.set_offline(False)
        assert not errors, errors
        context.close()
        print(f"PASS {engine}: selective local import, idempotency, conflicts, overwrite recovery, note/document retention")
finally:
    SERVER.shutdown()
