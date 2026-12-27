# Design charter and frontend

Beautiful is the intention. Functional is the goal. Synology DSM is the primary visual inspiration, UniFi the operational sophistication, modern touchscreen POS the ease of interaction, and a professional business suite the depth. Do not mimic Twenty's spreadsheet-dominated design or copy proprietary branding/assets. Build Jasper One's own identity.

Approved direction: charcoal/slate with electric-blue accents, polished intentional light and dark themes, Inter typography, coherent iconography (Lucide). Use React, TypeScript, Vite, Tailwind, shadcn components, React Router, TanStack Query/Table, Recharts where charts truly help. Use accessible semantic components; responsive design is mandatory, not a later retrofit.

## Interaction rules

- Customer workspace should feel like its own management console: overview and contextual tabs for websites, infrastructure, equipment, service, correspondence, agreements, payments, documents and related actions. Use meaningful visual cards, thumbnails of websites/images/documents, recognizable file types, status badges, quick links and previews. Provide optional compact list/table views for high-volume search/filter/sort.
- Dashboard is a functional control center; prioritize what needs action, active projects, integration/backup health and recent activity. Data-rich but not dominated by charts, decorative tiles or vanity metrics.
- Contextual actions must be discoverable and meaningful: open, associate, preview, upload, review, test, publish/unpublish with explicit confirmation for destructive actions. Preserve navigation context and deep links. Do not create dead controls or pretend a mockup is working.
- Reusable components and tokens for spacing, colors, type, borders, elevations and states. Keyboard navigation/focus, contrast, readable type, accessible labels, non-color-only status, reduced-motion support. Handle empty/loading/error/offline/permission/conflict states and mobile overflow deliberately.
- Workflow editor: numbered vertically ordered cards, drag/reorder or accessible equivalent, plain-English trigger/rules, expandable settings and clearly shown parallel groups. No node/spiderweb canvas. Persistent urgent banner until verified resolution or reasoned override.
- Website preview publishing: editable desired temporary subdomain next to explicit Publish action, clearly red Remove/Unpublish action separate from deletion of project/assets. Show real provisioning status/failure and link.

## Mobile / field mode

Installable responsive PWA with desktop/iPhone/iPad functional parity, touch targets, sensible navigation, priority push, badges and deep links, Field Mode for quick service notes, QR/barcode lookup and assignment, photo/file upload, sharing/printing/navigation. Offline drafts and visible sync status, not full offline replication. Never cache credentials or sensitive vault data offline. Mobile biometric/passkey sign-in was approved in later mobile planning, but earlier security planning excluded passkeys for v1; reconcile factor/recovery policy before implementing that flow (see decisions). Native login and configured email MFA remain baseline.

Stage 8.2 delivers the installable shell, static-shell-only service worker, update notice, badges and focus deep links. Field work uses a mobile-first quick-note sheet or desktop side panel, visible **Saved on this device**, **Syncing**, **Synced**, **Conflict** and **Discard** states, explicit stale-draft choices, bounded camera/photo upload and an online-only QR assignment shortcut with manual fallback. Controls meet the 44px touch target, keep both themes, avoid horizontal overflow and hide navigation, vault and secret sections when printing. These are browser-emulated checks; physical device visual review remains Stage 10.

## Acceptance

Demonstrate real workflows on desktop and mobile sizes, both themes; check keyboard/touch navigation, visual consistency, responsive behavior and loading/error/empty states. Use synthetic fixtures only. Screenshots must not contain customer data. Verify every displayed status against backend state. No placeholder charts or fake functionality described as done.

## Choosing related records

Use RelationshipPicker with a typed, permission-checked search adapter and recognizable result cards. Include an image or fallback, name, relationship state, secondary identifier and distinguishing information. Require explicit choice before confirmation. Keep search terms out of URLs, discard stale responses, expose loading, no-result and error states, and support keyboard and touch. Store the selected UUID. Operators must never need to memorize identifiers for everyday links.

Use Select for short option lists. Retain native form, keyboard, focus, viewport and assistive technology behavior. Style the browser picker with base-select where supported and fall back to the system picker elsewhere. Keep dates unbroken in metadata columns and stack secondary information at narrow container widths.

## Record workspaces and search

