# BearingSearch

Mobile-first, standalone industrial bearing search and dimensional cross-reference tool. Initial version: Universal Bearing Selector V4.

## Run
Open `index.html` in a browser. No build, server, or external runtime dependencies are required.

## GitHub Pages
Publish from the `main` branch, `/ (root)`, in Settings → Pages. Keep `index.html` as the current published version; Git history retains earlier iterations.

## Development
Use feature branches and pull requests for subsequent changes. Review changes before merging into `main`. Only authorized collaborators may write to the upstream repository. Do not grant write access to public visitors. Public users may fork the repository and propose changes.

## Engineering data
Dimensionally similar bearings are candidates, not guaranteed substitutes. Verify manufacturer ratings, suffixes, fit, clearance, lubrication, and operating conditions before selecting a replacement.

## Offline component documents (V5.6.0)

Open a component's References, then Offline attachments. Add PDF, HTML, JPG, PNG or WebP documents (25 MB each; new additions are limited to 75 MB total). Existing single attachments migrate automatically in IndexedDB. Rename or categorize a document, replace its bytes, or link an existing document from another component without copying the file. Removing a shared document unlinks only the current component; removing its final link deletes its bytes. Workspace → Backup & recovery also lists all stored documents, permits a reviewed delete across all links, and exports schema-2 JSON including document bytes and links. Legacy schema-1 workspace restores leave documents untouched. Export backups before replacing or clearing browser data.

The viewer isolates HTML and shows readable text/tables rather than executing the source. Images support zoom; PDFs use the browser's native PDF viewer (open in a new tab if inline viewing is limited). Full-screen is an expanded in-app dialog. Browser storage is local to the current origin/profile and can be evicted. The combined JSON backup is bounded to 75 MB raw document data; legacy libraries larger than this remain readable but need individual downloads before reducing the library size. WebKit regression is a browser-engine proxy, not a physical iPhone/PWA certification.

## Manufacturer catalog importer (V5.7.0)

Library → Manufacturer catalog import (Import catalog references) supports structured schema-1 JSON, CSV (comma or semicolon), TSV/spreadsheet paste, and saved HTML tables. Choose **Map table columns**, confirm the component category and map the manufacturer, part number, description and source URL. Manufacturer and HTTPS source link can also be supplied once per batch. Select retained specification columns, edit labels/units and opt in to number parsing only for plain numeric cells. Blank values are omitted; units are not converted. HTML is parsed in an inert template; scripts, embedded content, and remote resources are not loaded. Merged/nested tables must be flattened before import. PDF text extraction is available as of V5.17.0 (see below). OCR and XLSX parsing are not included (export spreadsheets as CSV or paste cells).

Validate and review before accepting. Duplicate or invalid table rows are excluded only after acknowledging the exclusions; valid rows may be deselected. Strict JSON still rejects duplicate/invalid batches. Built-in catalog entries are protected. All imported records remain unverified, searchable offline and outside certified engineering and part-builder data. Catalog export produces portable JSON (records only); the existing workspace backup also includes attachments and bookmarks. Limits: 500 imported records per workspace, 500 rows per batch, 64 input columns, 40 specifications per record, 5 MiB input and 4 MiB serialized workspace budget.

## Manufacturer designation decoders (V5.8.0)

Search a marking from Home or Universal search and choose the suggested decoder, or select a known manufacturer manually. The offline decoders recognize supported SMC CQ2 compact cylinder configurations, legacy Omron E2E DC three-wire catalog models, Festo QS/QSL fitting models and article numbers, SEW DRN motor designation patterns, and Mitsubishi FR-E800 drive designation patterns. Existing SKF/NTN/SNR bearing and SEW/Sumitomo gearbox tools remain available.

Exact catalog results preserve the existing component identity, references and offline attachments. Supported CQ2 cylinder configurations round-trip into the part builder; unsupported combinations and switch/option suffixes are explicitly unresolved. Festo model/article matching is limited to the locally listed fittings. The DRN and FR-E800 decoders identify documented code segments rather than infer electrical ratings, compatibility, brake options, or safety configurations. A related base motor/fitting record, when present, is not a confirmed equipment match. Manufacturer guides can be opened online or attached for offline use. Decoder rules are intentionally bounded to documented families; unrecognized codes remain visible. No automatic internet lookup is needed to decode a marking.

## Offline reference center (V5.9.0)

Library → Offline reference center (also accessible from Workspace) searches saved files, their reference links, categories and source provenance. View or download original documents offline; edit document details, unlink individual references, or delete a file everywhere after confirmation. Sources groups built-in and imported references citing the same HTTPS URL (PDF page fragments do not create duplicate copies). Filter missing, incomplete, or fully linked sources. Review the listed references, select up to eight sources and confirm a batch to save or reuse one copy per source and link it to the listed references. Reusing a saved copy works offline. Cancel a batch without losing completed items.

