# Seal data provenance

## as568_raw.txt
- Standard: SAE AS568 (O-ring inside diameter, cross section and tolerances by dash number). The standard itself is paywalled; values here are factual dimensions.
- Transcribed from: Canyon Components "AS568 O-Ring Size Chart" (https://www.canyoncomponents.com/as568-sizing-chart), retrieved 2026-12-23.
- Independently spot-checked (18 sizes, ID in inches and mm) against: The O-Ring Store, oringsupplyco.com, northernhydraulics.net, canyoncomponents.com PDF-index snippets, oringhandbook.com, conquestseal.com.
- Rows: 001-050, 102-178, 201-284, 309-395, 425-475 (349 sizes).
- Deliberately excluded:
  - -400 to -424: listed by the source but outside the 4xx range (425-475) the same page states. Needs a second source.
  - -901 to -932 boss seals: separate straight-thread boss series; not yet verified.
- Known disagreement: one site lists -284 ID as 17.984 in; seven others (and this table) give 17.955 in. 17.955 is used.
- OD is never stored; it is computed (ID + 2 x CS) and is reference-only per AS568.
- Run `python data/seals/verify_as568.py` before bundling. It checks mm = inch x 25.4, monotonic IDs, non-decreasing tolerances, series completeness and the spot values.
- Dimensional match never implies interchangeability. Manufacturer verification required.

## an_ms_raw.txt  (AN6227B / AN6230B -> MS28775 -> AS568)
- AN6227B and AN6230B are legacy Army-Navy hydraulic O-ring part numbers with their OWN sequential numbers (not AS568 dash numbers). MS28775 superseded them (MS28775-006 superseded AN6227B-1); MS28775 dash numbers equal AS568 dash numbers. MS28775 is itself cancelled and continued as SAE AS28775.
- Full table transcribed from: Univair "O-Rings AN6227B/AN6230B cross reference" (https://www.univair.com/content/O-RINGS.pdf). Independently confirmed against Aircraft Spruce MS28775 page, Aviall/Boeing O-ring catalog, and the Lockheed Service News 1976 (MS28775-006 = AN6227B-1; AN6227B-19 = MS28775-214; AN6230B-6 = MS28775-228).
- Coverage: AN6227B-1..52 (to MS28775-349) and AN6230B-1..52 (MS28775-223..274). One reference lists AN6227 as 88 sizes; sizes 53..88 were not found in any catalog table and are NOT included.
- Source typos found and corrected by cross-check: Univair prints AN6227B-45 ID as 3 3/8" (correct 3 5/8", per Aircraft Spruce and the pattern) and AN6227B-3 OD as 15/16" (correct 5/16").
- Mapping rule (derived, then verified, not used to generate data): AN6227B 1-7 -> -(n+5); 8-14 -> -(n+102); 15-27 -> -(n+195); 28-52 -> -(n+297). AN6230B 1-52 -> -(n+222).
- Run `python data/seals/verify_an_ms.py`: every row is checked against the verified AS568 table (nominal ID vs actual ID, nominal OD, width series, contiguity, 33 spot checks).

## Material and service-temperature statements (NOT bundled)
Sources conflict on the compound and temperature range of AN6227B/AN6230B (MIL-P-5516 NBR, about -65 to +160 F, per one reference; MIL-P-25732, -65 to +275 F, per a retailer; a retailer Q&A wrongly calls them PTFE). The app must not state a compound for an AN number. An AS568 or MS28775 dash number is a SIZE; MS28775, MS29513 (fuel) and M83248/1 (FKM) share the same sizes in different rubbers. Verify compound against the drawing or the manufacturer's data.
