"""Typed record adapters. Each future domain must check its own membership and lifecycle."""
import re
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from customers.api import audit, Conflict
from customers.models import Customer
from .models import Event, Link


def log(node, actor, action, **context):
    Event.objects.create(node=node, actor=actor, action=action, revision=node.current, context=context)


def customer_by_number(number):
    match = re.fullmatch(r"CUS-([0-9]{6,18})", str(number).strip().upper())
    if not match:
        raise ValidationError("Enter a customer number such as CUS-000042.")
    return get_object_or_404(Customer, serial=int(match[1]), retirement__isnull=True)


def associate(node, customer, actor, action):
    links = Link.objects.filter(customer=customer)
    if action == "link":
        if not links.get_or_create(node=node, customer=customer)[1]:
            raise Conflict("Already linked to this customer.")
    elif action == "unlink":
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
