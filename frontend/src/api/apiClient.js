const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");
const TOKEN_KEY = "ics_access_token";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function getStoredToken() {
  return window.localStorage.getItem(TOKEN_KEY);
}

function parseError(payload, fallback) {
  if (typeof payload?.detail === "string") {
    return payload.detail;
  }
  if (Array.isArray(payload?.detail)) {
    return payload.detail[0]?.msg || fallback;
  }
  return fallback;
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  const token = getStoredToken();
  if (options.auth !== false && token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers,
      body:
        options.body === undefined
          ? undefined
          : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError("Unable to reach the API. Please try again.", 0);
  }

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      parseError(payload, `Request failed (${response.status})`),
      response.status,
    );
  }
  return payload;
}

export const apiClient = {
  register({ email, password, displayName }) {
    return request("/auth/register", {
      method: "POST",
      auth: false,
      body: {
        email,
        password,
        display_name: displayName,
      },
    });
  },
  login({ email, password }) {
    return request("/auth/login", {
      method: "POST",
      auth: false,
      body: { email, password },
    });
  },
  me() {
    return request("/auth/me");
  },
  logout() {
    return request("/auth/logout", { method: "POST" });
  },
  createTicket(message, channel = "Web", subject = null) {
    return request("/tickets", {
      method: "POST",
      body: { message, channel, subject },
    });
  },
  listTickets(filters = {}) {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    const query = params.toString();
    return request(`/tickets${query ? `?${query}` : ""}`);
  },
  getTicket(ticketId) {
    return request(`/tickets/${ticketId}`);
  },
  addFollowUp(ticketId, message) {
    return request(`/tickets/${ticketId}/messages`, {
      method: "POST",
      body: { message },
    });
  },
  listOrders() {
    return request("/orders");
  },
  sendSupportResponse(ticketId, message, status) {
    const body = { status };
    if (message) body.message = message;
    return request(`/tickets/${ticketId}/support-response`, {
      method: "POST",
      body,
    });
  },
  getDashboard() {
    return request("/dashboard");
  },
  listApprovals(status = "PENDING_APPROVAL") {
    return request(`/approvals?status=${status}`);
  },
  reviewApproval(requestId, decision, reason) {
    return request(`/approvals/${requestId}/review`, {
      method: "POST",
      body: { decision, reason },
    });
  },
  getAudit(ticketId) {
    return request(`/tickets/${ticketId}/audit`);
  },
  setToken(token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  },
  clearToken() {
    window.localStorage.removeItem(TOKEN_KEY);
  },
  getToken() {
    return getStoredToken();
  },
};
