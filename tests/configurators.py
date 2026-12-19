"""Manufacturer tool hub, SEW draft and bounded related-variant filter."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright, expect
import re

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
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        ctx.set_offline(True)
        page.reload()
        expect(page.locator("#homeQuery")).to_be_visible()
        page.click("#home-library")
        page.click("#configuratorOpen-library")
        hub = page.locator("#configuratorDialog")
        expect(hub).to_be_visible()
        expect(page.locator("#configuratorCount")).to_have_text("36 tools · 20 manufacturers")
        assert page.evaluate("configuratorTools.every(t=>safeURL(t.url)) && new Set(configuratorTools.map(t=>t.id)).size===configuratorTools.length")
        for brand, key in [("TPC","tpc"), ("Siemens","siemens-tia"), ("SMC","smc"), ("Omron","omron"), ("Keyence","keyence")]:
            page.fill("#configuratorQuery",brand)
            card=page.locator(f'[data-tool="{key}"]')
            expect(card).to_be_visible()
            expect(card.locator("a")).to_have_attribute("target","_blank")
            expect(card.locator("a")).to_have_attribute("rel","noopener noreferrer")
        for brand, key in [("Mitsubishi Electric","mitsubishi-servo"),("Allen-Bradley","rockwell-lifecycle"),("Schneider Electric","schneider-xref"),("Balluff","balluff-rfid"),("Banner Engineering","banner-catalog"),("Yaskawa","yaskawa-servo"),("SKF","skf-mount"),("NTN","ntn-calc"),("Timken","timken")]:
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
        assert not page.locator("dialog[open]").count()
        assert not errors, errors
        print(f"PASS {engine}: offline OEM registry, filters, mobile layout, local builders, SEW round-trip, no inferred nameplate, sample filter, sharing and unresolved code preservation")
        ctx.close()
finally:
    server.shutdown()
