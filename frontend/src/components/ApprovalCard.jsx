import { useState } from "react";
import { actionTitle, changedArgs, fieldLabel, riskClass } from "../approval.js";

const PRIORITIES = ["P1", "P2", "P3", "P4"];
const LONG_FIELDS = ["description", "reason"];

function toDraft(args) {
  return Object.fromEntries(Object.entries(args).map(([key, value]) => [key, value == null ? "" : String(value)]));
}

function Field({ name, value, onChange }) {
  if (name === "priority") {
    return (
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {PRIORITIES.map((priority) => (
          <option key={priority} value={priority}>
            {priority}
          </option>
        ))}
      </select>
    );
  }
  if (LONG_FIELDS.includes(name) || value.length > 60) {
    return <textarea rows={3} value={value} onChange={(event) => onChange(event.target.value)} />;
  }
  return <input value={value} onChange={(event) => onChange(event.target.value)} />;
}

export default function ApprovalCard({ action, busy, error, onDecide }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({});
  const changes = changedArgs(action.args, draft);
  const hasChanges = Object.keys(changes).length > 0;

  function startEdit() {
    setDraft(toDraft(action.args));
    setEditing(true);
  }

  return (
    <section className="approval-card" aria-label="Approval needed">
      <header className="approval-head">
        <div>
          <p className="approval-kicker">Approval needed</p>
          <h3>{actionTitle(action.tool_name)}</h3>
        </div>
        <span className={`risk ${riskClass(action.risk)}`}>{action.risk} risk</span>
      </header>

      <p className="approval-impact">{action.impact_summary}</p>

      {editing ? (
        <div className="approval-fields">
          {Object.keys(draft).map((name) => (
            <label key={name} className="field">
              <span>{fieldLabel(name)}</span>
              <Field name={name} value={draft[name]} onChange={(value) => setDraft({ ...draft, [name]: value })} />
            </label>
          ))}
        </div>
      ) : (
        <dl className="approval-args">
          {Object.entries(action.args).map(([name, value]) => (
            <div key={name}>
              <dt>{fieldLabel(name)}</dt>
              <dd>{String(value)}</dd>
            </div>
          ))}
        </dl>
      )}

      {error && (
        <p className="approval-error" role="alert">
          {error}
        </p>
      )}

      <div className="approval-actions">
        {editing ? (
          <>
            <button className="btn primary" disabled={busy || !hasChanges} onClick={() => onDecide("edit", changes)}>
              Approve with changes
            </button>
            <button className="btn" disabled={busy} onClick={() => setEditing(false)}>
              Cancel edit
            </button>
          </>
        ) : (
          <>
            <button className="btn primary" disabled={busy} onClick={() => onDecide("approve")}>
              Approve
            </button>
            <button className="btn" disabled={busy} onClick={startEdit}>
              Edit
            </button>
            <button className="btn danger" disabled={busy} onClick={() => onDecide("reject")}>
              Reject
            </button>
          </>
        )}
        {busy && <span className="working">Working…</span>}
      </div>
    </section>
  );
}