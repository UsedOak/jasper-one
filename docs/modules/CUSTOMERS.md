# Customer directory and workspace

Development only. Use fictional information. The example dashboard is independent of saved customers. Visit /customers for the searchable directory and sales pipeline. On narrow screens use Menu. Individual and business records share a permanent UUID and a unique CUS- number with at least six digits. Never reassign either. The database blocks changes to both. Archiving uses the relationship field. Archived and Do Not Engage remain clearly labeled and searchable.

Choose a display name, type and relationship. Exact case-insensitive name or email matches offer a review link and require a written explanation to save a separate record. This is a duplicate warning, not a comprehensive matching algorithm. No automatic merging or creation from external data. Do not store passwords, financial credentials or private configurations in text fields.

## Relationships

- Contacts link an independent person to one or more customers. Search and explicitly select an existing person to share them. Name, email and phone are shared. Shared edits require confirmation and create an event on every linked workspace. Role, billing flag, notes and archival state belong to the individual customer link. Archiving a link does not remove the person.
- Locations are customer-scoped with a label, street address, optional city, region, postal code, country, billing flag and notes. Multiple addresses are supported.
- Opportunities have their own manual stage and optional decimal estimate, next step, follow-up date and notes. The pipeline shows unarchived opportunities across customers in follow-up order, including records without dates. Customer status and opportunity stage filters are independent. Estimates display in USD using US English. Follow-up dates retain the selected calendar day. There is no booked revenue, automatic outreach, task, deadline or project conversion. Archived child records remain available under Show archived.
- Activity uses server time and operator identity. Each write carries the workspace version. Stale edits return 409 and require reload. The timeline retains status and stage transitions and changed field names, not copies of free text, names or addresses. Linked labels reflect current data. Separate-record explanations are retained verbatim. No edit or delete endpoint for history.

## Entry and navigation

Related forms start empty. Add contact can explicitly copy the parent email and phone into blank fields. Names, roles and notes are never copied by that action. Edits load the selected record. Blank phone numbers are optional. The entry check accepts 3–15 digits, a leading plus, spaces, parentheses, dots and hyphens. It does not verify ownership or reachability. Invalid legacy phone text has no call link. Tags are comma-separated and deduplicated without regard to case, retaining first spelling and order.

The dialog body scrolls independently. Validation focuses the first invalid field. Server rejections focus an alert, including the review link when a duplicate is detected. Browser Back restores the directory or pipeline search from navigation state. The UI sends search text in the JSON body of an authenticated, CSRF-protected POST /api/customers/search. Only the filters and page appear in navigation URLs.

## Internal API

Django session, owner authorization and CSRF for writes. GET /api/customers accepts q, status, stage, page and view=pipeline. Pages hold 24 records. POST accepts a data object plus optional reason. GET or PATCH /api/customers/{uuid} reads or edits a profile. Append /contacts, /locations or /opportunities for POST, and append the child UUID for PATCH. Each edit requires the current customer version at the envelope level alongside data. The server scopes every child to its parent. Contact writes use a nested person or the link UUID from /api/people?q=, with explicit confirm_shared for shared identity changes.

The current development scope excludes attachments, live integrations, downstream modules and real financial processing. The API returns the full individual timeline. Pagination of large histories and high-volume performance qualification remain future work.
