"""Initial schema: import runs, agents, exemptions, review decisions.

Revision ID: 0001
Revises:
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "import_runs",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("file_row_counts", sa.JSON, nullable=False),
        sa.Column("rejected_rows", sa.JSON, nullable=False),
        sa.Column("decisions_kept", sa.Integer, nullable=False, server_default="0"),
        sa.Column("decisions_dropped", sa.Integer, nullable=False, server_default="0"),
        sa.Column("summary", sa.JSON, nullable=False),
    )
    op.create_table(
        "agents",
        sa.Column("agent_id", sa.String(64), primary_key=True),
        sa.Column("agent_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("owner_email", sa.String(255), nullable=False, server_default=""),
        sa.Column("owner_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("owner_department", sa.String(255), nullable=False, server_default=""),
        sa.Column("owner_status", sa.String(16), nullable=False),
        sa.Column("orphaned", sa.Boolean, nullable=False),
        sa.Column("environment", sa.String(32), nullable=False, server_default=""),
        sa.Column("created_date", sa.Date),
        sa.Column("last_modified_date", sa.Date),
        sa.Column("last_used_date", sa.Date),
        sa.Column("last_activity_date", sa.Date),
        sa.Column("days_inactive", sa.Integer),
        sa.Column("stage", sa.String(16), nullable=False),
        sa.Column("sensitivity", sa.String(32), nullable=False),
        sa.Column("external_sharing", sa.Boolean, nullable=False),
        sa.Column("authentication", sa.String(32), nullable=False),
        sa.Column("write_actions", sa.Boolean, nullable=False),
        sa.Column("connectors", sa.JSON, nullable=False),
        sa.Column("allocated_credits", sa.Integer, nullable=False),
        sa.Column("monthly_cost_usd", sa.Numeric(12, 2), nullable=False),
        sa.Column("risk_score", sa.Integer, nullable=False),
        sa.Column("risk_band", sa.String(16), nullable=False),
        sa.Column("score_breakdown", sa.JSON, nullable=False),
        sa.Column("issues", sa.JSON, nullable=False),
        sa.Column("notice_recipients", sa.JSON, nullable=False),
        sa.Column("queue_reasons", sa.JSON, nullable=False),
        sa.Column("queue_rank", sa.Integer),
        sa.Column("exemption_id", sa.String(64)),
        sa.Column("exemption_expires_on", sa.Date),
    )
    for column in ("owner_email", "owner_status", "environment", "stage", "risk_score", "risk_band", "queue_rank"):
        op.create_index(f"ix_agents_{column}", "agents", [column])

    op.create_table(
        "exemptions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("exemption_id", sa.String(64), nullable=False),
        sa.Column("agent_id", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text, nullable=False, server_default=""),
        sa.Column("approved_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("expires_on", sa.Date),
        sa.Column("status", sa.String(32), nullable=False),
    )
    op.create_index("ix_exemptions_agent_id", "exemptions", ["agent_id"])

    op.create_table(
        "review_decisions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("agent_id", sa.String(64), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("reviewer", sa.String(255), nullable=False),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_review_decisions_agent_id", "review_decisions", ["agent_id"])


def downgrade() -> None:
    op.drop_table("review_decisions")
    op.drop_table("exemptions")
    op.drop_table("agents")
    op.drop_table("import_runs")
