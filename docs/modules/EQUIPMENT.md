# Equipment and configuration history

Stage 4 · 0.4.0-dev.1 · development only. Use fictional records and synthetic vendor files. No integrations, device connections, automatic restores or public QR redirects.

## Operator workflow

Open Equipment or a customer's Equipment tab. Search by customer, name, model, location, manufacturer, serial, canonical MAC or EQ reference. Use Compact for dense results. The default list excludes retired equipment and archived customers. Include retired & archived to review them. UUIDs are permanent and sequence gaps are expected. Future projects, tickets and work orders should reference the equipment UUID with protected foreign keys and independent historical links.

Choose the owner explicitly and pick a service location from that customer. Changes of customer or location require a reason. A customer transfer additionally requires confirmation and keeps all configuration, photo, QR and document history on the original equipment. It does not add old files to the new customer's Files collection. Customer merges move equipment and direct customer labels with the survivor, preserving the original configuration provenance. Retirement is read-only with no deletion or automatic label reuse. Retiring or reassigning a QR label is a separate decision. Archived and Do Not Engage customers retain history and protected reads. No new business or asset mutations there. No work is authorized by these records.

Upload non-sensitive photos and documents in Customer Files. Choose Link file and select a current revision by name. Equipment retains that revision even if the file later changes. The newest linked image is the cover. Archiving a document retains its history. Trash is blocked for pinned revisions. Add service notes for diagnostics, repairs, parts and upgrades. No timekeeping or purchasing. Avoid secrets and configuration contents in ordinary fields.

One current manufacturer and one current workmanship record per asset. Supply provider, terms, document, dates and optionally the number of days of warning. A missing end date means unknown duration. A future start is upcoming. End dates are inclusive in America/New_York, with zero days remaining on the last day. Expiring applies within 30 days by default. Override per record, including zero for the expiration date only. No default coverage length, renewal or notifications. Indexed expiration dates, warning days and the period function are inputs for later reminder jobs.

## Labels

Use camera over HTTPS, import a PNG, WebP or JPEG image locally, or enter an exact text value. jsQR 1.4.0 (Apache-2.0) decodes in the browser. Check code identifies the current owner and history. Review the purpose and assignment before confirming. A distinct target and a reason are required for live reassignment. Retired codes keep their last target and require a reason for reuse. Case and spacing are significant. Use non-secret text identifiers up to 512 characters. No automatic navigation, generation, printing, arbitrary target types or raw payloads in URLs or history. Only internal equipment and customer links are resolvable in this build.

## Configuration vault

Manual binary uploads up to 8 MiB. A recent password check grants the active business session access to a single equipment record for three minutes. Closing the vault explicitly revokes the grant. Five failed attempts in ten minutes block further attempts within the window. Verify compatibility before using a downloaded original with vendor tooling. Downloads are decrypted copies under operator control.

The vault stores immutable AES-256-GCM ciphertext in PostgreSQL outside the Files model. Each revision uses a fresh random 96-bit nonce and authenticated context covering its UUID, equipment, original customer, location, revision and actor. The encrypted envelope includes the original filename, notes, compatibility, SHA-256 and bytes. The highest revision is current. Authentication and hash checks precede use. Comparison returns equality and size delta, plus counts of added and removed lines for small UTF-8 inputs up to 256 KiB without NULs. Counts ignore order and line endings. No plaintext diff, content indexing, previews, ZIP export or logging. History verification reads all versions and needs scale testing. Audits cover access, rejected unlocks, configuration history, comparisons, uploads and downloads without payloads.

Keep the root-only 32-byte /etc/jasper-one/vault.key with protected recovery material. systemd loads a read-only runtime credential. The installer refuses to silently recreate a missing key after vault schema initialization. Preserve an independent encrypted post-install backup of the key and database before relying on this vault. A pre-Stage 4 backup cannot recover new revisions. No automatic key rotation, key escrow or production recovery guarantee. Verify restoration on an isolated machine before production. Runtime database grants protect events, backup revisions and attachment history. A privileged host operator remains trusted.

## Interfaces and acceptance

POST /api/equipment with an action for list, detail, options, create, edit, attach, warranty, note, retire, lookup, assign or retireCode. POST /api/equipment/vault for unlock, history, upload, compare, download or lock. Both require active staff superuser, session and CSRF. Changes serialize with customer merges and use equipment or label versions. API access never accepts client-supplied storage paths.

Check real iPhone and iPad permissions, camera focus, landscape layout, keyboard, local file picker, downloads, light and dark themes, and external HTTPS. Stage 3 physical-device acceptance is still open. EQ-000001 style numbering and the 30-day warning are approved. Retain all revisions. Additional lifecycle terms and future notification scheduling require separate decisions.

## Equipment acceptance revisions

Placement is a description within a service location. Changing placement requires a reason and appends relocation history. General equipment retains notes and any original specifications. Desktop, laptop and server types expose repeatable processors, memory, storage, graphics, motherboard and operating system entries. Fields are optional, with positive whole counts, GB and MT/s. Use explicit selection for suggestions or enter a new value. Switching to general keeps the stored inventory. Changes are version checked and recorded in equipment history. The common audit binds placement and inventory changes with keyed hashes. No vendor lookup or inference.

## Equipment editor · dev.4

Warranty controls filter distinct equipment within the current registry or customer and search. One asset may match both windows for different warranties. A missing expiration or future start does not count. Warning windows include today and their last day.

The versioned equipment JSON accepts additive moduleGB, moduleTB and storage capacityTB keys. Keep legacy memory capacityGB with its original meaning unspecified. Do not sum it. Memory totals require an explicit per-module amount and quantity on every row. Unit selection labels the typed amount without converting it. History, vault policy and general-equipment retention are unchanged. No destructive data migration or schema change is needed.

## JO-29 and Stage 5
Storage amounts support positive whole or decimal GB and TB with up to six decimal places. Preserve the unit on each drive. Sum integer micro-GB, with 1 TB equal to 1,000 GB. Round only the final display to at most two decimal places. The sample 1 TB + 500 GB + 4 TB + 256 GB equals 5.756 TB and displays 5.76 TB. Missing drive amounts flag a partial total. Raw capacity precedes formatting or RAID. Memory units remain separate.

Projects reference existing assets and capture placement at association. A new registration saves independently, then links it. If the link conflicts, reload and select the saved asset. Never register a second copy for a later project. To link a configuration, open the infrastructure project's Equipment section, enter the protected vault and explicitly select the revision. Existing reauthentication, integrity checks, compatibility details, encryption and download logging apply.
