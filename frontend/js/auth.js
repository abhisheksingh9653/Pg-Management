const Auth = {
  getToken() {
    return localStorage.getItem(CONFIG.TOKEN_KEY);
  },

  getUser() {
    try {
      return JSON.parse(localStorage.getItem(CONFIG.USER_KEY) || "null");
    } catch {
      return null;
    }
  },

  isAuthenticated() {
    return !!this.getToken();
  },

  async login(usernameOrEmail, password) {
    const data = await apiFetch("/auth/login", {
      method: "POST",
      body: { username_or_email: usernameOrEmail.trim(), password },
      skipAuthRedirect: true,
    });
    if (data && data.access_token) {
      localStorage.setItem(CONFIG.TOKEN_KEY, data.access_token);
      localStorage.setItem(CONFIG.USER_KEY, JSON.stringify(data.user));
    }
    return data;
  },

  async logout() {
    try {
      await apiFetch("/auth/logout", { method: "POST", skipAuthRedirect: true });
    } catch (_) {
      // ignore logout network errors
    } finally {
      localStorage.removeItem(CONFIG.TOKEN_KEY);
      localStorage.removeItem(CONFIG.USER_KEY);
      window.location.href = "login.html";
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
