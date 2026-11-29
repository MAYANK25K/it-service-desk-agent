import { SendIcon } from "./Icons.jsx";

export default function Composer({ value, onChange, onSend, busy, locked, placeholder, inputRef }) {
  const empty = value.trim() === "";

  function submit(event) {
    event.preventDefault();
    if (locked || busy || empty) return;
    onSend(value);
  }

  return (
    <form className="composer" onSubmit={submit}>
      <input
        ref={inputRef}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        disabled={locked}
        aria-label="Message"
      />
      <button className="send" type="submit" disabled={locked || busy || empty} aria-label="Send">
        <SendIcon />
      </button>
    </form>
  );
}