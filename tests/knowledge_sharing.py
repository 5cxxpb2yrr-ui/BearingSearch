"""V5.31.0 knowledge sharing: export/import, dedupe, conflicts, overwrite, recovery. Fictional data only."""
import os, json
from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")

SEED = """async spec=>{
  await refreshPrivateNotes();
  if(spec.profile)await knMetaPut('profile',spec.profile);
  await persistEquipmentNotes(spec.notes);
  for(const d of spec.docs||[]){const blob=new Blob([d.text],{type:'text/html'});
    await documentTransaction((docs,store)=>{store.add({id:d.id,byteRevision:documentID(),name:d.name,category:'Other',createdAt:1700000000000,links:d.links,revision:'',source:undefined,blob});});}
}"""
def note(i, title, body, ts="2026-03-01T00:00:00.000Z", **kw):
    return dict(id=i, component=None, title=title, asset=kw.get("asset", ""), serial="", body=body, createdAt=ts, updatedAt=kw.get("upd", ts))
def state(page):
    return page.evaluate("""async()=>{await refreshPrivateNotes();const recs=await knAll('knowledgeRecords');const docs=await documentTransaction();
      return {notes:workspace.notes.map(n=>({id:n.id,title:n.title,body:n.body,asset:n.asset})),recs:Object.fromEntries(recs.map(r=>[r.id,{rev:r.rev,by:r.modifiedBy&&r.modifiedBy.name,cby:r.createdBy&&r.createdBy.name,src:r.importedFrom,deleted:r.deleted}])),
        docs:docs.map(d=>({id:d.id,name:d.name,links:d.links,size:d.blob.size}))};}""")
def plan(page, text):
    return page.evaluate("""async t=>{window.__plan=await knPlan(await knParse(t));const p=window.__plan;return {counts:p.counts,token:p.token,rows:p.rows.map(r=>[r.imp.id,r.cls]),invalid:p.pkg.invalid.map(x=>x.reason),docs:p.docRows.map(r=>r.cls)};}""", text)
def apply(page, decisions=None):
    return page.evaluate("""async d=>{for(const [k,a] of Object.entries(d||{}))window.__plan.decisions.set(k,{action:a});return await knApplyIntegrate(window.__plan);}""", decisions)

