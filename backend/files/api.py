import io
import json
import re
import unicodedata
import uuid
import zipfile
from collections import Counter
from datetime import date

from django.db import transaction, IntegrityError
from django.db.models import F
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from foundation.policy import Conflict, BusinessAccess, Administration, expect_version
from customers.models import Customer
from . import storage
from .models import Node, Revision
from .records import associate, log


def identifier(value):
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise ValidationError("Invalid identifier.")


def label(value, limit=160):
    if not isinstance(value, str) or len(value) > limit or "\x00" in value:
        raise ValidationError(f"Use up to {limit} characters.")
    return unicodedata.normalize("NFC", value.strip())


def filename(value):
    name = label(value)
    if (not name or name.startswith(".") or name.endswith(".") or len(name.encode()) > 240
            or re.search(r'[\\/:*?"<>|]', name)
            or any(unicodedata.category(c).startswith("C") for c in name)
            or re.fullmatch(r"(CON|PRN|AUX|NUL|COM\d|LPT\d)(\..*)?", name, re.I)):
        raise ValidationError("Use a short, visible filename without path or reserved characters.")
    return name


def scope(request):
    key = request.query_params.get("customer")
    if key is not None:
        return get_object_or_404(Customer, pk=identifier(key), retirement__isnull=True)


def records(customer):
    if customer:
        return Node.objects.filter(link__customer=customer)
    return Node.objects.all()


def summary(node, rev=None):
    return dict(id=node.id, name=node.name, parent=node.parent_id, category=node.category,
                folder=node.folder, form=node.form, favorite=node.favorite, state=node.state,
                generation=node.generation, current=node.current, created=node.created, updated=node.updated,
                kind=rev.blob.kind if rev else "Folder", size=rev.blob.size if rev else 0,
                pages=rev.blob.pages if rev else 0, expires=rev.expires if rev else None)


def locations(link):
    return [dict(id=t.location_id,name=t.location.name,address=t.location.address,archived=t.location.archived)
            for t in link.tags.all()]


def history(r):
    return dict(number=r.number, original=r.original, size=r.blob.size, kind=r.blob.kind,
                pages=r.blob.pages, digest=r.blob_id, notes=r.notes, created=r.created,
                actor=r.actor.username, expires=r.expires, restored=r.restored)


@api_view(["GET"])
@permission_classes([BusinessAccess])
def browse(request, key=None):
    customer = scope(request)
    nodes = records(customer)
    if key:
        node = get_object_or_404(nodes, pk=key)
        links = node.link_set.select_related("customer").prefetch_related("tags__location")
        revisions = list(node.revision_set.select_related("actor", "blob").order_by("-number"))
        return Response({**summary(node, revisions[0] if revisions else None),
                         "shared": links.count() > 1,
                         "links": [dict(id=l.customer_id, name=l.customer.name,
                                        number=l.customer.number, portrait=l.portrait, locations=locations(l))
                                   for l in links if not customer or l.customer_id == customer.pk],
                         "history": [history(r) for r in revisions]})
    from django.db.models import Prefetch
    from .models import Link
    links = Link.objects.prefetch_related("tags__location")
    if customer:
        links = links.filter(customer=customer)
    rows = list(nodes.order_by("name","id").prefetch_related(Prefetch("link_set",queryset=links)))
    current = {r.node_id: r for r in Revision.objects.select_related("blob").filter(
        node__in=nodes, number=F("node__current")).defer("notes", "original", "binding")}
    return Response([dict(**summary(n,current.get(n.id)),
                          locations=[place for link in n.link_set.all() for place in locations(link)])
                     for n in rows])


@api_view(["GET"])
@permission_classes([BusinessAccess])
def content(request, key, number, mode):
    node = get_object_or_404(records(scope(request)), pk=key)
    r = get_object_or_404(Revision.objects.select_related("blob"), node=node, number=number)
    try:
        if mode == "download":
            data = storage.read(r.blob)
            response = FileResponse(io.BytesIO(data), as_attachment=True,
                                    filename=node.name if number == node.current else r.original,
                                    content_type="application/octet-stream")
        elif mode == "thumb" and r.blob.pages:
            response = HttpResponse(storage.read(r.blob, True), content_type="image/jpeg")
        elif mode == "preview" and r.blob.pages:
            page = request.query_params.get("page", "1")
            if not re.fullmatch(r"[0-9]{1,3}", page) or not 1 <= int(page) <= r.blob.pages:
                raise Http404
            _, data = storage.render(storage.read(r.blob), r.blob.kind, int(page), 2200)
            response = HttpResponse(data, content_type="image/jpeg")
        else:
            raise Http404
        if mode != "thumb":
            log(node, request.user, mode, number=number)
        return response
    except OSError:
        return Response({"detail": "File unavailable or checksum mismatch."}, status=503)


