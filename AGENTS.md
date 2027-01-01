# AGENTS.md — Jasper One engineering contract

Read this file, the [current development handoff](docs/DEVELOPMENT.md#current-development-handoff) and relevant documents under `docs/` before any implementation. These are root-level instructions for all modules, stages and agent sessions. The business owner determines product scope. Codex implements, tests, documents and reports; it does not redefine the product.

## Non-negotiable boundaries

1. **Never interact with Twenty CRM.** Do not inspect, query, connect to, migrate, modify, import, reuse its database, or depend on Twenty or its integration worker. Do not shut down or remove it. Jasper One is standalone from inception.
2. **Clean slate.** Never backfill preactivation Inkvoice or DocuSeal records; even later changes to old records do not make them eligible. Use a permanent production activation timestamp and trustworthy external creation time. Unknown eligibility or association goes to review, not guessing. No dev data in production.
3. Do not touch unrelated Vault services, hypervisor configuration, public DNS, Cloudflare routing or customer systems without separate explicit owner authorization. Development access is restricted to the Jasper One VM and separately approved integration targets. Do not scan networks or harvest secrets.
4. Keep the application and live persistent storage inside the dedicated VM. Native Linux services, no Docker requirement, no external live storage or paid subscription dependency. Support encrypted independent backups outside the VM/SSD.
5. Inkvoice owns quotes/invoices/payments; DocuSeal owns execution/signatures. Do not reinvent accounting, payment processing, e-signing or customer portal functionality. Gmail is the communication and public intake intermediary.
6. No customer-facing authenticated portal, user accounts or portal credential subsystem; no customer-facing installation/service PDF reports. The approved internal secure vault is separate. No QR generation or label printer subsystem; scan/import externally sourced identifiers. See scope exclusions for more.
7. No genuine customer records, production secrets, private keys, credentials, token dumps, raw customer emails, or configuration archives in development, fixtures, GitHub, logs, screenshots or agent prompts. Use synthetic data and mock/sandbox services. Never hardcode credentials.
8. No unreviewed production deployment, irreversible migration, automatic production update, credential rotation, destructive data operation, or real external write without the owner's specific authorization. Do not bypass permissions; do not treat the recovery CLI as a remote backdoor.

## Implementation rules

- Use approved architecture and design stack; document compatibility issues before substitution. Keep a modular monolith with clear domain/service boundaries, one authoritative PostgreSQL database and versioned migrations. Prefer boring, supported dependencies; pin versions and retain lockfiles.
- Every major user-facing feature must work on desktop, iPhone and iPad. Visual-first cards, galleries, previews and context-linked actions; dense lists optional. Never ship a dead button, fake data represented as real, placeholder implementation described as finished, or an unhandled error state.
- Maintain stable identities, relationships and auditable transitions. Manual overrides require an audited reason under the Administrator policy below. Separate source facts from derived metrics, integration state from business state, and archived documents from mutable external metadata.
- Integrations require real contract verification before enabling writes, idempotency, authenticated inputs, durable jobs, retry/backoff, reconciliation, explicit review queues and redacted logging. Fail closed when uncertain. Do not invent endpoint schemas or webhook capabilities.
- Each meaningful pushed revision must be reproducible from a clean compatible VM: include code, dependencies, assets, migrations, safe config examples, installer changes and tests. No undocumented hand edits to the VM. Do not commit generated customer/runtime data.
- Use focused commits and reviewable changes. Maintain detailed changelog and an in-app Development Center as the application grows. Keep documentation lean during development but update decisions/contracts when changed. Never silently modify requirements to fit implementation.
- For each stage: identify applicable requirements; implement a coherent slice; run relevant unit, integration, security and responsive UI tests; report exact commands and results; inspect changes for secrets; commit only intended files; disclose incomplete, broken, blocked and unverified items. Obtain owner approval for material product changes and irreversible actions.
- On ambiguity: implement safe independent work and log the unresolved decision in `docs/DECISIONS.md`; do not invent business policy. Latest explicit owner decisions supersede earlier brainstorms. No scope creep into future features.

## Definition of done

A feature is complete only when its real behavior, persistence, permissions, error/empty/loading states, audit requirements, recovery, mobile UX and applicable integration contracts have been tested. Record actual verification evidence; distinguish implemented, tested, deployed and owner-accepted. Follow `docs/ROADMAP.md` for release gates. v1.0 requires clean installation, not promotion of disposable development data.

## Required shared contracts

Every business module must follow docs/ARCHITECTURE.md. Reuse foundation.policy, the transactional record_history writer, bounded search providers, name-first relationship controls and record workspaces. Require a tested access boundary, stale-write rejection, history preservation, safe event projection, integrity verification and migration regression coverage. An exemption from searchable records must be documented for protected data. No vault secrets or configuration metadata in discovery, activity summaries or event payloads.

## 2026-12-18 · Routine development deployment and human intervention

This owner policy supersedes conflicting prior instructions in this file, the decision register, deployment procedures and other project documents for routine releases inside the disposable Jasper One development VM. The owner accepts routine development deployment risk. Do not gate these deployments on a backup confirmation, repeat backup creation, perform redundant restoration rehearsals or monitor background activity. Preserve existing development data, identifiers, history, keys and host configuration where practical. Use additive migrations and necessary regression tests. When deployment is authorized and performed, verify the installed revision with bounded direct checks. Backup and recovery capabilities remain available for explicitly requested use. This policy does not authorize intentional data destruction, production activation or changes outside the dedicated VM.

## Publication and handoff · standing owner direction 2026-12-20

This supersedes older branch-only publication and separate main-merge approval requirements.

1. At each completed development increment, build, test and document the reproducible revision and recovery steps. Inspect the diff and outgoing history for unintended files and secrets. Commit and push to the active development branch immediately, even if installation is deferred. Fetch and verify the remote SHA. When handing over a manual install, supply the branch, exact commit link and matching install command.
2. Publish **every finalized stage to main** without requesting another merge approval or waiting for VM deployment. Finalized means the authorized stage scope is complete, applicable source checks pass and scope gaps have been resolved or explicitly deferred by the owner. A compiled increment, paused stage or pending blocker alone does not qualify. Keep installation, physical verification, owner acceptance and production activation distinct. Report any outstanding checks accurately.
3. Fetch current main and the stage branch. Inspect the entire proposed change and preserve unrelated work. Integrate the tested stage through a normal fast-forward or merge, using a pull request when required. Test the combined result, respect branch protections and required checks, and publish to origin/main. Never force-push, bypass protections or include unrelated unfinished work. If blocked, preserve the pushed stage, record the exact blocker and report publication pending. An open pull request is not publication.
4. Fetch again and verify that remote main contains the tested stage commit (or verify the equivalent merged diff if squash is required). Record the source and main SHAs, links and checks in the closeout. Start subsequent work from the verified integrated history. Publication never grants deployment, external write or production authority.

**Standing owner instruction · 2026-12-20** When progress requires owner input beyond a quick option selection or short reply, preserve completed work and record the current state, evidence and next step. Give one concise checklist with exact values or commands where applicable, explain what to report back, then end the turn immediately. Do not idle, poll, repeat questions or spend time waiting for the owner. Resume only on the owner's reply. Never request passwords in chat. Stop after two consecutive connection failures using the same method, preserve completed work and report the specific blocker and required owner action. No extended reconnect attempts or polling for owner action.

## Permanent interaction standards · JO-23 through JO-28

- Cards present information. Forms support one continuous task, with aligned labels, subtle dividers and explicit actions.
- Give additional space to useful content. Keep numerical summaries compact and bound text measures.
- Match visual prominence to operational importance. Lead with obligations and potential business.
- Place related fields together in predictable reading and keyboard order. Use RepeatRows for repeated component groups.
- Adapt every page to its available container. Check intermediate widths, touch, both themes and keyboard access.

## Stage 5 shared workflows · 0.5.0-dev.2

Actions create actions. Events create actions and events. The calendar supports the workflow. It does not drive the workflow.

All modules extend the common registries and transactional scheduler described in docs/modules/WORKFLOWS.md. Keep versioned definitions, independent commitments, verified authority, traceable reasons, idempotency and review before applying revisions. No module-specific schedulers. The owner accepted dev.1 and authorized this refinement only. See the current handoff for subsequent stage decisions.

## Stage 5.5 permanent authorization contract

The Administrator manages Jasper One. Power Users operate the business.

Preserve exactly one protected Administrator and any number of explicitly provisioned Power Users. Apply the four shared policies in foundation.policy to every new endpoint and service. BusinessAccess covers operations and contextual history. BusinessConfiguration includes global workflow revisions. PersonalAccess applies to the current account. Administration covers platform control, global audit and secrets. Keep these capabilities separate across navigation, APIs, projections, background work and tests. Never accept a client-supplied role or actor. Never interpret bare Django staff membership as a provisioned account.

Read docs/modules/ACCOUNTS.md for the account lifecycle and test requirements. Keep immutable evidence, record restrictions, scoped access, stale-write protection and verification rules for both roles. Use synthetic accounts only in isolated test databases. The Stage 5.5 stop was historical. Use the latest explicit owner direction and current handoff for active work.

Customer credential access is narrower than BusinessAccess. Use foundation.policy.VaultAccess for credential APIs and can_use_vault for related projections and transfers. Only the protected Administrator and individually authorized Power Users qualify. Preserve session-bound reauthentication and masked reads. Equipment configuration archives have separate access checks.

## Stage 8 through production

Read [Stage 8 onward](docs/ROADMAP.md#stage-8-onward) when planning, implementing or reviewing these stages. Expand the authorized increment into a technical plan from the repository, carry forward unresolved gates and report concise evidence. Roadmap entries alone do not start development or release a paused stage.


## Stage 8 owner revision · December 26

- Use the protected Administrator identity from foundation.policy. Apply audit_reason or justified on the server to otherwise authorized actions that require justification. A blank or omitted Administrator justification records “Action performed by Administrator”. Preserve custom text, real actor, time, action, target and changes. Power Users must supply meaningful justifications. Use AuditReason or equivalent role-aware validation in forms. Never substitute default text for evidence, note content, a decision, confirmation, reauthentication or a financial or contractual requirement.
- Use Administration for Business Settings, branding management and the Reporting Center, including reads, history, preview, import, export, file access and handover. Keep global workflow revisions on BusinessConfiguration. Use explicit minimal projections for public branding and operational defaults. Limit links, search, shortcuts, favorites and landing destinations to permitted views.
- Present everyday work and actionable warnings first. Keep routine success quiet and move technical detail behind an intentional action. Use readable business time. Keep implementation commentary, synthetic enrollment, test event generators and development controls out of normal screens. Retain explicit test-only warnings where relevant, useful previews, connection checks and diagnostics. The sign-in footer intentionally identifies the installed build. Keep isolated test tooling available outside the ordinary interface.

## Stage 9 · Adaptive workspaces

Use the shared shell size for the task as described in docs/DESIGN_SYSTEM.md. Center the workspace within the area available beside navigation. Align alerts, heading, actions and content to that workspace. Keep text left aligned and input widths appropriate for their values. Check sparse and populated grids, including at ultrawide widths. Preserve useful previews, reading order and touch targets.

## Publication visibility · 2026-12-28

Owner authorizes public source and release publication to UsedOak/jasper-one, superseding the private publication requirement in D04. Keep all existing safeguards for credentials, customer data, machine permissions and release review.

## Business access · 2027-01-01

The owner authorizes all active provisioned Power Users to use every non-Admin business module. This supersedes earlier Administrator-only business rules and individual Vault grants. Include linked and unmatched correspondence, opportunities, financial records and receipts, team labor, website services, Reports, exports, Business settings and branding, file storage information, credentials and equipment archives. Use BusinessAccess for business work. Keep VaultAccess and archive authorization with existing session unlock and audit requirements. Preserve Power User justification rules. Keep Admin, system diagnostics, integration configuration, platform secrets, account administration, global audit and recovery under Administration. Personal settings, devices and profile changes stay scoped to the authenticated account.
