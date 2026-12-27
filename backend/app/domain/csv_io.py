"""Reading the four CSV exports into rows and lookup tables.

Only structural problems (not UTF-8, missing columns) raise
:class:`CsvFormatError`; bad *values* are left to the rules.
"""

from __future__ import annotations

import csv
import io

from app.domain.cleaning import clean_text, normalise_email
from app.domain.models import Employee

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "agents": (
        "agent_id", "agent_name", "description", "owner_email", "environment",
        "created_date", "last_modified_date", "last_used_date", "sensitivity_label",
        "external_sharing", "authentication", "write_actions", "data_sources",
        "allocated_credits", "exported_at",
    ),
    "employees": (
        "employee_email", "full_name", "department", "manager_email",
        "employment_status", "termination_date",
    ),
    "connectors": ("connector_name", "risk_tier", "category"),
    "exemptions": ("exemption_id", "agent_id", "reason", "approved_by", "expires_on"),
}


class CsvFormatError(ValueError):
    """The file cannot be read as the expected CSV export."""


def read_csv(content: bytes, kind: str) -> list[dict[str, str]]:
    """Decode UTF-8 (BOM tolerated) and return rows as dicts.

    Header names are trimmed and lower-cased so ' Agent_ID' still matches.
    Missing cells become ''.
    """
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvFormatError(f"{kind}.csv is not valid UTF-8") from exc
    # NUL characters are never meaningful in these exports and PostgreSQL text cannot
    # store them; dropping them keeps the import from crashing on a bad row (section 9).
    text = text.replace("\x00", "")
    reader = csv.reader(io.StringIO(text, newline=""))
    header = [h.strip().lower() for h in next(reader, [])]
    missing = [c for c in REQUIRED_COLUMNS[kind] if c not in header]
    if missing:
        raise CsvFormatError(f"{kind}.csv is missing columns: {', '.join(missing)}")
    rows = []
    for cells in reader:
        if not any(cell.strip() for cell in cells):
            continue  # skip fully empty lines
        padded = cells + [""] * (len(header) - len(cells))
        rows.append(dict(zip(header, padded, strict=False)))
    return rows


def build_directory(rows: list[dict[str, str]]) -> dict[str, Employee]:
    """HR directory keyed by normalised email (BR-01 applied defensively)."""
    directory: dict[str, Employee] = {}
    for row in rows:
        email = normalise_email(row.get("employee_email"))
        if not email:
            continue
        directory[email] = Employee(
            email=email,
            full_name=clean_text(row.get("full_name")),
            department=clean_text(row.get("department")),
            manager_email=normalise_email(row.get("manager_email")),
            employment_status=clean_text(row.get("employment_status")),
        )
    return directory


def build_catalog(rows: list[dict[str, str]]) -> dict[str, tuple[str, str]]:
    """Connector catalog: lower-case name -> (display name, risk tier) (BR-09).

    A tier outside Low/Medium/High is treated as High (riskier value).
    """
    catalog: dict[str, tuple[str, str]] = {}
    for row in rows:
        name = clean_text(row.get("connector_name"))
        if not name:
            continue
        tier = clean_text(row.get("risk_tier")).capitalize()
        catalog[name.lower()] = (name, tier if tier in ("Low", "Medium", "High") else "High")
    return catalog
