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
        assert page.locator(".tabs button").count() == 5
        for width in (320,390,430,1280):
            page.set_viewport_size({"width":width,"height":844})
            boxes = [b.bounding_box() for b in page.locator(".tabs button").all()]
            assert all(b and b["x"] >= 0 and b["x"] + b["width"] <= width + 1 and b["height"] >= 44 for b in boxes), boxes
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":390,"height":844})
        page.fill("#homeQuery","6205")
        page.locator("#homeForm button").click()
        assert page.locator("#searchView").is_visible()
        assert page.locator("#cards article").count() > 1
        page.locator("#cards button[data-picture]").first.click()
        assert page.locator("#fullSpecs .spec-line").count() == 17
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
        page.locator("#snapshotList button").first.click()
        assert page.locator("#compareView").is_visible()
        page.click("#homeTab")
        page.click("#scanOpen")
        page.locator("#photoInput").set_input_files({"name":"sample.svg","mimeType":"image/svg+xml","buffer":b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><text x="10" y="40">6205</text></svg>'})
        page.wait_for_selector("#photoPreview")
        page.fill("#markingText","6205")
        assert page.locator("#scanCandidates button").count() > 0
        page.locator("#scanForm button[type=submit]").click()
        assert page.locator("#query").input_value() == "6205"
        page.click("#searchTab")
        page.click("#reset")
        assert "197 of 197" in page.locator("#count").inner_text()
        # V4.9 engineering and reference tools
        assert page.evaluate("data.length") == 197
        assert page.evaluate("data.filter(r=>r.verified).length") == 31
        assert page.evaluate("new Set(data.map(r=>r.key)).size") == 197
        assert page.evaluate("data.find(r=>r.mfg==='NTN'&&r.part==='6207').C") == 28.4
        assert page.evaluate("data.find(r=>r.mfg==='SNR'&&r.part==='6308').speedBasis") == "Mechanical limiting speed"
        page.click("#homeTab")
        page.click("#engineeringOpen")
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
        page.click("#referenceOpen")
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
        page.fill("#homeQuery","6308")
        page.locator("#homeForm button").click()
        page.locator("#cards button[data-picture]").first.click()
        page.click("#detailEngineering")
        assert page.locator("#engineeringDialog").is_visible()
        assert page.locator("#engineeringContext").inner_text() != "Manual entry"
        page.click("#engineeringClose")
        page.click("#reset")
        # V5 industrial workspace and mounted catalog
        assert page.evaluate("mountedCatalog.length") == 43
        assert page.evaluate("new Set(mountedCatalog.map(r=>r.id)).size") == 43
        assert page.evaluate("mountedCatalog.find(r=>r.part==='UCP205-100D1').bore") == 25.4
        page.click("#homeTab")
        page.click("#mountedOpen")
        page.fill("#mountedQuery","UCP205-100D1")
        assert "1 of 43" in page.locator("#mountedCount").inner_text()
        page.fill("#mountedBore","25")
        assert "0 of 43" in page.locator("#mountedCount").inner_text()
        page.fill("#mountedBore","25.4")
        assert "1 of 43" in page.locator("#mountedCount").inner_text()
        page.locator("#mountedResults button").first.click()
        assert page.locator("#equipmentDialog").is_visible()
        assert page.locator("#equipPart").input_value() == "UCP205-100D1"
        page.fill("#equipAsset","Conveyor A")
        page.fill("#equipPosition","Drive end")
        page.fill("#equipQty","2")
        page.click("#equipSave")
        assert "Position saved locally" in page.locator("#equipmentStatus").inner_text()
        assert page.evaluate("workspace.equipment[0].link") == "NTN:UCP205-100D1"
        page.fill("#equipAsset","Conveyor A")
        page.fill("#equipPosition","Drive end")
        page.fill("#equipPart","6205")
        page.click("#equipSave")
        assert "already exist" in page.locator("#equipmentStatus").inner_text()
        page.locator("#equipmentList button",has_text="Edit").first.click()
        page.fill("#equipQty","3")
        page.click("#equipSave")
        assert page.evaluate("workspace.equipment[0].qty") == 3
        page.click("#equipmentClose")
        page.click("#backupOpen")
        assert page.locator("#backupApply").is_disabled()
        with page.expect_download() as download:
            page.click("#backupExport")
        assert download.value.suggested_filename.endswith(".json")
        page.locator("#backupFile").set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":b'{"format":"wrong"}'})
        page.wait_for_function("document.querySelector('#backupReview').textContent.includes('rejected')")
        assert page.locator("#backupApply").is_disabled()
        assert page.evaluate("workspace.equipment.length") == 1
        backup = page.evaluate("backupPayload()")
        backup["workspace"]["equipment"][0]["qty"] = 7
        import json
        page.locator("#backupFile").set_input_files({"name":"valid.json","mimeType":"application/json","buffer":json.dumps(backup).encode()})
        page.wait_for_function("!document.querySelector('#backupConfirm').disabled")
        assert page.evaluate("workspace.equipment[0].qty") == 3
        assert page.locator("#backupApply").is_disabled()
        page.check("#backupConfirm")
        page.click("#backupApply")
        assert "restored" in page.locator("#backupStatus").inner_text()
        assert page.evaluate("workspace.equipment[0].qty") == 7
        page.click("#backupClose")
        page.click("#interchangeOpen")
        page.select_option("#interchangeRef","1")
        page.select_option("#interchangeCandidate","2")
        page.fill("#reqC","100")
        page.click("#interchangeRun")
        assert "manual engineering review" in page.locator("#interchangeResult").inner_text()
        assert "Dimensions — different" in page.locator("#interchangeResult").inner_text()
        page.click("#interchangeClose")
        page.click("#engineeringOpen")
        page.select_option("#engineeringMode","grease")
        page.fill("#greaseD","52")
        page.fill("#greaseB","15")
        page.click("#engineeringCalculate")
        assert "Confirm side" in page.locator("#engineeringResult").inner_text()
        page.check("#greaseConfirm")
        page.click("#engineeringCalculate")
        assert "3.9 g" in page.locator("#engineeringResult").inner_text()
        page.click("#engineeringClose")
        page.click("#referenceOpen")
        page.select_option("#referenceMode","damage")
        assert page.locator("#damageCards svg").count() == 6
        page.click("#referenceClose")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        ctx.set_offline(True)
        page.reload()
        page.wait_for_selector("#homeView")
        page.click("#savedTab")
        assert page.locator("#savedList .library-row").count() == 1
        page.click("#searchTab")
        assert "197 of 197" in page.locator("#count").inner_text()
        page.click("#homeTab")
        page.click("#engineeringOpen")
        assert page.evaluate("lifeEstimate(20,10,1000,3).rev") == 8000000
        page.click("#engineeringClose")
        page.click("#homeTab")
        page.click("#equipmentOpen")
        assert "Spares: 7" in page.locator("#equipmentList").inner_text()
        page.click("#equipmentClose")
        page.click("#mountedOpen")
        assert "43 of 43" in page.locator("#mountedCount").inner_text()
        page.click("#mountedClose")
        assert not errors, errors
        print("PASS: navigation, details, favorites, comparisons, history, photo confirmation, persistent storage, offline reload, engineering calculations, suffix decoding, supplier reference, mounted catalog, equipment inventory, backup review and restore, interchange and lubrication")
        browser.close()
finally:
    server.shutdown()
    server.server_close()
