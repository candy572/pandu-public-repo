"""Import and cleaning rules: BR-01 and BR-03 to BR-09.

Each parser returns ``(value, issue)`` where ``issue`` is ``None`` or the
issue code to log. Parsers never raise on bad input (NFR: the import never
crashes on a bad row).
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta, timezone

from app.domain.models import CleanAgent, ConnectorUse

# BR-03: the only accepted shapes. re.ASCII stops \d matching non-ASCII digits.
# Fractional seconds (e.g. ":00.123") are accepted by product decision; they
# never move the calendar date, so their value is ignored.
_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})", re.ASCII)
_DATETIME_RE = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})?",
    re.ASCII,
)
_CREDITS_RE = re.compile(r"\d+", re.ASCII)

YES_VALUES = frozenset({"Y", "YES", "TRUE", "1"})
NO_VALUES = frozenset({"N", "NO", "FALSE", "0"})
SENSITIVITY_LABELS = ("public", "internal", "confidential", "highly confidential")
AUTH_METHODS = ("sso", "service account", "none")
TIER_RANK = {"Low": 0, "Medium": 1, "High": 2}


def clean_text(value: str | None) -> str:
    """BR-01: trim surrounding spaces from every value (None becomes '')."""
    return (value or "").strip()


def normalise_agent_id(value: str | None) -> str:
    """BR-01: trim and upper-case an agent id (' agt-0042' -> 'AGT-0042')."""
    return clean_text(value).upper()


def normalise_email(value: str | None) -> str:
    """BR-01: trim and lower-case an email address."""
    return clean_text(value).lower()


def normalise_label(value: str | None) -> str:
    """BR-06/BR-07: lower-case, '-' and '_' to spaces, collapse spaces."""
    text = clean_text(value).lower().replace("-", " ").replace("_", " ")
    return " ".join(text.split())


def _parse_offset(text: str | None) -> timezone:
    if text is None or text == "Z":
        return UTC  # BR-03: no offset means UTC
    sign = 1 if text[0] == "+" else -1
    hours, minutes = int(text[1:3]), int(text[4:6])
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def parse_iso_date(value: str | None) -> date | None:
    """BR-03: parse a date or ISO date-time to its UTC calendar date.

    Returns ``None`` for blank *and* invalid input; use :func:`parse_date_field`
    when the difference matters.
    """
    text = clean_text(value)
    try:
        if match := _DATE_RE.fullmatch(text):
            year, month, day = (int(part) for part in match.groups())
            return date(year, month, day)
        if match := _DATETIME_RE.fullmatch(text):
            year, month, day, hour, minute = (int(p) for p in match.groups()[:5])
            second = int(match.group(6) or 0)
            moment = datetime(
                year, month, day, hour, minute, second, tzinfo=_parse_offset(match.group(7))
            )
            return moment.astimezone(UTC).date()
    except ValueError:  # e.g. 2026-02-31 or an offset of +25:00
        return None
    return None


def parse_date_field(value: str | None, field: str, as_of: date) -> tuple[date | None, str | None]:
    """BR-03 + BR-04: validate a date field and return ``(date, issue)``."""
    text = clean_text(value)
    if not text:
        return None, None  # blank is not an issue in itself
    parsed = parse_iso_date(text)
    if parsed is None:
        return None, f"INVALID_DATE:{field}"
    if parsed > as_of:
        return None, f"FUTURE_DATE:{field}"
    return parsed, None


def parse_bool(value: str | None, field: str) -> tuple[bool, str | None]:
    """BR-05: yes/no field; anything unrecognised counts as yes (riskier)."""
    text = clean_text(value).upper()
    if text in YES_VALUES:
        return True, None
    if text in NO_VALUES:
        return False, None
    return True, f"INVALID_BOOLEAN:{field}"


def parse_sensitivity(value: str | None) -> tuple[str, str | None]:
    """BR-06: normalised label, or 'highly confidential' when invalid."""
    label = normalise_label(value)
    if label in SENSITIVITY_LABELS:
        return label, None
    return "highly confidential", "INVALID_SENSITIVITY"


def parse_authentication(value: str | None) -> tuple[str, str | None]:
    """BR-07: normalised method, or 'none' when invalid."""
    method = normalise_label(value)
    if method in AUTH_METHODS:
        return method, None
    return "none", "INVALID_AUTHENTICATION"


def parse_credits(value: str | None) -> tuple[int, str | None]:
    """BR-08: digits only; anything else is 0 with INVALID_CREDITS."""
    text = clean_text(value)
    if _CREDITS_RE.fullmatch(text):
        return int(text), None
    return 0, "INVALID_CREDITS"


def parse_connectors(
    value: str | None, catalog: dict[str, tuple[str, str]]
) -> tuple[list[ConnectorUse], list[str]]:
    """BR-09: split on ';', de-duplicate, resolve against the catalog.

    ``catalog`` maps lower-case name -> (display name, risk tier). Unknown
    connectors are logged once each and count as High risk.
    """
    uses: list[ConnectorUse] = []
    issues: list[str] = []
    seen: set[str] = set()
    for part in (value or "").split(";"):
        name = part.strip()
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)
        if key in catalog:
            display, tier = catalog[key]
            uses.append(ConnectorUse(name=display, risk_tier=tier, in_catalog=True))
        else:
            uses.append(ConnectorUse(name=name, risk_tier="High", in_catalog=False))
            issues.append("UNKNOWN_CONNECTOR")
    return uses, issues


def highest_tier(connectors: list[ConnectorUse]) -> str | None:
    """Highest risk tier among an agent's connectors, ``None`` when it has none."""
    if not connectors:
        return None
    return max((c.risk_tier for c in connectors), key=lambda tier: TIER_RANK.get(tier, 2))


def clean_agent_row(
    row: dict[str, str], catalog: dict[str, tuple[str, str]], as_of: date
) -> CleanAgent:
    """Apply BR-01 and BR-03..BR-09 to one raw ``agents.csv`` row."""
    issues: list[str] = []

    def take(pair):  # collect the issue, return the value
        value, issue = pair
        if issue:
            issues.append(issue)
        return value

    dates = {
        name: take(parse_date_field(row.get(name), name, as_of))
        for name in ("created_date", "last_modified_date", "last_used_date")
    }
    sensitivity = take(parse_sensitivity(row.get("sensitivity_label")))
    external = take(parse_bool(row.get("external_sharing"), "external_sharing"))
    authentication = take(parse_authentication(row.get("authentication")))
    write_actions = take(parse_bool(row.get("write_actions"), "write_actions"))
    connectors, connector_issues = parse_connectors(row.get("data_sources"), catalog)
    issues.extend(connector_issues)
    credits = take(parse_credits(row.get("allocated_credits")))

    return CleanAgent(
        agent_id=normalise_agent_id(row.get("agent_id")),
        agent_name=clean_text(row.get("agent_name")),
        description=clean_text(row.get("description")),
        owner_email=normalise_email(row.get("owner_email")),
        environment=clean_text(row.get("environment")),
        created_date=dates["created_date"],
        last_modified_date=dates["last_modified_date"],
        last_used_date=dates["last_used_date"],
        sensitivity=sensitivity,
        external_sharing=external,
        authentication=authentication,
        write_actions=write_actions,
        connectors=connectors,
        allocated_credits=credits,
        issues=issues,
    )
