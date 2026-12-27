// Data quality page: what was read, removed, rejected and logged in the latest import.
import { api } from "../api";
import { Badge, Loaded, Stat, useLoad } from "../components";

export default function DataQualityPage() {
  const state = useLoad(api.dataQuality, []);
  return (
    <Loaded state={state}>
      {(q) => (
        <>
          <h1>Data quality</h1>
          <p className="muted">Import #{q.import_id} at {q.imported_at.replace("T", " ").slice(0, 19)} UTC.</p>
          <div className="stats">
            <Stat label="Agent rows read" value={q.rows_in_file} />
            <Stat label="Duplicates removed" value={q.duplicate_rows_removed} />
            <Stat label="Rows rejected" value={q.rejected_rows.length} hint="blank agent_id" />
            <Stat label="Agents in register" value={q.agents_in_register} />
            <Stat label="Valid exemptions" value={q.valid_exemptions} hint="agents with one or more" />
          </div>
          <div className="grid-2">
            <section className="card">
              <h2>Issues by code</h2>
              <table>
                <tbody>
                  {Object.entries(q.issue_counts).map(([code, count]) => (
                    <tr key={code}>
                      <td><code>{code}</code></td>
                      <td className="num">{count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h2>Files read</h2>
              <table>
                <tbody>
                  {Object.entries(q.file_row_counts).map(([file, count]) => (
                    <tr key={file}><td>{file}.csv</td><td className="num">{count} rows</td></tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="card">
              <h2>Exemptions</h2>
              <p className="muted">
                Unknown agent: {q.exemption_issue_counts.EXEMPTION_UNKNOWN_AGENT} · Expired:{" "}
                {q.exemption_issue_counts.EXEMPTION_EXPIRED}
              </p>
              <table>
                <thead>
                  <tr><th>Id</th><th>Agent</th><th>Expires</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {q.exemptions.map((e) => (
                    <tr key={e.exemption_id + e.agent_id}>
                      <td>{e.exemption_id}</td>
                      <td>{e.agent_id}</td>
                      <td>{e.expires_on ?? "—"}</td>
                      <td><Badge value={e.status.replace("EXEMPTION_", "").toLowerCase()} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {q.rejected_rows.length > 0 && (
                <>
                  <h2>Rejected rows</h2>
                  <ul className="compact">
                    {q.rejected_rows.map((r) => <li key={r.row_number}>Line {r.row_number}: {r.reason}</li>)}
                  </ul>
                </>
              )}
            </section>
          </div>
        </>
      )}
    </Loaded>
  );
}
