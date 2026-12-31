"""Registered internal projections. No dynamic model names, URL targets or vault joins."""

import re
import unicodedata
from dataclasses import dataclass
from uuid import UUID

from django.db import connection
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .policy import BusinessAccess

FILTER_STATES = ("", "active", "archived", "restricted")


@dataclass(frozen=True)
class Provider:
    category: str
    table: str
    projection: str  # name, subtitle, status, internal link, stable id
    fields: tuple
    scope: str = "true"
    number: str = ""
    prefix: str = ""
    identity: str = ""
    archived: str = "false"
    restricted: str = "false"
    customer: str = "false"

    def query(self, term, raw, offset=0, filters=None):
        filters = filters or {}
        reasons = []
        matches, exact, scores, args = [], [], [], {"q": term, "raw": raw}
        for field in self.fields:
            start = len(matches)
            col = f"lower({field})"
            arg = "q"
            if field == "a.mac" and re.fullmatch(
                "[0-9a-f]{12}", re.sub("[:. -]", "", term)
            ):
                arg = "mac"
                args[arg] = ":".join(re.findall("..", re.sub("[:. -]", "", term)))
            args["like_" + arg] = (
                "%" + connection.ops.prep_for_like_query(args[arg]) + "%"
            )
            if (
                field.endswith(".phone")
                and re.fullmatch(r"[+()0-9 .-]+", term)
                and re.search("[0-9]", term)
            ):
                args["digits"] = "%" + re.sub("[^0-9]", "", term) + "%"
                matches.append(
                    f"regexp_replace({field},'[^0-9]','','g') LIKE %(digits)s"
                )
            exact.append(f"{col} = %({arg})s")
            matches.append(f"{col} LIKE %(like_{arg})s")
            if (
                len(term) >= 3
                and term.replace(" ", "").isalpha()
                and field
                in (
                    "c.name",
                    "c.legal_name",
                    "r.name",
                    "c.industry",
                    "c.tags",
                    "p.name",
                    "x.name",
                    "a.name",
                    "a.manufacturer",
                    "a.model",
                    "n.name",
                    "n.category",
                    "s.name",
                )
            ):
                matches.append(f"{col} %% %(q)s")
                scores.append(f"similarity({col}, %(q)s)")
            label = {
                "r.name": "Referrer",
                "c.name": "Customer",
                "c.source": "Source detail",
                "a.mac": "MAC",
                "l.payload": "QR identifier",
                "c.acquisition": "Acquisition",
                "x.next_step": "Next step",
                "array_to_string(x.duties, ' ')": "Responsibilities",
                "CASE WHEN x.billing THEN 'Billing accounts payable' END": "Billing",
            }.get(field, field.split(".")[-1].replace("_", " ").title())
            if field.startswith("("):
                label = "Domain alias" if "projects_sitedomain" in field else "Hardware"
            display = (
                f"'{label}'"
                if field.startswith("(") or field in ("l.payload", "x.next_step")
                else f"'{label}: '||left({field},90)"
            )
            reasons.append(
                "WHEN (" + " OR ".join(matches[start:]) + ") THEN " + display
            )
        if self.number:
            ref = re.fullmatch(r"(?:[a-z0-9]{2,8}[- ])?([0-9]{1,18})", term)
            if ref:
                args["n"] = int(ref[1])
                matches.append(self.number + " = %(n)s")
                scores.append("CASE WHEN " + matches[-1] + " THEN 1.5 ELSE 0 END")
                reasons.insert(0, "WHEN " + matches[-1] + " THEN 'Reference number'")
        rank = (
            "CASE WHEN ("
            + " OR ".join(exact)
            + ") THEN 2 ELSE "
            + ("greatest(" + ",".join(scores) + ")" if scores else "0")
            + " END"
        )
        if self.category == "QR":
            rank = "CASE WHEN l.payload = %(raw)s THEN 3 ELSE " + rank + " END"
        args["offset"] = offset
        reason = "CASE " + " ".join(reasons) + " END"
        where = [f"({self.scope})", "(" + " OR ".join(matches) + ")"]
        state = filters.get("state", "")
        if state == "active":
            where.append(f"NOT ({self.archived}) AND NOT ({self.restricted})")
        elif state == "archived":
            where.append(f"({self.archived})")
        elif state == "restricted":
            where.append(f"({self.restricted})")
        if filters.get("customer"):
            args["customer"] = filters["customer"]
            where.append(f"({self.customer})")
        return (
            f"""SELECT {self.projection}, {rank} AS score, {reason} FROM {self.table}
            WHERE {" AND ".join(where)}
            ORDER BY score DESC, 1, 5 LIMIT 9 OFFSET %(offset)s""",
            args,
        )


