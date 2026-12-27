// Small display helpers shared by the pages.

export const STAGES = ["Active", "Notify", "Warn", "Disable", "Retire", "Exempt", "Data issue"];
export const BANDS = ["Low", "Medium", "High", "Critical"];
export const OWNER_STATUSES = ["Active", "Terminated", "Unknown"];
export const ENVIRONMENTS = ["Production", "Test", "Development"];

/** Human label for a score factor key, e.g. "external_sharing" -> "External sharing". */
export function factorLabel(key: string): string {
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Readable queue reason, e.g. "STAGE_DATA_ISSUE" -> "Stage: data issue". */
export function reasonLabel(reason: string): string {
  if (reason === "ORPHANED") return "Orphaned";
  const [kind, ...rest] = reason.split("_");
  const value = rest.join(" ").toLowerCase();
  return kind === "RISK" ? `Risk: ${value}` : `Stage: ${value}`;
}

export function formatNumber(value: number): string {
  return value.toLocaleString("en-US");
}

export function formatUsd(value: number | string): string {
  return Number(value).toLocaleString("en-US", { style: "currency", currency: "USD" });
}

export function formatDate(value: string | null): string {
  return value ?? "—";
}

/** CSS class suffix for a band or stage badge. */
export function badgeClass(value: string): string {
  return value.toLowerCase().replace(/\s+/g, "-");
}
