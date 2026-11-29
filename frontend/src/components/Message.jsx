import { splitCitations } from "../citations.js";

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

function Content({ text }) {
  return splitCitations(text).map((part, index) =>
    part.type === "text" ? (
      <span key={index}>{part.value}</span>
    ) : (
      <span key={index} className="cite" title={part.raw}>
        {part.source} · §{part.section}
      </span>
    )
  );
}

function SourceChip({ source }) {
  return (
    <li className={`source-chip${source.cited ? " cited" : ""}`} title={source.doc_id}>
      <b>{source.source}</b>
      <span>{source.section}</span>
    </li>
  );
}

function Sources({ sources }) {
  if (sources.length === 0) return null;
  const cited = sources.filter((source) => source.cited);
  const others = sources.filter((source) => !source.cited);
  return (
    <div className="sources">
      {cited.length > 0 && (
        <ul className="source-list" aria-label="Sources cited in the answer">
          {cited.map((source) => (
            <SourceChip key={`${source.source}-${source.section_ref}`} source={source} />
          ))}
        </ul>
      )}
      {others.length > 0 && (
        <details className="steps-details">
          <summary>
            {cited.length > 0 ? "Also retrieved" : "Retrieved sections"} ({others.length})
          </summary>
          <ul className="source-list">
            {others.map((source) => (
              <SourceChip key={`${source.source}-${source.section_ref}`} source={source} />
            ))}
          </ul>
        </details>
      )}
    </div>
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
        <div className={`bubble assistant${message.done ? "" : " caret"}`}>
          <Content text={message.content} />
        </div>
      )}
      {message.done && <Sources sources={message.sources} />}
      {message.error && <div className="bubble assistant error">{message.error}</div>}
    </div>
  );
}