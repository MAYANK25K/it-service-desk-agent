import { createSseParser, readSse } from "../src/sse.js";

function collect(chunks) {
  const events = [];
  const parser = createSseParser((event, data) => events.push([event, data]));
  for (const chunk of chunks) parser.feed(chunk);
  return events;
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const cases = [
  [
    "A whole frame becomes one event",
    same(collect(['event: step\ndata: {"node":"supervisor"}\n\n']), [["step", { node: "supervisor" }]]),
  ],
  [
    "A frame split in the middle of a line is joined",
    same(collect(['event: tok', 'en\ndata: {"text":"Hi"}\n', "\nevent: done\ndata: {}\n\n"]), [
      ["token", { text: "Hi" }],
      ["done", {}],
    ]),
  ],
  [
    "Two frames in one chunk give two events",
    same(collect(['event: token\ndata: {"text":"a"}\n\nevent: token\ndata: {"text":"b"}\n\n']), [
      ["token", { text: "a" }],
      ["token", { text: "b" }],
    ]),
  ],
  [
    "Windows line endings work, even split between chunks",
    same(collect(["event: done\r", "\ndata: {}\r\n\r\n"]), [["done", {}]]),
  ],
  [
    "Comment lines are ignored",
    same(collect([": keep-alive\n\nevent: done\ndata: {}\n\n"]), [["done", {}]]),
  ],
  [
    "Escaped newlines inside a token survive",
    same(collect(['event: token\ndata: {"text":"a\\nb"}\n\n']), [["token", { text: "a\nb" }]]),
  ],
  [
    "An unfinished frame is not emitted",
    collect(['event: step\ndata: {"node":"x"}\n']).length === 0,
  ],
  [
    "Bad JSON becomes an error event and the next frame still works",
    (() => {
      const events = collect(["event: step\ndata: {oops\n\nevent: done\ndata: {}\n\n"]);
      return events.length === 2 && events[0][0] === "error" && typeof events[0][1].message === "string" && events[1][0] === "done";
    })(),
  ],
  [
    "data: without a space is accepted",
    same(collect(['event: token\ndata:{"text":"x"}\n\n']), [["token", { text: "x" }]]),
  ],
];

async function readFromBytes() {
  const bytes = new TextEncoder().encode('event: token\ndata: {"text":"a\u2014b"}\n\nevent: done\ndata: {}\n\n');
  const cut = bytes.indexOf(0xe2) + 1; // inside the three-byte dash
  const body = new ReadableStream({
    start(controller) {
      controller.enqueue(bytes.slice(0, cut));
      controller.enqueue(bytes.slice(cut));
      controller.close();
    },
  });
  const events = [];
  await readSse(new Response(body), (event, data) => events.push([event, data]));
  return same(events, [["token", { text: "a\u2014b" }], ["done", {}]]);
}

cases.push(["Bytes cut inside a multi-byte character are decoded correctly", await readFromBytes()]);

let passed = 0;
for (const [name, ok] of cases) {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}`);
  if (ok) passed += 1;
}
console.log(`\nPassed ${passed}/${cases.length}`);
process.exitCode = passed === cases.length ? 0 : 1;