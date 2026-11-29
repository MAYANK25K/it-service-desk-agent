import { splitCitations } from "../src/citations.js";

const rebuild = (parts) => parts.map((p) => (p.type === "text" ? p.value : p.raw)).join("");
const kinds = (parts) => parts.map((p) => p.type).join();

const sample = "Switch network. [Source: vpn_troubleshooting.md, Section 4.2] Then retry.";
const two = "A [Source: a.md, Section 1][Source: b.md, Section 2.3] B";

const cases = [
  ["Plain text stays one text part", kinds(splitCitations("Just text")) === "text"],
  [
    "A citation in the middle splits the text around it",
    (() => {
      const parts = splitCitations(sample);
      return (
        kinds(parts) === "text,citation,text" &&
        parts[1].source === "vpn_troubleshooting.md" &&
        parts[1].section === "4.2"
      );
    })(),
  ],
  [
    "Back-to-back citations are both found",
    (() => {
      const parts = splitCitations(two);
      return kinds(parts) === "text,citation,citation,text" && parts[2].source === "b.md" && parts[2].section === "2.3";
    })(),
  ],
  [
    "A half-streamed citation stays as plain text",
    kinds(splitCitations("See [Source: vpn_trouble")) === "text" && kinds(splitCitations("See [Source: a.md, Section 4")) === "text",
  ],
  [
    "Matching ignores case and a trailing dot on the section",
    (() => {
      const parts = splitCitations("[source: a.md, section 4.2.]");
      return parts.length === 1 && parts[0].type === "citation" && parts[0].section === "4.2";
    })(),
  ],
  [
    "No text is lost when the parts are joined back together",
    rebuild(splitCitations(sample)) === sample && rebuild(splitCitations(two)) === two,
  ],
  ["Empty text gives no parts", splitCitations("").length === 0],
];

let passed = 0;
for (const [name, ok] of cases) {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}`);
  if (ok) passed += 1;
}
console.log(`\nPassed ${passed}/${cases.length}`);
process.exitCode = passed === cases.length ? 0 : 1;