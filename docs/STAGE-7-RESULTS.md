# Stage 7 offline qualification · 2026-12-20 UTC

**Keep the current conservative match rule and next-business-day default for the next round of testing.** The phone requirement held legitimate new prospects and contact inquiries. An earlier service deadline moved more work past its deadline in a simulated Friday burst. No policy was changed.

## Delivery results

Each policy received the same 10,000 Gmail-style additions across five shuffled passes over 2,000 message IDs. Each pass had 118 history pages. The inbox discarded 8,000 repeated IDs. Of 1,100 valid form messages, 100 repeated a request under a different message ID. These runs used 1,000 distinct requests per policy. No run created an unintended work order, changed a relationship, duplicated a business record or lost an accepted follow-up.

| Policy | Auto-routed requests | New Prospects | Opportunities | Tickets | Review items | Reviews per 100 deliveries | Verified ledger entries |
|---|---:|---:|---:|---:|---:|---:|---:|
| Current | 300 | 100 | 200 | 100 | 900 | 9 | 1,900 |
| Also require stored phone match | 100 | 0 | 0 | 100 | 1,200 | 12 | 1,400 |
| Review every form | 0 | 0 | 0 | 0 | 1,300 | 13 | 1,000 |

False associations and duplicate creations each measured 0/300 and 0/100 under the first two policies. Review-first accepted no requests, so neither ratio applies. The labels represent deliberately difficult examples. They do not estimate frequency, accuracy or conversion in actual mail.

Under current routing, 700 forms needed review, 100 messages were malformed and 100 ordinary messages remained unmatched. This is 45 review items per 100 unique messages. The simulator matched 100 replies to an original by account, thread and customer email. Both stricter policies left those replies unmatched because they held the original. All policies suppressed automation on 600 ignored, spam, bounce, automatic, sent or draft fixtures.

### Reproducing an example

Fixture IDs equal 100 times the zero-based cohort plus the one-based position in `LABELS`. Cohort zero contains project message 1, service 2, qualified contact 3 and repeated project 4. Service and qualified contact belong to the same existing Client. Message 1 creates a separate Prospect. Reply 14 threads with 1. IDs 5–11 cover unqualified, forwarded, restricted, shared, conflicting, claimed existing and archived cases. ID 12 is malformed. The standalone fictional day test also sends a service request from the new Prospect, changes opportunity and ticket status and explicitly reassigns the Prospect to Client before replay.

The harness uses four concurrent workers, competing claims, a rolled-back transaction and a reconnect after commit. It rejects incomplete pagination and stale checkpoints. Service message 2 retries after one and two simulated ticks. The script uses real PostgreSQL and Django intake, linkage, audit and follow-up logic. The inbox tables, routing alternatives, transport metadata, retry clock and reply matching exist only in the experiment. Fixture bodies stay in memory. Replacing a worker does not demonstrate recovery from loss of the entire transport.

## Queue experiment

One fictional operator works weekdays 09:00–17:00 Eastern. Up to 250 arrival slots occur each Friday, one minute apart starting March 6, 2026 at 09:00. A first action costs two staffed minutes. Manual review adds another two. The clock includes weekends and the spring daylight transition. Earliest deadline goes first among available items. The alternative gives Service items at every fourth slot a two-hour deadline. All other deadlines remain one business day. Arrival slots and urgency stay fixed across policies. Threaded replies skip the queue.

| Routing | Timing | Steps | Late starts | Total overdue minutes |
|---|---|---:|---:|---:|
| Current | Default | 2,100 | 157 | 6,359 |
| Current | Priority | 2,100 | 171 | 6,882 |
| Stored phone | Default | 2,500 | 400 | 50,060 |
| Stored phone | Priority | 2,500 | 420 | 52,037 |
| Review-first | Default | 2,600 | 445 | 108,075 |
| Review-first | Priority | 2,600 | 472 | 111,232 |

