"""Synthetic development rehearsal. Never issue qualifications or release work."""

import json
import re
from base64 import b64decode, b64encode
from datetime import datetime
from hashlib import sha256
from http.client import HTTPException
from .provider_https import ProviderHTTPS as HTTPSConnection
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit

from customers.models import Opportunity
from django.utils.timezone import now
from django.views.decorators.debug import sensitive_variables
from files.storage import render
from rest_framework.exceptions import ValidationError

from . import connections, kickoff
from .inbox import digest, reveal, store
from .models import BillingSync, InboxItem, ProviderLink

JOB = "JO7-02 Static website"
TITLE = "Scope of Work - " + JOB
EMAIL = "taylor.jo7-02@example.com"
LIMIT = 8 << 20


def fixture(record):
    return legacy(record) or (
        isinstance(record, Opportunity)
        and not record.archived
        and record.customer.email.casefold().endswith("@example.test")
    )


def legacy(record):
    return (
        isinstance(record, Opportunity)
        and not record.archived
        and record.name.casefold() == JOB.casefold()
        and record.customer.email.casefold() == "jo7-02@example.com"
        and record.customer.contact_set.filter(
            archived=False, person__name="Taylor Example", person__email__iexact=EMAIL
        ).exists()
    )


def checkpoint(target, step):
    item = InboxItem.objects.filter(thread=digest(f"trial:{target}"), kind=step).first()
    return reveal(item, item.original) if item else None


def save(stream, actor, target, step, values):
    thread = f"trial:{target}"
    return store(
        stream,
        actor,
        thread + step,
        thread,
        step,
        dict(summary=step, **values),
        "Archived",
    )


@sensitive_variables()
def download(url):
    host = connections.destination("docuseal")
    if (
        not isinstance(url, str)
        or len(url) > 4096
        or not url.isascii()
        or not url.isprintable()
    ):
        raise ValueError
    parsed = urlsplit(url)
    path = parsed.path
    if (
        url != "https://" + host + path
        or not re.fullmatch(r"/(?:file|blobs_proxy)/[\w.=-]+/[^/]+", path)
        or any(x in unquote(path).split("/") for x in (".", ".."))
        or unquote(path).count("/") != 3
        or "\\" in unquote(path)
        or "%" in unquote(path)
        or not unquote(path).isprintable()
    ):
        raise ValueError
    conn = HTTPSConnection(host, timeout=6)
    try:
        conn.request("GET", path)
        res = conn.getresponse()
        if (
            res.status != 200
            or res.getheader("Content-Type", "").partition(";")[0].lower()
            != "application/pdf"
        ):
            raise ValueError
        data = res.read(LIMIT + 1)
        if len(data) > LIMIT or not data.startswith(b"%PDF-"):
            raise ValueError
        render(data, "PDF")
        return data
    finally:
        conn.close()


def signer(row, record):
    people = row.get("submitters")
    if (
        not isinstance(people, list)
        or len(people) != 1
        or not isinstance(people[0], dict)
    ):
        return None
    person = people[0]
    email = str(person.get("email")).casefold()
    if legacy(record):
        if person.get("name") != "Taylor Example" or email != EMAIL:
            return None
    elif not (
        fixture(record)
        and email.endswith("@example.test")
        and person.get("name")
        and record.customer.contact_set.filter(
            archived=False, person__name=person["name"], person__email__iexact=email
        ).exists()
    ):
        return None
    return digest(
        json.dumps([person["id"], person.get("role"), email, person.get("created_at")])
    )


def acceptance(record, facts):
    return (
        facts.get("documentTitle", "").casefold()
        == ("Project Acceptance - " + record.name).casefold()
    )


def closeout_link(record, link):
    from .provider_sync import binding

    data = binding(link)
    if data["purpose"] == "balance":
        return True
    if data["purpose"] != "agreement":
        return False
    if not link.snapshot_id:
        # Discovery precedes the detail read by one worker cycle. A known
        # acceptance can wait for that read without displacing the original scope.
        if not data.get("automatic") or not data.get("evidence"):
            return False
        item = InboxItem.objects.filter(
            pk=data["evidence"], stream=link.stream, kind="Discovery"
        ).first()
        if not item:
            return False
        source = reveal(item, item.original)
        return (
            source.get("key") == data["key"]
            and source.get("kind") == "submission"
            and acceptance(record, source)
        )
    return acceptance(record, reveal(link.snapshot, link.snapshot.original)["facts"])


