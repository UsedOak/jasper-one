# Stage 3 · Storage, Files & Forms

Accepted baseline 0.2.0-dev.3. Stage 3 is development-only. Use fictional data exclusively.

## Operator workflow

- In Files choose Upload, Upload folder, or drop files. Optional notes and expiration apply to the next batch. Name conflicts stop that file. Retry with another name or confirm a new revision from the queue. Existing folder names combine within the chosen path. Use the checkbox to manage a folder itself. Rename, categorize, move, export, archive and recycle use permanent identities. Empty active folders before archiving or recycling them.
- The browser queues two files at a time. Stay in this view during uploads. Cancel stops client processing and transport. A server commit may already have occurred. Refresh or retry with the same queue entry to check. There is no background continuation after navigation or byte-range resume. Folder picking and recursive drops depend on browser support. Empty directories are supported centrally when supplied by the browser.
- Customer Files is a flat collection of linked documents. Its uploads go under the customer number in Files. Folders never grant access. Uploading into that folder centrally does not create a customer association. Link existing or select documents in Files and choose the customer by name. Linking exposes all revisions to that context. Independent copy starts at v1 using current bytes and expiration, without links, favorites, form designation or history. Removing a link leaves the file. Assign a linked image to the customer profile or remove that assignment before archiving. Set shared documents centrally. Customer merges combine links and retain the survivor's portrait if both have one.
- Forms is a filtered PDF collection. Add a PDF directly or designate an existing PDF in Files. Favorites, category, name, archive state and revision history belong to the same document everywhere. Opening the revision picker selects an earlier version for preview, printing or download. Restoration appends a new version with the original expiration and notes. Verify the expiration before use. The print action prepares all pages as images before opening the system dialog. Download the original for searchable text, vector printing and embedded fonts. DocuSeal retains signature authority.
- Archive hides active records while preserving links. Recycle requires removing links. Both preserve every revision. Restore the parent first and resolve sibling collisions by renaming. No permanent deletion, automatic purging or retention clock. No temporary undo masquerading as history.
- Download ZIP takes selected current originals, active descendants of selected folders and a UTF-8 manifest with filenames, sizes, versions and SHA-256. Maximum 500 files and 128 MiB per package. Customer packages use only explicitly selected links and omit unrelated folder paths. Inspect originals, embedded metadata and filenames before disclosing anything. Archives are unencrypted internal working copies. They exclude application notes and prior revisions and are neither full backups nor reviewed client handovers.

## Service boundaries

Storage diagnostics require Administration. Session and CSRF checks apply to writes. File operations require BusinessAccess, including private JPEG derivatives and historical downloads. Customer-scoped reads check actual link membership, scoped writes cannot forge a link to an arbitrary ID. Global operator linking is explicit. Customer association changes participate in the customer merge lock, audit and version checks. Future modules must introduce a typed foreign-key adapter like files.records with lifecycle, permission, transfer and export checks. Do not accept arbitrary model names, scopes or filesystem paths.

UUIDs identify documents and folders. Ordered immutable revisions identify original filename, type, size, upload time, operator, checksum, notes and optional expiration. Document creation time is independent of the upload time. The client supplies a UUID retry token and content digest. The service checks bytes, rejects stale mutations, enforces case-insensitive active sibling uniqueness and serializes writes with PostgreSQL advisory locking. Initial names are UTF-8, at most 160 characters and 240 bytes. Folder depth is limited to 24. Mutations, revision downloads, exports and large preview reads append actor events without file contents, notes or paths. Routine thumbnail requests are not independent activity events. Runtime grants prevent updates and deletes on events, versions and blob records. Privileged tamper evidence and central Audit Explorer remain open.

The private object directory is outside the static root. Objects are named only by SHA-256, with a separate digest for the thumbnail. No-follow directory descriptors, exclusive temporary files, fsync and atomic rename precede database commit. Physical deduplication is shared across copies and links. Reads verify hashes. Storage reports allocated file blocks including cache, available filesystem bytes, and separate logical revision bytes by category and state, counting links only once. Figures exclude PostgreSQL, application binaries, directory overhead, backups and temporary requests.

