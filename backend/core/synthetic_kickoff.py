"""Opt-in development workflow. Never emits a verified business event."""

from datetime import datetime

from django.utils.timezone import now
from foundation.policy import Conflict
from projects import api as projects
from projects.models import Project
from workflows import engine, rules
from workflows.models import Signal

from . import evidence_trial as trial
from . import kickoff
from .inbox import digest, reveal, store
from .models import WebsiteGate

DOMAIN = "jo7-02.example.org"
ACTIVE = kickoff.SYNTHETIC
EVENT = "Synthetic website kickoff"
EARLY = ("New Inquiry", "Consultation", "Scope Development", "Quote Sent")


def plan():
    rows = []
    for key, title, condition in (
        ("domain", "Plan domain registration", "Needs domain"),
        ("hosting", "Plan hosting setup", "Needs hosting"),
        ("preview", "Prepare first website preview", "Always"),
    ):
        rows.append(
            {
                "key": key,
                "title": f"JO7-02 test · {title}",
                "condition": condition,
                "type": "Action",
                "party": "Operator",
                "criteria": "Manual",
                "priority": "High",
                "unit": "Hours" if key == "preview" else "Immediately",
                "amount": 72 if key == "preview" else 0,
                "anchor": "Event",
            }
        )
    return rules.validate(
        {
            "name": "JO7-02 synthetic kickoff v1",
            "module": "Projects",
            "category": "Website",
            "condition": "Static",
            "trigger": "Website release verified",
            "enabled": True,
            "rows": rows,
        }
    )


def token(record, proof):
    if not proof or record.stage not in (*EARLY, "Agreement Pending"):
        return None
    if proof["quote"]["state"] not in ("sent", "draft") and not proof.get("accepted"):
        return None
    if (
        Project.objects.filter(origin=record).exists()
        or record.customer.sites.filter(domain=DOMAIN).exists()
    ):
        return None
    return digest(
        str(record.pk) + str(record.customer.version) + ":".join(proof["snapshots"])
    )


def enable(record, actor, revision, reason):
    from .provider_sync import configuration

    if (
        not trial.fixture(record)
        or WebsiteGate.objects.filter(opportunity=record).exists()
    ):
        raise Conflict("Review this opportunity and its workflow.")
    configs = [configuration(name) for name in ("inkvoice", "docuseal")]
    streams = [cfg[1] for cfg in configs if cfg]
    proof = {}
    trial.progress(
        record, trial.active_links(record), {s.pk for s in streams}, proof=proof
    )
    if not revision or revision != token(record, proof):
        raise Conflict(
            "Evidence changed. Reload the opportunity before enabling kickoff."
        )
    base = proof["base"]
    quote, invoice, submission = base["keys"]
    scope = kickoff.Scope(
        quote,
        base["revision"],
        invoice,
        submission,
        base["customer"],
        trial.JOB,
        (("signer", base["party"]),),
        40000,
        20000,
        "Static",
        False,
        False,
        "eligible",
    )
    gate = kickoff.bind(
        actor,
        record,
        *streams,
        scope,
        synthetic={"baseline": base, "plan": plan(), "domain": DOMAIN},
    )
    engine.log(
        actor,
        "workflow.synthetic_enabled",
        gate.pk,
        reason=reason,
        opportunity=str(record.pk),
    )


def emit(project, actor, gate, definition):
    context = {**engine.context(project), "domain": False, "hosting": False}
    signal = Signal.objects.create(
        project=project,
        actor=actor,
        name=EVENT,
        origin="Synthetic test",
        token=f"synthetic:{gate.pk}",
        occurred=gate.eligible,
        processed=now(),
        context=context,
        recipes=[],
        chain=[],
    )
    engine.log(
        actor,
        "workflow.event",
        signal.pk,
        project,
        event=EVENT,
        origin=signal.origin,
        occurred=signal.occurred,
    )
    for row in rules.plan(definition, context, signal.occurred, now()):
        engine.generate(signal, None, row, actor, "synthetic:" + row["config"]["key"])
    return signal


