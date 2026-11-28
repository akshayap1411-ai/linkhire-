const API_BASE = "http://127.0.0.1:5000";

function getToken() {
  return localStorage.getItem("linkhire_token");
}

export function setToken(token) {
  if (token) localStorage.setItem("linkhire_token", token);
  else localStorage.removeItem("linkhire_token");
}

/**
 * Thin fetch wrapper for the Flask /api/* backend.
 * - Prefixes API_BASE automatically.
 * - Attaches the bearer token from localStorage when present.
 * - JSON-encodes plain object bodies (unless it's already FormData).
 * - Throws an Error with the backend's message on non-2xx responses,
 *   so callers can just try/catch a single await.
 */
export async function apiFetch(path, { method = "GET", body, headers = {} } = {}) {
  const token = getToken();
  const finalHeaders = { ...headers };
  let finalBody = body;

  if (body && !(body instanceof FormData)) {
    finalHeaders["Content-Type"] = "application/json";
    finalBody = JSON.stringify(body);
  }
  if (token) {
    finalHeaders["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: finalHeaders,
    body: finalBody,
  });

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const data = isJson ? await response.json() : null;

  if (!response.ok) {
    const message = (data && (data.error || data.message)) || `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}
