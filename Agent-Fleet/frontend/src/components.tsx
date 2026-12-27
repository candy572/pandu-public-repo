// Reusable presentational components and a tiny data-loading hook.
import { useCallback, useEffect, useState } from "react";

import { badgeClass } from "./format";

export function Badge({ value }: { value: string }) {
  return <span className={`badge badge-${badgeClass(value)}`}>{value}</span>;
}

export function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

/** Horizontal bar chart from a {label: count} map. */
export function Bars({ data }: { data: Record<string, number> }) {
  const max = Math.max(1, ...Object.values(data));
  return (
    <div className="bars">
      {Object.entries(data).map(([label, count]) => (
        <div className="bar-row" key={label}>
          <span className="bar-label">{label}</span>
          <span className="bar-track">
            <span className={`bar-fill bar-${badgeClass(label)}`} style={{ width: `${(count / max) * 100}%` }} />
          </span>
          <span className="bar-count">{count}</span>
        </div>
      ))}
    </div>
  );
}

export function ErrorBox({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : String(error);
  return <div className="error">⚠ {message}</div>;
}

/** Load async data; returns {data, error, loading, reload}. */
export function useLoad<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  // The caller lists the loader's inputs in `deps`, like useEffect.
  const run = useCallback(loader, deps);

  const reload = useCallback(() => {
    setLoading(true);
    run()
      .then((value) => {
        setData(value);
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, [run]);

  useEffect(reload, [reload]);
  return { data, error, loading, reload };
}

/** Render loading / error / content consistently. */
export function Loaded<T>({ state, children }: {
  state: { data: T | null; error: unknown; loading: boolean };
  children: (data: T) => JSX.Element;
}) {
  if (state.error) return <ErrorBox error={state.error} />;
  if (state.loading && !state.data) return <p className="muted">Loading…</p>;
  return state.data ? children(state.data) : null;
}