@sensitive_variables()
def submission(job, row, facts, fetch, record):
    from .provider_sync import timestamp

    facts["party"] = signer(row, record)
    if facts["party"] and not legacy(record):
        person = row["submitters"][0]
        facts["contact"] = digest(
            json.dumps([person["name"], person["email"].casefold()])
        )
    if facts["state"] != "completed" or not facts["party"]:
        return
    base = checkpoint(job.target, "Trial drafts")
    final = acceptance(record, facts)
    if final:
        from projects.models import Project

        from .execution import enrollment

        project = Project.objects.filter(
            origin=record, archived=False, details__has_key="execution"
        ).first()
        if (
            not project
            or not enrollment(project)
            or not base
            or not base.get("contact")
            or facts.get("contact") != base["contact"]
            or str(job.pk) == base["submission"]
        ):
            return
    elif (
        not base
        or base["submission"] != str(job.pk)
        or base["party"] != facts["party"]
        or facts["documentTitle"] != base["title"]
    ):
        return
    try:
        issue = "Check the DocuSeal completion times."
        party = row["submitters"][0]
        completed = timestamp(row.get("completed_at"), False)
        if not (
            datetime.fromisoformat(facts["created"])
            <= timestamp(party.get("created_at"), False)
            <= timestamp(party.get("completed_at"), False)
            <= completed
            <= now()
        ):
            facts["captureIssue"] = issue
            return
        stamp = digest(
            json.dumps(
                [facts, completed.isoformat(), party["completed_at"]], sort_keys=True
            )
        )
        if job.snapshot_id:
            previous = reveal(job.snapshot, job.snapshot.original)["facts"]
            if previous.get("pdfStamp") == stamp:
                facts.update(signedAt=completed.isoformat(), pdfStamp=stamp)
                return
        archive = (
            checkpoint(job.pk, "Acceptance PDFs")
            if final
            else checkpoint(job.target, "Trial PDFs")
        )
        if archive:
            if archive["stamp"] == stamp:
                facts.update(signedAt=completed.isoformat(), pdfStamp=stamp)
            else:
                facts["captureIssue"] = (
                    "The completed submission differs from the archive."
                )
            return
        docs = row.get("documents") or party.get("documents")
        if (
            not isinstance(docs, list)
            or len(docs) != 1
            or not isinstance(docs[0], dict)
        ):
            return
        issue = "Waiting for a readable signed PDF from DocuSeal."
        pdf = download(docs[0].get("url"))
        issue = "Waiting for a readable audit PDF from DocuSeal."
        audit = download(row.get("audit_log_url"))
        if pdf == audit:
            facts["captureIssue"] = "DocuSeal returned identical files."
            return
        issue = "Rechecking DocuSeal after downloading both PDFs."
        again = fetch("submission")
        if (
            not isinstance(again, dict)
            or any(
                again.get(k) != row.get(k)
                for k in (
                    "id",
                    "status",
                    "updated_at",
                    "created_at",
                    "completed_at",
                    "archived_at",
                    "name",
                    "template",
                )
            )
            or signer(again, record) != facts["party"]
            or again["submitters"][0].get("status") != "completed"
            or again["submitters"][0].get("completed_at") != party.get("completed_at")
        ):
            return
        facts.update(signedAt=completed.isoformat(), pdfStamp=stamp)
        facts["_archive"] = {
            "acceptance": final,
            "stamp": stamp,
            "files": [
                {
                    "sha256": sha256(blob).hexdigest(),
                    "content": b64encode(blob).decode(),
                }
                for blob in (pdf, audit)
            ],
        }
    except (
        HTTPException,
        OSError,
        ValueError,
        ValidationError,
        connections.Unavailable,
    ):
        facts["captureIssue"] = issue


