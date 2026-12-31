"""Real HTTP 307 to canonical entry, legacy cached redirect and repair."""
import os, shutil, tempfile, time
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect, Error

root = Path(__file__).resolve().parents[1]
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
fixed_html = (root / "index.html").read_text()
fixed_sw = (root / "sw.js").read_text()
release = "6.6.10"
legacy_release = "6.6.3"
legacy_html = fixed_html.replace(release, legacy_release)
# Recreate the original installation and navigation path that cached a
# followed /index.html -> / redirect and returned it to a manual redirect navigation.
legacy_sw = fixed_sw.replace(release, legacy_release)
start = legacy_sw.index("await cache.addAll(files.filter")
end = legacy_sw.index("  const response=await cache.match(index)", start)
legacy_sw = legacy_sw[:start] + "await cache.addAll(files.map(url=>new Request(url,{cache:'reload'})));\n" + legacy_sw[end:]
legacy_sw = legacy_sw.replace("event.respondWith(serveNavigation());return;", "event.respondWith((async()=>{const cached=await (await caches.open(CACHE)).match(index);if(cached)return cached;return fetch(req);})());return;")

class RedirectHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?",1)[0] in ("/index.html", "/BearingSearch/index.html"):
            self.send_response(307)
            self.send_header("Location", self.path.split("?",1)[0].removesuffix("index.html"))
            self.end_headers()
            return
        super().do_GET()

with sync_playwright() as p:
    for prefix, explicit in (("", True), ("BearingSearch/", False)):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as profile:
            site = Path(tmp) / prefix
            site.mkdir(exist_ok=True)
            for file in ("manifest.webmanifest","icon.svg","icon-180.png","icon-192.png","icon-512.png"):
                shutil.copy(root/file,site/file)
            shutil.copytree(root/"vendor",site/"vendor")
            (site/"index.html").write_text(legacy_html)
            (site/"sw.js").write_text(legacy_sw)
            server = ThreadingHTTPServer(("127.0.0.1",0),partial(RedirectHandler,directory=tmp))
            Thread(target=server.serve_forever,daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/{prefix}"
            try:
                ctx = getattr(p,engine).launch_persistent_context(profile,viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                # Leave original tab open as a real user with a previously installed worker.
                page.goto(url)
                page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
                expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content",legacy_release)
                assert page.evaluate("async()=>{const r=await caches.match('index.html');return r.redirected && r.url===location.href}")
                page.evaluate("localStorage.setItem('redirect-repair-fixture','retained')")
                page.evaluate("""()=>new Promise((resolve,reject)=>{let r=indexedDB.open('redirect-repair-fixture',1);r.onupgradeneeded=()=>r.result.createObjectStore('records');r.onsuccess=()=>{let db=r.result,t=db.transaction('records','readwrite');t.objectStore('records').put('private fixture','key');t.oncomplete=()=>{db.close();resolve()};t.onerror=reject};r.onerror=reject})""")
                # Old worker really responds with a followed redirect, Chromium
                # rejects this as a network error. WebKit behavior may differ.
                broken=ctx.new_page()
                rejected=False
                try:
                    broken.goto(url,timeout=15000)
                except Error as exc:
                    assert "ERR_FAILED" in str(exc) or engine=="webkit",str(exc)
                    rejected=True
                if engine=="chromium":
                    assert rejected, "Legacy redirected cached navigation should fail in Chromium"
                broken.close()
                # SimpleHTTPRequestHandler validators use whole-second mtime.
                time.sleep(1.2)
                (site/"index.html").write_text(fixed_html)
                (site/"sw.js").write_text(fixed_sw)
                page.locator("#checkUpdate").click()
                expect(page.locator("#updateBannerTitle")).to_have_text("Update available · V"+release,timeout=60000)
                if explicit:
                    ctx.set_offline(True)
                    page.locator("#applyUpdate").click()
                    expect(page.locator("#updateWhatsNewTitle")).to_contain_text("Updated to V"+release,timeout=60000)
                    expect(page.locator("#updateWhatsNewList")).to_contain_text("offline update reload")
                else:
                    # Recovery path for a client already unable to navigate:
                    # let the waiting worker activate when all old clients close.
                    # Keep an uncontrolled blank tab alive; WebKit closes the
                    # persistent browser when its last tab is closed.
                    recovery_page=ctx.new_page()
                    page.close()
                    # Allow the waiting worker to become active with no old controlled clients.
                    time.sleep(2)
                    page=recovery_page
                    page.goto(url,timeout=60000)
                    expect(page.locator("meta[name='bearingsearch-version']")).to_have_attribute("content",release,timeout=60000)
                    expect(page.locator("#updateWhatsNew")).to_be_hidden()
                    ctx.set_offline(True)
                expect(page.locator("#homeQuery")).to_be_visible()
                assert page.evaluate("async()=>{const r=await caches.match('index.html');return !!r && !r.redirected}")
                assert page.evaluate("localStorage.getItem('redirect-repair-fixture')")=="retained"
                assert page.evaluate("""()=>new Promise((resolve,reject)=>{let r=indexedDB.open('redirect-repair-fixture');r.onsuccess=()=>{let db=r.result,q=db.transaction('records').objectStore('records').get('key');q.onsuccess=()=>{db.close();resolve(q.result)};q.onerror=reject};r.onerror=reject})""")=="private fixture"
                page.reload()
                expect(page.locator("#homeQuery")).to_be_visible()
                page.goto(url+"index.html")
                expect(page.locator("#homeQuery")).to_be_visible()
                expect(page.locator("#updateWhatsNew")).to_be_hidden()
                ctx.set_offline(False)
                # A new browser tab follows a link into the installed app (the
                # user-reported entry point), not just a reload of an old tab.
                source=ctx.new_page()
                source.set_content(f'<a href="{url}?from=chat">Open BearingSearch</a>')
                source.get_by_role("link",name="Open BearingSearch").click()
                expect(source.locator("#homeQuery")).to_be_visible()
                assert source.evaluate("localStorage.getItem('redirect-repair-fixture')")=="retained"
                # Force only the synthetic app-shell cache to miss; no local
                # records or private images are touched. Recover from network.
                assert source.evaluate("async()=>{const key=(await caches.keys()).find(k=>k.startsWith('bearingsearch-'+document.querySelector('meta[name=bearingsearch-version]').content+'-'));return (await caches.open(key)).delete('index.html')}")
                source.goto(url+'index.html?from=chat')
                expect(source.locator("#homeQuery")).to_be_visible()
                assert source.evaluate("async()=>{const r=await caches.match('index.html');return !!r && !r.redirected}")
                ctx.set_offline(True)
                source.goto(url+'?from=chat')
                expect(source.locator("#homeQuery")).to_be_visible()
                assert source.evaluate("localStorage.getItem('redirect-repair-fixture')")=="retained"
                ctx.set_offline(False)
                ctx.close()
                print("PASS:",engine,url,"real redirect legacy reproduction, repair, offline root and explicit index, retained private fixtures")
            finally:
                server.shutdown()