providers = {}


def register(provider):
    if provider.category in providers:
        raise ValueError("Duplicate search provider")
    providers[provider.category] = provider


def customer_survivor(value):
    """Return the surviving customer id for a merge chain, or None if invalid."""
    try:
        key = str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        return None
    seen = set()
    with connection.cursor() as cur:
        while key not in seen:
            seen.add(key)
            cur.execute(
                "SELECT target_id FROM customers_merge WHERE source_id=%s::uuid",
                [key],
            )
            row = cur.fetchone()
            if not row:
                return key
            key = str(row[0])
    return None


def resolve(category, key):
    """Resolve one visible search hit by category and stable id."""
    provider = providers.get(category)
    try:
        value = str(UUID(str(key)))
    except (TypeError, ValueError, AttributeError):
        return None
    if not provider:
        return None
    if category == "Customers":
        value = customer_survivor(value)
        if not value:
            return None
    if not provider.identity:
        return None
    with connection.cursor() as cur:
        cur.execute(
            f"""SELECT {provider.projection} FROM {provider.table}
            WHERE ({provider.scope}) AND {provider.identity} = %(id)s::uuid
            LIMIT 1""",
            {"id": value},
        )
        row = cur.fetchone()
    if not row:
        return None
    return {
        "name": row[0],
        "context": row[1],
        "status": row[2],
        "url": row[3],
        "id": str(row[4]),
    }


C = "c.reference"
E = "a.reference"
register(
    Provider(
        "Customers",
        "customers_customer c LEFT JOIN customers_customer r ON r.id=c.referrer_id",
        f"c.name, concat_ws(' · ',{C},nullif(c.legal_name,'')),c.status,'/customers/'||c.id,c.id",
        (
            "c.name",
            "c.legal_name",
            "c.website",
            "c.industry",
            "c.tags",
            "c.acquisition",
            "c.source",
            "r.name",
            "c.phone",
            "c.email",
            "c.reference",
        ),
        "NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)",
        "c.serial",
        "cus",
        "c.id",
        "c.status='Archived'",
        "c.status='Do Not Engage'",
        "c.id=%(customer)s::uuid",
    )
)
register(
    Provider(
        "Contacts",
        "customers_contact x JOIN customers_person p ON p.id=x.person_id "
        "JOIN customers_customer c ON c.id=x.customer_id",
        f"""p.name,c.name||' · '||{C},concat_ws(' · ',c.status,CASE WHEN x.archived THEN 'Archived contact' END),
    '/customers/'||c.id||'?tab=contacts#'||x.id,x.id""",
        ("p.name", "p.email", "p.phone", "x.role", "x.provider", "x.other", "array_to_string(x.duties, ' ')",
         "CASE WHEN x.billing THEN 'Billing accounts payable' END", "c.name"),
        "NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)",
        identity="x.id",
        archived="(x.archived OR c.status='Archived')",
        restricted="c.status='Do Not Engage'",
        customer="c.id=%(customer)s::uuid",
    )
)
register(
    Provider(
        "Equipment",
        "equipment_asset a JOIN customers_customer c ON c.id=a.customer_id LEFT JOIN customers_location s ON s.id=a.location_id",
        f"""a.name,concat_ws(' · ',c.name,{E},nullif(a.manufacturer,''),nullif(a.model,''),nullif(a.serial,'')),
    concat_ws(' · ',c.status,CASE WHEN a.retired IS NOT NULL THEN 'Retired' END),'/equipment/'||a.id,a.id""",
        (
            "a.name",
            "a.manufacturer",
            "a.model",
            "a.serial",
            "a.mac",
            "a.firmware",
            "a.category",
            "a.placement",
            "s.name",
            "s.address",
            "s.city",
            "s.postal",
            "c.name",
            "(jsonb_path_query_array(a.inventory, '$[*].*')::text)",
            "a.reference",
        ),
        number="a.number",
        prefix="eq",
        identity="a.id",
        archived="(a.retired IS NOT NULL OR c.status='Archived')",
        restricted="c.status='Do Not Engage'",
        customer="c.id=%(customer)s::uuid",
    )
)
for group, form, route in [("Documents", "false", "files"), ("Forms", "true", "forms")]:
    register(
        Provider(
            group,
            "files_node n LEFT JOIN files_revision v ON v.node_id=n.id AND v.number=n.current LEFT JOIN files_blob b ON b.digest=v.blob_id",
            f"""n.name,concat_ws(' · ',nullif(n.category,''),'v'||n.current,
        (SELECT string_agg(c.name,', ' ORDER BY c.name) FROM files_link l JOIN customers_customer c ON c.id=l.customer_id WHERE l.node_id=n.id)),
        concat_ws(' · ',CASE WHEN n.state='archive' THEN 'Archived' END,
        (SELECT string_agg(DISTINCT c.status,', ') FROM files_link l JOIN customers_customer c ON c.id=l.customer_id
         WHERE l.node_id=n.id AND c.status IN ('Do Not Engage','Archived'))),
        '/{route}?record='||n.id,n.id""",
            ("n.name", "n.category", "b.kind"),
            f"NOT n.folder AND n.state <> 'trash' AND n.form={form}",
            identity="n.id",
            archived="(n.state='archive' OR (EXISTS (SELECT FROM files_link l WHERE l.node_id=n.id) AND NOT EXISTS (SELECT FROM files_link l JOIN customers_customer c ON c.id=l.customer_id WHERE l.node_id=n.id AND c.status<>'Archived')))",
            restricted="EXISTS (SELECT FROM files_link l JOIN customers_customer c ON c.id=l.customer_id WHERE l.node_id=n.id AND c.status='Do Not Engage')",
            customer="EXISTS (SELECT FROM files_link l WHERE l.node_id=n.id AND l.customer_id=%(customer)s::uuid)",
        )
    )
