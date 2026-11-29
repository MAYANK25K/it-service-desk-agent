function capitalise(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function actionTitle(toolName) {
  return capitalise(String(toolName).replace(/_/g, " "));
}

export function fieldLabel(key) {
  const words = String(key)
    .split("_")
    .map((word) => (word === "id" ? "ID" : word));
  return capitalise(words.join(" "));
}

export function riskClass(risk) {
  const level = String(risk ?? "").toLowerCase();
  return ["low", "medium", "high"].includes(level) ? level : "unknown";
}

export function changedArgs(original, draft) {
  const changes = {};
  for (const [key, value] of Object.entries(draft)) {
    const before = original[key] == null ? "" : String(original[key]).trim();
    const after = String(value).trim();
    if (after !== before) changes[key] = after;
  }
  return changes;
}