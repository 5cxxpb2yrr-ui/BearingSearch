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
