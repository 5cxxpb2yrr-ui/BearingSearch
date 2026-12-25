"""Reference Center: offline browsing, source grouping, provenance, bounded fetch, fallback and backup."""
import json
import os
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
pdf=b"%PDF-1.4\n%%EOF\n"
html=b"<!doctype html><html><h1>Manufacturer guide QA</h1><script>window.unsafe=true</script><img src='https://example.org/track.png'></html>"
fixtures=[
    ["Alpha","CAT-A","https://example.org/shared.pdf#page=2","QA shared catalog"],
    ["Alpha","CAT-B","https://example.org/shared.pdf#page=4","QA shared catalog"],
    ["Beta","HTML-C","https://example.org/guide","QA HTML guide"],
    ["Beta","BLOCK-D","https://example.org/blocked.pdf","QA blocked guide"],
    ["Beta","LARGE-E","https://example.org/large.pdf","QA oversized guide"],
]
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        engine=os.getenv("DOCUMENT_TEST_BROWSER","chromium")
        ctx=getattr(p,engine).launch_persistent_context(profile,viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        errors=[];requests=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        def route(r):
            path=r.request.url
            requests.append(path)
            headers={"access-control-allow-origin":"*"}
            if "/shared.pdf" in path:r.fulfill(status=200,content_type="application/pdf",headers=headers,body=pdf)
            elif "/guide" in path:r.fulfill(status=200,content_type="text/html",headers=headers,body=html)
            elif "/large.pdf" in path:r.fulfill(status=200,headers={**headers,"content-length":"100000001"},body=pdf)
            else:r.fulfill(status=403,headers=headers,body="blocked")
        ctx.route("https://example.org/**",route)
        page.goto(url)
        # WebKit's intercepted cross-origin HTTPS responses are not reliably
        # exposed as CORS responses by Playwright. Use in-page Fetch Response
        # fixtures on that engine; Chromium still exercises network routing.
        if engine=="webkit":
            page.evaluate("""({pdf,html})=>{
              window.qaFetches=[];const real=window.fetch.bind(window);
              window.fetch=async (input,options)=>{
                const u=String(input);
                if(!u.startsWith("https://example.org/"))return real(input,options);
                if(options.credentials!=="omit"||options.referrerPolicy!=="no-referrer"||options.mode!=="cors")throw Error("Incorrect fetch options");
                window.qaFetches.push(u);
                if(u.includes("/shared.pdf"))return new Response(pdf,{headers:{"Content-Type":"application/pdf"}});
                if(u.includes("/guide"))return new Response(html,{headers:{"Content-Type":"text/html"}});
                if(u.includes("/large.pdf"))return new Response(pdf,{headers:{"Content-Length":"100000001"}});
                return new Response("blocked",{status:403});
              };
            }""",{"pdf":pdf.decode(),"html":html.decode()})
        def requested():
            return requests+(page.evaluate("window.qaFetches || []") if engine=="webkit" else [])
        page.evaluate("""rows=>{
            workspace.references=rows.map(([make,part,url,title])=>normalizeImported({module:"sensors",kind:"component",manufacturer:make,designation:part,title:make+" "+part,summary:"QA",specs:[],sources:[{title,url}]}));
            saveWorkspace();
        }""",fixtures)
        page.evaluate("document.querySelector('#offlineCenterOpen').click()")
        expect(page.locator("#offlineCenter")).to_be_visible()
        expect(page.locator("#offlineCenterCount")).to_have_text("0 saved documents")
        page.click("#offlineSourcesTab")
        page.fill("#offlineCenterQuery","QA shared catalog")
        row=page.locator("#offlineCenterResults article")
        expect(row).to_have_count(1)
        expect(row).to_contain_text("2 listed references")
        assert not requested(),requested()
        row.get_by_label("Select QA shared catalog").check()
        assert not requested(),requested()
        page.once("dialog",lambda d:d.accept())
        page.click("#offlineBatch")
        expect(page.locator("#offlineBatchResults")).to_contain_text("Saved:")
        expect(row).to_contain_text("2/2 linked")
        assert len([x for x in requested() if "/shared.pdf" in x])==1
        def docs():
            return page.evaluate("async()=> (await documentTransaction()).map(({id,name,links,source})=>({id,name,links,source}))")
        first=docs()[0]
        assert len(first["links"])==2 and first["source"]["url"]=="https://example.org/shared.pdf"
        # One batch with a good HTML source, a blocked source and oversized source.
        page.fill("#offlineCenterQuery","QA")
        # Source results may contain other local QA references only; fixtures are 4 groups.
        for name in ["QA HTML guide","QA blocked guide","QA oversized guide"]:
            page.get_by_label("Select "+name,exact=True).check()
        page.once("dialog",lambda d:d.accept())
        page.click("#offlineBatch")
        expect(page.locator("#offlineCenterStatus")).to_contain_text("Batch finished")
        expect(page.locator("#offlineBatchResults")).to_contain_text("Saved:")
        expect(page.locator("#offlineBatchResults")).to_contain_text("QA blocked guide")
        expect(page.locator("#offlineBatchResults")).to_contain_text("QA oversized guide")
        expect(page.locator("#offlineBatchResults")).to_contain_text("100 MB file limit")
        assert len(docs())==2,docs()
        # Manual fallback, explicitly attributed.
        blocked=page.locator("#offlineCenterResults article").filter(has_text="QA blocked guide")
        page.once("dialog",lambda d:d.accept())
        with page.expect_file_chooser() as chooser:
            blocked.get_by_role("button",name="Attach downloaded copy").click()
        chooser.value.set_files({"name":"downloaded.html","mimeType":"text/html","buffer":html})
        expect(page.locator("#offlineCenterStatus")).to_contain_text("User-attributed source copy")
        assert len(docs())==3
        # Source copy is immediately present from an exact component, no duplicate bytes.
        page.click("#offlineCenterBack")
        page.evaluate("openComponentSources(workspace.references[1])")
        expect(page.locator(".spec-files > button",has_text="View attachment")).to_be_visible()
        page.click(".spec-files > details > summary")
        expect(page.locator("#componentSources .document-row")).to_contain_text("QA-shared-catalog.pdf")
        expect(page.locator("#componentSources .document-row")).to_contain_text("Downloaded from source")
        page.locator('#componentSources [data-close-modal]').click()
        page.evaluate("async()=>{await navigator.serviceWorker.ready;}")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.reload()
        page.evaluate("document.querySelector('#offlineCenterWorkspace').click()")
        page.fill("#offlineCenterQuery","HTML-C")
        expect(page.locator("#offlineCenterCount")).to_have_text("1 saved documents")
        page.get_by_role("button",name="View QA-HTML-guide.html").click()
        expect(page.frame_locator("#attachmentBody iframe").locator("h1")).to_have_text("Manufacturer guide QA")
        assert not any("track.png" in x for x in requests)
        page.click('[data-close-modal="attachmentViewer"]')
        expect(page.locator("#attachmentViewer")).to_be_hidden()
        expect(page.locator("#attachmentBody iframe")).to_have_count(0)
        expect(page.locator("#offlineCenter")).to_be_visible()
        # Exercise an actual focused keyboard edit after the viewer returns focus.
        # Two distinct queries each match one result, so verify the intermediate
        # unfiltered state and the typed value rather than accepting a stale count.
        query=page.locator("#offlineCenterQuery")
        query.click()
        expect(query).to_be_focused()
        expect(query).to_have_value("HTML-C")
        query.press("ControlOrMeta+A")
        query.press("Backspace")
        expect(query).to_have_value("")
        expect(page.locator("#offlineCenterCount")).to_have_text("3 saved documents")
        expect(page.locator("#offlineCenterResults article")).to_have_count(3)
        query.press_sequentially("CAT-B")
        expect(query).to_have_value("CAT-B")
        expect(page.locator("#offlineCenterCount")).to_have_text("1 saved documents")
        # The previous HTML-C filter also had one result; count alone is not a readiness guard.
        shared=page.locator("#offlineCenterResults article").filter(has_text="QA-shared-catalog.pdf")
        expect(shared).to_have_count(1)
        expect(shared).to_be_visible()
        shared.get_by_text("Manage document & links",exact=True).click()
        unlink=shared.get_by_role("button",name="Unlink Alpha CAT-B",exact=True)
        expect(unlink).to_be_visible()
        page.once("dialog",lambda d:d.accept())
        unlink.click()
        expect(page.locator("#offlineCenterCount")).to_have_text("0 saved documents")
        assert len(docs())==3
        # Offline linking of existing catalog bytes through source grouping.
        page.click("#offlineSourcesTab")
        page.fill("#offlineCenterQuery","QA shared catalog")
        expect(page.locator("#offlineCenterResults")).to_contain_text("1/2 linked")
        page.get_by_label("Select QA shared catalog").check()
        page.once("dialog",lambda d:d.accept())
        page.click("#offlineBatch")
        expect(page.locator("#offlineBatchResults")).to_contain_text("Linked saved copy")
        assert len(docs())==3 and len(docs()[0]["links"])==2
        assert page.evaluate("async()=>await (await documentTransaction()).find(d=>d.name==='QA-shared-catalog.pdf').blob.text()")==pdf.decode()
        # Source metadata included in schema 2 and validated on restore, including HTTPS checks.
        backup=page.evaluate("fullBackupPayload()")
        assert backup["schema"]==2 and all(d.get("source") for d in backup["documents"])
        validated=page.evaluate("async b=>(await validateDocumentBackup(b)).map(d=>d.source)",backup)
        assert len(validated)==3 and any(x["method"]=="attached" for x in validated)
        bad=json.loads(json.dumps(backup));bad["documents"][0]["source"]["url"]="http://example.org/"
        assert page.evaluate("async b=>{try{await validateDocumentBackup(b);return false}catch{return true}}",bad)
        assert not errors,errors
        print("PASS:",engine,"source grouping, reviewed batch, blocked/oversized fallback, local provenance, offline viewing and linking, validated backup")
        ctx.close()
finally:
    server.shutdown()
