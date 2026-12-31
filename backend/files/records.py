from foundation.ledger import record_history
"""Typed record adapters. Each future domain must check its own membership and lifecycle."""
from django.shortcuts import get_object_or_404

from customers.api import audit, Conflict
from .models import Event, Link, LinkLocation
from rest_framework.exceptions import ValidationError


def tag(link, keys, actor, *, company_wide=False):
    customer = link.customer
    if (keys and customer.status in ("Archived","Do Not Engage")) or hasattr(customer,"retirement"):
        raise Conflict("This customer cannot receive new file associations.")
    if not isinstance(keys,list) or not all(isinstance(k,str) for k in keys):
        raise ValidationError("Select locations by name.")
    old = {str(t.location_id): t for t in link.tags.all()}
    if old and customer.status in ("Archived","Do Not Engage"):
        raise Conflict("Restricted location scope.")
    if old and not keys and not company_wide:
        raise Conflict("Confirm making this file company-wide.")
    new = set(keys)
    locations = {str(loc.pk):loc for loc in customer.location_set.select_for_update()
                 if str(loc.pk) in new and (not loc.archived or str(loc.pk) in old)}
    if len(locations)!=len(keys):
        raise ValidationError("Choose distinct active locations belonging to this customer.")
    if old.keys()==new:
        return
    for key in old.keys()-new:
        old[key].delete()
    for key in new-old.keys():
        LinkLocation.objects.create(link=link,location=locations[key])
    log(link.node,actor,"file.locations",link=str(link.identity),customer=str(customer.pk),
        prior_locations=sorted(old),locations=sorted(new))
    audit(customer,actor,link.node_id,"File locations updated",{"locations":True})


def merge_scope(source,target):
    from django.db.models import Exists, OuterRef
    tagged = LinkLocation.objects.filter(link_id=OuterRef("pk"))
    scoped = Link.objects.annotate(scoped=Exists(tagged))
    current = dict(scoped.filter(customer=target).values_list("node_id","scoped"))
    for key, specific in scoped.filter(customer=source).values_list("node_id","scoped"):
        if key in current and current[key]!=specific:
            raise Conflict("A shared file is company-wide on one record and location-specific on the other. Review its location tags before merging.")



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
        removed=get_object_or_404(links,node=node)
        if removed.tags.exists():
            log(node, actor,"file.locations.removed",link=str(removed.identity),
                locations=[str(pk) for pk in removed.tags.values_list("location_id",flat=True)])
            removed.tags.all().delete()
        removed.delete()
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
        item = Link.objects.filter(customer=target,node=node).first()
        if item is None:
            link.customer=target
            link.portrait=link.portrait and not has_photo
            link.save()
            item=link
        else:
            link.tags.update(link=item)
        if link.portrait and not has_photo:
            item.portrait = True
            item.save()
        if link!=item:
            log(node,actor,"file.links.consolidated",original=str(link.identity),retained=str(item.identity))
            link.delete()
        node.generation += 1
        node.save()
        log(node, actor, "customer.merge", source=str(source.pk), target=str(target.pk))
