// US-6: fleet dashboard built from GET /api/summary.
import { Link } from "react-router-dom";

import { api } from "../api";
import { Bars, Loaded, Stat, useLoad } from "../components";
import { formatNumber, formatUsd } from "../format";

export default function DashboardPage() {
  const state = useLoad(api.dashboard, []);
  return (
    <Loaded state={state}>
      {({ summary: s, total_allocated_usd, credit_price_usd }) => (
        <>
          <h1>Fleet dashboard</h1>
          <p className="muted">Figures as of {s.as_of_date}. Reviewer decisions do not change these numbers.</p>
          <div className="stats">
            <Stat label="Agents in register" value={formatNumber(s.agents_in_register)} />
            <Stat label="Orphaned agents" value={s.orphaned_agents} hint="owner terminated or unknown" />
            <Stat label="Review queue" value={s.review_queue_size} />
            <Stat label="Average risk score" value={s.average_risk_score.toFixed(2)} />
            <Stat
              label="Total credits / month"
              value={formatNumber(s.total_allocated_credits)}
              hint={`${formatUsd(total_allocated_usd)} / month at ${formatUsd(credit_price_usd)} per credit`}
            />
            <Stat
              label="Reclaimable credits"
              value={formatNumber(s.reclaimable_credits)}
              hint={`${formatUsd(s.reclaimable_usd)} / month`}
            />
          </div>
          <div className="grid-2">
            <section className="card">
              <h2>Agents by stage</h2>
              <Bars data={s.stage_counts} />
            </section>
            <section className="card">
              <h2>Agents by risk band</h2>
              <Bars data={s.risk_band_counts} />
            </section>
            <section className="card">
              <h2>Notices by stage</h2>
              <Bars data={s.notifications_by_stage} />
              <p className="muted">{s.notifications_to_governance_mailbox} notices include the governance mailbox.</p>
            </section>
            <section className="card">
              <h2>Top of the review queue</h2>
              <ol className="compact">
                {s.review_queue_top_10.map((id) => (
                  <li key={id}>
                    <Link to={`/agents/${id}`}>{id}</Link>
                  </li>
                ))}
              </ol>
              <Link to="/queue">Open the review queue →</Link>
            </section>
          </div>
        </>
      )}
    </Loaded>
  );
}
