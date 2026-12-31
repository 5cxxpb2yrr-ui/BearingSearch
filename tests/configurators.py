"""Manufacturer tool hub, SEW draft and bounded related-variant filter."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect
import re
import subprocess
from urllib.parse import urlparse, parse_qs

root = Path(__file__).resolve().parents[1]
subprocess.run(["node", "--test", str(root / "search-worker/test.mjs")], check=True)
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
engine = os.getenv("DOCUMENT_TEST_BROWSER", "chromium")
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        ctx = getattr(p, engine).launch_persistent_context(profile, viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        oring_requests=[]
        page.on("request",lambda req: oring_requests.append(req.url) if "://oringspec.com/" in req.url else None)
        page.goto(url)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        # SEW gear-unit family documents and the direct Gearboxes entry expose
        # the same contextual seal identification guide without guessing fitment.
        page.click("#home-gearboxes")
        page.click("#gearShaftSealOpen")
        panel=page.locator("#gearShaftSealBody #gearShaftSealGuide")
        expect(panel).to_contain_text("model and serial")
        expect(panel.get_by_role("link",name="SEW · Official oil seal guideline ↗")).to_have_attribute("href","https://media.sew-eurodrive.com/sew_de/media/nocms_media/up_to_date/up-to-date-oil-seal-guideline-en.pdf")
        expect(panel.get_by_role("link",name="SEW · Factory product-data lookup (enter serial on SEW website) ↗")).to_have_attribute("href","https://www.sew-eurodrive.de/os/dsc/")
        panel.get_by_role("button",name="Identify SEW gear unit model").click()
        expect(page.locator("#gearDecodeDialog")).to_be_visible()
        page.fill("#gearDecodePart","K47")
        page.click("#gearDecodeRun")
        expect(page.locator("#gearDecodeResult")).to_contain_text("K47")
        page.click("#gearDecodeDialog-home")
        page.click("#home-gearboxes")
        page.click("#gearboxOpen")
        page.fill("#universalQuery","SEW K series design codes")
        page.get_by_role("button",name="View details: SEW K series design codes",exact=True).click()
        panel=page.locator("#referenceDetailBody #gearboxShaftSealHelp")
        expect(panel).to_contain_text("family reference, not an identified installed gear unit")
        expect(panel).to_contain_text("Do not infer a replacement part number")
        expect(panel.get_by_role("link",name="SEW · Official oil seal guideline ↗")).to_have_attribute("href","https://media.sew-eurodrive.com/sew_de/media/nocms_media/up_to_date/up-to-date-oil-seal-guideline-en.pdf")
        panel.get_by_role("button",name="Open OEM sources").click()
        expect(page.locator("#componentSourceBody")).to_contain_text("SEW K series design codes")
        page.click("#componentSources-home")
        # V6 discovery uses synthetic examples only; no private directory is committed.
        page.click("#discoveryOpenDirectory")
        page.click("#discSettingsTab")
        page.locator("#discImport").set_input_files({"name":"seed.csv","mimeType":"text/csv","buffer":b'manufacturer,source_aliases,verification_status\nExample Automation,Example Alias,unverified\nFixture Brand,Fixture Alias,unverified\n'})
        expect(page.locator("#discImportStatus")).to_contain_text("2 manufacturers")
        page.click("#discIntegrate")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discDirectoryTab")
        page.fill("#discFilter","Example Alias")
        expect(page.locator("#discDirectoryCount")).to_contain_text("2 private manufacturers")
        page.get_by_role("button", name="Browse product families", exact=True).click()
        expect(page.locator("#discMaker")).to_have_value("Example Automation")
        expect(page.locator("#discQuery")).to_have_value("product families catalog")
        page.click("#discSettingsTab")
        page.fill("#discEndpoint","https://gateway.example/search")
        page.fill("#discToken","session-secret-fixture")
        page.click("#discConnect")
        expect(page.locator("#discConnectionStatus")).to_contain_text("Connection saved")
        # Stub the external service only; all IndexedDB and UI flows are real.
        page.evaluate("""() => {
          const nativeFetch=window.fetch.bind(window);
          window.fetch=(url, options)=>{
            if(url!=='https://gateway.example/search')return nativeFetch(url,options);
            const body=JSON.parse(options.body);
            if(body.query!=='Example Automation product families catalog'||options.headers.Authorization!=='Bearer session-secret-fixture')throw Error('Unexpected outbound data');
            return Promise.resolve(new Response(JSON.stringify({results:[{title:'Fixture product catalog',url:'https://example.com/catalog',content:'A synthetic source.'},{title:'Unsafe fixture',url:'javascript:alert(1)',content:'Ignored'}]}),{status:200}));
          };
        }""")
        page.click("#discSearchTab")
        page.click("#discLegacyRun")
        expect(page.locator("#discStatus")).to_contain_text("1 online results")
        expect(page.locator("#discResults")).to_contain_text("Fixture product catalog")
        expect(page.locator("#discResults")).not_to_contain_text("Unsafe fixture")
        page.click("#discSettingsTab")
        page.locator("#discImport").set_input_files({"name":"more.csv","mimeType":"text/csv","buffer":b'manufacturer,source_aliases,verification_status\nExample Automation,New Alias,unverified\nThird Example,,unverified\n'})
        page.click("#discIntegrate")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discDirectoryTab")
        page.fill("#discFilter","New Alias")
        expect(page.locator("#discDirectoryCount")).to_have_text("3 private manufacturers · 1 matching entries")
        page.click("#discSettingsTab")
        with page.expect_download() as download:
            page.click("#discExport")
        import json
        backup=json.loads(Path(download.value.path()).read_text())
        assert len(backup["manufacturers"])==3 and len(backup["searches"])==1
        assert "session-secret-fixture" not in json.dumps(backup)
        page.locator("#discImport").set_input_files({"name":"replacement.csv","mimeType":"text/csv","buffer":b'manufacturer,source_aliases,verification_status\nReplacement Example,,unverified\n'})
        page.once("dialog",lambda d:d.accept())
        page.click("#discOverwrite")
        expect(page.locator("#discImportStatus")).to_contain_text("Import complete")
        page.click("#discDirectoryTab")
        page.fill("#discFilter","Replacement")
        expect(page.locator("#discDirectoryCount")).to_have_text("1 private manufacturers · 1 matching entries")
        page.click("#discoveryBack")
        ctx.set_offline(True)
        page.reload()
        page.click("#discoveryOpenHome")
        page.fill("#discQuery","product families catalog")
        page.click("#discSaved")
        expect(page.locator("#discResults")).to_contain_text("Fixture product catalog")
        page.click("#discRun")
        expect(page.locator("#discStatus")).to_contain_text("Offline")
        expect(page.locator("#discResults")).to_contain_text("Fixture product catalog")
        page.click("#discoveryBack")
        ctx.set_offline(False)
        # Synthetic cache fixture: verify offline image requests without relying on an OEM host.
        page.evaluate("""async () => {
          const bytes=Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGPomLkKiBggFAAxugctG6y9twAAAABJRU5ErkJggg=='),c=>c.charCodeAt(0));
          const cache=await caches.open('bearingsearch-product-images-v1');
          for(const source of productVisualSources)for(const url of [source.url,source.fallback?.url].filter(Boolean))await cache.put(url,new Response(bytes,{headers:{'Content-Type':'image/png'}}));
        }""")
        ctx.set_offline(True)
        page.reload()
        expect(page.locator("#homeQuery")).to_be_visible()
        # New modules: size lookup and candidate comparison still work without a network.
        page.click("#home-seals")
        page.click("#browse-seals")
        expect(page.locator("#universalModule")).to_have_value("seals")
        page.fill("#universalQuery", "30 × 47 × 7 mm")
        expect(page.locator("#universalCount")).to_have_text("5 references")
        page.get_by_role("button",name="View details: SKF 30X47X7 HMSA10 RG",exact=True).click()
        expect(page.locator("#referenceDetailBody")).to_contain_text("Same listed dimensions")
        page.get_by_role("button",name="Compare 7992928",exact=True).click()
        expect(page.locator("#industrialCompareResult")).to_contain_text("Freudenberg 7992928")
        expect(page.locator("#industrialCompareResult")).to_contain_text("Different / review")
        page.click('[data-close-modal="industrialCompare"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        # O-ring size records are catalog dimensions, not fit approvals.
        page.click("#universalClose")
        expect(page.locator("#homeGroup-seals")).to_contain_text("Seals & O-rings")
        expect(page.locator("#homeGroup-seals a.oring-spec-link")).to_have_attribute("href","https://oringspec.com/")
        page.click("#browse-orings")
        expect(page.locator("#oringSpecLookup > a")).to_have_attribute("href","https://oringspec.com/")
        expect(page.locator("#universalTitle")).to_have_text("O-ring lookup")
        assert "saved candidates" in page.locator("#oringHomeCount").inner_text()
        expect(page.locator("#universalResults button[aria-label^='View details:']")).to_have_count(0)
        for query, name, size in [("P-15","JIS B2401 P-15","14.8 mm ID × 2.4 mm"),("P-16","JIS B2401 P-16","15.8 mm ID × 2.4 mm"),("AS568-114","AS568 -114","15.54 mm ID × 2.62 mm")]:
            page.fill("#universalQuery",query)
            preferred={"P-15":"jis/P15","P-16":"jis/P16","AS568-114":"as568/114"}[query]
            card=page.locator("#universalResults .visual-reference-card").filter(has_text=name)
            link=card.locator("a.oring-spec-link")
            expect(link).to_have_attribute("href","https://oringspec.com/"+preferred)
            expect(link).to_have_attribute("rel","noopener noreferrer")
            page.locator("#universalResults").get_by_role("button",name="View details: "+name,exact=True).click()
            expect(page.locator("#referenceDetailBody a.oring-spec-link")).to_have_attribute("href","https://oringspec.com/"+preferred)
            expect(page.locator("#referenceDetailBody")).to_contain_text(size)
            expect(page.locator("#referenceDetailBody")).to_contain_text("Compound / material")
            expect(page.locator("#referenceDetailBody")).to_contain_text("do not establish interchangeability")
            page.click('[data-close-modal="referenceDetailDialog"]')
        expect(page.locator("#referenceDetailDialog")).to_be_hidden()
        query=page.locator("#universalQuery")
        query.click()
        expect(query).to_be_focused()
        query.press("ControlOrMeta+A")
        query.press("Backspace")
        expect(query).to_have_value("")
        query.press_sequentially("15.8 × 2.4 mm")
        expect(query).to_have_value("15.8 × 2.4 mm")
        expect(page.locator("#universalResults").get_by_role("button",name="View details: JIS B2401 P-16",exact=True)).to_be_visible()
        expect(page.locator("#universalResults").get_by_role("button",name="View details: JIS B2401 P-15",exact=True)).to_have_count(0)
        page.wait_for_function("async()=> (await knowledgeMeta(SEARCH_LIBRARY_KEY)||[]).some(s=>s.query==='15.8 × 2.4 mm'&&s.candidates.some(r=>r.title==='JIS B2401 P-16')&&s.candidates.every(r=>r.sources.length>0))")
        page.fill("#universalQuery","AN114")
        page.get_by_role("button",name="View details: Wonyoung AN-114",exact=True).click()
        expect(page.locator("#referenceDetailBody a.oring-spec-link")).to_have_attribute("href","https://oringspec.com/")
        expect(page.locator("#referenceDetailBody a.oring-spec-link")).to_contain_text("general")
        expect(page.locator("#referenceDetailBody")).to_contain_text("15.54 mm ID × 2.62 mm")
        expect(page.locator("#referenceDetailBody")).to_contain_text("Same listed dimensions")
        expect(page.locator("#referenceDetailBody")).to_contain_text("do not establish interchangeability")
        page.get_by_role("button",name="Compare -114",exact=True).click()
        expect(page.locator("#industrialCompareResult")).to_contain_text("AS568 -114")
        page.click('[data-close-modal="industrialCompare"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.fill("#universalQuery","AN999")
        expect(page.locator("#universalResults")).not_to_contain_text("Wonyoung AN-999")
        assert not oring_requests,oring_requests
        assert page.evaluate("""()=>{const rows=builtinReferences(),rod=rows.find(r=>r.id==='seals:doc:conquest-rod'),cyl=rows.find(r=>r.module==='pneumatics'&&r.specs.some(s=>s.key==='technology'&&s.value==='Hydraulic')),oring=rows.find(r=>r.id==='oring:jis-p16');return rodSealGuideRelevant(rod)&&rodSealGuideRelevant(cyl)&&!rodSealGuideRelevant(oring)&&!rodSealGuideRelevant(rows.find(r=>r.module==='seals'&&r.specs.some(s=>s.value==='Radial shaft seal')))}""")
        expect(page.locator("#homeGroup-seals a.seal-guide-link[href*='conquestseal']")).to_have_attribute("href","https://conquestseal.com/guides/hydraulic-rod-seal-installation")
        page.fill("#universalQuery","hydraulic rod seal installation")
        page.get_by_role("button",name="View details: Conquest Seal · Hydraulic rod seal installation",exact=True).click()
        expect(page.locator("#referenceDetailBody a.seal-guide-link[href*='conquestseal']")).to_have_attribute("href","https://conquestseal.com/guides/hydraulic-rod-seal-installation")
        expect(page.locator("#referenceDetailBody")).to_contain_text("depressurize and lock out")
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.fill("#universalQuery","SKF Hydraulic seals and guides")
        page.get_by_role("button",name="View details: SKF · Hydraulic seals and guides",exact=True).click()
        links=page.locator("#referenceDetailBody a.seal-guide-link")
        expect(links).to_have_count(7)
        for anchor in [3,15,18,36,52,60,67]:
            expect(page.locator(f"#referenceDetailBody a.seal-guide-link[href$='#page={anchor}']")).to_have_count(1)
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.fill("#universalQuery","SKF Industrial shaft seals")
        page.get_by_role("button",name="View details: SKF · Industrial shaft seals",exact=True).click()
        expect(page.locator("#referenceDetailBody a.seal-guide-link")).to_have_count(11)
        for anchor in [17,20,48,58,87,89,234,242,274,294,305]:
            expect(page.locator(f"#referenceDetailBody a.seal-guide-link[href$='#page={anchor}']")).to_have_count(1)
        page.click('[data-close-modal="referenceDetailDialog"]')
        assert page.evaluate("""()=>{const rows=builtinReferences(),radial=rows.find(r=>r.module==='seals'&&r.specs.some(s=>s.value==='Radial shaft seal')),oring=rows.find(r=>r.id==='oring:jis-p16');return skfShaftSealPages(radial).join(',')==='58,20,48,87'&&!skfShaftSealPages(oring).length&&!skfHydraulicSealPage(radial)}""")
        assert page.evaluate("""()=>{const container=document.createElement('div');gearboxShaftSealHelp(container,{kind:'component',module:'gearboxes',manufacturer:'SEW-EURODRIVE',summary:'gear unit'});const linked=container.querySelectorAll('a').length===5&&Array.from(container.querySelectorAll('a')).some(a=>a.href.endsWith('up-to-date-oil-seal-guideline-en.pdf'))&&container.textContent.includes('shaft diameter');const other=document.createElement('div');gearboxShaftSealHelp(other,{kind:'component',module:'motors',manufacturer:'SEW-EURODRIVE',summary:'AC induction motor'});return linked&&!other.children.length}""")
        assert page.evaluate("oringCatalogDocuments().length") == 5
        assert page.evaluate("oringReferences().every(r=>r.sources.length===1 && r.specs.find(f=>f.key==='compound').value===null)")
        page.click("#universalClose")
        page.click('[data-close-modal="homeGroup-seals"]')
        page.click("#home-pumps")
        page.click("#browse-pumps")
        expect(page.locator("#universalModule")).to_have_value("pumps")
        page.fill("#universalQuery","NDP-25BAN")
        page.get_by_role("button",name="View details: Yamada NDP-25BAN",exact=True).click()
        expect(page.locator("#referenceDetailBody")).to_contain_text("Same listed pump type")
        page.get_by_role("button",name="Compare NDP-25BAT",exact=True).click()
        expect(page.locator("#industrialCompareResult")).to_contain_text("PTFE")
        page.click('[data-close-modal="industrialCompare"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.click("#universalClose")
        page.click('[data-close-modal="homeGroup-pumps"]')
        assert page.evaluate("npParseText('SKF\\n30X47X7 HMSA10 RG').kind") == "seals"
        assert page.evaluate("npParseText('Yamada\\nNDP-25BAN').kind") == "pumps"
        assert page.evaluate("npParseText('Hydraulic pump').kind") == "pumps"
        assert page.evaluate("sealPumpReferences().length") == 23
        assert page.evaluate("sealPumpReferences().every(r=>r.sources.length && r.sources.every(s=>safeURL(s.url)))")
        # Valve and coil lookup, sources, photos and comparison with the network disabled.
        page.click("#home-valves")
        page.click("#browse-valves")
        page.fill("#universalQuery","00209276")
        page.get_by_role("button",name="View details: Bürkert 6013 / 209276",exact=True).click()
        detail=page.locator("#referenceDetailBody")
        expect(detail).to_contain_text("Same listed valve function")
        expect(detail).to_contain_text("G1/8")
        expect(detail.locator('img').first).to_be_visible()
        page.wait_for_function("document.querySelector('#referenceDetailBody img')?.naturalWidth > 0")
        detail.get_by_role("button",name="Compare 6013 / 466291",exact=True).click()
        expect(page.locator("#industrialCompareResult")).to_contain_text("NPT1/4")
        expect(page.locator("#industrialCompareResult")).to_contain_text("Unknown / review")
        page.click('[data-close-modal="industrialCompare"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.fill("#universalQuery","Burkert 6013")
        expect(page.get_by_role("button",name="View details: Bürkert 6013 / 209276",exact=True)).to_be_visible()
        page.click("#universalClose")
        page.click('[data-close-modal="homeGroup-valves"]')
        page.click("#home-solenoids")
        page.click("#browse-solenoids")
        page.fill("#universalQuery","34411")
        page.get_by_role("button",name="View details: Festo MSFG-24/42-50/60-OD",exact=True).click()
        expect(detail).to_contain_text("Same listed AC or DC rating")
        expect(detail).to_contain_text("42 V")
        expect(detail.get_by_role("button",name="Compare MSFG-24/42-50/60",exact=True)).to_be_visible()
        assert not detail.get_by_role("button",name="Compare MSFW-24-50/60-OD",exact=True).count()
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.click("#universalClose")
        page.click('[data-close-modal="homeGroup-solenoids"]')
        assert page.evaluate("npParseText('Burkert\\n00209276').kind") == "valves"
        assert page.evaluate("npParseText('Festo\\n34411').kind") == "solenoids"
        assert page.evaluate("valveSolenoidReferences().length") == 26
        assert page.evaluate("valveSolenoidReferences().every(r=>r.sources.length && r.sources.every(s=>safeURL(s.url)))")
        page.click("#home-library")
        page.click("#configuratorOpen-library")
        hub = page.locator("#configuratorDialog")
        expect(hub).to_be_visible()
        expect(page.locator("#configuratorCount")).to_have_text("49 tools · 29 manufacturers")
        assert page.evaluate("configuratorTools.every(t=>safeURL(t.url)) && new Set(configuratorTools.map(t=>t.id)).size===configuratorTools.length")
        for brand, key in [("TPC","tpc"), ("Siemens","siemens-tia"), ("SMC","smc"), ("Omron","omron"), ("Keyence","keyence")]:
            page.fill("#configuratorQuery",brand)
            card=page.locator(f'[data-tool="{key}"]')
            expect(card).to_be_visible()
            expect(card.locator("a")).to_have_attribute("target","_blank")
            expect(card.locator("a")).to_have_attribute("rel","noopener noreferrer")
        for brand, key in [("Mitsubishi Electric","mitsubishi-servo"),("Allen-Bradley","rockwell-lifecycle"),("Schneider Electric","schneider-xref"),("Balluff","balluff-rfid"),("Banner Engineering","banner-catalog"),("Yaskawa","yaskawa-servo"),("SKF","skf-mount"),("NTN","ntn-calc"),("SNR","snr"),("Timken","timken")]:
            page.select_option("#configuratorPriority", "Rockwell / Allen-Bradley" if brand == "Allen-Bradley" else brand)
            expect(page.locator(f'[data-tool="{key}"]')).to_be_visible()
        page.fill("#configuratorQuery","AB")
        expect(page.locator('[data-tool="rockwell-lifecycle"]')).to_be_visible()
        expect(page.locator('[data-tool="balluff"]')).to_have_count(0)
        page.select_option("#configuratorPurpose","replacement")
        expect(page.locator('[data-tool="rockwell-lifecycle"]')).to_be_visible()
        expect(page.locator('[data-tool="rockwell-pcdc"]')).to_have_count(0)
        page.select_option("#configuratorPurpose","")
        page.fill("#configuratorQuery","Banner")
        page.locator('[data-tool="banner"]').get_by_role("button",name="Offline listed sensor models").click()
        expect(page.locator("#part-manufacturer")).to_have_value("Banner")
        assert page.locator("#part-manufacturer option").count() == 1
        page.locator('#orderDialog [data-close-modal]').click()
        page.fill("#configuratorQuery","SNR")
        card = page.locator('[data-tool="snr"]')
        expect(card.locator("a")).to_have_attribute("href","https://eshop.ntn-snr.com/en/")
        card.get_by_role("button",name="Offline listed ball bearings").click()
        expect(page.locator("#part-manufacturer")).to_have_value("SNR")
        assert page.locator("#part-manufacturer option").count() == 1
        page.locator('#orderDialog [data-close-modal]').click()
        assert page.evaluate("configuratorBrand('SNR 6210ZZ')") == "SNR"
        page.fill("#configuratorQuery","Timken")
        card = page.locator('[data-tool="timken"]')
        card.get_by_role("button",name="Offline listed ball bearings").click()
        expect(page.locator("#part-manufacturer")).to_have_value("Timken")
        assert page.locator("#part-manufacturer option").count() == 1
        page.locator('#orderDialog [data-close-modal]').click()
        assert page.evaluate("configBuilderRows(configuratorTools.find(t=>t.id==='timken')).length") == 3
        assert page.evaluate("data.find(r=>r.part==='6205-2RS-C3'&&r.mfg==='Timken').speed") == 8900
        assert page.evaluate("data.find(r=>r.part==='6205-2RZ-C3'&&r.mfg==='Timken').speed") == 13000
        assert page.evaluate("configuratorBrand('Allen Bradley 25B-D4P0N104')") == "Rockwell / Allen-Bradley"
        assert page.evaluate("configuratorBrand('TIMKEN 6205-2RS-C3')") == "Timken"
        assert page.evaluate("configuratorBrand('25B-D4P0N104')") == "Rockwell / Allen-Bradley"
        assert page.evaluate("configLocalRefs(configuratorTools.find(t=>t.id==='banner')).every(r=>configSameBrand(r.manufacturer,'Banner Engineering'))")
        query = page.locator("#configuratorQuery")
        query.click()
        query.fill("no matching company")
        expect(query).to_have_value("no matching company")
        query.press("Tab")
        expect(page.locator("#configuratorResults")).to_contain_text("No matching tool")
        page.fill("#configuratorQuery","")
        page.select_option("#configuratorCategory","pneumatics")
        expect(page.locator('[data-tool="tpc"]')).to_be_visible()
        expect(page.locator('[data-tool="siemens-tia"]')).to_have_count(0)
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            assert hub.evaluate("d=>d.scrollWidth<=d.clientWidth+1"),width
        page.set_viewport_size({"width":390,"height":844})
        page.locator('[data-tool="smc"]').get_by_role("button",name="Offline SMC CQ2 builder").click()
        expect(page.locator("#orderFamily")).to_have_value("cq2")
        page.locator('#orderDialog [data-close-modal]').click()
        page.click("#configuratorDialog-home")
        expect(page.locator("#homeView")).to_be_visible()
        page.fill("#homeQuery","KF47DRN80M4/BE1HR/ACB1/TF")
        page.locator("#homeQuery").press("Enter")
        preview=page.locator("#universalSewPreview")
        expect(preview).to_contain_text("KF47")
        expect(preview).to_contain_text("Han 10E")
        preview.get_by_role("button",name="Configure this gearmotor").click()
        dialog=page.locator("#sewConfigDialog")
        expect(dialog).to_be_visible()
        expect(page.locator("#sewConfigCaptured")).to_contain_text("KF47DRN80M4/BE1HR/ACB1/TF")
        expect(page.locator("#sewConfigOutput")).to_have_value("KF47 DRN80M4/BE1HR/ACB1/TF")
        expect(page.locator("#sewConfigBase")).to_have_value("KF47DRN80M4")
        expect(page.locator("#sewConfigActualRatio")).to_have_value("")
        expect(page.locator("#sewConfigStatus")).to_contain_text("not verified")
        expect(page.locator("#sewVariantCount")).to_have_text("10 of 10 sampled base variants")
        page.fill("#sewVariantRPM","31")
        page.fill("#sewVariantTorque","2000")
        expect(page.locator("#sewVariantCount")).to_have_text("7 of 10 sampled base variants")
        page.fill("#sewVariantRPM","1")
        expect(page.locator("#sewVariantCount")).to_have_text("0 of 10 sampled base variants")
        page.fill("#sewVariantRPM","")
        page.fill("#sewVariantTorque","")
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            assert dialog.evaluate("d=>d.scrollWidth<=d.clientWidth+1"),width
        page.set_viewport_size({"width":390,"height":844})
        page.fill("#sewConfigSerial","QA-NAMEPLATE")
        page.fill("#sewConfigActualRatio","42.1")
        assert page.evaluate("componentFileKey(sewDraftReference()) === componentFileKey(sewDraftReference())")
        page.click("#sewConfigShare")
        expect(page.locator("#sharePreview")).to_have_value(re.compile("QA-NAMEPLATE"))
        expect(page.locator("#sharePreview")).to_have_value(re.compile("42.1"))
        expect(page.locator("#sharePreview")).to_have_value(re.compile("no manufacturer approval"))
        page.click("#shareClose")
        page.select_option("#sewConfigBrake","")
        expect(page.locator("#sewConfigStatus")).to_contain_text("Choose a brake")
        expect(page.locator("#sewConfigShare")).to_be_disabled()
        page.click("#sewConfigExample")
        expect(page.locator("#sewConfigOutput")).to_have_value("KF47 DRN80M4/BE1HR/ACB1/TF")
        expect(page.locator("#sewConfigActualRatio")).to_have_value("")
        page.click("#sewConfigDecode")
        expect(page.locator("#gearDecodeResult")).to_contain_text("Recognized designation segments")
        expect(page.locator("#gearDecodeResult")).to_contain_text("Han 10E")
        page.click("#gearDecodeDialog-home")
        page.fill("#homeQuery","KF47 DRN80M4/BE1HR/XYZ/TF")
        page.locator("#homeQuery").press("Enter")
        page.locator("#universalSewPreview").get_by_role("button",name="Configure this gearmotor").click()
        expect(page.locator("#sewConfigCaptured")).to_contain_text("/XYZ")
        expect(page.locator("#sewConfigCaptured")).to_contain_text("Original retained")
        expect(page.locator("#sewConfigShare")).to_be_disabled()
        page.locator("#sewConfigCaptured").get_by_role("button",name="Decode original marking").click()
        expect(page.locator("#gearDecodeResult")).to_contain_text("/XYZ")
        page.click("#gearDecodeDialog-home")
        # New cross-brand workbench is available offline from Home, search and builder.
        page.click("#home-pneumatics")
        page.click("#smcTpcOpen")
        cross=page.locator("#smcTpcDialog")
        expect(cross).to_be_visible()
        page.click("#smcTpcCylinder")
        expect(page.locator("#smcTpcCandidate")).to_have_text("ADQ2B32-20D-XC16")
        expect(page.locator("#smcTpcEvidence")).to_contain_text("60 mm")
        expect(page.locator("#smcTpcEvidence")).to_contain_text("−5 to 70 °C")
        page.locator("#smcTpcChecks select").first.select_option("Difference / needs resolution")
        page.fill("#smcTpcNotes","Measured shelf part")
        expect(page.locator("#smcTpcReport")).to_have_value(re.compile("Measured shelf part"))
        expect(page.locator("#smcTpcReport")).to_have_value(re.compile("Difference / needs resolution"))
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            assert cross.evaluate("d=>d.scrollWidth<=d.clientWidth+1"),width
        page.set_viewport_size({"width":390,"height":844})
        field=page.locator("#smcTpcInput")
        field.click()
        field.fill("CDQ2B20-20DZ")
        field.press("Tab")
        expect(page.locator("#smcTpcStatus")).to_contain_text("NOT a drop-in match")
        expect(page.locator("#smcTpcEvidence")).to_contain_text("25.5 mm")
        expect(page.locator("#smcTpcEvidence")).to_contain_text("36 mm")
        expect(page.locator("#smcTpcNotes")).to_have_value("")
        expect(page.locator("#smcTpcChecks select").first).to_have_value("Not checked")
        for marking in ("CQ2B32TF-20DZ","CQ2B32TN-20DZ","CQ2B12-45D","CDQ2B32-20DZ-M9B","CQ2B32-20DZ-XC6","CQ2F20-20D","SY3140-5LZD-M5","SY3120-1L-M5","SY3120-5L-UNKNOWN"):
            field.click()
            field.fill(marking)
            field.press("Tab")
            expect(page.locator("#smcTpcCandidate")).to_have_text("—")
            expect(page.locator("#smcTpcStatus")).to_contain_text("manual review")
        page.click("#smcTpcValve")
        expect(page.locator("#smcTpcCandidate")).to_have_text("DV1000-R")
        expect(page.locator("#smcTpcStatus")).to_contain_text("families only")
        expect(page.locator("#smcTpcReport")).to_have_value(re.compile("24 VDC"))
        field.click()
        field.fill("SY3120-5L-C6")
        field.press("Tab")
        expect(page.locator("#smcTpcCandidate")).to_have_text("DV1000-R / DV3000-R")
        page.click("#smcTpcDialog-home")
        page.fill("#homeQuery","CQ2B32-20D")
        page.locator("#homeQuery").press("Enter")
        expect(page.locator("#universalTpcOpen")).to_be_visible()
        page.click("#universalTpcOpen")
        expect(page.locator("#smcTpcCandidate")).to_have_text("AQ2B32-20D-XC16")
        expect(page.locator("#smcTpcWarnings")).to_contain_text("legacy")
        page.click("#smcTpcDialog-home")
        page.click("#home-pneumatics")
        page.click("#buildCylinder")
        expect(page.locator("#orderTpc")).to_be_visible()
        page.click("#orderTpc")
        expect(cross).to_be_visible()
        assert page.locator("#smcTpcInput").input_value().startswith(("CQ2","CDQ2"))
        page.click("#smcTpcDialog-home")
        # Additional cylinders are exact, bounded catalog drafts, not fit certifications.
        page.click("#home-pneumatics")
        page.click("#smcTpcOpen")
        for example, candidate, source in [
            ("smcTpcMini","ACPB16-60","TCP1"),
            ("smcTpcRound","AXB32-100A","TCM2"),
            ("smcTpcTie","AMD2BN50-100","AM2")]:
            page.click("#"+example)
            expect(page.locator("#smcTpcCandidate")).to_have_text(candidate)
            expect(page.locator("#smcTpcSources")).to_contain_text(source)
            expect(page.locator("#smcTpcEvidence")).to_contain_text("Exact SMC dimension drawing required")
        for marking in ("CJ2B16-60AZ","CDM2B32-100AZ1-M9B","CDA2B50-100NZ","CJ2B16-999Z","CDM2B32TN-100AZ1","CJ2B6-60Z"):
            page.fill("#smcTpcInput",marking)
            expect(page.locator("#smcTpcCandidate")).to_have_text("—")
        page.click("#smcTpcDialog-home")
        page.fill("#homeQuery","CDM2B32-100AZ1")
        page.locator("#homeQuery").press("Enter")
        expect(page.locator("#universalTpcOpen")).to_be_visible()
        page.click("#universalTpcOpen")
        expect(page.locator("#smcTpcCandidate")).to_have_text("AXB32-100A")
        page.click("#smcTpcDialog-home")
        # Cross-brand compatibility, strict exact markings, distinct flange arrangement and speed basis.
        page.click("#home-bearings")
        page.click("#bearingCrossOpen")
        bcr=page.locator("#bearingCrossDialog")
        expect(bcr).to_be_visible()
        page.locator('[data-bearing-cross="NTN NU205"]').click()
        expect(page.locator("#bearingCrossSource")).to_have_value("200")
        expect(page.locator("#bearingCrossTarget option[value='202']")).to_have_count(0)
        expect(page.locator("#bearingCrossTarget option[value='203']")).to_have_count(0)
        expect(page.locator("#bearingCrossTarget option[value='208']")).to_have_count(0)
        page.select_option("#bearingCrossBrand","SNR")
        page.select_option("#bearingCrossTarget","201")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("C3")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("Roller flange arrangement")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("Mechanical limiting speed")
        page.locator("#bearingCrossChecks select").first.select_option("Difference / needs resolution")
        page.fill("#bearingCrossNotes","Shelf bearing checked")
        expect(page.locator("#bearingCrossReport")).to_have_value(re.compile("Shelf bearing checked"))
        expect(page.locator("#bearingCrossReport")).to_have_value(re.compile("Difference / needs resolution"))
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            assert bcr.evaluate("d=>d.scrollWidth<=d.clientWidth+1"),width
        page.set_viewport_size({"width":390,"height":844})
        page.locator('[data-bearing-cross="Timken 30205"]').click()
        expect(page.locator("#bearingCrossDims")).to_contain_text("16.25 mm")
        page.select_option("#bearingCrossTarget","205")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("Dynamic rating basis")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("Cone width B")
        expect(page.locator("#bearingCrossSources")).to_contain_text("C90")
        expect(page.locator("#bearingCrossNotes")).to_have_value("")
        page.locator('[data-bearing-cross="NTN 22210EAW33"]').click()
        page.select_option("#bearingCrossTarget","207")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("Axial factor Y2")
        page.locator('[data-bearing-cross="NTN 7205B"]').click()
        page.select_option("#bearingCrossTarget","209")
        expect(page.locator("#bearingCrossEvidence")).to_contain_text("Contact angle")
        page.fill("#bearingCrossInput","NTN 7205B-UNKNOWN")
        expect(page.locator("#bearingCrossStatus")).to_contain_text("No exact offline record")
        expect(page.locator("#bearingCrossCandidates")).to_be_hidden()
        page.click("#bearingCrossDialog-home")
        page.fill("#homeQuery","NTN NU205")
        page.locator("#homeQuery").press("Enter")
        expect(page.locator("#universalBearingCross")).to_be_visible()
        page.click("#universalBearingCross")
        expect(page.locator("#bearingCrossSource")).to_have_value("200")
        page.click("#bearingCrossDialog-home")
        # Universal, brand-independent catalog and editable comparison, fully offline.
        page.click("#home-pneumatics")
        page.click("#ucCylinderOpen")
        uc = page.locator("#universalCompatibilityDialog")
        expect(uc).to_be_visible()
        page.fill("#ucQuery","Festo DSBC-32-150-D3-PPVA-N3")
        page.select_option("#ucPick","compat-cylinder:Festo:DSBC-32-150-D3-PPVA-N3")
        page.click("#ucLoad")
        expect(page.locator("#ucField-bore")).to_have_value("32")
        expect(page.locator("#ucField-stroke")).to_have_value("150")
        page.click("#ucNext")
        page.select_option("#ucPick","compat-cylinder:IMI Norgren:PDA/802032/M/150")
        page.click("#ucLoad")
        page.click("#ucNext")
        expect(page.locator("#ucDecision")).to_contain_text("Known differences or lower capability")
        expect(page.locator("#ucEvidence")).to_contain_text("Unknown / incomparable")
        expect(page.locator("#ucEvidence")).to_contain_text("Lower / narrower capability")
        page.check("#ucDrawingReview")
        expect(page.locator("#ucReport")).to_have_value(re.compile("Reviewed by user"))
        expect(page.locator("#ucDecision")).to_contain_text("not a drop-in recommendation")
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            assert uc.evaluate("d=>d.scrollWidth<=d.clientWidth+1"),width
        page.set_viewport_size({"width":390,"height":844})
        page.click("#universalCompatibilityDialog-home")
        page.click("#home-bearings")
        page.click("#ucBearingOpen")
        page.fill("#ucQuery","NTN NU205")
        page.select_option("#ucPick","bearing:200")
        page.click("#ucLoad")
        page.click("#ucNext")
        expect(page.locator("#ucPick option[value='bearing:202']")).to_have_count(0)
        page.select_option("#ucPick","bearing:201")
        page.click("#ucLoad")
        page.click("#ucNext")
        expect(page.locator("#ucEvidence")).to_contain_text("Rating basis missing or different")
        expect(page.locator("#ucEvidence")).to_contain_text("C3")
        page.click("#ucOriginalTab")
        page.click("#ucManual")
        page.fill("#ucManufacturer","Example OEM")
        page.fill("#ucMarking","CUSTOM-25")
        page.fill("#ucField-architecture","Thrust Ball")
        page.fill("#ucField-bore","1 in")
        page.locator("#ucField-bore").press("Tab")
        expect(page.locator("#ucField-bore")).to_have_value("25.4")
        page.fill("#ucField-outside_diameter","42")
        page.fill("#ucField-width","11")
        page.fill("#ucSource","https://example.org/specification")
        page.click("#ucSave")
        expect(page.locator("#ucEditorStatus")).to_contain_text("Saved locally as user-imported")
        assert page.evaluate("workspace.references.some(r=>r.manufacturer==='Example OEM'&&r.designation==='CUSTOM-25')")
        assert page.evaluate("""() => {
          const f=(key,label,value,unit='')=>({key,label,value,unit});
          const ref=ucReference({id:'fixture',module:'bearings',kind:'component',manufacturer:'Example',designation:'DRAWN',summary:'Drawn Cup Needle Roller',specs:[f('architecture','Architecture','Drawn Cup Needle Roller'),f('f1','Fw (mm)',20),f('f2','D (mm)',26),f('f3','B (mm)',20)],sources:[]});
          const koyo=ucAllRecords('bearings').find(r=>r.marking==='HK2020');
          return Math.abs(ucNumeric('12 bar','MPa')-1.2)<1e-10 && ref.values.raceway_diameter==='20' && !ref.values.bore && ucCompare('bearings',ref,koyo).coreMatches && ucCanonicalValue(ucBearingFields.find(x=>x.key==='bore'),'20 mm','in')==='' && ucAllRecords('bearings').some(r=>r.marking==='51105');
        }""")
        page.click("#universalCompatibilityDialog-home")
        # V5.25: catalog records, provenance, article lookup, inch conversion, bounded variants.
        assert page.evaluate("""() => {
          const rows=compatibilityCatalog525(),all=builtinReferences(),counts=Object.fromEntries(['Timken','NITRA','Festo'].map(b=>[b,rows.filter(r=>r.manufacturer===b).length]));
          return rows.length===312 && counts.Timken===197 && counts.NITRA===37 && counts.Festo===78 &&
            rows.every(r=>all.filter(x=>stableIdentity(x)===stableIdentity(r)).length===1 && r.sources.every(s=>safeURL(s.url))) &&
            new Set(rows.map(r=>r.id)).size===312;
        }""")
        assert page.evaluate("""() => {
          const cylinders=ucAllRecords('pneumatics'),bearings=ucAllRecords('bearings');
          const n=cylinders.find(r=>r.marking==='C320075D'), e=cylinders.find(r=>r.marking==='EPCC-BS-32-25-3P-A'), alt=cylinders.find(r=>r.marking==='EPCC-BS-32-25-8P-A');
          const open=bearings.find(r=>r.manufacturer==='Timken'&&r.marking==='6308'),sealed=bearings.find(r=>r.manufacturer==='Timken'&&r.marking==='6308-2RS');
          const diff=ucCompare('pneumatics',e,alt);
          return n.values.bore==='50.8' && n.values.stroke==='19.05' && n.values.architecture==='Compact' &&
            ucExact(e,'5428833') && ucExact(e,'Festo 5428833') && !e.values.bore && e.values.spindle_pitch==='3' &&
            diff.coreMatches && diff.rows.some(r=>r.key==='spindle_pitch'&&r.status==='conflict') &&
            open.values.speed==='8500' && sealed.values.closure==='Contact seals, both sides' && !sealed.values.speed &&
            !sealed.values.clearance && !sealed.values.dynamic_rating && ucNumeric('0.5 in/rev','mm/rev')===12.7;
        }""")
        page.fill("#homeQuery","5428833")
        page.locator("#homeQuery").press("Enter")
        page.click("#lookupToolsOpen")
        page.click("#ucUniversalOpen")
        expect(page.locator("#ucKind")).to_have_value("pneumatics")
        expect(page.locator("#ucMarking")).to_have_value("EPCC-BS-32-25-3P-A")
        expect(page.locator("#ucField-spindle_pitch")).to_have_value("3")
        page.click("#ucNext")
        page.select_option("#ucBrandFilter","Festo")
        expect(page.locator("#ucPick option[value='compat-525:Festo:EPCC-BS-32-25-8P-A']")).to_have_count(1)
        page.select_option("#ucFilter","clean")
        expect(page.locator("#ucPick option[value='compat-525:Festo:EPCC-BS-32-25-8P-A']")).to_have_count(0)
        page.select_option("#ucFilter","shortlist")
        page.select_option("#ucPick","compat-525:Festo:EPCC-BS-32-25-8P-A")
        page.click("#ucLoad")
        page.click("#ucNext")
        expect(page.locator("#ucDecision")).to_contain_text("Known differences")
        expect(page.locator("#ucEvidence")).to_contain_text("Spindle pitch")
        page.click("#universalCompatibilityDialog-home")
        page.evaluate("openUC('bearings')")
        page.select_option("#ucBrandFilter","Timken")
        expect(page.locator("#ucCatalogPager")).to_be_visible()
        expect(page.locator("#ucCatalogCount")).to_contain_text("1–50 shown")
        first=page.locator("#ucPick option").nth(1).get_attribute("value")
        page.click("#ucNextPage")
        expect(page.locator("#ucCatalogCount")).to_contain_text("51–100 shown")
        expect(page.locator(f"#ucPick option[value='{first}']")).to_have_count(0)
        page.click("#ucPrevPage")
        expect(page.locator(f"#ucPick option[value='{first}']")).to_have_count(1)
        page.fill("#ucQuery","Timken 6308-2RS")
        expect(page.locator("#ucCatalogPager")).to_be_hidden()
        page.select_option("#ucPick","compat-525:Timken:6308-2RS")
        page.click("#ucLoad")
        expect(page.locator("#ucMarking")).to_have_value("6308-2RS")
        page.click("#universalCompatibilityDialog-home")
        # V5.26: hydraulic catalog, separate technology filtering, construction-specific needle comparisons.
        assert page.evaluate("""() => {
          const rows=compatibilityCatalog526(),all=builtinReferences(),counts=Object.fromEntries(['Prince','Chief','SKF','NTN'].map(b=>[b,rows.filter(r=>r.manufacturer===b).length]));
          return rows.length===202 && counts.Prince===61 && counts.Chief===8 && counts.SKF===53 && counts.NTN===80 &&
            rows.every(r=>all.filter(x=>stableIdentity(x)===stableIdentity(r)).length===1 && r.sources.every(s=>safeURL(s.url))) &&
            new Set(rows.map(r=>r.id)).size===202;
        }""")
        assert page.evaluate("""() => {
          const rec=(m,p)=>ucAllRecords(m==='SKF'||m==='NTN'?'bearings':'pneumatics').find(r=>r.manufacturer===m&&r.marking===p);
          const a=rec('Prince','SAE-42008'), b=rec('Chief','207383'), c=rec('Prince','SAE-42516'), d=rec('Chief','207408');
          const h=ucCompare('pneumatics',a,b), rating=ucCompare('pneumatics',c,d);
          const skf=rec('SKF','HK 2016'), closed=rec('SKF','BK 2016'), full=rec('SKF','HN 2016'), ntn=rec('NTN','HK2016F');
          const x=ucCompare('bearings',skf,closed), y=ucCompare('bearings',skf,full), z=ucCompare('bearings',skf,ntn);
          return a.values.bore==='50.8' && h.coreMatches && h.rows.some(r=>r.key==='mount'&&r.status==='conflict') &&
            h.rows.some(r=>r.key==='port_thread'&&r.status==='match') && !a.values.column_load &&
            a.unmapped.some(f=>f.key==='catalog_column_note'&&f.value==='Full PSI') && !a.values.retracted_length &&
            b.values.pin_diameter==='25.4' && rating.rows.some(r=>r.key==='column_load'&&r.status==='unknown') &&
            rec('Chief','216030').values.hydraulic_function.includes('Rephasing') &&
            skf.values.raceway_diameter==='20' && !skf.values.bore && !skf.values.dynamic_rating &&
            x.coreMatches && x.rows.some(r=>r.key==='cup_end'&&r.status==='conflict') &&
            y.coreMatches && y.rows.some(r=>r.key==='roller_fill'&&r.status==='conflict') &&
            z.coreMatches && ntn.values.dynamic_rating==='12.5' && ntn.values.speed==='8000';
        }""")
        page.evaluate("openUC('pneumatics')")
        page.select_option("#ucTechnologyFilter","Hydraulic")
        page.select_option("#ucBrandFilter","Prince")
        page.fill("#ucQuery","SAE-42008")
        page.select_option("#ucPick","compat-526:Prince:SAE-42008")
        page.click("#ucLoad")
        expect(page.locator("#ucField-bore")).to_have_value("50.8")
        page.click("#ucNext")
        expect(page.locator("#ucTechnologyFilter")).to_have_value("")
        page.select_option("#ucTechnologyFilter","Hydraulic")
        page.select_option("#ucBrandFilter","Chief")
        page.select_option("#ucPick","compat-526:Chief:207383")
        page.click("#ucLoad")
        page.click("#ucNext")
        expect(page.locator("#ucDecision")).to_contain_text("Known differences")
        expect(page.locator("#ucEvidence")).to_contain_text("Cross Tube")
        page.click("#ucOriginalTab")
        expect(page.locator("#ucTechnologyFilter")).to_have_value("Hydraulic")
        page.click("#universalCompatibilityDialog-home")
        # Catalog expansion: exact listed cylinder, historical bearing model and a current catalog configuration.
        assert page.evaluate("expandedCompatibilityCatalog().length") == 108
        assert page.evaluate("new Set(expandedCompatibilityCatalog().map(r=>r.id)).size") == 108
        historical=page.evaluate("""() => ucAllRecords('bearings').find(r=>r.manufacturer==='SNR'&&r.marking==='6203EEC3')""")
        assert historical["values"]["clearance"]=="C3" and historical["values"]["bore"]=="17"
        assert not historical["values"].get("dynamic_rating") and "historical" in historical["provenance"]
        current=page.evaluate("""() => ucAllRecords('bearings').find(r=>r.manufacturer==='SNR'&&r.marking==='6006')""")
        assert current["values"]["speed"]=="21000" and not current["values"].get("clearance")
        page.fill("#homeQuery","NITRA A24010SN")
        page.locator("#homeQuery").press("Enter")
        page.click("#lookupToolsOpen")
        page.click("#ucUniversalOpen")
        expect(page.locator("#ucKind")).to_have_value("pneumatics")
        expect(page.locator("#ucField-bore")).to_have_value("38.1")
        expect(page.locator("#ucField-stroke")).to_have_value("25.4")
        page.click("#ucCoverage summary")
        expect(page.locator("#ucCoverageList")).to_contain_text("NITRA")
        page.click("#ucNext")
        page.select_option("#ucPick","compat-bulk:NITRA:A24010SP")
        page.click("#ucLoad")
        page.click("#ucNext")
        expect(page.locator("#ucDecision")).to_contain_text("Known differences")
        expect(page.locator("#ucEvidence")).to_contain_text("Rear pivot")
        page.click("#ucOriginalTab")
        page.click("#ucImport")
        # Bulk import preserves source units, explicitly maps comparisons and applies shared family fields.
        table="Part number\tBore (in)\tStroke (in)\n"+"\n".join(f"BULK-{i:02d}\t1.5\t1" for i in range(27))+"\nBULK-00\t1.5\t1\nBULK-BAD\t38 mm\t1"
        page.fill("#importText",table)
        page.click("#importPrepare")
        expect(page.locator("#catalogCompat")).to_be_checked()
        page.fill("#catalogMaker","Fixture Cylinders")
        page.fill("#catalogSource","https://example.org/cylinders")
        page.click("#catalogSuggest")
        expect(page.locator('[data-column="1"] .catalog-compat-field select')).to_have_value("bore")
        expect(page.locator('[data-column="2"] .catalog-compat-field select')).to_have_value("stroke")
        for i,(key,value) in enumerate([("technology","Pneumatic"),("architecture","Round body"),("action","Single acting spring return")]):
            page.click("#catalogSharedAdd")
            page.locator(".catalog-shared-key").nth(i).select_option(key)
            page.locator(".catalog-shared-value").nth(i).fill(value)
        page.click("#importReview")
        expect(page.locator("#importResult")).to_contain_text("27 new references selected")
        expect(page.locator("#importApply")).to_be_disabled()
        page.get_by_role("button",name="Next rows").click()
        expect(page.locator("#importResult")).to_contain_text("Duplicate in this table")
        expect(page.locator("#importResult")).to_contain_text("Invalid value or unit for Bore")
        page.get_by_label("Exclude 2 duplicate/invalid rows; import selected valid rows only").check()
        page.get_by_role("button",name="Deselect all").click()
        expect(page.locator("#importApply")).to_be_disabled()
        page.get_by_role("button",name="Select valid rows").click()
        expect(page.locator("#importApply")).to_be_enabled()
        page.get_by_label("Include row 28 · Fixture Cylinders BULK-26").uncheck()
        expect(page.locator("#importResult")).to_contain_text("26 new references selected")
        page.click("#importApply")
        expect(page.locator("#importResult")).to_contain_text("26 references imported locally")
        assert page.evaluate("""() => {
          const r=workspace.references.find(v=>v.designation==='BULK-00');
          return r.specs.some(f=>f.key==='bore'&&f.value==='1.5'&&f.unit==='in')
              && ucReference(r).values.bore==='38.1' && ucReference(r).values.stroke==='25.4'
              && ucReference(r).values.action==='Single acting spring return'
              && ucAllRecords('pneumatics').filter(x=>x.manufacturer==='Fixture Cylinders').length===26;
        }""")
        page.click("#importClose")
        page.fill("#ucQuery","BULK-00")
        page.select_option("#ucPick",label="Fixture Cylinders BULK-00 · user-imported / unverified")
        page.click("#ucLoad")
        expect(page.locator("#ucField-bore")).to_have_value("38.1")
        expect(page.locator("#ucField-stroke")).to_have_value("25.4")
        page.click("#universalCompatibilityDialog-home")
        assert not page.locator("dialog[open]").count()
        # TPC NST base ordering configurations are available offline, not generic cylinders.
        assert page.evaluate("tpcNstCatalog().length===42 && new Set(tpcNstCatalog().map(r=>r.id)).size===42")
        assert page.evaluate("npParseText('TPC\\nNSTLA80-30ZM').kind") == "pneumatics"
        page.fill("#homeQuery","NSTLA80-30ZM")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        nst=page.get_by_role("button",name="View details: TPC NSTLA80-30ZM",exact=True)
        expect(nst).to_be_visible()
        nst.click()
        for value in ("80 mm","30 mm","Double acting with spring","Rolled steel","135 × 63 mm"):
            expect(page.locator("#referenceDetailBody")).to_contain_text(value)
        page.wait_for_function("document.querySelector('#referenceDetailBody img')?.naturalWidth>0")
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.fill("#universalQuery","TPC NSTLA80-30ZM-UNKNOWN")
        expect(page.locator("#universalResults")).to_contain_text("Family recognized")
        assert page.evaluate("""()=>{const a=ucReference(tpcNstCatalog().find(r=>r.designation==='NSTLA80-30ZM'));const b={...a,values:{...a.values,architecture:'Profile'}};return ucCompare('pneumatics',a,b).tier==='conflict'&&!ucCompare('pneumatics',b,a).coreMatches}""")
        page.click("#universalClose")
        # V5.33.1 — TPC direct order-code lookup offline, not reverse SMC conversion.
        assert page.evaluate("tpcAq2LargeCatalog().length===80 && new Set(tpcAq2LargeCatalog().map(r=>r.id)).size===80")
        page.fill("#homeQuery","AQ2B140-50DC")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        result=page.locator("#universalResults").get_by_role("button",name="View details: TPC AQ2B140-50DC",exact=True)
        expect(result).to_be_visible()
        thumb=page.locator("#universalResults button[data-visual-for='tpc-aq2:AQ2B140-50DC']")
        expect(thumb).to_be_visible()
        thumb.scroll_into_view_if_needed()
        page.wait_for_function("""document.querySelector("#universalResults button[data-visual-for='tpc-aq2:AQ2B140-50DC'] img")?.naturalWidth>0""")
        thumb.click()
        expect(page.locator("#productVisualDialog")).to_be_visible()
        expect(page.locator("#productVisualBody")).to_contain_text("manufacturer series photo")
        page.locator("#productVisualDialog").get_by_role("button",name="Back",exact=True).click()
        result.click()
        detail=page.locator("#referenceDetailBody")
        for value in ("140 mm","50 mm","Rubber cushion","Rc 3/8","M22 × 2.5 female","149 mm","Catalog-derived"):
            expect(detail).to_contain_text(value)
        expect(detail).to_contain_text("not an individually listed SKU")
        detail.get_by_role("button",name="Find compatible cylinders",exact=True).click()
        expect(page.locator("#ucCandidateTab")).to_have_attribute("aria-pressed","true")
        expect(page.locator("#ucOriginalSummary")).to_contain_text("TPC AQ2B140-50DC")
        expect(page.locator("#ucOriginalSummary")).to_contain_text("140 mm / 50 mm")
        expect(page.locator("#ucAdvanced")).not_to_have_attribute("open","")
        assert page.evaluate("smcCq2LargeCatalog().length===52 && new Set(smcCq2LargeCatalog().map(r=>r.id)).size===52")
        candidate=page.locator("#ucResultCards button[data-candidate-id='smc-cq2-large:CQ2B140-50DCZ']")
        expect(candidate).to_be_visible()
        expect(candidate).to_contain_text("Core match")
        image=page.locator("#ucResultCards button[data-visual-for='smc-cq2-large:CQ2B140-50DCZ']")
        expect(image).to_be_visible()
        image.scroll_into_view_if_needed()
        page.wait_for_function("""document.querySelector("#ucResultCards button[data-visual-for='smc-cq2-large:CQ2B140-50DCZ'] img")?.naturalWidth>0""")
        image.click()
        expect(page.locator("#productVisualBody")).to_contain_text("not an exact-model photograph")
        page.locator("#productVisualDialog").get_by_role("button",name="Back",exact=True).click()
        candidate.click()
        expect(page.locator("#ucPair")).to_have_text("TPC AQ2B140-50DC → SMC CQ2B140-50DCZ")
        expect(page.locator("#ucCompareVisuals img")).to_have_count(2)
        page.locator("#ucCompareVisuals button[data-visual-for='tpc-aq2:AQ2B140-50DC']").click()
        gallery=page.locator("#productVisualBody input[type=file]:not([capture])")
        camera=page.locator("#productVisualBody input[type=file][capture='environment']")
        expect(gallery).to_have_count(1)
        expect(camera).to_have_count(1)
        gallery.set_input_files({"name":"Private technician image.png","mimeType":"image/png","buffer":__import__("base64").b64decode("iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGPomLkKiBggFAAxugctG6y9twAAAABJRU5ErkJggg==")})
        expect(page.locator("#productVisualBody")).to_contain_text("Private technician image.png")
        assert page.evaluate("""async()=>{const docs=await documentTransaction();return docs.some(d=>d.name==='Private technician image.png'&&d.links.some(k=>k.includes('tpc-aq2:AQ2B140-50DC'))&&d.blob.type==='image/png')}""")
        # Simulated camera-file selection validates the separate capture path, not native camera hardware.
        camera.set_input_files({"name":"Synthetic camera image.png","mimeType":"image/png","buffer":__import__("base64").b64decode("iVBORw0KGgoAAAANSUhEUgAAAAMAAAADCAIAAADZSiLoAAAAF0lEQVR4nGPUCNjHwMDAwMDAxAADCBYAIcoBPKnMAoIAAAAASUVORK5CYII=")})
        expect(page.locator("#productVisualBody")).to_contain_text("Synthetic camera image.png")
        assert page.evaluate("""async()=>{const docs=await documentTransaction();return ['Private technician image.png','Synthetic camera image.png'].every(name=>docs.some(d=>d.name===name&&d.links.some(k=>k.includes('tpc-aq2:AQ2B140-50DC'))&&d.blob.type==='image/png'))}""")
        page.locator("#productVisualDialog").get_by_role("button",name="Back",exact=True).click()
        expect(page.locator("#ucDecision")).to_contain_text("Known differences")
        expect(page.locator("#ucEvidence")).to_contain_text("12.7 mm through holes")
        expect(page.locator("#ucEvidence")).to_contain_text("12.5 mm through holes")
        expect(page.locator("#ucSources")).to_contain_text("SMC CQ2-Z series")
        page.click("#ucOriginalTab")
        expect(page.locator("#ucField-bore")).to_have_value("140")
        expect(page.locator("#ucField-stroke")).to_have_value("50")
        page.click("#ucCandidateTab")
        expect(candidate).to_be_visible()
        page.click("#ucAdvanced summary")
        page.fill("#ucQuery","nonexistent-cylinder-fixture")
        expect(page.locator("#ucResultCards")).to_contain_text("No candidates meet the current filter")
        page.fill("#ucQuery","")
        expect(candidate).to_be_visible()
        page.click("#universalCompatibilityDialog-home")
        page.fill("#homeQuery","TPC ADQ2B125–75DCM")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        page.locator("#universalResults").get_by_role("button",name="View details: TPC ADQ2B125-75DCM",exact=True).click()
        expect(page.locator("#referenceDetailBody")).to_contain_text("M30 × 1.5 male")
        page.click("#referenceDetailDialog-home")
        page.fill("#homeQuery","AQ2B140-999DC")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        expect(page.locator("#universalResults")).to_contain_text("Family recognized")
        expect(page.locator("#universalResults").get_by_role("button",name="View TPC designation")).to_be_visible()
        assert page.evaluate("tpcAq2Decode('AQ2B140-999DC').item===null && tpcAq2Decode('AQ2B140-50DC-UNKNOWN').status==='partial'")
        page.fill("#universalQuery","AQ2B32-20D")
        expect(page.locator("#universalResults")).to_contain_text("Catalog ordering pattern recognized")
        page.locator("#universalResults").get_by_role("button",name="View TPC designation").click()
        expect(page.locator("#componentDecodeResult")).to_contain_text("Recognized model pattern")
        expect(page.locator("#componentDecodeResult")).to_contain_text("32 mm")
        page.click("#componentDecodeDialog-home")
        # Real card entry point: only public exact source Product metadata can fill
        # a card automatically. Private records and mismatched suffixes are not fetched.
        ctx.set_offline(False)
        page.evaluate("""async()=>{
          const ref=builtinReferences().find(r=>r.title==='Freudenberg 7992928');
          const source=publicVisualSource(ref),image=new URL('/synthetic-7992928.png',source).href;
          if(!source)throw Error('Expected exact public product source');
          const canvas=document.createElement('canvas');canvas.width=4;canvas.height=4;canvas.getContext('2d').fillRect(0,0,4,4);
          const png=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
          const product={'@type':'Product',brand:{name:'Freudenberg'},mpn:'7992928',image};
          const html=p=>'<script type="application/ld+json">'+JSON.stringify(p)+'</'+'script>';
          if(!exactProductImage(html(product),ref,source)||exactProductImage(html({...product,mpn:'7992928A'}),ref,source)||exactProductImage(html({...product,brand:{name:'Other'}}),ref,source)||exactProductImage(html({...product,image:'https://other.example/x.png'}),ref,source)||exactProductImage(html({...product,image:'/no-image-placeholder.png'}),ref,source))throw Error('Unsafe image match');
          if(publicVisualSource({...ref,id:'private:1'}))throw Error('Private source disclosed');
          window.qaAutoVisualCalls=[];const native=window.fetch.bind(window);
          window.fetch=async(input,opts)=>{
            const u=String(input);
            if(u!==source&&u!==image)return native(input,opts);
            if(opts.credentials!=='omit'||opts.redirect!=='error'||opts.referrerPolicy!=='no-referrer')throw Error('Unexpected metadata request');
            qaAutoVisualCalls.push(u);
            if(u===source)return new Response(html(product),{headers:{'Content-Type':'text/html'}});
            return new Response(png,{headers:{'Content-Type':'image/png'}});
          };
          autoVisualRequests=0;autoVisualDownloads=0;autoVisualCache.clear();
          const rows=builtinReferences().filter(r=>r.kind==='component');
          window.qaVisualCoverage={components:rows.length,known:rows.filter(productVisualInfo).length,eligible:rows.filter(publicVisualSource).length,oring:rows.filter(r=>r.specs.some(f=>f.key==='seal_type'&&f.value==='O-ring')).length};
        }""")
        print("Visual coverage:",page.evaluate("qaVisualCoverage"))
        page.fill("#homeQuery","7992928")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        card=page.locator("#universalResults .visual-reference-card").filter(has_text="Freudenberg 7992928")
        expect(card).to_contain_text("Exact product metadata candidate")
        expect(card.locator("img")).to_be_visible()
        assert page.evaluate("qaAutoVisualCalls.length") == 2
        assert page.evaluate("async()=>!(await documentTransaction()).some(d=>d.source?.url?.includes('synthetic-7992928'))")
        page.locator("#universalDialog-home").click()
        ctx.set_offline(True)
        page.fill("#homeQuery","P-16")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        ring=page.locator("#universalResults .visual-reference-card").filter(has_text="JIS B2401 P-16")
        expect(ring.locator("a.oring-spec-link")).to_have_attribute("href","https://oringspec.com/jis/P16")
        diagram=ring.locator("svg.oring-dimension-svg")
        expect(diagram).to_have_attribute("data-id-mm","15.8")
        expect(diagram).to_have_attribute("data-cs-mm","2.4")
        expect(diagram).to_contain_text("Cross-section")
        expect(ring).to_contain_text("Nominal diagram · 15.8 × 2.4 mm · not photo")
        expect(ring.locator("svg[aria-label='Nominal O-ring dimension diagram, not a product photo']")).to_be_visible()
        page.fill("#universalQuery","P-15")
        ring=page.locator("#universalResults .visual-reference-card").filter(has_text="JIS B2401 P-15")
        expect(ring).to_contain_text("Nominal diagram · 14.8 × 2.4 mm · not photo")
        expect(ring.locator("svg.oring-dimension-svg")).to_have_attribute("data-id-mm","14.8")
        page.fill("#universalQuery","AS568-025")
        exact=page.locator("#universalResults .visual-reference-card").filter(has_text="AS568 -025")
        expect(exact.locator("a.jsb-seal-link")).to_have_attribute("href","https://jsbgreatbearings.com/product/o-ring-seals-025-29-87x1-78-nbr-for-cylinders-shaft-nozzles-engines-pipe-joints-as568-025/")
        expect(exact.locator("svg.oring-dimension-svg")).to_have_attribute("data-id-mm","29.87")
        expect(exact.locator("svg.oring-dimension-svg")).to_have_attribute("data-cs-mm","1.78")
        page.fill("#universalQuery","AN025")
        expect(page.locator("#universalResults .visual-reference-card").filter(has_text="Wonyoung AN-025").locator("a.jsb-seal-link")).to_have_count(0)
        page.locator("#universalDialog-home").click()
        # Online image selection: synthetic fetch only, exact component linking and hard cap.
        ctx.set_offline(False)
        page.evaluate("""async()=>{
          window.qaImageCalls=[];const native=window.fetch.bind(window),canvas=document.createElement('canvas');
          canvas.width=2200;canvas.height=1100;const c=canvas.getContext('2d');c.fillStyle='#4267aa';c.fillRect(0,0,2200,1100);
          const fixture=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
          window.fetch=async(input,opts)=>{const u=String(input);if(!u.startsWith('https://images.example/'))return native(input,opts);
            window.qaImageCalls.push(u);if(opts.credentials!=='omit'||opts.referrerPolicy!=='no-referrer'||opts.redirect!=='error')throw Error('Unexpected request options');
            if(u.endsWith('blocked'))throw Error('CORS blocked');
            if(u.endsWith('oversized'))return new Response(fixture,{headers:{'Content-Length':'12000001'}});
            return new Response(fixture,{headers:{'Content-Type':'image/png'}});
          };
        }""")
        # Follow the actual Home search -> reference -> image modal route.
        page.fill("#homeQuery","P-16")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        page.locator("#universalResults").get_by_role("button",name="View details: JIS B2401 P-16",exact=True).click()
        page.locator("#referenceDetailBody").get_by_role("button",name="Enlarge images: JIS B2401 P-16",exact=True).click()
        modal=page.locator("#productVisualBody")
        modal.get_by_text("Find online image",exact=True).click()
        search=modal.get_by_role("link",name="Search images in browser")
        href=search.get_attribute("href")
        query=parse_qs(urlparse(href).query)
        assert query=={"tbm":["isch"],"q":["JIS B2401 P-16 industrial O-rings"]},query
        expect(modal).to_contain_text("JIS B2401 P-16 industrial O-rings")
        assert page.evaluate("qaImageCalls.length")==0
        # Intercept the browser search itself: verify the link launches the reviewed
        # exact query without relying on Google ranking or sending a live request.
        searched=[]
        def mock_image_search(route):
            searched.append(route.request.url)
            route.fulfill(status=200,content_type="text/html",body="<h1>Image search fixture</h1>")
        ctx.route("https://www.google.com/search?*",mock_image_search)
        with ctx.expect_page() as popup:
            search.click()
        image_search_page=popup.value
        expect(image_search_page.get_by_role("heading",name="Image search fixture")).to_be_visible()
        assert searched==[href],searched
        image_search_page.close()
        ctx.unroute("https://www.google.com/search?*",mock_image_search)
        # Other families are contextualized without sending descriptions, notes or specifications.
        assert page.evaluate('''()=>{
          const rows=builtinReferences(),get=(title)=>rows.find(r=>r.title===title);
          return onlineImageSearchQuery(get('Wonyoung AN-114'))==='Wonyoung AN-114 industrial O-rings'
            &&onlineImageSearchQuery(get('SKF 30X47X7 HMSA10 RG')).endsWith('radial shaft oil seal')
            &&onlineImageSearchQuery(get('TPC ADQ2B125-75DCM')).endsWith('pneumatic cylinder')
            &&onlineImageSearchQuery({manufacturer:'Maker',designation:'X-1',module:'bearings',summary:'PRIVATE',specs:[]})==='Maker X-1 industrial bearing';
        }''')
        field=modal.get_by_label("Direct HTTPS image URL")
        for bad,message in [("https://images.example/blocked","Add local photo / drawing"),("https://images.example/oversized","12 MB download limit")]:
            field.fill(bad);modal.get_by_role("button",name="Preview selected image").click()
            expect(modal).to_contain_text(message)
            expect(modal.get_by_role("button",name="Save reviewed image")).to_be_disabled()
        field.fill("https://images.example/selected.png")
        modal.get_by_label("Publisher / attribution (optional)").fill("Synthetic publisher")
        modal.get_by_role("button",name="Preview selected image").click()
        expect(modal).to_contain_text("1600 × 800 px")
        assert not page.evaluate("async()=> (await documentTransaction()).some(d=>d.source?.url==='https://images.example/selected.png')")
        modal.get_by_role("button",name="Save reviewed image").click()
        expect(modal).to_contain_text("Synthetic publisher")
        assert page.evaluate("""async()=>{const d=(await documentTransaction()).find(d=>d.source?.url==='https://images.example/selected.png');
          return d.blob.size<=2000000&&d.blob.type==='image/jpeg'&&d.links.length===1&&d.links[0]===componentFileKey(oringReferences().find(r=>r.id==='oring:jis-p16'))}""")
        page.locator("#productVisualDialog").get_by_role("button",name="Back",exact=True).click()
        # Search-derived library retains only bounded candidate sets and source links.
        ctx.set_offline(True)
        page.reload()
        page.evaluate("openProductVisual(oringReferences().find(r=>r.id==='oring:jis-p16'))")
        expect(page.locator("#productVisualBody")).to_contain_text("Synthetic publisher")
        expect(page.locator("#productVisualBody img")).to_be_visible()
        page.locator("#productVisualDialog").get_by_role("button",name="Back",exact=True).click()
        page.click("#home-library")
        page.click("#searchLibraryOpen")
        page.fill("#searchLibraryQuery","AN114")
        expect(page.locator("#searchLibraryRows")).to_contain_text("AN114")
        page.locator("#searchLibraryRows details summary").first.click()
        expect(page.locator("#searchLibraryRows a").first).to_be_visible()
        assert page.evaluate("async()=> (await knowledgeMeta(SEARCH_LIBRARY_KEY)).every(s=>s.candidates.length<=50 && s.query.trim())")
        assert not page.evaluate("async()=> (await knowledgeMeta(SEARCH_LIBRARY_KEY)).some(s=>s.query==='O-ring')")
        assert not errors, errors
        print(f"PASS {engine}: offline OEM registry, filters, mobile layout, local builders, SEW round-trip, no inferred nameplate, sample filter, sharing, unresolved code preservation and SMC/TPC offline compatibility")
        ctx.close()
finally:
    server.shutdown()
