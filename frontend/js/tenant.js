/**
 * Resident Self-Service Portal Controller
 * Connects with /api/tenant endpoints for profiles, dues, UPI payments, receipts, notices, and complaints
 */

const TenantPortal = {
  TOKEN_KEY: "tenant_access_token",
  tenant: null,
  dues: null,
  payments: [],
  notices: [],
  complaints: [],
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const upiModalEl = document.getElementById("tenantUpiModal");
    const receiptModalEl = document.getElementById("tenantReceiptModal");
    const lodgeModalEl = document.getElementById("tenantLodgeComplaintModal");
    const pinModalEl = document.getElementById("tenantChangePinModal");

    if (upiModalEl && window.bootstrap) {
      this.modals.upi = new bootstrap.Modal(upiModalEl);
    }
    if (receiptModalEl && window.bootstrap) {
      this.modals.receipt = new bootstrap.Modal(receiptModalEl);
    }
    if (lodgeModalEl && window.bootstrap) {
      this.modals.lodge = new bootstrap.Modal(lodgeModalEl);
    }
    if (pinModalEl && window.bootstrap) {
      this.modals.pin = new bootstrap.Modal(pinModalEl);
    }

    this.bindEvents();
    this.checkSession();
  },

  bindEvents() {
    // Login Form Submit
    const loginForm = document.getElementById("tenantLoginForm");
    if (loginForm) {
      loginForm.addEventListener("submit", (e) => this.handleLogin(e));
    }

    // Logout Button
    const logoutBtn = document.getElementById("tenantLogoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", () => this.logout());
    }

    // Lodge Complaint Form Submit
    const lodgeForm = document.getElementById("tenantLodgeComplaintForm");
    if (lodgeForm) {
      lodgeForm.addEventListener("submit", (e) => this.handleLodgeComplaint(e));
    }

    // Change PIN Form Submit
    const pinForm = document.getElementById("tenantChangePinForm");
    if (pinForm) {
      pinForm.addEventListener("submit", (e) => this.handleChangePin(e));
    }
  },

  getToken() {
    return localStorage.getItem(this.TOKEN_KEY);
  },

  setToken(token) {
    localStorage.setItem(this.TOKEN_KEY, token);
  },

  clearToken() {
    localStorage.removeItem(this.TOKEN_KEY);
  },

  async apiRequest(endpoint, options = {}) {
    const token = this.getToken();
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };

    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const res = await fetch(`${CONFIG.API_BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });

    if (res.status === 401) {
      this.clearToken();
      this.showLoginView();
      throw new Error("Session expired. Please log in again.");
    }

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data.detail || "An error occurred with the request.";
      throw new Error(msg);
    }

    return data;
  },

  async checkSession() {
    const token = this.getToken();
    if (!token) {
      this.showLoginView();
      return;
    }

    try {
      this.tenant = await this.apiRequest("/tenant/me");
      this.showDashboardView();
      this.loadAllData();
    } catch {
      this.clearToken();
      this.showLoginView();
    }
  },

  showLoginView() {
    const loginSec = document.getElementById("tenantLoginSection");
    const dashSec = document.getElementById("tenantDashboardSection");
    const navControls = document.getElementById("tenantNavControls");

    if (loginSec) loginSec.classList.remove("d-none");
    if (dashSec) dashSec.classList.add("d-none");
    if (navControls) navControls.classList.add("d-none");
  },

  showDashboardView() {
    const loginSec = document.getElementById("tenantLoginSection");
    const dashSec = document.getElementById("tenantDashboardSection");
    const navControls = document.getElementById("tenantNavControls");

    if (loginSec) loginSec.classList.add("d-none");
    if (dashSec) dashSec.classList.remove("d-none");
    if (navControls) navControls.classList.remove("d-none");
    if (navControls) navControls.classList.add("d-flex");
  },

  fillAndLogin(phone, pin) {
    const phoneInput = document.getElementById("tenantLoginPhone");
    const pinInput = document.getElementById("tenantLoginPin");
    if (phoneInput) phoneInput.value = phone;
    if (pinInput) pinInput.value = pin;
    this.executeLogin(phone, pin);
  },

  async handleLogin(e) {
    e.preventDefault();
    const phone = document.getElementById("tenantLoginPhone").value.trim();
    const pin = document.getElementById("tenantLoginPin").value.trim();
    await this.executeLogin(phone, pin);
  },

  async executeLogin(phone, pin) {
    const alertBox = document.getElementById("tenantLoginAlert");
    const spinner = document.getElementById("tenantLoginSpinner");
    const submitBtn = document.getElementById("tenantLoginSubmitBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;

    try {
      const res = await fetch(`${CONFIG.API_BASE_URL}/tenant/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone, pin }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Authentication failed.");
      }

      this.setToken(data.access_token);
      this.tenant = await this.apiRequest("/tenant/me");
      this.showDashboardView();
      this.loadAllData();
      this.showToast(`Welcome back, ${this.tenant.name}!`, "success");
    } catch (err) {
      if (alertBox) {
        alertBox.textContent = err.message || "Invalid phone number or PIN.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  logout() {
    this.clearToken();
    this.tenant = null;
    this.showLoginView();
    this.showToast("You have been signed out.", "info");
  },

  async loadAllData() {
    this.renderHeader();
    await Promise.allSettled([
      this.loadStayDetails(),
      this.loadDues(),
      this.loadPayments(),
      this.loadNotices(),
      this.loadComplaints(),
    ]);
  },

  renderHeader() {
    if (!this.tenant) return;
    const t = this.tenant;

    const nameEl = document.getElementById("tenantHeaderName");
    const pgEl = document.getElementById("tenantHeaderPg");
    const roomEl = document.getElementById("tenantHeaderRoom");
    const bedEl = document.getElementById("tenantHeaderBed");

    if (nameEl) nameEl.textContent = t.name;
    if (pgEl) pgEl.textContent = t.pg_name;
    if (roomEl) roomEl.textContent = t.room_no;
    if (bedEl) bedEl.textContent = t.bed_no || "Single";
  },

  async loadStayDetails() {
    if (!this.tenant) return;
    const t = this.tenant;

    document.getElementById("stayRoomNo").textContent = `Room ${t.room_no}`;
    document.getElementById("stayBedNo").textContent = t.bed_no || "Unassigned";
    document.getElementById("stayJoiningDate").textContent = this.formatDate(t.joining_date);
    document.getElementById("stayMonthlyRent").textContent = `₹${Number(t.monthly_rent).toLocaleString("en-IN")}`;
    document.getElementById("staySecurityDeposit").textContent = `₹${Number(t.security_deposit).toLocaleString("en-IN")}`;
    document.getElementById("stayPhone").textContent = t.phone;
    document.getElementById("stayEmail").textContent = t.email || "Not specified";

    document.getElementById("stayPgName").textContent = t.pg_name;
    document.getElementById("stayPgAddress").textContent = t.pg_address || "Address on file";
    document.getElementById("stayPgCity").textContent = t.pg_city || "Bengaluru";

    const contact = t.pg_contact || "9876543210";
    document.getElementById("stayPgContact").textContent = contact;

    const callBtn = document.getElementById("stayCallBtn");
    const waBtn = document.getElementById("stayWhatsAppBtn");
    if (callBtn) callBtn.href = `tel:${contact}`;
    if (waBtn) {
      let cleanPhone = contact.replace(/\D/g, "");
      if (cleanPhone.length === 10) cleanPhone = "91" + cleanPhone;
      waBtn.href = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(`Hello, I am ${t.name} from Room ${t.room_no} at ${t.pg_name}.`)}`;
    }
  },

  async loadDues() {
    try {
      this.dues = await this.apiRequest("/tenant/dues");
      const d = this.dues;

      const badge = document.getElementById("tenantBillingMonthBadge");
      const title = document.getElementById("tenantDueStatusTitle");
      const sub = document.getElementById("tenantDueSubtitle");
      const rentEl = document.getElementById("tenantDueTotalRent");
      const paidEl = document.getElementById("tenantDuePaidAmount");
      const balEl = document.getElementById("tenantDueBalance");
      const actBox = document.getElementById("tenantPaymentActionBox");
      const tabBadge = document.getElementById("tenantDuesTabBadge");

      if (badge) badge.textContent = `Billing Month: ${d.billing_month}`;
      if (rentEl) rentEl.textContent = `₹${Number(d.monthly_rent).toLocaleString("en-IN")}`;
      if (paidEl) paidEl.textContent = `₹${Number(d.amount_paid).toLocaleString("en-IN")}`;
      if (balEl) balEl.textContent = `₹${Number(d.balance_due).toLocaleString("en-IN")}`;

      if (d.status === "paid") {
        if (title) title.innerHTML = `<span class="text-success"><i class="bi bi-check-circle-fill me-2"></i>Rent Cleared!</span>`;
        if (sub) sub.textContent = `Your rent for ${d.billing_month} has been completely paid. Thank you!`;
        if (tabBadge) tabBadge.classList.add("d-none");
        if (actBox) {
          actBox.innerHTML = `
            <div class="d-inline-flex align-items-center gap-2 p-3 bg-success-subtle text-success rounded-3 border border-success-subtle">
              <i class="bi bi-patch-check-fill fs-3"></i>
              <div class="text-start">
                <div class="fw-bold fs-6">No Outstanding Dues</div>
                <div class="small">Next billing cycle begins next month</div>
              </div>
            </div>
          `;
        }
      } else {
        const isPartial = d.status === "partial";
        if (title) title.innerHTML = `<span class="text-danger"><i class="bi bi-exclamation-circle-fill me-2"></i>${isPartial ? 'Partial Balance Pending' : 'Rent Due Pending'}</span>`;
        if (sub) sub.textContent = `Please settle your remaining balance of ₹${Number(d.balance_due).toLocaleString("en-IN")} for ${d.billing_month}.`;
        if (tabBadge) {
          tabBadge.classList.remove("d-none");
          tabBadge.textContent = `₹${Number(d.balance_due).toLocaleString("en-IN")}`;
        }
        if (actBox) {
          actBox.innerHTML = `
            <button
              type="button"
              class="btn btn-warning btn-lg rounded-pill px-4 fw-bold shadow-sm d-inline-flex align-items-center gap-2"
              onclick="TenantPortal.openUpiModal()"
            >
              <i class="bi bi-qr-code-scan"></i>
              <span>Pay ₹${Number(d.balance_due).toLocaleString("en-IN")} via UPI</span>
            </button>
            <div class="small text-muted mt-2">Zero fee instant UPI transfer</div>
          `;
        }
      }
    } catch (err) {
      console.error("Failed to load dues:", err);
    }
  },

  openUpiModal() {
    if (!this.dues) return;
    const d = this.dues;

    const amtEl = document.getElementById("tenantUpiAmount");
    const imgEl = document.getElementById("tenantUpiQrImage");
    const idEl = document.getElementById("tenantUpiIdDisplay");
    const intentEl = document.getElementById("tenantUpiIntentLink");

    const amount = d.balance_due > 0 ? d.balance_due : d.monthly_rent;

    if (amtEl) amtEl.textContent = `₹${Number(amount).toLocaleString("en-IN")}`;
    if (idEl) idEl.textContent = `UPI ID: ${d.upi_id}`;
    if (imgEl && d.upi_qr_data_url) imgEl.src = d.upi_qr_data_url;

    if (intentEl) {
      const upiUri = `upi://pay?pa=${d.upi_id}&pn=${encodeURIComponent(d.upi_name)}&am=${amount}&cu=INR&tn=${encodeURIComponent(`Rent ${d.billing_month} - ${this.tenant ? this.tenant.name : ''}`)}`;
      intentEl.href = upiUri;
    }

    if (this.modals.upi) {
      this.modals.upi.show();
    }
  },

  async loadPayments() {
    const tableBody = document.getElementById("tenantPaymentsTableBody");
    try {
      const payments = await this.apiRequest("/tenant/payments");
      this.payments = Array.isArray(payments) ? payments : [];

      if (!tableBody) return;

      if (this.payments.length === 0) {
        tableBody.innerHTML = `
          <tr>
            <td colspan="6" class="text-center py-4 text-muted">
              <i class="bi bi-clock-history fs-3 d-block mb-1 text-secondary"></i>
              No payments recorded yet for your account.
            </td>
          </tr>
        `;
        return;
      }

      tableBody.innerHTML = this.payments
        .map(
          (p) => `
        <tr>
          <td class="ps-4 fw-semibold text-primary">#${this.escapeHtml(p.receipt_number)}</td>
          <td>${this.formatDate(p.payment_date)}</td>
          <td class="fw-bold text-success">₹${Number(p.amount_paid).toLocaleString("en-IN")}</td>
          <td><span class="badge bg-light text-dark border">${this.escapeHtml(p.payment_mode)}</span></td>
          <td><span class="badge bg-success-subtle text-success">${this.escapeHtml(p.payment_status || "paid")}</span></td>
          <td class="text-end pe-4">
            <button
              type="button"
              class="btn btn-sm btn-outline-primary rounded-pill px-3"
              onclick="TenantPortal.openReceiptModal(${p.id})"
            >
              <i class="bi bi-printer me-1"></i> Receipt
            </button>
          </td>
        </tr>
      `
        )
        .join("");
    } catch (err) {
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="6" class="text-center text-danger py-4">${this.escapeHtml(err.message)}</td></tr>`;
      }
    }
  },

  async openReceiptModal(paymentId) {
    const content = document.getElementById("tenantReceiptContent");
    if (content) {
      content.innerHTML = `<div class="text-center py-5 text-muted"><span class="spinner-border spinner-border-sm me-2"></span>Loading receipt...</div>`;
    }

    if (this.modals.receipt) this.modals.receipt.show();

    try {
      const data = await this.apiRequest(`/tenant/payments/${paymentId}/receipt`);
      if (content) {
        content.innerHTML = `
          <div class="printable-receipt-box p-4 border rounded-3 bg-white">
            <div class="d-flex justify-content-between align-items-center border-bottom pb-3 mb-3">
              <div>
                <h4 class="fw-bold text-dark mb-0">${this.escapeHtml(data.property.name)}</h4>
                <div class="text-muted small">${this.escapeHtml(data.property.address || '')}, ${this.escapeHtml(data.property.city || '')}</div>
                <div class="text-muted small">Ph: ${this.escapeHtml(data.property.contact_number || '-')}</div>
              </div>
              <div class="text-end">
                <span class="badge bg-success px-3 py-2 fs-6">OFFICIAL RENT RECEIPT</span>
                <div class="fw-bold text-dark mt-2">#${this.escapeHtml(data.receipt_number)}</div>
                <div class="text-muted small">Date: ${this.formatDate(data.payment_date)}</div>
              </div>
            </div>

            <div class="row g-3 mb-4">
              <div class="col-6">
                <div class="p-3 bg-light rounded-3">
                  <div class="text-muted small">Resident Name:</div>
                  <div class="fw-bold text-dark fs-6">${this.escapeHtml(data.customer.name)}</div>
                  <div class="small text-muted">Room: ${this.escapeHtml(data.customer.room_no)} • Bed: ${this.escapeHtml(data.customer.bed_no || '-')}</div>
                  <div class="small text-muted">Phone: ${this.escapeHtml(data.customer.phone)}</div>
                </div>
              </div>
              <div class="col-6">
                <div class="p-3 bg-light rounded-3 text-end">
                  <div class="text-muted small">Billing Month:</div>
                  <div class="fw-bold text-dark fs-6">${this.escapeHtml(data.billing_month)}</div>
                  <div class="small text-muted">Payment Mode: <strong class="text-dark">${this.escapeHtml(data.payment_mode)}</strong></div>
                  <div class="small text-muted">Reference: ${this.escapeHtml(data.transaction_reference || 'N/A')}</div>
                </div>
              </div>
            </div>

            <table class="table table-bordered mb-4">
              <thead class="table-light">
                <tr>
                  <th>Description</th>
                  <th class="text-end" style="width: 30%;">Amount (INR)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Monthly Accommodation Fee & Services (${this.escapeHtml(data.billing_month)})</td>
                  <td class="text-end fw-bold">₹${Number(data.amount_paid).toLocaleString("en-IN")}</td>
                </tr>
                <tr class="table-light">
                  <td class="fw-bold text-end">Total Amount Paid:</td>
                  <td class="text-end fw-bold text-success fs-5">₹${Number(data.amount_paid).toLocaleString("en-IN")}</td>
                </tr>
              </tbody>
            </table>

            <div class="text-center text-muted small mt-4 pt-3 border-top">
              This is a system generated electronic receipt from PG Management System. No physical signature required.
            </div>
          </div>
        `;
      }
    } catch (err) {
      if (content) {
        content.innerHTML = `<div class="alert alert-danger">${this.escapeHtml(err.message)}</div>`;
      }
    }
  },

  async loadNotices() {
    const list = document.getElementById("tenantNoticesList");
    const badge = document.getElementById("tenantNoticesCountBadge");

    try {
      const notices = await this.apiRequest("/tenant/notices");
      this.notices = Array.isArray(notices) ? notices : [];

      if (badge) badge.textContent = this.notices.length;
      if (!list) return;

      if (this.notices.length === 0) {
        list.innerHTML = `
          <div class="col-12 text-center py-5">
            <i class="bi bi-megaphone fs-1 text-muted d-block mb-2"></i>
            <h6 class="fw-bold text-dark">No Announcements</h6>
            <p class="text-muted small">No new circulars have been published yet.</p>
          </div>
        `;
        return;
      }

      list.innerHTML = this.notices
        .map((n) => {
          const isPinned = n.is_pinned;
          const isUrgent = (n.priority || "").toLowerCase() === "urgent";
          return `
            <div class="col-md-6">
              <div class="card border rounded-4 h-100 p-4 ${isPinned ? 'pinned shadow-sm' : ''}" style="${isUrgent ? 'border-left: 4px solid #ef4444;' : isPinned ? 'border-left: 4px solid #f59e0b;' : ''}">
                <div class="d-flex align-items-center justify-content-between mb-2">
                  <span class="badge ${isUrgent ? 'bg-danger' : 'bg-primary-subtle text-primary border'} rounded-pill">
                    ${this.escapeHtml(n.category || 'General')}
                  </span>
                  ${isPinned ? '<span class="badge bg-warning text-dark rounded-pill"><i class="bi bi-pin-angle-fill me-1"></i>Pinned</span>' : ''}
                </div>
                <h6 class="fw-bold text-dark mb-2">${this.escapeHtml(n.title)}</h6>
                <p class="text-secondary small mb-3 flex-grow-1" style="white-space: pre-line; line-height: 1.5;">${this.escapeHtml(n.message)}</p>
                <div class="text-muted small pt-2 border-top" style="font-size: 0.75rem;">
                  <i class="bi bi-calendar3 me-1"></i> Posted on ${this.formatDate(n.created_at)}
                </div>
              </div>
            </div>
          `;
        })
        .join("");
    } catch (err) {
      if (list) {
        list.innerHTML = `<div class="col-12 text-danger text-center py-4">${this.escapeHtml(err.message)}</div>`;
      }
    }
  },

  async loadComplaints() {
    const list = document.getElementById("tenantComplaintsList");
    const badge = document.getElementById("tenantComplaintsCountBadge");

    try {
      const complaints = await this.apiRequest("/tenant/complaints");
      this.complaints = Array.isArray(complaints) ? complaints : [];

      if (badge) badge.textContent = this.complaints.length;
      if (!list) return;

      if (this.complaints.length === 0) {
        list.innerHTML = `
          <div class="col-12 text-center py-5">
            <i class="bi bi-tools fs-1 text-muted d-block mb-2"></i>
            <h6 class="fw-bold text-dark">No Active Complaints</h6>
            <p class="text-muted small">Everything looking good! Have an issue? Click 'Lodge New Request' above.</p>
          </div>
        `;
        return;
      }

      list.innerHTML = this.complaints
        .map((c) => {
          let statusBadge = `<span class="badge bg-warning text-dark">Open</span>`;
          if (c.status === "In Progress") {
            statusBadge = `<span class="badge bg-info text-dark">In Progress</span>`;
          } else if (c.status === "Resolved") {
            statusBadge = `<span class="badge bg-success">Resolved</span>`;
          }

          return `
            <div class="col-md-6">
              <div class="card border rounded-4 h-100 p-4">
                <div class="d-flex align-items-center justify-content-between mb-2">
                  <span class="badge bg-light text-dark border">${this.escapeHtml(c.category)}</span>
                  ${statusBadge}
                </div>
                <h6 class="fw-bold text-dark mb-1">${this.escapeHtml(c.title)}</h6>
                <p class="text-muted small mb-3">${this.escapeHtml(c.description || 'No additional details provided.')}</p>

                ${c.resolution_notes ? `
                  <div class="p-3 bg-success-subtle rounded-3 small text-success-emphasis border border-success-subtle mb-3">
                    <strong><i class="bi bi-check2-circle me-1"></i>Resolution Notes:</strong><br />
                    ${this.escapeHtml(c.resolution_notes)}
                  </div>
                ` : ''}

                <div class="text-muted small pt-2 border-top d-flex justify-content-between" style="font-size: 0.75rem;">
                  <span>Priority: <strong>${this.escapeHtml(c.priority)}</strong></span>
                  <span>Logged: ${this.formatDate(c.created_at)}</span>
                </div>
              </div>
            </div>
          `;
        })
        .join("");
    } catch (err) {
      if (list) {
        list.innerHTML = `<div class="col-12 text-danger text-center py-4">${this.escapeHtml(err.message)}</div>`;
      }
    }
  },

  async handleLodgeComplaint(e) {
    e.preventDefault();
    const alertBox = document.getElementById("tenantLodgeAlert");
    const spinner = document.getElementById("tenantLodgeSpinner");
    const submitBtn = document.getElementById("tenantLodgeSubmitBtn");

    const category = document.getElementById("tenantComplaintCategory").value;
    const priority = document.getElementById("tenantComplaintPriority").value;
    const title = document.getElementById("tenantComplaintTitle").value.trim();
    const description = document.getElementById("tenantComplaintDesc").value.trim();

    if (alertBox) alertBox.classList.add("d-none");
    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;

    try {
      await this.apiRequest("/tenant/complaints", {
        method: "POST",
        body: JSON.stringify({ category, priority, title, description }),
      });

      this.showToast("Maintenance request submitted successfully!", "success");
      if (this.modals.lodge) this.modals.lodge.hide();
      document.getElementById("tenantLodgeComplaintForm").reset();
      this.loadComplaints();
    } catch (err) {
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to submit request.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async handleChangePin(e) {
    e.preventDefault();
    const alertBox = document.getElementById("tenantChangePinAlert");
    const submitBtn = document.getElementById("tenantChangePinSubmitBtn");

    const oldPin = document.getElementById("tenantOldPin").value.trim();
    const newPin = document.getElementById("tenantNewPin").value.trim();

    if (alertBox) alertBox.classList.add("d-none");
    if (submitBtn) submitBtn.disabled = true;

    try {
      await this.apiRequest("/tenant/change-pin", {
        method: "PUT",
        body: JSON.stringify({ old_pin: oldPin, new_pin: newPin }),
      });

      this.showToast("PIN changed successfully!", "success");
      if (this.modals.pin) this.modals.pin.hide();
      document.getElementById("tenantChangePinForm").reset();
    } catch (err) {
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to update PIN.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  formatDate(dateStr) {
    if (!dateStr) return "-";
    try {
      const d = new Date(dateStr);
      return d.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      });
    } catch {
      return dateStr;
    }
  },

  showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;

    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center text-bg-${type} border-0 shadow-lg mb-2`;
    toastEl.setAttribute("role", "alert");
    toastEl.setAttribute("aria-live", "assertive");
    toastEl.setAttribute("aria-atomic", "true");

    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body small fw-medium">${this.escapeHtml(message)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
      </div>
    `;

    container.appendChild(toastEl);
    if (window.bootstrap) {
      const toast = new bootstrap.Toast(toastEl, { delay: 3500 });
      toast.show();
      toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    }
  },

  escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  },
};

// Auto-initialize when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
  TenantPortal.init();
});