register(
    Provider(
        "QR",
        "equipment_label l LEFT JOIN equipment_asset a ON a.id=l.asset_id "
        "JOIN customers_customer c ON c.id=coalesce(a.customer_id,l.customer_id)",
        f"""coalesce(a.name,c.name),concat_ws(' · ',c.name,{C}),
    concat_ws(' · ',c.status,CASE WHEN a.retired IS NOT NULL THEN 'Retired' END),
    CASE WHEN a.id IS NULL THEN '/customers/'||c.id ELSE '/equipment/'||a.id END,l.id""",
        ("l.payload", "l.purpose", "a.name", "c.name"),
        "NOT l.retired",
        identity="l.id",
        archived="c.status='Archived'",
        restricted="c.status='Do Not Engage'",
        customer="coalesce(a.customer_id,l.customer_id)=%(customer)s::uuid",
    )
)


for category, table, tab, details in [
    (
        "Locations",
        "customers_location",
        "locations",
        ("x.address", "x.city", "x.postal", "x.region", "x.country"),
    ),
    (
        "Opportunities",
        "customers_opportunity",
        "opportunities",
        ("x.stage", "x.next_step"),
    ),
]:
    register(
        Provider(
            category,
            table + " x JOIN customers_customer c ON c.id=x.customer_id",
            f"""x.name,concat_ws(' · ',c.name,{C},{details[0]}),concat_ws(' · ',c.status,CASE WHEN x.archived THEN 'Archived' END),
        '/customers/'||c.id||'?tab={tab}#'||x.id,x.id""",
            ("x.name", *details, "c.name"),
            "NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)",
            identity="x.id",
            archived="(x.archived OR c.status='Archived')",
            restricted="c.status='Do Not Engage'",
            customer="c.id=%(customer)s::uuid",
        )
    )


