import { actionTitle, changedArgs, fieldLabel, riskClass } from "../src/approval.js";

const original = { title: "Test the web chat", description: "Created from the chat", priority: "P4" };
const normal = (value) => JSON.stringify(Object.entries(value).sort());
const same = (a, b) => normal(a) === normal(b);

const cases = [
  ["No edits means no changes", same(changedArgs(original, { ...original }), {})],
  [
    "Only the edited fields are reported",
    same(changedArgs(original, { ...original, priority: "P2", title: "New title" }), { priority: "P2", title: "New title" }),
  ],
  [
    "Whitespace-only differences are ignored, and sent values are trimmed",
    same(changedArgs(original, { ...original, title: "  Test the web chat  " }), {}) &&
      same(changedArgs(original, { ...original, title: "  Other  " }), { title: "Other" }),
  ],
  [
    "A number and the same number typed as text are not a change",
    same(changedArgs({ count: 5 }, { count: "5" }), {}),
  ],
  [
    "Missing values count as empty",
    same(changedArgs({ reason: null }, { reason: "" }), {}) && same(changedArgs({ reason: null }, { reason: "Disk full" }), { reason: "Disk full" }),
  ],
  [
    "Clearing a field is a change",
    same(changedArgs(original, { ...original, description: "" }), { description: "" }),
  ],
  [
    "Titles and labels read naturally",
    actionTitle("create_ticket") === "Create ticket" && fieldLabel("ticket_id") === "Ticket ID" && fieldLabel("priority") === "Priority",
  ],
  [
    "Risk levels map to a style, unknown ones fall back",
    riskClass("LOW") === "low" && riskClass("high") === "high" && riskClass("weird") === "unknown" && riskClass(undefined) === "unknown",
  ],
];

let passed = 0;
for (const [name, ok] of cases) {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}`);
  if (ok) passed += 1;
}
console.log(`\nPassed ${passed}/${cases.length}`);
process.exitCode = passed === cases.length ? 0 : 1;