def sibling(parent, name, exclude=None):
    return Node.objects.filter(parent=parent, name__iexact=name, state="active").exclude(pk=exclude).first()


def destination(data):
    key = data.get("parent")
    return get_object_or_404(Node, pk=identifier(key), folder=True, state="active") if key else None


def depth(parent, moving=None):
    count = 0
    while parent:
        if parent == moving or count >= 24:
            raise Conflict("Choose a shallower destination outside this folder.")
        count += 1
        parent = parent.parent
    return count


def folders(parent, path, actor):
    for part in path.split("/") if path else ():
        name = filename(part)
        item = sibling(parent, name)
        if item and not item.folder:
            raise Conflict("A document blocks the requested folder.")
        if not item:
            item = Node.objects.create(name=name, folder=True, parent=parent)
            log(item, actor, "folder", parent=str(parent.pk) if parent else None)
        parent = item
    depth(parent)
    return parent


def ensure_version(node, generation):
    if isinstance(generation,str) and generation == str(node.generation):
        generation=node.generation
    expect_version(node.generation,generation,"This item changed. Refresh and review it again.")


def shared_check(node, data, customer):
    if (node.link_set.count() > 1 or (node.form and node.link_set.exists())) and (
            customer or data.get("confirm") not in (True, "yes")):
        raise Conflict("Shared item. Review and confirm this change in Files.")


def revision(node, blob, actor, original, notes="", expires=None, **kwargs):
    if node.form and blob.kind != "PDF":
        raise ValidationError("Forms require a PDF.")
    if storage.kind_of(node.name) != blob.kind:
        raise ValidationError("Keep the same file type for revisions.")
    node.current += 1
    node.save()
    created = Revision.objects.create(
        node=node, number=node.current, blob=blob, actor=actor,
        original=original, notes=notes, expires=expires, **kwargs)
    log(node, actor, "revision.restore" if kwargs.get("restored") else "revision",
        restored=kwargs.get("restored"))
    return created


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([MultiPartParser])
def upload(request):
    d = request.data
    f = request.FILES.get("file")
    if not f:
        raise ValidationError("Missing upload.")
    nonce = identifier(d.get("nonce"))
    original = filename(d.get("original", f.name))
    name = filename(d.get("name", original))
    try:
        expires = date.fromisoformat(d["expires"]) if d.get("expires") else None
    except ValueError:
        raise ValidationError("Invalid expiration.")
    customer = scope(request)
    inspected = storage.inspect(f, original)
    if d.get("digest") != storage.sha(inspected[0]):
        raise ValidationError("Incomplete upload. Retry this file.")
    binding = storage.sha(json.dumps([request.user.pk, str(customer.pk) if customer else None,
                                      sorted((k, d[k]) for k in d if k != "file")]).encode())
    try:
        with transaction.atomic():
            storage.lock()
            customer = scope(request)
            prior = Revision.objects.filter(nonce=nonce).first()
            if prior:
                if prior.binding != binding:
                    raise Conflict("This upload ID was already used.")
                return Response({
                    "id": prior.node_id, "number": prior.number,
                    "revision": str(prior.identity),
                    "generation": prior.node.generation,
                })
            from .records import tag
            recipient = customer
            if d.get("customerId"):
                if customer or d.get("id") or d.get("form")=="yes":
                    raise ValidationError("Choose one upload destination.")
                recipient=get_object_or_404(Customer,pk=identifier(d["customerId"]),retirement__isnull=True)
            if "locations" in d and (not recipient or d.get("id")):
                raise ValidationError("Only new customer files can select locations.")
            try:
                tags=json.loads(d.get("locations","[]"))
            except (ValueError,TypeError):
                raise ValidationError("Invalid location selection.")
            if d.get("id"):
                node = get_object_or_404(records(customer), pk=identifier(d["id"]),
                                         folder=False, state="active")
                ensure_version(node, d.get("generation"))
                shared_check(node, d, customer)
                node.generation += 1
            else:
                if customer and d.get("parent"):
                    raise PermissionDenied()
                parent = destination(d)
                path = label(d.get("path", ""), 1500)
                if customer:
                    path = customer.number + ("/" + path if path else "")
                parent = folders(parent, path, request.user)
                existing = sibling(parent, name)
                if existing:
                    # A logical folder alone never grants access to its contents.
                    if existing.folder or (customer and not existing.link_set.filter(customer=customer).exists()):
                        raise Conflict("Name already in use. Choose another name.")
                    raise Conflict({"detail": "Name already in use.",
                                    "existing": {"id": str(existing.pk), "name": existing.name,
                                                 "generation": existing.generation,
                                                 "current": existing.current}})
                node = Node.objects.create(name=name, parent=parent, form=d.get("form") == "yes",
                                           category=label(d.get("category", ""), 60))
                log(node, request.user, "upload", parent=str(node.parent_id))
                if recipient:
                    associate(node, recipient, request.user, "link")
                    tag(node.link_set.get(customer=recipient),tags,request.user)
            if storage.kind_of(node.name) != inspected[2] or (node.form and inspected[2] != "PDF"):
                raise ValidationError("Keep the correct extension. Forms require PDF.")
            blob = storage.publish(*inspected)
            created = revision(
                node, blob, request.user, original, label(d.get("notes", ""), 800),
                expires, nonce=nonce, binding=binding)
            return Response({
                "id": node.pk, "number": node.current,
                "revision": str(created.identity),
                "generation": node.generation,
            }, status=201)
    except IntegrityError:
        raise Conflict("Storage conflict. Refresh and retry.")
    except OSError:
        return Response({"detail": "Storage unavailable. Check disk and file integrity."}, status=503)

