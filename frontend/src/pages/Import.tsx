// US-1: upload the four CSV exports and show what was imported, cleaned or rejected.
import { useState } from "react";
import { Link } from "react-router-dom";

import { api, ImportResult } from "../api";
import { ErrorBox, Stat } from "../components";

const FILES = ["agents", "employees", "connectors", "exemptions"];

export default function ImportPage() {
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setResult(await api.importFiles(new FormData(event.currentTarget)));
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Import exports</h1>
      <p className="muted">
        Re-importing replaces the register. Reviewer decisions are kept for agents that are still in the export.
      </p>
      <form className="card upload" onSubmit={submit}>
        {FILES.map((name) => (
          <label key={name}>
            {name}.csv
            <input type="file" name={name} accept=".csv,text/csv" required />
          </label>
        ))}
        <button type="submit" disabled={busy}>{busy ? "Importing…" : "Import"}</button>
      </form>
      {error !== null && <ErrorBox error={error} />}
      {result && (
        <section className="card">
          <h2>Import #{result.import_id} done</h2>
          <div className="stats">
            <Stat label="Rows in file" value={result.rows_in_file} />
            <Stat label="Duplicates removed" value={result.duplicate_rows_removed} />
            <Stat label="Rows rejected" value={result.rejected_rows} />
            <Stat label="Agents in register" value={result.agents_in_register} />
            <Stat label="Issues logged" value={result.issues_logged} />
            <Stat label="Decisions kept / dropped" value={`${result.decisions_kept} / ${result.decisions_dropped}`} />
          </div>
          <Link to="/data-quality">See the data quality report →</Link>
        </section>
      )}
    </>
  );
}