Downloads are initiated only after confirmation, use credential-free direct requests, and are streamed with a 25 MB per-file limit, 75 MB library budget and 30-second timeout. PDF and static HTML downloads are supported; manufacturers may block cross-origin requests or serve dynamic/login pages. Open the original, save it yourself and use **Attach downloaded copy** as the fallback. User-attributed copies and direct downloads are labeled distinctly, and HTML viewing retains readable text rather than live scripts or external content. The source grouping shows records citing the same source; it does not establish exact model applicability. The same document stays stored once, with explicit links (maximum 500). Source metadata is optional in schema-2 workspace backups; existing files and backups are retained. Generic file replacement clears source attribution because the new bytes have not been verified against the source.

## Industrial UI polish (V5.10.0)

The dark slate token system is self-contained and uses system fonts. Existing navigation, engineering warnings, catalog logic and backup schemas remain in place. Home groups Library and Workspace; component decoders show captured designation segments when available, and quota meters reflect local file bytes and imported record counts. No new runtime dependencies.

## Offline document discovery (V5.11.0)

Universal Search → Search saved files carries the current query into the Offline Reference Center. Metadata matching remains available for every file. Use Search saved HTML text to explicitly scan readable HTML in the selected category: literal case-insensitive phrase matches appear alongside metadata results, with highlighted excerpts. Open a content match to find the first 50 matched excerpts in the document, or use Find text in saved HTML in any HTML viewer. Excerpt navigation is separate from native PDF page navigation. PDF and image files are searched by metadata only; use the browser PDF viewer’s Find feature if supported. Searches are local, temporary and read-only, using the same inert HTML sanitization as the viewer. The scan is limited to 2 MiB raw HTML and 250,000 readable characters per file and 32 MiB raw bytes per library search; partial, unreadable and skipped files are reported. No OCR, PDF text extraction, network lookup, or backup-schema changes.


## Technical library (V5.12.0)

Saved documents support format, manufacturer and category filters, revision/edition labels, explicit multi-component linking, and an on-demand SHA-256 identical-file review. Duplicate review never deletes or merges records automatically. Revision labels are optional in schema-2 backups; older backups remain valid. Replacing a file clears its revision label. PDF text remains available through the browser's native viewer where supported; cross-library content search is limited to safely readable HTML. All saved files remain local, and no runtime libraries have been added.


## Industrial identification (V5.13.0)

Twenty additional selected OEM catalog records cover ifm IFC/IFS, Balluff BES, Keyence EV, Banner QS18, Schneider ATV320, Allen-Bradley PowerFlex 525 and Siemens SINAMICS G120C. Original manufacturer product/specification URLs and available article aliases accompany records. Search and identification normalize whitespace and dashes; unlisted markings are partial, not decoded ratings. The new catalog selectors expose only listed models, not generated combinations. Compare listed specifications side by side, including explicit differences and unknowns; never treat equal fields as an approved replacement. Duty bases, electrical/mechanical interface, wiring, compliance and installation must be verified with the OEM. Existing data, attachments, backups and single-file/offline runtime are retained.


## Searchable selection modals (V5.14.0)

Every single-value dropdown is presented through the same offline searchable option dialog, including runtime-generated catalog builders, import mapping, document metadata and reference selectors. The existing select remains the source of option values and constraints, with a focusable accessible trigger replacing the visible native dropdown. Choosing an enabled option updates it immediately; Back or Escape preserves the previous value. Hidden multi-selection architecture controls retain their dedicated existing UI. Disabled combinations remain disabled. No new storage, data schema, network services or runtime dependencies.


## Universal component comparison (V5.15.0)

Universal Search → Compare components opens the same searchable comparison picker used from component details (including bearings, mounted bearings, motor records, pneumatics, sensors, drives and user-imported components). Choose a reference and another component in the same module. Documents and family-only guides are not selectable. The comparison aligns explicit field keys and preserves both labels, units, provenance and source references; missing/blank/unknown data and mismatched field labels or units require review. No unit conversion, inferred rating, suitability ranking or compatibility verdict is provided. Use Differences & unknowns only to focus review and Share full comparison to export every listed field and both sources, including unverified imports. Existing dedicated engineering screens and bearing cross-reference tools are unchanged; comparison is temporary and does not modify local workspace data.


## Saved component comparison reports (V5.16.0)

In Compare specifications, choose both models and then **Save report**. Name the report and optionally enter review notes. Workspace → Saved component reports (also in Saved comparisons) searches the stored report name, part, manufacturer and notes. Each report captures both components' listed typed values and units, provenance, check dates, cautions and HTTPS source links. Saved evidence is independent of later catalog edits/deletions; review statuses are derived from those captured values using the current comparison rules. The full report can be shared or downloaded even when only differences are shown. Delete requires confirmation and does not change catalog records or attachments. Reports do not copy source document bytes or establish interchangeability. Limit: 30 reports, 1 MiB for report data, within the 4 MiB serialized workspace budget. The optional report list is included in the existing reviewed workspace backup/restore; restoring an older backup without reports replaces the current report list with an empty list (the review displays the count). No network, runtime dependencies or storage migration needed. Export a backup before clearing browser data.


