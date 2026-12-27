// US-4 / US-7: one agent – cleaned fields, score breakdown, issues, notices, decisions.
import { Link, useParams } from "react-router-dom";

import { api } from "../api";
import { Badge, Loaded, useLoad } from "../components";
import { factorLabel, formatDate, formatUsd, reasonLabel } from "../format";
import DecisionForm from "./DecisionForm";

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </>
  );
}

const yesNo = (value: boolean) => (value ? "Yes" : "No");

export default function AgentDetailPage() {
  const { agentId = "" } = useParams();
  const state = useLoad(() => api.agent(agentId), [agentId]);

  return (
    <Loaded state={state}>
      {(a) => (
        <>
          <p>
            <Link to="/register">← Register</Link>
          </p>
          <h1>
            {a.agent_id} · {a.agent_name} <Badge value={a.stage} /> <Badge value={a.risk_band} />
          </h1>
          <p className="muted">{a.description || "No description."}</p>

          <div className="grid-2">
            <section className="card">
              <h2>Details</h2>
              <dl>
                <Field label="Owner">
                  {a.owner_email || "—"} {a.owner_name && `(${a.owner_name}, ${a.owner_department})`}
                </Field>
                <Field label="Owner status">
                  <Badge value={a.owner_status} /> {a.orphaned && "orphaned"}
                </Field>
                <Field label="Environment">{a.environment}</Field>
                <Field label="Created">{formatDate(a.created_date)}</Field>
                <Field label="Last modified">{formatDate(a.last_modified_date)}</Field>
                <Field label="Last used">{formatDate(a.last_used_date)}</Field>
                <Field label="Last activity">{formatDate(a.last_activity_date)}</Field>
                <Field label="Days inactive">{a.days_inactive ?? "—"}</Field>
                <Field label="Sensitivity">{a.sensitivity}</Field>
                <Field label="External sharing">{yesNo(a.external_sharing)}</Field>
                <Field label="Authentication">{a.authentication}</Field>
                <Field label="Write actions">{yesNo(a.write_actions)}</Field>
                <Field label="Connectors">
                  {a.connectors.length === 0
                    ? "none"
                    : a.connectors.map((c) => `${c.name} (${c.risk_tier}${c.in_catalog ? "" : ", not in catalog"})`).join(", ")}
                </Field>
                <Field label="Credits / month">
                  {a.allocated_credits} ({formatUsd(a.monthly_cost_usd)})
                </Field>
                <Field label="Exemption">
                  {a.exemption_id ? `${a.exemption_id}, valid until ${a.exemption_expires_on}` : "none"}
                </Field>
              </dl>
            </section>

            <section className="card">
              <h2>Why risk score {a.risk_score}</h2>
              <table>
                <tbody>
                  {Object.entries(a.score_breakdown).map(([factor, points]) => (
                    <tr key={factor} className={points ? "" : "muted"}>
                      <td>{factorLabel(factor)}</td>
                      <td className="num">{points}</td>
                    </tr>
                  ))}
                  <tr className="total">
                    <td>Total (capped at 100)</td>
                    <td className="num">{a.risk_score}</td>
                  </tr>
                </tbody>
              </table>

              <h2>Issues</h2>
              {a.issues.length ? (
                <ul className="compact">{a.issues.map((code, i) => <li key={i}><code>{code}</code></li>)}</ul>
              ) : (
                <p className="muted">No data issues.</p>
              )}

              <h2>Notice recipients</h2>
              {a.notice_recipients.length ? (
                <p><code>{a.notice_recipients.join(";")}</code></p>
              ) : (
                <p className="muted">No notice at stage {a.stage}.</p>
              )}
            </section>
          </div>

          <section className="card">
            <h2>Review</h2>
            {a.queue_reasons.length ? (
              <p>
                In the review queue at position {a.queue_rank}: {a.queue_reasons.map(reasonLabel).join(", ")}.
              </p>
            ) : (
              <p className="muted">Not in the review queue.</p>
            )}
            <DecisionForm agentId={a.agent_id} onDone={state.reload} />
            <h3>Decision history</h3>
            {a.decision_history.length ? (
              <table>
                <thead>
                  <tr><th>When (UTC)</th><th>Decision</th><th>Reviewer</th><th>Note</th></tr>
                </thead>
                <tbody>
                  {a.decision_history.map((d) => (
                    <tr key={d.id}>
                      <td>{d.decided_at.replace("T", " ").slice(0, 19)}</td>
                      <td>{d.decision}</td>
                      <td>{d.reviewer}</td>
                      <td>{d.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="muted">No decisions yet.</p>
            )}
          </section>
        </>
      )}
    </Loaded>
  );
}
