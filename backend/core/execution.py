"""Synthetic delivery and closeout. Called under the shared workflow writer lock."""

from foundation.policy import audit_reason
import json
from datetime import datetime

from django.utils.timezone import now
from foundation.policy import expect_version
from projects.api import changed
from workflows import engine, rules
from workflows.models import Signal, Task

from . import evidence_trial as trial
from . import kickoff, provider_sync, synthetic_kickoff
from .inbox import digest, reveal
from .models import WebsiteGate

FLAGS = {"change": "Change requested", "approval": "Approval pending"}


def enrollment(project):
    if not project.origin_id or project.archived:
        return None
    return WebsiteGate.objects.filter(
        opportunity_id=project.origin_id,
        opportunity__archived=False,
        opportunity__customer=project.customer,
        signal__project=project,
        signal__origin="Synthetic test",
        signal__name=rules.KICKOFF,
    ).first()


def blockers(state):
    return [label for key, label in FLAGS.items() if state.get(key)]


def transition(project, actor, state, status, reason):
    old = project.status
    project.details = {**project.details, "execution": state}
    project.status = status
    changed(
        project,
        actor,
        "updated",
        reason,
        before={"status": old},
        after={"status": status, "execution": state},
    )
    engine.log(
        actor,
        "workflow.execution",
        project.pk,
        project,
        reason,
        stage=status,
        previous=old,
        blocks=blockers(state),
    )


def stage(project, state):
    if blockers(state):
        return "On hold"
    tasks = Task.objects.filter(project=project)
    milestones = project.milestone_set.filter(removed=False)
    if (
        tasks.exists()
        and not tasks.exclude(state="Completed").exists()
        and not milestones.filter(actual=None).exists()
        and all(x["done"] for x in project.details.get("checklist", []))
    ):
        return "In review"
    if (
        tasks.filter(state__in=["Completed", "In progress"]).exists()
        or milestones.exclude(actual=None).exists()
        or project.status == "In progress"
    ):
        return "In progress"
    return "Planning"


def advance(project, actor, reason="Synthetic project progress", *, state=None):
    explicit = state is not None
    state = dict(state if explicit else project.details["execution"])
    status = stage(project, state)
    if not explicit and project.status == status:
        return
    if status == "In review":
        state.setdefault("review", now().isoformat())
    else:
        state.pop("review", None)
    transition(project, actor, state, status, reason)


def command(project, actor, data):
    expect_version(project.version, data.get("version"))
    gate = enrollment(project)
    rules.require(
        gate and data.get("confirmed") is True, "Review the synthetic project first."
    )
    kickoff.require_current(gate.signal)
    reason = rules.text(audit_reason(actor, data.get("reason")), 240)
    state = dict(project.details.get("execution", {}))
    operation = data.get("operation")
    if operation == "start":
        rules.require(
            not state
            and project.status == "Planning"
            and not Signal.objects.filter(project=project)
            .exclude(pk=gate.signal_id)
            .exists(),
            "Start with a planning project containing only its kickoff tasks.",
        )
        rules.require(
            not Task.objects.filter(
                project=project, state__in=["Skipped", "Cancelled"]
            ).exists()
        )
        state["started"] = now().isoformat()
    else:
        rules.require(state and operation in FLAGS and type(data.get("open")) is bool)
        rules.require(
            bool(state.get(operation)) != data["open"], "This hold has changed."
        )
        state[operation] = data["open"]
    advance(project, actor, reason, state=state)


def check_action(project, action, data):
    state = project.details.get("execution")
    if not state:
        return
    rules.require(
        not blockers(state) and action in ("edit", "add"),
        "Review the project holds and execution plan.",
    )
    gate = enrollment(project)
    rules.require(gate, "Check the synthetic assignment.")
    kickoff.require_current(gate.signal)
    rules.require(
        data.get("state") not in ("Cancelled", "Skipped"),
        "Required execution tasks must be completed.",
    )


def observation(link, gate):
    data = provider_sync.binding(link)
    if (
        not data.get("automatic")
        or not provider_sync.valid_target(link, data)
        or link.problem
        or link.lease
        or not link.snapshot_id
        or not link.checked
        or not now() - kickoff.FRESH <= link.checked <= now()
        or link.stream_id
        != (gate.signing_id if data["purpose"] == "agreement" else gate.billing_id)
    ):
        return None
    receipt = reveal(link.snapshot, link.snapshot.original)
    if receipt["binding"] != str(link.binding_id):
        return None
    return receipt["facts"]


