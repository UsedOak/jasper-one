# Stage 8 final source · 0.8.0-dev.17 · December 27, 2026

## Scope and decision

This increment closes the source work authorized for Stage 8. The publication base is [dev.14](https://github.com/UsedOak/jasper-one/commit/624c4db1fa8faca6aa9b6f08216507d34dd49e95). The [dev.15 audit disposition](STAGE-8-REMEDIATION.md) accounts for the 30 audit IDs, including bounded coverage for touch targets, performance and lint. The [dev.16 owner revision](STAGE-8-OWNER-16.md) supersedes the earlier report navigation with scope tabs, narrows administrative access, simplifies everyday work and isolates Overview errors. The December 26 phone incident has a tested failure path but no confirmed historical cause.

The owner approved the remaining credential policy. Admin → User management controls access to the entire customer credential vault per Power User. All existing and new Power Users start without it. The protected Administrator always qualifies. The equipment archive and provider setup keep their own rules.

- Each confirmed change checks the current account version and records an account event. It ends that person's sessions and revokes push registrations. Sign in again and set up push again if needed.
- The vault still requires current-password verification. The fixed 30-minute timer, manual lock, individual reveals and masked billing references remain. Account, Network, Service, Billing and Other are unchanged.
- A merge that moves credentials needs an entitled operator. Other customer merges use existing access. Access checks cover stored destinations, direct links, options, commands, notification counts, history, mutations and pending push delivery. Revocation hides personal reminders without deleting history. A later grant restores visibility to retained notices.
- The notification pass emits at most one reminder within 30 days and one after expiry per eligible account, entry and expiry date. Only active, authorized users receive them. Push stays opt-in.

## Installation and recovery

The VM reported dev.16 on disk and a ready health response during closeout. Installation of dev.17 remains separate. Follow the pinned development installation command in the publication handoff. The installer applies core.0014 and refreshes runtime grants. The database default is false for both existing records and accounts created by the bootstrap trigger. No new dependency, key rotation, credential rewrite or provider change is needed.

After installation compare the sign-in footer with System Details, confirm health and check the Administrator's vault. On a disposable Power User verify default denial, grant, sign-in, unlock, removal and renewed denial. Use synthetic values only.

If the installation is interrupted, restrict access and rerun the same pinned installer after correcting the reported failure. Preserve account history, database, storage, keys and the additive column. Dev.16 lacks this access boundary. Do not reopen it to Power Users as a fallback. For comparison, rebuild [dev.16](https://github.com/UsedOak/jasper-one/commit/e0b481469b1052197660716ca3606268ce1034a0) only in isolation. Prefer a forward repair.

## Separate qualification

Stage 9 remains paused. Carry physical iPhone and iPad checks, installed provider qualification and independent recovery to the release gates. On hardware check Service layout, report scrolling and rotation, background recovery with an unsaved edit, and vault copy, lock and expiry. Before using real credentials, verify independent encrypted backup restoration with the preserved key and restricted access on the restored system. The disposable database exercise below verifies only synthetic recovery.

## Isolated verification

Use the project virtual environment and PostgreSQL 18 disposable clusters. Logs are local and excluded from publication.

- `npm --prefix frontend run build` passed type checking and the production asset build. Vite reported ignored module directives and a large bundle warning.
- `PGPORT=56932 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed with runtime grants, including denial before explicit access and successful masked use after a fresh login.
- `PGPORT=56935 pg_virtualenv -v 18 bash scripts/test-vault-recovery.sh` verified a synthetic restored credential. `PGPORT=56942 pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` verified preserved Service and workflow relationships.
- A disposable dev.16 archive was migrated on port 56938 with a synthetic Administrator, Power User, saved Vault destination and encrypted entry. Applying core.0014 preserved decryption, retained the stored preference, returned a safe landing and denied default Power User access.
- An initial fixture forced sign-in with an outdated cached account generation. Replacing it with fresh authentication produced 25 passing credential and customer tests, then eight passing vault tests including individual and bulk reminder access after revocation. These overlap the full suite.
- `git diff --check origin/main`, Bash syntax for the installer and changed shell scripts, and Ruff E9, F63, F7 and F82 on changed Python passed. The local audit register cross-check found all 30 IDs in the remediation record. Review of outgoing paths and a targeted secret-pattern scan found no unexpected payloads.
- WebKit passed 32 browser tests with emulated viewports. Two disposable source copies used the standard frontend build, local WebKit executable, alternate HTTPS port 18510 and PostgreSQL port 56510. `bash scripts/browser.sh accounts.spec.ts credentials.spec.ts owner16.spec.ts` passed 10 with 50 audit entries verified. `bash scripts/browser.sh notification-center.spec.ts notification-settings.spec.ts dashboard.spec.ts reports.spec.ts service.spec.ts stage83-closeout.spec.ts` passed 22 with 79 entries verified.
- `REFINEMENT_CAPTURE="$PWD/logs/owner17/shots" PGPORT=56933 pg_virtualenv -v 18 bash scripts/browser.sh` passed 101 Chromium tests and verified 612 audit entries. The browser server started before the extra merge guard. Backend merge tests exercise both denied preview and confirmation.
- `PGPORT=56940 pg_virtualenv -v 18 bash scripts/test.sh` passed all 329 tests, Django checks, migration consistency and installer syntax. This supersedes the port 56931 initial run with one stale sign-in fixture failure.

The verification base is the same tree proposed for a fast-forward of main. The publication handoff supplies the exact resulting GitHub SHA and installation command.
