"""Registered internal projections. No dynamic model names, URL targets or vault joins."""

import re
import unicodedata
from dataclasses import dataclass
from django.db import connection
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from .policy import Owner


@dataclass(frozen=True)
class Provider:
    category: str
    table: str
    projection: str  # name, subtitle, status, internal link, stable id
    fields: tuple
    scope: str = "true"
    number: str = ""
    prefix: str = ""

    def query(self, term, raw):
        matches, exact, scores, args = [], [], [], {"q": term, "raw": raw}
        for field in self.fields:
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
            exact.append(f"{col} = %({arg})s")
            matches.append(f"{col} LIKE %(like_{arg})s")
            if len(term) >= 3 and field not in ("a.mac", "a.serial", "l.payload"):
                matches.append(f"{col} %% %(q)s")
                scores.append(f"similarity({col}, %(q)s)")
        if self.number:
            ref = re.fullmatch(f"(?:{self.prefix}[- ]?)?([0-9]{{1,18}})", term)
            if ref:
                args["n"] = int(ref[1])
                exact.append(self.number + " = %(n)s")
                matches.append(exact[-1])
        rank = (
            "CASE WHEN ("
            + " OR ".join(exact)
            + ") THEN 2 ELSE "
            + ("greatest(" + ",".join(scores) + ")" if scores else "0")
            + " END"
        )
        if self.category == "QR":
            rank = "CASE WHEN l.payload = %(raw)s THEN 3 ELSE " + rank + " END"
        return (
            f"""SELECT {self.projection}, {rank} AS score FROM {self.table}
            WHERE ({self.scope}) AND ({" OR ".join(matches)})
            ORDER BY score DESC, 1, 5 LIMIT 9""",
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
        "customers_customer c",
        f"c.name, concat_ws(' · ',{C},nullif(c.legal_name,'')),c.status,'/customers/'||c.id,c.id",
        ("c.name", "c.legal_name", "c.website"),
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
        ("p.name",),
        "NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)",
    )
)
register(
    Provider(
        "Equipment",
        "equipment_asset a JOIN customers_customer c ON c.id=a.customer_id",
        f"""a.name,concat_ws(' · ',c.name,{E},nullif(a.manufacturer,''),nullif(a.model,''),nullif(a.serial,'')),
    concat_ws(' · ',c.status,CASE WHEN a.retired IS NOT NULL THEN 'Retired' END),'/equipment/'||a.id,a.id""",
        ("a.name", "a.manufacturer", "a.model", "a.serial", "a.mac"),
        number="a.number",
        prefix="eq",
    )
)
for group, form, route in [("Documents", "false", "files"), ("Forms", "true", "forms")]:
    register(
        Provider(
            group,
            "files_node n",
            f"""n.name,concat_ws(' · ',nullif(n.category,''),'v'||n.current,
        (SELECT string_agg(c.name,', ' ORDER BY c.name) FROM files_link l JOIN customers_customer c ON c.id=l.customer_id WHERE l.node_id=n.id)),
        concat_ws(' · ',CASE WHEN n.state='archive' THEN 'Archived' END,
        (SELECT string_agg(DISTINCT c.status,', ') FROM files_link l JOIN customers_customer c ON c.id=l.customer_id
         WHERE l.node_id=n.id AND c.status IN ('Do Not Engage','Archived'))),
        '/{route}?record='||n.id,n.id""",
            ("n.name",),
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
        ("l.payload",),
        "NOT l.retired",
    )
)


def results(raw):
    term = unicodedata.normalize("NFC", raw.strip()).lower()
    if not term:
        return []
    hits = []
    with connection.cursor() as cur:
        for name, provider in providers.items():
            sql, args = provider.query(term, raw)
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
@permission_classes([Owner])
def search(request):
    q = request.data.get("q") if isinstance(request.data, dict) else None
    if not isinstance(q, str) or len(q) > 512 or "\0" in q:
        raise ValidationError("Check the search text.")
    try:
        q.encode("utf-8")
    except UnicodeError:
        raise ValidationError("Check the search text.") from None
    return Response(results(q))
