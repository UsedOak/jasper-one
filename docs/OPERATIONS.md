# Operating Jasper One

[Installation](INSTALLATION.md) · [Daily work](USER-GUIDE.md) · [Recovery](SECURITY_RECOVERY.md)

## Network access

Only the Administrator can manage domains, including during setup. Use **Admin → Network access** and review the exact hostname before applying. Changes take effect on subsequent requests without restarting services. A failed local check rolls back the change. Open the external URL separately to test routing. See [custom domains](INSTALLATION.md#custom-domains).

To remove an address, sign in through a different approved address, preferably the LAN IP. Select **Remove** beside the old domain and confirm. Remove any obsolete DNS and tunnel routes separately. Server-managed addresses are read-only here. Existing operator entries in `/etc/jasper-one/extra-hosts` continue to work. Keep this file in the configuration backup. Managed domains and revision history are stored in PostgreSQL. Review restored addresses before reconnecting a recovered system to an external proxy.

## Provider addresses

In **Admin → Network access**, select **Configure Inkvoice** or **Configure DocuSeal**, enter the hostname you control, and confirm **Review address → Apply change**. You can do this in Setup Mode. The local check validates the configuration without contacting either service. After activation, use **Admin → Integrations** to save credentials, check access and choose whether to enable sync. The approved HTTPS origin is read-only in the credential form. Gmail works independently.

After upgrading, approve the exact previous hostname to keep the encrypted profile. Each provider stays paused until approved. To move to another service, pause any scheduled work, then use **Clear** in Integrations to remove the old local settings. Disconnect alone retains the credential. In Network access, edit or remove the address. Approve the new hostname and enter a fresh credential in Integrations. Recheck the provider account and existing record links before enabling work. Changing servers does not move old records or grant the new server permission to process them.

## Access and branding

Keep one protected Administrator. Use the local console command in the installation guide for initial setup. For a lost password use `sudo /opt/jasper-one/manage owner USERNAME --reset` with the existing owner name on the server. Never send a password as an argument. For ordinary users, use Admin to provision individual Power Users. Deactivate accounts when access ends. Confirm session revocation and audit history.

| Capability | Administrator | Power User |
|---|---|---|
| Customer records, projects, service, operational history | Yes | Yes |
| Workflow definitions | Yes | Yes |
| Personal preferences | Own account | Own account |
| Vault | Reauthentication | Individual grant and reauthentication |
| Branding, reports, global audit, platform controls | Yes | No |

In Business settings review the display name, timezone, calendar, service defaults and numbering. Use Branding to upload or replace a transparent logo. The current image is visible before sign-in. Use only artwork intended for public display. The browser tab uses a proportional 64-pixel rendition. Replacing or removing a logo preserves its protected history. Existing cached copies may persist.

## One-time activation

On a clean production installation, **Activate Jasper One** is visible on the first setup screen and at the top of **Admin**. Only the protected Administrator can confirm it. Development installations never offer this action.

1. Review the business identity, timezone and calendar in Business settings. Keep access to the server console and recovery materials.
2. We recommend configuring an independent destination under Backup and recovery and confirming a successful transfer. You can activate without one. A restore rehearsal is optional.
3. Open **Admin** and choose **Activate Jasper One**. If Jasper One cannot confirm a current independent backup, a single red warning explains the risk of losing data. Choose **Cancel** to stay in setup or **Accept risk and activate** to proceed. Jasper One records that choice in the audit history. Existing provider configuration still requires review.
4. With a current transfer, choose **Confirm activation**. Either activation path opens Admin with user management. The button disappears, including after sign-out and restarts. Activation enables local business workflows. It does not connect external accounts, import data or grant permission to start a specific job.

The server records the Administrator and permanent UTC start time in history. Inkvoice and DocuSeal records must also meet each connection's own eligibility date. If the browser loses connectivity during activation, reload Admin to check completion. Repeating the request cannot change the date.

Take an independent backup after activation. Preserve the database and ledger together during recovery. A backup made only before activation lacks the cutoff. Do not reactivate from such a copy or connect providers until the original activation history is recovered.

## Daily checks

Open System details after an update. Compare the running build with the installation pin. Check database migrations, scheduler freshness, storage, ledger and last independent transfer. Use the global audit to follow a failed request. Keep redacted diagnostics private.

On a development host, review each connection's last successful operation, current error and stopped streams separately. Confirm uncertain links against the authoritative source before retrying. Never infer successful delivery from an accepted request.

## Independent storage

In Backup and recovery choose a mounted destination or SFTP. Keep repository credentials, the destination identity and recovery instructions separately accessible. Verify the mount or host identity before initializing a repository. Confirm the repository, explicitly enable scheduling and check the transfer result. Snapshots and deletion protection are recommended destination controls. Record the last verified recovery separately from the last successful upload.

On failure, preserve the repository and application keys. Do not initialize a second repository over an existing path. Check disk space, mount state, SSH host identity and repository access. Reconcile uncertain runs before repeating a transfer. See [recovery boundaries](SECURITY_RECOVERY.md) for restore requirements.

## Troubleshooting

| Symptom | First checks |
|---|---|
| Browser cannot connect | Check the printed address, certificate, assigned IP and `systemctl status jasper-one`. Test the local endpoint before changing proxy configuration. |
| Installation verification pending | Compare VERSION, installation and activation manifests under /opt/jasper-one. Inspect the failed phase and retry the matching archive. |
| Storage verification fails | Preserve the object store. Check permissions and expected files, including historic logos and encrypted configuration archives. |
| Stale actions | Check `systemctl list-timers jasper-workflows.timer` and `journalctl -u jasper-workflows.service -n 50`. Setup Mode deliberately suspends business jobs. |
| Logo missing | Check the active revision and browser network response to /api/brand/logo. A missing file falls back to the application mark. |
| Lost owner access | Use the local recovery command above. Do not create a second Administrator. |

Keep journals and diagnostic bundles local. Remove identifiers, addresses, payloads and credentials before sharing an incident report.
