"""Mobile/desktop visual contract for the industrial UI; no external services."""
import os
import json
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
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
        page.goto(url)
        expect(page.locator("#homeQuery")).to_be_visible()
        assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(11, 15, 20)"
        assert page.locator(".tabs button").count() == 5
        for size in (320, 390, 430, 1280):
            page.set_viewport_size({"width": size, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"Home overflow at {size}"
            for selector in ("#homeQuery", "#home-library", "#home-workspace", ".tabs button"):
                assert page.locator(selector).first.bounding_box()["height"] >= 44, selector
        page.set_viewport_size({"width":390,"height":844})
        for id in ("bore","od","width"):
            expect(page.locator("#"+id)).to_have_attribute("inputmode","decimal")
        page.locator("#homeQuery").fill("Omron E2E-X2F1 2M")
        page.locator("#homeQuery").press("Enter")
        expect(page.locator("#universalSuggestedDecode")).to_be_visible()
        expect(page.locator("#universalResults .badge--verified").first).to_be_visible()
        # V6.2: image-first cards must retain usable actions at narrow widths.
        card = page.locator("#universalResults .visual-reference-card").first
        expect(card).to_be_visible()
        for width in (320, 390, 430):
            page.set_viewport_size({"width":width,"height":844})
            image = card.locator(".product-image-preview")
            expect(image).to_be_visible()
            rect = image.bounding_box()
            assert rect["width"] >= 90 and abs(rect["width"] - rect["height"]) <= 4, rect
            assert card.locator("button[aria-label^='View details:']").bounding_box()["height"] >= 44
            assert page.locator("#universalDialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1"), width
        page.set_viewport_size({"width":390,"height":844})
        card.locator("button[aria-label^='View details:']").click()
        expect(page.locator("#referenceDetailDialog h2")).to_have_text("Component Command Center")
        expect(page.locator("#referenceDetailBody .product-image-preview")).to_be_visible()
        # Command actions stay reachable without shrinking the image.
        actions=page.locator("#referenceDetailBody .component-command-actions")
        expect(actions.get_by_role("button",name="References",exact=True)).to_be_visible()
        expect(actions.get_by_role("button",name="Compare listed specifications",exact=True)).to_be_visible()
        expect(actions.get_by_role("button",name="Add note",exact=True)).to_be_visible()
        assert page.evaluate("""()=>{const refs=builtinReferences();return ['catalog:Omron:E2E-X2F1 2M','catalog:Omron:E2E-X2E1-M1','motor:SEW:DRN80M4','bearing:95'].every(id=>{const r=refs.find(x=>x.id===id);return !!r&&!!productVisualInfo(r)})&&!productVisualInfo({id:'bearing:950'})}""")

        page.locator('#referenceDetailDialog [data-close-modal]').click()
        # Appearance screening is local and must not infer a matching component.
        page.locator("#lookupToolsOpen").click()
        page.locator("#visualFeatureFilter").fill("xyznonexistentfeature")
        page.get_by_role("button",name="Show results",exact=True).click()
        expect(page.locator("#universalResults")).to_contain_text("No component references match")
        page.locator("#lookupToolsOpen").click()
        page.locator("#lookupResetFilters").click()
        page.get_by_role("button",name="Show results",exact=True).click()
        expect(card).to_be_visible()
        # Known image sources can be browsed without a readable part marking.
        page.locator("#universalQuery").fill("")
        page.locator("#lookupToolsOpen").click()
        page.locator("#visualPhotoFilter").check()
        expect(page.locator("#visualFilterStatus")).to_contain_text("Includes linked local photos")
        page.get_by_role("button",name="Show results",exact=True).click()
        expect(card).to_be_visible()
        assert page.locator("#universalResults .visual-reference-card .product-image-preview").count() > 0
        page.locator("#lookupToolsOpen").click()
        page.locator("#lookupResetFilters").click()
        page.get_by_role("button",name="Show results",exact=True).click()
        page.locator("#universalQuery").fill("Omron E2E-X2F1 2M")
        page.locator("#universalSuggestedDecode").click()
        result = page.locator("#componentDecodeResult")
        expect(result.locator(".badge--verified")).to_contain_text("Exact offline catalog match")
        expect(result.locator(".segment-token").first).to_be_visible()
        page.locator("#componentDecodePart").fill("E2E-X2F1 5M")
        page.locator("#componentDecodeRun").click()
        expect(result.locator(".badge--caution")).to_contain_text("Partial identification")
        expect(result.locator(".decoder-unresolved")).to_contain_text("5M")
        assert result.evaluate("(el)=>el.scrollWidth <= el.clientWidth+1")
        page.locator('#componentDecodeDialog [data-close-modal]').click()
        page.locator('#universalClose').click()
        # V5.14 shared picker: filter, choose, cancel and enforce disabled options.
        page.locator("#searchTab").click()
        page.click("#lookupToolsOpen")
        page.locator("#universalModule-picker").click()
        expect(page.locator("#optionPicker")).to_be_visible()
        page.locator("#optionPickerQuery").fill("sensor")
        expect(page.locator("#optionPickerCount")).to_have_text("1 option match")
        page.locator("#optionPickerList button").filter(has_text="Sensors").click()
        expect(page.locator("#optionPicker")).not_to_be_visible()
        expect(page.locator("#universalModule")).to_have_value("sensors")
        expect(page.locator("#universalModule-picker")).to_contain_text("Sensors")
        page.locator("#universalModule-picker").click()
        page.locator("#optionPickerQuery").fill("no matching thing")
        expect(page.locator("#optionPickerList")).to_contain_text("No matching options")
        page.locator('#optionPicker [data-close-modal]').click()
        expect(page.locator("#universalModule")).to_have_value("sensors")
        page.get_by_role("button",name="Show results",exact=True).click()
        page.locator("#universalClose").click()
        page.locator("#home-pneumatics").click()
        page.locator("#buildCylinder").click()
        page.locator("#order-bore-picker").click()
        page.locator("#optionPickerQuery").fill("20")
        page.locator("#optionPickerList button").filter(has_text="20 mm").click()
        expect(page.locator("#order-bore")).to_have_value("20")
        page.locator("#order-stroke-picker").click()
        expect(page.locator("#optionPickerList button").filter(has_text="75 mm")).to_be_disabled()
        page.locator("#optionPickerQuery").fill("30 mm")
        page.locator("#optionPickerList button").filter(has_text="30 mm").click()
        expect(page.locator("#order-stroke")).to_have_value("30")
        page.locator("#orderFamily-picker").click()
        page.locator("#optionPickerQuery").fill("Festo")
        page.locator("#optionPickerList button").filter(has_text="Festo").click()
        expect(page.locator("#part-shape-picker")).to_be_visible()
        page.locator("#part-shape-picker").click()
        page.locator("#optionPickerList button").filter(has_text="Elbow").click()
        expect(page.locator("#part-shape")).to_have_value("Elbow")
        expect(page.locator("#orderNumber")).to_contain_text("QSL-")
        page.locator("#part-designation-picker").click()
        assert page.locator("#optionPicker").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
        assert page.locator("#optionPickerList button").first.bounding_box()["height"]>=44
        page.locator('#optionPicker [data-close-modal]').click()
        page.locator('#orderDialog [data-close-modal]').click()
        page.locator('#homeGroup-pneumatics [data-close-modal]').click()
        # V5.15 universal comparison: real searchable selection, same-module scope,
        # imported provenance, missing and mismatched basis, focus filter and full share.
        page.locator("#searchTab").click()
        page.click("#lookupToolsOpen")
        page.locator("#universalCompareOpen").click()
        expect(page.locator("#industrialCompareShare")).to_be_disabled()
        page.locator("#industrialCompareBase-picker").click()
        page.locator("#optionPickerQuery").fill("DRN80M4")
        page.locator("#optionPickerList button").filter(has_text="DRN80M4").click()
        expect(page.locator("#industrialCompareReference")).to_contain_text("DRN80M4")
        page.locator("#industrialCompareCandidate-picker").click()
        page.locator("#optionPickerQuery").fill("Omron")
        expect(page.locator("#optionPickerList")).to_contain_text("No matching options")
        page.locator("#optionPickerQuery").fill("DRN90S4")
        page.locator("#optionPickerList button").filter(has_text="DRN90S4").click()
        cmp = page.locator("#industrialCompareResult")
        expect(cmp).to_contain_text("Different / review")
        expect(cmp).to_contain_text("Unknown / review")
        expect(cmp).to_contain_text("Equal listed value")
        page.locator("#industrialCompareReview").check()
        expect(cmp.locator(".comparison-spec").get_by_text("Equal listed value",exact=True)).to_have_count(0)
        page.locator("#industrialCompareShare").click()
        expect(page.locator("#sharePreview")).to_have_value(__import__("re").compile("Equal listed value"))
        expect(page.locator("#sharePreview")).to_have_value(__import__("re").compile("Reference: SEW DRN"))
        page.locator("#shareClose").click()
        page.locator('#industrialCompare [data-close-modal]').click()
        # Inject normalized, unverified import fixture into the temporary profile.
        # The importer itself is independently exercised by catalog_import.py.
        page.evaluate("""() => {
          workspace.references.push(normalizeImported({module:'motors',kind:'component',title:'Fixture QA comparison',
            manufacturer:'Fixture',designation:'QA-COMPARE',summary:'QA only',
            specs:[{key:'power',label:'Rated output',value:750,unit:'W'},
                   {key:'voltage',label:'Rated voltage',value:'Unknown',unit:'V'},
                   {key:'speed',label:'Different duty speed',value:1751,unit:'rpm'}],
            sources:[{title:'Fixture source',url:'https://example.org/fixture'}]}));
        }""")
        page.locator("#universalQuery").fill("DRN80M4")
        page.locator("#universalResults button[aria-label^='View details:']").first.click()
        page.get_by_role("button",name="Compare listed specifications").click()
        page.locator("#industrialCompareCandidate-picker").click()
        page.locator("#optionPickerQuery").fill("QA comparison")
        expect(page.locator("#optionPickerList")).to_contain_text("imported / unverified")
        page.locator("#optionPickerList button").filter(has_text="QA comparison").click()
        expect(cmp).to_contain_text("user-imported / unverified")
        expect(cmp.locator('[data-field="power"]')).to_contain_text("Unit or field basis differs / review")
        expect(cmp.locator('[data-field="voltage"]')).to_contain_text("Unknown / review")
        expect(cmp.locator('[data-field="speed"]')).to_contain_text("Unit or field basis differs / review")
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            assert page.locator("#industrialCompare").evaluate("el=>el.scrollWidth<=el.clientWidth+1"),width
        page.set_viewport_size({"width":390,"height":844})
        # Saved reports preserve full evidence, including the filtered-out rows.
        page.locator("#industrialCompareReview").check()
        page.locator("#industrialCompareSave").click()
        page.locator('#componentReportSaveDialog [data-close-modal]').click()
        assert page.evaluate("workspace.componentReports.length") == 0
        page.locator("#industrialCompareSave").click()
        page.locator("#componentReportName").fill("QA motor comparison")
        page.locator("#componentReportNotes").fill("Verify nameplate and duty before use.")
        page.locator("#componentReportCommit").click()
        expect(page.locator("#industrialCompareSaveStatus")).to_contain_text("Report saved on this device")
        assert page.evaluate("workspace.componentReports.length") == 1
        page.locator('#industrialCompare [data-close-modal]').click()
        page.locator('#referenceDetailDialog [data-close-modal]').click()
        page.locator("#universalClose").click()
        # Simulate deletion of the now-unneeded imported fixture, then verify persisted
        # evidence survives reload without claiming the local source is still live.
        page.evaluate("workspace.references=[];saveWorkspace()")
        page.reload()
        page.locator("#home-workspace").click()
        expect(page.locator("#componentReportsCount")).to_contain_text("1 / 30")
        page.locator("#componentReportsOpen").click()
        page.locator("#componentReportsQuery").fill("not found")
        expect(page.locator("#componentReportsList")).to_contain_text("No matching reports")
        page.locator("#componentReportsQuery").fill("duty")
        page.get_by_role("button",name="Open report: QA motor comparison").click()
        expect(page.locator("#componentReportHeader")).to_contain_text("Verify nameplate and duty before use.")
        evidence = page.locator("#componentReportEvidence")
        expect(evidence).to_contain_text("user-imported / unverified")
        expect(evidence.locator('[data-field="power"]')).to_contain_text("750 W")
        expect(evidence.locator('[data-field="power"]')).to_contain_text("Unit or field basis differs / review")
        expect(evidence.get_by_role("link",name="Fixture source")).to_have_attribute("href","https://example.org/fixture")
        # Backup validates both snapshots, rejects non-HTTPS sources and duplicate IDs,
        # and accepts older backups without the optional report list.
        report_backup = page.evaluate("backupPayload()")
        assert len(report_backup["workspace"]["componentReports"]) == 1
        assert len(report_backup["workspace"]["references"]) == 0
        legacy = json.loads(json.dumps(report_backup))
        del legacy["workspace"]["componentReports"]
        assert page.evaluate("b=>validateBackup(b).componentReports.length",legacy)==0
        bad = json.loads(json.dumps(report_backup))
        bad["workspace"]["componentReports"][0]["candidate"]["sources"][0]["url"]="javascript:alert(1)"
        assert page.evaluate("b=>{try{validateBackup(b);return false}catch{return true}}",bad)
        bad = json.loads(json.dumps(report_backup))
        bad["workspace"]["componentReports"].append(bad["workspace"]["componentReports"][0])
        assert page.evaluate("b=>{try{validateBackup(b);return false}catch{return true}}",bad)
        page.locator("#componentReportReviewOnly").check()
        page.locator("#componentReportShare").click()
        expect(page.locator("#sharePreview")).to_have_value(__import__("re").compile("Verify nameplate and duty before use"))
        expect(page.locator("#sharePreview")).to_have_value(__import__("re").compile("Reference source checked"))
        page.locator("#shareClose").click()
        page.once("dialog",lambda d:d.accept())
        page.locator("#componentReportDelete").click()
        expect(page.locator("#componentReportsSummary")).to_contain_text("0 of 0")
        page.locator('#componentReportsDialog [data-close-modal]').click()
        page.locator("#backupOpen").click()
        page.locator("#backupFile").set_input_files({"name":"report-backup.json","mimeType":"application/json","buffer":json.dumps(report_backup).encode()})
        expect(page.locator("#backupReview")).to_contain_text("Saved component reports: 0 → 1")
        page.locator("#backupConfirm").check()
        page.locator("#backupApply").click()
        expect(page.locator("#backupStatus")).to_contain_text("Reviewed backup restored")
        page.locator("#backupClose").click()
        expect(page.locator("#componentReportsCount")).to_contain_text("1 / 30")
        page.locator('#homeGroup-workspace [data-close-modal]').click()
        page.locator("#home-workspace").click()
        expect(page.locator("#workspaceStorageMeter")).to_be_visible()
        expect(page.locator("#workspaceStorageMeter")).to_have_attribute("aria-valuenow","0")
        expect(page.locator("#workspaceImportMeterText")).to_contain_text("0 / 500 records")
        page.locator("#offlineCenterWorkspace").click()
        expect(page.locator("#offlineStorageMeter")).to_be_visible()
        expect(page.locator("#offlineStorageMeter")).to_have_attribute("aria-valuemax","75")
        expect(page.locator("#offlineImportMeter")).to_have_attribute("aria-valuemax","500")
        page.evaluate("updateQuota($('offlineStorageMeter'),60,75,'MB')")
        expect(page.locator("#offlineStorageMeter")).to_have_class("quota-meter is-warn")
        page.evaluate("updateQuota($('offlineStorageMeter'),72,75,'MB')")
        expect(page.locator("#offlineStorageMeter")).to_have_class("quota-meter is-full")
        page.evaluate("updateQuota($('offlineStorageMeter'),0,75,'MB')")
        expect(page.locator("#offlineStorageMeter")).to_have_class("quota-meter")
        assert not errors, errors
        ctx.close()
        print(f"UI polish contract passed on {engine}")
finally:
    server.shutdown()
