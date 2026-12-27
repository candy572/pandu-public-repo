"""REST endpoints (spec section 4.3). Thin: validate, call a service, map to schemas."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, HTTPException, Path, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    NO_NUL,
    AgentDetail,
    AgentListItem,
    AgentPage,
    DataQualityOut,
    DecisionIn,
    DecisionOut,
    ErrorOut,
    ExemptionOut,
    ImportOut,
    QueueItem,
)
from app.config import Settings, get_settings
from app.db.models import Exemption
from app.db.session import get_session
from app.domain.csv_io import CsvFormatError
from app.domain.models import OwnerStatus, RiskBand, Stage
from app.domain.summary import round_money
from app.services import register_service as register
from app.services.import_service import import_files, latest_run

# Error responses documented on every route, so the OpenAPI contract matches reality
# (found by Schemathesis: 400 on malformed bodies, string `detail` on rule-based 422s).
ERRORS: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorOut, "description": "Malformed request body"},
    422: {"model": ErrorOut, "description": "Invalid input or a business-rule violation"},
}
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut, "description": "Not found / no import yet"}}
MAX_PAGE = 10_000  # keeps OFFSET far inside a PostgreSQL bigint (Schemathesis found a 500 at 2**63)

router = APIRouter(prefix="/api", responses=ERRORS)
# Only real columns can be sorted on; '-' prefix means descending.
SORT_PATTERN = "^-?(" + "|".join(register.SORTABLE_COLUMNS) + ")$"
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
AgentIdPath = Annotated[str, Path(max_length=100, pattern=NO_NUL)]


def _read_upload(upload: UploadFile, limit_mb: int) -> bytes:
    content = upload.file.read(limit_mb * 1024 * 1024 + 1)
    if len(content) > limit_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"{upload.filename} is larger than {limit_mb} MB")
    return content


@router.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/imports", response_model=ImportOut, status_code=status.HTTP_201_CREATED, tags=["imports"],
             responses={413: {"model": ErrorOut, "description": "A file is larger than MAX_UPLOAD_MB"}})
def create_import(
    session: SessionDep,
    settings: SettingsDep,
    agents: Annotated[UploadFile, File(description="agents.csv")],
    employees: Annotated[UploadFile, File(description="employees.csv")],
    connectors: Annotated[UploadFile, File(description="connectors.csv")],
    exemptions: Annotated[UploadFile, File(description="exemptions.csv")],
) -> dict[str, Any]:
    """US-1: upload the four exports; replaces the register, keeps decisions (BR-21).

    Deliberately a *sync* endpoint: FastAPI runs it in a worker thread. As an
    ``async`` endpoint the blocking import would stall the event loop, and two
    concurrent uploads deadlocked on the import lock (found by
    ``test_concurrent_imports_do_not_collide``).
    """
    uploads = {"agents": agents, "employees": employees, "connectors": connectors, "exemptions": exemptions}
    files = {kind: _read_upload(upload, settings.max_upload_mb) for kind, upload in uploads.items()}
    try:
        return import_files(session, files, settings)
    except CsvFormatError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.get("/imports/latest", response_model=DataQualityOut, tags=["imports"], responses=NOT_FOUND)
def data_quality(session: SessionDep) -> dict[str, Any]:
    """Data quality page: rows read, duplicates, issue counts, exemption problems."""
    run = latest_run(session)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No data imported yet")
    summary = run.summary
    exemptions = session.scalars(select(Exemption).order_by(Exemption.id))
    return {
        "import_id": run.id, "imported_at": run.imported_at, "file_row_counts": run.file_row_counts,
        "rows_in_file": summary["rows_in_file"], "duplicate_rows_removed": summary["duplicate_rows_removed"],
        "agents_in_register": summary["agents_in_register"], "rejected_rows": run.rejected_rows,
        "issue_counts": summary["issue_counts"], "exemption_issue_counts": summary["exemption_issue_counts"],
        "valid_exemptions": summary["valid_exemptions"],
        "exemptions": [ExemptionOut.model_validate(e) for e in exemptions],
    }


@router.get("/agents", response_model=AgentPage, tags=["agents"])
def list_agents(
    session: SessionDep,
    stage: Stage | None = None,
    risk_band: RiskBand | None = None,
    owner_status: OwnerStatus | None = None,
    environment: str | None = None,
    q: Annotated[str | None, Query(max_length=200, pattern=NO_NUL, description="free text search")] = None,
    in_queue: bool | None = None,
    sort: Annotated[str, Query(pattern=SORT_PATTERN)] = "agent_id",
    page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500)] = 50,
) -> AgentPage:
    """US-2/US-3: register with filters, search, sorting ('-risk_score' = descending) and paging."""
    filters = register.AgentFilters(stage, risk_band, owner_status, environment, q, in_queue)
    items, total = register.list_agents(session, filters, sort.lstrip("-"), sort.startswith("-"), page, page_size)
    return AgentPage(items=[AgentListItem.model_validate(a) for a in items], total=total, page=page,
                     page_size=page_size)


@router.get("/agents/{agent_id}", response_model=AgentDetail, tags=["agents"], responses=NOT_FOUND)
def get_agent(agent_id: AgentIdPath, session: SessionDep) -> AgentDetail:
    """US-4/US-7: one agent with score breakdown, issues, recipients and decision history."""
    agent = register.get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Agent {agent_id} not found")
    history = [DecisionOut.model_validate(d) for d in register.decision_history(session, agent.agent_id)]
    detail = AgentDetail.model_validate(agent)
    detail.exemptions = [ExemptionOut.model_validate(e) for e in register.agent_exemptions(session, agent.agent_id)]
    detail.decision_history = history
    detail.current_decision = history[0] if history else None
    return detail


@router.get("/review-queue", response_model=list[QueueItem], tags=["review"])
def review_queue(session: SessionDep, include_decided: bool = False) -> list[QueueItem]:
    """US-5: the queue in BR-20 order; decided agents are hidden unless asked for."""
    return [
        QueueItem(rank=agent.queue_rank or 0, agent=AgentListItem.model_validate(agent),
                  queue_reasons=agent.queue_reasons,
                  decision=DecisionOut.model_validate(decision) if decision else None)
        for agent, decision in register.review_queue(session, include_decided)
    ]


@router.post("/agents/{agent_id}/decision", response_model=DecisionOut, status_code=status.HTTP_201_CREATED,
             tags=["review"], responses=NOT_FOUND)
def record_decision(agent_id: AgentIdPath, body: DecisionIn, session: SessionDep) -> DecisionOut:
    """US-5/BR-21: record Keep, Disable or Retire with reviewer and timestamp."""
    agent = register.get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Agent {agent_id} not found")
    try:
        row = register.record_decision(session, agent, body.decision, body.reviewer, body.note)
    except register.DecisionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return DecisionOut.model_validate(row)


@router.get("/summary", tags=["reporting"], responses=NOT_FOUND)
def summary(session: SessionDep) -> dict[str, Any]:
    """US-6 / section 8: the summary JSON exactly, as computed at import time."""
    run = latest_run(session)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No data imported yet")
    return run.summary


@router.get("/dashboard", tags=["reporting"], responses=NOT_FOUND)
def dashboard(session: SessionDep, settings: SettingsDep) -> dict[str, Any]:
    """Section 7 dashboard: the summary plus the dollar figures it does not carry."""
    run = latest_run(session)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No data imported yet")
    total = run.summary["total_allocated_credits"]
    return {
        "summary": run.summary,
        "credit_price_usd": float(settings.credit_price_usd),
        "total_allocated_usd": float(round_money(total * settings.credit_price_usd)),  # BR-22
        "imported_at": run.imported_at,
    }


@router.get("/exports/register.csv", tags=["reporting"], response_class=Response,
            responses={200: {"content": {"text/csv": {}}, "description": "The cleaned register as CSV"}})
def export_register(session: SessionDep) -> Response:
    """US-8: download the cleaned register."""
    return Response(
        content=register.export_register_csv(session),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="register.csv"'},
    )
