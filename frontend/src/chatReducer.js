export function newAssistantMessage() {
  return { role: "assistant", content: "", steps: [], sources: [], action: null, error: null, done: false };
}

export function fromHistory(entry) {
  if (entry.role === "assistant") {
    return { ...newAssistantMessage(), content: entry.content, done: true };
  }
  return { role: "user", content: entry.content };
}

export function fromDecision(result) {
  return { ...newAssistantMessage(), content: result.message, steps: result.steps ?? [], done: true };
}

export function applyEvent(message, event, data) {
  switch (event) {
    case "step":
      return { ...message, steps: [...message.steps, data] };
    case "token":
      return { ...message, content: message.content + data.text };
    case "message":
      return { ...message, content: data.text };
    case "sources":
      return { ...message, sources: data.sources };
    case "interrupt":
      return { ...message, action: data.action };
    case "error":
      return { ...message, error: data.message };
    case "done":
      return { ...message, done: true };
    default:
      return message;
  }
}