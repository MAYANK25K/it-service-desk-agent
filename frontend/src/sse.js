export function createSseParser(onEvent) {
  let buffer = "";

  function dispatch(frame) {
    let event = "message";
    const data = [];
    for (const line of frame.split("\n")) {
      if (line.startsWith(":")) continue;
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
    }
    if (data.length === 0) return;

    let payload;
    try {
      payload = JSON.parse(data.join("\n"));
    } catch {
      onEvent("error", { message: "Received an unreadable event from the server." });
      return;
    }
    onEvent(event, payload);
  }

  return {
    feed(text) {
      buffer = (buffer + text).replace(/\r\n/g, "\n");
      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        if (frame.trim()) dispatch(frame);
        boundary = buffer.indexOf("\n\n");
      }
    },
  };
}

export async function readSse(response, onEvent) {
  const parser = createSseParser(onEvent);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    parser.feed(decoder.decode(value, { stream: true }));
  }
  parser.feed(decoder.decode());
}