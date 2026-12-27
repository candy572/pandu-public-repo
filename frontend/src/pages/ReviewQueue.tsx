// US-5: the review queue in BR-20 order with Keep / Disable / Retire actions.
import { Fragment, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api";
import { Badge, Loaded, useLoad } from "../components";
import { reasonLabel } from "../format";
import DecisionForm from "./DecisionForm";

export default function ReviewQueuePage() {
  const [includeDecided, setIncludeDecided] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const state = useLoad(() => api.queue(includeDecided), [includeDecided]);

  return (
    <>
      <h1>Review queue</h1>
      <p className="muted">
        Ordered by risk band, risk score, days inactive, then agent id. Recording a decision removes the agent from the
        open queue.
      </p>
      <label className="checkbox">
        <input type="checkbox" checked={includeDecided} onChange={(e) => setIncludeDecided(e.target.checked)} />
        Show agents that already have a decision
      </label>
      <Loaded state={state}>
        {(items) => (
          <>
            <p className="muted">{items.length} agents shown.</p>
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Agent</th>
                  <th>Band</th>
                  <th>Risk</th>
                  <th>Days inactive</th>
                  <th>Stage</th>
                  <th>Why in queue</th>
                  <th>Decision</th>
                </tr>
              </thead>
              <tbody>
                {items.map(({ rank, agent, queue_reasons, decision }) => (
                  <Fragment key={agent.agent_id}>
                    <tr>
                      <td className="num">{rank}</td>
                      <td>
                        <Link to={`/agents/${agent.agent_id}`}>{agent.agent_id}</Link> {agent.agent_name}
                      </td>
                      <td>
                        <Badge value={agent.risk_band} />
                      </td>
                      <td className="num">{agent.risk_score}</td>
                      <td className="num">{agent.days_inactive ?? "—"}</td>
                      <td>
                        <Badge value={agent.stage} />
                      </td>
                      <td>{queue_reasons.map(reasonLabel).join(", ")}</td>
                      <td>
                        {decision ? (
                          `${decision.decision} by ${decision.reviewer}`
                        ) : (
                          <button onClick={() => setOpen(open === agent.agent_id ? null : agent.agent_id)}>
                            Decide
                          </button>
                        )}
                      </td>
                    </tr>
                    {open === agent.agent_id && (
                      <tr>
                        <td colSpan={8}>
                          <DecisionForm
                            agentId={agent.agent_id}
                            onDone={() => {
                              setOpen(null);
                              state.reload();
                            }}
                          />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Loaded>
    </>
  );
}
