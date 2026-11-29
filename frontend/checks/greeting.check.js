import { greeting } from "../src/greeting.js";

const cases = [
  ["Morning runs from 5 to 11", () => greeting(5) === "Good morning" && greeting(11) === "Good morning"],
  ["Afternoon runs from 12 to 16", () => greeting(12) === "Good afternoon" && greeting(16) === "Good afternoon"],
  ["Evening runs from 17 to 21", () => greeting(17) === "Good evening" && greeting(21) === "Good evening"],
  ["Midnight to 4 is no longer morning", () => [22, 23, 0, 1, 4].every((h) => greeting(h) === "Working late?")],
  ["Invalid hours fall back to Hello", () => [-1, 24, 1.5, NaN, undefined].every((h) => greeting(h) === "Hello")],
  ["Every hour of the day gets a greeting", () => Array.from({ length: 24 }, (_, h) => greeting(h)).every(Boolean)],
];

let passed = 0;
for (const [name, test] of cases) {
  const ok = test();
  if (ok) passed += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}`);
}
console.log(`\nPassed ${passed}/${cases.length}`);
if (passed !== cases.length) process.exit(1);