"""Ownership and notice rules: BR-10 and BR-18."""

from __future__ import annotations

from app.domain.models import Employee, OwnerStatus, Stage

REACHABLE_STATUSES = frozenset({"active", "on leave"})
NOTICE_STAGES = (Stage.NOTIFY, Stage.WARN, Stage.DISABLE, Stage.RETIRE)

Directory = dict[str, Employee]


def owner_status(owner_email: str, directory: Directory) -> tuple[OwnerStatus, str | None]:
    """BR-10: classify the owner and return ``(status, issue)``.

    Active and On Leave both count as an Active owner. A status the rules do
    not know is treated like an owner that cannot be found (see README
    Assumptions).
    """
    if not owner_email:
        return OwnerStatus.UNKNOWN, "OWNER_MISSING"
    person = directory.get(owner_email)
    if person is None:
        return OwnerStatus.UNKNOWN, "OWNER_NOT_FOUND"
    status = person.employment_status.lower()
    if status in REACHABLE_STATUSES:
        return OwnerStatus.ACTIVE, None
    if status == "terminated":
        return OwnerStatus.TERMINATED, "OWNER_TERMINATED"
    return OwnerStatus.UNKNOWN, "OWNER_NOT_FOUND"


def is_orphaned(status: OwnerStatus) -> bool:
    """BR-10: orphaned means the owner is Terminated or Unknown."""
    return status is not OwnerStatus.ACTIVE


def is_reachable(email: str | None, directory: Directory) -> bool:
    """BR-18: a person is reachable if listed as Active or On Leave."""
    person = directory.get(email or "")
    return person is not None and person.employment_status.lower() in REACHABLE_STATUSES


def _manager_if_reachable(email: str, directory: Directory) -> str | None:
    person = directory.get(email)
    manager = person.manager_email if person else ""
    return manager if is_reachable(manager, directory) else None


def owner_contact(owner_email: str, status: OwnerStatus, directory: Directory) -> str | None:
    """BR-18: the owner if Active; a terminated owner's reachable manager; else nobody."""
    if status is OwnerStatus.ACTIVE:
        return owner_email
    if status is OwnerStatus.TERMINATED:
        return _manager_if_reachable(owner_email, directory)
    return None


def notice_recipients(
    stage: Stage,
    owner_email: str,
    status: OwnerStatus,
    directory: Directory,
    governance_mailbox: str,
) -> list[str]:
    """BR-18: who receives the notice for this agent (empty when no notice).

    Notify -> owner contact; Warn -> + manager contact;
    Disable/Retire -> + governance mailbox. If nobody is left the notice
    goes to the governance mailbox. Output is lower case, unique, sorted.
    """
    if stage not in NOTICE_STAGES:
        return []
    contact = owner_contact(owner_email, status, directory)
    manager = _manager_if_reachable(contact, directory) if contact else None

    recipients: list[str | None] = [contact]
    if stage in (Stage.WARN, Stage.DISABLE, Stage.RETIRE):
        recipients.append(manager)
    if stage in (Stage.DISABLE, Stage.RETIRE):
        recipients.append(governance_mailbox)

    people = {email.lower() for email in recipients if email}
    return sorted(people) if people else [governance_mailbox.lower()]
