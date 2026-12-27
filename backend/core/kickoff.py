"""Website gate over normalized evidence. No HTTP input or live provider decoder."""

import json
from base64 import b64encode
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from hashlib import sha256

from django.db import transaction
from django.utils.timezone import now
from files.storage import lock
from foundation.policy import can_operate, expect_version, require_new_business
from projects.models import Project
from rest_framework.exceptions import PermissionDenied
from workflows import engine
from workflows.models import Task
from workflows.rules import FINAL, require

from .inbox import digest, protect, reveal, store
from .models import WebsiteGate
from .provider_contracts import eligibility

READY = "Ready to start project"
RELEASED = "Released"
FRESH = timedelta(minutes=5)


@dataclass(frozen=True)
class Scope:
    quote: str
    revision: str
    deposit: str
    submission: str
    customer_ref: str
    scope: str
    parties: tuple[tuple[str, str], ...]
    total: int
    required: int
    platform: str
    domain_owned: bool
    hosting_owned: bool
    anchor: str


@dataclass(frozen=True)
class Fact:
    """One targeted read after authentication, never an event payload."""

    account: str
    external_id: str
    created: datetime
    scope: str
    state: str
    occurred: datetime | None
    customer_ref: str = ""
    revision: str = ""
    currency: str = ""
    cents: int = 0
    applied: tuple[tuple[str, int], ...] = ()
    parties: tuple[tuple[str, str], ...] = ()
    authenticated: bool = False
    precise: bool = False
    customer_accepted: bool = False


def check_actor(actor, opportunity):
    if not can_operate(actor):
        raise PermissionDenied()
    require_new_business(opportunity.customer)
    require(not opportunity.archived)


@transaction.atomic
def bind(actor, opportunity, billing, signing, scope, *, synthetic=None):
    lock()
    opportunity.refresh_from_db()
    check_actor(actor, opportunity)
    require(
        billing.provider == "inkvoice"
        and signing.provider == "docuseal"
        and billing.activation
        and signing.activation
    )
    require(
        scope.anchor in ("paid", "eligible")
        and type(scope.domain_owned) is bool
        and type(scope.hosting_owned) is bool
    )
    require(
        type(scope.required) is int
        and type(scope.total) is int
        and 0 < scope.required <= scope.total
    )
    require(
        scope.parties
        and len(dict(scope.parties)) == len(scope.parties)
        and all(role and party for role, party in scope.parties)
    )
    require(
        all(
            isinstance(s, str) and s.strip()
            for s in (
                scope.quote,
                scope.deposit,
                scope.submission,
                scope.customer_ref,
                scope.scope,
                scope.platform,
                scope.revision,
            )
        )
    )
    gate = WebsiteGate(
        opportunity=opportunity,
        billing=billing,
        signing=signing,
        quote=digest(f"{billing.pk}:{scope.quote}"),
        deposit=digest(f"{billing.pk}:{scope.deposit}"),
        submission=digest(f"{signing.pk}:{scope.submission}"),
    )
    binding = dict(asdict(scope), customer=str(opportunity.customer_id))
    if synthetic:
        binding["synthetic"] = synthetic
    gate.binding = protect(gate, binding, "scope")
    gate.save(force_insert=True)
    engine.log(
        actor,
        "workflow.bound",
        gate.pk,
        opportunity=str(opportunity.pk),
        binding=sha256(gate.binding).hexdigest(),
    )
    return gate


def valid_time(fact):
    return (
        isinstance(fact.occurred, datetime)
        and fact.occurred.utcoffset() is not None
        and fact.created <= fact.occurred <= now()
    )


def source_matches(stream, key, fact):
    return (
        eligibility(
            stream.provider,
            activation=stream.eligible_from,
            created=fact.created,
            authenticated=fact.authenticated,
            trusted_creation=fact.precise,
            matched=fact.account == str(stream.account) and fact.external_id == key,
        )
        == "eligible"
    )


def billing_matches(scope, fact):
    return (
        fact.customer_ref == scope["customer_ref"]
        and fact.currency == "USD"
        and type(fact.cents) is int
    )


def acceptance_matches(scope, quote):
    return (
        quote.revision == scope["revision"]
        and quote.cents == scope["total"]
        and quote.state == "accepted"
        and quote.customer_accepted is True
    )


def verified_quote(gate, scope, quote):
    return (
        source_matches(gate.billing, scope["quote"], quote)
        and valid_time(quote)
        and quote.scope == scope["scope"]
        and billing_matches(scope, quote)
        and acceptance_matches(scope, quote)
    )


