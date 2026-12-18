"""Allowlisted owner-visible, reusable descriptions only. No values from closed records."""

from django.db import connection
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .catalog import COMPONENTS, LIMITS, TYPES
from .policy import BusinessAccess


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
def suggest(request):
    d = request.data
    if not isinstance(d, dict) or not all(
        isinstance(d.get(k, ""), str)
        and len(d.get(k, "")) <= 250
        and "\0" not in d.get(k, "")
        for k in ("field", "q", "maker", "component")
    ):
        raise ValidationError("Invalid suggestion query.")
    field, q, maker, component = [
        d.get(k, "").strip() for k in ("field", "q", "maker", "component")
    ]
    base = "customers_customer c"
    where = "c.status NOT IN ('Archived','Do Not Engage') AND NOT EXISTS (SELECT FROM customers_merge m WHERE m.source_id=c.id)"
    params = []
    if component=="Website" and field in ("platform","hosting","registrar"):
        base+=" JOIN projects_website s ON s.customer_id=c.id"
        where+=" AND EXISTS (SELECT FROM projects_project p WHERE p.site_id=s.id AND NOT p.archived)"
        expr={"platform":"s.platform","hosting":"s.metadata->>'hosting'","registrar":"s.metadata->>'registrar'"}[field]
    elif not component and field in ("industry", "tags"):
        expr = "regexp_replace(c.industry,'[[:space:]]+',' ','g')"
        if field=="industry":
            q=" ".join(q.split())
        if field == "tags":
            base += " CROSS JOIN LATERAL unnest(string_to_array(c.tags,',')) AS t(tag)"
            expr = "t.tag"
    else:
        base += " JOIN equipment_asset a ON a.customer_id=c.id"
        where += " AND a.retired IS NULL"
        if component and field in COMPONENTS.get(component, []) and field not in LIMITS:
            base += " CROSS JOIN LATERAL jsonb_array_elements(a.inventory) item"
            where += " AND item->>'kind'=%s AND a.category<>%s"
            params.extend([component, TYPES[0]])
            expr = f"item->>'{field}'"
            brand = "item->>'manufacturer'"
        elif not component and field in ("manufacturer", "name", "model", "firmware"):
            expr = f"a.{field}"
            brand = "a.manufacturer"
        else:
            raise ValidationError("Unsupported suggestion field.")
        if maker and field == "model":
            where += f" AND lower(btrim({brand}))=lower(%s)"
            params.append(maker)
    pattern = connection.ops.prep_for_like_query(q.lower())
    with connection.cursor() as cur:
        cur.execute(
            f"""WITH candidates AS (SELECT btrim({expr}) val FROM {base} WHERE {where})
            SELECT min(val) FROM candidates WHERE val<>'' AND lower(val) LIKE %s
            GROUP BY lower(val) ORDER BY (lower(val) LIKE %s) DESC,count(*) DESC,lower(val) LIMIT 8""",
            [*params, "%" + pattern + "%", pattern + "%"],
        )
        return Response([r[0] for r in cur.fetchall()])
