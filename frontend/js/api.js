/**
 * Shared API client with JWT authentication and clean error handling.
 */
async function apiFetch(endpoint, options = {}) {
  const url = endpoint.startsWith("http")
    ? endpoint
    : `${CONFIG.API_BASE_URL}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;

  const tokenKey = options.tokenKey || CONFIG.TOKEN_KEY;
  const loginPage = options.loginPage || "login.html";

  const headers = { ...options.headers };
  const token = localStorage.getItem(tokenKey);
  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let body = options.body;
  if (body && typeof body === "object" && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }

  const response = await fetch(url, {
    method: options.method || "GET",
    headers,
    body,
  });

  if (response.status === 401) {
    if (!options.skipAuthRedirect) {
      localStorage.removeItem(tokenKey);
      if (tokenKey === CONFIG.TOKEN_KEY) {
        localStorage.removeItem(CONFIG.USER_KEY);
        if (!window.location.pathname.endsWith("login.html")) {
          window.location.href = loginPage;
        }
      }
    }
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || "Invalid login or session expired.");
  }

  const ct = response.headers.get("content-type") || "";
  const data = ct.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    let message = "Something went wrong. Please try again.";
    if (typeof data === "object" && data !== null) {
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail)) {
        message = data.detail.map((e) => e.msg || "Invalid value").join("; ");
      } else if (data.message) {
        message = data.message;
      }
    } else if (typeof data === "string" && data.trim()) {
      message = data;
    }
    throw new Error(message);
  }

  return data;
}

/** Format number as INR currency string */
function formatINR(value) {
  const num = Number(value || 0);
  return "₹" + num.toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

/** Escape HTML to prevent XSS when inserting user data */
function esc(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/** Format ISO date or datetime cleanly for display */
function formatDate(iso) {
  if (!iso) return "-";
  const d = new Date(iso);
  if (isNaN(d)) return String(iso);
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

/** Current billing month in YYYY-MM */
function currentMonth() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

/** Today in YYYY-MM-DD */
function todayISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Show a clean toast notification */
function showToast(message, type = "success") {
  let container = document.getElementById("toastContainer");
  if (!container) {
    container = document.createElement("div");
    container.id = "toastContainer";
    document.body.appendChild(container);
  }
  const colorMap = {
    success: "text-bg-success",
    danger: "text-bg-danger",
    warning: "text-bg-warning",
    info: "text-bg-primary",
  };
  const el = document.createElement("div");
  el.className = `toast align-items-center ${colorMap[type] || "text-bg-success"} border-0 show`;
  el.setAttribute("role", "alert");
  el.innerHTML = `<div class="d-flex"><div class="toast-body small fw-medium">${esc(message)}</div><button type="button" class="btn-close btn-close-white me-2 m-auto" aria-label="Close"></button></div>`;
  el.querySelector("button").onclick = () => el.remove();
  container.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

/** Map complaint status consistently (DB uses 'Open', UI displays 'Pending') */
function complaintStatusInfo(raw) {
  const s = (raw || "").toLowerCase();
  if (s === "resolved") return { label: "Resolved", cls: "status-green" };
  if (s === "in progress") return { label: "In Progress", cls: "status-blue" };
  return { label: "Pending", cls: "status-amber" };
}

/** Map payment status consistently */
function paymentStatusInfo(raw) {
  const s = (raw || "").toLowerCase();
  if (s === "paid") return { label: "Paid", cls: "status-green" };
  if (s === "partial") return { label: "Partial", cls: "status-amber" };
  if (s === "overdue") return { label: "Overdue", cls: "status-red" };
  if (s === "unpaid") return { label: "Pending", cls: "status-red" };
  return { label: "Pending", cls: "status-amber" };
}
