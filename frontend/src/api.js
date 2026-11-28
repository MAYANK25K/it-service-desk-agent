import { readSse } from "./sse.js";

export const API_BASE = "http://localhost:8000/api";

async function getJson(path) {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`Request to ${path} failed: ${response.status}`);
  }
  return response.json();
}

async function errorText(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return "That message can't be sent. It is empty or too long.";
  } catch {
    // fall through to the generic text
  }
  return `Request failed (${response.status}).`;
}

export function getHealth() {
  return getJson("/health");
}

export async function getThreads() {
  const data = await getJson("/threads");
  return data.threads;
}

export function getMessages(threadId) {
  return getJson(`/threads/${encodeURIComponent(threadId)}/messages`);
}

export async function createThread() {
  const response = await fetch(`${API_BASE}/threads`, { method: "POST" });
  if (!response.ok) throw new Error(await errorText(response));
  return response.json();
}

export async function streamChat(threadId, message, onEvent) {
  const response = await fetch(`${API_BASE}/threads/${encodeURIComponent(threadId)}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!response.ok) throw new Error(await errorText(response));
  await readSse(response, onEvent);
}