import { useState } from "react";
import { TrashIcon } from "./Icons.jsx";

export default function History({ state, groups, activeId, notice, locked, onSelect, onDelete }) {
  const [confirmId, setConfirmId] = useState(null);

  async function confirmDelete(id) {
    setConfirmId(null);
    await onDelete(id);
  }

  return (
    <aside className="history glass" aria-label="Conversations">
      <h2>Chats</h2>
      <p className="sub">Your IT Service Desk conversations</p>
      {notice && (
        <p className="note error" role="alert">
          {notice}
        </p>
      )}

      <div className="history-scroll">
        {state === "loading" && <p className="note">Loading conversations…</p>}
        {state === "error" && <p className="note">Could not load conversations.</p>}
        {state === "ready" && groups.length === 0 && (
          <p className="note">No conversations yet. Ask something to start one.</p>
        )}

        {groups.map((group) => (
          <section key={group.label}>
            <h3 className="group-label">{group.label}</h3>
            {group.threads.map((thread) => {
              const title = thread.title || "Untitled conversation";
              if (confirmId === thread.thread_id) {
                return (
                  <div key={thread.thread_id} className="thread-row confirm" role="group" aria-label="Confirm delete">
                    <p>Delete this conversation? This can't be undone.</p>
                    <div className="confirm-actions">
                      <button className="btn danger small" onClick={() => confirmDelete(thread.thread_id)}>
                        Delete
                      </button>
                      <button className="btn small" onClick={() => setConfirmId(null)}>
                        Cancel
                      </button>
                    </div>
                  </div>
                );
              }
              return (
                <div key={thread.thread_id} className="thread-row">
                  <button
                    className={`thread-card${thread.thread_id === activeId ? " active" : ""}`}
                    onClick={() => onSelect(thread.thread_id)}
                  >
                    <span className="thread-title">{title}</span>
                    <span className="thread-meta">
                      {thread.messages} messages
                      {thread.awaiting_approval && <span className="badge">Needs approval</span>}
                    </span>
                  </button>
                  <button
                    className="thread-delete"
                    disabled={locked}
                    onClick={() => setConfirmId(thread.thread_id)}
                    aria-label={`Delete conversation: ${title}`}
                    title={locked ? "Wait for the current reply to finish" : "Delete conversation"}
                  >
                    <TrashIcon />
                  </button>
                </div>
              );
            })}
          </section>
        ))}
      </div>
    </aside>
  );
}