def fresh(p, profile_dir):
    ctx = getattr(p, engine).launch_persistent_context(profile_dir, viewport={"width": 390, "height": 844}, accept_downloads=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page(); page.set_default_timeout(20000)
    page.goto(url); page.wait_for_function("typeof knScreens==='object'")
    return ctx, page

with sync_playwright() as p, TemporaryDirectory() as pa, TemporaryDirectory() as pb:
    # ---------- Technician A builds a package ----------
    ca, A = fresh(p, pa)
    A.evaluate(SEED, dict(profile=dict(name="Tech A", initials="TA", team="Fictional Team"),
        notes=[note("a1", "A only", "Fictional A finding"), note("a2", "Shared", "Version from A"), note("a3", "Same", "Identical body")],
        docs=[dict(id="docA", name="fic.html", text="<html>FICTIONAL SHARED DOC</html>", links=['["fx-comp-1","Fic Comp 1","Fic Maker","FC-1",[]]'])]))
    pkg_all = A.evaluate("""async()=>{const items=await knItems();return await (async()=>{const o=await knBuildPackage(items,{attachments:true,scope:{type:'all'}});return await o.blob.text();})();}""")
    pkg_noatt = A.evaluate("""async()=>{const items=await knItems();const o=await knBuildPackage(items,{attachments:false,scope:{type:'all'}});return await o.blob.text();}""")
    pkg_sel = A.evaluate("""async()=>{const items=(await knItems()).filter(i=>i.key==='note:a1');const o=await knBuildPackage(items,{attachments:true,scope:{type:'manual'}});return await o.blob.text();}""")
    j = json.loads(pkg_all)
    assert j["format"] == "BearingSearch.knowledge" and j["schema"] == 3 and j["source"]["name"] == "Tech A"
    assert len(j["records"]) == 3 and len(j["attachments"]) == 1 and j["attachments"][0]["hash"] in json.dumps(j["manifest"])
    js = json.loads(pkg_sel); assert [r["id"] for r in js["records"]] == ["a1"] and js["attachments"] == [], "selective export excludes unselected"
    assert "data" not in json.loads(pkg_noatt)["attachments"][0], "attachments can be excluded"
    # Incremental checkpoint: eligible only after changes; opening/cancelling does not advance.
    r = A.evaluate("""async()=>{const it=await knItems(),before=(await knMetaGet('exportCheckpoint'))||null;await knCommitCheckpoint(it);
      await persistEquipmentNotes(workspace.notes.map(n=>n.id==='a1'?{...n,body:'Fictional A finding, edited',updatedAt:'2026-04-01T00:00:00.000Z'}:n));
      const cp=await knMetaGet('exportCheckpoint'),now=await knItems();return {before,changed:now.filter(i=>cp.hashes[i.key]!==i.hash).map(i=>i.key)};}""")
    assert r["before"] is None and r["changed"] == ["note:a1"], r
    pkg_all = A.evaluate("""async()=>{const o=await knBuildPackage(await knItems(),{attachments:true,scope:{type:'all'}});return await o.blob.text();}""")
    ca.close()

    # ---------- Technician B imports ----------
    cb, B = fresh(p, pb)
    B.evaluate(SEED, dict(profile=dict(name="Tech B", initials="TB"),
        notes=[note("a2", "Shared", "Version from B"), note("a3", "Same", "Identical body"), note("b9", "B only", "Local only")],
        docs=[dict(id="docB", name="other-name.html", text="<html>FICTIONAL SHARED DOC</html>", links=['["fx-comp-2","Fic Comp 2","Fic Maker","FC-2",[]]'])]))
    before = state(B)
    pl = plan(B, pkg_all)
    assert pl["counts"]["new"] == 1 and pl["counts"]["identical"] == 1 and pl["counts"]["conflict"] == 1, pl
    assert pl["docs"] == ["duplicate"] and pl["counts"]["newDocs"] == 0, "identical attachment detected"
    assert state(B) == before, "review stage must not modify data"
    # Unresolved conflict must not overwrite local record.
    s1 = apply(B); st = state(B)
    assert next(n for n in st["notes"] if n["id"] == "a2")["body"] == "Version from B", "unresolved conflict left local intact"
    assert st["recs"]["a1"]["cby"] == "Tech A" and st["recs"]["a1"]["by"] == "Tech A" and st["recs"]["a1"]["src"].startswith("Imported"), "original attribution kept"
    assert len(st["docs"]) == 1 and sorted(st["docs"][0]["links"]) == ['["fx-comp-1","Fic Comp 1","Fic Maker","FC-1",[]]', '["fx-comp-2","Fic Comp 2","Fic Maker","FC-2",[]]'], "attachment deduplicated, links merged"
    # Deleting one reference must not delete the shared attachment still used by the other.
    left = B.evaluate("""async()=>{const d=(await documentTransaction())[0];
      await modifyStoredDocument(d.id,cur=>({...cur,links:cur.links.filter(k=>k!==cur.links[0])}));
      const after=(await documentTransaction());return {n:after.length,links:after[0].links.length,text:await after[0].blob.text()};}""")
    assert left["n"] == 1 and left["links"] == 1 and "FICTIONAL SHARED DOC" in left["text"], left
    assert B.evaluate("knAll('snapshots').then(s=>s.length)") == 1, "recovery snapshot created before import"
    # Pending conflict stored; resolve with Keep Both, then re-import must be idempotent.
    pl = plan(B, pkg_all); assert pl["counts"]["new"] == 0 and pl["counts"]["conflict"] == 1 and pl["counts"]["identical"] == 2
    key = "note:a2"; apply(B, {key: "both"}); st = state(B)
    assert len(st["notes"]) == 5 and any(n["id"].startswith("a2~") for n in st["notes"]) and next(n for n in st["notes"] if n["id"] == "a2")["body"] == "Version from B"
    pl = plan(B, pkg_all); assert pl["counts"]["new"] == 0 and pl["counts"]["conflict"] == 0, "repeat import is idempotent"
    snapshot_ok = B.evaluate("""async()=>{const s=(await knAll('snapshots'))[0];return (await knSha(await s.blob.text()))===s.hash;}""")
    assert snapshot_ok

    # Keep Local, Use Imported and Merge on fresh conflicts.
    B.evaluate(SEED, dict(notes=B.evaluate("workspace.notes").__class__ and [dict(n) for n in B.evaluate("workspace.notes")] + [
        note("m1", "Merge me", "Local body", asset=""), note("l1", "Local keeps", "LOCAL"), note("u1", "Use imp", "LOCAL2")]))
    ca2, A2 = fresh(p, pa)  # reopen A's profile to author conflicting versions
    A2.evaluate(SEED, dict(notes=[dict(n) for n in A2.evaluate("workspace.notes")] + [
        dict(note("m1", "Merge me", "Local body", asset="Fictional Press 7")), note("l1", "Local keeps", "IMPORTED"), note("u1", "Use imp", "IMPORTED2")]))
    pkg2 = A2.evaluate("""async()=>{const it=(await knItems()).filter(i=>['note:m1','note:l1','note:u1'].includes(i.key));const o=await knBuildPackage(it,{attachments:false,scope:{type:'manual'}});return await o.blob.text();}""")
    ca2.close()
    pl = plan(B, pkg2); assert pl["counts"]["conflict"] == 3, pl
    apply(B, {"note:m1": "merge", "note:l1": "local", "note:u1": "imported"}); st = state(B)
    g = lambda i: next(n for n in st["notes"] if n["id"] == i)
    assert g("m1")["asset"] == "Fictional Press 7" and g("m1")["body"] == "Local body", "merge keeps unrelated fields and fills empty ones"
    assert g("l1")["body"] == "LOCAL" and g("u1")["body"] == "IMPORTED2"
    assert st["recs"]["u1"]["by"] == "Tech A" and st["recs"]["u1"]["rev"] == 2, "Use Imported preserves imported attribution"
    pl = plan(B, pkg2); assert pl["counts"]["conflict"] == 0, "kept-local decision remembered"

    # Invalid packages leave data unchanged.
    bad = json.loads(pkg_all); bad["records"][0]["content"]["body"] = "TAMPERED"
    snap_before = state(B)
    pl = plan(B, json.dumps(bad)); assert pl["invalid"] and "hash" in pl["invalid"][0], pl
    err = B.evaluate("""async()=>{try{await knParse('{"format":"nope"}');return 'accepted'}catch(e){return e.message}}""")
    assert "Unrecognized" in err
    assert state(B) == snap_before

    # Stale review is rejected.
    pl = plan(B, pkg_all)
    B.evaluate("persistEquipmentNotes(workspace.notes.map(n=>n.id==='b9'?{...n,body:'changed after review',updatedAt:'2026-05-01T00:00:00.000Z'}:n))")
    msg = B.evaluate("knApplyIntegrate(window.__plan).then(()=>'applied',e=>e.message)"); assert "changed after this review" in msg, msg

    # Quota failure before any write leaves data untouched.
    B.evaluate("""()=>{const orig=IDBObjectStore.prototype.put;window.__origPut=orig;IDBObjectStore.prototype.put=function(...a){if(this.name==='snapshots')throw new DOMException('quota','QuotaExceededError');return orig.apply(this,a);};}""")
    fresh_pkg = json.dumps(dict(json.loads(pkg_all)))
    pl = plan(B, fresh_pkg); keep = state(B)
    B.evaluate("window.__plan.decisions.set('note:a2',{action:'imported'})")
    msg = B.evaluate("knApplyIntegrate(window.__plan).then(()=>'applied',e=>e.message)"); assert "Not enough device storage" in msg, msg
    B.evaluate("()=>{IDBObjectStore.prototype.put=window.__origPut;}")
    assert state(B) == keep, "quota failure must not alter records"

    # Mid-import failure triggers verified rollback.
    keep = state(B)
    B.evaluate("""()=>{window.__origDT=documentTransaction;documentTransaction=function(fn){if(typeof fn==='function')return Promise.reject(new Error('simulated write failure'));return window.__origDT.apply(this,arguments);};}""")
    pl = plan(B, pkg_all); B.evaluate("window.__plan.decisions.set('note:a2',{action:'imported'})")
    # make package contain a brand-new attachment so the doc write runs
    newdoc = json.loads(pkg_all); import hashlib, base64
    raw = b"<html>FICTIONAL NEW DOC</html>"; h = hashlib.sha256(raw).hexdigest()
    newdoc["attachments"].append(dict(hash=h, name="new.html", category="Other", type="text/html", size=len(raw), createdAt=1700000000001, revision="", links=['["fx-comp-9","Fic Comp 9","Fic Maker","FC-9",[]]'], data=base64.b64encode(raw).decode()))
    pl = plan(B, json.dumps(newdoc)); B.evaluate("window.__plan.decisions.set('note:a2',{action:'imported'})")
    msg = B.evaluate("knApplyIntegrate(window.__plan).then(()=>'applied',e=>e.message)"); assert "rolled back" in msg, msg
    B.evaluate("()=>{documentTransaction=window.__origDT;}")
    assert state(B) == keep, "rollback restored the exact pre-import state"

    # Interrupted import recovery.
    snap = B.evaluate("knSnapshot('test snapshot')"); keep = state(B)
    B.evaluate("""async id=>{await persistEquipmentNotes(workspace.notes.filter(n=>n.id!=='b9'));await knPut('journal',{id:'j1',state:'writing',mode:'integrate',snapshotId:id,createdAt:new Date().toISOString()});}""", snap)
    B.reload(); B.wait_for_function("typeof knScreens==='object'")
    assert B.evaluate("knInterrupted().then(j=>j.length)") == 1
    B.evaluate("document.getElementById('knowledgeOpen').click()"); B.get_by_text("Restore pre-import snapshot").click()
    B.wait_for_function("knInterrupted().then(j=>j.length)===0" if False else "true"); B.wait_for_timeout(800)
    assert state(B) == keep and B.evaluate("knInterrupted().then(j=>j.length)") == 0, "interrupted import recovered"

    # Overwrite: partial package must not touch other categories.
    B.evaluate("""async()=>{workspace.references=workspace.references||[];}""")
    docs_before = state(B)["docs"]
    pl = plan(B, pkg_sel)
    B.evaluate("window.__plan.blockers=[]")
    B.evaluate("knApplyOverwrite(window.__plan,{full:false,cats:new Set(['notes'])})")
    st = state(B); assert [n["id"] for n in st["notes"]] == ["a1"], st["notes"]
    assert st["docs"] == docs_before, "overwriting notes did not erase documents"
    assert B.evaluate("knAll('snapshots').then(s=>s.some(x=>x.reason==='Before overwrite import'))")

    # Reload persistence.
    B.reload(); B.wait_for_function("typeof knScreens==='object'"); assert state(B)["recs"]["a1"]["cby"] == "Tech A"
    # Revision history restore.
    B.evaluate("persistEquipmentNotes(workspace.notes.map(n=>n.id==='a1'?{...n,body:'second edit',updatedAt:'2026-06-01T00:00:00.000Z'}:n))")
    ok = B.evaluate("""async()=>{const revs=(await knTx(['revisions'],false,(tx,r)=>{tx.objectStore('revisions').index('byRecord').getAll(IDBKeyRange.only('a1')).onsuccess=e=>r.v=e.target.result;})).sort((a,b)=>a.rev-b.rev);
      await knRestoreRevision('a1',revs[0]);const r=await knGet('knowledgeRecords','a1');return {n:revs.length,rev:r.rev,body:workspace.notes.find(n=>n.id==='a1').body};}""")
    assert ok["body"] == "Fictional A finding" and ok["rev"] == ok["n"] + 1 and ok["n"] >= 3, ok  # imported history + local edits survive; restore adds a new revision
    cb.close()
print("PASS:", engine, "package export/import, dedupe, conflicts, idempotency, invalid/stale/quota/rollback, interrupted recovery, overwrite scope, history restore")
