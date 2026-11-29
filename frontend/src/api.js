import { readSse } from "./sse.js";

export const API_BASE = "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function errorFrom(response, validationText = "The request was not valid.") {
  let message = `Request failed (${response.status}).`;
  try {
    const body = await response.json();
    if (typeof body.detail === "string") message = body.detail;
    else if (Array.isArray(body.detail)) message = validationText;
  } catch {
    // keep the generic message
  }
  return new ApiError(message, response.status);
}

async function getJson(path) {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw await errorFrom(response);
  return response.json();
}

function postJson(path, body) {
  return fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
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
  const response = await postJson("/threads");
  if (!response.ok) throw await errorFrom(response);
  return response.json();
}

export async function streamChat(threadId, message, onEvent) {
  const response = await postJson(`/threads/${encodeURIComponent(threadId)}/chat`, { message });
  if (!response.ok) throw await errorFrom(response, "That message can't be sent. It is empty or too long.");
  await readSse(response, onEvent);
}

export async function sendDecision(threadId, decision, args) {
  const body = args ? { decision, args } : { decision };
  const response = await postJson(`/threads/${encodeURIComponent(threadId)}/decision`, body);
  if (!response.ok) throw await errorFrom(response);
  return response.json();
}


export async function deleteThread(threadId) {
  const response = await fetch(`${API_BASE}/threads/${encodeURIComponent(threadId)}`, { method: "DELETE" });
  if (!response.ok) throw await errorFrom(response);
}