register(
    Provider(
        "Projects",
        "projects_project p JOIN customers_customer c ON c.id=p.customer_id LEFT JOIN projects_website s ON s.id=p.site_id LEFT JOIN customers_location l ON l.id=p.location_id",
        """p.name, concat_ws(' · ',p.reference,p.kind,c.name),
    concat_ws(' · ',CASE WHEN p.archived THEN 'Archived' ELSE p.status END,c.status),'/projects/'||p.id,p.id""",
        (
            "p.name",
            "c.name",
            "s.domain",
            "s.name",
            "l.name",
            "l.address",
            "l.city",
            "l.postal",
            "p.kind",
            "p.status",
            "p.reference",
        ),
        number="p.number",
        prefix="prj",
        identity="p.id",
        archived="(p.archived OR c.status='Archived')",
        restricted="c.status='Do Not Engage'",
        customer="p.customer_id=%(customer)s::uuid",
    )
)
register(
    Provider(
        "Websites",
        "projects_website s JOIN customers_customer c ON c.id=s.customer_id",
        "s.name,concat_ws(' · ',s.domain,c.name),c.status,'/websites/'||s.id,s.id",
        ("s.name", "s.domain", "s.platform", "c.name",
         "(SELECT string_agg(d.host, ' ') FROM projects_sitedomain d WHERE d.site_id=s.id AND d.ended IS NULL AND NOT d.primary)"),
        identity="s.id",
        archived="c.status='Archived'",
        restricted="c.status='Do Not Engage'",
        customer="s.customer_id=%(customer)s::uuid",
    )
)

for category, kind, prefix in (
    ("Tickets", "ticket", "TKT"),
    ("Work orders", "order", "WO"),
):
    register(
        Provider(
            category,
            "service_record t LEFT JOIN customers_customer c ON c.id=t.customer_id",
            """t.title, concat_ws(' · ',t.reference,c.name),
        concat_ws(' · ',CASE WHEN t.archived THEN 'Archived' ELSE t.status END,c.status),'/service/'||t.id,t.id""",
            ("t.title", "c.name", "t.reference"),
            f"t.kind='{kind}'",
            "t.number",
            prefix.lower(),
            "t.id",
            "(t.archived OR coalesce(c.status,'')='Archived')",
            "coalesce(c.status,'')='Do Not Engage'",
            "t.customer_id=%(customer)s::uuid",
        )
    )


def results(raw, category=None, offset=0, filters=None):
    term = unicodedata.normalize("NFC", raw.strip()).lower()
    filters = filters or {}
    filtered = bool(category or any(filters.get(key) for key in ("state", "customer")))
    if not term and not filtered:
        return []
    hits = []
    with connection.cursor() as cur:
        for name, provider in providers.items():
            if category and name != category:
                continue
            sql, args = provider.query(term, raw, offset, filters)
            cur.execute(sql, args)
            rows = cur.fetchall()
            if rows:
                hits.append(
                    {
                        "category": name,
                        "more": len(rows) > 8,
                        "score": rows[0][5],
                        "items": [
                            {
                                "name": r[0],
                                "why": r[6],
                                "context": r[1],
                                "status": r[2],
                                "url": r[3],
                                "id": str(r[4]),
                            }
                            for r in rows[:8]
                        ],
                    }
                )
    return sorted(hits, key=lambda group: -group["score"])


def parse_filters(data):
    state = data.get("state", "")
    if state is None:
        state = ""
    if not isinstance(state, str) or state not in FILTER_STATES:
        raise ValidationError("Invalid record state filter.")
    customer = data.get("customer", "")
    if customer is None:
        customer = ""
    if not isinstance(customer, str):
        raise ValidationError("Invalid customer filter.")
    customer = customer.strip()
    if customer:
        canonical = customer_survivor(customer)
        if not canonical:
            raise ValidationError("Invalid customer filter.")
        customer = canonical
    return {"state": state, "customer": customer}


@api_view(["POST"])
@parser_classes([JSONParser])
@permission_classes([BusinessAccess])
def search(request):
    data = request.data
    q = data.get("q") if isinstance(data, dict) else None
    if not isinstance(q, str) or len(q) > 512 or "\0" in q:
        raise ValidationError("Check the search text.")
    try:
        q.encode("utf-8")
    except UnicodeError:
        raise ValidationError("Check the search text.") from None
    if not isinstance(data, dict):
        raise ValidationError("Check the search text.")
    category = data.get("category")
    offset = data.get("offset", 0)
    if category == "":
        category = None
    if (
        (
            category is not None
            and (not isinstance(category, str) or category not in providers)
        )
        or type(offset) != int
        or not 0 <= offset <= 2147483647
    ):
        raise ValidationError("Invalid result page.")
    filters = parse_filters(data)
    return Response(results(q, category, offset, filters))
