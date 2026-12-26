"""Operator review of synthetic kickoffs under the workflow transaction lock."""

from foundation.policy import audit_reason
from uuid import UUID

from django.db.models import Case, When
from django.utils.timezone import now
from foundation.policy import Conflict, is_owner
from rest_framework.exceptions import PermissionDenied
from workflows import engine, rules
from workflows.models import Log, Task

from . import evidence_trial as trial
from . import execution, kickoff, provider_sync
from . import synthetic_kickoff as synthetic
from .inbox import digest, reveal, store
from .models import WebsiteGate


def review(gate, actor):
    record = gate.opportunity
    kickoff.check_actor(actor, record)
    scope = reveal(gate, gate.binding, "scope")
    if "synthetic" not in scope or scope["customer"] != str(record.customer_id):
        raise PermissionDenied()
    settings = scope["synthetic"]
    project = gate.signal.project if gate.signal_id else None
    if project and (project.customer_id != record.customer_id or project.archived):
        raise PermissionDenied()
    row = {
        "id": str(gate.pk),
        "customer": record.customer.name,
        "customerId": record.customer_id,
        "job": record.name,
        "state": gate.state,
        "template": settings["plan"]["name"],
        "version": settings.get("version"),
        "required": scope["required"],
        "project": project.pk if project else None,
        "observed": gate.observed,
    }
    if project:
        row["execution"] = execution.summary(project, gate)
        tasks = Task.objects.filter(project=project).exclude(state__in=rules.FINAL)
        row["overdue"] = tasks.filter(deadline__lt=now()).count()
        row["waiting"] = tasks.filter(
            state__in=["On hold", "Pending prerequisites", "Waiting"]
        ).count()
        row["upcoming"] = [
            {"title": t.config["title"], "due": t.deadline}
            for t in tasks.filter(deadline__gte=now()).order_by("deadline", "pk")[:3]
        ]
    if not project:
        proof = {}
        message = trial.progress(
            record,
            trial.active_links(record),
            {gate.billing_id, gate.signing_id},
            proof=proof,
        )
        if message and message != gate.state and not proof.get("passed"):
            row["issue"] = message
    if not project or gate.state == synthetic.ACTIVE:
        if gate.observed and gate.observed < now() - kickoff.FRESH:
            row["state"] = "Waiting for a fresh workflow check"
        return row, None, []
    configs = [provider_sync.configuration(p) for p in ("inkvoice", "docuseal")]
    if any(
        not cfg or cfg[1].pk != key or not is_owner(cfg[2])
        for cfg, key in zip(configs, (gate.billing_id, gate.signing_id), strict=True)
    ):
        return row, None, []
    proof = {}
    message = trial.progress(
        record,
        trial.active_links(record),
        {gate.billing_id, gate.signing_id},
        proof=proof,
    )
    if not synthetic.current(gate, proof, recovering=True):
        if (
            project.status == "Completed"
            and project.details.get("execution")
            and proof.get("passed")
        ):
            issues, _ = execution.settlement(gate, project)
            row["issue"] = (
                " ".join(issues)
                or "Review changes to the original project or final evidence."
            )
        else:
            row["issue"] = (
                "Review the original project and scope."
                if proof.get("passed")
                else message
            )
        return row, None, []
    held = []
    versions = []
    for task in Task.objects.filter(signal=gate.signal).order_by("pk"):
        versions.append(f"{task.pk}:{task.version}")
        if task.state == "On hold":
            log = (
                Log.objects.filter(subject=task.pk, action="workflow.evidence_hold")
                .order_by("-created")
                .first()
            )
            if log and log.changes["after"]["version"] == task.version:
                held.append((task, log.changes["before"]["state"]))
    row.update(
        count=len(held),
        token=digest(
            "|".join(
                [
                    str(gate.pk),
                    str(gate.snapshot_id),
                    str(project.version),
                    str(record.customer.version),
                    gate.state,
                    *proof["snapshots"],
                    *versions,
                ]
            )
        ),
    )
    return row, proof, held


def handle(data, actor):
    gates = WebsiteGate.objects.select_related(
        "opportunity__customer", "signal__project", "snapshot"
    )
    if data["action"] == "kickoffs":
        page = data.get("page", 0)
        rules.require(type(page) is int and 0 <= page <= 100000)
        rows = []
        window = list(
            gates.order_by(Case(When(state=synthetic.ACTIVE, then=1), default=0), "pk")[
                20 * page : 20 * page + 21
            ]
        )
        for gate in window[:20]:
            try:
                rows.append(review(gate, actor)[0])
            except PermissionDenied:
                continue
        return {"rows": rows, "more": len(window) > 20}
    gate = gates.filter(pk=UUID(rules.text(data.get("id"), 36))).first()
    if not gate:
        raise Conflict("Reload the workflow board.")
    row, proof, held = review(gate, actor)
    if not proof or row["token"] != data.get("token"):
        raise Conflict("Evidence or work changed. Reload before resuming.")
    reason = rules.text(audit_reason(actor, data.get("reason")), 240)
    before = gate.state
    gate.snapshot = store(
        gate.signing,
        actor,
        f"resume:{gate.pk}:{gate.version}",
        str(gate.pk),
        "Synthetic recovery",
        {
            "summary": synthetic.ACTIVE,
            "snapshots": proof["snapshots"],
            "previous": str(gate.snapshot_id),
        },
        "Archived",
    )
    gate.state = synthetic.ACTIVE
    gate.observed = proof["checked"]
    kickoff.save(gate, actor, before)
    for task, state in held:
        prior = engine.state(task)
        task.state = state
        engine.update(task, actor, prior, reason, "workflow.resumed")
    engine.log(
        actor,
        "workflow.recovery",
        gate.pk,
        gate.signal.project,
        reason,
        resumed=len(held),
    )
    return {"resumed": len(held)}
