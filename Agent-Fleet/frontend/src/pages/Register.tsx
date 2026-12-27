// US-2 / US-3 / US-8: the register with filters, search, sorting, paging and CSV export.
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api } from "../api";
import { Badge, Loaded, useLoad } from "../components";
import { BANDS, ENVIRONMENTS, OWNER_STATUSES, STAGES } from "../format";

const PAGE_SIZE = 25;
const FILTERS: [string, string, string[]][] = [
  ["stage", "Stage", STAGES],
  ["risk_band", "Risk band", BANDS],
  ["owner_status", "Owner", OWNER_STATUSES],
  ["environment", "Environment", ENVIRONMENTS],
];
const COLUMNS: [string, string][] = [
  ["agent_id", "Agent"],
  ["agent_name", "Name"],
  ["owner_email", "Owner"],
  ["environment", "Env"],
  ["stage", "Stage"],
  ["days_inactive", "Days inactive"],
  ["risk_score", "Risk"],
];

export default function RegisterPage() {
  // Filters live in the URL so a filtered view can be shared or bookmarked.
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get("q") ?? "");
  const sort = params.get("sort") ?? "agent_id";
  const page = Number(params.get("page") ?? "1");

  const query = new URLSearchParams(params);
  query.set("page_size", String(PAGE_SIZE));
  const state = useLoad(() => api.agents(query), [params.toString()]);

  function update(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  function toggleSort(column: string) {
    update("sort", sort === column ? `-${column}` : column);
  }

  return (
    <>
      <h1>Agent register</h1>
      <form
        className="filters"
        onSubmit={(event) => {
          event.preventDefault();
          update("q", search.trim());
        }}
      >
        <input
          type="search"
          placeholder="Search id, name, owner, description"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        {FILTERS.map(([key, label, options]) => (
          <select key={key} value={params.get(key) ?? ""} onChange={(event) => update(key, event.target.value)}>
            <option value="">{label}: all</option>
            {options.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
        ))}
        <button type="submit">Search</button>
        <a className="button secondary" href={api.exportUrl}>
          Download CSV
        </a>
      </form>

      <Loaded state={state}>
        {(data) => {
          const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
          return (
            <>
              <p className="muted">{data.total} agents match.</p>
              <table>
                <thead>
                  <tr>
                    {COLUMNS.map(([key, label]) => (
                      <th
                        key={key}
                        aria-sort={sort === key ? "ascending" : sort === `-${key}` ? "descending" : "none"}
                      >
                        {/* A real button so sorting works from the keyboard and screen readers. */}
                        <button type="button" className="th-sort" onClick={() => toggleSort(key)}>
                          {label} {sort === key ? "▲" : sort === `-${key}` ? "▼" : ""}
                        </button>
                      </th>
                    ))}
                    <th>Band</th>
                    <th>Issues</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((agent) => (
                    <tr key={agent.agent_id}>
                      <td>
                        <Link to={`/agents/${agent.agent_id}`}>{agent.agent_id}</Link>
                      </td>
                      <td>{agent.agent_name}</td>
                      <td>
                        {agent.owner_email || "—"} {agent.orphaned && <Badge value={agent.owner_status} />}
                      </td>
                      <td>{agent.environment}</td>
                      <td>
                        <Badge value={agent.stage} />
                      </td>
                      <td className="num">{agent.days_inactive ?? "—"}</td>
                      <td className="num">{agent.risk_score}</td>
                      <td>
                        <Badge value={agent.risk_band} />
                      </td>
                      <td className="num">{agent.issues.length || ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="pager">
                <button disabled={page <= 1} onClick={() => update("page", String(page - 1))}>
                  ← Previous
                </button>
                <span>
                  Page {page} of {pages}
                </span>
                <button disabled={page >= pages} onClick={() => update("page", String(page + 1))}>
                  Next →
                </button>
              </div>
            </>
          );
        }}
      </Loaded>
    </>
  );
}