def progress(record, links, enabled, actor=None, *, proof=None):
    from .provider_sync import binding, valid_target

    if not fixture(record):
        return None
    if len(links) > 12:
        return "Review the number of linked test records."
    links = [link for link in links if not closeout_link(record, link)]
    if len(links) != 3:
        return "Waiting for exactly one quote, one invoice and one Scope of Work."
    rows = {}
    for link in links:
        data = binding(link)
        if (
            link.stream_id not in enabled
            or not data.get("automatic")
            or not valid_target(link, data)
            or link.problem
            or not link.snapshot_id
            or not link.checked
            or link.checked > now()
            or link.checked < now() - kickoff.FRESH
        ):
            return "Waiting for fresh automatic matches from both providers."
        observation = reveal(link.snapshot, link.snapshot.original)
        if observation.get("binding") != str(link.binding_id):
            return "Waiting for evidence from the current assignment."
        purpose = "invoice" if data["purpose"] == "deposit" else data["purpose"]
        rows[purpose] = (
            link,
            data,
            observation["facts"],
        )
    if set(rows) != {"quote", "invoice", "agreement"}:
        return "Review the three test document types."
    q, i, s = [rows[k][2] for k in ("quote", "invoice", "agreement")]
    original = legacy(record)
    if not original and rows["invoice"][1]["purpose"] != "deposit":
        return "Use one invoice line with the exact job title followed by [Deposit]."
    if not original and not any(
        digest(json.dumps([name, email.casefold()])) == s.get("contact")
        for name, email in record.customer.contact_set.filter(
            archived=False, person__email__iendswith="@example.test"
        ).values_list("person__name", "person__email")
    ):
        return "Verify the active test signer and refresh the scope."
    billing = rows["quote"][0].stream
    signing = rows["agreement"][0].stream
    if (
        rows["invoice"][0].stream != billing
        or not q.get("customer")
        or i.get("customer") != q["customer"]
        or not BillingSync.objects.filter(
            stream=billing,
            customer=record.customer,
            identity=q["customer"],
            problem="",
            pending="",
            checked__isnull=False,
        ).exists()
        or (original and (q.get("total") != 40000 or i.get("total") != 20000))
        or not 0 < i.get("total", 0) <= q.get("total", 0)
        or not q.get("revision")
        or not i.get("revision")
        or not s.get("party")
        or s.get("documentTitle", "").casefold()
        != ("Scope of Work - " + record.name).casefold()
    ):
        if not original:
            return "Check customer sync, quote and deposit totals, exact scope title and one active test signer."
        return "Check the synchronized customer, $400 quote, $200 invoice and Taylor Example scope."
    target = record.pk
    current = {
        "quote": str(rows["quote"][0].pk),
        "invoice": str(rows["invoice"][0].pk),
        "submission": str(rows["agreement"][0].pk),
        "keys": [rows[key][1]["key"] for key in ("quote", "invoice", "agreement")],
        "customer": q["customer"],
        "revision": q["revision"],
        "lines": i["revision"],
        "party": s["party"],
        "title": s["documentTitle"],
        "created": [f["created"] for f in (q, i, s)],
    }
    if not original:
        current.update(
            job=record.name, total=q["total"], required=i["total"], contact=s["contact"]
        )
    base = checkpoint(target, "Trial drafts")
    if not base:
        if (
            actor
            and q["state"] == i["state"] == "draft"
            and not i["applied"]
            and s["state"] == "pending"
        ):
            save(signing, actor, target, "Trial drafts", current)
            return "Drafts recorded. Mark the quote accepted."
        return "Waiting for both unpaid drafts and the pending scope."
    if any(base.get(k) != v for k, v in current.items()):
        return "Review changed test documents, line items or signer."
    snapshots = sorted(str(j.snapshot_id) for j in links)
    if proof is not None and not any(j.lease for j in links):
        proof.update(
            base=base,
            quote=q,
            invoice=i,
            agreement=s,
            snapshots=snapshots,
            checked=min(j.checked for j in links),
        )
    accepted = checkpoint(target, "Trial accepted")
    if accepted and (q["state"] != "accepted" or accepted["updated"] != q["updated"]):
        return "Review changed quote acceptance."
    if q["state"] != "accepted":
        return "Drafts recorded. Waiting for quote acceptance."
    if actor and not accepted:
        save(
            billing,
            actor,
            target,
            "Trial accepted",
            {"updated": q["updated"], "snapshot": str(rows["quote"][0].snapshot_id)},
        )
    if proof and accepted and accepted["snapshot"] == str(rows["quote"][0].snapshot_id):
        proof["accepted"] = True
    payments = i["applied"]
    times = i.get("paymentTimes", {})
    if not original:
        if (
            set(times) != set(payments)
            or any(v <= 0 for v in payments.values())
            or sum(payments.values()) > base["required"]
        ):
            return "Review changed or missing payment evidence."
        if s.get("captureIssue"):
            return s["captureIssue"]
        missing = []
        if i["state"] != "paid" or sum(payments.values()) != base["required"]:
            missing.append(
                f"deposit paid in full (${sum(payments.values()) / 100:.2f} of ${base['required'] / 100:.2f})"
            )
        if s["state"] != "completed" or not s.get("signedAt"):
            missing.append("signed scope and audit PDF")
        if missing:
            return "Quote accepted. Waiting for " + " and ".join(missing) + "."
    else:
        partial = checkpoint(target, "Trial partial")
        if not payments and not partial:
            return "Quote accepted. Mark the invoice as sent and record $100."
        if (
            set(times) != set(payments)
            or any(v != 10000 for v in payments.values())
            or (partial and times.get(partial["key"]) != partial["time"])
        ):
            return "Review changed or missing payment evidence."
        if not partial:
            if len(payments) != 1 or i["state"] != "partially_paid":
                return "Missing the separate $100 partial payment check."
            if not actor:
                return "Recording the first $100 payment."
            key = next(iter(times))
            save(
                billing,
                actor,
                target,
                "Trial partial",
                {"key": key, "time": times[key]},
            )
        if s["state"] != "completed":
            return "$100 recorded. Waiting for Taylor Example to sign."
        if s.get("captureIssue"):
            return s["captureIssue"]
        if not s.get("signedAt"):
            return "Signed. Waiting for completion times and both readable PDFs."
        if len(payments) == 1 and i["state"] == "partially_paid":
            return "Signed PDF and audit PDF archived. Record the second $100."
        if len(payments) != 2 or i["state"] != "paid":
            return "Review the two payments and paid invoice status."
    passed = checkpoint(target, "Trial passed")
    success = "Kickoff rehearsal passed. Both $100 payments and both PDFs verified."
    if not original:
        success = "Kickoff rehearsal passed. Deposit and both PDFs verified."
    if passed:
        if proof and passed["snapshots"] != snapshots and accepted:
            proof["restored"] = same_evidence(
                passed["snapshots"], links, accepted["snapshot"]
            )
        if proof and proof.get("accepted") and passed["snapshots"] == snapshots:
            proof["passed"] = True
        return (
            success
            if passed["snapshots"] == snapshots
            else "Review evidence changed since verification."
        )
    if not actor:
        return "Checking the archived PDFs and kickoff conditions."
    archive = checkpoint(target, "Trial PDFs")
    if not archive or archive["stamp"] != s.get("pdfStamp"):
        return "Review missing or changed PDF evidence."
    files = []
    for entry in archive["files"]:
        blob = b64decode(entry["content"], validate=True)
        if sha256(blob).hexdigest() != entry["sha256"]:
            return "Review PDF integrity."
        files.append(blob)
    state = simulate(billing, signing, base, current, q, i, s, files)
    if state != kickoff.READY:
        return state
    save(signing, actor, target, "Trial passed", {"snapshots": snapshots})
    return success


