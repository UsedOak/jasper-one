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


def matching(base):
    for recipe in engine.latest():
        spec = recipe.spec
        if spec["trigger"] == rules.KICKOFF and spec["enabled"]:
            percent = spec["kickoff"]["percent"]
            if (base["total"] * percent + 50) // 100 == base["required"]:
                yield recipe


def choices(base):
    return [
        dict(
            id=str(r.pk),
            name=r.spec["name"],
            version=r.version,
            category=r.spec["category"],
            **r.spec["kickoff"],
        )
        for r in matching(base)
    ]


def preview_policy():
    """Local preview target policy. Only reserved development domains are accepted."""
    from configuration.models import SettingsRevision

    head = SettingsRevision.objects.order_by("-version").first()
    policy = head.document.get("preview_policy", {}) if head else {}
    base = policy.get("base_domain", "")
    pattern = policy.get("target_pattern", "")
    if (
        isinstance(base, str)
        and isinstance(pattern, str)
        and base.endswith((".example.org", ".example.test"))
        and "{slug}" in pattern
        and pattern.endswith("." + base)
    ):
        return {"base_domain": base, "target_pattern": pattern}
    return {
        "base_domain": "projects.example.test",
        "target_pattern": "{slug}.projects.example.test",
    }


def domain(record):
    """Deterministic reserved preview target, independent of domain/hosting facts."""
    if trial.legacy(record):
        return DOMAIN
    policy = preview_policy()
    from projects.models import Project, Website

    own_sites = Project.objects.filter(origin_id=record.pk, site__isnull=False).values(
        "site_id"
    )
    customer_domains = set(
        record.customer.sites.exclude(pk__in=own_sites).values_list("domain", flat=True)
    )
    taken = (
        set(Website.objects.exclude(pk__in=own_sites).values_list("domain", flat=True))
        | customer_domains
    )
    slug = f"test-{record.pk.hex}"
    candidate = policy["target_pattern"].replace("{slug}", slug)
    counter = 1
    while candidate in taken or candidate in customer_domains:
        counter += 1
        if counter > 100:
            break
        candidate = policy["target_pattern"].replace(
                "{slug}", f"{slug}-{counter}"
            )
    return candidate


def token(record, proof):
    if not proof or record.stage not in (*EARLY, "Agreement Pending"):
        return None
    if proof["quote"]["state"] not in ("sent", "draft") and not proof.get("accepted"):
        return None
    if (
        Project.objects.filter(origin=record).exists()
        or record.customer.sites.filter(domain=domain(record)).exists()
    ):
        return None
    return digest(
        str(record.pk) + str(record.customer.version) + ":".join(proof["snapshots"])
    )


def enable(record, actor, revision, reason, template=None):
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
    settings = {"baseline": base, "domain": domain(record)}
    if "job" in base:
        recipe = next((r for r in matching(base) if str(r.pk) == template), None)
        if not recipe:
            raise Conflict("Choose a current template matching the deposit.")
        settings.update(plan=recipe.spec, recipe=str(recipe.pk), version=recipe.version)
    elif template is None and trial.legacy(record):
        settings.update(plan=plan())
    else:
        raise Conflict("Review the synthetic template.")
    quote, invoice, submission = base["keys"]
    scope = kickoff.Scope(
        quote,
        base["revision"],
        invoice,
        submission,
        base["customer"],
        base.get("job", trial.JOB),
        (("signer", base["party"]),),
        base.get("total", 40000),
        base.get("required", 20000),
        settings["plan"].get("kickoff", {}).get("platform", "Static"),
        False,
        False,
        "eligible",
    )
    gate = kickoff.bind(
        actor,
        record,
        *streams,
        scope,
        synthetic=settings,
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
        name=rules.KICKOFF if "kickoff" in definition else EVENT,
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
        event=signal.name,
        origin=signal.origin,
        occurred=signal.occurred,
    )
    for row in rules.plan(definition, context, signal.occurred, now()):
        if definition.get("calendar"):
            row["config"] = {**row["config"], "calendar": definition["calendar"]}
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
        or settings["domain"] != domain(record)
    ):
        stop(gate, actor, "Review synthetic evidence")
        return
    if gate.signal_id:
        if not current(gate, proof):
            stop(gate, actor, "Synthetic kickoff on hold · review changes")
            return
        from .execution import reconcile

        reconcile(gate, actor)
        gate.observed = proof["checked"]
        gate.version += 1
        gate.save(update_fields=["observed", "version"])
        return
    if (
        record.stage not in (*EARLY, "Agreement Pending")
        or Project.objects.filter(origin=record).exists()
        or record.customer.sites.filter(domain=domain(record)).exists()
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
    definition = settings["plan"]
    platform = definition.get("kickoff", {}).get("platform", "Static")
    projects.change(
        {
            "name": record.name[:140] + " · Synthetic",
            "customer": str(record.customer_id),
            "kind": definition["category"],
            "status": "Planning",
            "origin": str(record.pk),
            "confirmed": True,
            "domain": settings["domain"],
            "siteName": record.name[:90] + " test",
            "platformType": platform,
            "network": [],
            "scope": record.name,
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


def current(gate, proof, *, recovering=False):
    record = gate.opportunity
    project = gate.signal.project
    scope = reveal(gate, gate.binding, "scope")
    settings = scope["synthetic"]
    prior = reveal(gate.snapshot, gate.snapshot.original)
    if (
        not (proof.get("passed") or proof.get("restored"))
        or proof.get("base") != settings["baseline"]
    ):
        return False
    if not recovering and (
        gate.state != ACTIVE or prior["snapshots"] != proof["snapshots"]
    ):
        return False
    from .execution import blockers, intact

    execution = project.details.get("execution")
    closed = bool(execution and project.status == "Completed")
    if closed and (project.archived or not intact(gate, project)):
        return False
    if (
        gate.signal.origin != "Synthetic test"
        or record.stage != "Accepted"
        or scope["customer"] != str(record.customer_id)
        or (not closed and not engine.allowed(project))
        or (project.status == "On hold" and not blockers(execution or {}))
        or project.origin_id != record.pk
        or project.customer_id != record.customer_id
        or project.kind != settings["plan"]["category"]
        or project.details.get("scope") != scope["scope"]
    ):
        return False
    if project.kind == "Infrastructure":
        return not project.site_id
    return bool(
        project.site_id
        and project.site.domain == settings["domain"]
        and project.site.customer_id == record.customer_id
        and engine.context(project)["platform"] == scope["platform"]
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
