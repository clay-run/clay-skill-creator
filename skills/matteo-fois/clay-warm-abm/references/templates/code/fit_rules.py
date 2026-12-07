import json
import re

# Rules-first fit from CRM fields (free). The research agent only runs when these fields are missing.
# Clay code node: Python standard library only. The ICP block is filled in by scripts/render.py.
ICP = json.loads(r'''__ICP_JSON__''')

EX = ICP.get("exclusions") or {}
SEGMENT_INDUSTRIES = [(s["key"], {i.upper() for i in s.get("industries", [])}, [w.lower() for w in s.get("keywords", [])])
                      for s in ICP["segments"]]
REGIONS = [(r["name"], {c.lower() for c in r["countries"]}) for r in ICP["regions"]]
EMP_MIN, EMP_MAX = ICP["employees"]["min"], ICP["employees"]["max"]
FLOOR = float(ICP["revenue_floor"])
COMPETITOR_INDUSTRIES = {i.upper() for i in EX.get("competitor_industries", [])}
COMPETITOR_WORDS = [w.lower() for w in EX.get("competitor_words", [])]
B2C_INDUSTRIES = {i.upper() for i in EX.get("b2c_industries", [])}
B2C_WORDS = [w.lower() for w in EX.get("b2c_words", [])]
PRE_REVENUE_WORDS = [w.lower() for w in EX.get("pre_revenue_words", [])]
EXCLUDED_DOMAINS = {d.lower() for d in EX.get("other_excluded_domains", [])}
_CUST = ((ICP.get("crm_markers") or {}).get("customer") or {}).get("value") or "customer"
CUSTOMER_VALUES = {str(v).strip().lower() for v in (_CUST if isinstance(_CUST, list) else [_CUST]) if str(v).strip()}  # one value or a list (Salesforce: "Customer - Direct", "Customer - Channel")


def _get(context, key):
    try:
        v = context.get_input(key)
    except Exception:
        return None
    return None if v in ("", None) else v


def _num(v):
    if v is None:
        return None
    try:
        return float(str(v).replace(",", "").replace("$", ""))
    except (TypeError, ValueError):
        pass
    m = re.match(r"\s*\$?([0-9.]+)\s*([KMB]?)", str(v).upper())
    if not m:
        return None
    try:
        return float(m.group(1)) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]
    except ValueError:
        return None


UNIT = {"": 1.0, "K": 1e3, "THOUSAND": 1e3, "M": 1e6, "MM": 1e6, "MILLION": 1e6, "B": 1e9, "BN": 1e9, "BILLION": 1e9}
_TOK = re.compile(r"\$?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(THOUSAND|MILLION|BILLION|MM|BN|K|M|B)?\b")


def parse_revenue(v):
    """Revenue as (low, high) in dollars, or None when unknown.
    Handles numbers, commas, $, K/M/B on one or both sides, ranges (1-10M, 1,000,000-5,000,000, 1M to 5M),
    'Over 10M', '10M+', 'Under 1M', 'Less than 500K'. Anything else is unknown, never a tiny number."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return (float(v), float(v)) if v >= 0 else None
    s = str(v).strip().upper().replace("\u2013", "-").replace("\u2014", "-")
    if not s or s in ("NONE", "NULL", "N/A", "UNKNOWN", "-"):
        return None
    over = s.startswith(("OVER", "MORE THAN", "ABOVE", ">")) or s.endswith("+")
    under = s.startswith(("UNDER", "LESS THAN", "BELOW", "<", "UP TO"))
    toks = [(float(n.replace(",", "")), (u or "")) for n, u in _TOK.findall(s)]
    if not toks or len(toks) > 2:
        return None
    if len(toks) == 2:
        (a, ua), (b, ub) = toks
        ua, ub = ua or ub, ub or ua  # "1-10M": the unit on one side applies to both
        lo, hi = a * UNIT[ua], b * UNIT[ub]
        return (min(lo, hi), max(lo, hi))
    n, u = toks[0]
    x = n * UNIT[u]
    if over:
        return (x, float("inf"))
    if under:
        return (0.0, x * 0.999999)
    return (x, x)


def _money(x):
    if x == float("inf"):
        return "+"
    if x >= 1e3:
        x = round(x / 1e3) * 1e3
    for div, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if x >= div:
            return "$" + ("%.1f" % (x / div)).rstrip("0").rstrip(".") + unit
    return "$" + str(int(x))


def handler(context):
    industry = re.sub(r"[^A-Z0-9]+", "_", str(_get(context, "industry") or "").upper().replace("&", " AND ")).strip("_")
    country = str(_get(context, "country") or "").strip().lower()
    employees = _num(_get(context, "employees"))
    raw_revenue = _get(context, "revenue")
    if raw_revenue is None:
        raw_revenue = _get(context, "revenue_batch")
    rev = parse_revenue(raw_revenue)
    # Gate on the upper bound (a $1M-5M company passes a $2M floor); describe it by its midpoint.
    revenue = None if rev is None else (rev[0] if rev[1] == float("inf") else (rev[0] + rev[1]) / 2)
    text = " ".join(str(_get(context, k) or "") for k in ("description", "about")).strip()
    low = text.lower()
    domain = str(_get(context, "domain") or "").strip().lower()

    region = "Unknown" if not country else next((name for name, cs in REGIONS if country in cs), "Other")
    employee_band = ("unknown" if employees is None else "small" if employees < EMP_MIN
                     else "core" if employees <= EMP_MAX else "large")
    revenue_band = "unknown" if rev is None else "above_floor" if rev[1] >= FLOOR else "below_floor"
    consumer = industry in B2C_INDUSTRIES or any(w in low for w in B2C_WORDS)
    competitor = ((not COMPETITOR_INDUSTRIES or industry in COMPETITOR_INDUSTRIES) and any(w in low for w in COMPETITOR_WORDS)) \
        or (domain and domain in EXCLUDED_DOMAINS)
    pre_revenue = (rev is not None and rev[1] == 0) or any(w in low for w in PRE_REVENUE_WORDS)
    segment = "other"
    for key, industries, words in SEGMENT_INDUSTRIES:
        if (industry and industry in industries) or (words and any(w in low for w in words)):
            segment = key
            break
    needs_research = not industry or region == "Unknown" or (employees is None and revenue is None)

    evidence = (f"CRM: {industry or 'no industry'}, {int(employees) if employees is not None else '?'} employees, "
                f"revenue {(_money(rev[0]) + ('+' if rev[1] == float('inf') else '' if rev[0] == rev[1] else ' to ' + _money(rev[1]))) if rev is not None else 'unknown'}, {country.title() or 'no HQ'}.")
    return {
        "hq_region": region, "revenue_band": revenue_band, "employee_band": employee_band, "segment": segment,
        "competitor": bool(competitor), "consumer_business": consumer, "pre_revenue_or_solo": pre_revenue,
        "fit_evidence": evidence, "needs_research": needs_research,
        "customer": str(_get(context, "lifecycle") or "").strip().lower() in CUSTOMER_VALUES,
    }
