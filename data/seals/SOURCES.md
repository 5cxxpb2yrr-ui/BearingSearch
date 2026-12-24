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
