const configuredApiBaseUrl = document.body.dataset.apiBaseUrl || "http://localhost:8000";
const apiBaseUrl = configuredApiBaseUrl === "http://localhost:8000"
  ? window.location.origin
  : configuredApiBaseUrl;
const API_BASE_URL = apiBaseUrl.replace(/\/+$/, "");

export class ApiError extends Error {
  constructor(message, code = "request_failed", status = 0, hint = "") {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.hint = hint;
  }
}

const errorHints = {
  ollama_connection_error: "Check that Ollama is running locally, then try again.",
  ollama_model_not_found: "Pull the configured model in Ollama, then try again.",
  ollama_timeout: "Local inference took too long. Try a shorter question.",
};

export function errorHintForCode(code) {
  return errorHints[code] || "";
}

function getCsrfToken() {
  const cookie = document.cookie
    .split(";")
    .map((value) => value.trim())
    .find((value) => value.startsWith("csrftoken="));
  return cookie ? decodeURIComponent(cookie.slice("csrftoken=".length)) : "";
}

function validationMessage(payload) {
  if (!payload || typeof payload !== "object") return "";
  const entries = Object.entries(payload).map(([field, value]) => {
    const message = Array.isArray(value) ? value.join(" ") : String(value);
    return field === "non_field_errors" ? message : `${field}: ${message}`;
  });
  return entries.join(" ");
}

async function request(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers);
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrfToken = getCsrfToken();
    if (csrfToken) headers.set("X-CSRFToken", csrfToken);
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(
      `Could not connect to the PocketLM API at ${API_BASE_URL}.`,
      "api_connection_error",
      0,
      "Make sure the Django server is running and the API URL is correct.",
    );
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const message = payload?.error || validationMessage(payload) || `The request failed (${response.status}).`;
    const code = payload?.code || "request_failed";
    throw new ApiError(message, code, response.status, errorHints[code] || "");
  }
  return payload;
}

export function listDocuments() {
  return request("/api/documents/");
}

export function uploadDocument(title, file) {
  const body = new FormData();
  body.append("title", title);
  body.append("file", file);
  return request("/api/documents/", { method: "POST", body });
}

export function deleteDocument(documentId) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/`, {
    method: "DELETE",
  });
}

export function askDocument(documentId, question) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/ask/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}
