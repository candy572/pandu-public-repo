"""Independent re-implementation of BUILD_SPEC.md section 6 — a test oracle.

Written straight from the spec text as one procedural function, deliberately
*without* importing anything from ``app.domain``. If the engine and this file
ever disagree, one of them misreads the spec. Product decisions taken with the
user are applied here too (see README "Assumptions"):

* exemption with bad/expired date counts as EXPIRED before UNKNOWN_AGENT;
* fractional seconds in date-times are accepted;
* blank agent_id rows are rejected;
* an unrecognised employment status means owner Unknown / not reachable.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

DATE_SHAPE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
DATETIME_SHAPE = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]+)?)?(Z|[+-][0-9]{2}:[0-9]{2})?"
)


def _date(raw):
    """Return ('ok', date) / ('blank', None) / ('bad', None) for a BR-03 value."""
    s = (raw or "").strip()
    if not s:
        return "blank", None
    try:
        if DATE_SHAPE.fullmatch(s):
            return "ok", date.fromisoformat(s)
        if DATETIME_SHAPE.fullmatch(s):
            moment = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=UTC)
            return "ok", moment.astimezone(UTC).date()
    except ValueError:
        pass
    return "bad", None


def _exported(raw):
    s = (raw or "").strip().replace("Z", "+00:00")
    try:
        moment = datetime.fromisoformat(s)
    except ValueError:
        return datetime(1, 1, 1, tzinfo=UTC)
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone(UTC)


def _label(raw):
    return " ".join((raw or "").strip().lower().replace("-", " ").replace("_", " ").split())


def _half_up(value):
    return float(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def oracle(agents, employees, connectors, exemptions, as_of, price, mailbox):
    """Return (summary, per_agent) where per_agent maps id -> dict of derived values."""
    mailbox = mailbox.lower()
    people = {}
    for e in employees:
        email = (e.get("employee_email") or "").strip().lower()
        if email:
            people[email] = {"manager": (e.get("manager_email") or "").strip().lower(),
                             "status": (e.get("employment_status") or "").strip().lower()}
    catalog = {}
    for c in connectors:
        name = (c.get("connector_name") or "").strip()
        if name:
            tier = (c.get("risk_tier") or "").strip().capitalize()
            catalog[name.lower()] = tier if tier in ("Low", "Medium", "High") else "High"

    # BR-02 on rows with a usable id.
    winner = {}
    for pos, row in enumerate(agents):
        aid = (row.get("agent_id") or "").strip().upper()
        if not aid:
            continue
        key = (_exported(row.get("exported_at")), pos)
        if aid not in winner or key >= winner[aid][0]:
            winner[aid] = (key, row)
    usable = sum(1 for r in agents if (r.get("agent_id") or "").strip())
    duplicates = usable - len(winner)

    # BR-14 exemptions.
    exemption_problems = Counter()
    valid_until = {}
    for x in exemptions:
        aid = (x.get("agent_id") or "").strip().upper()
        kind, d = _date(x.get("expires_on"))
        if kind != "ok" or d < as_of:
            exemption_problems["EXEMPTION_EXPIRED"] += 1
        elif aid not in winner:
            exemption_problems["EXEMPTION_UNKNOWN_AGENT"] += 1
        else:
            valid_until[aid] = max(valid_until.get(aid, d), d)

    per_agent = {}
    for aid, (_, row) in winner.items():
        issues = []
        dates = {}
        for f in ("created_date", "last_modified_date", "last_used_date"):
            kind, d = _date(row.get(f))
            if kind == "bad":
                issues.append(f"INVALID_DATE:{f}")
                d = None
            elif kind == "ok" and d > as_of:
                issues.append(f"FUTURE_DATE:{f}")
                d = None
            dates[f] = d

        sens = _label(row.get("sensitivity_label"))
        if sens not in ("public", "internal", "confidential", "highly confidential"):
            issues.append("INVALID_SENSITIVITY")
            sens = "highly confidential"
        flags = {}
        for f in ("external_sharing", "authentication", "write_actions"):
            if f == "authentication":
                auth = _label(row.get(f))
                if auth not in ("sso", "service account", "none"):
                    issues.append("INVALID_AUTHENTICATION")
                    auth = "none"
                continue
            v = (row.get(f) or "").strip().upper()
            if v in ("Y", "YES", "TRUE", "1"):
                flags[f] = True
            elif v in ("N", "NO", "FALSE", "0"):
                flags[f] = False
            else:
                issues.append(f"INVALID_BOOLEAN:{f}")
                flags[f] = True

        tiers, seen = [], set()
        for part in (row.get("data_sources") or "").split(";"):
            name = part.strip().lower()
            if not name or name in seen:
                continue
            seen.add(name)
            if name in catalog:
                tiers.append(catalog[name])
            else:
                issues.append("UNKNOWN_CONNECTOR")
                tiers.append("High")
        credits_raw = (row.get("allocated_credits") or "").strip()
        if re.fullmatch(r"[0-9]+", credits_raw):
            credits = int(credits_raw)
        else:
            issues.append("INVALID_CREDITS")
            credits = 0

        owner = (row.get("owner_email") or "").strip().lower()
        if not owner:
            status = "Unknown"
            issues.append("OWNER_MISSING")
        elif owner not in people or people[owner]["status"] not in ("active", "on leave", "terminated"):
            status = "Unknown"
            issues.append("OWNER_NOT_FOUND")
        elif people[owner]["status"] == "terminated":
            status = "Terminated"
            issues.append("OWNER_TERMINATED")
        else:
            status = "Active"
        orphaned = status != "Active"

        recent = [d for d in (dates["last_used_date"], dates["last_modified_date"]) if d]
        last = max(recent) if recent else dates["created_date"]
        if last is None:
            issues.append("NO_USABLE_DATES")
            days, stage = None, "Data issue"
        else:
            days = (as_of - last).days
            stage = ("Active" if days < 30 else "Notify" if days < 34 else "Warn" if days < 37
                     else "Disable" if days < 90 else "Retire")
        if aid in valid_until and stage in ("Notify", "Warn", "Disable", "Retire"):
            stage = "Exempt"

        rank = {"Low": 0, "Medium": 1, "High": 2}
        top = max(tiers, key=rank.get) if tiers else None
        points = ({"public": 0, "internal": 10, "confidential": 25, "highly confidential": 40}[sens]
                  + (20 if flags["external_sharing"] else 0)
                  + {"sso": 0, "service account": 5, "none": 15}[auth]
                  + (10 if flags["write_actions"] else 0)
                  + {None: 0, "Low": 0, "Medium": 5, "High": 10}[top]
                  + (15 if orphaned else 0)
                  + (5 if not (row.get("description") or "").strip() else 0))
        score = min(points, 100)
        band = "Critical" if score >= 75 else "High" if score >= 50 else "Medium" if score >= 25 else "Low"

        def reachable(email):
            return email in people and people[email]["status"] in ("active", "on leave")

        recipients = []
        if stage in ("Notify", "Warn", "Disable", "Retire"):
            if status == "Active":
                oc = owner
            elif status == "Terminated":
                mgr = people[owner]["manager"]
                oc = mgr if reachable(mgr) else None
            else:
                oc = None
            mc = None
            if oc:
                mgr = people.get(oc, {}).get("manager", "")
                mc = mgr if reachable(mgr) else None
            chosen = [oc] if stage == "Notify" else [oc, mc] if stage == "Warn" else [oc, mc, mailbox]
            recipients = sorted({p.lower() for p in chosen if p}) or [mailbox]

        reasons_hit = band in ("High", "Critical") or orphaned or stage in ("Disable", "Retire", "Data issue")
        per_agent[aid] = {"stage": stage, "days_inactive": days, "risk_score": score, "risk_band": band,
                          "owner_status": status, "orphaned": orphaned, "issues": sorted(issues),
                          "notice_recipients": recipients, "in_queue": reasons_hit, "credits": credits}

    band_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    queue = sorted((a for a, v in per_agent.items() if v["in_queue"]),
                   key=lambda a: (band_order[per_agent[a]["risk_band"]], -per_agent[a]["risk_score"],
                                  per_agent[a]["days_inactive"] is None, -(per_agent[a]["days_inactive"] or 0), a))
    values = list(per_agent.values())
    notified = [v for v in values if v["notice_recipients"]]
    reclaim = sum(v["credits"] for v in values if v["stage"] in ("Disable", "Retire"))
    issues = Counter(code for v in values for code in v["issues"])
    summary = {
        "as_of_date": as_of.isoformat(),
        "rows_in_file": len(agents),
        "duplicate_rows_removed": duplicates,
        "agents_in_register": len(values),
        "stage_counts": {s: sum(v["stage"] == s for v in values)
                         for s in ("Active", "Notify", "Warn", "Disable", "Retire", "Exempt", "Data issue")},
        "risk_band_counts": {b: sum(v["risk_band"] == b for v in values)
                             for b in ("Low", "Medium", "High", "Critical")},
        "average_risk_score": _half_up(Decimal(sum(v["risk_score"] for v in values)) / len(values)) if values else 0.0,
        "orphaned_agents": sum(v["orphaned"] for v in values),
        "review_queue_size": len(queue),
        "review_queue_top_10": queue[:10],
        "notifications_by_stage": {s: sum(v["stage"] == s for v in notified)
                                   for s in ("Notify", "Warn", "Disable", "Retire")},
        "notifications_to_governance_mailbox": sum(mailbox in v["notice_recipients"] for v in notified),
        "total_allocated_credits": sum(v["credits"] for v in values),
        "reclaimable_credits": reclaim,
        "reclaimable_usd": _half_up(Decimal(reclaim) * price),
        "issue_counts": dict(sorted(issues.items())),
        "exemption_issue_counts": {"EXEMPTION_UNKNOWN_AGENT": exemption_problems["EXEMPTION_UNKNOWN_AGENT"],
                                   "EXEMPTION_EXPIRED": exemption_problems["EXEMPTION_EXPIRED"]},
        "valid_exemptions": len(valid_until),
    }
    return summary, per_agent
