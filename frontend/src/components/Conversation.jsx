import { useEffect, useRef } from "react";
import Message from "./Message.jsx";

export default function Conversation({ messages, loading }) {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  return (
    <section className="conversation" role="log" aria-label="Conversation">
      <div className="conversation-inner">
        {loading && <p className="note">Loading conversation…</p>}
        {messages.map((message, index) => (
          <Message key={index} message={message} />
        ))}
        <div ref={endRef} />
      </div>
    </section>
  );
}