## Mobile installation, PDF import, Sumitomo motors and modal navigation (V5.17.0)

Home always offers Install app and Check for update. On iPhone/iPad use Safari Share → Add to Home Screen (Edit Actions if missing), enable Open as Web App if offered, and tap Add. The site cannot trigger the iOS system installation sheet. Native install prompts are used only when supplied by the browser. The app has PNG manifest icons and an Apple touch icon. Apply update appears for a waiting worker, saves the local workspace, requests activation, then reloads on controller change or confirmed activation. Failure/timeout produces an actionable status, not a silent click. Controller navigation uses its cached HTML until activation to keep offline files paired with the release. No user data or document stores are cleared.

Import references accepts PDFs up to 25 MiB. Choose up to 20 pages at a time, extract text locally (250,000 characters max), then edit the approximate tab-separated rows. Remove page headers, footers, merged columns and misaligned rows before Map table columns. A single-component draft can extract up to 40 two-column or label/value entries into editable JSON; the actual manufacturer, designation, category and HTTPS source are required. All entries still undergo the existing validation/review and remain user-imported/unverified. Unmapped lines, scanned pages, protected PDFs and difficult font encodings may require manual intervention; no OCR or guaranteed PDF table structure reconstruction. Attach original PDFs through References separately. PDF.js 5.6.205 legacy display/worker builds (Apache-2.0) are vendored in `vendor/pdfjs-5.6.205/` and precached: no CDN, server PDF processing or build step. Other tools retain their existing single-page app architecture; PDF parsing uses these separate local assets.

Motors → Sumitomo motors includes eight published HPS IE5 C-face ordering records from Sumitomo's C-Face Motors V2 (2025) flyer plus separate IE3 induction C-face input/adapter family references. Product pages and manufacturer brochures accompany each. Family guides are not exact models; the IE5 synchronous motor requires a VFD, so no induction motor calculation is offered from these records. No inferred ordering codes or interchange approvals. Browse by manufacturer, model/part, voltage and horsepower where model ratings are available.

All app dialogs retain Back on the left and have Home at the top right. Home closes nested dialogs and returns to the main screen; unsaved import/report reviews require confirmation. Active backup restores or document batches must finish before leaving. Existing Back navigation remains intact.


## SEW gearmotor designation breakdown (V5.18.0)

From Home, search a complete code such as `KF47 DRN80M4/BE1HR/ACB1/TF`. The search shows a segmented preview and a related base motor record, if listed. **Decode SEW gearmotor** opens the full interpretation, linked manufacturer sources and shareable identification. Motors → Decode SEW designation and Gearboxes → Model identification use the same offline DRN parser. The standalone DRN component decoder shares that engine. Recognized codes include selected BE brake sizes, attached or separate HR/HF release, selected HARTING-listed ACB/ACE/ASB/ASE connector variants, thermal monitoring, ventilation, backstop and selected encoder IDs. ACB1 identifies an ACB-family Han 10E double-latch connector on the terminal box; the digit is retained, not converted to a wiring layout. SEW catalog sources and HARTING kit evidence are kept with the decoded result. Unknown/empty/repeated codes, conflicting brake/release/connector groups, and unresolved gearbox options remain explicit; recognized codes never establish a valid factory configuration. Actual ratio, motor ratings, brake voltage and torque, pinout, mounting orientation, dimensions and bearing designations require the exact nameplate or serial-number-specific documentation. No live OEM queries, invented ratings or automatic interchange approvals. Source documents can be saved separately through References.

## Manufacturer configurators & SEW gearmotor draft (V5.19.0)

From any component group or Library, open **Manufacturer configurators**; Universal search also carries the current marking into the hub without transmitting it. Filter the 24 tool entries (19 manufacturers) by brand, tool or component group. Each link is described as an online configurator, account portal, selection guide, CAD catalog or downloadable engineering software as appropriate. Links require internet; TPC is the branded CADENAS catalog, and Omron ONSeT is linked via the official resource center. No manufacturer API, automated OEM submission, external runtime, or catalog scraping. Link availability is not a promise of every region, account or device's access. Existing offline listed-model builders remain separate and can be opened from supported tool entries; no generated part builder is claimed for other manufacturers.

