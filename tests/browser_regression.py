from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width":320,"height":844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.wait_for_selector("#homeView")
        def close_home_menu():
            for d in page.locator("dialog.home-group[open]").all():
                d.get_by_role("button",name="Back",exact=True).click()
        def open_home_tool(group,tool):
            if not page.locator("#homeGroup-"+group).is_visible():
                close_home_menu()
                if not page.locator("#homeView").is_visible():
                    page.click("#homeTab")
                page.click("#home-"+group)
            assert page.locator("#homeGroup-"+group).is_visible()
            page.click("#"+tool)
        assert page.locator("#homeView .module-card").count() == 12
        assert page.locator("#homeView #engineeringOpen").count() == 0
        assert page.locator("#homeView #motorOpen").count() == 0
        for module in ("bearings","motors","gearboxes","drives","sensors","pneumatics","seals","pumps","valves","solenoids","library","workspace"):
            page.click("#home-"+module)
            assert page.locator("#homeGroup-"+module).is_visible()
            page.locator("#homeGroup-"+module).get_by_role("button",name="Back",exact=True).click()
            assert not page.locator("dialog.home-group[open]").count()
        open_home_tool("sensors","homeSensorAll")
        assert page.locator("#universalModule").input_value() == "sensors"
        page.click("#universalClose")
        assert page.locator("#homeGroup-sensors").is_visible()
        close_home_menu()
        assert page.locator(".tabs button").count() == 5
        for width in (320,390,430,1280):
            page.set_viewport_size({"width":width,"height":844})
            boxes = [b.bounding_box() for b in page.locator(".tabs button").all()]
            assert all(b and b["x"] >= 0 and b["x"] + b["width"] <= width + 1 and b["height"] >= 44 for b in boxes), boxes
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":390,"height":844})
        close_home_menu()
        page.fill("#homeQuery","6205")
        page.locator("#homeForm button").click()
        page.click("#lookupToolsOpen")
        page.click("#universalBearingTools")
        assert page.locator("#searchView").is_visible()
        assert page.locator("#cards article").count() > 1
        page.locator("#cards button[data-picture]").first.click()
        # Floating dialog geometry and persistent Back, including narrow phones.
        for width in (320,390,430,1280):
            page.set_viewport_size({"width":width,"height":844})
            box = page.locator("#pictureDialog").bounding_box()
            assert box and box["x"] >= 8 and box["x"]+box["width"] <= width-8, box
            assert box["y"] >= 12 and box["y"]+box["height"] <= 832, box
            assert abs(box["y"] + box["height"]/2 - 422) < 4, box
            assert box["height"] <= 844*.85, box
        page.set_viewport_size({"width":390,"height":844})
        assert page.locator("#closePicture").inner_text() == "‹ Back"
        page.click("#openBearingSpecs")
        assert page.locator("#bearingSpecsDialog").is_visible()
        page.locator("#bearingSpecsDialog").evaluate("(d)=>{d.scrollTop=d.scrollHeight}")
        header=page.locator('[data-close-modal="bearingSpecsDialog"]').bounding_box()
        dialog=page.locator("#bearingSpecsDialog").bounding_box()
        assert header and dialog and header["y"] >= dialog["y"] and header["y"]+header["height"] <= dialog["y"]+80
        assert page.locator('[data-close-modal="bearingSpecsDialog"]').get_attribute("aria-label") == "Back"
        assert page.locator("#fullSpecs .spec-line").count() == 17
        page.click('[data-close-modal="bearingSpecsDialog"]')
        page.click("#openBearingDrawing")
        assert page.locator("#bearingDrawingDialog").is_visible()
        assert page.locator("#dimensionDrawing svg").count() == 1
        page.click('[data-close-modal="bearingDrawingDialog"]')
        assert page.locator("#pictureDialog").is_visible()
        page.click("#detailFavorite")
        page.click("#closePicture")
        page.locator("#cards button[data-key]").nth(0).click()
        page.locator("#cards button[data-key]").nth(1).click()
        page.click("#compareTab")
        page.click("#saveComparison")
        assert page.locator("#savedView").is_visible()
        assert page.locator("#savedList .library-row").count() == 1
        assert page.locator("#snapshotList .library-row").count() == 1
        assert page.locator("#historyList button").first.inner_text() == "6205"
        page.reload()
        page.click("#savedTab")
        assert page.locator("#savedList .library-row").count() == 1
        assert page.locator("#snapshotList .library-row").count() == 1
        assert page.locator("#navCompareCount").inner_text() == "2"
        page.click("#open-snapshotList")
        assert page.locator("#savedGroupDialog").is_visible()
        page.locator("#snapshotList button").first.click()
        assert not page.locator("#savedGroupDialog").is_visible()
        assert page.locator("#compareView").is_visible()
        close_home_menu()
        page.click("#homeTab")
        open_home_tool("bearings","scanOpen")
        page.locator("#photoInput").set_input_files({"name":"sample.svg","mimeType":"image/svg+xml","buffer":b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><text x="10" y="40">6205</text></svg>'})
        page.wait_for_selector("#photoPreview")
        page.fill("#markingText","6205")
        assert page.locator("#scanCandidates button").count() > 0
        page.locator("#scanForm button[type=submit]").click()
        assert page.locator("#query").input_value() == "6205"
        close_home_menu()
        page.click("#searchTab")
        page.click("#lookupToolsOpen")
        page.click("#universalBearingTools")
        page.click("#reset")
        assert "209 of 209" in page.locator("#count").inner_text()
        # V4.9 engineering and reference tools
        assert page.evaluate("data.length") == 209
        assert page.evaluate("data.filter(r=>r.verified).length") == 44
        assert page.evaluate("new Set(data.map(r=>r.key)).size") == 209
        assert page.evaluate("data.find(r=>r.mfg==='NTN'&&r.part==='6207').C") == 28.4
        assert page.evaluate("data.find(r=>r.mfg==='SNR'&&r.part==='6308').speedBasis") == "Mechanical limiting speed"
        close_home_menu()
        page.click("#homeTab")
        open_home_tool("bearings","engineeringOpen")
        page.fill("#lifeC","20")
        page.fill("#lifeP","10")
        page.fill("#lifeRpm","1000")
        page.click("#engineeringCalculate")
        assert "8 million revolutions" in page.locator("#engineeringResult").inner_text()
        assert abs(page.evaluate("lifeEstimate(20,10,1000,3).h") - 133.3333333) < 0.0001
        assert abs(page.evaluate("lifeEstimate(20,10,1000,10/3).rev") - (2**(10/3))*1e6) < 0.01
        page.fill("#lifeP","0")
        page.click("#engineeringCalculate")
        assert "positive finite" in page.locator("#engineeringResult").inner_text()
        page.select_option("#engineeringMode","fit")
        for field,value in (("fitHoleMin","25"),("fitHoleMax","25.02"),("fitShaftMin","25.005"),("fitShaftMax","25.015")):
            page.fill("#"+field,value)
        page.click("#engineeringCalculate")
        assert "Transition" in page.locator("#engineeringResult").inner_text()
        assert abs(page.evaluate("fitEstimate(25,25.02,25.005,25.015).min") + 15) < 0.0001
        assert abs(page.evaluate("fitEstimate(25,25.02,25.005,25.015).max") - 15) < 0.0001
        page.select_option("#engineeringMode","thermal")
        page.fill("#thermalD","50")
        page.fill("#thermalAlpha","12")
        page.fill("#thermalDelta","80")
        page.click("#engineeringCalculate")
        assert "48 µm" in page.locator("#engineeringResult").inner_text()
        assert abs(page.evaluate("thermalEstimate(50,12,-80).delta") + 0.048) < 0.0001
        page.click("#engineeringClose")
        open_home_tool("bearings","referenceOpen")
        page.select_option("#suffixMake","SKF")
        page.fill("#suffixPart","6205-2RSH/C3")
        page.click("#suffixDecode")
        assert "Contact seals on both sides" in page.locator("#suffixResult").inner_text()
        assert "greater than Normal" in page.locator("#suffixResult").inner_text()
        page.select_option("#suffixMake","NTN")
        page.fill("#suffixPart","6205LLBXQ")
        page.click("#suffixDecode")
        assert "Non-contact seals" in page.locator("#suffixResult").inner_text()
        assert "Unresolved: XQ" in page.locator("#suffixResult").inner_text()
        page.select_option("#referenceMode","damage")
        assert page.locator("#damageCards details").count() == 6
        page.select_option("#referenceMode","supplier")
        assert page.locator("#refSupplier a").count() == 3
        assert page.locator("#supplierCopy").is_disabled()
        page.click("#referenceClose")
        close_home_menu()
        page.fill("#homeQuery","6308")
        page.locator("#homeForm button").click()
        page.click("#lookupToolsOpen")
        page.click("#universalBearingTools")
        page.locator("#cards button[data-picture]").first.click()
        page.click("#detailEngineering")
        assert page.locator("#engineeringDialog").is_visible()
        assert page.locator("#engineeringContext").inner_text() != "Manual entry"
        page.click("#engineeringClose")
        assert page.locator("#pictureDialog").is_visible()
        page.click("#detailSupplier")
        assert page.locator("#referenceDialog").is_visible()
        page.click("#referenceClose")
        assert page.locator("#pictureDialog").is_visible()
        page.click("#detailInterchange")
        assert page.locator("#interchangeDialog").is_visible()
        page.click("#interchangeClose")
        assert page.locator("#pictureDialog").is_visible()
        title=page.locator("#pictureTitle").inner_text()
        page.click("#detailMatch")
        assert page.locator("#xrefDialog").is_visible()
        page.click('[data-close-modal="xrefDialog"]')
        page.wait_for_selector("#pictureDialog[open]")
        assert page.locator("#pictureTitle").inner_text() == title
        page.click("#closePicture")
        page.click("#reset")
        # V5 modular reference-first foundation
        import json
        assert page.evaluate("mountedCatalog.length") == 43
        assert page.evaluate("new Set(mountedCatalog.map(r=>r.id)).size") == 43
        assert page.evaluate("mountedCatalog.find(r=>r.part==='UCP205-100D1').bore") == 25.4
        assert page.evaluate("Object.keys(MODULES).sort().join(',')") == "bearings,drives,gearboxes,motors,pneumatics,pumps,seals,sensors,solenoids,technical,valves"
        assert page.evaluate("builtinReferences().length") == 2243
        assert page.evaluate("sumitomoMotorReferences().length") == 10
        assert page.locator("#equipmentOpen").count() == 0
        assert page.evaluate("'equipment' in workspace") is False
        close_home_menu()
        page.click("#homeTab")
        open_home_tool("bearings","mountedOpen")
        page.fill("#mountedQuery","UCP205-100D1")
        assert "1 of 43" in page.locator("#mountedCount").inner_text()
        page.fill("#mountedBore","25")
        assert "0 of 43" in page.locator("#mountedCount").inner_text()
        page.fill("#mountedBore","25.4")
        assert "1 of 43" in page.locator("#mountedCount").inner_text()
        page.locator("#mountedResults button",has_text="Share").first.click()
        assert "25.4 mm" in page.locator("#sharePreview").input_value()
        page.select_option("#shareFormat","json")
        note = json.loads(page.locator("#sharePreview").input_value())
        assert note["format"] == "industrial-reference.note"
        assert note["reference"]["module"] == "bearings"
        assert note["reference"]["provenance"] == "manufacturer-sourced dimensions"
        assert note["reference"]["sources"][0]["url"].startswith("https://")
        with page.expect_download() as download:
            page.click("#shareDownload")
        assert download.value.suggested_filename.endswith(".json")
        page.click("#shareClose")
        page.locator("#mountedResults button",has_text="Save").first.click()
        assert page.evaluate("workspace.bookmarks.length") == 1
        page.click("#mountedClose")
        open_home_tool("library","technicalOpen")
        assert "51 references" in page.locator("#universalCount").inner_text()
        page.click("#universalClose")
        open_home_tool("library","importOpen")
        page.click("#importExample")
        page.click("#importReview")
        assert "rejected" in page.locator("#importResult").inner_text()
        assert page.locator("#importApply").is_disabled()
        sample = {"module":"motors","kind":"component","title":"Test motor fixture","manufacturer":"Test manufacturer","designation":"QA-MOTOR","summary":"Synthetic test reference","specs":[{"key":"power","label":"Rated power","value":1.5,"unit":"kW"}],"sources":[{"title":"Test source","url":"https://example.com/qa-motor"}]}
        records = [sample]
        for module in ("sensors","drives","gearboxes"):
            records.append({**sample,"module":module,"title":"QA "+module,"designation":"QA-"+module,"sources":[{"title":"Test source","url":"https://example.com/qa-"+module}]})
        records.append({"module":"technical","kind":"document","title":"QA Manual","manufacturer":"Test manufacturer","designation":"","summary":"Test document link","specs":[],"sources":[{"title":"Test manual","url":"https://example.com/qa-manual"}]})
        payload = {"format":"industrial-reference.catalog","schema":1,"records":records}
        malicious = {**sample,"sources":[{"title":"Bad URL","url":"javascript:alert(1)"}]}
        page.fill("#importText",json.dumps({**payload,"records":[malicious]}))
        page.click("#importReview")
        assert "rejected" in page.locator("#importResult").inner_text()
        assert page.locator("#importApply").is_disabled()
        collision = {**sample,"module":"bearings","manufacturer":"NTN","designation":"UCP205-100D1"}
        page.fill("#importText",json.dumps({**payload,"records":[collision]}))
        page.click("#importReview")
        assert "Duplicate or built-in" in page.locator("#importResult").inner_text()
        page.fill("#importText",json.dumps(payload))
        page.click("#importReview")
        assert "5 new references" in page.locator("#importResult").inner_text()
        assert page.evaluate("workspace.references.length") == 0
        page.click("#importApply")
        assert "imported locally" in page.locator("#importResult").inner_text()
        assert page.evaluate("workspace.references.length") == 5
        assert page.evaluate("workspace.references.every(r=>r.provenance==='user-imported / unverified')") is True
        page.click("#importReview")
        assert "Duplicate" in page.locator("#importResult").inner_text()
        assert page.evaluate("data.length") == 209
        page.click("#importClose")
        open_home_tool("library","universalOpen")
        page.click("#lookupToolsOpen")
        page.select_option("#universalModule","motors")
        page.get_by_role("button",name="Show results",exact=True).click()
        page.fill("#universalQuery","QA-MOTOR")
        assert "1 references" in page.locator("#universalCount").inner_text()
        page.locator("#universalResults button",has_text="Share").first.click()
        assert "1.5 kW" in page.locator("#sharePreview").input_value()
        assert "user-imported / unverified" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.locator("#universalResults button",has_text="Save").first.click()
        assert page.evaluate("workspace.bookmarks.length") == 2
        page.click("#universalClose")
        open_home_tool("workspace","backupOpen")
        assert page.locator("#backupApply").is_disabled()
        with page.expect_download() as download:
            page.click("#backupExport")
        assert download.value.suggested_filename.endswith(".json")
        page.locator("#backupFile").set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":b'{"format":"wrong"}'})
        page.wait_for_function("document.querySelector('#backupReview').textContent.includes('rejected')")
        assert page.locator("#backupApply").is_disabled()
        assert page.evaluate("workspace.references.length") == 5
        backup = page.evaluate("backupPayload()")
        backup["workspace"]["references"][0]["summary"] = "Restored reference summary"
        page.locator("#backupFile").set_input_files({"name":"valid.json","mimeType":"application/json","buffer":json.dumps(backup).encode()})
        page.wait_for_function("!document.querySelector('#backupConfirm').disabled")
        assert page.evaluate("workspace.references[0].summary") == "Synthetic test reference"
        assert page.locator("#backupApply").is_disabled()
        page.check("#backupConfirm")
        page.click("#backupApply")
        page.wait_for_function("document.querySelector('#backupStatus').textContent.includes('restored')")
        assert page.evaluate("workspace.references[0].summary") == "Restored reference summary"
        page.click("#backupClose")
        open_home_tool("bearings","interchangeOpen")
        page.select_option("#interchangeRef","1")
        page.select_option("#interchangeCandidate","2")
        page.fill("#reqC","100")
        page.click("#interchangeRun")
        assert "manual engineering review" in page.locator("#interchangeResult").inner_text()
        assert "Dimensions — different" in page.locator("#interchangeResult").inner_text()
        page.click("#interchangeShare")
        assert "Manual engineering review" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.click("#interchangeClose")
        open_home_tool("bearings","engineeringOpen")
        page.select_option("#engineeringMode","grease")
        page.fill("#greaseD","52")
        page.fill("#greaseB","15")
        page.click("#engineeringCalculate")
        assert "Confirm side" in page.locator("#engineeringResult").inner_text()
        page.check("#greaseConfirm")
        page.click("#engineeringCalculate")
        assert "3.9 g" in page.locator("#engineeringResult").inner_text()
        page.click("#engineeringShare")
        assert "3.9 g" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.click("#engineeringClose")
        open_home_tool("bearings","referenceOpen")
        page.select_option("#referenceMode","damage")
        assert page.locator("#damageCards svg").count() == 6
        page.click("#referenceClose")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        ctx.set_offline(True)
        page.reload()
        page.wait_for_selector("#homeView")
        page.click("#savedTab")
        assert page.locator("#savedList .library-row").count() == 1
        close_home_menu()
        page.click("#searchTab")
        page.click("#lookupToolsOpen")
        page.click("#universalBearingTools")
        assert "209 of 209" in page.locator("#count").inner_text()
        close_home_menu()
        page.click("#homeTab")
        open_home_tool("bearings","engineeringOpen")
        assert page.evaluate("lifeEstimate(20,10,1000,3).rev") == 8000000
        page.click("#engineeringClose")
        close_home_menu()
        page.click("#homeTab")
        open_home_tool("library","universalOpen")
        page.click("#lookupToolsOpen")
        page.select_option("#universalModule","motors")
        page.get_by_role("button",name="Show results",exact=True).click()
        page.fill("#universalQuery","QA-MOTOR")
        assert "Restored reference summary" in page.locator("#universalResults").inner_text()
        # Check source isolation across all built-ins and restored imports without a network request.
        audit = page.evaluate("""() => {
          const root=document.createElement('div');
          const items=[...builtinReferences(),...workspace.references];
          let linked=0;
          for (const item of items) {
            renderComponentSources(root,item);
            const links=[...root.querySelectorAll('a:not(.oring-spec-link):not(.seal-guide-link):not(.jsb-seal-link)')].map(a=>a.getAttribute('href'));
            if (JSON.stringify(links)!==JSON.stringify(item.sources.map(s=>s.url)) ||
                root.querySelector('h3').textContent!==item.title ||
                root.querySelectorAll('.spec-line').length!==item.specs.length ||
                root.querySelector('iframe')) throw Error(item.id);
            if (links.length) linked++;
          }
          return [items.length,linked];
        }""")
        print("Reference audit [total, linked]", audit)
        assert audit == [2248, 2155]
        page.click("#lookupToolsOpen")
        page.check("#universalSaved")
        page.get_by_role("button",name="Show results",exact=True).click()
        assert "1 references" in page.locator("#universalCount").inner_text()
        page.click("#universalClose")
        open_home_tool("bearings","mountedOpen")
        assert "43 of 43" in page.locator("#mountedCount").inner_text()
        assert page.locator("#mountedResults .compact-ref").count() == 8
        first = page.locator("#mountedResults .compact-ref").first.inner_text()
        page.locator("#mountedPager button",has_text="Next").click()
        assert page.locator("#mountedResults .compact-ref").first.inner_text() != first
        page.locator("#mountedResults button[aria-label^='View details']").first.click()
        assert page.locator("#referenceDetailDialog").is_visible()
        assert page.locator("#referenceDetailBody .spec-line").count() > 5
        page.click("#referenceDetailBody .component-references")
        assert page.locator("#componentSourceBody h3").inner_text() == page.locator("#referenceDetailBody h3").first.inner_text()
        page.click("#componentSourceBody summary")
        assert page.locator("#componentSourceBody .spec-line").first.is_visible()
        assert "NTN family catalog" in page.locator("#componentSourceBody").inner_text()
        page.click('[data-close-modal="componentSources"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        assert page.locator("#mountedDialog").is_visible()
        page.click("#mountedClose")
        close_home_menu()
        page.click("#homeTab")
        close_home_menu()
        page.fill("#homeQuery","6205")
        page.locator("#homeForm button").click()
        page.click("#lookupToolsOpen")
        page.click("#universalBearingTools")
        page.click("#xrefToggle")
        assert page.locator("#xrefDialog").is_visible()
        assert page.locator("#xrefDialog #matchSummary").is_visible()
        page.click('[data-close-modal="xrefDialog"]')
        page.click("#aboutTab")
        page.get_by_role("button",name="Catalog documentation and sources").click()
        assert page.locator("#aboutDialog #catalogSources").is_visible()
        page.click('[data-close-modal="aboutDialog"]')
        # V5.1 priority manufacturer references
        assert page.evaluate("motorCatalog.length") == 14
        assert page.evaluate("priorityReferences().length") == 14
        assert page.evaluate("new Set(builtinReferences().map(r=>r.id)).size === builtinReferences().length")
        close_home_menu()
        page.click("#homeTab")
        open_home_tool("motors","motorOpen")
        assert "14 of 14" in page.locator("#motorCount").inner_text()
        assert page.locator("#motorResults .compact-ref").count() == 8
        page.fill("#motorQuery","DRN80M4")
        assert "1 of 14" in page.locator("#motorCount").inner_text()
        page.locator("#motorResults button[aria-label^='View details']").first.click()
        assert page.locator("#referenceDetailDialog").is_visible()
        page.click("#referenceDetailBody .component-references")
        assert "DRN80M4" in page.locator("#componentSourceBody").inner_text()
        assert page.locator("#componentSources iframe").count() == 0
        assert page.eval_on_selector("#componentSources", "d => d.scrollWidth <= d.clientWidth + 1")
        assert page.locator("#componentSourceBody a").first.get_attribute("href").startswith("https://")
        preview = page.locator("#componentSourceBody article button").first
        preview.click()
        assert "Offline" in page.locator("#componentSourceBody").inner_text()
        assert page.locator("#componentSources iframe").count() == 0
        assert preview.inner_text() == "Retry preview"
        ctx.set_offline(False)
        page.wait_for_function("navigator.onLine")
        page.route("https://**/*", lambda route: route.fulfill(content_type="text/html", body="<p>Fixture</p>"))
        page.locator("#componentSourceBody article button").first.click()
        page.frame_locator("#componentSources iframe").locator("p").wait_for()
        assert page.locator("#componentSources iframe").get_attribute("src") == page.locator("#componentSourceBody a").first.get_attribute("href")
        page.unroute("https://**/*")
        ctx.set_offline(True)
        page.click('[data-close-modal="componentSources"]')
        page.wait_for_selector("#componentSourceBody article",state="detached")
        assert "1.56 A" in page.locator("#referenceDetailBody").inner_text()
        assert "1751 rpm" in page.locator("#referenceDetailBody").inner_text()
        assert "Unknown" in page.locator("#referenceDetailBody").inner_text()
        page.locator("#referenceDetailBody button",has_text="Motor calculations").click()
        assert page.locator("#motorPowerUnit").input_value() == "kW"
        page.click("#motorCalcRun")
        calc = page.evaluate("motorCalc(60,4,1751,.75,'kW')")
        assert calc["synchronous"] == 1800
        assert abs(calc["slip"] - 2.7222222222222223) < 1e-9
        assert abs(calc["torque"] - 750/(2*3.141592653589793*1751/60)) < 1e-9
        assert "1,800 rpm" in page.locator("#motorCalcResult").inner_text(), page.locator("#motorCalcResult").inner_text()
        assert not page.locator("#motorCalcShare").is_disabled()
        page.click("#motorCalcShare")
        assert "Motor speed, slip and shaft torque" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.click('[data-close-modal="motorToolsDialog"]')
        assert page.locator("#referenceDetailDialog").is_visible()
        page.locator("#referenceDetailBody button",has_text="Compare motors").click()
        page.click("#motorCompareRun")
        assert "Different" in page.locator("#motorComparison").inner_text()
        assert not page.locator("#motorCompareShare").is_disabled()
        page.click('[data-close-modal="motorCompareDialog"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        assert page.locator("#motorDialog").is_visible()
        page.click("#motorNameplateOpen")
        page.fill("#motorNoteMake","SEW-EURODRIVE")
        page.fill("#motorNotePart","TEST-ONLY")
        page.fill("#motorNoteVoltage","460")
        page.click("#motorNoteShare")
        assert "user-entered / unverified" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.click('[data-close-modal="motorNameplateDialog"]')
        page.click('[data-close-modal="motorDialog"]')
        open_home_tool("gearboxes","gearboxOpen")
        assert page.locator("#universalModule").input_value() == "gearboxes"
        page.fill("#universalQuery","Hyponic")
        assert "3 references" in page.locator("#universalCount").inner_text()
        page.locator("#universalResults button[aria-label^='View details']").first.click()
        assert "5:1–1440:1" in page.locator("#referenceDetailBody").inner_text()
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.click("#universalClose")
        open_home_tool("drives","driveOpen")
        page.fill("#universalQuery","FR-E840")
        assert "1 references" in page.locator("#universalCount").inner_text()
        page.locator("#universalResults button[aria-label^='View details']").first.click()
        assert "400 V" in page.locator("#referenceDetailBody").inner_text()
        page.click('[data-close-modal="referenceDetailDialog"]')
        page.click("#universalClose")
        close_home_menu()
        # V5.2 gearbox identification and service references
        # Audit supported design patterns against SEW edition 02/2026.
        patterns = {
            "R": ["RX77","RXF77","R77","R77F","RF77","RZ77","RM77"],
            "F": ["F77","FA77B","FH77B","FV77B","FF77","FAF77","FHF77","FVF77","FA77","FH77","FT77","FV77","FZ77","FAZ77","FHZ77","FVZ77","FM77","FAM77"],
            "K": ["K77","KA77B","KAF77B","KF77B","KH77B","KHF77B","KV77B","KF77","KAF77","KHF77","KVF77","KA77","KH77","KT77","KV77","KZ77","KAZ77","KHZ77","KVZ77","KM77","KAM77"],
            "S": ["S77","SF77","SAF77","SHF77","SA77","SH77","ST77","SAZ77","SHZ77"],
            "W": ["W77","WF77","WAF77","WA77","WHF77","WH77","WT77"],
        }
        for codes in patterns.values():
            for code in codes:
                result = dict(page.evaluate("(code)=>decodeGear('sew',code).entries",code))
                assert result["Recognized design pattern"] == code, (code,result)
        for code in ("KA771234","KA77-99","KA77X","KA77B2"):
            result = dict(page.evaluate("(code)=>decodeGear('sew',code).entries",code))
            assert "Recognized design pattern" not in result, (code,result)
        assert "Fortress" in dict(page.evaluate("decodeGear('sumitomo','RN123').entries"))["Family candidates"]
        assert "HEDCON" in dict(page.evaluate("decodeGear('sumitomo','C123').entries"))["Family candidates"]
        assert "PARAMAX" in dict(page.evaluate("decodeGear('sumitomo','P123').entries"))["Family candidates"]
        assert "53068520331.html" in page.evaluate("gearService('sew','M4','KA77').sources[1].url")

        assert page.evaluate("gearReferences().length") == 9
        assert page.locator("#homeView .module-card").count() == 12
        assert page.locator("#homeView #gearDecodeOpen").count() == 0
        open_home_tool("gearboxes","gearDecodeOpen")
        page.fill("#gearDecodePart","KA77 DRN100L4")
        page.click("#gearDecodeRun")
        assert "Helical-bevel" in page.locator("#gearDecodeResult").inner_text()
        assert "Keyed hollow output" in page.locator("#gearDecodeResult").inner_text()
        assert "DRN100L4" in page.locator("#gearDecodeResult").inner_text()
        page.locator("#gearDecodeResult button",has_text="View DRN100L4 rating").click()
        assert page.locator("#referenceDetailDialog").is_visible()
        page.click('[data-close-modal="referenceDetailDialog"]')
        assert page.locator("#gearDecodeDialog").is_visible()
        page.fill("#gearDecodePart","KAF77B DRN100L4")
        page.click("#gearDecodeRun")
        assert "Foot and B5 flange" in page.locator("#gearDecodeResult").inner_text()
        page.fill("#gearDecodePart","KQ77X")
        page.click("#gearDecodeRun")
        assert "Unsupported variant" in page.locator("#gearDecodeResult").inner_text()
        assert "Unresolved" in page.locator("#gearDecodeResult").inner_text()
        page.select_option("#gearDecodeMake","sumitomo")
        page.fill("#gearDecodePart","RNYM 1-1520YC-F1-60")
        page.click("#gearDecodeRun")
        assert "Fortress" in page.locator("#gearDecodeResult").inner_text()
        assert "Unresolved complete model" in page.locator("#gearDecodeResult").inner_text()
        page.click("#gearDecodeShare")
        assert "partial designation interpretation" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.fill("#gearDecodePart","RN")
        assert page.locator("#gearDecodeShare").is_disabled()
        page.click('[data-close-modal="gearDecodeDialog"]')
        assert page.locator("#homeGroup-gearboxes").is_visible()
        page.click("#gearServiceOpen")
        page.select_option("#gearServiceFamily","hyponic")
        assert "long-life grease" in page.locator("#gearServiceResult").inner_text()
        assert not page.locator("#gearMountWrap").is_visible()
        page.select_option("#gearServiceFamily","cyclo")
        assert "6060–6125" in page.locator("#gearServiceResult").inner_text()
        page.select_option("#gearServiceFamily","sew")
        page.select_option("#gearMount","M4")
        page.click("#gearServiceResult .component-references")
        assert "M4" in page.locator("#componentSourceBody").inner_text()
        assert page.locator("#componentSources iframe").count() == 0
        assert page.eval_on_selector("#componentSources", "d => d.scrollWidth <= d.clientWidth + 1")
        page.click('[data-close-modal="componentSources"]')
        page.wait_for_selector("#componentSourceBody article",state="detached")
        assert "M4" in page.locator("#gearServiceResult").inner_text()
        assert "Not established" in page.locator("#gearServiceResult").inner_text()
        page.click("#gearServiceShare")
        assert "Gearbox mounting and lubrication reference" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.click('[data-close-modal="gearServiceDialog"]')
        page.click("#gearCalcOpen")
        page.fill("#gearInputRPM","1750")
        page.fill("#gearRatio","25")
        page.click("#gearCalcRun")
        assert "70 rpm" in page.locator("#gearCalcResult").inner_text()
        assert page.evaluate("gearCalc('speed',1750,25,NaN,null,null).estimatedTorque") is None
        page.fill("#gearInputTorque","20")
        page.click("#gearCalcRun")
        assert "requires positive input torque and efficiency" in page.locator("#gearCalcResult").inner_text()
        assert page.locator("#gearCalcShare").is_disabled()
        page.fill("#gearEfficiency","90")
        page.click("#gearCalcRun")
        assert "450 N·m" in page.locator("#gearCalcResult").inner_text()
        page.click("#gearCalcShare")
        assert "25:1" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.select_option("#gearCalcMode","ratio")
        page.fill("#gearOutputRPM","70")
        page.click("#gearCalcRun")
        assert "25:1" in page.locator("#gearCalcResult").inner_text()
        page.fill("#gearOutputRPM","2000")
        page.click("#gearCalcRun")
        assert page.locator("#gearCalcShare").is_disabled()
        page.click('[data-close-modal="gearCalcDialog"]')
        page.click("#gearNoteOpen")
        page.click("#gearNoteShare")
        assert "Enter manufacturer" in page.locator("#gearNoteStatus").inner_text()
        page.fill("#gearNoteMake","Sumitomo")
        page.fill("#gearNotePart","QA-ONLY")
        page.fill("#gearNoteRatio","25:1")
        page.click("#gearNoteShare")
        assert "user-entered / unverified" in page.locator("#sharePreview").input_value()
        assert "QA-ONLY" in page.locator("#sharePreview").input_value()
        page.click("#shareClose")
        page.click('[data-close-modal="gearNoteDialog"]')
        close_home_menu()
        # V5.2.1 universal search from Home, bottom tab and retained history
        page.click("#homeTab")
        page.fill("#homeQuery","KA77 DRN100L4")
        page.locator("#homeForm button").click()
        assert page.locator("#universalDialog").is_visible()
        assert page.locator("#universalModule").input_value() == ""
        assert page.locator("#universalQuery").input_value() == "KA77 DRN100L4"
        assert "Related designation" in page.locator("#universalResults").inner_text()
        assert "DRN100L4" in page.locator("#universalResults").inner_text()
        page.click("#universalSuggestedDecode")
        assert page.locator("#gearDecodeDialog").is_visible()
        assert page.locator("#gearDecodePart").input_value() == "KA77 DRN100L4"
        assert "Helical-bevel" in page.locator("#gearDecodeResult").inner_text()
        page.click('[data-close-modal="gearDecodeDialog"]')
        assert page.locator("#universalDialog").is_visible()
        assert page.locator("#universalQuery").input_value() == "KA77 DRN100L4"
        page.fill("#universalQuery","RNYM 1-1520YC-F1-60")
        page.click("#universalSuggestedDecode")
        assert page.locator("#gearDecodeMake").input_value() == "sumitomo"
        assert "Fortress" in page.locator("#gearDecodeResult").inner_text()
        page.click('[data-close-modal="gearDecodeDialog"]')
        page.fill("#universalQuery","SKF 6205-2RSH/C3")
        page.click("#universalSuggestedDecode")
        assert page.locator("#referenceDialog").is_visible()
        assert page.locator("#suffixMake").input_value() == "SKF"
        assert "Contact seals on both sides" in page.locator("#suffixResult").inner_text()
        page.click("#referenceClose")
        page.fill("#universalQuery","FR E840-TEST")
        assert "Family candidate" in page.locator("#universalResults").inner_text()
        assert "FR-E840" in page.locator("#universalResults").inner_text()
        assert not page.locator("#universalSuggestedDecode").is_visible()
        page.fill("#universalQuery","DRN100L4")
        assert "Exact designation" in page.locator("#universalResults").inner_text()
        page.fill("#universalQuery","UCP205D1")
        assert "UCP205D1" in page.locator("#universalResults").inner_text()
        page.fill("#universalQuery","6205")
        page.locator("#universalResults button[aria-label^='View details']").first.click()
        assert page.locator("#pictureDialog").is_visible()
        page.click("#bearingReferences")
        assert "6205" in page.locator("#componentSourceBody").inner_text()
        assert page.locator("#componentSources iframe").count() == 0
        assert page.eval_on_selector("#componentSources", "d => d.scrollWidth <= d.clientWidth + 1")
        page.click('[data-close-modal="componentSources"]')
        page.wait_for_selector("#componentSourceBody article",state="detached")
        page.click("#closePicture")
        assert page.locator("#universalDialog").is_visible()
        page.fill("#universalQuery","UNKNOWN-XYZ-908765")
        assert "No matching local reference" in page.locator("#universalResults").inner_text()
        assert not page.locator("#universalDecodeOpen").is_disabled()
        page.click("#lookupToolsOpen")
        page.click("#universalDecodeOpen")
        assert page.locator("#universalDecodePart").input_value() == "UNKNOWN-XYZ-908765"
        page.locator('[data-close-modal="universalDecodeDialog"]').click()
        page.click("#universalClose")
        page.click("#searchTab")
        assert page.locator("#universalDialog").is_visible()
        assert page.locator("#universalModule").input_value() == ""
        page.fill("#universalQuery","QA-MOTOR")
        assert "Test motor fixture" in page.locator("#universalResults").inner_text()
        page.click("#lookupToolsOpen")
        page.select_option("#universalModule","sensors")
        page.get_by_role("button",name="Show results",exact=True).click()
        assert "0 references" in page.locator("#universalCount").inner_text()
        page.click("#universalClose")
        page.click("#homeTab")
        page.click("#home-workspace")
        page.locator("#recentHome button",has_text="QA-MOTOR").click()
        assert page.locator("#universalQuery").input_value() == "QA-MOTOR"
        assert page.locator("#universalDialog").is_visible()
        page.click("#universalClose")
        close_home_menu()
        open_home_tool("library","orderOpen")
        assert page.inner_text("#orderNumber") == "CDQ2B32-20DZ"
        page.select_option("#order-bumper","C")
        page.select_option("#order-rod","M")
        assert page.inner_text("#orderNumber") == "CDQ2B32-20DCMZ"
        page.select_option("#order-port","TN")
        page.select_option("#order-stroke","100")
        page.select_option("#order-bore","20")
        assert page.is_disabled("#orderDownload")
        page.select_option("#order-port","")
        page.select_option("#order-stroke","30")
        assert page.inner_text("#orderNumber") == "CDQ2B20-30DCMZ"
        with page.expect_download() as sheet:
            page.click("#orderDownload")
        assert "CDQ2B20-30DCMZ" in sheet.value.path().read_text()
        page.click("#orderRefs")
        page.click(".spec-files > details > summary")
        picker = page.locator(".spec-files input[type=file]")
        picker.set_input_files({"name":"bad.pdf","mimeType":"application/pdf","buffer":b"invalid"})
        page.get_by_text("Choose a PDF, HTML, JPG, PNG or WebP document.",exact=True).wait_for()
        pdf_page = ctx.new_page()
        pdf_page.set_content("<h1>Offline PDF test</h1>")
        fixture = pdf_page.pdf()
        pdf_page.close()
        picker.set_input_files({"name":"test.pdf","mimeType":"application/pdf","buffer":fixture})
        page.get_by_text("Download saved PDF",exact=True).wait_for()
        page.click('[data-close-modal="componentSources"]')
        page.select_option("#order-rod","")
        page.click("#orderRefs")
        page.click(".spec-files > details > summary")
        page.get_by_text("No attachment saved.",exact=True).wait_for()
        page.click('[data-close-modal="componentSources"]')
        page.select_option("#order-rod","M")
        page.click("#orderRefs")
        page.click(".spec-files > details > summary")
        with page.expect_download() as doc:
            page.get_by_text("Download saved PDF",exact=True).click()
        assert doc.value.path().read_bytes() == fixture
        page.get_by_role("button",name="View attachment").click()
        assert page.locator("#attachmentBody iframe").get_attribute("src").startswith("blob:")
        assert page.locator("#attachmentBody a").get_attribute("href") == page.locator("#attachmentBody iframe").get_attribute("src")
        page.click('[data-close-modal="attachmentViewer"]')
        page.wait_for_function("attachmentURL===null")
        assert page.locator("#componentSources").is_visible()
        page.click('[data-close-modal="componentSources"]')
        # Multi-manufacturer builder: every supported catalog row must round-trip.
        page.select_option("#orderFamily","sensor")
        page.select_option("#part-body","M18")
        page.select_option("#part-output_type","PNP")
        page.select_option("#part-operation",label="NC · Normally closed")
        page.select_option("#part-connection","M12 connector")
        assert page.inner_text("#orderNumber") == "E2E-X5F2-M1"
        page.click("#orderRefs")
        assert "Omron E2E-X5F2-M1" in page.inner_text("#componentSourceBody")
        page.click('[data-close-modal="componentSources"]')
        page.select_option("#orderFamily","fitting")
        page.select_option("#part-shape","Elbow")
        page.select_option("#part-thread","R1/4")
        page.select_option("#part-tube","8 mm")
        assert page.inner_text("#orderNumber") == "QSL-1/4-8"
        assert "153049" in page.inner_text("#orderIntro")
        page.select_option("#part-thread","R1/2")
        assert "8 mm" not in page.locator("#part-tube option").all_text_contents()
        assert page.eval_on_selector("#orderDialog","d=>d.scrollWidth<=d.clientWidth+1")
        counts=page.evaluate("""()=>{
          const counts={};
          for(const r of builtinReferences()){
            const key=builderFamily(r);
            if(!key)continue;
            chooseFamily(key,r);
            if(orderItem.id!==r.id || $('orderNumber').textContent!==r.designation ||
               $('orderOEM').href!==new URL(r.sources[0].url).href)throw Error(r.id);
            counts[key]=(counts[key]||0)+1;
          }
          return counts;
        }""")
        print("Catalog builder audit", counts)
        assert counts["mounted"]==43 and counts["motor"]==14 and counts["sumitomoMotor"]==8 and counts["bearing"]>0
        assert counts["fitting"]==34 and counts["sensor"]==24
        assert counts["industrialSensor"]==13 and counts["industrialDrive"]==7
        page.click('[data-close-modal="orderDialog"]')
        close_home_menu()
        open_home_tool("pneumatics","browseFittings")
        assert "34 references" in page.inner_text("#universalCount")
        page.fill("#universalQuery","153049")
        page.locator("#universalResults button[aria-label^='View details']").first.click()
        page.locator("#referenceDetailBody button",has_text="Open in part builder").click()
        assert page.inner_text("#orderNumber")=="QSL-1/4-8"
        page.click('[data-close-modal="orderDialog"]')
        page.click('[data-close-modal="referenceDetailDialog"]')
        assert page.input_value("#universalQuery")=="153049"
        page.click("#universalClose")
        close_home_menu()
        open_home_tool("sensors","homeSensorAll")
        page.fill("#universalQuery","E2E-X10E1 2M")
        page.click("#orderSearch")
        assert page.inner_text("#orderNumber")=="E2E-X10E1 2M"
        page.click('[data-close-modal="orderDialog"]')
        # Download the exact Omron sheet, attach it, and recover it after an offline reload.
        page.fill("#universalQuery","E2E-X2F1 2M")
        page.locator("#universalResults button[aria-label^='View details']").first.click()
        page.click("#referenceDetailBody .component-references")
        with page.expect_download() as exported:
            page.get_by_role("button",name="Download spec sheet",exact=True).click()
        name=exported.value.suggested_filename
        body=exported.value.path().read_bytes()
        assert name.endswith(".html") and b"Omron E2E-X2F1 2M" in body
        page.click(".spec-files > details > summary")
        picker=page.locator(".spec-files input[type=file]")
        assert ".html" in picker.get_attribute("accept")
        picker.set_input_files({"name":name,"mimeType":"text/html","buffer":body})
        page.get_by_text("Download saved HTML",exact=True).wait_for()
        page.reload()
        page.wait_for_selector("#homeView")
        open_home_tool("sensors","homeSensorAll")
        page.fill("#universalQuery","E2E-X2F1 2M")
        page.click("#orderSearch")
        page.click("#orderRefs")
        assert not page.evaluate("navigator.onLine")
        page.get_by_role("button",name="View attachment").click()
        viewer=page.frame_locator("#attachmentBody iframe")
        viewer.locator("h1").wait_for()
        assert "Omron E2E-X2F1 2M" in viewer.locator("h1").inner_text()
        assert "PNP" in viewer.locator("table").inner_text()
        assert page.locator("#attachmentBody iframe").get_attribute("sandbox") == ""
        assert page.eval_on_selector("#attachmentViewer","d=>d.scrollWidth<=d.clientWidth+1")
        page.click('[data-close-modal="attachmentViewer"]')
        page.wait_for_selector("#attachmentBody iframe",state="detached")
        assert page.locator("#componentSources").is_visible()
        assert page.evaluate("""()=>{
          const doc=new DOMParser().parseFromString(offlineSheet('<h1 onclick="x()">Safe</h1><script>bad()</script><img src="https://example.com"><a href="https://example.com">text</a>'),'text/html');
          return doc.body.textContent==='Safetext'&&!doc.querySelector('script,img,a,[onclick]');
        }""")
        print("PASS: offline HTML viewer, PDF blob handoff, isolation and Back navigation")
        page.click(".spec-files > details > summary")
        with page.expect_download() as restored:
            page.get_by_text("Download saved HTML",exact=True).click()
        assert restored.value.suggested_filename==name and restored.value.path().read_bytes()==body
        page.once("dialog",lambda d:d.accept())
        page.get_by_text("Remove HTML",exact=True).click()
        page.get_by_text("No attachment saved.",exact=True).wait_for()
        assert not page.get_by_role("button",name="View attachment").is_visible()
        page.get_by_text("Save current spec sheet offline",exact=True).click()
        page.get_by_text("Download saved HTML",exact=True).wait_for()
        print("PASS: Omron HTML export, attachment, offline reload, builder retrieval, removal and direct save")
        page.click('[data-close-modal="componentSources"]')
        page.click('[data-close-modal="orderDialog"]')
        page.click("#universalClose")
        close_home_menu()
        assert not errors, errors
        print("PASS: navigation, details, favorites, comparisons, history, photo confirmation, persistent storage, offline reload, engineering calculations, suffix decoding, supplier reference, mounted catalog, universal schema, reviewed imports, reference sharing, bookmarks, backup review and restore, interchange, lubrication, floating dialog geometry, nested Back navigation, SEW motor catalog and calculations, Hyponic and Mitsubishi family references, compact Home module cards and nested menu navigation, gearbox identification, mounting and lubrication, reduction calculations and gearbox note sharing, universal search and direct decoders")
        browser.close()
finally:
    server.shutdown()
    server.server_close()
