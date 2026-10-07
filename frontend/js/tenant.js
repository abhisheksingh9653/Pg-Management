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
    const noticeModalEl = document.getElementById("tenantNoticeToVacateModal");
    const certModalEl = document.getElementById("tenantCertModal");
    const mealLeaveModalEl = document.getElementById("tenantMealLeaveModal");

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
    if (noticeModalEl && window.bootstrap) {
      this.modals.notice = new bootstrap.Modal(noticeModalEl);
    }
    if (certModalEl && window.bootstrap) {
      this.modals.cert = new bootstrap.Modal(certModalEl);
    }
    if (mealLeaveModalEl && window.bootstrap) {
      this.modals.mealLeave = new bootstrap.Modal(mealLeaveModalEl);
    }
    const visitorModalEl = document.getElementById("tenantVisitorRequestModal");
    if (visitorModalEl && window.bootstrap) {
      this.modals.visitor = new bootstrap.Modal(visitorModalEl);
    }
    const reportAssetModalEl = document.getElementById("reportAssetDefectModal");
    if (reportAssetModalEl && window.bootstrap) {
      this.modals.reportAsset = new bootstrap.Modal(reportAssetModalEl);
    }
    const policeModalEl = document.getElementById("tenantPoliceFormModal");
    if (policeModalEl && window.bootstrap) {
      this.modals.policeForm = new bootstrap.Modal(policeModalEl);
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

    // Notice to Vacate Form Submit
    const noticeForm = document.getElementById("tenantNoticeForm");
    if (noticeForm) {
      noticeForm.addEventListener("submit", (e) => this.handleSubmitNotice(e));
    }

    // Meal Leave Application Form Submit
    const mealLeaveForm = document.getElementById("tenantMealLeaveForm");
    if (mealLeaveForm) {
      mealLeaveForm.addEventListener("submit", (e) => this.handleLeaveSubmit(e));
    }

    // Daily Mess tab activation refresh
    const messTabBtn = document.getElementById("nav-tenant-mess-tab");
    if (messTabBtn) {
      messTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadMessData();
      });
    }

    // Tenant Visitor Modal Trigger
    const openVisitorBtn = document.getElementById("btnOpenTenantVisitorModal");
    if (openVisitorBtn) {
      openVisitorBtn.addEventListener("click", () => this.openVisitorRequestModal());
    }

    // Tenant Visitor Request Form Submit
    const visitorForm = document.getElementById("tenantVisitorRequestForm");
    if (visitorForm) {
      visitorForm.addEventListener("submit", (e) => this.handleSubmitVisitorRequest(e));
    }

    // Visitor Tab Refresh
    const refreshVisitorsBtn = document.getElementById("btnRefreshTenantVisitors");
    if (refreshVisitorsBtn) {
      refreshVisitorsBtn.addEventListener("click", () => this.loadTenantVisitors());
    }

    // Visitors tab activation refresh
    const visitorsTabBtn = document.getElementById("nav-tenant-visitors-tab");
    if (visitorsTabBtn) {
      visitorsTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantVisitors();
      });
    }

    // Dynamic fee preview on visit type & date changes
    const visitTypeSelect = document.getElementById("tvVisitType");
    const expectedDateInput = document.getElementById("tvExpectedDate");
    const stayEndDateInput = document.getElementById("tvStayEndDate");

    const updateVisitorFeePreview = () => {
      this.updateVisitorFeeCalculation();
    };

    if (visitTypeSelect) visitTypeSelect.addEventListener("change", updateVisitorFeePreview);
    if (expectedDateInput) expectedDateInput.addEventListener("change", updateVisitorFeePreview);
    if (stayEndDateInput) stayEndDateInput.addEventListener("change", updateVisitorFeePreview);

    // Electricity & Utilities tab activation refresh
    const utilityTabBtn = document.getElementById("nav-tenant-utility-tab");
    if (utilityTabBtn) {
      utilityTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantUtilities();
      });
    }

    // Room Cleaning / Housekeeping Form Submit
    const bookCleaningForm = document.getElementById("tenantBookCleaningForm");
    if (bookCleaningForm) {
      bookCleaningForm.addEventListener("submit", (e) => this.handleBookCleaning(e));
      const tcDateInput = document.getElementById("tcDate");
      if (tcDateInput) {
        tcDateInput.min = new Date().toISOString().split("T")[0];
        tcDateInput.value = new Date().toISOString().split("T")[0];
      }
    }

    // Cleaning Tab Activation Refresh
    const cleaningTabBtn = document.getElementById("nav-tenant-cleaning-tab");
    if (cleaningTabBtn) {
      cleaningTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantHousekeeping();
      });
    }

    // Rate Cleaning Form Submit
    const rateCleaningForm = document.getElementById("rateCleaningForm");
    if (rateCleaningForm) {
      rateCleaningForm.addEventListener("submit", (e) => this.handleRateCleaning(e));
    }

    // Room Appliances & Assets tab activation refresh
    const assetsTabBtn = document.getElementById("nav-tenant-assets-tab");
    if (assetsTabBtn) {
      assetsTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantAssets();
      });
    }

    // Parcels & Courier tab activation refresh
    const parcelsTabBtn = document.getElementById("nav-tenant-parcels-tab");
    if (parcelsTabBtn) {
      parcelsTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantParcels();
      });
    }

    // Report Asset Defect Form Submit
    const reportAssetForm = document.getElementById("tenantReportAssetDefectForm");
    if (reportAssetForm) {
      reportAssetForm.addEventListener("submit", (e) => this.handleReportAssetDefect(e));
    }

    // Police Verification & Onboarding Tab Refresh
    const onboardTabBtn = document.getElementById("nav-tenant-onboarding-tab");
    if (onboardTabBtn) {
      onboardTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantOnboarding();
      });
    }

    // Gate Pass & Night-Out Tab Refresh
    const gatePassTabBtn = document.getElementById("nav-tenant-gatepass-tab");
    if (gatePassTabBtn) {
      gatePassTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadGatePasses();
      });
    }

    // Rental Agreements & Document Vault tab activation refresh
    const agreementsTabBtn = document.getElementById("nav-tenant-agreements-tab");
    if (agreementsTabBtn) {
      agreementsTabBtn.addEventListener("shown.bs.tab", () => {
        this.loadTenantAgreements();
      });
    }

    // Tenant Sign Agreement Form Submit
    const tenantSignForm = document.getElementById("tenantSignAgreementForm");
    if (tenantSignForm) {
      tenantSignForm.addEventListener("submit", (e) => this.handleTenantSign(e));
    }

    // Tenant Upload KYC Document Form Submit
    const tenantUploadDocForm = document.getElementById("tenantUploadDocForm");
    if (tenantUploadDocForm) {
      tenantUploadDocForm.addEventListener("submit", (e) => this.handleTenantUploadDoc(e));
    }

    // Submit Tenant Gate Pass Request
    const gatePassForm = document.getElementById("tenantGatePassForm");
    if (gatePassForm) {
      gatePassForm.addEventListener("submit", (e) => this.handleApplyGatePass(e));
      const now = new Date();
      const tonight = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 20, 0, 0);
      const tomorrow = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 8, 0, 0);
      const depInput = document.getElementById("tenant-gp-dep");
      const retInput = document.getElementById("tenant-gp-ret");
      if (depInput && !depInput.value) depInput.value = this.toLocalISO(tonight);
      if (retInput && !retInput.value) retInput.value = this.toLocalISO(tomorrow);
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
      this.loadSettlement(),
      this.loadMessData(),
      this.loadTenantVisitors(),
      this.loadTenantUtilities(),
      this.loadTenantHousekeeping(),
      this.loadTenantParcels(),
      this.loadTenantOnboarding(),
      this.loadGatePasses(),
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

  onNoticeReasonChange(val) {
    const customReason = document.getElementById("tenantNoticeReason");
    if (!customReason) return;
    if (val === "Other") {
      customReason.classList.remove("d-none");
      customReason.focus();
    } else {
      customReason.classList.add("d-none");
    }
  },

  openNoticeModal() {
    const vacateInput = document.getElementById("tenantNoticeVacateDate");
    const alertBox = document.getElementById("tenantNoticeAlert");
    const submitBtn = document.getElementById("tenantNoticeSubmitBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (submitBtn) submitBtn.disabled = false;

    // Default vacate date: 30 days from today
    const now = new Date();
    const plus30 = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);
    const dateStr = plus30.toISOString().split("T")[0];
    const todayStr = now.toISOString().split("T")[0];

    if (vacateInput) {
      vacateInput.min = todayStr;
      vacateInput.value = dateStr;
    }

    if (this.modals.notice) {
      this.modals.notice.show();
    }
  },

  async handleSubmitNotice(e) {
    e.preventDefault();
    const alertBox = document.getElementById("tenantNoticeAlert");
    const spinner = document.getElementById("tenantNoticeSpinner");
    const submitBtn = document.getElementById("tenantNoticeSubmitBtn");

    const vacateDate = document.getElementById("tenantNoticeVacateDate").value;
    const upiOrBank = document.getElementById("tenantNoticeUpiOrBank").value.trim();
    const forwardingAddr = document.getElementById("tenantNoticeForwardingAddress").value.trim();
    const reasonSelect = document.getElementById("tenantNoticeReasonSelect").value;
    const reasonCustom = document.getElementById("tenantNoticeReason").value.trim();
    const finalReason = reasonSelect === "Other" && reasonCustom ? reasonCustom : reasonSelect;

    if (!vacateDate) {
      if (alertBox) {
        alertBox.textContent = "Please select your planned departure date.";
        alertBox.classList.remove("d-none");
      }
      return;
    }

    if (alertBox) alertBox.classList.add("d-none");
    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;

    try {
      const payload = {
        planned_vacate_date: vacateDate,
        refund_upi_or_bank: upiOrBank || null,
        forwarding_address: forwardingAddr || null,
        reason: finalReason || null,
      };

      const res = await this.apiRequest("/tenant/notice-to-vacate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast(res.message || "Notice to vacate submitted successfully!", "success");
      if (this.modals.notice) this.modals.notice.hide();
      document.getElementById("tenantNoticeForm").reset();
      await this.loadSettlement();
    } catch (err) {
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to submit notice to vacate.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async loadSettlement() {
    try {
      const data = await this.apiRequest("/tenant/settlement");
      const depositHeld = data.security_deposit_held !== undefined ? data.security_deposit_held : 0;

      const depositHeldEl = document.getElementById("tenantClearanceDepositHeld");
      if (depositHeldEl) {
        depositHeldEl.textContent = `₹${Number(depositHeld).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      }

      const activeCard = document.getElementById("tenantSettlementActiveCard");
      const emptyCard = document.getElementById("tenantSettlementEmptyNotice");
      const badge = document.getElementById("tenantClearanceStatusBadge");
      const noticeActionBtn = document.getElementById("tenantOpenNoticeBtn");

      if (data.has_settlement) {
        if (activeCard) activeCard.classList.remove("d-none");
        if (emptyCard) emptyCard.classList.add("d-none");
        if (noticeActionBtn) noticeActionBtn.classList.add("d-none");

        // Format status badge
        const sStatus = (data.status || "pending").toLowerCase();
        let badgeClass = "bg-warning text-dark";
        let badgeLabel = "Notice Under Review";

        if (sStatus === "under_inspection") {
          badgeClass = "bg-info text-dark";
          badgeLabel = "Room Inspection in Progress";
        } else if (sStatus === "approved") {
          badgeClass = "bg-primary text-white";
          badgeLabel = "Clearance Approved (Payout Pending)";
        } else if (sStatus === "refunded") {
          badgeClass = "bg-success text-white";
          badgeLabel = "Settled & Refunded";
        } else if (sStatus === "rejected") {
          badgeClass = "bg-danger text-white";
          badgeLabel = "Clearance On Hold";
        }

        if (badge) {
          badge.className = `badge ${badgeClass}`;
          badge.textContent = badgeLabel;
        }

        // Fill settlement details
        const refEl = document.getElementById("tenantSettlementRef");
        const vacateEl = document.getElementById("tenantSettlementVacateDate");
        const keysEl = document.getElementById("tenantSettlementKeys");
        const inspectEl = document.getElementById("tenantSettlementInspection");

        if (refEl) refEl.textContent = data.settlement_number || "-";
        if (vacateEl) vacateEl.textContent = this.formatDate(data.vacate_date);
        if (keysEl) {
          keysEl.textContent = data.keys_returned ? "Surrendered (Yes)" : "Pending Handover";
          keysEl.className = `badge ${data.keys_returned ? "bg-success-subtle text-success border border-success-subtle" : "bg-warning-subtle text-warning border border-warning-subtle"}`;
        }
        if (inspectEl) {
          inspectEl.textContent = data.room_inspection_passed ? "Passed / Clean" : "Pending Inspection";
          inspectEl.className = `badge ${data.room_inspection_passed ? "bg-success-subtle text-success border border-success-subtle" : "bg-warning-subtle text-warning border border-warning-subtle"}`;
        }

        // Financial figures
        const dispDeposit = document.getElementById("tenantSettleDepositDisplay");
        const dispRent = document.getElementById("tenantSettleRentDeduction");
        const dispUtility = document.getElementById("tenantSettleUtilityDeduction");
        const dispDamage = document.getElementById("tenantSettleDamageDeduction");
        const dispCleaning = document.getElementById("tenantSettleCleaningDeduction");
        const dispTotalDed = document.getElementById("tenantSettleTotalDeductions");
        const dispNetRefund = document.getElementById("tenantSettleNetRefund");
        const dispPayoutInfo = document.getElementById("tenantSettlePayoutInfo");

        if (dispDeposit) dispDeposit.textContent = `₹${Number(data.security_deposit_held).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
        if (dispRent) dispRent.textContent = `-₹${Number(data.unpaid_rent_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
        if (dispUtility) dispUtility.textContent = `-₹${Number(data.utility_charges_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
        if (dispDamage) dispDamage.textContent = `-₹${Number(data.damage_repair_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
        if (dispCleaning) dispCleaning.textContent = `-₹${Number(data.cleaning_charges_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
        if (dispTotalDed) dispTotalDed.textContent = `-₹${Number(data.total_deductions).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
        if (dispNetRefund) dispNetRefund.textContent = `₹${Number(data.net_refund_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;

        if (dispPayoutInfo) {
          if (sStatus === "refunded") {
            dispPayoutInfo.innerHTML = `<span class="text-success"><i class="bi bi-check-all me-1"></i>Refunded via ${this.escapeHtml(data.refund_payment_mode || "UPI")} on ${this.formatDate(data.refund_paid_date)} (Ref: <code>${this.escapeHtml(data.refund_transaction_ref || "-")}</code>)</span>`;
          } else if (sStatus === "approved") {
            dispPayoutInfo.innerHTML = `<span class="text-primary"><i class="bi bi-clock-history me-1"></i>Approved by accounts. Refund disbursement in progress.</span>`;
          } else {
            dispPayoutInfo.textContent = "Inspection and dues settlement in progress by landlord.";
          }
        }
      } else {
        if (activeCard) activeCard.classList.add("d-none");
        if (emptyCard) emptyCard.classList.remove("d-none");
        if (noticeActionBtn) noticeActionBtn.classList.remove("d-none");
        if (badge) {
          badge.className = "badge bg-secondary";
          badge.textContent = "Active Tenancy";
        }
      }
    } catch (err) {
      console.error("Failed to load tenant settlement:", err);
    }
  },

  async openNoDuesModal() {
    const container = document.getElementById("tenantCertPaperContainer");
    if (container) {
      container.innerHTML = `
        <div class="text-center py-5 text-muted">
          <div class="spinner-border spinner-border-sm text-primary me-2"></div> Fetching official clearance certificate...
        </div>
      `;
    }

    if (this.modals.cert) {
      this.modals.cert.show();
    }

    try {
      const cert = await this.apiRequest("/tenant/settlement/certificate");
      if (!container) return;

      container.innerHTML = `
        <div class="certificate-paper border rounded-4 p-4 p-md-5 bg-white shadow-sm position-relative">
          <!-- Official Header -->
          <div class="d-flex justify-content-between align-items-start border-bottom pb-4 mb-4 flex-wrap gap-3">
            <div>
              <div class="d-flex align-items-center gap-2 mb-1">
                <i class="bi bi-building-check text-primary fs-3"></i>
                <h4 class="fw-bold text-dark mb-0">${this.escapeHtml(cert.property_name)}</h4>
              </div>
              <div class="text-muted small">${this.escapeHtml(cert.property_address || "")}</div>
              <div class="text-muted small">Landlord / Caretaker: ${this.escapeHtml(cert.landlord_name || "Management")} • Ph: ${this.escapeHtml(cert.property_contact || "-")}</div>
            </div>
            <div class="text-md-end">
              <span class="badge bg-success-subtle text-success border border-success-subtle px-3 py-2 fs-6">
                <i class="bi bi-shield-check me-1"></i> NO-DUES CLEARANCE CERTIFICATE
              </span>
              <div class="fw-bold font-monospace text-dark mt-2">Ref: ${this.escapeHtml(cert.settlement_number)}</div>
              <div class="text-muted small">Issue Date: ${this.formatDate(cert.issue_date)}</div>
            </div>
          </div>

          <div class="mb-4">
            <p class="text-muted small mb-0">
              This document officially certifies that the below-named resident has surrendered keys, passed property handover inspection, and fully settled all accommodation dues and security deposit adjustments.
            </p>
          </div>

          <!-- Resident & Room Profile Grid -->
          <div class="card border rounded-3 p-3 bg-light mb-4">
            <div class="row g-3">
              <div class="col-6 col-md-3">
                <div class="text-secondary small">Resident Name:</div>
                <div class="fw-bold text-dark">${this.escapeHtml(cert.resident_name)}</div>
              </div>
              <div class="col-6 col-md-3">
                <div class="text-secondary small">Mobile Number:</div>
                <div class="fw-semibold text-dark">${this.escapeHtml(cert.resident_phone)}</div>
              </div>
              <div class="col-6 col-md-3">
                <div class="text-secondary small">Room & Bed:</div>
                <div class="fw-semibold text-dark">Room ${this.escapeHtml(cert.room_no || "-")} (Bed ${this.escapeHtml(cert.bed_no || "-")})</div>
              </div>
              <div class="col-6 col-md-3">
                <div class="text-secondary small">Stay Duration:</div>
                <div class="fw-semibold text-dark small">${this.escapeHtml(cert.stay_duration)}</div>
              </div>
            </div>
          </div>

          <!-- Physical Inspection Statement -->
          <div class="mb-4">
            <h6 class="fw-bold small text-uppercase text-secondary mb-2">1. Room Inspection & Handover Audit</h6>
            <div class="p-3 border rounded-3 bg-white small d-flex align-items-center gap-2">
              <i class="bi bi-check-circle-fill text-success fs-5"></i>
              <span>${this.escapeHtml(cert.inspection_remarks || "Handover completed, room keys surrendered, and electrical appliances audited in good working order.")}</span>
            </div>
          </div>

          <!-- Itemized Financial Breakdown Table -->
          <div class="mb-4">
            <h6 class="fw-bold small text-uppercase text-secondary mb-2">2. Security Deposit Settlement Statement</h6>
            <table class="table table-bordered table-sm clearance-table mb-0">
              <thead class="table-light">
                <tr>
                  <th>Description</th>
                  <th class="text-end" style="width: 150px;">Credit (Held)</th>
                  <th class="text-end" style="width: 150px;">Debit (Deduction)</th>
                </tr>
              </thead>
              <tbody class="small">
                <tr>
                  <td class="fw-medium">Original Security Deposit in Escrow</td>
                  <td class="text-end text-success fw-bold">₹${Number(cert.security_deposit).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                  <td class="text-end text-muted">-</td>
                </tr>
                <tr>
                  <td>Outstanding Rent Dues Deduction</td>
                  <td class="text-end text-muted">-</td>
                  <td class="text-end text-danger">₹${Number(cert.unpaid_rent_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                </tr>
                <tr>
                  <td>Utility & Electricity Meter Share</td>
                  <td class="text-end text-muted">-</td>
                  <td class="text-end text-danger">₹${Number(cert.utility_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                </tr>
                <tr>
                  <td>Room Damage & Repair Charges</td>
                  <td class="text-end text-muted">-</td>
                  <td class="text-end text-danger">₹${Number(cert.damages_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                </tr>
                <tr>
                  <td>Deep Cleaning & Sanitization Fee</td>
                  <td class="text-end text-muted">-</td>
                  <td class="text-end text-danger">₹${Number(cert.cleaning_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                </tr>
                <tr>
                  <td>Other Adjustments</td>
                  <td class="text-end text-muted">-</td>
                  <td class="text-end text-danger">₹${Number(cert.other_deduction).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                </tr>
                <tr class="table-light fw-bold">
                  <td>TOTAL DEDUCTIONS</td>
                  <td class="text-end text-muted">-</td>
                  <td class="text-end text-danger">₹${Number(cert.total_deductions).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                </tr>
              </tbody>
            </table>

            <!-- Net Refund Highlight Box -->
            <div class="clearance-total-box mt-3 p-3 bg-light rounded-3 border d-flex justify-content-between align-items-center flex-wrap gap-2">
              <div>
                <div class="text-uppercase small text-secondary fw-bold">Net Deposit Refund Disbursed:</div>
                <div class="small text-muted">Mode: <span class="fw-semibold text-dark">${this.escapeHtml(cert.payout_mode || "UPI")}</span> | Ref / UTR: <span class="font-monospace text-dark">${this.escapeHtml(cert.transaction_ref || "-")}</span></div>
              </div>
              <div class="text-end">
                <div class="h3 fw-bold text-success mb-0">₹${Number(cert.net_refund_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
                <span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1">${this.escapeHtml(cert.refund_status)}</span>
              </div>
            </div>
          </div>

          <!-- Signatures & Verification Seal -->
          <div class="row pt-4 mt-4 border-top g-3 align-items-end">
            <div class="col-sm-6">
              <div class="small text-muted mb-1">Cryptographic Digital Verification Stamp:</div>
              <span class="verification-hash-stamp font-monospace px-2 py-1 bg-dark text-warning rounded small">${this.escapeHtml(cert.certificate_verification_hash)}</span>
            </div>
            <div class="col-sm-6 text-sm-end">
              <div class="small fw-bold text-dark">Authorized Management Signature</div>
              <div class="text-muted small">PG Operations & Accounts Department</div>
            </div>
          </div>
        </div>
      `;
    } catch (err) {
      if (container) {
        container.innerHTML = `<div class="alert alert-danger py-4 text-center">${this.escapeHtml(err.message)}</div>`;
      }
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

  // -------------------------------------------------------------
  // DAILY MESS & MEALS
  // -------------------------------------------------------------

  async loadMessData() {
    try {
      const [statusData, menuData] = await Promise.all([
        this.apiRequest("/tenant/mess/status"),
        this.apiRequest("/tenant/mess/menu"),
      ]);

      this.renderMessStatus(statusData);
      this.renderTenantWeeklyMenu(menuData);
    } catch (err) {
      console.error("[TenantPortal] Error loading mess data:", err);
    }
  },

  renderMessStatus(statusData) {
    if (!statusData) return;

    // 1. Day Badge
    const dayBadge = document.getElementById("tenantTodayDayBadge");
    if (dayBadge) {
      dayBadge.textContent = `${statusData.day_of_week}, ${this.formatDate(statusData.date)}`;
    }

    // 2. Active Leave Banner
    const banner = document.getElementById("tenantActiveLeaveBanner");
    const leaveDates = document.getElementById("tenantActiveLeaveDates");
    if (banner) {
      if (statusData.active_leave) {
        const al = statusData.active_leave;
        banner.classList.remove("d-none");
        if (leaveDates) {
          leaveDates.innerHTML = `You are on approved meal leave from <strong>${this.formatDate(al.start_date)}</strong> to <strong>${this.formatDate(al.end_date)}</strong> (${al.total_days} days). Auto-rebate of <strong>₹${al.total_rebate_amount}</strong> will be credited on your billing ledger.`;
        }
      } else {
        banner.classList.add("d-none");
      }
    }

    // 3. Today's Meals Cards
    const mealsContainer = document.getElementById("tenantTodayMealsList");
    if (mealsContainer) {
      const meals = statusData.meals_today || [];
      if (meals.length === 0) {
        mealsContainer.innerHTML = `
          <div class="col-12 text-center py-4 text-muted">
            <i class="bi bi-journal-x fs-2 opacity-50 d-block mb-2"></i>
            No meal schedule configured for today (${statusData.day_of_week}).
          </div>
        `;
      } else {
        mealsContainer.innerHTML = meals.map((m) => {
          const attendanceStatus = statusData.attendance[m.meal_type] || "Attended";
          const isSkipped = attendanceStatus === "Skipped";
          const isOnLeave = statusData.active_leave !== null;

          const dietaryBadge = m.dietary_type === "Non-Veg"
            ? `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-circle-fill fs-8 me-1 text-danger"></i>Non-Veg</span>`
            : m.dietary_type === "Egg"
            ? `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-egg-fill me-1"></i>Egg</span>`
            : `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-record-circle me-1"></i>Pure Veg</span>`;

          const specialBadge = m.is_special
            ? `<span class="badge bg-primary rounded-pill ms-1"><i class="bi bi-stars me-1"></i>Special Feast</span>`
            : "";

          let statusDisplay = "";
          let actionBtn = "";

          if (isOnLeave) {
            statusDisplay = `<span class="badge bg-info-subtle text-info border border-info-subtle"><i class="bi bi-airplane-fill me-1"></i>On Leave</span>`;
            actionBtn = `<span class="text-muted small">Paused during leave</span>`;
          } else if (isSkipped) {
            statusDisplay = `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-x-circle me-1"></i>Skipping</span>`;
            actionBtn = `
              <button
                type="button"
                class="btn btn-sm btn-outline-success rounded-pill px-3 py-1"
                onclick="TenantPortal.toggleMealOptOut('${m.meal_type}', 'Attended')"
              >
                <i class="bi bi-check-lg me-1"></i>I will Attend
              </button>
            `;
          } else {
            statusDisplay = `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-check-circle me-1"></i>Dining</span>`;
            actionBtn = `
              <button
                type="button"
                class="btn btn-sm btn-outline-warning text-dark rounded-pill px-3 py-1"
                onclick="TenantPortal.toggleMealOptOut('${m.meal_type}', 'Skipped')"
              >
                <i class="bi bi-x-circle me-1"></i>Skip This Meal
              </button>
            `;
          }

          return `
            <div class="col-md-6">
              <div class="card border rounded-4 p-3 h-100 ${isSkipped ? 'bg-light opacity-75' : 'bg-white shadow-sm'}">
                <div class="d-flex align-items-center justify-content-between mb-2">
                  <div class="d-flex align-items-center gap-2">
                    <span class="badge bg-dark fw-bold">${this.escapeHtml(m.meal_type)}</span>
                    ${specialBadge}
                  </div>
                  <div>${dietaryBadge}</div>
                </div>
                <h6 class="fw-bold text-dark mb-1">${this.escapeHtml(m.title)}</h6>
                <p class="text-muted small mb-3" style="min-height: 40px;">${this.escapeHtml(m.items_description || "Standard wholesome prep")}</p>
                <div class="d-flex align-items-center justify-content-between pt-2 border-top">
                  <div class="d-flex align-items-center gap-2">
                    <span class="small text-muted"><i class="bi bi-clock me-1"></i>${this.escapeHtml(m.timings || "Slot")}</span>
                    ${statusDisplay}
                  </div>
                  <div>${actionBtn}</div>
                </div>
              </div>
            </div>
          `;
        }).join("");
      }
    }

    // 4. Leave Requests Summary
    const leavesList = document.getElementById("tenantLeavesList");
    if (leavesList) {
      const leaves = statusData.pending_leaves || [];
      if (statusData.active_leave) {
        leaves.unshift(statusData.active_leave);
      }
      if (leaves.length === 0) {
        leavesList.innerHTML = `<span class="text-muted">No pending or active leaves.</span>`;
      } else {
        leavesList.innerHTML = leaves.map((l) => {
          const badge = l.status === "Approved"
            ? `<span class="badge bg-success-subtle text-success border border-success-subtle">Approved</span>`
            : l.status === "Pending"
            ? `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle">Pending</span>`
            : `<span class="badge bg-secondary-subtle text-secondary border">${this.escapeHtml(l.status)}</span>`;

          const rebate = l.rebate_eligible
            ? `<span class="text-success fw-bold">₹${l.total_rebate_amount} rebate</span>`
            : `<span class="text-muted">No rebate</span>`;

          return `
            <div class="d-flex align-items-center justify-content-between py-2 border-bottom">
              <div>
                <div class="fw-semibold text-dark">${this.formatDate(l.start_date)} &ndash; ${this.formatDate(l.end_date)}</div>
                <div class="text-muted" style="font-size: 0.72rem;">${l.total_days} days &bull; ${rebate}</div>
              </div>
              <div>${badge}</div>
            </div>
          `;
        }).join("");
      }
    }
  },

  async toggleMealOptOut(mealType, newStatus) {
    const today = new Date().toISOString().split("T")[0];
    try {
      await this.apiRequest("/tenant/mess/opt-out", {
        method: "POST",
        body: JSON.stringify({
          meal_type: mealType,
          status: newStatus,
          date: today,
          notes: `Updated via resident portal`
        })
      });

      this.showToast(`Updated ${mealType}: ${newStatus === 'Skipped' ? 'Marked as skipped' : 'You are marked dining'}!`, "success");
      this.loadMessData();
    } catch (err) {
      console.error("[TenantPortal] Opt-out failed:", err);
      this.showToast("Failed to update meal status: " + err.message, "danger");
    }
  },

  openLeaveModal() {
    const form = document.getElementById("tenantMealLeaveForm");
    if (form) form.reset();

    const alertBox = document.getElementById("tenantMealLeaveAlert");
    if (alertBox) alertBox.classList.add("d-none");

    const tomorrow = new Date(Date.now() + 86400000).toISOString().split("T")[0];
    const end = new Date(Date.now() + 4 * 86400000).toISOString().split("T")[0];

    const startInput = document.getElementById("tenantLeaveStart");
    const endInput = document.getElementById("tenantLeaveEnd");
    if (startInput) startInput.value = tomorrow;
    if (endInput) endInput.value = end;

    this.calculateRebateEstimate();

    if (this.modals.mealLeave) {
      this.modals.mealLeave.show();
    }
  },

  calculateRebateEstimate() {
    const startStr = document.getElementById("tenantLeaveStart")?.value;
    const endStr = document.getElementById("tenantLeaveEnd")?.value;
    const daysDisplay = document.getElementById("tenantRebateDaysDisplay");
    const amountDisplay = document.getElementById("tenantRebateAmountDisplay");
    const noteDisplay = document.getElementById("tenantRebateNoteDisplay");

    if (!startStr || !endStr) return;

    const start = new Date(startStr);
    const end = new Date(endStr);
    const diffTime = end.getTime() - start.getTime();
    const days = Math.round(diffTime / (1000 * 3600 * 24)) + 1;

    if (days <= 0 || isNaN(days)) {
      if (daysDisplay) daysDisplay.textContent = "Invalid Dates";
      if (amountDisplay) amountDisplay.textContent = "₹0";
      return;
    }

    if (daysDisplay) daysDisplay.textContent = `${days} Days`;

    if (days >= 3) {
      const rebate = days * 100;
      if (amountDisplay) amountDisplay.textContent = `₹${rebate.toLocaleString("en-IN")}`;
      if (noteDisplay) noteDisplay.textContent = `Eligible for mess rebate (${days} days @ ₹100/day)!`;
    } else {
      if (amountDisplay) amountDisplay.textContent = `₹0`;
      if (noteDisplay) noteDisplay.textContent = `Leaves under 3 days do not qualify for mess rebate.`;
    }
  },

  async handleLeaveSubmit(e) {
    e.preventDefault();
    const start = document.getElementById("tenantLeaveStart").value;
    const end = document.getElementById("tenantLeaveEnd").value;
    const meals = document.getElementById("tenantLeaveMeals").value;
    const reason = document.getElementById("tenantLeaveReason").value.trim();
    const alertBox = document.getElementById("tenantMealLeaveAlert");
    const submitBtn = document.getElementById("tenantMealLeaveSubmitBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (submitBtn) submitBtn.disabled = true;

    try {
      await this.apiRequest("/tenant/mess/leave", {
        method: "POST",
        body: JSON.stringify({
          start_date: start,
          end_date: end,
          meals_affected: meals,
          reason: reason || null
        })
      });

      this.showToast("Meal leave request submitted successfully!", "success");
      if (this.modals.mealLeave) this.modals.mealLeave.hide();
      this.loadMessData();
    } catch (err) {
      console.error("[TenantPortal] Leave submission failed:", err);
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to submit leave application.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  renderTenantWeeklyMenu(menuData) {
    const container = document.getElementById("tenantWeeklyMenuContainer");
    if (!container) return;

    const days = menuData?.days || [];
    if (days.length === 0) {
      container.innerHTML = `<div class="col-12 text-center text-muted py-4">No weekly menu published yet.</div>`;
      return;
    }

    container.innerHTML = days.map((d) => {
      const mealsList = (d.meals || []).map((m) => {
        const dietaryBadge = m.dietary_type === "Non-Veg"
          ? `<span class="badge bg-danger-subtle text-danger" style="font-size: 0.7rem;">Non-Veg</span>`
          : m.dietary_type === "Egg"
          ? `<span class="badge bg-warning-subtle text-warning-emphasis" style="font-size: 0.7rem;">Egg</span>`
          : `<span class="badge bg-success-subtle text-success" style="font-size: 0.7rem;">Veg</span>`;

        return `
          <div class="mb-2 pb-2 border-bottom">
            <div class="d-flex align-items-center justify-content-between mb-1">
              <span class="badge bg-light text-dark border fw-bold" style="font-size: 0.72rem;">${this.escapeHtml(m.meal_type)}</span>
              ${dietaryBadge}
            </div>
            <div class="fw-semibold text-dark small">${this.escapeHtml(m.title)}</div>
            <div class="text-muted" style="font-size: 0.72rem;">${this.escapeHtml(m.items_description || "")}</div>
          </div>
        `;
      }).join("") || `<span class="text-muted small">No meals planned</span>`;

      return `
        <div class="col-md-6 col-xl-3">
          <div class="card border rounded-3 p-3 h-100 bg-light">
            <h6 class="fw-bold text-dark border-bottom pb-2 mb-2"><i class="bi bi-calendar-day me-1 text-primary"></i>${this.escapeHtml(d.day)}</h6>
            ${mealsList}
          </div>
        </div>
      `;
    }).join("");
  },

  /* ============================================================ */
  /* VISITOR PASS & GUEST STAY METHODS                            */
  /* ============================================================ */

  openVisitorRequestModal() {
    const form = document.getElementById("tenantVisitorRequestForm");
    if (form) form.reset();

    const todayStr = new Date().toISOString().split("T")[0];
    const expDateInput = document.getElementById("tvExpectedDate");
    const endDateInput = document.getElementById("tvStayEndDate");
    if (expDateInput) expDateInput.value = todayStr;
    if (endDateInput) {
      const tomorrow = new Date();
      tomorrow.setDate(tomorrow.getDate() + 1);
      endDateInput.value = tomorrow.toISOString().split("T")[0];
    }

    this.updateVisitorFeeCalculation();
    if (this.modals.visitor) {
      this.modals.visitor.show();
    }
  },

  updateVisitorFeeCalculation() {
    const visitTypeSelect = document.getElementById("tvVisitType");
    const expectedDateInput = document.getElementById("tvExpectedDate");
    const stayEndDateInput = document.getElementById("tvStayEndDate");
    const endDateGroup = document.getElementById("tvEndDateGroup");
    const feePreviewBox = document.getElementById("tvFeePreviewBox");
    const nightsCountEl = document.getElementById("tvNightsCount");
    const chargeAmountEl = document.getElementById("tvChargeAmount");

    const isOvernight = visitTypeSelect && visitTypeSelect.value === "Overnight Guest Stay";
    if (isOvernight) {
      if (endDateGroup) endDateGroup.style.display = "block";
      if (feePreviewBox) feePreviewBox.style.display = "block";

      const start = expectedDateInput?.value;
      const end = stayEndDateInput?.value;
      let nights = 1;
      if (start && end) {
        const d1 = new Date(start);
        const d2 = new Date(end);
        const diffDays = Math.round((d2 - d1) / (1000 * 60 * 60 * 24));
        nights = diffDays > 0 ? diffDays : 1;
      }
      if (nightsCountEl) nightsCountEl.textContent = `${nights} Night(s)`;
      if (chargeAmountEl) chargeAmountEl.textContent = `₹${nights * 500}`;
    } else {
      if (endDateGroup) endDateGroup.style.display = "none";
      if (feePreviewBox) feePreviewBox.style.display = "none";
    }
  },

  async handleSubmitVisitorRequest(e) {
    e.preventDefault();
    const guestName = document.getElementById("tvGuestName")?.value.trim();
    const guestPhone = document.getElementById("tvGuestPhone")?.value.trim();
    const relationship = document.getElementById("tvRelationship")?.value;
    const visitType = document.getElementById("tvVisitType")?.value;
    const expectedDate = document.getElementById("tvExpectedDate")?.value;
    const stayEndDate = document.getElementById("tvStayEndDate")?.value;
    const purpose = document.getElementById("tvPurpose")?.value.trim();
    const submitBtn = document.getElementById("btnSubmitTenantVisitor");

    if (!guestName || !guestPhone || !expectedDate) {
      this.showToast("Please fill in visitor name, phone, and date.", "warning");
      return;
    }

    try {
      if (submitBtn) submitBtn.disabled = true;

      const isOvernight = visitType === "Overnight Guest Stay";
      const startDateTime = `${expectedDate}T10:00:00`;
      const endDateTime = isOvernight && stayEndDate ? `${stayEndDate}T10:00:00` : `${expectedDate}T20:00:00`;

      await this.apiRequest("/tenant/visitors/request", {
        method: "POST",
        body: JSON.stringify({
          visitor_name: guestName,
          visitor_phone: guestPhone,
          relationship: relationship || "Friend",
          visit_type: isOvernight ? "Overnight Stay" : "Day Visit",
          id_proof_type: "Aadhaar",
          expected_arrival: startDateTime,
          expected_departure: endDateTime,
          purpose: purpose || null,
        }),
      });

      this.showToast("Visitor pass requested successfully!", "success");
      if (this.modals.visitor) this.modals.visitor.hide();
      await this.loadTenantVisitors();
    } catch (err) {
      console.error("[TenantPortal] Visitor request error:", err);
      this.showToast(err.message || "Failed to submit visitor request.", "danger");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async loadTenantVisitors() {
    const tableBody = document.getElementById("tenantVisitorsTableBody");
    const activePassCard = document.getElementById("tenantActivePassCard");

    try {
      const passes = await this.apiRequest("/tenant/visitors");
      this.renderVisitorsTable(passes);

      // Look for any active pass (Approved or Checked In)
      const activePass = passes.find((p) => p.status === "Approved" || p.status === "Checked In");
      if (activePass && activePassCard) {
        document.getElementById("tenantActivePassType").textContent = activePass.visit_type;
        document.getElementById("tenantActivePassCode").textContent = activePass.pass_code;
        document.getElementById("tenantActiveGuestName").textContent = `${activePass.visitor_name} (${activePass.relationship || "Guest"})`;
        const arrDate = (activePass.expected_arrival || "").split("T")[0];
        const depDate = (activePass.expected_departure || "").split("T")[0];
        document.getElementById("tenantActiveDates").textContent = `Valid: ${arrDate}${depDate !== arrDate ? " to " + depDate : ""}`;
        const statusEl = document.getElementById("tenantActiveStatus");
        if (statusEl) {
          statusEl.textContent = activePass.status === "Checked In" ? "INSIDE PG" : "APPROVED";
          statusEl.className = activePass.status === "Checked In" ? "badge bg-warning text-dark mt-2 px-3 py-1 rounded-pill" : "badge bg-success mt-2 px-3 py-1 rounded-pill";
        }
        activePassCard.style.display = "block";
      } else if (activePassCard) {
        activePassCard.style.display = "none";
      }
    } catch (err) {
      console.error("[TenantPortal] Load visitors failed:", err);
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger"><i class="bi bi-exclamation-circle me-1"></i>Could not load visitor passes.</td></tr>`;
      }
    }
  },

  renderVisitorsTable(passes) {
    const tableBody = document.getElementById("tenantVisitorsTableBody");
    if (!tableBody) return;

    if (!passes || passes.length === 0) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-4 text-muted">
            <i class="bi bi-person-x fs-4 d-block mb-1 text-secondary"></i>
            No visitor passes requested yet. Click "Request Guest / Visitor Pass" above.
          </td>
        </tr>
      `;
      return;
    }

    tableBody.innerHTML = passes.map((p) => {
      let statusBadge = `<span class="badge bg-secondary-subtle text-secondary">${p.status}</span>`;
      if (p.status === "Approved") {
        statusBadge = `<span class="badge bg-success-subtle text-success">Approved</span>`;
      } else if (p.status === "Checked In") {
        statusBadge = `<span class="badge bg-primary-subtle text-primary">Inside PG</span>`;
      } else if (p.status === "Checked Out") {
        statusBadge = `<span class="badge bg-secondary-subtle text-secondary">Checked Out</span>`;
      } else if (p.status === "Pending") {
        statusBadge = `<span class="badge bg-warning-subtle text-warning-emphasis">Pending Review</span>`;
      } else if (p.status === "Rejected") {
        statusBadge = `<span class="badge bg-danger-subtle text-danger">Rejected</span>`;
      } else if (p.status === "Cancelled") {
        statusBadge = `<span class="badge bg-light text-muted border">Cancelled</span>`;
      }

      const typeBadge = p.visit_type === "Overnight Stay"
        ? `<span class="badge bg-primary-subtle text-primary rounded-pill">Overnight Stay</span>`
        : `<span class="badge bg-info-subtle text-info-emphasis rounded-pill">Day Visit</span>`;

      const arrDate = (p.expected_arrival || "").split("T")[0];
      const depDate = (p.expected_departure || "").split("T")[0];
      const stayDates = p.visit_type === "Overnight Stay"
        ? `<div>${this.escapeHtml(arrDate)} &ndash; ${this.escapeHtml(depDate)}</div><small class="text-muted">${p.total_nights || 1} Night(s)</small>`
        : `<div>${this.escapeHtml(arrDate)}</div>`;

      const feeHtml = p.total_charges > 0
        ? `<span class="fw-bold text-dark">₹${p.total_charges}</span>`
        : `<span class="text-muted small">Free</span>`;

      const actionHtml = p.status === "Pending"
        ? `<button class="btn btn-sm btn-outline-danger rounded-pill px-3 py-1" onclick="TenantPortal.cancelVisitorPass(${p.id})"><i class="bi bi-x-circle me-1"></i>Cancel</button>`
        : `<span class="text-muted small">&mdash;</span>`;

      return `
        <tr>
          <td class="ps-4">
            <span class="badge bg-light text-dark border font-monospace px-2 py-1">${this.escapeHtml(p.pass_code)}</span>
          </td>
          <td>
            <div class="fw-semibold text-dark">${this.escapeHtml(p.visitor_name)}</div>
            <small class="text-muted">${this.escapeHtml(p.visitor_phone)} &bull; ${this.escapeHtml(p.relationship || "Guest")}</small>
          </td>
          <td>${typeBadge}</td>
          <td>${stayDates}</td>
          <td>${feeHtml}</td>
          <td>${statusBadge}</td>
          <td class="text-end pe-4">${actionHtml}</td>
        </tr>
      `;
    }).join("");
  },

  async cancelVisitorPass(passId) {
    if (!confirm("Are you sure you want to cancel this visitor pass request?")) {
      return;
    }

    try {
      await this.apiRequest(`/tenant/visitors/${passId}`, {
        method: "DELETE",
      });
      this.showToast("Visitor pass request cancelled.", "info");
      await this.loadTenantVisitors();
    } catch (err) {
      console.error("[TenantPortal] Cancel visitor pass error:", err);
      this.showToast(err.message || "Failed to cancel visitor pass.", "danger");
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

  async loadTenantUtilities() {
    const tableBody = document.getElementById("tenantUtilityTableBody");
    if (tableBody) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-4 text-muted">
            <div class="spinner-border spinner-border-sm text-primary me-2"></div> Loading electricity bills...
          </td>
        </tr>
      `;
    }

    try {
      const data = await this.apiRequest("/tenant/utilities");

      // Populate highlight header
      const roomEl = document.getElementById("tu-room-no");
      const meterEl = document.getElementById("tu-meter-no");
      const roommatesEl = document.getElementById("tu-roommates-count");
      const unpaidEl = document.getElementById("tu-unpaid-balance");
      const cycleEl = document.getElementById("tu-billing-cycle");
      const currReadingEl = document.getElementById("tu-curr-reading");
      const cycleUnitsEl = document.getElementById("tu-cycle-units");
      const totalBillEl = document.getElementById("tu-total-bill");
      const badgeEl = document.getElementById("tenantUtilityBadge");

      if (roomEl) roomEl.textContent = data.room_number;
      if (meterEl) meterEl.textContent = data.meter_number;
      if (roommatesEl) roommatesEl.textContent = data.active_occupants_count;
      if (unpaidEl) unpaidEl.textContent = `₹${data.tenant_unpaid_balance.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      if (cycleEl) cycleEl.textContent = data.billing_cycle;
      if (currReadingEl) currReadingEl.textContent = `${data.current_reading.toFixed(1)} kWh`;
      if (cycleUnitsEl) cycleUnitsEl.textContent = `${data.current_cycle_units.toFixed(1)} kWh`;
      if (totalBillEl) totalBillEl.textContent = `₹${data.current_cycle_total_bill.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;

      if (badgeEl) {
        if (data.tenant_unpaid_balance > 0) {
          badgeEl.textContent = `₹${Math.round(data.tenant_unpaid_balance)} Due`;
          badgeEl.classList.remove("d-none");
        } else {
          badgeEl.classList.add("d-none");
        }
      }

      // Populate splits history table
      if (tableBody) {
        const splits = data.splits || [];
        if (splits.length === 0) {
          tableBody.innerHTML = `
            <tr>
              <td colspan="7" class="text-center py-5 text-muted">
                <i class="bi bi-lightning-charge fs-3 d-block mb-2 text-warning"></i>
                No electricity sub-meter bills recorded for your room yet.
              </td>
            </tr>
          `;
          return;
        }

        tableBody.innerHTML = splits.map(s => {
          const statusBadge = s.status === "Paid"
            ? `<span class="badge bg-success-subtle text-success"><i class="bi bi-check-circle me-1"></i>Paid</span>`
            : `<span class="badge bg-danger-subtle text-danger"><i class="bi bi-clock me-1"></i>Payment Due</span>`;

          const paymentInfo = s.status === "Paid"
            ? `<span class="small text-muted font-monospace">${this.escapeHtml(s.payment_mode || "Paid")}${s.transaction_ref ? ` (${this.escapeHtml(s.transaction_ref)})` : ""}</span>`
            : `<span class="badge bg-warning-subtle text-warning-emphasis">Pending collection</span>`;

          return `
            <tr>
              <td class="ps-4 fw-bold text-dark">${this.escapeHtml(s.billing_cycle)}</td>
              <td><span class="badge bg-light text-dark font-monospace border">${this.escapeHtml(data.meter_number)}</span></td>
              <td><span class="badge bg-primary-subtle text-primary border">${s.share_percentage}% Equal Share</span></td>
              <td class="font-monospace">${s.units_share.toFixed(1)} kWh</td>
              <td class="fw-bold text-dark">₹${s.amount.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
              <td>${statusBadge}</td>
              <td class="text-end pe-4">${paymentInfo}</td>
            </tr>
          `;
        }).join("");
      }
    } catch (err) {
      console.error("[TenantPortal] Error loading utilities:", err);
      if (tableBody) {
        tableBody.innerHTML = `
          <tr>
            <td colspan="7" class="text-center py-4 text-danger">
              Failed to load electricity utility data: ${this.escapeHtml(err.message)}
            </td>
          </tr>
        `;
      }
    }
  },

  async loadTenantHousekeeping() {
    const tableBody = document.getElementById("tenantCleaningHistoryBody");
    if (tableBody) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="6" class="text-center py-4 text-muted">
            <div class="spinner-border spinner-border-sm text-info me-2"></div> Loading cleaning requests...
          </td>
        </tr>
      `;
    }

    try {
      const items = await this.apiRequest("/tenant/housekeeping");
      if (tableBody) {
        if (!items || items.length === 0) {
          tableBody.innerHTML = `
            <tr>
              <td colspan="6" class="text-center py-5 text-muted">
                <i class="bi bi-stars fs-3 d-block mb-2 text-info opacity-50"></i>
                No housekeeping requests yet. Book a cleaning using the form on the left.
              </td>
            </tr>
          `;
          return;
        }

        tableBody.innerHTML = items.map(r => {
          let statusBadge;
          switch (r.status) {
            case "Requested":
              statusBadge = `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-hourglass-split me-1"></i>Requested</span>`;
              break;
            case "Assigned":
              statusBadge = `<span class="badge bg-info-subtle text-info-emphasis border border-info-subtle"><i class="bi bi-person-check me-1"></i>Assigned</span>`;
              break;
            case "In Progress":
              statusBadge = `<span class="badge bg-primary-subtle text-primary border border-primary-subtle"><i class="bi bi-arrow-repeat me-1"></i>In Progress</span>`;
              break;
            case "Completed":
              statusBadge = `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-check2-circle me-1"></i>Completed</span>`;
              break;
            case "Cancelled":
              statusBadge = `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-x-circle me-1"></i>Cancelled</span>`;
              break;
            default:
              statusBadge = `<span class="badge bg-secondary-subtle text-secondary">${this.escapeHtml(r.status)}</span>`;
          }

          const assignedInfo = r.assigned_staff_id
            ? `<div class="fw-semibold text-dark"><i class="bi bi-person-fill text-success me-1"></i>${this.escapeHtml(r.assigned_staff_name)}</div><small class="text-muted">${this.escapeHtml(r.assigned_staff_role || "Staff")}</small>`
            : `<span class="badge bg-light text-muted border">Pending Allocation</span>`;

          const ratingHtml = r.rating
            ? `<div class="text-warning small">${"★".repeat(r.rating)}${"☆".repeat(5 - r.rating)} <span class="text-muted fw-normal" style="font-size:0.75rem;">(${r.rating}/5)</span></div>${r.feedback ? `<small class="text-muted d-block text-truncate" style="max-width:160px;" title="${this.escapeHtml(r.feedback)}">"${this.escapeHtml(r.feedback)}"</small>` : ""}`
            : `<span class="text-muted small">-</span>`;

          let actionBtn = "";
          if (r.status === "Completed" && !r.rating) {
            actionBtn = `
              <button type="button" class="btn btn-warning btn-sm rounded-pill px-3 py-1 shadow-sm" onclick="TenantPortal.openRateModal(${r.id})">
                <i class="bi bi-star me-1"></i>Rate Service
              </button>
            `;
          } else if (r.status === "Requested") {
            actionBtn = `
              <button type="button" class="btn btn-outline-danger btn-sm rounded-pill px-3 py-1" onclick="TenantPortal.handleCancelCleaning(${r.id})">
                <i class="bi bi-x me-1"></i>Cancel
              </button>
            `;
          } else {
            actionBtn = `<span class="text-muted small">None</span>`;
          }

          return `
            <tr>
              <td class="ps-3">
                <div class="fw-bold text-dark">${this.escapeHtml(r.service_type)}</div>
                <small class="text-muted"><i class="bi bi-clock me-1"></i>${this.escapeHtml(r.time_slot)}</small>
              </td>
              <td>
                <div class="small fw-semibold text-dark">${this.escapeHtml(r.requested_date)}</div>
                ${r.special_instructions ? `<small class="text-muted d-block text-truncate" style="max-width: 140px;" title="${this.escapeHtml(r.special_instructions)}">${this.escapeHtml(r.special_instructions)}</small>` : ""}
              </td>
              <td>${assignedInfo}</td>
              <td>${statusBadge}</td>
              <td>${ratingHtml}</td>
              <td class="text-end pe-3">${actionBtn}</td>
            </tr>
          `;
        }).join("");
      }
    } catch (err) {
      console.error("[TenantPortal] Error loading housekeeping:", err);
      if (tableBody) {
        tableBody.innerHTML = `
          <tr>
            <td colspan="6" class="text-center py-4 text-danger">
              Failed to load cleaning history: ${this.escapeHtml(err.message)}
            </td>
          </tr>
        `;
      }
    }
  },

  async handleBookCleaning(e) {
    e.preventDefault();
    const btn = document.getElementById("btnSubmitTenantCleaning");
    if (btn) btn.disabled = true;

    try {
      const payload = {
        service_type: document.getElementById("tcServiceType").value,
        requested_date: document.getElementById("tcDate").value,
        time_slot: document.getElementById("tcTimeSlot").value,
        special_instructions: document.getElementById("tcInstructions").value.trim() || null,
      };

      await this.apiRequest("/tenant/housekeeping/request", {
        method: "POST",
        body: payload,
      });

      this.showToast("Room cleaning service requested successfully!", "success");
      const form = document.getElementById("tenantBookCleaningForm");
      if (form) form.reset();
      const tcDateInput = document.getElementById("tcDate");
      if (tcDateInput) tcDateInput.value = new Date().toISOString().split("T")[0];

      this.loadTenantHousekeeping();
    } catch (err) {
      this.showToast(err.message || "Failed to request cleaning service", "danger");
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  openRateModal(requestId) {
    document.getElementById("rate-task-id").value = requestId;
    document.getElementById("rate-stars-select").value = "5";
    document.getElementById("rate-feedback-input").value = "";
    const modal = new bootstrap.Modal(document.getElementById("rateCleaningModal"));
    modal.show();
  },

  async handleRateCleaning(e) {
    e.preventDefault();
    const id = document.getElementById("rate-task-id").value;
    const rating = parseInt(document.getElementById("rate-stars-select").value);
    const feedback = document.getElementById("rate-feedback-input").value.trim() || null;

    try {
      await this.apiRequest(`/tenant/housekeeping/${id}/review`, {
        method: "POST",
        body: { rating, feedback },
      });

      this.showToast("Thank you for your rating and feedback!", "success");
      const modalEl = document.getElementById("rateCleaningModal");
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();

      this.loadTenantHousekeeping();
    } catch (err) {
      this.showToast(err.message || "Failed to submit rating", "danger");
    }
  },

  async handleCancelCleaning(requestId) {
    if (!confirm("Are you sure you want to cancel this room cleaning request?")) {
      return;
    }

    try {
      await this.apiRequest(`/tenant/housekeeping/${requestId}`, {
        method: "DELETE",
      });

      this.showToast("Cleaning request cancelled successfully", "success");
      this.loadTenantHousekeeping();
    } catch (err) {
      this.showToast(err.message || "Failed to cancel request", "danger");
    }
  },

  async loadTenantAssets() {
    const roomBody = document.getElementById("tenantRoomAssetsBody");
    const commonBody = document.getElementById("tenantCommonAssetsBody");
    const roomCount = document.getElementById("tenantRoomAssetsCount");
    const commonCount = document.getElementById("tenantCommonAssetsCount");

    if (roomBody) {
      roomBody.innerHTML = `<tr><td colspan="5" class="text-center py-3 text-muted"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading room assets...</td></tr>`;
    }
    if (commonBody) {
      commonBody.innerHTML = `<tr><td colspan="4" class="text-center py-3 text-muted"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading common amenities...</td></tr>`;
    }

    try {
      const data = await this.apiRequest("/tenant/assets");
      let roomAssets = [];
      let commonAssets = [];
      let roomNum = "";

      if (Array.isArray(data)) {
        roomAssets = data.filter(a => a.room_number);
        commonAssets = data.filter(a => !a.room_number);
        roomNum = (roomAssets.length > 0 && roomAssets[0].room_number) ? roomAssets[0].room_number : "";
      } else if (data && typeof data === "object") {
        roomAssets = data.room_assets || [];
        commonAssets = data.common_assets || [];
        roomNum = data.room_number || "";
      }

      if (roomCount) roomCount.textContent = `${roomAssets.length} Items`;
      if (commonCount) commonCount.textContent = `${commonAssets.length} Items`;

      // Render Room Assets
      if (roomBody) {
        if (roomAssets.length === 0) {
          roomBody.innerHTML = `<tr><td colspan="5" class="text-center py-4 text-muted">No appliances or furniture assigned to Room ${this.escapeHtml(roomNum)}.</td></tr>`;
        } else {
          roomBody.innerHTML = roomAssets.map(a => {
            let statusBadge = "bg-success";
            if (a.status === "Under Maintenance") statusBadge = "bg-warning text-dark";
            else if (a.status === "Damaged") statusBadge = "bg-danger";

            let condBadge = "bg-secondary-subtle text-dark border";
            if (a.condition === "Needs Repair") condBadge = "bg-warning-subtle text-warning-emphasis border";
            else if (a.condition === "Broken") condBadge = "bg-danger-subtle text-danger border";

            return `
              <tr>
                <td class="ps-3">
                  <div class="fw-bold text-dark">${this.escapeHtml(a.name)}</div>
                  <div class="small font-monospace text-primary fw-semibold">${this.escapeHtml(a.asset_tag)}</div>
                  ${a.brand ? `<div class="text-muted" style="font-size: 0.72rem;">${this.escapeHtml(a.brand)} ${a.model_number ? `(${this.escapeHtml(a.model_number)})` : ""}</div>` : ""}
                </td>
                <td class="small text-muted">${this.escapeHtml(a.category)}</td>
                <td><span class="badge ${condBadge}">${this.escapeHtml(a.condition)}</span></td>
                <td><span class="badge ${statusBadge}">${this.escapeHtml(a.status)}</span></td>
                <td class="text-end pe-3">
                  <button type="button" class="btn btn-outline-danger btn-sm py-1 px-2" onclick="TenantPortal.openReportAssetModal(${a.id}, '${this.escapeHtml(a.name)}', '${this.escapeHtml(a.asset_tag)}', 'Room ${this.escapeHtml(roomNum || a.room_number || "")}')">
                    <i class="bi bi-exclamation-triangle me-1"></i>Report Issue
                  </button>
                </td>
              </tr>
            `;
          }).join("");
        }
      }

      // Render Common Assets
      if (commonBody) {
        if (commonAssets.length === 0) {
          commonBody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-muted">No common area amenities listed.</td></tr>`;
        } else {
          commonBody.innerHTML = commonAssets.map(a => {
            let statusBadge = "bg-success";
            if (a.status === "Under Maintenance") statusBadge = "bg-warning text-dark";
            else if (a.status === "Damaged") statusBadge = "bg-danger";

            return `
              <tr>
                <td class="ps-3">
                  <div class="fw-bold text-dark">${this.escapeHtml(a.name)}</div>
                  <div class="small font-monospace text-primary">${this.escapeHtml(a.asset_tag)}</div>
                </td>
                <td><span class="badge bg-secondary-subtle text-dark">${this.escapeHtml(a.condition)}</span></td>
                <td><span class="badge ${statusBadge}">${this.escapeHtml(a.status)}</span></td>
                <td class="text-end pe-3">
                  <button type="button" class="btn btn-outline-danger btn-sm py-1 px-2" onclick="TenantPortal.openReportAssetModal(${a.id}, '${this.escapeHtml(a.name)}', '${this.escapeHtml(a.asset_tag)}', '${this.escapeHtml(a.location_type || "Common Area")}')">
                    <i class="bi bi-exclamation-triangle me-1"></i>Report Issue
                  </button>
                </td>
              </tr>
            `;
          }).join("");
        }
      }
    } catch (err) {
      console.error("Failed to load tenant assets:", err);
      if (roomBody) roomBody.innerHTML = `<tr><td colspan="5" class="text-center py-3 text-danger">${this.escapeHtml(err.message)}</td></tr>`;
      if (commonBody) commonBody.innerHTML = `<tr><td colspan="4" class="text-center py-3 text-danger">${this.escapeHtml(err.message)}</td></tr>`;
    }
  },

  openReportAssetModal(assetId, assetName, assetTag, location) {
    document.getElementById("report-asset-id").value = assetId;
    document.getElementById("report-asset-name").textContent = assetName;
    document.getElementById("report-asset-tag").textContent = assetTag;
    document.getElementById("report-asset-location").textContent = location;
    document.getElementById("report-defect-desc").value = "";
    document.getElementById("report-urgency-select").value = "High";

    if (this.modals.reportAsset) {
      this.modals.reportAsset.show();
    } else {
      const modalEl = document.getElementById("reportAssetDefectModal");
      if (modalEl && window.bootstrap) {
        new bootstrap.Modal(modalEl).show();
      }
    }
  },

  async handleReportAssetDefect(e) {
    e.preventDefault();
    const assetId = document.getElementById("report-asset-id").value;
    const desc = document.getElementById("report-defect-desc").value.trim();
    const urgency = document.getElementById("report-urgency-select").value;

    if (!desc) {
      this.showToast("Please provide defect details", "warning");
      return;
    }

    try {
      const res = await this.apiRequest("/tenant/assets/report", {
        method: "POST",
        body: {
          asset_id: parseInt(assetId, 10),
          defect_description: desc,
          urgency: urgency
        }
      });

      this.showToast(res.message || "Defect reported and ticket created successfully", "success");
      
      const modalEl = document.getElementById("reportAssetDefectModal");
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();

      this.loadTenantAssets();
      this.loadComplaints();
    } catch (err) {
      this.showToast(err.message || "Failed to submit defect report", "danger");
    }
  },

  async loadTenantParcels() {
    const container = document.getElementById("tenantActiveParcelsContainer");
    const historyBody = document.getElementById("tenantParcelsHistoryBody");
    const activeCountBadge = document.getElementById("tenantParcelsActiveCount");
    const historyCountBadge = document.getElementById("tenantParcelsHistoryCount");
    const tabBadge = document.getElementById("tenantParcelsCountBadge");

    try {
      const parcels = await this.apiRequest("/tenant/parcels");
      const list = Array.isArray(parcels) ? parcels : [];

      const active = list.filter(p => p.status === "Awaiting Pickup");
      const history = list.filter(p => p.status !== "Awaiting Pickup");

      if (activeCountBadge) activeCountBadge.textContent = `${active.length} Available`;
      if (historyCountBadge) historyCountBadge.textContent = `${history.length} Received`;

      if (tabBadge) {
        if (active.length > 0) {
          tabBadge.textContent = active.length;
          tabBadge.classList.remove("d-none");
        } else {
          tabBadge.classList.add("d-none");
        }
      }

      // Render Active Packages with Glowing OTP Box
      if (container) {
        if (active.length === 0) {
          container.innerHTML = `
            <div class="col-12">
              <div class="p-4 bg-light rounded-4 border text-center text-muted">
                <i class="bi bi-box2 display-6 d-block mb-2 text-secondary opacity-50"></i>
                <div class="fw-semibold">No packages awaiting collection</div>
                <div class="small">When a delivery arrives at the security desk, your pickup OTP will appear here.</div>
              </div>
            </div>
          `;
        } else {
          container.innerHTML = active.map(p => {
            const carrierMeta = this.getCarrierBadge(p.carrier);
            const receivedTime = p.received_at ? new Date(p.received_at).toLocaleString([], {
              month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
            }) : "Recently";

            return `
              <div class="col-12 col-md-6 col-xl-4">
                <div class="card border-0 shadow-sm rounded-4 h-100 overflow-hidden border-start border-4 border-warning">
                  <div class="card-body p-4 d-flex flex-column justify-content-between">
                    <div>
                      <div class="d-flex align-items-center justify-content-between mb-3">
                        <div class="d-flex align-items-center gap-2">
                          <div class="rounded-3 p-2 text-center" style="background: ${carrierMeta.bg}; color: ${carrierMeta.color}; min-width: 38px; height: 38px; display: flex; align-items: center; justify-content: center;">
                            <i class="${carrierMeta.icon} fs-5"></i>
                          </div>
                          <div>
                            <h6 class="fw-bold mb-0 text-dark">${this.escapeHtml(p.carrier)}</h6>
                            <span class="badge bg-light text-secondary border font-monospace" style="font-size: 0.7rem;">${this.escapeHtml(p.package_type || 'Standard')}</span>
                          </div>
                        </div>
                        <span class="badge bg-warning text-dark border border-warning px-2 py-1">
                          <span class="spinner-grow spinner-grow-sm text-dark me-1" style="width: 0.4rem; height: 0.4rem;" role="status"></span>
                          Ready
                        </span>
                      </div>

                      <div class="small text-muted mb-2 font-monospace">
                        <span>AWB: ${this.escapeHtml(p.tracking_number || 'N/A')}</span>
                      </div>

                      <div class="d-flex align-items-center gap-2 mb-3">
                        <span class="badge bg-warning-subtle text-dark border border-warning px-2 py-1 font-monospace fw-bold">
                          <i class="bi bi-geo-alt-fill text-warning me-1"></i>${this.escapeHtml(p.storage_location)}
                        </span>
                        <span class="text-muted small">• Inward: ${receivedTime}</span>
                      </div>

                      ${p.notes ? `<div class="small text-muted fst-italic mb-3"><i class="bi bi-chat-left-text me-1"></i>${this.escapeHtml(p.notes)}</div>` : ''}
                    </div>

                    <!-- Glowing Secret 4-Digit Pickup OTP Box -->
                    <div class="bg-dark text-warning p-3 rounded-4 border text-center shadow-sm mt-2 position-relative">
                      <div class="small text-white-50 text-uppercase fw-semibold mb-1" style="font-size: 0.7rem; letter-spacing: 1px;">
                        Security Gate Pickup OTP
                      </div>
                      <div class="fs-1 fw-bold font-monospace text-warning my-1" style="letter-spacing: 6px;">
                        ${this.escapeHtml(p.pickup_otp || '----')}
                      </div>
                      <div class="small text-white-50 mt-1" style="font-size: 0.75rem;">
                        Present this 4-digit code to the gate attendant to collect
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            `;
          }).join("");
        }
      }

      // Render History Table
      if (historyBody) {
        if (history.length === 0) {
          historyBody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">No past collected deliveries yet.</td></tr>`;
        } else {
          historyBody.innerHTML = history.map(p => {
            const receivedDate = p.received_at ? new Date(p.received_at).toLocaleDateString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : "N/A";
            const collectedDate = p.collected_at ? new Date(p.collected_at).toLocaleDateString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : "Collected";

            return `
              <tr>
                <td class="ps-3">
                  <div class="fw-semibold text-dark">${this.escapeHtml(p.carrier)}</div>
                  <div class="small text-muted">${this.escapeHtml(p.package_type || 'Standard')}</div>
                </td>
                <td class="font-monospace small">${this.escapeHtml(p.tracking_number || 'N/A')}</td>
                <td class="small text-muted">${receivedDate}</td>
                <td class="small text-dark fw-semibold">${collectedDate}</td>
                <td class="small text-muted">${this.escapeHtml(p.collected_by || 'Resident')}</td>
                <td class="pe-3 text-end">
                  <span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1">
                    <i class="bi bi-check-circle-fill me-1"></i>Verified
                  </span>
                </td>
              </tr>
            `;
          }).join("");
        }
      }
    } catch (err) {
      console.error("Failed to load tenant parcels:", err);
      if (container) {
        container.innerHTML = `<div class="col-12"><div class="alert alert-danger small">${this.escapeHtml(err.message)}</div></div>`;
      }
    }
  },

  // ============================================================
  // RESIDENT POLICE VERIFICATION & FORM-10 ONBOARDING
  // ============================================================

  async loadTenantOnboarding() {
    try {
      const data = await this.apiRequest("/tenant/onboarding");
      if (!data) return;

      // Update Nav Badge
      const navBadge = document.getElementById("tenantOnboardingStatusBadge");
      if (navBadge) {
        navBadge.textContent = data.police_verification_status || "Pending";
        if (data.police_verification_status === "Verified / Stamped") {
          navBadge.className = "badge bg-success-subtle text-success rounded-pill ms-1";
        } else if (data.police_verification_status === "Submitted to Police") {
          navBadge.className = "badge bg-info-subtle text-info rounded-pill ms-1";
        } else {
          navBadge.className = "badge bg-warning text-dark rounded-pill ms-1";
        }
        navBadge.classList.remove("d-none");
      }

      // Hero Card elements
      const badgeDisplay = document.getElementById("tenantOnboardBadgeDisplay");
      if (badgeDisplay) {
        badgeDisplay.textContent = data.police_verification_status || "Pending Submission";
        if (data.police_verification_status === "Verified / Stamped") {
          badgeDisplay.className = "badge bg-success text-white px-3 py-1 rounded-pill";
        } else if (data.police_verification_status === "Submitted to Police") {
          badgeDisplay.className = "badge bg-info text-dark px-3 py-1 rounded-pill";
        } else {
          badgeDisplay.className = "badge bg-warning text-dark px-3 py-1 rounded-pill";
        }
      }

      const thanaEl = document.getElementById("tenantOnboardThanaDisplay");
      if (thanaEl) thanaEl.textContent = data.police_station_name || "Jurisdiction Thana / Police Station";

      const hashEl = document.getElementById("tenantOnboardHashDisplay");
      if (hashEl) hashEl.textContent = data.id ? `SEAL-${String(data.id).padStart(4, '0')}-VERIFIED` : "PENDING-DIGITAL-HASH";

      const ackEl = document.getElementById("tenantOnboardAckDisplay");
      if (ackEl) {
        ackEl.textContent = data.acknowledgment_number || "Awaiting Thana Receipt";
      }

      const checkinEl = document.getElementById("tenantOnboardCheckinDisplay");
      if (checkinEl) {
        checkinEl.textContent = data.checkin_date ? new Date(data.checkin_date).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' }) : (this.tenant?.joining_date || "Confirmed");
      }

      const idDocEl = document.getElementById("tenantOnboardIdDisplay");
      if (idDocEl) {
        const idType = this.tenant?.id_proof_type || "Aadhaar Card";
        const idNo = this.tenant?.id_proof_number || "KYC Verified";
        idDocEl.textContent = `${idType} (${idNo})`;
      }

      // Populate Form inputs
      const permAddressInput = document.getElementById("tobPermanentAddress");
      if (permAddressInput && !permAddressInput.value) {
        permAddressInput.value = data.permanent_address || "";
      }

      const guardianNameInput = document.getElementById("tobGuardianName");
      if (guardianNameInput && !guardianNameInput.value) {
        guardianNameInput.value = data.father_or_guardian_name || "";
      }

      const guardianPhoneInput = document.getElementById("tobGuardianPhone");
      if (guardianPhoneInput && !guardianPhoneInput.value) {
        guardianPhoneInput.value = data.father_or_guardian_phone || "";
      }

      const workplaceInput = document.getElementById("tobWorkplace");
      if (workplaceInput && !workplaceInput.value) {
        workplaceInput.value = data.workplace_or_college || "";
      }

      const workIdInput = document.getElementById("tobWorkId");
      if (workIdInput && !workIdInput.value) {
        workIdInput.value = data.work_id_or_student_id || "";
      }

      // Checklist Display
      const checklistEl = document.getElementById("tenantChecklistDisplay");
      if (checklistEl) {
        const checklistText = data.checkin_checklist || "1. Room keys handed over\n2. Cupboard key issued\n3. Bedding & mattress verified\n4. PG rules acknowledged";
        checklistEl.innerHTML = checklistText.split("\n").map(item => `<div><i class="bi bi-check-circle-fill text-success me-1"></i>${this.escapeHtml(item)}</div>`).join("");
      }

    } catch (err) {
      console.error("Failed to load tenant onboarding profile:", err);
    }
  },

  async handleUpdateTenantOnboarding(e) {
    e.preventDefault();
    const btn = document.getElementById("btnSaveTenantOnboard");
    const permAddress = document.getElementById("tobPermanentAddress").value.trim();
    const guardianName = document.getElementById("tobGuardianName").value.trim();
    const guardianPhone = document.getElementById("tobGuardianPhone").value.trim();
    const workplace = document.getElementById("tobWorkplace").value.trim();
    const workId = document.getElementById("tobWorkId").value.trim();

    try {
      if (btn) btn.disabled = true;

      await this.apiRequest("/tenant/onboarding", {
        method: "PUT",
        body: JSON.stringify({
          permanent_address: permAddress,
          father_or_guardian_name: guardianName || null,
          father_or_guardian_phone: guardianPhone || null,
          workplace_or_college: workplace || null,
          work_id_or_student_id: workId || null,
        }),
      });

      this.showToast("Permanent address & guardian information updated successfully!", "success");
      await this.loadTenantOnboarding();
    } catch (err) {
      this.showToast(err.message, "danger");
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  async openTenantPoliceForm() {
    const container = document.getElementById("tenantPrintablePoliceForm");
    if (!container) return;

    try {
      container.innerHTML = `<div class="text-center py-5"><div class="spinner-border text-primary" role="status"></div><div class="mt-2 text-muted">Retrieving official Form-10 declaration...</div></div>`;
      if (this.modals.policeForm) this.modals.policeForm.show();

      const form = await this.apiRequest("/tenant/onboarding/police-form");

      container.innerHTML = `
        <div class="border rounded-4 p-4 bg-white shadow-sm position-relative">
          <div class="text-center border-bottom pb-3 mb-3">
            <div class="badge bg-danger-subtle text-danger border border-danger mb-2 px-3 py-1 text-uppercase fw-bold" style="letter-spacing: 1px;">
              Form-10 Legal Compliance Record
            </div>
            <h5 class="fw-bold text-dark mb-1">TENANT INTIMATION & RESIDENT INFORMATION SHEET</h5>
            <p class="text-muted small mb-0">Police Jurisdiction: <strong class="text-primary">${this.escapeHtml(form.police_jurisdiction_thana)}</strong></p>
          </div>

          <div class="p-3 bg-light rounded-3 border mb-3 small d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted">Digital Compliance Hash:</span>
              <div class="font-monospace fw-bold text-dark" style="font-size: 0.78rem;">${this.escapeHtml(form.digital_compliance_hash)}</div>
            </div>
            <div class="text-end">
              <span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1">${this.escapeHtml(form.verification_status)}</span>
            </div>
          </div>

          <div class="row g-3 mb-3 small">
            <div class="col-md-6">
              <div class="p-3 border rounded-3 bg-white h-100">
                <h6 class="fw-bold text-dark border-bottom pb-2 mb-2"><i class="bi bi-building me-2 text-primary"></i>PG Property</h6>
                <div class="mb-1"><span class="text-muted">Name:</span> <strong class="text-dark">${this.escapeHtml(form.pg_property_name)}</strong></div>
                <div><span class="text-muted">Address:</span> <span class="text-dark">${this.escapeHtml(form.pg_property_address)}</span></div>
              </div>
            </div>
            <div class="col-md-6">
              <div class="p-3 border rounded-3 bg-white h-100">
                <h6 class="fw-bold text-dark border-bottom pb-2 mb-2"><i class="bi bi-person me-2 text-primary"></i>Resident Particulars</h6>
                <div class="mb-1"><span class="text-muted">Name:</span> <strong class="text-dark">${this.escapeHtml(form.resident_name)}</strong></div>
                <div class="mb-1"><span class="text-muted">Phone:</span> <span class="font-monospace text-dark">${this.escapeHtml(form.resident_phone)}</span></div>
                <div><span class="text-muted">Room / Bed:</span> <span class="fw-semibold text-dark">${this.escapeHtml(form.room_number)} (Bed: ${this.escapeHtml(form.bed_number || '1')})</span></div>
              </div>
            </div>
          </div>

          <div class="row g-3 mb-3 small">
            <div class="col-md-6">
              <div class="p-3 border rounded-3 bg-white h-100">
                <h6 class="fw-bold text-dark border-bottom pb-2 mb-2"><i class="bi bi-geo-alt me-2 text-danger"></i>Native / Permanent Address</h6>
                <div class="mb-2 text-dark">${this.escapeHtml(form.permanent_address || 'Not Provided')}</div>
                <div><span class="text-muted">Guardian:</span> <span class="fw-semibold text-dark">${this.escapeHtml(form.father_or_guardian_name)} (${this.escapeHtml(form.father_or_guardian_phone)})</span></div>
              </div>
            </div>
            <div class="col-md-6">
              <div class="p-3 border rounded-3 bg-white h-100">
                <h6 class="fw-bold text-dark border-bottom pb-2 mb-2"><i class="bi bi-briefcase me-2 text-info"></i>KYC & Profession</h6>
                <div class="mb-1"><span class="text-muted">ID Proof:</span> <strong class="font-monospace text-dark">${this.escapeHtml(form.id_proof_type)} - ${this.escapeHtml(form.id_proof_number)}</strong></div>
                <div class="mb-1"><span class="text-muted">Occupation:</span> <span class="text-dark">${this.escapeHtml(form.occupation)}</span></div>
                <div><span class="text-muted">Institution:</span> <span class="text-dark">${this.escapeHtml(form.workplace_or_institution)}</span></div>
              </div>
            </div>
          </div>

          <div class="p-3 bg-light rounded-3 border mb-3 small">
            <h6 class="fw-bold text-dark mb-1"><i class="bi bi-file-text me-2 text-secondary"></i>Declaration</h6>
            <p class="text-muted mb-0 font-monospace" style="font-size: 0.78rem; line-height: 1.4;">${this.escapeHtml(form.declaration_text)}</p>
          </div>

          <div class="row pt-4 mt-3 border-top small text-center text-muted">
            <div class="col-4">
              <div class="border-top border-dark pt-1 mx-2">Resident Signature</div>
            </div>
            <div class="col-4">
              <div class="border-top border-dark pt-1 mx-2">PG Owner / Warden</div>
            </div>
            <div class="col-4">
              <div class="border-top border-dark pt-1 mx-2">Police Station Stamp</div>
            </div>
          </div>
        </div>
      `;
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger small">${this.escapeHtml(err.message)}</div>`;
    }
  },

  getCarrierBadge(carrier) {
    const c = (carrier || "").toLowerCase();
    if (c.includes("amazon")) return { icon: "bi bi-box-seam-fill", bg: "#fef3c7", color: "#d97706" };
    if (c.includes("flipkart")) return { icon: "bi bi-bag-check-fill", bg: "#dbeafe", color: "#1d4ed8" };
    if (c.includes("blue dart") || c.includes("bluedart")) return { icon: "bi bi-lightning-charge-fill", bg: "#fee2e2", color: "#b91c1c" };
    if (c.includes("dtdc")) return { icon: "bi bi-send-fill", bg: "#e0e7ff", color: "#4338ca" };
    if (c.includes("blinkit") || c.includes("zepto") || c.includes("instamart")) return { icon: "bi bi-stopwatch-fill", bg: "#fef08a", color: "#854d0e" };
    if (c.includes("delhivery")) return { icon: "bi bi-truck-flatbed", bg: "#f3e8ff", color: "#7e22ce" };
    if (c.includes("speed post") || c.includes("post")) return { icon: "bi bi-envelope-paper-fill", bg: "#ffedd5", color: "#c2410c" };
    return { icon: "bi bi-box2-heart-fill", bg: "#f1f5f9", color: "#475569" };
  },

  // =========================================================================
  // GATE PASSES & NIGHT-OUT LEAVE (MILESTONE 23)
  // =========================================================================

  toLocalISO(date) {
    const pad = (n) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
  },

  async loadGatePasses() {
    const tableBody = document.getElementById("tenantGatePassesTableBody");
    const heroContainer = document.getElementById("tenantActivePassContainer");
    const badge = document.getElementById("tenantGatePassStatusBadge");

    try {
      const passes = await this.apiRequest("/tenant/gate-passes");
      this.renderActivePassCard(passes);
      this.renderGatePassesTable(passes);

      // Status badge on tab pill
      if (badge) {
        const activeOut = passes.find(p => p.status === "Out (Active)" || p.status === "Curfew Breach");
        const approved = passes.find(p => p.status === "Approved");
        if (activeOut) {
          badge.textContent = activeOut.is_overdue || activeOut.status === "Curfew Breach" ? "Curfew Breach" : "Outside";
          badge.className = activeOut.is_overdue || activeOut.status === "Curfew Breach" ? "badge bg-danger text-white rounded-pill ms-1" : "badge bg-warning text-dark rounded-pill ms-1";
          badge.classList.remove("d-none");
        } else if (approved) {
          badge.textContent = "Pass Ready";
          badge.className = "badge bg-info text-dark rounded-pill ms-1";
          badge.classList.remove("d-none");
        } else {
          badge.classList.add("d-none");
        }
      }
    } catch (err) {
      console.error("[TenantPortal] Failed to load gate passes:", err);
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="5" class="text-center py-4 text-danger"><i class="bi bi-exclamation-circle me-1"></i>Could not load gate passes.</td></tr>`;
      }
    }
  },

  renderActivePassCard(passes) {
    const container = document.getElementById("tenantActivePassContainer");
    if (!container) return;

    // Find any currently Out or upcoming Approved pass
    const activePass = passes.find(p => p.status === "Out (Active)" || p.status === "Curfew Breach" || p.status === "Approved");
    if (!activePass) {
      container.innerHTML = "";
      container.style.display = "none";
      return;
    }

    container.style.display = "block";
    const isOut = activePass.status === "Out (Active)" || activePass.status === "Curfew Breach";
    const isBreach = activePass.is_overdue || activePass.status === "Curfew Breach";

    const depStr = new Date(activePass.departure_datetime).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    const retStr = new Date(activePass.expected_return_datetime).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

    container.innerHTML = `
      <div class="card border-0 shadow-sm rounded-4 overflow-hidden mb-2" style="background: ${isBreach ? 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)' : isOut ? 'linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)' : 'linear-gradient(135deg, #eff6ff 0%, #e0e7ff 100%)'};">
        <div class="card-body p-4">
          <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-3">
            <div>
              <div class="d-flex align-items-center gap-2 mb-2">
                <span class="badge ${isBreach ? 'bg-danger' : isOut ? 'bg-warning text-dark' : 'bg-primary'} font-monospace px-3 py-1 fs-6">
                  <i class="bi ${isBreach ? 'bi-alarm-fill' : isOut ? 'bi-person-walking' : 'bi-shield-check'} me-1"></i>${activePass.pass_code}
                </span>
                <span class="badge ${isBreach ? 'bg-danger-subtle text-danger border border-danger' : isOut ? 'bg-warning-subtle text-dark border border-warning' : 'bg-success-subtle text-success border border-success'}">
                  ${isBreach ? 'CURFEW BREACH - RETURN IMMEDIATELY' : isOut ? 'CURRENTLY OUTSIDE PG' : 'APPROVED - READY FOR GATE SCAN'}
                </span>
              </div>
              <h5 class="fw-bold text-dark mb-1">${this.escapeHtml(activePass.pass_type)}</h5>
              <div class="small text-muted mb-1">
                <span>Destination: <strong>${this.escapeHtml(activePass.destination_address || 'In-City')}</strong></span>
                <span class="mx-2">•</span>
                <span>Purpose: <em>${this.escapeHtml(activePass.purpose || 'Personal')}</em></span>
              </div>
              <div class="small text-dark mt-2">
                <i class="bi bi-clock me-1 text-primary"></i>Out: <strong>${depStr}</strong>
                <span class="mx-2">|</span>
                <i class="bi bi-exclamation-circle me-1 ${isBreach ? 'text-danger fw-bold' : 'text-secondary'}"></i>Curfew Deadline: <strong class="${isBreach ? 'text-danger' : 'text-dark'}">${retStr}</strong>
              </div>
            </div>

            <div class="d-flex align-items-center gap-2 flex-wrap">
              <button type="button" class="btn btn-dark btn-sm rounded-pill px-4 fw-semibold shadow-sm" onclick="TenantPortal.openTenantDigitalPass(${activePass.id})">
                <i class="bi bi-qr-code me-1"></i>View Digital Pass
              </button>
              ${activePass.status === "Approved" ? `
                <button type="button" class="btn btn-outline-danger btn-sm rounded-pill px-3" onclick="TenantPortal.cancelGatePass(${activePass.id})">
                  <i class="bi bi-x-circle me-1"></i>Cancel Pass
                </button>
              ` : ''}
            </div>
          </div>
        </div>
      </div>
    `;
  },

  renderGatePassesTable(passes) {
    const tableBody = document.getElementById("tenantGatePassesTableBody");
    if (!tableBody) return;

    if (!passes || passes.length === 0) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="5" class="text-center py-4 text-muted">
            <i class="bi bi-ticket-perforated fs-4 d-block mb-1 text-secondary opacity-50"></i>
            No gate pass requests yet. Submit a night-out request using the form on the left.
          </td>
        </tr>
      `;
      return;
    }

    tableBody.innerHTML = passes.map(p => {
      let statusBadge = `<span class="badge bg-secondary-subtle text-secondary">${this.escapeHtml(p.status)}</span>`;
      if (p.is_overdue || p.status === "Curfew Breach") {
        statusBadge = `<span class="badge bg-danger shadow-sm"><i class="bi bi-alarm-fill me-1"></i>Curfew Breach</span>`;
      } else if (p.status === "Out (Active)") {
        statusBadge = `<span class="badge bg-warning text-dark"><i class="bi bi-person-walking me-1"></i>Out (Active)</span>`;
      } else if (p.status === "Approved") {
        statusBadge = `<span class="badge bg-info-subtle text-info border border-info-subtle"><i class="bi bi-check-circle me-1"></i>Approved</span>`;
      } else if (p.status === "Returned") {
        statusBadge = `<span class="badge bg-success-subtle text-success"><i class="bi bi-house-check me-1"></i>Returned</span>`;
      } else if (p.status === "Cancelled") {
        statusBadge = `<span class="badge bg-light text-muted border">Cancelled</span>`;
      }

      const dep = new Date(p.departure_datetime).toLocaleDateString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
      const ret = new Date(p.expected_return_datetime).toLocaleDateString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

      const punchStr = p.actual_exit_at 
        ? `<div class="small text-muted">Exit: ${new Date(p.actual_exit_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</div>` 
        : '<div class="small text-muted fst-italic">Pending exit</div>';

      const returnStr = p.actual_return_at
        ? `<div class="small text-success">Back: ${new Date(p.actual_return_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</div>`
        : '';

      return `
        <tr class="${p.is_overdue ? 'table-danger' : ''}">
          <td class="ps-3">
            <span class="badge bg-dark font-monospace">${this.escapeHtml(p.pass_code)}</span>
          </td>
          <td>
            <div class="fw-semibold text-dark small">${this.escapeHtml(p.pass_type)}</div>
            <div class="small text-muted" style="font-size: 0.72rem;">Out: ${dep} | Due: ${ret}</div>
          </td>
          <td>${statusBadge}</td>
          <td>${punchStr}${returnStr}</td>
          <td class="pe-3 text-end">
            <button class="btn btn-outline-primary btn-sm rounded-pill px-3 py-0" style="font-size: 0.75rem;" onclick="TenantPortal.openTenantDigitalPass(${p.id})">
              <i class="bi bi-qr-code me-1"></i>Pass Slip
            </button>
            ${p.status === "Approved" ? `
              <button class="btn btn-outline-danger btn-sm rounded-pill px-2 py-0 ms-1" style="font-size: 0.75rem;" title="Cancel Pass" onclick="TenantPortal.cancelGatePass(${p.id})">
                <i class="bi bi-x"></i>
              </button>
            ` : ''}
          </td>
        </tr>
      `;
    }).join("");
  },

  async handleApplyGatePass(e) {
    e.preventDefault();
    const type = document.getElementById("tenant-gp-type").value;
    const dep = document.getElementById("tenant-gp-dep").value;
    const ret = document.getElementById("tenant-gp-ret").value;
    const dest = document.getElementById("tenant-gp-dest").value.trim();
    const purpose = document.getElementById("tenant-gp-purpose").value.trim();
    const guardian = document.getElementById("tenant-gp-guardian").value.trim();
    const consent = document.getElementById("tenant-gp-consent").checked;
    const submitBtn = document.getElementById("btnSubmitTenantGatePass");

    if (!dep || !ret) {
      this.showToast("Please enter departure and expected return times.", "warning");
      return;
    }

    if (new Date(dep) >= new Date(ret)) {
      this.showToast("Return deadline must be after departure time.", "warning");
      return;
    }

    if (submitBtn) submitBtn.disabled = true;

    try {
      const payload = {
        pass_type: type,
        departure_datetime: dep,
        expected_return_datetime: ret,
        destination_address: dest,
        purpose: purpose || null,
        guardian_contact: guardian || null,
        guardian_notified: consent,
      };

      const res = await this.apiRequest("/tenant/gate-passes", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast(`Gate Pass ${res.pass_code} issued successfully!`, "success");
      document.getElementById("tenantGatePassForm").reset();

      // Reset default timing for next request
      const now = new Date();
      const tonight = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 20, 0, 0);
      const tomorrow = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 8, 0, 0);
      document.getElementById("tenant-gp-dep").value = this.toLocalISO(tonight);
      document.getElementById("tenant-gp-ret").value = this.toLocalISO(tomorrow);

      await this.loadGatePasses();
      this.openTenantDigitalPass(res.id);
    } catch (err) {
      this.showToast(err.message || "Failed to issue gate pass.", "danger");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async cancelGatePass(passId) {
    if (!confirm("Are you sure you want to cancel this gate pass?")) return;

    try {
      await this.apiRequest(`/tenant/gate-passes/${passId}`, {
        method: "DELETE",
      });
      this.showToast("Gate pass cancelled successfully.", "info");
      await this.loadGatePasses();
    } catch (err) {
      this.showToast(err.message || "Failed to cancel gate pass.", "danger");
    }
  },

  async openTenantDigitalPass(passId) {
    try {
      const pass = await this.apiRequest(`/tenant/gate-passes/${passId}/digital-pass`);

      document.getElementById("tpass-code").textContent = pass.pass_code;
      document.getElementById("tpass-resident-name").textContent = pass.customer_name;
      document.getElementById("tpass-room-info").textContent = `Room ${pass.customer_room || 'N/A'} (Bed ${pass.customer_bed || '1'}) • ${pass.pg_name || 'PG'}`;
      document.getElementById("tpass-type").textContent = pass.pass_type;

      const dep = new Date(pass.departure_datetime).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
      const ret = new Date(pass.expected_return_datetime).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

      document.getElementById("tpass-departure").textContent = dep;
      document.getElementById("tpass-return").textContent = ret;
      document.getElementById("tpass-destination").textContent = pass.destination_address || "Local";

      const statusBadge = document.getElementById("tpass-status-badge");
      if (statusBadge) {
        if (pass.is_overdue || pass.status === "Curfew Breach") {
          statusBadge.innerHTML = `<span class="badge bg-danger fs-6 px-3 py-1"><i class="bi bi-alarm-fill me-1"></i>Curfew Breach</span>`;
        } else if (pass.status === "Out (Active)") {
          statusBadge.innerHTML = `<span class="badge bg-warning text-dark fs-6 px-3 py-1"><i class="bi bi-person-walking me-1"></i>Out (Active)</span>`;
        } else if (pass.status === "Approved") {
          statusBadge.innerHTML = `<span class="badge bg-success fs-6 px-3 py-1"><i class="bi bi-check-circle me-1"></i>Authorized Clearance</span>`;
        } else if (pass.status === "Returned") {
          statusBadge.innerHTML = `<span class="badge bg-primary fs-6 px-3 py-1"><i class="bi bi-house-check me-1"></i>Safely Returned</span>`;
        } else {
          statusBadge.innerHTML = `<span class="badge bg-secondary fs-6 px-3 py-1">${pass.status}</span>`;
        }
      }

      const punchEl = document.getElementById("tpass-exit-in");
      if (punchEl) {
        if (pass.actual_return_at) {
          punchEl.textContent = `Completed: Back at ${new Date(pass.actual_return_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}`;
        } else if (pass.actual_exit_at) {
          punchEl.textContent = `Exit Logged: ${new Date(pass.actual_exit_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}`;
        } else {
          punchEl.textContent = "Security Gate Punch Pending";
        }
      }

      const modalEl = document.getElementById("tenantDigitalPassModal");
      if (modalEl && window.bootstrap) {
        const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
        modal.show();
      }
    } catch (err) {
      this.showToast(err.message || "Failed to load digital pass details.", "danger");
    }
  },

  async loadTenantAgreements() {
    try {
      const agreements = await this.apiRequest("/tenant/agreements");
      this.renderTenantAgreements(agreements);

      const docs = await this.apiRequest("/tenant/documents");
      this.renderTenantDocuments(docs);

      const pending = Array.isArray(agreements) && agreements.some(a => a.status === "Pending Resident Signature" || (!a.resident_signed_at && a.status !== "Renewed" && a.status !== "Expired"));
      const badge = document.getElementById("tenantAgreementsBadge");
      if (badge) {
        if (pending) {
          badge.classList.remove("d-none");
        } else {
          badge.classList.add("d-none");
        }
      }
    } catch (err) {
      console.error("Failed to load tenant agreements:", err);
      const tbody = document.getElementById("tenantAgreementsTableBody");
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-danger small">${err.message}</td></tr>`;
      }
    }
  },

  renderTenantAgreements(agreements) {
    const tbody = document.getElementById("tenantAgreementsTableBody");
    if (!tbody) return;

    if (!agreements || agreements.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="6" class="text-center py-4 text-muted small">
            <i class="bi bi-file-earmark-text fs-3 d-block mb-1 text-secondary opacity-50"></i>
            No rental agreements registered yet.
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = agreements.map(a => {
      let statusBadge = "";
      if (a.status === "Fully Executed") {
        statusBadge = '<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-patch-check-fill me-1"></i>Fully Executed</span>';
      } else if (a.status === "Pending Resident Signature") {
        statusBadge = '<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-pen me-1"></i>Signature Required</span>';
      } else if (a.status === "Renewed") {
        statusBadge = '<span class="badge bg-info-subtle text-info border border-info-subtle"><i class="bi bi-arrow-repeat me-1"></i>Renewed</span>';
      } else {
        statusBadge = `<span class="badge bg-secondary-subtle text-secondary">${a.status}</span>`;
      }

      let sealPill = "";
      if (a.digital_seal_hash) {
        sealPill = `<span class="badge bg-dark-subtle text-dark font-monospace" title="${a.digital_seal_hash}"><i class="bi bi-fingerprint me-1"></i>${a.digital_seal_hash.substring(0, 8)}...</span>`;
      } else {
        sealPill = '<span class="small text-muted font-monospace">Pending seal</span>';
      }

      const stampPill = a.e_stamp_number 
        ? `<div class="small font-monospace text-primary fw-semibold" style="font-size: 0.72rem;"><i class="bi bi-award me-1"></i>${a.e_stamp_number} (₹${a.e_stamp_amount || 100})</div>` 
        : '';

      return `
        <tr>
          <td class="ps-3">
            <div class="fw-bold text-dark font-monospace">${a.agreement_number}</div>
            ${stampPill}
          </td>
          <td>
            <div class="fw-semibold text-dark small">${a.start_date} to ${a.end_date}</div>
            <div class="small text-muted" style="font-size: 0.72rem;">11-Mo Periodic Lease</div>
          </td>
          <td>
            <div class="fw-bold text-success small">₹${Number(a.monthly_rent || 0).toLocaleString()} <span class="small text-muted fw-normal">/mo</span></div>
            <div class="small text-muted" style="font-size: 0.72rem;">Deposit: ₹${Number(a.security_deposit || 0).toLocaleString()}</div>
          </td>
          <td>${statusBadge}</td>
          <td>${sealPill}</td>
          <td class="pe-3 text-end">
            <div class="btn-group btn-group-sm">
              <button class="btn btn-outline-primary btn-sm rounded-pill px-3 py-1" style="font-size: 0.75rem;" onclick="TenantPortal.openTenantViewModal(${a.id})">
                <i class="bi bi-printer me-1"></i>View Agreement
              </button>
              ${!a.resident_signed_at && a.status !== "Renewed" ? `
                <button class="btn btn-warning btn-sm rounded-pill px-3 py-1 ms-1 fw-semibold text-dark" style="font-size: 0.75rem;" onclick="TenantPortal.openTenantSignModal(${a.id}, '${a.agreement_number}', ${a.monthly_rent}, '${a.start_date} to ${a.end_date}')">
                  <i class="bi bi-pen-fill me-1"></i>E-Sign Now
                </button>
              ` : ''}
            </div>
          </td>
        </tr>
      `;
    }).join("");
  },

  renderTenantDocuments(docs) {
    const tbody = document.getElementById("tenantDocumentsTableBody");
    if (!tbody) return;

    if (!docs || docs.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="5" class="text-center py-4 text-muted small">
            <i class="bi bi-safe fs-3 d-block mb-1 text-secondary opacity-50"></i>
            No personal documents uploaded to vault yet. Click "Upload KYC Document" above.
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = docs.map(d => {
      let statusBadge = "";
      if (d.verification_status === "Verified / Approved") {
        statusBadge = '<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-shield-check me-1"></i>Verified</span>';
      } else if (d.verification_status === "Rejected / Re-upload Required") {
        statusBadge = `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-shield-x me-1"></i>Rejected</span>`;
      } else {
        statusBadge = '<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-hourglass-split me-1"></i>Pending Review</span>';
      }

      return `
        <tr>
          <td class="ps-3">
            <span class="badge bg-light text-dark border">${this.escapeHtml(d.document_type)}</span>
          </td>
          <td>
            <div class="fw-semibold text-dark small">${this.escapeHtml(d.document_title)}</div>
            <div class="small text-muted font-monospace" style="font-size: 0.72rem;">${this.escapeHtml(d.document_number || "No Document No")}</div>
          </td>
          <td>
            <a href="${this.escapeHtml(d.file_url)}" target="_blank" class="btn btn-outline-secondary btn-sm rounded-pill px-3 py-0" style="font-size: 0.75rem;">
              <i class="bi bi-box-arrow-up-right me-1"></i>View Asset
            </a>
          </td>
          <td>
            ${statusBadge}
            ${d.rejection_reason ? `<div class="small text-danger mt-1" style="font-size: 0.7rem;">Reason: ${this.escapeHtml(d.rejection_reason)}</div>` : ''}
          </td>
          <td class="pe-3 text-end text-muted small" style="font-size: 0.72rem;">
            ${new Date(d.created_at).toLocaleDateString()}
          </td>
        </tr>
      `;
    }).join("");
  },

  openTenantSignModal(agreementId, agreementNumber, rent, tenure) {
    document.getElementById("t-sign-agr-id").value = agreementId;
    document.getElementById("t-sign-agr-number").textContent = agreementNumber;
    document.getElementById("t-sign-rent").textContent = `₹${Number(rent || 0).toLocaleString()} /mo`;
    document.getElementById("t-sign-tenure").textContent = tenure;

    const nameInput = document.getElementById("t-sign-name");
    if (nameInput) {
      nameInput.value = this.tenant?.name || "";
    }

    const modalEl = document.getElementById("tenantSignAgreementModal");
    if (modalEl && window.bootstrap) {
      const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
      modal.show();
    }
  },

  async handleTenantSign(e) {
    e.preventDefault();
    const agreementId = document.getElementById("t-sign-agr-id").value;
    const signatory_name = document.getElementById("t-sign-name").value.trim();
    const btn = document.getElementById("btnConfirmTenantSign");

    if (btn) btn.disabled = true;

    try {
      const res = await this.apiRequest(`/tenant/agreements/${agreementId}/sign`, {
        method: "POST",
        body: JSON.stringify({
          role: "resident",
          signatory_name
        })
      });

      this.showToast(`Agreement ${res.agreement_number} digitally signed & executed successfully!`, "success");

      const modalEl = document.getElementById("tenantSignAgreementModal");
      if (modalEl && window.bootstrap) {
        bootstrap.Modal.getInstance(modalEl)?.hide();
      }

      this.loadTenantAgreements();
    } catch (err) {
      this.showToast(err.message || "Failed to sign agreement.", "danger");
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  async openTenantViewModal(agreementId) {
    try {
      const doc = await this.apiRequest(`/tenant/agreements/${agreementId}/printable`);
      const container = document.getElementById("tenantPrintableSheet");
      if (container) {
        container.innerHTML = `
          <div class="p-4 bg-white text-dark shadow-sm rounded border">
            <!-- E-Stamp Header -->
            <div class="border border-2 border-dark p-3 mb-4 rounded bg-light">
              <div class="d-flex justify-content-between align-items-center border-bottom pb-2 mb-2">
                <div>
                  <span class="badge bg-dark text-uppercase font-monospace mb-1">State Government e-Stamp Certificate</span>
                  <h6 class="fw-bold mb-0 text-dark">CERTIFICATE OF E-STAMP DUTY</h6>
                </div>
                <div class="text-end">
                  <div class="font-monospace fw-bold text-primary small">${doc.e_stamp_number || "IN-KA0000000000N"}</div>
                  <div class="badge bg-success-subtle text-success border border-success-subtle" style="font-size: 0.72rem;">Stamp Duty: ₹${doc.e_stamp_amount || 100}</div>
                </div>
              </div>
              <div class="row g-2 small" style="font-size: 0.75rem;">
                <div class="col-6"><strong>First Party (Landlord):</strong> ${this.escapeHtml(doc.landlord_name || doc.pg_name)}</div>
                <div class="col-6"><strong>Second Party (Resident):</strong> ${this.escapeHtml(doc.resident_name)}</div>
                <div class="col-6"><strong>Premises:</strong> ${this.escapeHtml(doc.pg_name)} - Room ${doc.room_number || "N/A"}, Bed ${doc.bed_number || "N/A"}</div>
                <div class="col-6"><strong>Ref No:</strong> <span class="font-monospace fw-bold">${doc.agreement_number}</span></div>
              </div>
            </div>

            <!-- Title -->
            <div class="text-center my-3">
              <h5 class="fw-bold text-uppercase text-decoration-underline" style="letter-spacing: 1px;">
                RESIDENTIAL TENANCY & PG ACCOMMODATION AGREEMENT
              </h5>
              <p class="text-muted small mb-0">Standard 11-Month Periodic Tenancy Agreement</p>
            </div>

            <!-- Body Clauses -->
            <div class="small lh-base mb-4" style="font-size: 0.8rem;">
              <p>
                This Agreement is entered into on <strong>${doc.start_date}</strong> between <strong>${this.escapeHtml(doc.landlord_name || doc.pg_name)}</strong> (Lessor) 
                and <strong>${this.escapeHtml(doc.resident_name)}</strong>, occupying Room <strong>${doc.room_number || "N/A"}</strong>, 
                Bed <strong>${doc.bed_number || "N/A"}</strong> (Lessee).
              </p>
              <h6 class="fw-bold mt-3 mb-1" style="font-size: 0.85rem;">1. DURATION & RENT</h6>
              <p>
                Duration is <strong>${doc.tenure_months || 11} calendar months</strong> from <strong>${doc.start_date}</strong> to <strong>${doc.end_date}</strong>. 
                Monthly rent is fixed at <strong>₹${Number(doc.monthly_rent || 0).toLocaleString()}</strong>, payable by the 5th of each month. 
                Refundable security deposit is <strong>₹${Number(doc.security_deposit || 0).toLocaleString()}</strong>.
              </p>
              <h6 class="fw-bold mt-3 mb-1" style="font-size: 0.85rem;">2. LOCK-IN & NOTICE PERIOD</h6>
              <p>
                Lock-in period is <strong>${doc.lock_in_period_months || 1} month(s)</strong>. Notice period for departure is <strong>${doc.notice_period_days || 30} days</strong>.
              </p>
              <h6 class="fw-bold mt-3 mb-1" style="font-size: 0.85rem;">3. UTILITIES & RULES</h6>
              <p>
                ${this.escapeHtml(doc.utility_terms || "Sub-meter electric billing at prescribed rates. Water & WiFi included.")}<br/>
                ${this.escapeHtml(doc.house_rules || "Zero tolerance for illicit activities. Quiet hours 10:30 PM - 6:00 AM.")}
              </p>
            </div>

            <!-- Signatures & Seal -->
            <div class="border border-2 p-3 rounded bg-light">
              <div class="row g-2" style="font-size: 0.78rem;">
                <div class="col-6 border-end">
                  <strong class="text-dark">Lessor / Manager:</strong> ${this.escapeHtml(doc.manager_signatory_name || "PG Manager")}<br/>
                  <span class="text-muted">Signed: ${doc.manager_signed_at ? new Date(doc.manager_signed_at).toLocaleString() : "Signed"}</span>
                </div>
                <div class="col-6">
                  <strong class="text-dark">Lessee / Resident:</strong> ${this.escapeHtml(doc.resident_signatory_name || doc.resident_name)}<br/>
                  <span class="${doc.resident_signed_at ? 'text-success' : 'text-danger'}">
                    ${doc.resident_signed_at ? `Signed on ${new Date(doc.resident_signed_at).toLocaleString()}` : 'Awaiting Resident Signature'}
                  </span>
                </div>
              </div>
              ${doc.digital_seal_hash ? `
                <div class="mt-2 pt-2 border-top d-flex justify-content-between align-items-center">
                  <div class="font-monospace small text-muted text-break" style="font-size: 0.7rem;">
                    SHA-256 SEAL: ${doc.digital_seal_hash}
                  </div>
                  <span class="badge bg-success text-white ms-2">AUTHENTICATED</span>
                </div>
              ` : ''}
            </div>
          </div>
        `;
      }

      const modalEl = document.getElementById("tenantViewAgreementModal");
      if (modalEl && window.bootstrap) {
        const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
        modal.show();
      }
    } catch (err) {
      this.showToast(err.message || "Failed to load agreement document.", "danger");
    }
  },

  openTenantUploadDocModal() {
    const form = document.getElementById("tenantUploadDocForm");
    if (form) form.reset();

    const modalEl = document.getElementById("tenantUploadDocModal");
    if (modalEl && window.bootstrap) {
      const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
      modal.show();
    }
  },

  async handleTenantUploadDoc(e) {
    e.preventDefault();
    const type = document.getElementById("t-doc-type").value;
    const title = document.getElementById("t-doc-title").value.trim();
    const number = document.getElementById("t-doc-number").value.trim();
    const file_url = document.getElementById("t-doc-file-url").value.trim();
    const notes = document.getElementById("t-doc-notes").value.trim();
    const btn = document.getElementById("btnSubmitTenantDoc");

    if (btn) btn.disabled = true;

    try {
      await this.apiRequest("/tenant/documents", {
        method: "POST",
        body: JSON.stringify({
          document_type: type,
          document_title: title,
          document_number: number || null,
          file_url,
          notes: notes || null
        })
      });

      this.showToast(`Document "${title}" uploaded to your vault successfully!`, "success");

      const modalEl = document.getElementById("tenantUploadDocModal");
      if (modalEl && window.bootstrap) {
        bootstrap.Modal.getInstance(modalEl)?.hide();
      }

      this.loadTenantAgreements();
    } catch (err) {
      this.showToast(err.message || "Failed to upload document.", "danger");
    } finally {
      if (btn) btn.disabled = false;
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

// Global helpers
window.loadTenantUtilities = () => TenantPortal.loadTenantUtilities();
window.loadTenantParcels = () => TenantPortal.loadTenantParcels();
window.loadTenantOnboarding = () => TenantPortal.loadTenantOnboarding();
window.loadTenantGatePasses = () => TenantPortal.loadGatePasses();
window.loadTenantAgreements = () => TenantPortal.loadTenantAgreements();

// Auto-initialize when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
  TenantPortal.init();
});


