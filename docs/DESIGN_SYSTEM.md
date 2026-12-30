# Design charter and frontend

**Beautiful & Functional** is a core product principle. Synology DSM is the primary visual inspiration, UniFi the operational sophistication, modern touchscreen POS the ease of interaction, and a professional business suite the depth. Do not mimic Twenty's spreadsheet-dominated design or copy proprietary branding/assets. Build Jasper One's own identity.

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

Use RecordHeader and RecordTabs for record identity, photo, reference, contextual status and accessible section buttons. Keep the existing directory return links, edit actions, module-specific timelines and error recovery. Use RelationshipPicker with name, context and optional reference for cross-record selection, including merge review. On compact screens use Overview, Work, Inbox and Search. Menu retains direct access to the grouped module list. Keep Search visible in the account row. Ctrl+K, Cmd+K and touch open the same dialog. Arrows move between results, Enter follows a selection and Escape closes. Quick actions open workflows without saving. Use live data and empty states, visible restriction text and existing light/dark tokens.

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

## Shared workspace

Center every module in the space left by navigation. Grow fluidly up to 1800px excluding gutters. Keep the same outer width and horizontal positions for search, profile, theme controls and alerts across routes. Reserve scrollbar space so page height changes do not move these controls. The locked vault can center a 560px form inside this workspace.

Local limits remain appropriate for text, short fields and individual cards. Center a focused form as a group and keep its labels left aligned. Give remaining space to related work where it helps, such as the Search library or backup destination. Preserve DOM and keyboard order when columns stack. Keep real photos legible and use small icons for records without photos. Check zero, one, two and many records before widening grids.

Use the browser harness with wide.spec.ts for route sizing and overflow checks. Set WIDE_CAPTURE to an absolute path outside source for synthetic 2560px screenshots.

## Interface components

Navigation.tsx owns the ordered destinations and current matching. Use server-provided personal choices and account capabilities. The four phone links are web destinations. The compact Menu remains available. Journey memory is scoped to the account and grants. Keep form fields, vault material and receipts out of it. Native dialogs sit above navigation. Use the observed bottom bar height for scroll clearance.

Button composes cva and caller classes, defaults to natural width and accepts full or pending. Experience and experience.css supply legible status text, ring progress, native press feedback and the selection line. MotionConfig follows system preferences. Use native links for routes, pressed buttons for record section selectors and manual activation for Reports tabs. Ordering owns transforms on reorderable rows. Use the same validated move function for grips and buttons. Never attach these sensors to file transfers.

Follow the [Apple design guidance](https://developer.apple.com/design/human-interface-guidelines/) on reachable destinations, visible controls, sheets, typography, materials and restrained motion. The 44 CSS pixel target and timing curve are web design decisions. Check contrast on actual composited surfaces. Keep browser zoom and native input semantics. Preserve static output with reduced motion and solid surfaces when transparency is reduced.

## Visual identity and interaction

**Beautiful & Functional** means that a person should recognize the workspace, understand its state and see what an action accomplished. Keep the title, count, deadline and controls on an opaque reading plane. Pair permanent color with a glyph and a written label. A glowing icon identifies a destination. Operational urgency has its own words, shape and contrast.

- Identity.tsx owns the destination art and three deterministic landscapes. Cover art is decorative. Only record-authorized photos may stand for actual deliverables. Cover travel retains geometry for the immediate journey only. Never retain a copy of private content for animation.
- Experience.tsx supplies motion policy, layout feedback and the confirmed checklist ring. Normal spring response gives way to reduced settings and hidden tabs. Keep labels visible while waiting. Never let visual completion trigger a business transition. Prefer one deliberate movement to several competing entrances.
- Gallery.tsx uses the native modal layer and an authorized preview or an existing local blob. The uploader owns local URLs. Keep keyboard focus and native pinch zoom available. No cached record images in the service worker.
- Keep module styling in the owning stylesheet. The shared experience layer comes last. Test inherited flex rules and SVG sizing with the selection marker both present and absent. Verify forced colors, text zoom, still mode and keyboard. Inspect actual phone and desktop renders before approval.
- Check the Apple guidance on color, accessible contrast, motion, feedback, materials, navigation, search and charts as web design references. Preserve native links, multiple input methods, operating-system choices and readable shape or text equivalents. The browser controls the software keyboard and standalone safe areas. Confirm those on physical devices.