def selection(d, customer):
    ids = d.get("items")
    if not isinstance(ids, dict) or not 1 <= len(ids) <= 500:
        raise ValidationError("Select 1–500 items.")
    result = []
    for key, version in ids.items():
        node = get_object_or_404(records(customer), pk=identifier(key))
        ensure_version(node, version)
        result.append(node)
    return result


def move(node, parent):
    level = depth(parent, node)
    if node.folder:
        frontier = [node.id]
        while frontier:
            level += 1
            if level > 24:
                raise Conflict("Folder depth exceeds 24.")
            frontier = list(Node.objects.filter(parent_id__in=frontier, folder=True)
                            .values_list("id", flat=True))
    node.parent = parent


def apply(node, action, data, user, customer):
    before = dict(parent=str(node.parent_id), state=node.state, generation=node.generation)
    from .records import tag
    if action=="locations":
        if not customer or node.state!="active":
            raise PermissionDenied()
        tag(get_object_or_404(node.link_set,customer=customer), data.get("locations"),user,
            company_wide=data.get("companyWide") is True)
    elif action in ("link", "unlink", "portrait"):
        if node.folder or node.state == "trash":
            raise Conflict("Select a document outside the recycle bin.")
        if action == "link":
            if customer or data.get("confirm") is not True:
                raise PermissionDenied()
            customer = get_object_or_404(Customer, pk=identifier(data.get("customerId")),
                                         retirement__isnull=True)
        if not customer:
            raise PermissionDenied()
        if action == "portrait":
            kind = storage.kind_of(node.name)
            if kind not in ("JPEG", "PNG", "WEBP", "GIF") or node.state != "active":
                raise ValidationError("Choose an active image.")
        associate(node, customer, user, action)
        if action=="link":
            tag(node.link_set.get(customer=customer),data.get("locations",[]),user)
    else:
        if customer and action not in ("restoreVersion", "edit", "archive", "restore"):
            raise PermissionDenied()
        shared_check(node, data, customer)
        if action == "restore":
            if node.state == "active":
                raise Conflict("Already active.")
            if node.parent and node.parent.state != "active":
                raise Conflict("Restore the parent folder first.")
            node.state = "active"
            if data.get("name"):
                node.name = filename(data["name"])
                if not node.folder and storage.kind_of(node.name) != storage.kind_of(
                        node.revision_set.get(number=node.current).original):
                    raise ValidationError("Keep the same file type.")
        elif action == "trash" or action == "archive":
            if node.state != "active" or data.get("confirm") is not True:
                raise Conflict("Confirm this operation on active items.")
            if node.node_set.filter(state="active").exists():
                raise Conflict("Move or archive the folder contents first.")
            if action == "trash":
                from projects.models import Material
                if Material.objects.filter(revision__node=node).exists():
                    raise Conflict("Used by a project. Archive instead.")
                from equipment.models import Attachment
                linked = Attachment.objects.filter(revision__node=node).select_related("asset").first()
                if linked:
                    raise Conflict({"detail": f"Used by {linked.asset.name} ({linked.asset.code}). Archive instead to preserve equipment history."})
            if (action == "trash" and node.link_set.exists()) or node.link_set.filter(portrait=True).exists():
                blockers = node.link_set.select_related("customer")
                if customer:
                    blockers = blockers.filter(customer=customer)
                if action == "archive":
                    blockers = blockers.filter(portrait=True)
                raise Conflict({"detail": f"{node.name} is protected. Review these links first.",
                                "links": [{"id": str(link.customer_id), "name": link.customer.name,
                                           "number": link.customer.number,
                                           "role": ("Business logo" if link.customer.kind == "Business"
                                                    else "Profile photo") if link.portrait else "Customer file"}
                                          for link in blockers]})
            node.state = action
        elif node.state != "active":
            raise Conflict("Restore this item first.")
        elif action == "move":
            move(node, destination(data))
        elif action == "edit":
            name = filename(data.get("name"))
            if not node.folder and storage.kind_of(name) != storage.kind_of(node.name):
                raise ValidationError("Keep the same file type.")
            node.name = name
            node.category = label(data.get("category", ""), 60)
        elif action == "favorite":
            node.favorite = not node.favorite
        elif action == "form" and not node.folder and storage.kind_of(node.name) == "PDF":
            node.form = not node.form
        elif action == "restoreVersion" and not node.folder:
            r = get_object_or_404(node.revision_set, number=data.get("version") if
                                  isinstance(data.get("version"), int) else 0)
            storage.read(r.blob)
            revision(node, r.blob, user, r.original, r.notes, r.expires, restored=r.number)
        elif action == "copy" and not node.folder:
            name = filename(data.get("name"))
            parent = destination(data)
            r = node.revision_set.get(number=node.current)
            storage.read(r.blob)
            copy = Node.objects.create(name=name, parent=parent, category=node.category)
            revision(copy, r.blob, user, r.original, expires=r.expires)
            log(copy, user, "copy", source=str(node.pk), number=r.number)
            return
        else:
            raise ValidationError("Unsupported action for this selection.")
        log(node, user, action, before=before, parent=str(node.parent_id), state=node.state)
    if node.state == "active" and sibling(node.parent, node.name, node.pk):
        raise Conflict("Name already taken here. Choose another name or folder.")
    node.generation += 1
    node.save()


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
def change(request):
    d = request.data
    if not isinstance(d, dict):
        raise ValidationError("Invalid request.")
    action = d.get("action")
    try:
        with transaction.atomic():
            storage.lock()
            customer = scope(request)
            if action in ("folder", "mkdir") and not customer:
                parent = destination(d)
                if action == "mkdir":
                    folders(parent, label(d.get("path"), 1500), request.user)
                else:
                    node = Node.objects.create(parent=parent, name=filename(d.get("name")), folder=True)
                    depth(node)
                    log(node, request.user, action, parent=str(node.parent_id))
            else:
                nodes = selection(d, customer)
                if action in ("edit", "restoreVersion", "portrait", "copy") and len(nodes) != 1:
                    raise ValidationError("Select one item.")
                for node in nodes:
                    apply(node, action, d, request.user, customer)
    except IntegrityError:
        raise Conflict("Conflicting name or association. Choose another.")
    except OSError:
        return Response({"detail": "Integrity check failed."}, status=503)
    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([Administration])
