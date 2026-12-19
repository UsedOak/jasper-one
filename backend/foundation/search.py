"""Registered internal projections. No dynamic model names, URL targets or vault joins."""

import re
import unicodedata
from dataclasses import dataclass
from django.db import connection
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from .policy import BusinessAccess


@dataclass(frozen=True)
class Provider:
    category: str
    table: str
    projection: str  # name, subtitle, status, internal link, stable id
    fields: tuple
    scope: str = "true"
    number: str = ""
    prefix: str = ""

    def query(self, term, raw, offset=0):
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
            }.get(field, field.split(".")[-1].replace("_", " ").title())
            if field.startswith("("):
                label = "Hardware"
            display = (
                f"'{label}'"
                if field.startswith("(") or field in ("l.payload", "x.next_step")
                else f"'{label}: '||left({field},90)"
            )
            reasons.append(
                "WHEN (" + " OR ".join(matches[start:]) + ") THEN " + display
            )
        if self.number:
            ref = re.fullmatch(f"(?:{self.prefix}[- ]?)?([0-9]{{1,18}})", term)
            if ref:
                args["n"] = int(ref[1])
                exact.append(self.number + " = %(n)s")
                matches.append(exact[-1])
                reasons.insert(0, "WHEN " + exact[-1] + " THEN 'Reference number'")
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
        return (
            f"""SELECT {self.projection}, {rank} AS score, {reason} FROM {self.table}
            WHERE ({self.scope}) AND ({" OR ".join(matches)})
            ORDER BY score DESC, 1, 5 LIMIT 9 OFFSET %(offset)s""",
            args,
        )


providers = {}


def register(provider):
    if provider.category in providers:
        raise ValueError("Duplicate search provider")
    providers[provider.category] = provider


C = "'CUS-'||lpad(c.serial::text,greatest(length(c.serial::text),6),'0')"
E = "'EQ-'||lpad(a.number::text,greatest(length(a.number::text),6),'0')"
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
        ),
        "NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)",
        "c.serial",
        "cus",
    )
)
register(
    Provider(
        "Contacts",
        "customers_contact x JOIN customers_person p ON p.id=x.person_id "
        "JOIN customers_customer c ON c.id=x.customer_id",
        f"""p.name,c.name||' · '||{C},concat_ws(' · ',c.status,CASE WHEN x.archived THEN 'Archived contact' END),
    '/customers/'||c.id||'?tab=contacts#'||x.id,x.id""",
        ("p.name", "p.email", "p.phone", "x.role", "c.name"),
        "NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)",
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
        ),
        number="a.number",
        prefix="eq",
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
        )
    )


register(Provider("Projects",
    "projects_project p JOIN customers_customer c ON c.id=p.customer_id LEFT JOIN projects_website s ON s.id=p.site_id LEFT JOIN customers_location l ON l.id=p.location_id",
    """p.name, concat_ws(' · ','PRJ-'||lpad(p.number::text,greatest(length(p.number::text),6),'0'),p.kind,c.name),
    concat_ws(' · ',CASE WHEN p.archived THEN 'Archived' ELSE p.status END,c.status),'/projects/'||p.id,p.id""",
    ("p.name","c.name","s.domain","s.name","l.name","p.kind","p.status"),number="p.number",prefix="prj"))
register(Provider("Websites","projects_website s JOIN customers_customer c ON c.id=s.customer_id",
    "s.name,concat_ws(' · ',s.domain,c.name),c.status,'/projects?site='||s.id,s.id",
    ("s.name","s.domain","s.platform","c.name")))

for category, kind, prefix in (("Tickets", "ticket", "TKT"), ("Work orders", "order", "WO")):
    register(Provider(
        category, "service_record t LEFT JOIN customers_customer c ON c.id=t.customer_id",
        f"""t.title, concat_ws(' · ','{prefix}-'||lpad(t.number::text,greatest(length(t.number::text),6),'0'),c.name),
        concat_ws(' · ',CASE WHEN t.archived THEN 'Archived' ELSE t.status END,c.status),'/service/'||t.id,t.id""",
        ("t.title", "c.name"), f"t.kind='{kind}'", "t.number", prefix.lower()
    ))


def results(raw, category=None, offset=0):
    term = unicodedata.normalize("NFC", raw.strip()).lower()
    if not term:
        return []
    hits = []
    with connection.cursor() as cur:
        for name, provider in providers.items():
            if category and name != category:
                continue
            sql, args = provider.query(term, raw, offset)
            cur.execute(sql, args)
            rows = cur.fetchall()
            if rows:
                hits.append(
                    dict(
                        category=name,
                        more=len(rows) > 8,
                        score=rows[0][5],
                        items=[
                            dict(
                                name=r[0],
                                why=r[6],
                                context=r[1],
                                status=r[2],
                                url=r[3],
                                id=str(r[4]),
                            )
                            for r in rows[:8]
                        ],
                    )
                )
    return sorted(hits, key=lambda group: -group["score"])


@api_view(["POST"])
@parser_classes([JSONParser])
@permission_classes([BusinessAccess])
def search(request):
    q = request.data.get("q") if isinstance(request.data, dict) else None
    if not isinstance(q, str) or len(q) > 512 or "\0" in q:
        raise ValidationError("Check the search text.")
    try:
        q.encode("utf-8")
    except UnicodeError:
        raise ValidationError("Check the search text.") from None
    category = request.data.get("category")
    offset = request.data.get("offset", 0)
    if (
        (
            category is not None
            and (not isinstance(category, str) or category not in providers)
        )
        or type(offset) != int
        or not 0 <= offset <= 2147483647
    ):
        raise ValidationError("Invalid result page.")
    return Response(results(q, category, offset))