def assess(gate, scope, facts, document, audit):
    if len(facts) != 3:
        return "Verification incomplete", None
    for stream, key, fact in zip(
        (gate.billing, gate.billing, gate.signing),
        ("quote", "deposit", "submission"),
        facts,
        strict=True,
    ):
        if not source_matches(stream, scope[key], fact):
            return "Verify source, identity and activation", None
    if any(fact.created > now() or fact.scope != scope["scope"] for fact in facts):
        return "Review approved scope", None
    quote, invoice, agreement = facts
    if not all(billing_matches(scope, f) for f in (quote, invoice)):
        return "Review customer or currency", None
    if not acceptance_matches(scope, quote):
        return "Verify current quote revision and customer acceptance", None
    payments = invoice.applied
    if (
        invoice.state != "paid"
        or invoice.cents != scope["required"]
        or not payments
        or len(dict(payments)) != len(payments)
        or not all(
            key and type(amount) is int and amount > 0 for key, amount in payments
        )
        or sum(amount for _, amount in payments) != scope["required"]
    ):
        return "Review designated deposit and applied payments", None
    if agreement.state != "completed" or sorted(agreement.parties) != sorted(
        map(tuple, scope["parties"])
    ):
        return "Verify submission and required signers", None
    if not all(valid_time(f) for f in facts):
        return "Verify effective times", None
    if not all(
        isinstance(file, bytes) and 0 < len(file) <= 8 * 1024 * 1024
        for file in (document, audit)
    ):
        return "Awaiting signed document and audit evidence", None
    return READY, max(f.occurred for f in facts)


def hold(gate, actor):
    if not gate.signal_id:
        return
    for task in Task.objects.filter(signal=gate.signal).exclude(
        state__in=[*FINAL, "On hold"]
    ):
        before = engine.state(task)
        task.state = "On hold"
        engine.update(
            task,
            actor,
            before,
            gate.state,
            "workflow.evidence_hold"
            if gate.signal.origin == "Synthetic test"
            else "workflow.changed",
        )


def release(gate, actor, scope):
    projects = list(
        Project.objects.filter(origin=gate.opportunity).select_related("site")[:2]
    )
    if not projects:
        gate.state = (
            READY
            if gate.opportunity.stage in ("Accepted", "Converted")
            else "Review opportunity stage before project conversion"
        )
        return
    project = projects[0]
    if (
        len(projects) != 1
        or not engine.allowed(project)
        or project.status == "On hold"
        or not project.site_id
        or project.customer_id != gate.opportunity.customer_id
        or project.site.customer_id != project.customer_id
        or engine.context(project)["platform"] != scope["platform"]
        or project.details.get("scope") != scope["scope"]
        or gate.opportunity.stage not in ("Accepted", "Converted")
    ):
        gate.state = "Review project, platform and scope"
        hold(gate, actor)
        return
    if gate.signal_id:
        if gate.state != RELEASED or gate.signal.project_id != project.pk:
            gate.state = "Review prior release before resuming"
            hold(gate, actor)
        return
    at = gate.paid if scope["anchor"] == "paid" else gate.eligible
    event = engine.VerifiedEvent(
        "Jasper One", str(gate.pk), "Website release verified", at
    )
    ctx = {
        **engine.context(project),
        "domain": scope["domain_owned"],
        "hosting": scope["hosting_owned"],
    }
    recipes = [
        r
        for r in engine.latest()
        if r.spec["enabled"] and engine.applies(r.spec, event.kind, ctx)
    ]
    if not recipes or any(
        row["type"] != "Action" or row["criteria"] != "Manual"
        for r in recipes
        for row in r.spec["rows"]
    ):
        gate.state = "Review website release workflow configuration"
        return
    signal = engine.ingest_verified(
        project,
        actor,
        event,
        {"domain": scope["domain_owned"], "hosting": scope["hosting_owned"]},
    )
    require(signal.recipes, "Configure a website release workflow first.")
    # Roll back the release and its evidence together on workflow failure.
    engine.process(signal)
    gate.signal = signal
    gate.state = RELEASED


