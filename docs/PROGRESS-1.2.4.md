# 1.2.4 corrective maintenance

Basis b9fdc69, handoff 0153c7b on the planning branch. Preserve identity and history. Use synthetic PostgreSQL and fake transports only.

1. JO-124-01 test and repair deferred decisions through scheduler, inbox and delivery validation.
2. JO-124-02/03 distinguish exact claims and soft conflicts, check covered project membership throughout, expose historic review.
3. JO-124-04 derive revisioned install assets from approved artwork, revalidate shell, verify fallback and previews.
4. JO-124-05 verify device binding, preferences, targeted tests and worker diagnostics. Test actual worker and display code with simulated endpoints.
5. Run upgrade, regression, layout and release checks. Verify publication and installation separately. Physical delivery remains an owner check.

Before change the server had no registrations, notices or delivery history. Default ordinary push was off. The timer was active. This cannot establish what happened in Chrome. No live tests.

JO-124-01–03. The endpoint test first failed with a missing Waiting notice. A nullable decision date now retains the committed outcome and existing outbox identity. Review older ambiguous dates in service history manually. No inferred replay. Structured charge conflicts preserve drafts. Renewal shares require actual membership and Upcoming lists mismatches for review. No changes to recorded costs. The first mismatch query flagged an unrelated claim on the same payment, corrected by starting at the renewal claim. Isolated manage.py test finance projects.test_renewals passed 41 tests and npm --prefix frontend run build passed. Keep the additive nullable column on code recovery.

JO-124-04. The stock touch link took precedence. The initial shell and dynamic manifest now use the current approved digest. Static offline HTML contains only public fallback references. Revalidate all art and omit a colored badge. Six isolated configuration.test_branding tests and production frontend build passed. Retain current artwork on upgrade. Reload the shell after a rollback.

## JO-124-05 and integration

Use a checked browser subscription and the current signing public key. The endpoint comparison is scoped to the signed-in account. A confirmed test targets one owned registration or explicitly all active devices. Historical all-device requests still work. The account lock serializes claims, rate limits and retries. Push decisions now include a safe creation-time filter reason. Older rows without evidence remain unknown. The worker records a single replaceable health observation. Credential and transport failures remain redacted. A transient DNS failure retries without disabling a registration. Unsafe addresses still fail closed.

The installed pre-upgrade check found an active approved logo, available signing and encryption material, a synchronized clock, completed activation and a successful scheduler pass. The signing subject was the reserved default. No device, regular opt-in, historical inbox event or queue attempt was present. Nothing establishes Chrome enrollment or provider rejection. Keep the default until an operator supplies a reachable public contact. No provider traffic or physical tests.

### Reproduction and regression

Use isolated PostgreSQL 18 with `pg_virtualenv -v 18` and development settings. Tests inject a resolver and transport.

- `python backend/manage.py test customers files equipment foundation projects workflows service configuration notifications credentials finance --noinput` passed 262. The sorted core test modules in two halves passed 68 and 86. After further coverage, `manage.py test notifications projects.test_renewals` passed 75 and `manage.py test finance` passed 21. These overlap earlier runs. New tests include real workflow task and scheduled reminders, encrypted Apple and FCM address fixtures, expired worker leases, DNS outage, wait and restriction release, distinct drafts and changed coverage.
- `python backend/manage.py check` and `makemigrations --check --dry-run` passed. `bash scripts/test-stage9-upgrade.sh previous` and `fresh` verified migrations, object integrity, grants, application and worker identities twice each. The previous fixture stopped after projects 0011, then completed the upgrade. The queued delivery stayed unattempted and encrypted device, branding, choices, pending follow-up, source claim, receipt and ledger survived. `bash scripts/test-finance-upgrade.sh` passed interruption and repeat. `bash scripts/test-setup.sh` passed empty production setup. These are disposable installer component tests, not a second live host.
- `npm --prefix frontend run build`, `node frontend/tests/push-worker.mjs`, `bash -n install.sh` and `python3 scripts/test_release.py` passed (10 release tests). Build retains existing bundle size and directive warnings.
- `bash scripts/browser.sh --browser=chromium notification-settings.spec.ts notification-center.spec.ts notifications.spec.ts finance.spec.ts website-registry.spec.ts owner16.spec.ts field.spec.ts` passed 22 after preventing a zero-second timer stop. WebKit first passed 20 of 22. Wait for the Service list to settle and bound browser lookups during sign-out. The WebKit field and settings rerun passed all 8, including deep-link restoration after sign-in. Session-specific captures of synthetic data inspected at 320, 390, 430, 440, landscape, tablet and desktop with light/dark and enlarged text. Display and click events in the worker harness are simulated.
- Final finance and notification settings reruns passed in both engines, including recovery of a lost draft response with subsequent edits preserved. The additional browser setup test initially omitted the requirements field from its mock. After correcting that fixture the test passed in Chromium and WebKit using `notification-settings.spec.ts -g "setup distinguishes"`. Covers iPhone browser tab, insecure context, missing or waiting service worker, stale key and dismissed permission. All 23 distinct cases passed per engine across the runs.
- Final source checks passed. Compare the published tag, main, installed revision, migration check, audit chain, worker observation, public shell and icon responses before device acceptance. Keep real push tests owner-triggered.
