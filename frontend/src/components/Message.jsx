function Steps({ steps, done }) {
  if (steps.length === 0) return null;
  const chips = steps.map((step, index) => (
    <li key={index} className="step-chip">
      <b>{step.node}</b> · {step.summary} · {Number(step.seconds).toFixed(1)}s
    </li>
  ));
  if (!done) return <ul className="steps">{chips}</ul>;
  return (
    <details className="steps-details">
      <summary>Agent steps ({steps.length})</summary>
      <ul className="steps">{chips}</ul>
    </details>
  );
}

export default function Message({ message }) {
  if (message.role === "user") {
    return <div className="bubble user">{message.content}</div>;
  }

  const waiting = !message.done && !message.content && !message.error;
  return (
    <div className="assistant-turn">
      <Steps steps={message.steps} done={message.done} />
      {waiting && <p className="thinking">Thinking…</p>}
      {message.content && (
        <div className={`bubble assistant${message.done ? "" : " caret"}`}>{message.content}</div>
      )}
      {message.error && <div className="bubble assistant error">{message.error}</div>}
    </div>
  );
}