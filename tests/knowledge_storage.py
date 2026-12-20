"""V5.31.0 knowledge layer: genuine v3 -> v4 migration, per-record revisions, fresh install.
All records are fictional."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")

LEGACY_NOTES = [
    dict(id="fx-note-1", component=None, title="FICTIONAL pump note", asset="Test asset A", serial="", body="Fictional finding one.",
         createdAt="2026-01-01T00:00:00.000Z", updatedAt="2026-01-02T00:00:00.000Z"),
    dict(id="fx-note-2", component=None, title="FICTIONAL fan note", asset="", serial="", body="Fictional finding two.",
         createdAt="2026-01-03T00:00:00.000Z", updatedAt="2026-01-03T00:00:00.000Z"),
]

def dump(page):
    return page.evaluate("""async()=>{const db=await openDocumentDB();
      const all=n=>new Promise((r,j)=>{const q=db.transaction(n).objectStore(n).getAll();q.onsuccess=()=>r(q.result);q.onerror=()=>j(q.error)});
      const out={version:db.version,stores:[...db.objectStoreNames].sort(),records:await all('knowledgeRecords'),revisions:await all('revisions'),
        notes:await privateNotesTransaction(),
        backup:await new Promise(r=>{const q=db.transaction('kmeta').objectStore('kmeta').get('v3NotesBackup');q.onsuccess=()=>r(q.result)})};
      db.close();return out;}""")

with sync_playwright() as p, TemporaryDirectory() as profile:
    ctx = getattr(p, engine).launch_persistent_context(profile, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    # Create a genuine v3 database BEFORE the upgraded app starts.
    page.route(url, lambda r: r.fulfill(status=200, content_type="text/html", body="<html></html>"))
    page.goto(url); page.unroute(url)
    page.evaluate("""async notes=>{await new Promise((res,rej)=>{const req=indexedDB.open('bearingsearch.componentFiles',3);
      req.onupgradeneeded=()=>{const db=req.result;db.createObjectStore('documents',{keyPath:'id'});db.createObjectStore('equipmentNotes');};
      req.onerror=()=>rej(req.error);
      req.onsuccess=()=>{const db=req.result,tx=db.transaction('equipmentNotes','readwrite');tx.objectStore('equipmentNotes').put(notes,'collection');
        tx.oncomplete=()=>{db.close();res();};tx.onerror=()=>rej(tx.error);};});}""", LEGACY_NOTES)
    page.goto(url)
    page.wait_for_function("typeof privateNotesTransaction==='function'")
    d = dump(page)
    assert d["version"] == 4, d["version"]
    assert set(["attachments","documents","equipmentNotes","journal","knowledgeRecords","kmeta","revisions","snapshots"]) <= set(d["stores"]), d["stores"]
    assert [n["id"] for n in d["notes"]] == ["fx-note-1", "fx-note-2"], "legacy notes preserved"
    assert {r["id"] for r in d["records"]} == {"fx-note-1", "fx-note-2"}
    assert all(r["rev"] == 1 and r["createdBy"] is None and not r["deleted"] for r in d["records"]), "legacy records stay valid without attribution"
    assert len(d["revisions"]) == 2 and all(v["op"] == "migration" for v in d["revisions"])
    assert d["backup"]["notes"] == LEGACY_NOTES, "v3 blob kept as rollback copy"

    # Edit one note -> revision 2 with link to rev 1; untouched note stays rev 1.
    page.evaluate("""async()=>{const cur=await privateNotesTransaction();
      await persistEquipmentNotes(cur.map(n=>n.id==='fx-note-1'?{...n,body:'Fictional finding one, revised.',updatedAt:'2026-02-01T00:00:00.000Z'}:n));}""")
    d = dump(page)
    r1 = next(r for r in d["records"] if r["id"] == "fx-note-1"); r2 = next(r for r in d["records"] if r["id"] == "fx-note-2")
    assert r1["rev"] == 2 and r2["rev"] == 1
    revs = sorted([v for v in d["revisions"] if v["recordId"] == "fx-note-1"], key=lambda v: v["rev"])
    assert revs[1]["prev"] == revs[0]["rid"] and revs[0]["content"]["body"] == "Fictional finding one."

    # Delete -> tombstone flag, history retained, blob no longer lists it.
    page.evaluate("""async()=>{const cur=await privateNotesTransaction();await persistEquipmentNotes(cur.filter(n=>n.id!=='fx-note-2'));}""")
    d = dump(page)
    assert [n["id"] for n in d["notes"]] == ["fx-note-1"]
    assert next(r for r in d["records"] if r["id"] == "fx-note-2")["deleted"] is True
    assert any(v["recordId"] == "fx-note-2" for v in d["revisions"]), "history survives deletion"

    # Reload persistence.
    page.reload(); page.wait_for_function("typeof privateNotesTransaction==='function'")
    d2 = dump(page)
    assert d2["version"] == 4 and len(d2["records"]) == 2 and len(d2["notes"]) == 1

    assert not errors, errors
    ctx.close()

# Fresh installation: no legacy data.
with sync_playwright() as p, TemporaryDirectory() as profile:
    ctx = getattr(p, engine).launch_persistent_context(profile)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(url); page.wait_for_function("typeof privateNotesTransaction==='function'")
    d = dump(page)
    assert d["version"] == 4 and d["records"] == [] and d["notes"] == [] and d["backup"] is None
    ctx.close()
print("PASS:", engine, "v3->v4 migration, per-record revisions, tombstones, reload, fresh install")
