/**
 * Reports, Analytics, Data Exports & Profile Controller
 */

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function showToast(message, type = "success") {
  if (typeof PGsManager !== "undefined" && typeof PGsManager.showToast === "function") {
    PGsManager.showToast(message, type);
  } else {
    console.log(`[Toast ${type}]: ${message}`);
  }
}

const ReportsManager = {
  currentOverview: null,

  init() {
    this.setupMonthPicker();
    this.bindEvents();
  },

  setupMonthPicker() {
    const monthPicker = document.getElementById("reportsMonthFilter");
    if (monthPicker && !monthPicker.value) {
      const now = new Date();
      const yyyy = now.getFullYear();
      const mm = String(now.getMonth() + 1).padStart(2, "0");
      monthPicker.value = `${yyyy}-${mm}`;
    }
  },

  bindEvents() {
    // Refresh button
    const refreshBtn = document.getElementById("refreshReportsBtn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => this.loadOverview());
    }

    // Month picker change
    const monthPicker = document.getElementById("reportsMonthFilter");
    if (monthPicker) {
      monthPicker.addEventListener("change", () => this.loadOverview());
    }

    // Tab activation listener to reload metrics on tab switch
    const reportsTab = document.getElementById("nav-reports-tab");
    if (reportsTab) {
      reportsTab.addEventListener("shown.bs.tab", () => {
        this.loadOverview();
      });
    }

    // CSV Export buttons
    const expCustBtn = document.getElementById("exportCustomersBtn");
    if (expCustBtn) {
      expCustBtn.addEventListener("click", () => this.exportResidents());
    }

    const expPayBtn = document.getElementById("exportPaymentsBtn");
    if (expPayBtn) {
      expPayBtn.addEventListener("click", () => this.exportPayments());
    }

    const expDuesBtn = document.getElementById("exportPendingDuesBtn");
    if (expDuesBtn) {
      expDuesBtn.addEventListener("click", () => this.exportPendingDues());
    }

    // Change Password Form
    const changePassForm = document.getElementById("changePasswordForm");
    if (changePassForm) {
      changePassForm.addEventListener("submit", (e) => this.handleChangePassword(e));
    }
  },

  async loadOverview() {
    const monthPicker = document.getElementById("reportsMonthFilter");
    const billingMonth = monthPicker ? monthPicker.value : "";
    const refreshBtn = document.getElementById("refreshReportsBtn");

    if (refreshBtn) {
      refreshBtn.disabled = true;
      refreshBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Refreshing...';
    }

    try {
      const url = `/reports/overview${billingMonth ? `?billing_month=${billingMonth}` : ""}`;
      const data = await apiFetch(url);
      this.currentOverview = data;
      this.renderOverview(data);
    } catch (error) {
      console.error("Failed to load analytics overview:", error);
      if (typeof showToast === "function") {
        showToast(`Failed to load reports: ${error.message}`, "danger");
      }
    } finally {
      if (refreshBtn) {
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = '<i class="bi bi-arrow-clockwise me-1"></i> Refresh Analytics';
      }
    }
  },

  renderOverview(data) {
    if (!data) return;

    const fin = data.financials || {};
    const res = data.residents || {};
    const prop = data.properties || {};

    // Financial Cards
    const expRentEl = document.getElementById("repExpectedRent");
    if (expRentEl) expRentEl.textContent = `₹${(fin.expected_monthly_rent || 0).toLocaleString("en-IN")}`;

    const collMonthEl = document.getElementById("repCollectedMonth");
    if (collMonthEl) collMonthEl.textContent = `₹${(fin.collected_this_month || 0).toLocaleString("en-IN")}`;

    const pendMonthEl = document.getElementById("repPendingMonth");
    if (pendMonthEl) pendMonthEl.textContent = `₹${(fin.pending_this_month || 0).toLocaleString("en-IN")}`;

    const allTimeEl = document.getElementById("repAllTimeCollected");
    if (allTimeEl) allTimeEl.textContent = `₹${(fin.all_time_collected || 0).toLocaleString("en-IN")}`;

    const netProfitEl = document.getElementById("repNetProfit");
    if (netProfitEl && fin.net_profit_this_month !== undefined) {
      netProfitEl.textContent = `₹${(fin.net_profit_this_month || 0).toLocaleString("en-IN")}`;
    }

    const expTotalEl = document.getElementById("repTotalExpenses");
    if (expTotalEl && fin.total_expenses_this_month !== undefined) {
      expTotalEl.textContent = `₹${(fin.total_expenses_this_month || 0).toLocaleString("en-IN")}`;
    }

    // Collection Efficiency Rate & Progress Bar
    const rate = fin.collection_rate_percent != null ? fin.collection_rate_percent : 0;
    const rateEl = document.getElementById("repCollectionRate");
    if (rateEl) rateEl.textContent = `${rate}%`;

    const progBar = document.getElementById("repCollectionProgressBar");
    if (progBar) {
      progBar.style.width = `${Math.min(100, Math.max(0, rate))}%`;
      progBar.className = "progress-bar";
      if (rate >= 80) {
        progBar.classList.add("bg-success");
      } else if (rate >= 50) {
        progBar.classList.add("bg-warning");
      } else {
        progBar.classList.add("bg-danger");
      }
    }

    // Resident & Operational KPI Cards
    const actResEl = document.getElementById("repActiveResidents");
    if (actResEl) actResEl.textContent = `${res.active || 0} Active`;

    const vacResEl = document.getElementById("repVacatedResidents");
    if (vacResEl) vacResEl.textContent = `${res.vacated || 0} Vacated`;

    const depEl = document.getElementById("repDepositHeld");
    if (depEl) depEl.textContent = `₹${(fin.total_deposit_held || 0).toLocaleString("en-IN")}`;

    const propEl = document.getElementById("repTotalProperties");
    if (propEl) propEl.textContent = `${prop.active || 0} / ${prop.total || 0} Active`;

    // Render Recent Payment Activity
    this.renderRecentPayments(data.recent_payments || []);

    // Render Recent Check-ins
    this.renderRecentCheckins(data.recent_checkins || []);
  },

  renderRecentPayments(payments) {
    const container = document.getElementById("recentPaymentsList");
    if (!container) return;

    if (!payments || payments.length === 0) {
      container.innerHTML = `
        <div class="p-4 text-center text-muted small">
          <i class="bi bi-inbox fs-3 d-block mb-1"></i>
          No recent payment records found
        </div>
      `;
      return;
    }

    const html = payments
      .map((p) => {
        let badgeClass = "badge-paid";
        if (p.status === "partial") badgeClass = "badge-partial";
        if (p.status === "unpaid") badgeClass = "badge-unpaid";

        const dateStr = p.payment_date ? new Date(p.payment_date).toLocaleDateString("en-IN", { month: "short", day: "numeric", year: "numeric" }) : "-";

        return `
          <div class="activity-item d-flex align-items-center justify-content-between gap-3">
            <div class="d-flex align-items-center gap-3 min-w-0">
              <div class="rounded-circle bg-success-subtle text-success p-2 d-flex align-items-center justify-content-center" style="width: 38px; height: 38px;">
                <i class="bi bi-cash-coin fs-6"></i>
              </div>
              <div class="text-truncate">
                <div class="fw-semibold text-dark text-truncate">${escapeHtml(p.resident_name || "Unknown")}</div>
                <div class="text-muted small text-truncate">
                  <span>${escapeHtml(p.pg_name || "PG")}</span> • 
                  <span>${escapeHtml(p.payment_mode || "Mode")}</span> • 
                  <span>${dateStr}</span>
                </div>
              </div>
            </div>
            <div class="text-end text-nowrap">
              <div class="fw-bold text-success">₹${Number(p.amount || 0).toLocaleString("en-IN")}</div>
              <span class="badge ${badgeClass} text-uppercase" style="font-size: 0.68rem;">${p.status}</span>
            </div>
          </div>
        `;
      })
      .join("");

    container.innerHTML = html;
  },

  renderRecentCheckins(checkins) {
    const container = document.getElementById("recentCheckinsList");
    if (!container) return;

    if (!checkins || checkins.length === 0) {
      container.innerHTML = `
        <div class="p-4 text-center text-muted small">
          <i class="bi bi-people fs-3 d-block mb-1"></i>
          No recent resident onboarding records found
        </div>
      `;
      return;
    }

    const html = checkins
      .map((c) => {
        const isVacated = c.status === "vacated";
        const dateStr = c.joining_date ? new Date(c.joining_date).toLocaleDateString("en-IN", { month: "short", day: "numeric", year: "numeric" }) : "-";

        return `
          <div class="activity-item d-flex align-items-center justify-content-between gap-3">
            <div class="d-flex align-items-center gap-3 min-w-0">
              <div class="rounded-circle ${isVacated ? "bg-secondary-subtle text-secondary" : "bg-primary-subtle text-primary"} p-2 d-flex align-items-center justify-content-center" style="width: 38px; height: 38px;">
                <i class="bi bi-person-check fs-6"></i>
              </div>
              <div class="text-truncate">
                <div class="fw-semibold text-dark text-truncate">${escapeHtml(c.name || "Resident")}</div>
                <div class="text-muted small text-truncate">
                  <span>${escapeHtml(c.pg_name || "PG")}</span> • 
                  <span>Room ${escapeHtml(c.room_no || "-")}</span>
                </div>
              </div>
            </div>
            <div class="text-end text-nowrap">
              <div class="small text-muted">${dateStr}</div>
              <span class="badge ${isVacated ? "bg-secondary-subtle text-secondary" : "bg-success-subtle text-success"}" style="font-size: 0.68rem;">
                ${isVacated ? "Vacated" : "Active"}
              </span>
            </div>
          </div>
        `;
      })
      .join("");

    container.innerHTML = html;
  },

  async downloadCsvFile(endpoint, defaultFilename, btnElement) {
    let originalHtml = "";
    if (btnElement) {
      btnElement.disabled = true;
      originalHtml = btnElement.innerHTML;
      btnElement.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Preparing CSV...';
    }

    try {
      const token = localStorage.getItem(CONFIG.TOKEN_KEY);
      const url = `${CONFIG.API_BASE_URL}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;

      const response = await fetch(url, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        let errMessage = "Download failed";
        try {
          const errData = await response.json();
          errMessage = errData.detail || errMessage;
        } catch (_) {}
        throw new Error(errMessage);
      }

      const blob = await response.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = downloadUrl;

      // Parse filename from Content-Disposition if available
      let filename = defaultFilename;
      const disposition = response.headers.get("content-disposition");
      if (disposition && disposition.includes("filename=")) {
        const matches = /filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/.exec(disposition);
        if (matches != null && matches[1]) {
          filename = matches[1].replace(/['"]/g, "");
        }
      }

      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(downloadUrl);

      if (typeof showToast === "function") {
        showToast(`Successfully downloaded: ${filename}`, "success");
      }
    } catch (error) {
      console.error("Export error:", error);
      if (typeof showToast === "function") {
        showToast(`Export failed: ${error.message}`, "danger");
      }
    } finally {
      if (btnElement) {
        btnElement.disabled = false;
        btnElement.innerHTML = originalHtml;
      }
    }
  },

  exportResidents() {
    const btn = document.getElementById("exportCustomersBtn");
    this.downloadCsvFile("/reports/export/customers", "residents_directory.csv", btn);
  },

  exportPayments() {
    const btn = document.getElementById("exportPaymentsBtn");
    const monthPicker = document.getElementById("reportsMonthFilter");
    const billingMonth = monthPicker ? monthPicker.value : "";
    const endpoint = `/reports/export/payments${billingMonth ? `?billing_month=${billingMonth}` : ""}`;
    this.downloadCsvFile(endpoint, "payments_ledger.csv", btn);
  },

  exportPendingDues() {
    const btn = document.getElementById("exportPendingDuesBtn");
    const monthPicker = document.getElementById("reportsMonthFilter");
    const billingMonth = monthPicker ? monthPicker.value : "";
    const endpoint = `/reports/export/pending-dues${billingMonth ? `?billing_month=${billingMonth}` : ""}`;
    this.downloadCsvFile(endpoint, "pending_dues_report.csv", btn);
  },

  async handleChangePassword(event) {
    event.preventDefault();
    const alertBox = document.getElementById("changePasswordAlert");
    const submitBtn = document.getElementById("changePasswordSubmitBtn");
    const spinner = document.getElementById("changePasswordSpinner");

    const currentPass = document.getElementById("currentPasswordInput").value;
    const newPass = document.getElementById("newPasswordInput").value;
    const confirmPass = document.getElementById("confirmPasswordInput").value;

    if (alertBox) alertBox.classList.add("d-none");

    if (newPass.length < 6) {
      if (alertBox) {
        alertBox.className = "alert alert-danger small mb-3";
        alertBox.textContent = "New password must be at least 6 characters long.";
        alertBox.classList.remove("d-none");
      }
      return;
    }

    if (newPass !== confirmPass) {
      if (alertBox) {
        alertBox.className = "alert alert-danger small mb-3";
        alertBox.textContent = "New password and confirmation do not match.";
        alertBox.classList.remove("d-none");
      }
      return;
    }

    if (currentPass === newPass) {
      if (alertBox) {
        alertBox.className = "alert alert-danger small mb-3";
        alertBox.textContent = "New password must be different from current password.";
        alertBox.classList.remove("d-none");
      }
      return;
    }

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      await apiFetch("/auth/change-password", {
        method: "POST",
        body: {
          current_password: currentPass,
          new_password: newPass,
        },
      });

      if (alertBox) {
        alertBox.className = "alert alert-success small mb-3";
        alertBox.textContent = "Password changed successfully!";
        alertBox.classList.remove("d-none");
      }

      if (typeof showToast === "function") {
        showToast("Password updated successfully!", "success");
      }

      document.getElementById("changePasswordForm").reset();

      setTimeout(() => {
        const modalEl = document.getElementById("changePasswordModal");
        if (modalEl) {
          const modalInstance = bootstrap.Modal.getInstance(modalEl);
          if (modalInstance) modalInstance.hide();
        }
        if (alertBox) alertBox.classList.add("d-none");
      }, 1200);
    } catch (error) {
      if (alertBox) {
        alertBox.className = "alert alert-danger small mb-3";
        alertBox.textContent = error.message;
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },
};

// Auto-initialize when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
  ReportsManager.init();
});
