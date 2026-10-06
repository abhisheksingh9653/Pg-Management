/**
 * Daily Mess & Meal Attendance Tracker, Weekly Menu Planner & Resident Meal Leave Desk
 * Connects with /api/mess endpoints:
 * - Real-time statistics (headcounts, active leaves, monthly rebate savings)
 * - Caretaker meal attendance roster & batch punches
 * - 7-day weekly menu schedule planner
 * - Resident leave approval & automated mess rebate calculator
 * - Printable daily kitchen preparation sheet
 */

const MessManager = {
  currentPgId: "",
  currentDate: new Date().toISOString().split("T")[0],
  currentMealFilter: "All",
  currentMenuDay: "Monday",
  
  stats: null,
  headcountData: null,
  weeklyMenu: [],
  leaves: [],
  pgList: [],

  modals: {
    addMenu: null,
    kitchenSheet: null,
    editLeave: null,
    addLeave: null,
  },

  init() {
    const addMenuEl = document.getElementById("addMenuModal");
    const kitchenSheetEl = document.getElementById("kitchenSheetModal");
    const editLeaveEl = document.getElementById("editLeaveModal");
    const addLeaveEl = document.getElementById("addLeaveModal");

    if (addMenuEl && window.bootstrap) {
      this.modals.addMenu = new bootstrap.Modal(addMenuEl);
    }
    if (kitchenSheetEl && window.bootstrap) {
      this.modals.kitchenSheet = new bootstrap.Modal(kitchenSheetEl);
    }
    if (editLeaveEl && window.bootstrap) {
      this.modals.editLeave = new bootstrap.Modal(editLeaveEl);
    }
    if (addLeaveEl && window.bootstrap) {
      this.modals.addLeave = new bootstrap.Modal(addLeaveEl);
    }

    this.bindEvents();
    this.initDefaultDate();
    this.loadPGs();
  },

  initDefaultDate() {
    const today = new Date().toISOString().split("T")[0];
    this.currentDate = today;
    const dateInput = document.getElementById("messDateFilter");
    if (dateInput) {
      dateInput.value = today;
    }
    
    // Set current day of week for menu tab
    const days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const todayDay = days[new Date().getDay()];
    this.currentMenuDay = todayDay;
  },

  bindEvents() {
    // PG Filter
    const pgFilter = document.getElementById("messPgFilter");
    if (pgFilter) {
      pgFilter.addEventListener("change", (e) => {
        this.currentPgId = e.target.value;
        this.refreshAll();
      });
    }

    // Date Filter
    const dateFilter = document.getElementById("messDateFilter");
    if (dateFilter) {
      dateFilter.addEventListener("change", (e) => {
        this.currentDate = e.target.value || new Date().toISOString().split("T")[0];
        this.loadStats();
        this.loadHeadcount();
      });
    }

    // Today Quick Button
    const todayBtn = document.getElementById("messDateTodayBtn");
    if (todayBtn) {
      todayBtn.addEventListener("click", () => {
        const today = new Date().toISOString().split("T")[0];
        this.currentDate = today;
        if (dateFilter) dateFilter.value = today;
        this.loadStats();
        this.loadHeadcount();
      });
    }

    // Meal Filter Buttons
    document.querySelectorAll(".mess-meal-filter-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        document.querySelectorAll(".mess-meal-filter-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        this.currentMealFilter = btn.getAttribute("data-meal") || "All";
        this.loadHeadcount();
      });
    });

    // Menu Day Tabs
    document.querySelectorAll(".mess-day-tab-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        document.querySelectorAll(".mess-day-tab-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        this.currentMenuDay = btn.getAttribute("data-day") || "Monday";
        this.renderMenuForDay(this.currentMenuDay);
      });
    });

    // Add Menu Form Submit
    const addMenuForm = document.getElementById("addMenuForm");
    if (addMenuForm) {
      addMenuForm.addEventListener("submit", (e) => this.handleSaveMenu(e));
    }

    // Edit Leave Form Submit
    const editLeaveForm = document.getElementById("editLeaveForm");
    if (editLeaveForm) {
      editLeaveForm.addEventListener("submit", (e) => this.handleSaveLeaveStatus(e));
    }

    // Add Leave Form Submit (Admin creating on behalf of resident)
    const addLeaveForm = document.getElementById("addLeaveForm");
    if (addLeaveForm) {
      addLeaveForm.addEventListener("submit", (e) => this.handleCreateLeave(e));
    }

    // Tab activation listener to refresh on tab show
    const messTabBtn = document.getElementById("nav-mess-tab");
    if (messTabBtn) {
      messTabBtn.addEventListener("shown.bs.tab", () => {
        if (!this.pgList.length) {
          this.loadPGs();
        } else {
          this.refreshAll();
        }
      });
    }
  },

  async loadPGs() {
    try {
      const pgs = await apiFetch("/pgs");
      this.pgList = pgs || [];
      
      const filterSelect = document.getElementById("messPgFilter");
      const menuPgSelect = document.getElementById("addMenuPg");
      const leavePgSelect = document.getElementById("addLeavePg");

      if (filterSelect) {
        filterSelect.innerHTML = `<option value="">All Managed PGs (${this.pgList.length})</option>` +
          this.pgList.map(pg => `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`).join("");
      }

      if (menuPgSelect) {
        menuPgSelect.innerHTML = this.pgList.map(pg => `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`).join("");
      }

      if (leavePgSelect) {
        leavePgSelect.innerHTML = `<option value="">Select Property...</option>` +
          this.pgList.map(pg => `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`).join("");
      }

      // If we have at least one PG, select it by default for better focus
      if (this.pgList.length > 0 && !this.currentPgId) {
        this.currentPgId = String(this.pgList[0].id);
        if (filterSelect) filterSelect.value = this.currentPgId;
      }

      this.refreshAll();
    } catch (err) {
      console.error("[Mess] Failed to load PGs:", err);
    }
  },

  refreshAll() {
    this.loadStats();
    this.loadHeadcount();
    this.loadWeeklyMenu();
    this.loadLeaves();
  },

  async loadStats() {
    try {
      let url = `/mess/stats?date=${this.currentDate}`;
      if (this.currentPgId) url += `&pg_id=${this.currentPgId}`;
      const stats = await apiFetch(url);
      this.stats = stats;

      const breakfastEl = document.getElementById("messStatBreakfast");
      const lunchEl = document.getElementById("messStatLunch");
      const dinnerEl = document.getElementById("messStatDinner");
      const leavesEl = document.getElementById("messStatLeaves");
      const rebatesEl = document.getElementById("messStatRebates");

      if (breakfastEl) {
        breakfastEl.textContent = `${stats.breakfast_headcount} / ${stats.total_active_residents}`;
      }
      if (lunchEl) {
        lunchEl.textContent = `${stats.lunch_headcount} / ${stats.total_active_residents}`;
      }
      if (dinnerEl) {
        dinnerEl.textContent = `${stats.dinner_headcount} / ${stats.total_active_residents}`;
      }
      if (leavesEl) {
        leavesEl.textContent = stats.active_leaves_today;
        const badge = document.getElementById("messLeavesNavBadge");
        if (badge) {
          if (stats.pending_leave_requests > 0) {
            badge.textContent = `${stats.pending_leave_requests} pending`;
            badge.classList.remove("d-none");
          } else {
            badge.classList.add("d-none");
          }
        }
      }
      if (rebatesEl) {
        rebatesEl.textContent = `₹${Number(stats.total_rebate_estimated || 0).toLocaleString("en-IN")}`;
      }
    } catch (err) {
      console.error("[Mess] Error loading stats:", err);
    }
  },

  async loadHeadcount() {
    const tbody = document.getElementById("messAttendanceTableBody");
    const loading = document.getElementById("messAttendanceLoading");
    const empty = document.getElementById("messAttendanceEmpty");

    if (tbody) tbody.innerHTML = "";
    if (loading) loading.classList.remove("d-none");
    if (empty) empty.classList.add("d-none");

    try {
      let url = `/mess/headcount?date=${this.currentDate}`;
      if (this.currentPgId) url += `&pg_id=${this.currentPgId}`;
      if (this.currentMealFilter && this.currentMealFilter !== "All") {
        url += `&meal_type=${this.currentMealFilter}`;
      }

      const data = await apiFetch(url);
      this.headcountData = data;

      if (loading) loading.classList.add("d-none");

      if (!data.residents || data.residents.length === 0) {
        if (empty) empty.classList.remove("d-none");
        return;
      }

      this.renderAttendanceTable(data.residents);
    } catch (err) {
      console.error("[Mess] Error loading headcount:", err);
      if (loading) loading.classList.add("d-none");
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-2"></i>Failed to load headcount records: ${this.escapeHtml(err.message)}</td></tr>`;
      }
    }
  },

  renderAttendanceTable(residents) {
    const tbody = document.getElementById("messAttendanceTableBody");
    if (!tbody) return;

    tbody.innerHTML = residents.map((r, idx) => {
      const bStatus = r.meals.Breakfast || "Attended";
      const lStatus = r.meals.Lunch || "Attended";
      const dStatus = r.meals.Dinner || "Attended";

      return `
        <tr class="align-middle">
          <td class="text-center text-muted small">${idx + 1}</td>
          <td>
            <div class="fw-bold text-dark">${this.escapeHtml(r.customer_name)}</div>
            <div class="text-muted small">${this.escapeHtml(r.phone || "-")}</div>
          </td>
          <td>
            <span class="badge bg-light text-dark border">Room ${this.escapeHtml(r.room_no)}</span>
            <span class="text-secondary small ms-1">${this.escapeHtml(r.bed_no || "")}</span>
          </td>
          <td>
            <span class="small text-muted">${this.escapeHtml(r.pg_name)}</span>
          </td>
          <!-- Breakfast -->
          <td>
            ${this.renderMealToggleButtons(r.customer_id, "Breakfast", bStatus, r.is_on_leave)}
          </td>
          <!-- Lunch -->
          <td>
            ${this.renderMealToggleButtons(r.customer_id, "Lunch", lStatus, r.is_on_leave)}
          </td>
          <!-- Dinner -->
          <td>
            ${this.renderMealToggleButtons(r.customer_id, "Dinner", dStatus, r.is_on_leave)}
          </td>
        </tr>
      `;
    }).join("");
  },

  renderMealToggleButtons(customerId, mealType, status, isOnLeave) {
    if (isOnLeave) {
      return `<span class="badge bg-info-subtle text-info border border-info-subtle px-2 py-1"><i class="bi bi-airplane-fill me-1"></i>On Leave</span>`;
    }

    const isAttended = status === "Attended";
    const isSkipped = status === "Skipped";

    return `
      <div class="btn-group btn-group-sm" role="group">
        <button
          type="button"
          class="btn ${isAttended ? 'btn-success' : 'btn-outline-secondary'} py-0 px-2 fw-semibold"
          style="font-size: 0.75rem;"
          onclick="MessManager.markSingleAttendance(${customerId}, '${mealType}', 'Attended')"
          title="Mark Present"
        >
          <i class="bi bi-check-lg"></i> ${isAttended ? 'Present' : 'P'}
        </button>
        <button
          type="button"
          class="btn ${isSkipped ? 'btn-warning text-dark' : 'btn-outline-secondary'} py-0 px-2 fw-semibold"
          style="font-size: 0.75rem;"
          onclick="MessManager.markSingleAttendance(${customerId}, '${mealType}', 'Skipped')"
          title="Mark Skipped"
        >
          <i class="bi bi-x-lg"></i> ${isSkipped ? 'Skip' : 'S'}
        </button>
      </div>
    `;
  },

  async markSingleAttendance(customerId, mealType, status) {
    if (!this.currentPgId) {
      // Find PG ID from headcount data
      const resident = this.headcountData?.residents?.find(r => r.customer_id === customerId);
      if (!resident) {
        this.showToast("Please select a specific PG property first.", "warning");
        return;
      }
    }

    try {
      // Use the resident's pg_id or currentPgId
      const resident = this.headcountData?.residents?.find(r => r.customer_id === customerId);
      const pgId = resident ? (resident.pg_id || this.currentPgId) : this.currentPgId;

      const payload = {
        pg_id: parseInt(pgId),
        date: this.currentDate,
        meal_type: mealType,
        attendances: [
          {
            customer_id: customerId,
            status: status,
            notes: `Marked by Caretaker on ${new Date().toLocaleTimeString()}`
          }
        ]
      };

      await apiFetch("/mess/attendance/mark", {
        method: "POST",
        body: JSON.stringify(payload)
      });

      this.showToast(`Updated ${mealType} attendance to ${status}!`, "success");
      // Update local data and re-render without full spinner
      if (this.headcountData?.residents) {
        const target = this.headcountData.residents.find(r => r.customer_id === customerId);
        if (target) {
          target.meals[mealType] = status;
          this.renderAttendanceTable(this.headcountData.residents);
        }
      }
      this.loadStats();
    } catch (err) {
      console.error("[Mess] Failed to mark attendance:", err);
      this.showToast("Failed to mark attendance: " + err.message, "danger");
    }
  },

  async markAllAttendedForMeal(mealType) {
    if (!this.headcountData?.residents || this.headcountData.residents.length === 0) {
      this.showToast("No residents available to punch.", "warning");
      return;
    }

    const pgId = this.currentPgId || this.headcountData.residents[0].pg_id;
    if (!pgId) {
      this.showToast("Please select a PG property filter.", "warning");
      return;
    }

    const nonLeaveResidents = this.headcountData.residents.filter(r => !r.is_on_leave);
    if (nonLeaveResidents.length === 0) {
      this.showToast("All residents are on leave today.", "info");
      return;
    }

    try {
      const payload = {
        pg_id: parseInt(pgId),
        date: this.currentDate,
        meal_type: mealType,
        attendances: nonLeaveResidents.map(r => ({
          customer_id: r.customer_id,
          status: "Attended",
          notes: "Batch marked present"
        }))
      };

      await apiFetch("/mess/attendance/mark", {
        method: "POST",
        body: JSON.stringify(payload)
      });

      this.showToast(`All ${nonLeaveResidents.length} residents marked Present for ${mealType}!`, "success");
      this.loadHeadcount();
      this.loadStats();
    } catch (err) {
      console.error("[Mess] Error in batch mark:", err);
      this.showToast("Batch punch failed: " + err.message, "danger");
    }
  },

  // -------------------------------------------------------------
  // WEEKLY MENU PLANNER
  // -------------------------------------------------------------

  async loadWeeklyMenu() {
    try {
      let url = "/mess/menu";
      if (this.currentPgId) url += `?pg_id=${this.currentPgId}`;

      const res = await apiFetch(url);
      this.weeklyMenu = res.days || [];
      this.renderMenuForDay(this.currentMenuDay);
    } catch (err) {
      console.error("[Mess] Error loading weekly menu:", err);
    }
  },

  renderMenuForDay(dayName) {
    const container = document.getElementById("messDayMenuCards");
    if (!container) return;

    const dayObj = this.weeklyMenu.find(d => d.day.toLowerCase() === dayName.toLowerCase());
    const meals = dayObj ? dayObj.meals : [];

    if (!meals || meals.length === 0) {
      container.innerHTML = `
        <div class="col-12 text-center py-5">
          <div class="text-muted mb-2"><i class="bi bi-journal-x fs-1 text-secondary opacity-50"></i></div>
          <h6 class="fw-semibold text-secondary">No Menu Planned for ${this.escapeHtml(dayName)}</h6>
          <p class="text-muted small mb-3">Add breakfast, lunch, or dinner recipes for this day.</p>
          <button class="btn btn-outline-primary btn-sm rounded-pill px-3" onclick="MessManager.openAddMenuModal('${this.escapeHtml(dayName)}')">
            <i class="bi bi-plus-circle me-1"></i>Add ${this.escapeHtml(dayName)} Menu Item
          </button>
        </div>
      `;
      return;
    }

    // Sort order: Breakfast, Lunch, Snacks, Dinner
    const order = { "Breakfast": 1, "Lunch": 2, "Snacks": 3, "Dinner": 4 };
    meals.sort((a, b) => (order[a.meal_type] || 5) - (order[b.meal_type] || 5));

    container.innerHTML = meals.map(m => {
      const dietaryBadge = m.dietary_type === "Non-Veg"
        ? `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-circle-fill fs-8 me-1 text-danger"></i>Non-Veg</span>`
        : m.dietary_type === "Egg"
        ? `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-egg-fill me-1"></i>Egg</span>`
        : `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-record-circle me-1"></i>Pure Veg</span>`;

      const specialBadge = m.is_special
        ? `<span class="badge bg-primary rounded-pill ms-1"><i class="bi bi-stars me-1"></i>Special Feast</span>`
        : "";

      return `
        <div class="col-md-6 col-xl-3">
          <div class="card border-0 shadow-sm rounded-4 h-100 bg-white hover-shadow transition">
            <div class="card-header bg-white border-bottom py-3 d-flex align-items-center justify-content-between">
              <div>
                <span class="badge bg-secondary-subtle text-secondary fw-semibold">${this.escapeHtml(m.meal_type)}</span>
                ${specialBadge}
              </div>
              <button class="btn btn-outline-danger btn-sm p-1 rounded-circle" style="width: 28px; height: 28px;" onclick="MessManager.deleteMenuItem(${m.id})" title="Delete recipe">
                <i class="bi bi-trash" style="font-size: 0.8rem;"></i>
              </button>
            </div>
            <div class="card-body p-3">
              <div class="d-flex align-items-center justify-content-between mb-2">
                <h6 class="fw-bold mb-0 text-dark">${this.escapeHtml(m.title)}</h6>
                <div>${dietaryBadge}</div>
              </div>
              <p class="text-secondary small mb-3" style="min-height: 48px;">
                ${this.escapeHtml(m.items_description || "Delicious PG mess prepared meal")}
              </p>
              <div class="d-flex align-items-center text-muted small border-top pt-2">
                <i class="bi bi-clock me-1 text-primary"></i>
                <span>${this.escapeHtml(m.timings || "Meal Slot")}</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }).join("");
  },

  openAddMenuModal(preselectedDay = "Monday") {
    const form = document.getElementById("addMenuForm");
    if (form) form.reset();

    const daySelect = document.getElementById("addMenuDay");
    if (daySelect && preselectedDay) {
      daySelect.value = preselectedDay;
    }

    const pgSelect = document.getElementById("addMenuPg");
    if (pgSelect && this.currentPgId) {
      pgSelect.value = this.currentPgId;
    }

    if (this.modals.addMenu) {
      this.modals.addMenu.show();
    }
  },

  async handleSaveMenu(e) {
    e.preventDefault();
    const pgId = document.getElementById("addMenuPg").value;
    const day = document.getElementById("addMenuDay").value;
    const mealType = document.getElementById("addMenuMealType").value;
    const title = document.getElementById("addMenuTitle").value.trim();
    const items = document.getElementById("addMenuItems").value.trim();
    const dietary = document.getElementById("addMenuDietary").value;
    const isSpecial = document.getElementById("addMenuSpecial").checked;
    const timings = document.getElementById("addMenuTimings").value.trim();

    const submitBtn = document.getElementById("addMenuSubmitBtn");
    if (submitBtn) submitBtn.disabled = true;

    try {
      const payload = {
        pg_id: parseInt(pgId),
        day_of_week: day,
        meal_type: mealType,
        title: title,
        items_description: items,
        dietary_type: dietary,
        is_special: isSpecial,
        timings: timings || null
      };

      await apiFetch("/mess/menu", {
        method: "POST",
        body: JSON.stringify(payload)
      });

      this.showToast(`Saved ${mealType} for ${day}!`, "success");
      if (this.modals.addMenu) this.modals.addMenu.hide();
      this.currentMenuDay = day;
      
      // Update day tabs
      document.querySelectorAll(".mess-day-tab-btn").forEach((b) => {
        if (b.getAttribute("data-day") === day) b.classList.add("active");
        else b.classList.remove("active");
      });

      this.loadWeeklyMenu();
    } catch (err) {
      console.error("[Mess] Failed to save menu:", err);
      this.showToast("Failed to save menu: " + err.message, "danger");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async deleteMenuItem(menuId) {
    if (!confirm("Are you sure you want to remove this meal item from the schedule?")) return;

    try {
      await apiFetch(`/mess/menu/${menuId}`, { method: "DELETE" });
      this.showToast("Menu item removed.", "info");
      this.loadWeeklyMenu();
    } catch (err) {
      console.error("[Mess] Failed to delete menu item:", err);
      this.showToast("Failed to delete menu item: " + err.message, "danger");
    }
  },

  // -------------------------------------------------------------
  // MEAL LEAVES & REBATE DESK
  // -------------------------------------------------------------

  async loadLeaves() {
    const tbody = document.getElementById("messLeavesTableBody");
    const loading = document.getElementById("messLeavesLoading");
    const empty = document.getElementById("messLeavesEmpty");

    if (tbody) tbody.innerHTML = "";
    if (loading) loading.classList.remove("d-none");
    if (empty) empty.classList.add("d-none");

    try {
      let url = "/mess/leaves";
      if (this.currentPgId) url += `?pg_id=${this.currentPgId}`;

      const leaves = await apiFetch(url);
      this.leaves = leaves || [];

      if (loading) loading.classList.add("d-none");

      if (this.leaves.length === 0) {
        if (empty) empty.classList.remove("d-none");
        return;
      }

      this.renderLeavesTable(this.leaves);
    } catch (err) {
      console.error("[Mess] Error loading leaves:", err);
      if (loading) loading.classList.add("d-none");
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-2"></i>Failed to load meal leaves: ${this.escapeHtml(err.message)}</td></tr>`;
      }
    }
  },

  renderLeavesTable(leaves) {
    const tbody = document.getElementById("messLeavesTableBody");
    if (!tbody) return;

    tbody.innerHTML = leaves.map((l, idx) => {
      const statusBadge = l.status === "Approved"
        ? `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-check-circle me-1"></i>Approved</span>`
        : l.status === "Pending"
        ? `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle"><i class="bi bi-clock me-1"></i>Pending</span>`
        : l.status === "Rejected"
        ? `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-x-circle me-1"></i>Rejected</span>`
        : `<span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle">${this.escapeHtml(l.status)}</span>`;

      const rebateText = l.rebate_eligible
        ? `<div class="fw-bold text-success">₹${Number(l.total_rebate_amount).toLocaleString("en-IN")}</div>
           <div class="text-muted" style="font-size: 0.72rem;">${l.total_days} days @ ₹${l.rebate_amount_per_day}/d</div>`
        : `<span class="text-muted small">&lt;3 days (No rebate)</span>`;

      const creditBadge = l.is_rebate_credited
        ? `<span class="badge bg-primary-subtle text-primary border border-primary-subtle rounded-pill">Credited to Bill</span>`
        : (l.status === "Approved" && l.rebate_eligible)
        ? `<button class="btn btn-outline-primary btn-sm py-0 px-2" style="font-size: 0.75rem;" onclick="MessManager.markRebateCredited(${l.id})">Mark Credited</button>`
        : `<span class="text-muted" style="font-size: 0.72rem;">-</span>`;

      return `
        <tr class="align-middle">
          <td class="text-center text-muted small">${idx + 1}</td>
          <td>
            <div class="fw-bold text-dark">${this.escapeHtml(l.customer_name)}</div>
            <div class="text-muted small">Room ${this.escapeHtml(l.room_no)}</div>
          </td>
          <td>
            <div class="small fw-semibold text-dark">${this.formatDate(l.start_date)} to ${this.formatDate(l.end_date)}</div>
            <span class="badge bg-light text-secondary border">${l.total_days} Days</span>
          </td>
          <td>
            <span class="badge bg-secondary-subtle text-secondary">${this.escapeHtml(l.meals_affected)}</span>
          </td>
          <td>
            <div class="text-secondary small" style="max-width: 180px;">${this.escapeHtml(l.reason || "-")}</div>
          </td>
          <td>
            ${rebateText}
          </td>
          <td>
            ${statusBadge}
            <div class="mt-1">${creditBadge}</div>
          </td>
          <td class="text-end">
            <button class="btn btn-outline-secondary btn-sm rounded-pill px-3" onclick="MessManager.openEditLeaveModal(${l.id})">
              <i class="bi bi-pencil-square me-1"></i>Review
            </button>
          </td>
        </tr>
      `;
    }).join("");
  },

  openEditLeaveModal(leaveId) {
    const leave = this.leaves.find(l => l.id === leaveId);
    if (!leave) return;

    document.getElementById("editLeaveId").value = leave.id;
    document.getElementById("editLeaveTenantName").textContent = leave.customer_name;
    document.getElementById("editLeaveDates").textContent = `${this.formatDate(leave.start_date)} - ${this.formatDate(leave.end_date)} (${leave.total_days} Days)`;
    document.getElementById("editLeaveReason").textContent = leave.reason || "None specified";
    
    document.getElementById("editLeaveStatus").value = leave.status;
    document.getElementById("editLeaveRebateEligible").checked = !!leave.rebate_eligible;
    document.getElementById("editLeaveRate").value = leave.rebate_amount_per_day || 100;
    document.getElementById("editLeaveNotes").value = leave.admin_notes || "";

    if (this.modals.editLeave) {
      this.modals.editLeave.show();
    }
  },

  async handleSaveLeaveStatus(e) {
    e.preventDefault();
    const leaveId = document.getElementById("editLeaveId").value;
    const status = document.getElementById("editLeaveStatus").value;
    const rebateEligible = document.getElementById("editLeaveRebateEligible").checked;
    const rate = parseFloat(document.getElementById("editLeaveRate").value) || 100;
    const notes = document.getElementById("editLeaveNotes").value.trim();

    const submitBtn = document.getElementById("editLeaveSubmitBtn");
    if (submitBtn) submitBtn.disabled = true;

    try {
      const payload = {
        status: status,
        rebate_eligible: rebateEligible,
        rebate_amount_per_day: rate,
        admin_notes: notes || null
      };

      await apiFetch(`/mess/leaves/${leaveId}`, {
        method: "PUT",
        body: JSON.stringify(payload)
      });

      this.showToast(`Leave status updated to ${status}!`, "success");
      if (this.modals.editLeave) this.modals.editLeave.hide();
      this.loadLeaves();
      this.loadStats();
      this.loadHeadcount();
    } catch (err) {
      console.error("[Mess] Failed to update leave:", err);
      this.showToast("Failed to update leave: " + err.message, "danger");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async markRebateCredited(leaveId) {
    try {
      await apiFetch(`/mess/leaves/${leaveId}`, {
        method: "PUT",
        body: JSON.stringify({ is_rebate_credited: true, admin_notes: "Rebate credited to tenant billing" })
      });

      this.showToast("Rebate marked as credited to resident ledger!", "success");
      this.loadLeaves();
    } catch (err) {
      console.error("[Mess] Failed to mark rebate credited:", err);
      this.showToast("Failed: " + err.message, "danger");
    }
  },

  openAddLeaveModal() {
    const form = document.getElementById("addLeaveForm");
    if (form) form.reset();

    const pgSelect = document.getElementById("addLeavePg");
    if (pgSelect && this.currentPgId) {
      pgSelect.value = this.currentPgId;
      this.handleLeavePgChange();
    }

    // Set default dates
    const today = new Date().toISOString().split("T")[0];
    const tomorrow = new Date(Date.now() + 86400000).toISOString().split("T")[0];
    const end = new Date(Date.now() + 4 * 86400000).toISOString().split("T")[0];

    const startInput = document.getElementById("addLeaveStart");
    const endInput = document.getElementById("addLeaveEnd");
    if (startInput) startInput.value = tomorrow;
    if (endInput) endInput.value = end;

    if (this.modals.addLeave) {
      this.modals.addLeave.show();
    }
  },

  async handleLeavePgChange() {
    const pgId = document.getElementById("addLeavePg").value;
    const residentSelect = document.getElementById("addLeaveResident");
    if (!residentSelect) return;

    if (!pgId) {
      residentSelect.innerHTML = `<option value="">Select a property first...</option>`;
      return;
    }

    try {
      const customers = await apiFetch(`/customers?pg_id=${pgId}`);
      residentSelect.innerHTML = `<option value="">Select Resident...</option>` +
        customers.map(c => `<option value="${c.id}">${this.escapeHtml(c.name)} (Room ${this.escapeHtml(c.room_no)})</option>`).join("");
    } catch (err) {
      console.error("[Mess] Error fetching customers for leave:", err);
    }
  },

  async handleCreateLeave(e) {
    e.preventDefault();
    const pgId = document.getElementById("addLeavePg").value;
    const customerId = document.getElementById("addLeaveResident").value;
    const startDate = document.getElementById("addLeaveStart").value;
    const endDate = document.getElementById("addLeaveEnd").value;
    const meals = document.getElementById("addLeaveMeals").value;
    const reason = document.getElementById("addLeaveReason").value.trim();
    const rate = parseFloat(document.getElementById("addLeaveRate").value) || 100;

    const submitBtn = document.getElementById("addLeaveSubmitBtn");
    if (submitBtn) submitBtn.disabled = true;

    try {
      const payload = {
        pg_id: parseInt(pgId),
        customer_id: parseInt(customerId),
        start_date: startDate,
        end_date: endDate,
        meals_affected: meals,
        reason: reason || null,
        rebate_amount_per_day: rate
      };

      await apiFetch("/mess/leaves", {
        method: "POST",
        body: JSON.stringify(payload)
      });

      this.showToast("Meal leave application recorded and auto-approved!", "success");
      if (this.modals.addLeave) this.modals.addLeave.hide();
      this.loadLeaves();
      this.loadStats();
      this.loadHeadcount();
    } catch (err) {
      console.error("[Mess] Failed to create leave:", err);
      this.showToast("Failed to create leave: " + err.message, "danger");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  // -------------------------------------------------------------
  // KITCHEN PREPARATION SHEET
  // -------------------------------------------------------------

  async openKitchenSheet() {
    const pgId = this.currentPgId || (this.pgList.length > 0 ? this.pgList[0].id : null);
    if (!pgId) {
      this.showToast("Please select a PG property to generate the kitchen prep sheet.", "warning");
      return;
    }

    const content = document.getElementById("kitchenSheetContent");
    const loading = document.getElementById("kitchenSheetLoading");

    if (content) content.classList.add("d-none");
    if (loading) loading.classList.remove("d-none");

    if (this.modals.kitchenSheet) {
      this.modals.kitchenSheet.show();
    }

    try {
      const sheet = await apiFetch(`/mess/kitchen-sheet?pg_id=${pgId}&date=${this.currentDate}`);
      
      if (loading) loading.classList.add("d-none");
      if (content) {
        content.classList.remove("d-none");
        this.renderKitchenSheet(sheet);
      }
    } catch (err) {
      console.error("[Mess] Error loading kitchen sheet:", err);
      if (loading) loading.classList.add("d-none");
      if (content) {
        content.classList.remove("d-none");
        content.innerHTML = `<div class="alert alert-danger"><i class="bi bi-exclamation-triangle me-2"></i>Failed to generate prep sheet: ${this.escapeHtml(err.message)}</div>`;
      }
    }
  },

  renderKitchenSheet(sheet) {
    const content = document.getElementById("kitchenSheetContent");
    if (!content) return;

    const mealsHtml = (sheet.meals || []).map(m => `
      <div class="col-md-4 mb-3">
        <div class="card border rounded-3 p-3 h-100 bg-light">
          <div class="d-flex align-items-center justify-content-between mb-2 border-bottom pb-2">
            <span class="badge bg-dark fw-bold">${this.escapeHtml(m.meal_type)}</span>
            <span class="small text-muted"><i class="bi bi-clock me-1"></i>${this.escapeHtml(m.timings || "Slot")}</span>
          </div>
          <h6 class="fw-bold text-dark mb-1">${this.escapeHtml(m.planned_menu || "Standard Menu")}</h6>
          <p class="text-muted small mb-3">${this.escapeHtml(m.items || "Standard wholesome prep")}</p>
          
          <div class="bg-white p-2 rounded border">
            <div class="d-flex justify-content-between align-items-center small mb-1">
              <span class="text-secondary fw-semibold">Expected Diners:</span>
              <span class="badge bg-success fs-6 fw-bold px-2">${m.expected_headcount}</span>
            </div>
            <div class="d-flex justify-content-between align-items-center small text-muted">
              <span>Skipped/Leaves:</span>
              <span>${m.skipped_count} skipped, ${m.leave_count} leaves</span>
            </div>
          </div>
        </div>
      </div>
    `).join("");

    const absentList = (sheet.absent_residents || []).map(a => `
      <span class="badge bg-light text-dark border p-2 m-1">
        <i class="bi bi-person me-1"></i><strong>${this.escapeHtml(a.name)}</strong> (R-${this.escapeHtml(a.room_no)}): ${this.escapeHtml(a.reason)}
      </span>
    `).join("");

    content.innerHTML = `
      <div class="printable-kitchen-sheet p-2">
        <div class="d-flex justify-content-between align-items-center border-bottom pb-3 mb-3">
          <div>
            <h4 class="fw-bold mb-1 text-dark"><i class="bi bi-egg-fried text-warning me-2"></i>Daily Kitchen Preparation Sheet</h4>
            <div class="text-secondary small">
              <strong>${this.escapeHtml(sheet.pg_name)}</strong> &bull; Date: <strong>${this.formatDate(sheet.date)} (${this.escapeHtml(sheet.day_of_week)})</strong>
            </div>
          </div>
          <div class="text-end">
            <span class="badge bg-primary fs-6 px-3 py-2">Total Capacity: ${sheet.total_residents} Residents</span>
          </div>
        </div>

        <!-- Meals Breakdown -->
        <h6 class="fw-bold text-dark mb-3"><i class="bi bi-fire text-danger me-2"></i>Meal-Wise Headcount & Recipes</h6>
        <div class="row">
          ${mealsHtml}
        </div>

        <!-- Resident Opt-Outs / Leaves List -->
        <div class="mt-4 border-top pt-3">
          <h6 class="fw-bold text-dark mb-2"><i class="bi bi-bell text-warning me-2"></i>Residents Not Dining Today (${sheet.absent_residents?.length || 0})</h6>
          <div class="d-flex flex-wrap">
            ${absentList || '<span class="text-muted small">All residents are dining today!</span>'}
          </div>
        </div>

        <div class="text-end mt-4 pt-3 border-top d-print-none">
          <button class="btn btn-primary rounded-pill px-4" onclick="window.print()">
            <i class="bi bi-printer me-2"></i>Print Sheet for Mess Chef
          </button>
        </div>
      </div>
    `;
  },

  // -------------------------------------------------------------
  // UTILITIES
  // -------------------------------------------------------------

  formatDate(isoStr) {
    if (!isoStr) return "-";
    try {
      const d = new Date(isoStr);
      return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
    } catch {
      return isoStr;
    }
  },

  escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  },

  showToast(message, type = "info") {
    if (typeof PGsManager !== "undefined" && PGsManager.showToast) {
      PGsManager.showToast(message, type);
    } else {
      console.log(`[Toast ${type}]: ${message}`);
    }
  }
};

// Initialize when DOM ready
document.addEventListener("DOMContentLoaded", () => {
  MessManager.init();
});
