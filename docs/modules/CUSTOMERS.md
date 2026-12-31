# Customer directory and workspace

Development only. Use fictional information. The overview reads saved records. Visit /customers for the searchable directory and sales pipeline. On narrow screens use Menu. Individual and business records share a permanent UUID and a unique CUS- number with at least six digits. Never reassign either. The database blocks changes to both. Archiving uses the relationship field. Archived and Do Not Engage remain clearly labeled and searchable.

Choose a display name, type and relationship. Exact case-insensitive name or email matches offer a review link and require a written explanation to save a separate record. This is a duplicate warning, not a comprehensive matching algorithm. Merges require the owner’s explicit preview and confirmation. No automatic merging. The D07 exception allows verified qualifying website submissions to create Prospects. Client reassignment remains manual. See [Service](SERVICE.md) for the isolated routing rules. Do not store passwords, financial credentials or private configurations in text fields.

## Relationships

- Contacts link an independent person to one or more customers. Search and explicitly select an existing person to share them. Name, email and phone are shared. Shared edits require confirmation and create an event on every linked workspace. Role, billing flag, notes and archival state belong to the individual customer link. Archiving a link does not remove the person.
- Locations are customer-scoped with a label, street address, optional city, region, postal code, country, billing flag and notes. Multiple addresses are supported.
- Opportunities have their own manual stage and optional decimal estimate, next step, follow-up date and notes. The pipeline shows unarchived opportunities across customers in follow-up order, including records without dates. Customer status and opportunity stage filters are independent. Estimates display in USD using US English. Follow-up dates retain the selected calendar day. There is no booked revenue, automatic outreach, task, deadline or project conversion. Archived child records remain available under Show archived.
- Activity uses server time and operator identity. Each write carries the workspace version. Stale edits return 409 and require reload. The timeline retains status and stage transitions and changed field names, not copies of free text, names or addresses. Linked labels reflect current data. Separate-record explanations are retained verbatim. No edit or delete endpoint for history.

## Entry and navigation

Related forms start empty. Add contact can explicitly copy the parent email and phone into blank fields. Names, roles and notes are never copied by that action. Edits load the selected record. Blank phone numbers are optional. The entry check accepts 3–15 digits, a leading plus, spaces, parentheses, dots and hyphens. It does not verify ownership or reachability. Invalid legacy phone text has no call link. Tags are comma-separated and deduplicated without regard to case, retaining first spelling and order.

The dialog body scrolls independently. Validation focuses the first invalid field. Server rejections focus an alert, including the review link when a duplicate is detected. Browser Back restores the directory or pipeline search from navigation state. The UI sends search text in the JSON body of an authenticated, CSRF-protected POST /api/customers/search. Only the filters and page appear in navigation URLs.

## Internal API

Django session, business authorization and CSRF for writes. GET /api/customers accepts q, status, stage, page and view=pipeline. Pages hold 24 records. POST accepts a data object plus optional reason. GET or PATCH /api/customers/{uuid} reads or edits a profile. Append /contacts, /locations or /opportunities for POST, and append the child UUID for PATCH. Each edit requires the current customer version at the envelope level alongside data. The server scopes every child to its parent. Contact writes use a nested person or the link UUID from /api/people?q=, with explicit confirm_shared for shared identity changes.

The current development scope excludes attachments, live integrations, downstream modules and real financial processing. The API returns the full individual timeline. Pagination of large histories and high-volume performance qualification remain future work.

## Manual policy and retirement

Choose Merge duplicate on the workspace that should survive. Choose the duplicate by name, review the identities and transfer counts, choose a value for every conflicting profile field or shared contact link, give a reason and confirm. An empty field can take the other profile's populated value. Do Not Engage on either profile is mandatory on the result. Preview and confirmation are separate owner-only, CSRF-protected POST operations at /api/customers/{survivor}/merge. A signed 15-minute preview binds the operator, both identities and both revisions. Refresh after conflicts. The transaction serializes against customer writes. No automatic undo.

All locations and opportunities keep their IDs. The same person linked to both customers gets one working link, with the historical source link retained. Differing contact roles, flags or notes require choosing one link as a unit. The immutable-for-runtime merge ledger retains both prior profiles, shared link values, transferred IDs, choices, reason, actor and timestamp. Treat these snapshots as private customer data. The activity feed combines both histories without rewriting their original actors, timestamps or customer versions. Old UUIDs and retired numbers resolve to the final survivor across multiple merges. Retired identifiers reject writes and cannot be assigned to new records.

