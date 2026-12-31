"""Cross-library HTML text discovery and safe excerpts, fully offline."""
import os
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        engine=os.getenv("DOCUMENT_TEST_BROWSER","chromium")
        ctx=getattr(p,engine).launch_persistent_context(profile,viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        errors=[];external=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:external.append(r.url) if r.url.startswith("https://example.org") else None)
        page.goto(url)
        page.evaluate("""async()=>{
          const link=componentFileKey(addedParts[0]);
          const html='<!doctype html><html><body><h1>Service notes QA</h1><p>Set [A.5] before reset.</p><p>Again [A.5] after inspection.</p><script>PRIVATE_SCRIPT_MARKER</script><style>PRIVATE_STYLE_MARKER</style><img src="https://example.org/track.png"></body></html>';
          const documents=[
            {name:'manual.html',text:html,type:'text/html'},
            {name:'[A.5] document.pdf',text:'%PDF-1.4\\n%%EOF',type:'application/pdf'},
            {name:'large.html',text:'<!doctype html><html><body><p>BOUNDARY_MARKER</p>'+' '.repeat(TEXT_FILE_LIMIT)+'</body></html>',type:'text/html'}
          ];
          await documentTransaction((_,store)=>{for(const d of documents)store.add({id:documentID(),byteRevision:documentID(),createdAt:Date.now(),category:docCategories[0],links:[link],name:d.name,blob:new Blob([d.text],{type:d.type})});});
        }""")
        def snapshot():
            return page.evaluate("""async()=> (await Promise.all((await documentTransaction()).map(async d=>[d.id,d.name,d.links,d.blob.size,await d.blob.text()]))).map(a=>[...a.slice(0,4),a[4].slice(0,200)])""")
        before=snapshot()
        page.evaluate("async()=>{await navigator.serviceWorker.ready;}")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.reload()
        page.fill("#homeQuery","[A.5]")
        page.locator("#homeQuery").press("Enter")
        page.click("#lookupToolsOpen")
        page.click("#universalOfflineFiles")
        expect(page.locator("#offlineCenterQuery")).to_have_value("[A.5]")
        expect(page.locator("#offlineCenterCount")).to_have_text("1 saved documents")
        page.click("#offlineTextSearch")
        expect(page.locator("#offlineTextStatus")).to_contain_text("1 HTML content matches")
        expect(page.locator("#offlineTextStatus")).to_contain_text("1 partially scanned")
        expect(page.locator("#offlineTextStatus")).to_contain_text("1 PDF/image files")
        expect(page.locator("#offlineCenterCount")).to_have_text("2 saved documents")
        expect(page.locator("#offlineCenterResults .text-excerpt mark")).to_have_text("[A.5]")
        page.get_by_role("button",name="View manual.html").click()
        expect(page.locator("#attachmentFindPanel")).to_be_visible()
        expect(page.locator("#attachmentFindStatus")).to_contain_text("2 matched excerpts")
        expect(page.locator("#attachmentFindResult mark")).to_have_text("[A.5]")
        expect(page.locator("#attachmentFindPosition")).to_have_text("1 / 2")
        page.click("#attachmentFindNext")
        expect(page.locator("#attachmentFindPosition")).to_have_text("2 / 2")
        expect(page.locator("#attachmentFindResult")).to_contain_text("after inspection")
        expect(page.frame_locator("#attachmentBody iframe").locator("h1")).to_have_text("Service notes QA")
        expect(page.locator("#attachmentBody iframe")).to_have_attribute("sandbox","")
        page.fill("#attachmentFindQuery","PRIVATE_SCRIPT_MARKER")
        page.locator("#attachmentFindForm button").click()
        expect(page.locator("#attachmentFindStatus")).to_contain_text("0 matched excerpts")
        page.click('[data-close-modal="attachmentViewer"]')
        # WebKit restores focus to the opener after a nested attachment modal.
        expect(page.locator("#attachmentViewer")).to_be_hidden()
        query=page.locator("#offlineCenterQuery")
        query.click()
        expect(query).to_be_focused()
        query.press("ControlOrMeta+A")
        query.press("Backspace")
        query.press_sequentially("PRIVATE_STYLE_MARKER")
        expect(query).to_have_value("PRIVATE_STYLE_MARKER")
        expect(page.locator("#offlineCenterCount")).to_have_text("0 saved documents")
        page.click("#offlineTextSearch")
        expect(page.locator("#offlineTextStatus")).to_contain_text("0 HTML content matches")
        expect(page.locator("#offlineCenterCount")).to_have_text("0 saved documents")
        page.fill("#offlineCenterQuery","BOUNDARY_MARKER")
        page.click("#offlineTextSearch")
        expect(page.locator("#offlineTextStatus")).to_contain_text("1 HTML content matches")
        expect(page.locator("#offlineCenterCount")).to_have_text("1 saved documents")
        page.fill("#offlineCenterQuery","[A.5]")
        expect(page.locator("#offlineCenterCount")).to_have_text("1 saved documents")
        page.click("#offlineSourcesTab")
        expect(page.locator("#offlineTextTools")).to_be_hidden()
        assert snapshot()==before
        # V5.12: filter saved documents, identify identical bytes without deletion,
        # link another component and retain revision metadata through backup.
        await_marker = page.evaluate("""async()=>{
          const docs=await documentTransaction(), original=docs.find(d=>d.name==='manual.html');
          const bytes=await original.blob.arrayBuffer();
          await documentTransaction((_,store)=>store.add({...original,id:documentID(),name:'manual copy.html',byteRevision:documentID(),blob:new Blob([bytes],{type:original.blob.type})}));
          return builtinReferences().find(r=>r.kind!=='document'&&componentFileKey(r)!==original.links[0]).designation;
        }""")
        page.click("#offlineSavedTab")
        page.evaluate("refreshOfflineCenter()")
        expect(page.locator("#offlineCenterCount")).to_have_text("4 saved documents")
        page.locator("#offlineLibraryFilters summary").click()
        page.select_option("#offlineFormat","PDF")
        expect(page.locator("#offlineCenterCount")).to_have_text("1 saved documents")
        page.select_option("#offlineFormat","HTML")
        expect(page.locator("#offlineCenterCount")).to_have_text("3 saved documents")
        page.click("#offlineDuplicates")
        expect(page.locator("#offlineDuplicateStatus")).to_contain_text("1 identical-byte groups")
        expect(page.locator("#offlineCenterCount")).to_have_text("3 saved documents")
        row=page.locator("#offlineCenterResults article").filter(has=page.locator("strong",has_text="manual copy.html"))
        row.locator("summary").first.click()
        row.get_by_label("Document revision / edition").fill("2026-A")
        row.get_by_role("button",name="Save details").click()
        expect(row).to_contain_text("Rev 2026-A")
        row.locator("summary").first.click()
        row.get_by_text("Link more components",exact=True).click()
        row.get_by_label("Find component by manufacturer or part number").fill(await_marker)
        row.locator("input[type=checkbox]").first.check()
        row.get_by_role("button",name="Link 1 selected components").click()
        expect(row).to_contain_text("2 linked references")
        result=page.evaluate("""async()=>{const b=await fullBackupPayload();const docs=await validateDocumentBackup(b);const d=docs.find(d=>d.name==='manual copy.html');return [d.revision,d.links.length]}""")
        assert result==["2026-A",2],result
        assert not external, external
        assert not errors,errors
        ctx.close()
        print(f"Offline document text search passed on {engine}")
finally:
    server.shutdown()
