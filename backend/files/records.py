from foundation.ledger import record_history
"""Typed record adapters. Each future domain must check its own membership and lifecycle."""
from django.shortcuts import get_object_or_404

from customers.api import audit, Conflict
from .models import Event, Link


def log(node, actor, action, **context):
    record_history(Event, node=node, actor=actor, action=action, revision=node.current, context=context)


def associate(node, customer, actor, action):
    links = Link.objects.filter(customer=customer)
    if action == "link":
        if not links.get_or_create(node=node, customer=customer)[1]:
            raise Conflict("Already linked to this customer.")
    elif action == "unlink":
        from projects.models import Material
        from service.models import Context
        if Context.objects.filter(revision__node=node,record__customer=customer).exists():
            raise Conflict("Retain the customer link for service history. Archive the file instead.")
        if Material.objects.filter(revision__node=node,project__customer=customer).exists():
            raise Conflict("Retain the customer link for project history. Archive the file instead.")
        get_object_or_404(links, node=node).delete()
    else:
        current = get_object_or_404(links, node=node)
        for old in links.filter(portrait=True).exclude(node=node).select_related("node"):
            log(old.node, actor, "portrait.removed", customer=str(customer.pk))
            old.node.generation += 1
            old.node.save()
        links.update(portrait=False)
        current.portrait = not current.portrait
        current.save()
        action = "portrait" if current.portrait else "portrait.removed"
    log(node, actor, action, customer=str(customer.pk))
    audit(customer, actor, node.pk, "File " + action, {})


def transfer(source, target, actor):
    has_photo = target.link_set.filter(portrait=True).exists()
    for link in source.link_set.select_related("node"):
        node = link.node
        item, _ = Link.objects.get_or_create(customer=target, node=node)
        if link.portrait and not has_photo:
            item.portrait = True
            item.save()
        link.delete()
        node.generation += 1
        node.save()
        log(node, actor, "customer.merge", source=str(source.pk), target=str(target.pk))
