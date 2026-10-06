/**
 * Centralized API Client with JWT Auth & Automatic 401 Handling
 */

async function apiFetch(endpoint, options = {}) {
  const url = endpoint.startsWith("http")
    ? endpoint
    : `${CONFIG.API_BASE_URL}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;

  const headers = { ...options.headers };
  const token = localStorage.getItem(CONFIG.TOKEN_KEY);

  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // Handle JSON bodies automatically if not FormData
  let body = options.body;
  if (body && typeof body === "object" && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }

  const config = {
    ...options,
    headers,
    body,
  };

  try {
    const response = await fetch(url, config);

    // Global 401 Unauthorized handling: clear credentials and redirect to login
    if (response.status === 401) {
      localStorage.removeItem(CONFIG.TOKEN_KEY);
      localStorage.removeItem(CONFIG.USER_KEY);
      if (!window.location.pathname.endsWith("login.html") && !window.location.pathname.endsWith("/")) {
        window.location.href = "login.html";
      }
      const errorData = await response.json().catch(() => ({}));
      const message = errorData.detail || "Session expired or unauthorized. Please log in.";
      throw new Error(message);
    }

    // Try parsing response as JSON, fallback to text
    const contentType = response.headers.get("content-type");
    let responseData;
    if (contentType && contentType.includes("application/json")) {
      responseData = await response.json();
    } else {
      responseData = await response.text();
    }

    if (!response.ok) {
      let errorMessage = "An unexpected error occurred";
      if (typeof responseData === "object" && responseData !== null) {
        if (typeof responseData.detail === "string") {
          errorMessage = responseData.detail;
        } else if (Array.isArray(responseData.detail)) {
          // Pydantic validation error array
          errorMessage = responseData.detail.map((err) => `${err.loc ? err.loc.join(" -> ") : ""}: ${err.msg}`).join("; ");
        } else if (responseData.message) {
          errorMessage = responseData.message;
        }
      } else if (typeof responseData === "string" && responseData.trim()) {
        errorMessage = responseData;
      }
      throw new Error(errorMessage);
    }

    return responseData;
  } catch (error) {
    throw error;
  }
}
