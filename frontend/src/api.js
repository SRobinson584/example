// Thin API client for the ACME Performance & Development backend.
//
// Requests go through the dev CORS proxy / CloudFront, which routes
// /api/<service-name>/<rest> to each Lambda. This whole app is deployed as one
// Lambda named "api", so the base is `${VITE_API_URL}/api/api` — the first
// `/api` is the proxy convention, the second `api` is the Lambda's name. Request
// paths below are relative to that (e.g. "/auth/login", "/employees").

const BASE = `${import.meta.env.VITE_API_URL || "http://localhost:3001"}/api/api`;
const TOKEN_KEY = "acme_token";
const ROLE_KEY = "acme_role";
const USER_KEY = "acme_user";

// ---- session storage ----
export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getRole() {
  return localStorage.getItem(ROLE_KEY);
}

export function getStoredUser() {
  const raw = localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(ROLE_KEY, user.role);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ROLE_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE}${path}`, { ...options, headers });

  // A 401 on an authenticated request means the token expired/was rejected —
  // drop the session so the UI returns to login. A 401 with no token (e.g. a
  // failed login attempt) is a normal error: let its message pass through.
  if (res.status === 401 && token) {
    clearSession();
    throw new Error("Your session has expired. Please log in again.");
  }
  if (!res.ok) {
    let detail = await res.text();
    try {
      detail = JSON.parse(detail).detail || detail;
    } catch (_) {
      /* keep raw text */
    }
    throw new Error(detail || `${res.status} ${res.statusText}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  // ---- auth ----
  async login(email, password) {
    const data = await request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setSession(data.access_token, data.user); // persist token + role + user
    return data.user;
  },
  async register(email, password) {
    return request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  me: () => request("/auth/me"),
  logout: () => clearSession(),

  // ---- data ----
  health: () => request("/health"),
  listEmployees: (q = "") =>
    request(`/employees${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  getEmployee: (id) => request(`/employees/${id}`),
  listReviews: (id) => request(`/employees/${id}/reviews`),
  listSkills: (id) => request(`/employees/${id}/competencies`),
  listTraining: (id) => request(`/employees/${id}/training`),
  listPlans: (id) => request(`/employees/${id}/development-plans`),
  listGoals: (id) => request(`/employees/${id}/career-goals`),
  skillGaps: () => request("/analytics/skill-gaps"),

  // ---- create (manager / hr) ----
  addReview: (id, body) =>
    request(`/employees/${id}/reviews`, { method: "POST", body: JSON.stringify(body) }),
  addTraining: (id, body) =>
    request(`/employees/${id}/training`, { method: "POST", body: JSON.stringify(body) }),
  addPlan: (id, body) =>
    request(`/employees/${id}/development-plans`, { method: "POST", body: JSON.stringify(body) }),
  addGoal: (id, body) =>
    request(`/employees/${id}/career-goals`, { method: "POST", body: JSON.stringify(body) }),
};
