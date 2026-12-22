/**
 * Simple Tenant Self-Service Portal
 */
const TenantApp = {
  profile: null,
  upiId: "",
  cmpModal: null,
  receiptModal: null,
  titles: {
    home: "Home",
    room: "My Room",
    rent: "My Rent",
    complaints: "Complaints",
    notices: "Notices",
    profile: "Profile",
  },

  tFetch(endpoint, options = {}) {
    return apiFetch(endpoint, {
      ...options,
      tokenKey: CONFIG.TENANT_TOKEN_KEY,
      skipAuthRedirect: true,
    });
  },

  getToken() {
    return localStorage.getItem(CONFIG.TENANT_TOKEN_KEY);
  },

  showLogin() {
    document.getElementById("tenantLoginView").classList.remove("d-none");
    document.getElementById("tenantAppView").classList.add("d-none");
  },

  showApp() {
    document.getElementById("tenantLoginView").classList.add("d-none");
    document.getElementById("tenantAppView").classList.remove("d-none");
  },

  init() {
    document.getElementById("tenantLoginForm").addEventListener("submit", (e) => this.login(e));
    document.getElementById("tLogoutBtn").addEventListener("click", () => this.logout());
    document.getElementById("tComplaintForm").addEventListener("submit", (e) => this.submitComplaint(e));
    document.getElementById("tChangePinForm").addEventListener("submit", (e) => this.changePin(e));

    document.querySelectorAll("[data-tsection]").forEach((btn) => {
      btn.addEventListener("click", () => this.goTo(btn.dataset.tsection));
    });

    const sidebar = document.getElementById("tSidebar");
    const backdrop = document.getElementById("tBackdrop");
    document.getElementById("tMenuBtn").addEventListener("click", () => {
      sidebar.classList.add("open");
      backdrop.classList.add("show");
    });
    backdrop.addEventListener("click", () => {
      sidebar.classList.remove("open");
      backdrop.classList.remove("show");
    });

    if (this.getToken()) {
      this.boot();
    } else {
      this.showLogin();
    }
  },

  async login(e) {
    e.preventDefault();
    const alertEl = document.getElementById("tLoginAlert");
    alertEl.classList.add("d-none");
    const btn = document.getElementById("tLoginBtn");
    btn.disabled = true;
    try {
      const data = await apiFetch("/tenant/login", {
        method: "POST",
        body: {
          phone: document.getElementById("tLoginPhone").value.trim(),
          pin: document.getElementById("tLoginPin").value.trim(),
        },
        skipAuthRedirect: true,
      });
      localStorage.setItem(CONFIG.TENANT_TOKEN_KEY, data.access_token);
      localStorage.setItem(CONFIG.TENANT_USER_KEY, JSON.stringify(data.tenant));
      await this.boot();
    } catch (err) {
      alertEl.textContent = err.message || "Invalid mobile number or PIN.";
      alertEl.classList.remove("d-none");
    } finally {
      btn.disabled = false;
    }
  },

  logout() {
    localStorage.removeItem(CONFIG.TENANT_TOKEN_KEY);
    localStorage.removeItem(CONFIG.TENANT_USER_KEY);
    this.profile = null;
    this.showLogin();
  },

  async boot() {
    try {
      this.profile = await this.tFetch("/tenant/me");
      document.getElementById("tHeaderName").textContent = this.profile.name;
      document.getElementById("tWelcomeName").textContent = this.profile.name;
      document.getElementById("tWelcomeSub").textContent =
        `${this.profile.pg_name} • Room ${this.profile.room_no}${this.profile.bed_no ? ` (${this.profile.bed_no})` : ""}`;
      this.showApp();
      await this.goTo("home");
    } catch (_) {
      this.logout();
    }
  },

  async goTo(section) {
    document.querySelectorAll("[id^='tsection-']").forEach((el) => el.classList.remove("active"));
    const target = document.getElementById(`tsection-${section}`);
    if (target) target.classList.add("active");
    document.querySelectorAll("[data-tsection]").forEach((b) => {
      b.classList.toggle("active", b.dataset.tsection === section);
    });
    document.getElementById("tPageTitle").textContent = this.titles[section] || "Home";
    document.getElementById("tSidebar").classList.remove("open");
    document.getElementById("tBackdrop").classList.remove("show");

    try {
      if (section === "home") await this.loadHome();
      else if (section === "room") await this.loadRoom();
      else if (section === "rent") await this.loadRent();
      else if (section === "complaints") await this.loadComplaints();
      else if (section === "notices") await this.loadNotices();
      else if (section === "profile") this.renderProfile();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async loadHome() {
    const [dues, complaints] = await Promise.all([
      this.tFetch("/tenant/dues"),
      this.tFetch("/tenant/complaints"),
    ]);
    const st = paymentStatusInfo(dues.status);
    document.getElementById("tHomeBalance").textContent = dues.balance_due > 0 ? formatINR(dues.balance_due) : "Paid";
    document.getElementById("tHomeRentStatus").innerHTML = `<span class="status-pill ${st.cls}">${st.label}</span> &bull; Due ${formatDate(dues.due_date)}`;
    document.getElementById("tHomeRoom").textContent = `Room ${this.profile.room_no}`;
    document.getElementById("tHomeBed").textContent = this.profile.bed_no || "-";
    const openCount = complaints.filter((c) => (c.status || "").toLowerCase() !== "resolved").length;
    document.getElementById("tHomeComplaints").textContent = openCount;
  },

  async loadRoom() {
    const r = await this.tFetch("/tenant/room");
    document.getElementById("tRoomDetails").innerHTML = `
      <div class="col-6 col-md-4"><span class="small text-muted d-block">PG Name</span><strong>${esc(r.pg_name)}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Room Number</span><strong>${esc(r.room_no)}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Bed</span><strong>${esc(r.bed_no || "-")}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Floor</span><strong>${esc(r.floor || "-")}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Sharing</span><strong>${r.sharing_type ? `${r.sharing_type}-Sharing` : "-"}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Joining Date</span><strong>${formatDate(r.joining_date)}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Monthly Rent</span><strong>${formatINR(r.monthly_rent)}</strong></div>
      <div class="col-6 col-md-4"><span class="small text-muted d-block">Security Deposit</span><strong>${formatINR(r.security_deposit)}</strong></div>
      <div class="col-12 col-md-4"><span class="small text-muted d-block">Address</span><strong>${esc([r.pg_address, r.pg_city].filter(Boolean).join(", ") || "-")}</strong></div>
    `;
  },

  async loadRent() {
    const [dues, payments] = await Promise.all([
      this.tFetch("/tenant/dues"),
      this.tFetch("/tenant/payments"),
    ]);
    const st = paymentStatusInfo(dues.status);
    this.upiId = dues.upi_id;
    document.getElementById("tRentMonth").textContent = dues.billing_month;
    document.getElementById("tRentBalance").textContent = dues.balance_due > 0 ? `${formatINR(dues.balance_due)} due` : "All Paid";
    document.getElementById("tRentBreakdown").textContent =
      `Monthly Rent: ${formatINR(dues.monthly_rent)} • Paid: ${formatINR(dues.amount_paid)} • Due Date: ${formatDate(dues.due_date)}`;
    document.getElementById("tRentBadge").innerHTML = `<span class="status-pill ${st.cls}">${st.label}</span>`;
    document.getElementById("tUpiId").textContent = dues.upi_id;

    const tbody = document.getElementById("tPaymentsBody");
    if (!payments.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state"><i class="bi bi-receipt"></i>No payments recorded yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = payments.map((p) => {
      const pst = paymentStatusInfo(p.payment_status);
      return `
        <tr>
          <td class="small fw-medium">${esc(p.receipt_number)}</td>
          <td class="small">${esc(p.billing_month)}</td>
          <td class="small">${formatDate(p.payment_date)}</td>
          <td class="small">${esc(p.payment_mode)}</td>
          <td class="fw-semibold">${formatINR(p.amount_paid)}</td>
          <td><span class="status-pill ${pst.cls}">${pst.label}</span></td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-primary py-0 px-2" onclick="TenantApp.showReceipt(${p.id})"><i class="bi bi-printer"></i></button>
          </td>
        </tr>
      `;
    }).join("");
  },

  copyUpi() {
    if (!this.upiId) return;
    navigator.clipboard?.writeText(this.upiId).then(() => showToast("UPI ID copied."));
  },

  async showReceipt(id) {
    if (!this.receiptModal) this.receiptModal = new bootstrap.Modal(document.getElementById("tReceiptModal"));
    const r = await this.tFetch(`/tenant/payments/${id}/receipt`);
    const st = paymentStatusInfo(r.status);
    document.getElementById("printableReceipt").innerHTML = `
      <div class="border rounded p-3">
        <div class="d-flex justify-content-between align-items-start border-bottom pb-2 mb-3">
          <div>
            <h5 class="fw-bold mb-0">${esc(r.property.name)}</h5>
            <div class="small text-muted">${esc([r.property.address, r.property.city].filter(Boolean).join(", "))}</div>
          </div>
          <div class="text-end">
            <div class="fw-bold small">${esc(r.receipt_number)}</div>
            <div class="small text-muted">${formatDate(r.payment_date)}</div>
            <span class="status-pill ${st.cls} mt-1">${st.label}</span>
          </div>
        </div>
        <div class="row g-2 small mb-3">
          <div class="col-6"><span class="text-muted d-block">Tenant</span><strong>${esc(r.customer.name)}</strong></div>
          <div class="col-6"><span class="text-muted d-block">Room / Bed</span><strong>Room ${esc(r.customer.room_no)}</strong> ${esc(r.customer.bed_no || "")}</div>
          <div class="col-6"><span class="text-muted d-block">Month</span><strong>${esc(r.billing_month)}</strong></div>
          <div class="col-6"><span class="text-muted d-block">Mode</span><strong>${esc(r.payment_mode)}</strong></div>
        </div>
        <table class="table table-sm mb-0">
          <tr><td>Total Due</td><td class="text-end">${formatINR(r.total_due)}</td></tr>
          <tr><td><strong>Amount Paid</strong></td><td class="text-end text-success"><strong>${formatINR(r.amount_paid)}</strong></td></tr>
          <tr><td>Balance Remaining</td><td class="text-end">${formatINR(r.balance_due)}</td></tr>
        </table>
      </div>
    `;
    this.receiptModal.show();
  },

  async loadComplaints() {
    const items = await this.tFetch("/tenant/complaints");
    const tbody = document.getElementById("tComplaintsBody");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state"><i class="bi bi-check2-circle"></i>No complaints raised yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = items.map((c) => {
      const st = complaintStatusInfo(c.status);
      return `
        <tr>
          <td class="small text-nowrap">${formatDate(c.created_at)}</td>
          <td>
            <div class="fw-medium">${esc(c.title)}</div>
            ${c.description ? `<div class="small text-muted">${esc(c.description)}</div>` : ""}
          </td>
          <td class="small">${esc(c.category)}</td>
          <td><span class="status-pill ${st.cls}">${st.label}</span></td>
          <td class="small text-muted">${esc(c.resolution_notes || "-")}</td>
        </tr>
      `;
    }).join("");
  },

  openComplaintModal() {
    if (!this.cmpModal) this.cmpModal = new bootstrap.Modal(document.getElementById("tComplaintModal"));
    document.getElementById("tComplaintForm").reset();
    this.cmpModal.show();
  },

  async submitComplaint(e) {
    e.preventDefault();
    try {
      await this.tFetch("/tenant/complaints", {
        method: "POST",
        body: {
          category: document.getElementById("tCmpCat").value,
          title: document.getElementById("tCmpTitle").value.trim(),
          description: document.getElementById("tCmpDesc").value.trim() || null,
          priority: "Medium",
        },
      });
      this.cmpModal.hide();
      showToast("Complaint submitted.");
      await this.goTo("complaints");
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async loadNotices() {
    const items = await this.tFetch("/tenant/notices");
    const container = document.getElementById("tNoticesList");
    if (!items.length) {
      container.innerHTML = `<div class="col-12"><div class="panel empty-state"><i class="bi bi-megaphone"></i>No notices right now.</div></div>`;
      return;
    }
    container.innerHTML = items.map((n) => `
      <div class="col-12 col-md-6">
        <div class="panel h-100">
          <div class="panel-body">
            <h3 class="h6 fw-bold mb-1">
              ${n.is_pinned ? `<i class="bi bi-pin-angle-fill text-primary me-1"></i>` : ""}${esc(n.title)}
            </h3>
            <span class="status-pill status-blue mb-2">${esc(n.category)}</span>
            <p class="small mb-2" style="white-space:pre-line;">${esc(n.message)}</p>
            <div class="small text-muted">${formatDate(n.created_at)}</div>
          </div>
        </div>
      </div>
    `).join("");
  },

  renderProfile() {
    const p = this.profile;
    document.getElementById("tProfileDetails").innerHTML = `
      <div class="mb-2"><span class="text-muted d-block">Name</span><strong>${esc(p.name)}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Mobile</span><strong>${esc(p.phone)}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Email</span><strong>${esc(p.email || "-")}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Room / Bed</span><strong>Room ${esc(p.room_no)} ${esc(p.bed_no || "")}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Joining Date</span><strong>${formatDate(p.joining_date)}</strong></div>
      <div class="mb-0"><span class="text-muted d-block">Status</span><span class="status-pill ${p.status === "active" ? "status-green" : "status-gray"}">${p.status === "active" ? "Active" : "Checked Out"}</span></div>
    `;
    document.getElementById("tOwnerContact").innerHTML = `
      <div class="mb-2"><span class="text-muted d-block">PG Property</span><strong>${esc(p.pg_name)}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Owner / Manager</span><strong>${esc(p.owner_name || "PG Owner")}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Contact Number</span><strong>${esc(p.pg_contact || "-")}</strong></div>
      <div class="mb-2"><span class="text-muted d-block">Email</span><strong>${esc(p.owner_email || "-")}</strong></div>
      <div class="mb-0"><span class="text-muted d-block">Address</span><strong>${esc([p.pg_address, p.pg_city].filter(Boolean).join(", ") || "-")}</strong></div>
    `;
  },

  async changePin(e) {
    e.preventDefault();
    try {
      await this.tFetch("/tenant/change-pin", {
        method: "PUT",
        body: {
          old_pin: document.getElementById("tOldPin").value.trim(),
          new_pin: document.getElementById("tNewPin").value.trim(),
        },
      });
      e.target.reset();
      showToast("PIN updated successfully.");
    } catch (err) {
      showToast(err.message, "danger");
    }
  },
};

document.addEventListener("DOMContentLoaded", () => TenantApp.init());