def save(gate, actor, before):
    gate.version += 1
    gate.save(
        update_fields=[
            "state",
            "paid",
            "observed",
            "eligible",
            "version",
            "signal",
            "snapshot",
        ]
    )
    engine.log(
        actor,
        "workflow.verification",
        gate.pk,
        gate.signal.project if gate.signal_id else None,
        previous=before,
        state=gate.state,
        version=gate.version,
        evidence=str(gate.snapshot_id),
        paid=gate.paid,
        eligible=gate.eligible,
    )


@transaction.atomic
def reconcile(
    gate_id, actor, version, facts, document=None, audit=None, *, observed=None
):
    """Call after reads outside transaction. Stale poll results must be refetched."""
    lock()
    gate = WebsiteGate.objects.select_for_update().get(pk=gate_id)
    check_actor(actor, gate.opportunity)
    expect_version(gate.version, version)
    before = gate.state
    scope = reveal(gate, gate.binding, "scope")
    require("synthetic" not in scope)
    state, eligible = assess(gate, scope, facts, document, audit)
    if str(gate.opportunity.customer_id) != scope["customer"]:
        state, eligible = "Review customer mapping", None
    evidence = {"summary": state, "binding": sha256(bytes(gate.binding)).hexdigest()}
    if state not in (
        "Verify source, identity and activation",
        "Verification incomplete",
        "Review customer mapping",
    ):
        evidence["facts"] = json.loads(
            json.dumps([asdict(f) for f in facts], default=str)
        )
    if eligible:
        for name, file in (("signed", document), ("audit", audit)):
            evidence[name] = {
                "content": b64encode(file).decode(),
                "sha256": sha256(file).hexdigest(),
            }
    fingerprint = digest(json.dumps(evidence, sort_keys=True))
    prior = gate.snapshot_id
    gate.snapshot = store(
        gate.signing,
        actor,
        f"gate:{gate.pk}:{fingerprint}",
        str(gate.pk),
        "Verification",
        evidence,
        "Archived",
    )
    previous_check = gate.observed
    gate.observed = observed or now()
    if before == RELEASED and gate.signal_id and eligible and prior != gate.snapshot_id:
        state, eligible = "Review changed evidence before resuming", None
    if eligible:
        if not gate.signal_id:
            gate.eligible = eligible
            gate.paid = facts[1].occurred
        release(gate, actor, scope)
    else:
        gate.state = state
        hold(gate, actor)
    if before != gate.state or prior != gate.snapshot_id:
        save(gate, actor, before)
    elif previous_check != gate.observed:
        # An unchanged poll renews freshness without duplicating history.
        gate.version += 1
        gate.save(update_fields=["observed", "version"])
    return gate


@transaction.atomic
def project_changed(project, actor):
    if not project.origin_id:
        return
    lock()
    gate = (
        WebsiteGate.objects.select_for_update()
        .filter(opportunity_id=project.origin_id, state__in=[READY, RELEASED])
        .first()
    )
    if not gate:
        return
    before = gate.state
    scope = reveal(gate, gate.binding, "scope")
    data = reveal(gate.snapshot, gate.snapshot.original)
    if (
        gate.observed < now() - FRESH
        or scope["customer"] != str(project.customer_id)
        or data["binding"] != sha256(bytes(gate.binding)).hexdigest()
    ):
        gate.state = "Refresh verification before release"
        hold(gate, actor)
    else:
        release(gate, actor, scope)
    if gate.state != before:
        save(gate, actor, before)


SYNTHETIC = "Synthetic kickoff complete"


def attention():
    rows = (
        WebsiteGate.objects.exclude(
            state__in=(RELEASED, SYNTHETIC), observed__gte=now() - FRESH
        )
        .filter(opportunity__archived=False)
        .exclude(opportunity__customer__status__in=["Archived", "Do Not Engage"])
        .select_related("opportunity")
    )
    return [
        {
            "id": g.opportunity_id,
            "customer": g.opportunity.customer_id,
            "name": g.opportunity.name,
            "state": "Refresh verification before release"
            if g.state in (READY, RELEASED, SYNTHETIC) and g.observed < now() - FRESH
            else g.state,
        }
        for g in rows.order_by("observed", "id")[:12]
    ]


def require_current(signal):
    if signal.origin == "Synthetic test":
        from .synthetic_kickoff import task_current

        require(
            task_current(signal),
            "Test evidence is stale or on hold. Review the opportunity.",
        )
        return
    require(
        WebsiteGate.objects.filter(
            signal=signal,
            state=RELEASED,
            observed__gte=now() - FRESH,
        ).exists(),
        "Website authorization is stale or on hold. Review evidence first.",
    )