Use RecordHeader and RecordTabs for record identity, photo, reference, contextual status and accessible section buttons. Keep the existing directory return links, edit actions, module-specific timelines and error recovery. Use RelationshipPicker with name, context and optional reference for cross-record selection, including merge review. The responsive side navigation folds into Menu. Keep Search visible in the account row. Ctrl+K, Cmd+K and touch open the same dialog. Arrows move between results, Enter follows a selection and Escape closes. Quick actions open workflows without saving. Use live data and empty states, visible restriction text and existing light/dark tokens.

## Mandatory adaptive layout · JO-22

All existing and future screens share the fluid content shell, responsive gutters and workspace container. Measure available content after navigation. Scope the 382px limit exclusively to login. Use shared page headers, search and account controls, compact selector portraits, semantic labels, 44px touch targets, clear focus and accessible empty states. Use auto-fit or auto-fill grids with minmax for filters, cards, fields and repeated components. Stack on narrow containers. Keep text measures readable and constrain dialogs to available viewport height with independently scrollable bodies. Compact tables must reflow with their available columns. Avoid module-level page caps.

Before acceptance resize continuously across phone, tablet, desktop and ultrawide widths. Inspect both themes and orientation transitions, focus, scrolling, modal controls, overflow and productive use of space. Run frontend/tests/review.spec.ts through the browser harness with CAPTURE=1 for comparable synthetic screenshots. Physical device testing remains separate.

## Permanent interaction standards · JO-23 through JO-28

- Cards present information. Forms support one continuous task, with aligned labels, subtle dividers and explicit actions.
- Give additional space to useful content. Keep numerical summaries compact and bound text measures.
- Match visual prominence to operational importance. Lead with obligations and potential business.
- Place related fields together in predictable reading and keyboard order. Use RepeatRows for repeated component groups.
- Adapt every page to its available container. Check intermediate widths, touch, both themes and keyboard access.

The salesBoard grid places independent semantic sections in reading order. Keep widget sizing separate from data and use content-based spans. Position editing remains deferred. Use editor container queries for paired fields, dates and component rows. Preserve each component's label and remove action at phone widths. The form patterns draw on Carbon forms and PatternFly form demos while keeping Jasper One tokens.

## Project workspaces
Use the shared navigation, RecordHeader, RecordTabs, RelationshipPicker and RepeatRows. Project and website galleries use actual linked images or category icons. Prioritize the status and customer in each card. Keep technical rows and date pairs inside the continuous editor. Use explicit confirmation for opportunity origins and HTTPS checks. Show preview requests as blocked until independent provisioning can be verified.

## Workflow and navigation patterns

Keep the desktop navigation sticky with independent overflow and the main document as the workspace scroll surface. Maintain the compact mobile menu. Use continuous When and Then forms with ordered repeatable outcomes, a readable preview and an explicit confirmation. Present waiting work separately from operator urgency. Show completed action counts without implying effort percentages. Distinguish a genuinely empty collection with a first action from a filtered miss with a clear-filters action.

## Stage 5.5 identity and navigation

Show the personal profile beside search for both roles. Place Admin after business destinations only for the Administrator. Use a protected Administrator label, plain-language status and sign-in information. Keep account changes in focused native dialogs with explicit confirmation for access changes. Allow vertical scrolling on small screens and preserve keyboard focus. Omit unauthorized destinations and unavailable modules. Personal theme and activity visibility follow the signed-in profile.

## Option B · Adaptive workspaces

The shared shell centers each task in the space left by navigation. The account row and required alerts use the same edges. Grow fluidly up to these content widths, excluding gutters.

| Task | Maximum | Examples |
| --- | ---: | --- |
| Dashboard | 1800px | Overview |
| Directory | 1600px | Customers, Projects, Service, Equipment, Files |
| Standard | 1440px | Record details, Workflows, Reports, Admin |
| Settings and inbox | 1120px | Business settings, Notifications, Profile |
| Focused task within a workspace | 560px | Locked vault |

Use the standard size by default. Keep one common layout decision in workspaceSize. Local limits remain appropriate for text, short fields and individual cards. Center a focused form as a group and keep its labels left aligned. Give remaining space to related work where it helps, such as the Search library or backup destination. Preserve DOM and keyboard order when columns stack. Keep real photos legible and use small icons for records without photos. Check zero, one, two and many records before widening grids.

Use the browser harness with wide.spec.ts for route sizing and overflow checks. Set WIDE_CAPTURE to an absolute path outside source for synthetic 2560px screenshots.
