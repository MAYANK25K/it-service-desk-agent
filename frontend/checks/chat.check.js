import { applyEvent, fromDecision, fromHistory, newAssistantMessage } from "../src/chatReducer.js";
function run(events, start = newAssistantMessage()) {
  return events.reduce((message, [event, data]) => applyEvent(message, event, data), start);
}

const streamed = run([
  ["step", { node: "supervisor", summary: "intent = rag", seconds: 3.1 }],
  ["token", { text: "Hello" }],
  ["token", { text: " world" }],
  ["step", { node: "rag_agent", summary: "retrieved 4 chunks and answered", seconds: 9.2 }],
  ["sources", { sources: [{ source: "vpn.md", section_ref: "4.2", cited: true }] }],
  ["done", {}],
]);

const frozen = newAssistantMessage();
Object.freeze(frozen);
Object.freeze(frozen.steps);

const cases = [
  [
    "Tokens build the answer and steps pile up in order",
    streamed.content === "Hello world" && streamed.steps.map((s) => s.node).join() === "supervisor,rag_agent",
  ],
  [
    "Sources are kept and done marks the turn finished",
    streamed.done === true && streamed.sources.length === 1 && streamed.sources[0].cited === true,
  ],
  [
    "A message event sets the whole reply",
    run([["message", { text: "Hi there" }], ["done", {}]]).content === "Hi there",
  ],
  [
    "An interrupt stores the proposed action",
    run([["interrupt", { action: { tool_name: "create_ticket" } }]]).action.tool_name === "create_ticket",
  ],
  [
    "An error is kept and done still finishes the turn",
    (() => {
      const m = run([["error", { message: "Ollama is down" }], ["done", {}]]);
      return m.error === "Ollama is down" && m.done === true;
    })(),
  ],
  [
    "An unknown event changes nothing",
    (() => {
      const m = newAssistantMessage();
      return applyEvent(m, "something-new", {}) === m;
    })(),
  ],
  [
    "Applying events never mutates the previous message",
    (() => {
      try {
        applyEvent(applyEvent(frozen, "token", { text: "x" }), "step", { node: "n" });
        return frozen.content === "" && frozen.steps.length === 0;
      } catch {
        return false;
      }
    })(),
  ],
  [
    "History entries convert to finished messages",
    (() => {
      const a = fromHistory({ role: "assistant", content: "Answer" });
      const u = fromHistory({ role: "user", content: "Question" });
      return a.done === true && a.content === "Answer" && a.steps.length === 0 && u.role === "user" && u.content === "Question";
    })(),
  ],
    [
    "A decision result becomes a finished assistant message with its steps",
    (() => {
      const m = fromDecision({
        decision: "approve",
        status: "approved",
        message: "Done. Ticket INC-0003 created.",
        steps: [{ node: "tool_executor", summary: "finished", seconds: 0.1 }],
      });
      return m.role === "assistant" && m.done === true && m.content.startsWith("Done.") && m.steps.length === 1;
    })(),
  ],
];

let passed = 0;
for (const [name, ok] of cases) {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}`);
  if (ok) passed += 1;
}
console.log(`\nPassed ${passed}/${cases.length}`);
process.exitCode = passed === cases.length ? 0 : 1;