def process(gate, actor, settings):
    from .website_workflow import advance, stop

    record = gate.opportunity
    proof = {}
    message = trial.progress(
        record,
        trial.active_links(record),
        {gate.billing_id, gate.signing_id},
        proof=proof,
    )
    if (
        not proof
        or proof["base"] != settings["baseline"]
        or settings["domain"] != DOMAIN
    ):
        stop(gate, actor, "Review synthetic evidence")
        return
    if gate.signal_id:
        if not current(gate, proof):
            stop(gate, actor, "Synthetic kickoff on hold · review changes")
            return
        gate.observed = proof["checked"]
        gate.version += 1
        gate.save(update_fields=["observed", "version"])
        return
    if (
        record.stage not in (*EARLY, "Agreement Pending")
        or Project.objects.filter(origin=record).exists()
        or record.customer.sites.filter(domain=DOMAIN).exists()
    ):
        stop(gate, actor, "Review existing project, website or opportunity stage")
        return
    if (
        record.stage in EARLY
        and proof["quote"]["state"] == "sent"
        and record.stage != "Quote Sent"
    ):
        advance(gate, actor, "Quote Sent")
    if record.stage in EARLY and proof.get("accepted"):
        advance(gate, actor, "Agreement Pending")
    if not proof.get("passed") or record.stage != "Agreement Pending":
        stop(gate, actor, (message or "Review synthetic evidence")[:100])
        return
    before = gate.state
    gate.paid = max(
        datetime.fromisoformat(t) for t in proof["invoice"]["paymentTimes"].values()
    )
    gate.eligible = max(
        gate.paid,
        datetime.fromisoformat(proof["quote"]["updated"]),
        datetime.fromisoformat(proof["agreement"]["signedAt"]),
    )
    gate.observed = proof["checked"]
    gate.snapshot = store(
        gate.signing,
        actor,
        f"synthetic:{gate.pk}",
        str(gate.pk),
        "Synthetic kickoff",
        {"summary": ACTIVE, "snapshots": proof["snapshots"]},
        "Archived",
    )
    advance(gate, actor, "Accepted")
    projects.change(
        {
            "name": "JO7-02 Static website · Synthetic",
            "customer": str(record.customer_id),
            "kind": "Website",
            "status": "Planning",
            "origin": str(record.pk),
            "confirmed": True,
            "domain": DOMAIN,
            "siteName": "JO7-02 test",
            "platform": "Static",
            "scope": trial.JOB,
            "milestones": [],
        },
        actor,
        "create",
        synthetic=True,
    )
    project = Project.objects.get(origin=record)
    gate.signal = emit(project, actor, gate, settings["plan"])
    gate.state = ACTIVE
    kickoff.save(gate, actor, before)


def current(gate, proof):
    record = gate.opportunity
    project = gate.signal.project
    prior = reveal(gate.snapshot, gate.snapshot.original)
    return not (
        gate.state != ACTIVE
        or record.stage != "Accepted"
        or not proof.get("passed")
        or prior["snapshots"] != proof["snapshots"]
        or not engine.allowed(project)
        or project.status == "On hold"
        or project.origin_id != record.pk
        or project.customer_id != record.customer_id
        or not project.site_id
        or project.site.domain != DOMAIN
        or project.site.customer_id != record.customer_id
        or engine.context(project)["platform"] != "Static"
        or project.details.get("scope") != trial.JOB
    )


def task_current(signal):
    """Recheck the local observations inside the task transaction."""
    from .provider_sync import configuration

    gate = WebsiteGate.objects.filter(
        signal=signal, state=ACTIVE, observed__gte=now() - kickoff.FRESH
    ).first()
    if not gate:
        return False
    configs = [configuration(name) for name in ("inkvoice", "docuseal")]
    if any(
        not cfg or cfg[1].pk != key
        for cfg, key in zip(configs, (gate.billing_id, gate.signing_id), strict=True)
    ):
        return False
    proof = {}
    trial.progress(
        gate.opportunity,
        trial.active_links(gate.opportunity),
        {gate.billing_id, gate.signing_id},
        proof=proof,
    )
    return current(gate, proof)
