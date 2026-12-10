// Thin fetch wrapper. JWT is kept in sessionStorage (cleared when the tab closes).
// Trade-off to mention in the report: sessionStorage is readable by injected scripts (XSS),
// an httpOnly cookie would be safer but needs CSRF protection on the backend.
const BASE = import.meta.env.VITE_API_BASE || "";
const KEY = "lf_token";

let token = sessionStorage.getItem(KEY) || null;
let onUnauthorized = () => {};

export const getToken = () => token;
export function setToken(t) {
  token = t;
  if (t) sessionStorage.setItem(KEY, t);
  else sessionStorage.removeItem(KEY);
}
export const setUnauthorizedHandler = (fn) => {
  onUnauthorized = fn;
};

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function messageFrom(body, status) {
  if (!body) return `Request failed (${status})`;
  const { detail, errors } = body;
  const list = Array.isArray(detail) ? detail : Array.isArray(errors) ? errors : null;
  if (list) {
    return list
      .map((e) => {
        const field = (e.loc || []).filter((p) => p !== "body" && p !== "query").join(".");
        return field ? `${field}: ${e.msg}` : e.msg;
      })
      .join(" · ");
  }
  return typeof detail === "string" ? detail : `Request failed (${status})`;
}

async function request(method, path, { params, json, form, urlencoded, auth = true } = {}) {
  const url = new URL(BASE + path, window.location.origin);
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
  });

  const headers = {};
  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = form; // browser sets the multipart boundary
  } else if (urlencoded) {
    body = new URLSearchParams(urlencoded);
  }
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(url, { method, headers, body });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }

  let data = null;
  if ((res.headers.get("content-type") || "").includes("application/json")) {
    data = await res.json().catch(() => null);
  }
  if (!res.ok) {
    if (res.status === 401 && auth && token) onUnauthorized();
    throw new ApiError(messageFrom(data, res.status), res.status);
  }
  return data;
}

export const api = {
  get: (path, params) => request("GET", path, { params }),
  post: (path, json) => request("POST", path, { json: json ?? {} }),
  postForm: (path, form) => request("POST", path, { form }),
  login: (username, password) =>
    request("POST", "/api/admin/login", { urlencoded: { username, password }, auth: false }),
};
