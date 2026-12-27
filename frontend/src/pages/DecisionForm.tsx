// BR-21 decision form, shared by the review queue and the agent detail page.
import { useState } from "react";

import { api } from "../api";
import { ErrorBox } from "../components";

const KEEP_NOTE_MIN = 10;
const REVIEWER_KEY = "fleetwatch.reviewer";

export default function DecisionForm({ agentId, onDone }: { agentId: string; onDone: () => void }) {
  const [reviewer, setReviewer] = useState(() => localStorage.getItem(REVIEWER_KEY) ?? "");
  const [note, setNote] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function submit(decision: "Keep" | "Disable" | "Retire") {
    if (!reviewer.trim()) return setError(new Error("Enter your name first."));
    if (decision === "Keep" && note.trim().length < KEEP_NOTE_MIN) {
      return setError(new Error(`Keep needs a note of at least ${KEEP_NOTE_MIN} characters.`));
    }
    setBusy(true);
    try {
      await api.decide(agentId, { decision, reviewer: reviewer.trim(), note: note.trim() });
      localStorage.setItem(REVIEWER_KEY, reviewer.trim());
      setNote("");
      setError(null);
      onDone();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="decision-form">
      <input placeholder="Reviewer name" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
      <input
        className="note"
        placeholder="Note (required for Keep, 10+ characters)"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <button disabled={busy} onClick={() => submit("Keep")}>Keep</button>
      <button disabled={busy} className="warn" onClick={() => submit("Disable")}>Disable</button>
      <button disabled={busy} className="danger" onClick={() => submit("Retire")}>Retire</button>
      {error !== null && <ErrorBox error={error} />}
    </div>
  );
}
