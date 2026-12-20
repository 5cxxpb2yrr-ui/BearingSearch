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
        expect(page.locator("#configuratorCount")).to_have_text("37 tools · 21 manufacturers")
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
        # V5.33.1 — TPC direct order-code lookup offline, not reverse SMC conversion.
        assert page.evaluate("tpcAq2LargeCatalog().length===80 && new Set(tpcAq2LargeCatalog().map(r=>r.id)).size===80")
        page.fill("#homeQuery","AQ2B140-50DC")
        page.locator("#homeForm").evaluate("(form)=>form.requestSubmit()")
        result=page.locator("#universalResults").get_by_role("button",name="View details: TPC AQ2B140-50DC",exact=True)
        expect(result).to_be_visible()
        result.click()
        detail=page.locator("#referenceDetailBody")
        for value in ("140 mm","50 mm","Rubber cushion","Rc 3/8","M22 × 2.5 female","149 mm","Catalog-derived"):
            expect(detail).to_contain_text(value)
        expect(detail).to_contain_text("not an individually listed SKU")
        detail.get_by_role("button",name="Universal compatibility",exact=True).click()
        expect(page.locator("#ucField-bore")).to_have_value("140")
        expect(page.locator("#ucField-stroke")).to_have_value("50")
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
        assert not errors, errors
        print(f"PASS {engine}: offline OEM registry, filters, mobile layout, local builders, SEW round-trip, no inferred nameplate, sample filter, sharing, unresolved code preservation and SMC/TPC offline compatibility")
        ctx.close()
finally:
    server.shutdown()
