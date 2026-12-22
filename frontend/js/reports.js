/**
 * Owner App Controller & Dashboard Loader
 */
const App = {
  titles: {
    dashboard: "Dashboard",
    tenants: "Tenants",
    rooms: "Rooms & Beds",
    payments: "Rent & Payments",
    expenses: "Expenses",
    complaints: "Complaints",
    notices: "Notices",
    settings: "Settings",
  },

  async init() {
    if (!Auth.requireAuth()) return;

    const user = Auth.getUser();
    if (user) {
      document.getElementById("topbarUser").textContent = user.username || "Owner";
      document.getElementById("profileUsername").textContent = user.username || "-";
      document.getElementById("profileEmail").textContent = user.email || "-";
    }

    const month = currentMonth();
    document.getElementById("dashMonthFilter").value = month;
    document.getElementById("payMonthFilter").value = month;
    document.getElementById("expMonthFilter").value = month;

    // Sidebar navigation
    document.querySelectorAll(".sidebar-link[data-section]").forEach((btn) => {
      btn.addEventListener("click", () => this.goTo(btn.dataset.section));
    });

    // Mobile drawer
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    document.getElementById("mobileMenuBtn").addEventListener("click", () => {
      sidebar.classList.add("open");
      backdrop.classList.add("show");
    });
    backdrop.addEventListener("click", () => this.closeMobileNav());

    document.getElementById("sidebarLogoutBtn").addEventListener("click", () => Auth.logout());
    document.getElementById("dashPgFilter").addEventListener("change", () => this.loadDashboard());
    document.getElementById("dashMonthFilter").addEventListener("change", () => this.loadDashboard());

    // Initialize modules
    PGs.init();
    Tenants.init();
    Rooms.init();
    Payments.init();
    Expenses.init();
    Complaints.init();
    Notices.init();

    try {
      await PGs.load();
      await this.loadDashboard();
    } catch (err) {
      showToast(err.message || "Failed to load data.", "danger");
    }
  },

  closeMobileNav() {
    document.getElementById("appSidebar").classList.remove("open");
    document.getElementById("sidebarBackdrop").classList.remove("show");
  },

  async goTo(section) {
    document.querySelectorAll(".section-view").forEach((s) => s.classList.remove("active"));
    const target = document.getElementById(`section-${section}`);
    if (target) target.classList.add("active");

    document.querySelectorAll(".sidebar-link[data-section]").forEach((b) => {
      b.classList.toggle("active", b.dataset.section === section);
    });
    document.getElementById("pageTitle").textContent = this.titles[section] || "Dashboard";
    this.closeMobileNav();

    try {
      if (section === "dashboard") await this.loadDashboard();
      else if (section === "tenants") await Tenants.load();
      else if (section === "rooms") await Rooms.load();
      else if (section === "payments") await Payments.load();
      else if (section === "expenses") await Expenses.load();
      else if (section === "complaints") await Complaints.load();
      else if (section === "notices") await Notices.load();
      else if (section === "settings") await PGs.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async loadDashboard() {
    const pgId = document.getElementById("dashPgFilter").value;
    const month = document.getElementById("dashMonthFilter").value || currentMonth();
    const params = new URLSearchParams({ billing_month: month });
    if (pgId) params.set("pg_id", pgId);

    const data = await apiFetch(`/reports/overview?${params.toString()}`);
    document.getElementById("statRooms").textContent = data.rooms?.total_rooms ?? 0;
    document.getElementById("statBeds").textContent = data.rooms?.total_beds ?? 0;
    document.getElementById("statOccupied").textContent = data.rooms?.occupied_beds ?? 0;
    document.getElementById("statAvailable").textContent = data.rooms?.available_beds ?? 0;
    document.getElementById("statCollected").textContent = formatINR(data.financials?.collected_this_month);
    document.getElementById("statCollectedSub").textContent = `Expected: ${formatINR(data.financials?.expected_monthly_rent)}`;
    document.getElementById("statPending").textContent = formatINR(data.financials?.pending_this_month);
    document.getElementById("statComplaints").textContent = data.complaints?.pending ?? 0;

    const tbody = document.getElementById("dashRecentPayments");
    const recents = data.recent_payments || [];
    if (!recents.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No payments recorded yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = recents.map((p) => {
      const st = paymentStatusInfo(p.status);
      return `
        <tr>
          <td class="small fw-medium">${esc(p.receipt_number)}</td>
          <td>${esc(p.resident_name)}</td>
          <td class="small text-muted">${esc(p.room_no || "-")}</td>
          <td class="small">${formatDate(p.payment_date)}</td>
          <td class="small">${esc(p.payment_mode)}</td>
          <td class="fw-semibold">${formatINR(p.amount)}</td>
          <td><span class="status-pill ${st.cls}">${st.label}</span></td>
        </tr>
      `;
    }).join("");
  },

  async openAddTenant() {
    await this.goTo("tenants");
    Tenants.openModal();
  },

  async openRecordPayment() {
    await this.goTo("payments");
    Payments.openModal();
  },

  async openAddExpense() {
    await this.goTo("expenses");
    Expenses.openModal();
  },

  async openAddNotice() {
    await this.goTo("notices");
    Notices.openModal();
  },
};

document.addEventListener("DOMContentLoaded", () => App.init());
