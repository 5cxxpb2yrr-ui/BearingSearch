"""Offline manufacturer designation decoding, reference identity and builder round-trip."""
import os
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(("127.0.0.1",0), partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
try:
    with sync_playwright() as p, TemporaryDirectory() as profile:
        engine=os.getenv("DOCUMENT_TEST_BROWSER","chromium")
        ctx=getattr(p,engine).launch_persistent_context(profile,viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        errors=[]
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.goto(url)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        ctx.set_offline(True)
        page.reload()
        expect(page.locator("#homeQuery")).to_be_visible()
        page.fill("#homeQuery","Omron E2E-X2F1 2M")
        page.locator("#homeQuery").press("Enter")
        expect(page.locator("#universalSuggestedDecode")).to_contain_text("Omron E2E")
        page.click("#universalSuggestedDecode")
        result=page.locator("#componentDecodeResult")
        expect(result).to_contain_text("Exact offline catalog match")
        expect(result).to_contain_text("PNP")
        expect(result).to_contain_text("Normally open")
        expect(result).to_contain_text("2 m cable")
        result.get_by_role("button",name="References",exact=True).click()
        expect(page.locator("#componentSourceBody")).to_contain_text("Omron E2E-X2F1 2M")
        page.locator('#componentSources [data-close-modal]').click()
        result.get_by_role("button",name="Open in part builder").click()
        expect(page.locator("#orderNumber")).to_have_text("E2E-X2F1 2M")
        page.locator('#orderDialog [data-close-modal]').click()
        def decode(key,marking,status,*texts):
            page.select_option("#componentDecodeMake",key)
            page.fill("#componentDecodePart",marking)
            expect(result).to_be_empty()
            page.click("#componentDecodeRun")
            expect(result).to_contain_text(status)
            for value in texts: expect(result).to_contain_text(value)
        decode("omron","E2E-X2F1 5M","Partial identification","5M")
        expect(result.get_by_role("button",name="Open in part builder")).to_have_count(0)
        decode("festo","Festo 153049","Exact offline catalog match","Elbow","R1/4","8 mm","153049")
        result.get_by_role("button",name="Open in part builder").click()
        expect(page.locator("#orderNumber")).to_have_text("QSL-1/4-8")
        page.locator('#orderDialog [data-close-modal]').click()
        decode("festo","QSL-1/4-8-ZZ","Partial identification","Unresolved: -ZZ","Related base catalog record")
        expect(result.get_by_role("button",name="Open in part builder")).to_have_count(0)
        decode("smc","CDQ2B20-30DCMZ","Supported builder configuration","Built-in magnet","30 mm","Male")
        result.get_by_role("button",name="Open in part builder").click()
        expect(page.locator("#orderNumber")).to_have_text("CDQ2B20-30DCMZ")
        page.locator('#orderDialog [data-close-modal]').click()
        decode("smc","CQ2B20TN-75D","Partial identification","Unsupported port thread / stroke")
        expect(result.get_by_role("button",name="Open in part builder")).to_have_count(0)
        decode("smc","CDQ2B20-30DCMZ-M9B","Partial identification","-M9B")
        decode("sewMotor","SEW DRN100L4/TF","Recognized model pattern","Temperature sensor","Related base catalog record")
        expect(result.get_by_role("button",name="Open in part builder")).to_have_count(0)
        decode("sewMotor","DRN100L4/BE03/ZZZ","Partial identification","/BE03/ZZZ")
        decode("mitsubishi","FR-E840-0120-4-60","Partial identification","400 V class","0120","-4-60")
        decode("mitsubishi","FR-E820S-0.4K","Recognized model pattern","single-phase input","0.4K")
        decode("omron","NOT-A-SENSOR","Unsupported marking","NOT-A-SENSOR")
        page.locator('#componentDecodeDialog [data-close-modal]').click()
        page.fill("#universalQuery","153049")
        expect(page.locator("#universalSuggestedDecode")).to_be_hidden()
        page.click("#universalDecodeOpen")
        page.get_by_role("button",name="Festo QS / QSL fitting").click()
        expect(result).to_contain_text("Exact offline catalog match")
        # V5.13: selected OEM-listed models, aliases, restricted selectors and review.
        assert page.evaluate("industrialParts.length")==20
        assert page.evaluate("new Set(industrialParts.map(r=>r.id)).size")==20
        assert page.evaluate("new Set(industrialParts.map(r=>r.manufacturer)).size")==7
        decode("ifm","IFM IFS204","Exact offline catalog match","PNP","4 mm")
        decode("ifm","IFB3004BBPKG/US-104","Exact offline catalog match","M12")
        decode("balluff","BES00EA","Exact offline catalog match","Normally closed","2 mm")
        result.get_by_role("button",name="Open in part builder").click()
        expect(page.locator("#orderNumber")).to_have_text("BES M12ME-POC20B-S04G-003")
        page.locator('#orderDialog [data-close-modal]').click()
        decode("keyence","EV 112M","Exact offline catalog match","2.5 mm","DC two-wire")
        decode("banner","QS18VP6DQ","Exact offline catalog match","450 mm","M8")
        decode("schneider","ATV320U15N4B","Exact offline catalog match","1.5 kW","4.1 A")
        decode("rockwell","Allen-Bradley 25B-D6P0N114","Exact offline catalog match","6 A","Filter")
        result.get_by_role("button",name="Open in part builder").click()
        expect(page.locator("#orderNumber")).to_have_text("25B-D6P0N114")
        page.locator('#orderDialog [data-close-modal]').click()
        decode("siemens","6SL32101KE158AF2","Exact offline catalog match","PROFINET","Low overload")
        result.get_by_role("button",name="Compare listed specifications").click()
        expect(page.locator("#industrialCompareReference")).to_contain_text("6SL3210-1KE15-8AF2")
        expect(page.locator("#industrialCompareResult")).to_contain_text("Unknown / review")
        expect(page.locator("#industrialCompareResult")).to_contain_text("Different / review")
        page.locator('#industrialCompare [data-close-modal]').click()
        decode("siemens","6SL3210-1KE15-8AF2-ZZZ","Partial identification","verify full designation")
        expect(result.get_by_role("button",name="Open in part builder")).to_have_count(0)
        page.locator('#componentDecodeDialog [data-close-modal]').click()
        # Returning from the manual decoder leaves its chooser open. Close it
        # before interacting with the underlying universal search on Chromium.
        page.locator('#universalDecodeDialog [data-close-modal]').click()
        expect(page.locator("#universalDecodeDialog")).not_to_be_visible()
        page.fill("#universalQuery","BES00EA")
        expect(page.locator("#universalSuggestedDecode")).to_contain_text("Balluff")
        assert page.evaluate("searchRank(industrialParts.find(r=>r.manufacturer==='Balluff'),'BES00EA')")==100
        assert not errors,errors
        print(f"{engine}: offline manufacturer decoder regression passed")
        ctx.close()
finally:
    server.shutdown()