@sensitive_variables()
def simulate(billing, signing, base, current, q, i, s, files):
    """Only this pure rehearsal assumes acceptance and invoice designation."""
    times = i["paymentTimes"]
    payments = i["applied"]
    scope = {
        "scope": base.get("job", JOB),
        "quote": base["keys"][0],
        "deposit": base["keys"][1],
        "submission": base["keys"][2],
        "revision": base["revision"],
        "customer_ref": base["customer"],
        "total": base.get("total", 40000),
        "required": base.get("required", 20000),
        "parties": ((s["party"], "signer"),),
    }

    def fact(stream, key, f, when, **kwargs):
        return kickoff.Fact(
            str(stream.account),
            key,
            datetime.fromisoformat(f["created"]),
            scope["scope"],
            f["state"],
            datetime.fromisoformat(when),
            authenticated=True,
            precise=True,
            **kwargs,
        )

    facts = (
        fact(
            billing,
            current["keys"][0],
            q,
            q["updated"],
            customer_ref=q["customer"],
            currency="USD",
            cents=q["total"],
            revision=q["revision"],
            customer_accepted=True,
        ),
        fact(
            billing,
            current["keys"][1],
            i,
            max(times.values(), key=datetime.fromisoformat),
            customer_ref=i["customer"],
            currency="USD",
            cents=i["total"],
            applied=tuple(payments.items()),
        ),
        fact(signing, current["keys"][2], s, s["signedAt"], parties=scope["parties"]),
    )
    state, _ = kickoff.assess(
        SimpleNamespace(billing=billing, signing=signing), scope, facts, *files
    )
    return state


def active_links(record):
    return list(
        ProviderLink.objects.filter(
            subject="opportunity", target=record.pk, active=True
        ).select_related("stream", "binding", "snapshot")[:13]
    )


def record_check(job, actor):
    from .provider_sync import configuration

    record = Opportunity.objects.get(pk=job.target)
    links = active_links(record)
    enabled = {cfg[1].pk for p in connections.PROVIDERS if (cfg := configuration(p))}
    progress(record, links, enabled, actor)


def same_evidence(ids, links, accepted):
    """A new read can restore the original facts. Never authorize a substitution."""
    if accepted not in ids or len(ids) != 3:
        return False
    original = InboxItem.objects.filter(pk__in=ids)
    facts = {}
    for item in original:
        data = reveal(item, item.original)
        facts[data["binding"]] = data["facts"]
    return len(facts) == 3 and all(
        facts.get(str(link.binding_id))
        == reveal(link.snapshot, link.snapshot.original)["facts"]
        for link in links
    )