Motors / Gearboxes → **SEW gearmotor configurator** supports a limited, reference-based designation draft with design/size codes, a listed DRN motor, brake/release, connector, thermal, cooling and encoder options. Load the shelf example (`KF47 DRN80M4/BE1HR/ACB1/TF`) or open it directly from decoded Universal Search. Compact markings such as `KF47DRN80M4/BE1HR/ACB1/TF` are normalized for recognition, while the original marking is retained. Unsupported markings do not silently populate a draft; decode the original separately. Selected codes are **not** a factory compatibility matrix. No inferred unit ratings or automatically generated purchase order. Copy the full draft or base designation to the official DriveConfigurator; the base drops options explicitly and must not be treated as the full order. Record actual serial, ratio, speed, mounting, motor voltage and brake voltage separately; share/export the draft and recorded fields locally or attach downloaded technical documents by draft identity. No automatic persistent draft or nameplate record is created; share or export before clearing it. Existing import review handles PDF/CSV/HTML/JSON and keeps accepted data unverified.

The optional variant comparison is a limited sample of the first ten visible K47DRN80M4 rows in the SEW USA 60 Hz DriveConfigurator lookup on 2026-12-19, reached from the compact KF47DRN80M4 base search. All rows are K47 (foot design), 1 hp, IE3, 1751 rpm motor, S1 continuous duty. They are **not KF47-specific** or verified installed-unit specifications. Filter the sample by maximum output speed and minimum output torque, ratio and SEW service factor; no result indicates only that the sample has no match. Verify the full OEM catalog, gear design, ratio, permissible load, brake and accessory compatibility using the actual nameplate and order documentation.

Manufacturer tool sources (reviewed 2026-12-19) are stored with their official URLs and tool scope in the local `configuratorTools` registry, including SEW, Sumitomo, NORD, Bonfiglioli, TPC, SMC, Festo, Siemens, Omron, Keyence, Mitsubishi Electric, Rockwell/Allen-Bradley, Schneider Electric, ifm, Balluff, Banner Engineering, SKF, NTN, and Yaskawa. 

## Priority manufacturer selection tools (V5.20.0)

The configurator directory now has 36 tool entries across 20 manufacturers. The nine requested priority manufacturers have a quick dropdown: Mitsubishi Electric, Rockwell / Allen-Bradley, Schneider Electric, Balluff, Banner Engineering, Yaskawa, SKF, NTN and Timken. Filter by purpose or component category, search brand aliases, and copy captured markings. Manufacturer selection, migration, engineering, software and document resources are identified separately. OEM links require internet; some tools require registration or desktop software.

Browse locally available manufacturer references (including user-imported records, with provenance), or open a listed-model builder scoped to the selected OEM when supported. The app does not synthesize replacement approvals, scrape live manufacturer databases or claim that all OEM catalogs are available offline. Imported records remain unverified.

Added two OEM-sourced Timken 6205 variants with C3 clearance: 6205-2RS-C3 (contact seals, 8,900 rpm grease limit) and 6205-2RZ-C3 (non-contact seals, 13,000 rpm grease limit). Both have 25 × 52 × 15 mm boundary dimensions, 14 kN C1 and 7.9 kN C0. C1 is based on one million revolutions, not C90. Confirm lubrication and application conditions with the individual catalog sources.

### V5.21.0 — SMC → TPC compatibility workbench

Home → Pneumatics → SMC → TPC compatibility; also accessible from SMC/TPC manufacturer tools, pneumatic/recognized-marking Universal Search, and the SMC CQ2 part builder. Enter or paste the complete SMC marking. The local catalog rules and review report operate without internet. Manufacturer catalog links require internet.

- Standard double-acting single-rod SMC CQ2/CDQ2 cylinders, 12–100 mm bore, map to a bounded AQ2/ADQ2 ordering draft (through-hole / both-ends tapped, common standard strokes, default port thread). The TPC catalog documents XC16 as standard for 12–40 mm. Legacy markings, switch/special codes, other mount types, alternate threads and nonstandard strokes require review; unsupported options never silently disappear into an ordering draft.
- Standard female-rod through-hole drawings for 12–50 mm compare selected lengths, mounting pitch, hole diameter, rod threads and ratings. Small magnetic cylinders have different published hole patterns/pitch; a catalog draft is **not** a mounting match. No automatic approval is issued.
- Selected SMC SY body-ported DC valve markings screen related TPC DV1000/3000/4000-R families using port type, nominal voltage, valve function. No full valve SKU is generated; base/manifold, special options and unknown ports need manual review. Flow, connector, pilot, wiring and mounting must be checked against exact models.
- The application checklist records user-entered checks and notes; copying/downloading the report retains the original marking, catalog rows, review statuses and sources. It is not an approved-substitute record.
- Sources: SMC CQ2/CDQ2-Z standard series, TPC AQ2/ADQ2 catalog pp. 286–290 and TPC CAD selector; SMC SY ordering catalog and TPC DV-R 2025 ordering catalog (linked within the workbench). No OEM cross-reference matrix or installation certification was assumed.