Per-file limit 64 MiB. JPEG, PNG, GIF first frame, WebP and PDF are decoded in short-lived resource-limited Linux subprocesses with an empty environment and seccomp allowlist before parsing. Decoding is bounded to 50 MP for images and 200 PDF pages. Only the first PDF page is validated for thumbnail generation. Later pages may fail independently. Display derivatives contain raster pixels only. Plain UTF-8 TXT and CSV are download-only. Treat all originals as untrusted. No antivirus or automatic content classification. Do not upload credentials, sensitive configuration exports or real business files. No OCR, public sharing, native document editor, external live storage or signing.

The browser loads metadata for the authorized collection, renders 72 entries at a time and lazily requests thumbnails. Downloads, checksums, ZIP generation and print preparation use bounded file sizes but can still consume significant memory. Large collections beyond the test sample, concurrent load, low disk, crash recovery, actual printers and mobile hardware need qualification. Consider server pagination, streaming exports and dedicated job scheduling as usage grows.

## Provenance

The owner authorized selective MIT reuse on 2026-12-16. The sole adapted source is [collectUploadEntries.ts](https://github.com/Saifullah-dev/react-file-manager/blob/dd58d297512f4617d1adb6c72625068bb5eac336/frontend/src/utils/collectUploadEntries.ts), © 2024 Saifullah Zubair. See [MIT notice](../licenses/react-file-manager.txt). It preserves relative paths and drains directory reader batches. Upstream folder tree, breadcrumbs and upload hook rely on different state and styling conventions. Jasper One implements those controls, queue, permissions, storage and previews natively. No upstream package or backend.

Pinned wheels install Pillow 13.0.0 (MIT-CMU) and pypdfium2 5.15.2 (BSD-3-Clause / Apache-2.0 with separate PDFium and bundled library notices). Keep wheel license directories with deployments. Ubuntu provides libseccomp2 (LGPL-2.1 family) via dynamic linking. No new npm runtime package. Review decoder updates and redistribution notices on upgrades.

## Remaining gates

Stage 4 owns isolated protected configuration history and comparison. Stage 5 adds project associations and curated handovers. Stages 6–7 add service and agreement links. Stage 8 adds authorized global search, notifications, audit exploration and comprehensive internal exports. Stage 9 adds backup orchestration, storage administration and recovery exercises. O08 was fully confirmed on 2026-12-25 (see [decisions](../DECISIONS.md#o08-remaining-confirmations--2026-12-25)); O10 remains open for disclosure policy. No future stage is authorized by these notes.

## Stage 3 QA · 0.3.0-dev.3

- Choose Link to customer and search by name, legal name, contact or reference. Review the selected record before confirming. The API requires customerId (UUID). Directory searches surface archived results when queried and resolve retired references to the survivor. Do Not Engage stays marked. A link never authorizes business activity.
- The queue collapses after success. Dismiss finished removes only completed entries. Resolve conflicts by renaming, inspecting the existing document, explicitly appending the pending upload with notes, or skipping. A folder collision or out-of-scope sibling cannot be revised. A failed generation check requires fresh review. A retry of the same operation keeps its nonce.
- Protected actions identify the blocking customer, role and link to its workspace. Review the document there and use Remove link or Profile image separately. No automatic unlinking.
- Desktop folders expand independently. List headers sort, compact grids display more items and file details reveal full names. Keep the existing preview and revision dialog across devices to avoid a second action surface competing for list width. On narrow screens use folders and breadcrumbs in the main pane.
- Capacity reflects the filesystem. Managed physical blocks exclude untracked objects and include cached thumbnails. Version, lifecycle and category breakdowns describe the same logical population and should not be summed together.

## Foundation refinement

The command center opens current document and form details by UUID. Archived results retain their state. Recycled files are excluded from search. Existing file revision, link, blob and event rows keep their data and receive permanent UUIDs. File events use the shared journal. Configuration backups remain separate.

Universal discovery and local filtering use filename, category and type. Names of linked customers and the current revision provide context. Exclude private revision notes, file contents and configuration storage.

Project links pin exact revisions and protect the customer association. Use Files & gallery to open customer uploads and then choose a role and revision. Website handovers include only selected active deliverable revisions. See PROJECTS.md.

## Location tags

Link remains the owner association. LinkLocation references a location on that customer, unique per pair. Tag sets apply to all revisions. Empty means company-wide. Tag changes and merges take the existing storage lock and recheck generation or the signed preview. Overlapping scopes combine only when both are location-specific. Resolve a mixed company-wide conflict before merging. Upload binding includes requested associations. Reusing the nonce with changed tags conflicts.
