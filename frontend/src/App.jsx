import { useEffect, useMemo, useRef, useState } from "react";
import { createThread, deleteThread, getHealth, getMessages, getThreads, sendDecision, streamChat } from "./api.js";
import { applyEvent, fromDecision, fromHistory, newAssistantMessage } from "./chatReducer.js";
import { groupThreads } from "./groupThreads.js";
import Rail from "./components/Rail.jsx";
import History from "./components/History.jsx";
import Welcome from "./components/Welcome.jsx";
import Conversation from "./components/Conversation.jsx";
import ApprovalCard from "./components/ApprovalCard.jsx";
import Composer from "./components/Composer.jsx";

const OFFLINE = "Can't reach the backend. Is uvicorn running on port 8000?";

function statusText(health) {
  if (health.state === "ok") return health.model;
  if (health.state === "down") return "Backend offline";
  return "Connecting…";
}

function placeholderFor({ pending, busy }) {
  if (pending) return "Waiting for your approval…";
  if (busy) return "Working on it…";
  return "Ask me anything…";
}

export default function App() {
  const [health, setHealth] = useState({ state: "checking" });
  const [threads, setThreads] = useState({ state: "loading", items: [] });
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [pending, setPending] = useState(null);
  const [decisionError, setDecisionError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [deciding, setDeciding] = useState(false);
  const [draft, setDraft] = useState("");
  const inputRef = useRef(null);

  function refreshThreads() {
    return getThreads()
      .then((items) => setThreads({ state: "ready", items }))
      .catch(() => setThreads((current) => (current.state === "ready" ? current : { state: "error", items: [] })));
  }

  useEffect(() => {
    getHealth()
      .then((h) => setHealth({ state: "ok", model: h.model }))
      .catch(() => setHealth({ state: "down" }));
    refreshThreads();
  }, []);

  useEffect(() => {
    if (!pending) inputRef.current?.focus();
  }, [pending]);

  const groups = useMemo(() => groupThreads(threads.items), [threads.items]);

  function updateLast(change) {
    setMessages((previous) => previous.map((m, i) => (i === previous.length - 1 ? change(m) : m)));
  }

  function resetConversation() {
    setActiveId(null);
    setMessages([]);
    setPending(null);
    setDecisionError(null);
    setDraft("");
  }

  function newChat() {
    if (busy || deciding) return;
    setNotice(null);
    resetConversation();
    inputRef.current?.focus();
  }

  async function loadThread(id) {
    setLoading(true);
    setMessages([]);
    setPending(null);
    setDecisionError(null);
    try {
      const data = await getMessages(id);
      setMessages(data.messages.map(fromHistory));
      setPending(data.pending_action ?? null);
    } catch {
      setMessages([{ ...newAssistantMessage(), error: "Could not load this conversation.", done: true }]);
    } finally {
      setLoading(false);
    }
  }

  async function openThread(id) {
    if (busy || loading || deciding || id === activeId) return;
    setNotice(null);
    setActiveId(id);
    await loadThread(id);
  }

  function pickAction(prompt) {
    setDraft(prompt);
    inputRef.current?.focus();
  }

  async function send(text) {
    const message = text.trim();
    if (!message || busy || pending) return;

    setBusy(true);
    setDraft("");
    setMessages((previous) => [...previous, { role: "user", content: message }, newAssistantMessage()]);

    try {
      let id = activeId;
      if (!id) {
        id = (await createThread()).thread_id;
        setActiveId(id);
      }
      await streamChat(id, message, (event, data) => {
        updateLast((m) => applyEvent(m, event, data));
        if (event === "interrupt") setPending(data.action);
      });
    } catch (error) {
      updateLast((m) => ({ ...m, error: error instanceof TypeError ? OFFLINE : error.message }));
    } finally {
      updateLast((m) => ({ ...m, done: true }));
      setBusy(false);
      refreshThreads();
    }
  }

  async function decide(decision, args) {
    if (!activeId || deciding) return;
    setDeciding(true);
    setDecisionError(null);
    try {
      const result = await sendDecision(activeId, decision, args);
      setMessages((previous) => [...previous, fromDecision(result)]);
      setPending(null);
      refreshThreads();
    } catch (error) {
      if (error.status === 409) {
        await loadThread(activeId);
        refreshThreads();
      } else {
        setDecisionError(error instanceof TypeError ? OFFLINE : error.message);
      }
    } finally {
      setDeciding(false);
    }
  }

  async function removeThread(id) {
    if (busy || loading || deciding) return;
    setNotice(null);
    try {
      await deleteThread(id);
      if (id === activeId) resetConversation();
    } catch (error) {
      if (error.status === 404) {
        if (id === activeId) resetConversation();
      } else {
        setNotice(error instanceof TypeError ? OFFLINE : error.message);
      }
    }
    await refreshThreads();
  }

  const showWelcome = messages.length === 0 && !loading;

  return (
    <div className="shell">
      <Rail onNewChat={newChat} />
      <History
        state={threads.state}
        groups={groups}
        activeId={activeId}
        notice={notice}
        locked={busy || loading || deciding}
        onSelect={openThread}
        onDelete={removeThread}
      />
      <main className="main glass">
        <header className="topbar">
          <span className="status">
            <span className={`dot ${health.state}`} />
            {statusText(health)}
          </span>
        </header>

        {showWelcome ? <Welcome onPick={pickAction} /> : <Conversation messages={messages} loading={loading} />}

        {pending && <ApprovalCard action={pending} busy={deciding} error={decisionError} onDecide={decide} />}

        <Composer
          value={draft}
          onChange={setDraft}
          onSend={send}
          busy={busy}
          locked={Boolean(pending)}
          placeholder={placeholderFor({ pending, busy })}
          inputRef={inputRef}
        />
      </main>
    </div>
  );
}