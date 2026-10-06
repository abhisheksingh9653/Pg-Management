/**
 * Authentication Helper Functions & Session Management
 */

const Auth = {
  getToken() {
    return localStorage.getItem(CONFIG.TOKEN_KEY);
  },

  getUser() {
    const userStr = localStorage.getItem(CONFIG.USER_KEY);
    if (!userStr) return null;
    try {
      return JSON.parse(userStr);
    } catch {
      return null;
    }
  },

  isAuthenticated() {
    const token = this.getToken();
    return !!token;
  },

  async login(usernameOrEmail, password) {
    const payload = {
      username_or_email: usernameOrEmail.trim(),
      password: password,
    };

    const data = await apiFetch("/auth/login", {
      method: "POST",
      body: payload,
    });

    if (data && data.access_token) {
      localStorage.setItem(CONFIG.TOKEN_KEY, data.access_token);
      localStorage.setItem(CONFIG.USER_KEY, JSON.stringify(data.user));
    }

    return data;
  },

  async logout() {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch (e) {
      // Continue client-side logout even if server fails
      console.warn("Logout endpoint error:", e);
    } finally {
      localStorage.removeItem(CONFIG.TOKEN_KEY);
      localStorage.removeItem(CONFIG.USER_KEY);
      window.location.href = "login.html";
    }
  },

  async refreshUserProfile() {
    try {
      const user = await apiFetch("/auth/me", { method: "GET" });
      localStorage.setItem(CONFIG.USER_KEY, JSON.stringify(user));
      return user;
    } catch (e) {
      return null;
    }
  },

  requireAuth() {
    if (!this.isAuthenticated()) {
      window.location.href = "login.html";
      return false;
    }
    return true;
  },

  redirectIfAuthenticated() {
    if (this.isAuthenticated()) {
      window.location.href = "dashboard.html";
    }
  },
};
