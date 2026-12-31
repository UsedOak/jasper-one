
# Website and infrastructure projects

Development only. Use fictional records. See decisions D34–35, O03 and O06 for pending approvals.

## Start work
Open Projects, a customer’s Projects tab or New Project. Choose the customer by name and optionally a service address. Linking an Accepted or Converted opportunity requires deliberate confirmation. Record scope and dates, then create. No work authorization, automatic status change, invoice or agreement is created. Archived or restricted customers cannot start new work. Restore or archive an eligible project with a reason. Archive leaves files, websites, equipment, warranty history and configurations intact.

Overview highlights incomplete milestones through today in New York time, then future dates. Active counts exclude archived customers, archived projects and completed projects. Undated and completed milestones never become overdue. Open a project to maintain expected and actual dates, notes and checklist entries. Activity records actor, time, version and operation.

## Websites
Use the Websites gallery to find a site across redesigns. Register it independently or on its first project and select the same record on later projects. See [Websites and renewals](../USER-GUIDE.md#websites-and-renewals). The Website tab edits shared ownership, platform, hosting, registrar, renewal dates and optional manual source link. No repository integration. The most recent linked screenshot represents the website.

For a non-WordPress site record a desired subdomain in Edit project. Publish and Remove Preview only register blocked requests. No DNS, host, document or preview URL is created. Record development, review, revisions, approval, verified payment, hosting handoff and retained deliverables using actual dates. For WordPress select its explicit workflow before creation. Develop on the intended hosting account, review there and transfer after completion and payment. Retain appropriate backup documentation. No native management or temporary WordPress hosting.

Manual Test uses one authorized public HTTPS request. A redirect status does not verify its destination. See SECURITY_RECOVERY.md. Opening live website cards or details also runs a short-lived HTTPS check. This never advances the saved project verification or creates scheduled monitoring.

## Infrastructure
Choose a deployment type and service location. Record installation and commissioning, internal objectives and repeatable VLAN, network prefix, port, connection and placement descriptions. These are records only. No discovery, device connection or installation report. Use Equipment to link an existing registry item by name or register a new one. Vendor-native files stay in the configuration vault. Reuse the exact encrypted revision via its protected project association. Manual restoration is external.

## Documents and handover
From Files & gallery open Upload or manage customer files, upload through Files, return and link the chosen revision. Choose Photo or Screenshot for visual galleries. Select Deliverable explicitly for eligible website handover materials, review the file contents and check each revision for inclusion. Download produces a local ZIP with numbered filenames under Deliverables, limited to 500 files and 128 MiB. Internal records, notes, logs, unselected revisions and vault data are excluded. No automatic sending or scanning.

## API
BusinessAccess JSON POST /api/projects. Queries use list, websites, options and detail. Changes use create, edit, website, archive, restore, asset, material, export, test, publish and remove. Send the current version and, where applicable, siteVersion. Stale writes return 409. Configuration links use the existing equipment vault endpoint after unlock. Project files and deployment associations are retained for history.

## Dev.2 project workspace

Use [Workflows](WORKFLOWS.md) for actions, timing and historical evidence. Exceptional milestones remain optional. Archiving and six lifecycle states are separate. Select Static / Custom, WordPress or a named Other platform. Legacy descriptions remain in storage. Review unrecognized platforms manually. Preview requests are restricted to static projects and remain disconnected. Record VLAN and subnet independently from physical endpoint pairs. Each endpoint may reference customer equipment at the project location or a manually entered description. Removed links retain their history. No network commands run.

## Recorded maintenance

A maintenance SiteEvent holds an explicit per-site designation and optional shared source reference. The highest recorded version for that website and its current customer supplies the designation. Dates include the last day in the business zone. The 30-day warning includes today. Retired and handed-over sites stay outside the current rollup. A change of customer requires new review. A hosting term or HTTPS observation cannot confer maintenance.