Archived customers are excluded by default. Search by name or number or filter by Archived. Open Restore or edit and choose a relationship manually. Entering or leaving Do Not Engage requires a reason recorded with the transition. Existing obligations, history and existing opportunity maintenance remain available. The server checks new opportunity creation and the UI highlights restricted profiles and pipeline entries in red.

Future modules must resolve retired IDs before access, register their associations with the merge plan and test preservation before release. Check customers.policy.require_new_business against fresh canonical state at each new authorization, automated outreach enqueue and send, including retries and scheduled jobs. Fail closed on an unresolved customer. Preserve legitimate existing obligations and history. Stage changes alone never authorize work. No outreach or work authorization engine runs in Stage 2.

## Websites

Use frontend/src/website.ts and backend/core/websites.py for website entry. Trim surrounding whitespace, prepend https:// only for shorthand input and keep the explicit scheme, hostname, path, query and fragment. No implicit www, DNS, HTTP requests or availability claims. Userinfo and unsafe schemes are rejected. Future network access requires separate host, redirect and egress controls.

## Foundation refinement

Merge duplicate uses the common customer picker. Select by recognizable name or associated contact and review the offered conflicts before confirming. References remain valid lookup keys. Archived contacts found in the command center open the archived section. All new customer activity passes through the shared journal in the write transaction.

## Acquisition and counts

Choose an acquisition category or leave Unrecorded. Existing source text remains in Source details. Referral categories allow optional explicit customer selection. A merge considers acquisition, details and referrer together. Directory and pipeline combine query, relationship, stage, acquisition, exact industry and individual tag. Counts ignore their own facet while retaining the others. Directory counts distinct customers, pipeline counts eligible opportunities. All includes customers without opportunities in the directory when stage is cleared. Archived relationships remain hidden by default unless explicitly selected or searched. Archived opportunities never contribute to pipeline or stage counts.

## Sales review and filters · dev.4

Use Opportunities or the Pipeline tab. New opportunity requires explicit customer selection before opening the existing customer editor. No automatic save or outreach. Overview uses New York calendar dates. The six earliest due items and next six future dates link to their customer opportunities. Archived, merged, lost and converted items are omitted. Estimates are potential USD only. Missing estimates contribute no value. Deferred actions with dates remain reviewable outside the open estimate. Do Not Engage is review only.

Source and industry counts ignore their own facet while retaining other constraints. Source options include zeroes. Industry options are derived from visible unmerged customers with case and whitespace normalized at query time. Unrecorded filters blank industry values. Original spelling remains stored. Industry and tag search terms stay in request bodies.

Projects is a contextual tab. Eligible opportunities offer Create project. The project editor requires confirmation of the origin and does not change the opportunity, customer or authorization. Merge previews include project counts and bind project versions.

## Customer Intelligence

The relationship stores ordered duty keys from the ContactData catalog and uses the original billing flag for billing. Primary, owner, office, billing, agreements, purchasing, coordinator, approval, media, content, marketing, IT, web, access and other are routing descriptions. None confers authority or grants access. Only exact descriptions listed in migration 0007 seed roles. Preserve original titles and separate shared person edits from per-customer affiliation, provider and location changes.

The customer intelligence endpoint scopes summary, commitments, work history, places and environment to a current customer under BusinessAccess. Financial reads require the protected Administrator. The business date determines urgency. Record age starts at creation. Service frequency covers the last 365 days. Gmail record time indicates local observation. The work index pages by recorded time, type and UUID. A location filter requires an explicit association. Current work state and completion time have separate labels.

### Timeline and guidance in 1.5.1

The workspace requests a compact profile and independently reads the timeline and knowledge panels. Older clients can still request the original customer activity array. Timeline windows are sorted by time, source kind and UUID. Each query restricts customer and relationship scope before taking its window. A signed cursor binds the business zone, filters, customer, actor and financial access. Current mail links expose linkage metadata only. Installation links use the project event, guidance uses the customer audit event and shared terms appear once per revision. Provider observations are read from eligible local evidence and can disappear after revalidation or a link change. They do not constitute payment or signing dates. Review source records for detail.

Guidance uses a stable note ID and increasing immutable revisions. Pinning and unpinning each create a revision without changing the text. The customer lock and version protect creation and merges, while updates also require the latest revision. Activity contains the immutable revision ID and operation, never the guidance text. A selected person is an explicit identity. Responsibility links resolve currently active customer relationships. Historical guidance on a retired customer remains readable with attribution but is excluded from current pins. Review it before adding new guidance for the surviving customer.
