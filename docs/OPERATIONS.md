# Operating Jasper One

[Installation](INSTALLATION.md) · [Daily work](USER-GUIDE.md) · [Recovery](SECURITY_RECOVERY.md)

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