All queues drained. The late counts measure modeled first actions after each scenario’s own deadline. These are capacity assumptions, separate from actual task persistence. They do not measure real staff performance. Minutes to first action below show median / 95th percentile / maximum queue age, rounded to the nearest minute.

| Routing and timing | Project | Service | Contact | Mail |
|---|---|---|---|---|
| Current default | 290 / 4367 / 4427 | 270 / 4365 / 4424 | 290 / 4354 / 4393 | 265 / 4371 / 4428 |
| Current priority | 360 / 4374 / 4427 | 261 / 4362 / 4425 | 4151 / 4364 / 4401 | 334 / 4375 / 4428 |
| Phone default | 339 / 4511 / 4537 | 327 / 4506 / 5517 | 350 / 4468 / 5451 | 4180 / 4506 / 5514 |
| Phone priority | 4240 / 4515 / 4541 | 300 / 4502 / 5517 | 4231 / 4486 / 5451 | 4253 / 4514 / 5514 |
| Review-first default | 2271 / 4557 / 5541 | 345 / 4548 / 5547 | 4158 / 4512 / 5544 | 4212 / 4551 / 5547 |
| Review-first priority | 4266 / 5521 / 5541 | 321 / 4547 / 5547 | 4256 / 4526 / 5544 | 4278 / 5461 / 5547 |

### Extra coverage sensitivity check

Adding a second operator on Fridays from 09:00 to 11:00 reduced modeled late starts to zero for both current-policy timing options. Default median Service wait fell from 270 to 149 minutes. The 95th percentile still reached 4,244 minutes because some work waited until Monday. This result depends on arrival rate, staffing and handling time. Test a Friday backlog warning and a range of handling times before proposing a staffing or workflow change.

## Evidence and limits

The fictional day checks a validated attachment, a shared address, altered attachment conflict and unchanged operator edits on replay. The order exercise verifies that provider references alone cannot authorize work. A test double simulates item coverage, refusal, cancellation and revocation. The application checks expiry, customer, order and revision, then rejects revoked permission at start. Replayed completion leaves one completion event and a single billing task. Old invoice references are excluded and an uncertain association requires review. Repeated invoice candidates compare equal in memory. Billing stays pending after closure. Durable invoice reconciliation and independent verification of signature and quote details still need actual contracts.

No external connections, mailbox reads, live credentials, provider writes or setup changes were used. Future work includes the application inbox and authorized review surface, protected originals, manual thread corrections, expired history recovery, lost authorization and storage failure, real producer authentication, independently verified authority and billing reconciliation. Physical-device and combined workflow review remain open.

## Reproduction

Use the dedicated development VM with the project virtual environment. Run clusters sequentially. Revision `266b18d` supplied the three baseline runs. Revision `bc83e0e` reran current routing with the extra coverage option and reproduced both original timing results. The same commands on the latest checkout include both coverage options. Seed `71219`, policy revision `v1`, cohorts 0–99. Service deadlines are checked against the actual creation timestamp in Eastern time. Only the queue model uses a virtual calendar.

```bash
source .venv/bin/activate
for size in 2 100; do
  for policy in current phone review; do
    pg_virtualenv -v 18 bash scripts/test-integration-deliveries.sh "$policy" "$size" || exit 1
  done
done
pg_virtualenv -v 18 bash scripts/test.sh
ruff check backend/service/test_integration_day.py scripts/integration_deliveries.py
ruff format --check backend/service/test_integration_day.py scripts/integration_deliveries.py
shellcheck scripts/test-integration-deliveries.sh
```

The 200-delivery checks passed for all three policies after correcting a test expectation. The existing customer audit writer increments a profile revision when an opportunity is added. An initial simultaneous launch collided on a disposable database port. Sequential runs passed. The expanded backend suite passed all 126 tests with no migration drift. Ruff and ShellCheck passed. This test-only increment changed no runtime behavior, frontend, installer or database migrations.
