// Typed client for the Fleetwatch REST API. Types mirror backend/app/api/schemas.py.

export interface Decision {
  id: number;
  agent_id: string;
  decision: "Keep" | "Disable" | "Retire";
  reviewer: string;
  note: string;
  decided_at: string;
}

export interface AgentListItem {
  agent_id: string;
  agent_name: string;
  owner_email: string;
  owner_status: string;
  orphaned: boolean;
  environment: string;
  stage: string;
  days_inactive: number | null;
  risk_score: number;
  risk_band: string;
  allocated_credits: number;
  issues: string[];
  queue_rank: number | null;
}

export interface Exemption {
  exemption_id: string;
  agent_id: string;
  reason: string;
  approved_by: string;
  expires_on: string | null;
  status: string;
}

export interface AgentDetail extends AgentListItem {
  description: string;
  owner_name: string;
  owner_department: string;
  created_date: string | null;
  last_modified_date: string | null;
  last_used_date: string | null;
  last_activity_date: string | null;
  sensitivity: string;
  external_sharing: boolean;
  authentication: string;
  write_actions: boolean;
  connectors: { name: string; risk_tier: string; in_catalog: boolean }[];
  monthly_cost_usd: string;
  score_breakdown: Record<string, number>;
  notice_recipients: string[];
  queue_reasons: string[];
  exemption_id: string | null;
  exemption_expires_on: string | null;
  exemptions: Exemption[];
  current_decision: Decision | null;
  decision_history: Decision[];
}

export interface AgentPage {
  items: AgentListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface QueueItem {
  rank: number;
  agent: AgentListItem;
  queue_reasons: string[];
  decision: Decision | null;
}

export interface Summary {
  as_of_date: string;
  rows_in_file: number;
  duplicate_rows_removed: number;
  agents_in_register: number;
  stage_counts: Record<string, number>;
  risk_band_counts: Record<string, number>;
  average_risk_score: number;
  orphaned_agents: number;
  review_queue_size: number;
  review_queue_top_10: string[];
  notifications_by_stage: Record<string, number>;
  notifications_to_governance_mailbox: number;
  total_allocated_credits: number;
  reclaimable_credits: number;
  reclaimable_usd: number;
  issue_counts: Record<string, number>;
  exemption_issue_counts: Record<string, number>;
  valid_exemptions: number;
}

export interface Dashboard {
  summary: Summary;
  credit_price_usd: number;
  total_allocated_usd: number;
  imported_at: string;
}

export interface DataQuality {
  import_id: number;
  imported_at: string;
  file_row_counts: Record<string, number>;
  rows_in_file: number;
  duplicate_rows_removed: number;
  agents_in_register: number;
  rejected_rows: { row_number: string; reason: string }[];
  issue_counts: Record<string, number>;
  exemption_issue_counts: Record<string, number>;
  valid_exemptions: number;
  exemptions: Exemption[];
}

export interface ImportResult {
  import_id: number;
  rows_in_file: number;
  duplicate_rows_removed: number;
  rejected_rows: number;
  agents_in_register: number;
  issues_logged: number;
  exemptions_read: number;
  decisions_kept: number;
  decisions_dropped: number;
}

/** Error carrying the HTTP status and the API's `detail` message. */
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? response.statusText);
    throw new ApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

export const api = {
  summary: () => request<Summary>("/summary"),
  dashboard: () => request<Dashboard>("/dashboard"),
  dataQuality: () => request<DataQuality>("/imports/latest"),
  agents: (params: URLSearchParams) => request<AgentPage>(`/agents?${params}`),
  agent: (id: string) => request<AgentDetail>(`/agents/${encodeURIComponent(id)}`),
  queue: (includeDecided: boolean) => request<QueueItem[]>(`/review-queue?include_decided=${includeDecided}`),
  decide: (id: string, body: { decision: string; reviewer: string; note: string }) =>
    request<Decision>(`/agents/${encodeURIComponent(id)}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  importFiles: (form: FormData) => request<ImportResult>("/imports", { method: "POST", body: form }),
  exportUrl: "/api/exports/register.csv",
};