def settlement(gate, project):
    """Recompute from automatic assignments. No browser status or document category counts."""
    scope = reveal(gate, gate.binding, "scope")
    base = scope["synthetic"]["baseline"]
    due = scope["total"] - scope["required"]
    links = trial.active_links(gate.opportunity)
    deposit = next((link for link in links if str(link.pk) == base["invoice"]), None)
    balances = []
    acceptances = []
    for link in links:
        data = provider_sync.binding(link)
        if data["purpose"] == "balance":
            balances.append(link)
        if data["purpose"] == "agreement" and str(link.pk) != base["submission"]:
            acceptances.append(link)
    issues = []
    evidence = {}
    if len(balances) != int(due > 0):
        issues.append(
            f"Expected one balance invoice for USD {due / 100:.2f}."
            if due
            else "Review unexpected balance invoice."
        )
    elif due:
        link = balances[0]
        invoice = observation(link, gate)
        paid = observation(deposit, gate) if deposit else None
        if (
            not invoice
            or not paid
            or invoice.get("customer") != base["customer"]
            or invoice.get("total") != due
            or not invoice.get("revision")
            or datetime.fromisoformat(invoice["created"]) < gate.eligible
        ):
            issues.append("Check balance identity, amount and freshness.")
        elif (
            invoice["state"] != "paid"
            or not invoice["applied"]
            or not set(invoice["applied"]).isdisjoint(paid["applied"])
            or sum(invoice["applied"].values()) != due
            or set(invoice["applied"]) != set(invoice.get("paymentTimes", {}))
            or any(v <= 0 for v in invoice["applied"].values())
            or any(
                not datetime.fromisoformat(invoice["created"])
                <= datetime.fromisoformat(t)
                <= now()
                for t in invoice["paymentTimes"].values()
            )
        ):
            issues.append(f"Waiting for full balance payment of USD {due / 100:.2f}.")
        else:
            evidence["balance"] = [str(link.binding_id), invoice]
    if len(acceptances) != 1:
        issues.append("Expected one Project Acceptance submission.")
    else:
        link = acceptances[0]
        signed = observation(link, gate)
        archive = trial.checkpoint(link.pk, "Acceptance PDFs")
        if (
            not signed
            or signed["state"] != "completed"
            or not signed.get("signedAt")
            or signed.get("contact") != base["contact"]
            or not trial.acceptance(gate.opportunity, signed)
            or datetime.fromisoformat(signed["signedAt"])
            < datetime.fromisoformat(project.details["execution"]["review"])
            or not archive
            or len(archive.get("files", [])) != 2
            or not signed.get("pdfStamp")
            or signed["pdfStamp"] != archive["stamp"]
        ):
            issues.append(
                (signed or {}).get("captureIssue")
                or "Verify acceptance signed after review began and both archived PDFs."
            )
        else:
            evidence["acceptance"] = [str(link.binding_id), signed]
    fingerprint = digest(json.dumps(evidence, sort_keys=True))
    return issues, fingerprint


def intact(gate, project):
    receipt = trial.checkpoint(project.pk, "Synthetic closeout")
    issues, stamp = settlement(gate, project)
    return bool(
        receipt
        and not issues
        and receipt["stamp"] == stamp
        and stage(project, project.details["execution"]) == "In review"
    )


def reconcile(gate, actor):
    project = gate.signal.project
    if not project.details.get("execution") or project.status == "Completed":
        return
    advance(project, actor)
    if project.status != "In review":
        return
    issues, stamp = settlement(gate, project)
    if issues:
        return
    trial.save(gate.signing, actor, project.pk, "Synthetic closeout", {"stamp": stamp})
    transition(
        project,
        actor,
        project.details["execution"],
        "Completed",
        "Synthetic payment and project acceptance verified",
    )


def summary(project, gate=None):
    gate = gate or enrollment(project)
    if (
        not gate
        or gate.signal.name != rules.KICKOFF
        or project.archived
        or project.customer.status in ("Archived", "Do Not Engage")
        or hasattr(project.customer, "retirement")
    ):
        return None
    state = project.details.get("execution")
    issues = blockers(state or {})
    held = (
        gate.state != synthetic_kickoff.ACTIVE
        or not gate.observed
        or gate.observed < now() - kickoff.FRESH
    )
    if held:
        issues.append("Review workflow evidence in Workflows.")
    elif state and project.status == "In review":
        issues.extend(settlement(gate, project)[0])
    if state:
        remaining = project.milestone_set.filter(removed=False, actual=None).count()
        pending = sum(not x["done"] for x in project.details.get("checklist", []))
        if remaining or pending:
            issues.append(
                f"Outstanding milestones · {remaining} · Checklist items · {pending}"
            )
    return {
        "version": project.version,
        "status": project.status,
        "enabled": bool(state),
        "issues": issues,
        "paused": bool(blockers(state or {})),
        "held": held,
        "change": bool(state and state.get("change")),
        "approval": bool(state and state.get("approval")),
    }
