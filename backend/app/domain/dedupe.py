"""BR-02: duplicate agent rows.

Rows with the same normalised ``agent_id`` are one agent. The row with the
latest ``exported_at`` wins; on a tie the row that appears later in the file
wins. Note the later row does *not* always win: an earlier row with a newer
``exported_at`` beats it.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.cleaning import normalise_agent_id

_OLDEST = datetime.min.replace(tzinfo=UTC)


def parse_exported_at(value: str | None) -> datetime:
    """Parse ``exported_at`` (ISO 8601, UTC) to an aware datetime.

    The spec says this column is always valid. As a safety net an unreadable
    value sorts as the oldest possible export instead of crashing the import.
    """
    text = (value or "").strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return _OLDEST
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def deduplicate(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], int]:
    """Return ``(kept_rows, rows_removed)``; kept rows stay in first-seen order.

    Comparing ``(exported_at, position)`` gives both tie-break rules at once:
    a later position only wins when ``exported_at`` is equal.
    """
    best: dict[str, tuple[datetime, int]] = {}
    for position, row in enumerate(rows):
        key = normalise_agent_id(row.get("agent_id"))
        candidate = (parse_exported_at(row.get("exported_at")), position)
        if key not in best or candidate >= best[key]:
            best[key] = candidate
    winners = sorted(position for _, position in best.values())
    kept = [rows[position] for position in winners]
    return kept, len(rows) - len(kept)
