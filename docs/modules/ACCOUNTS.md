# Accounts and administration · 0.5.5-dev.1

## First sign-in and tester onboarding

The existing owner remains the sole Administrator. Sign in again after the upgrade. Open **Admin → User management → Create Power User**. Choose a unique permanent username and display name. Email and photo are optional. Give the person a unique temporary password through a private channel and ask them to change it on first sign-in. Use fictional records in development. A tester shares the development business workspace and can change global workflows, export files and operate every available business module. No server, repository or infrastructure account is needed.

Select your profile in the application header to change display name, email, photo, theme, initial destination, dashboard density, widget order and visibility, favorite pages or password. Default destinations cover Overview, Customers, Opportunities, Projects, Service, Equipment, Files, Forms, Workflows, Business settings and Notifications. The dashboard keeps Action required and the required-alert banner visible. Changes use the account version check and preserve the existing order until edited. Photos are decoded, resized and re-encoded to JPEG. A photo is accessible to its subject and the Administrator. Themes follow the system or use an explicit light or dark selection. Signed-out theme changes are temporary. Personal notification settings are saved per account through **Notification settings** (`/notifications/settings`), linked from Notifications and **Your profile**. The server validates categories, priorities, reminder offsets, quiet hours and the escalation flag, checks the account version and records a safe event. In-app workflow task notices, reminders, overdue notices, escalation notices and manual Service follow-up opt-ins use those preferences; quiet hours apply to queued push rows only and Critical, overdue and escalation pushes bypass them. Browser Push delivery and device management are later Stage 8.2 work.

## Administrator operations

- Check last successful sign-in, status, creation time and the most recent 100 account events. History starts with targeted events. Legacy audit entries remain intact.
- Edit a Power User's display details. The username stays fixed to preserve attribution. Changing a display name never changes the assigned account UUID or the username on prior work.
- **Revoke sessions** signs the selected person out across browsers, including the Administrator when acting on themselves. **Require password change** ends sessions and requires the current password and a different replacement. **Reset password** assigns a temporary replacement with the same first-use requirement.
- **Disable** blocks access until **Reactivate**. Old sessions stay invalid. **Retire** permanently disables authentication, invalidates the verifier, retains the identity and reserves the username. All prior business records, files, workflow revisions and audit entries remain associated.
- Open **System details** from Admin for existing installation information. Future sections for Integrations, Backup & Recovery, System Health, Updates & Maintenance, Audit & System Logs and Security must enforce Administration. No unimplemented sections appear in navigation.

## Shared capability boundaries

| Scope | Authorized capabilities |
|---|---|
| Business operations | Both roles may operate customers, sales, files and exports, equipment, projects, actions, contextual history and later service, billing, agreements and correspondence. Existing safeguards still apply. |
| Business configuration | Both roles may create, simulate, edit, enable, disable, version and apply global workflows. Templates and future operational settings follow the same rule. |
| Personal | The authenticated user manages their own preferences and password. Server code selects the subject. Forced change limits access to the session, password change and sign-out. |
| Administration | Only the Administrator manages identities, platform configuration, service credentials, worker infrastructure, platform backups, maintenance and global audit visibility. Neither role may rewrite audit history. |

Only registered business triggers and outcomes can enter the scheduler. No workflow can invoke a platform command. Jobs retain the initiating identity and original event. Scheduled work runs as System even if the initiator leaves. Active account authorization is required for new requests.

## Acceptance

Use separate browser profiles to test a Power User and Administrator. Verify that the Power User can change a workflow, create fictional business records and manage their own profile. Check that Admin, system diagnostics and global history are absent. Revoke sessions, disable, reactivate, reset and retire a temporary account. Verify its previous work remains attributable. Check mobile navigation, photo selection, dialogs, keyboard focus and both themes on physical devices separately from Chromium viewport tests.
