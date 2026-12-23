"""V5.31.0 knowledge UI: modal navigation, export checkpoint rules, overwrite confirmation, legacy backups, offline. Fictional data."""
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
N = lambda i, t, b: dict(id=i, component=None, title=t, asset="", serial="", body=b, createdAt="2026-03-01T00:00:00.000Z", updatedAt="2026-03-01T00:00:00.000Z")
btn = lambda page, name: page.locator("#knBody button", has_text=name).first

with sync_playwright() as p, TemporaryDirectory() as prof, TemporaryDirectory() as tmp:
    ctx = getattr(p, engine).launch_persistent_context(prof, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, accept_downloads=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page(); page.set_default_timeout(20000)
    errors = []; page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url); page.wait_for_function("typeof knScreens==='object'")
    page.evaluate("persistEquipmentNotes([%s,%s])" % (json.dumps(N("u1", "UI one", "Fictional UI body")), json.dumps(N("u2", "UI two", "Another fictional body"))))
    ctx.set_offline(True)  # the entire sharing workflow must work without a network

    # --- modal navigation: Close at menu, Back from sub-screens, Home exits ---
    page.evaluate("document.getElementById('knowledgeOpen').click()"); page.wait_for_selector("#knBody button")
    assert page.locator("#knBack").inner_text() == "Close" and page.locator("#knDialog-home").count() == 1
    btn(page, "Export Knowledge").click(); page.wait_for_selector("text=Will be exported")
    assert page.locator("#knBack").inner_text() == "Back"
    for b in ("#knBack", "#knDialog-home"):
        assert page.locator(b).bounding_box()["height"] >= 36, "touch target too small: " + b
    page.locator("#knBack").click(); page.wait_for_selector("text=Import Knowledge")
    for name, title in (("Technician Profile", "Technician profile"), ("Revision History", "Revision history"), ("Recovery & Backups", "Recovery & backups")):
        btn(page, name).click(); page.wait_for_function("t=>document.getElementById('knTitle').textContent===t", arg=title); page.locator("#knBack").click(); page.wait_for_selector("text=Import Knowledge")

    # --- profile saves and attributes new edits ---
    btn(page, "Technician Profile").click(); page.fill("#knProfile_name", "Tech UI"); page.fill("#knProfile_initials", "TU"); btn(page, "Save profile").click(); page.wait_for_selector("text=Profile saved"); page.locator("#knBack").click()
    page.evaluate("persistEquipmentNotes(workspace.notes.map(n=>n.id==='u1'?{...n,body:'edited by profile',updatedAt:'2026-03-02T00:00:00.000Z'}:n))")
    assert page.evaluate("knGet('knowledgeRecords','u1').then(r=>r.modifiedBy.name)") == "Tech UI"
    assert page.evaluate("knGet('knowledgeRecords','u2').then(r=>r.modifiedBy)") is None, "legacy/unedited records stay unattributed"

    # --- export: cancelled share does not advance the checkpoint; download does ---
    btn(page, "Export Knowledge").click(); page.wait_for_selector("text=Will be exported")
    assert page.evaluate("knMetaGet('exportCheckpoint')") is None, "opening the export modal must not advance the checkpoint"
    page.evaluate("()=>{navigator.canShare=()=>true;navigator.share=()=>Promise.reject(new DOMException('cancel','AbortError'));}")
    btn(page, "Generate package").click(); page.wait_for_selector("#knBody button:has-text('Download file')")
    btn(page, "Share").click(); page.wait_for_selector("text=Export cancelled")
    assert page.evaluate("knMetaGet('exportCheckpoint')") is None, "cancelled export advanced the checkpoint"
    with page.expect_download() as d: btn(page, "Download file").click()
    out = Path(tmp) / "pkg.json"; d.value.save_as(out); pkg = json.loads(out.read_text())
    assert pkg["format"] == "BearingSearch.knowledge" and len(pkg["records"]) == 2 and pkg["source"]["name"] == "Tech UI"
    assert len(page.evaluate("knMetaGet('exportCheckpoint').then(c=>Object.keys(c.hashes))")) == 2
    page.locator("#knBack").click()

    # --- import review modal; overwrite needs explicit confirmation ---
    page.evaluate("persistEquipmentNotes(workspace.notes.filter(n=>n.id!=='u2'))")
    page.set_input_files("#knFile", str(out)); page.wait_for_selector("text=Review import")
    body = page.locator("#knBody").inner_text()
    for t in ("New records: 1", "Identical records (skipped): 1", "Conflicting records: 0", "Source: Tech UI"): assert t in body, (t, body)
    assert page.locator("input[name=knMode]").first.is_checked(), "Integrate must be the default"
    page.locator("input[name=knMode][value=overwrite]").check()
    apply_btn = btn(page, "Apply Overwrite"); assert apply_btn.is_disabled()
    page.locator("#knBody label", has_text="Notes & troubleshooting").locator("input").check()
    assert apply_btn.is_disabled(), "still needs the explicit confirmation"
    page.check("#knOverwriteConfirm"); assert btn(page, "Apply Overwrite").is_enabled()
    page.locator("input[name=knMode][value=integrate]").check()
    btn(page, "Apply Import").click(); page.wait_for_selector("text=Import verified and complete")
    assert sorted(page.evaluate("workspace.notes.map(n=>n.id)")) == ["u1", "u2"]
    assert page.evaluate("knAll('snapshots').then(s=>s.length)") >= 1
    page.locator("#knBody button", has_text="Back to menu").click()

    # --- legacy schema-1 and schema-2 workspace backups import without a crash ---
    s2 = page.evaluate("fullBackupPayload().then(JSON.stringify)")
    for schema in (2, 1):
        v = json.loads(s2); v["schema"] = schema
        if schema == 1: v.pop("documents", None)
        res = page.evaluate("""async t=>{const p=await knParse(t),pl=await knPlan(p);return {type:p.type,schema:p.schema,notes:pl.counts.identical}}""", json.dumps(v))
        assert res["type"] == "workspace" and res["schema"] == schema and res["notes"] >= 2, res
    ctx.set_offline(False)
    assert not errors, errors
    ctx.close()
print("PASS:", engine, "modal navigation, profile attribution, checkpoint rules, review modal, overwrite confirmation, legacy backups, offline workflow")