@transaction.atomic
def stats(request):
    storage.lock()
    try:
        result = storage.usage()
    except OSError:
        return Response({"detail": "Storage check failed."}, status=503)
    logical = Counter()
    categories = Counter()
    for version, current, category, state, size in Revision.objects.values_list(
            "number", "node__current", "node__category", "node__state", "blob__size"):
        logical["total"] += size
        logical[state] += size
        if version != current:
            logical["history"] += size
        categories[category or "Uncategorized"] += size
    return Response({**result, "logical": logical, "categories": dict(categories)})


def leaves(nodes, prefix=""):
    for node in nodes:
        path = prefix + filename(node.name)
        if node.folder:
            yield from leaves(node.node_set.filter(state="active").order_by("name"), path + "/")
        else:
            yield path, node


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
@transaction.atomic
def package(request):
    if not isinstance(request.data, dict):
        raise ValidationError("Invalid export.")
    storage.lock()
    customer = scope(request)
    nodes = selection(request.data, customer)
    output = io.BytesIO()
    manifest = []
    seen = set()
    total = 0
    try:
        with zipfile.ZipFile(output, "w") as bundle:
            for path, node in leaves(nodes):
                if node.pk in seen:
                    continue
                seen.add(node.pk)
                r = node.revision_set.select_related("blob").get(number=node.current)
                total += r.blob.size
                if total > 128 << 20 or len(seen) > 500:
                    raise ValidationError("Select up to 500 files totaling 128 MiB.")
                entry = "Files/" + path
                if any(x["path"].casefold() == entry.casefold() for x in manifest):
                    entry = "Duplicates/" + str(node.pk) + "/" + path
                if any(x["path"].casefold() == entry.casefold() for x in manifest):
                    raise Conflict("Export name collision. Export separately.")
                bundle.writestr(entry, storage.read(r.blob))
                manifest.append(dict(path=entry, name=node.name, revision=r.number,
                                     size=r.blob.size, sha256=r.blob_id))
                log(node, request.user, "export")
            if not manifest:
                raise ValidationError("No files in selection.")
            bundle.writestr("manifest.json", json.dumps(manifest, indent=2))
    except OSError:
        transaction.set_rollback(True)
        return Response({"detail": "Export failed integrity checks."}, status=503)
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename="Jasper-files.zip")
