# Installing Jasper One

Use a dedicated Ubuntu Server 26.04 x86-64 host, a non-root account with sudo, an assigned IPv4 address and access to Ubuntu and Python package repositories. Development builds also need access to npm. Reserve TCP 8443 on the trusted network. The installer configures native systemd units, PostgreSQL 18, an application virtual environment and a host-wide journald retention policy. It needs at least 2 GiB free for staging. Allow additional capacity for documents, database growth and recovery operations.

## Choose one installation profile

| Package command | Installed behavior |
|---|---|
| `bash install.sh --production` | Uses compiled browser assets. Installs the runtime without Node.js, npm or backend test suites. Opens in Setup Mode. |
| `bash install.sh --development` | Adds Node.js 22.12+ within major 22 and npm, installs locked frontend dependencies and rebuilds assets. Retains backend tests. Use fictional data. |

**Private release 1.0.1** — Production opens in Setup Mode. The protected Administrator can activate the local workspace once. Never switch profiles or import a development database. Use a clean host with new keys. Keep evaluation hosts isolated from real providers and use fictional data during qualification.

## Verify and install

Download the named Jasper One installer archive and matching checksum from the [private release](https://github.com/UsedOak/jasper-one/releases/tag/v1.0.1). GitHub’s automatic source archives omit compiled assets. Confirm the digest independently against the handoff. Extract into a new empty directory. Replace the archive name with the exact file received.

```bash
archive=jasper-one-VERSION-COMMIT.tar.gz
sha256sum -c "$archive.sha256" &&
mkdir jasper-install &&
tar -xzf "$archive" -C jasper-install &&
cd jasper-install &&
bash install.sh --production
```

Change only the flag to install a development instance. If more than one IPv4 address is assigned, append the intended address after the flag. An optional third argument pins the full Git SHA. The archive includes its build identity. A Git checkout is supported only for development and requires both address and SHA. Use a clean source tree on the published branch.

The installer downloads Python 3.14 venv, PostgreSQL, OpenSSH client, restic, libseccomp2, OpenSSL, CA certificates and curl through apt. It installs pinned binary wheels from [the runtime requirements](../backend/requirements.txt). Gunicorn serves Django and WhiteNoise serves compiled browser assets. Node tooling runs only during builds. Playwright browser binaries and developer workstation tools are separate from the running services.

## First sign-in

1. Confirm the printed TLS fingerprint through the server console. Use the printed HTTPS address. The initial certificate is self-signed. Arrange trusted HTTPS before relying on browser services.
2. Run `sudo /opt/jasper-one/manage owner USERNAME` interactively. Keep the password private. The command refuses a second initial account.
3. Sign in, review Business settings and upload the company logo. Check System details. We recommend configuring Backup and recovery and checking the last successful transfer. In Admin, choose **Activate Jasper One**. If no current independent backup can be confirmed, choose **Cancel** to configure one or **Accept risk and activate** to proceed.
4. Verify the service and scheduler with `systemctl is-active jasper-one.service jasper-workflows.timer` and history with `sudo /opt/jasper-one/manage verifyledger`.

## Updates and interruption

Save open work. Verify and extract the new archive separately. Repeat the original command with the same mode and address. Never reuse an extraction directory. Preserve /etc/jasper-one, /var/lib/jasper-one, PostgreSQL and the installed manifests. The installer rejects mismatched modes and incompatible versions. A failed verification can leave services paused. Inspect the failed phase and service journal, correct the cause and retry the same pin. Do not delete keys, reset the database or force an older schema. If recovery is necessary use a consistent independent recovery point and the [recovery guide](SECURITY_RECOVERY.md).
