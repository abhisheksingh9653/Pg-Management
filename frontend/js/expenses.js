/**
 * Operational Expenses & Net Profitability Tracker
 * Connects with /api/expenses and /api/reports endpoints.
 */

const ExpensesManager = {
  expenses: [],
  currentEditExpense: null,
  currentDeleteId: null,
  currentReceiptId: null,
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const logModalEl = document.getElementById("logExpenseModal");
    const editModalEl = document.getElementById("editExpenseModal");
    const deleteModalEl = document.getElementById("deleteExpenseModal");
    const receiptModalEl = document.getElementById("uploadReceiptModal");

    if (logModalEl && window.bootstrap) {
      this.modals.log = new bootstrap.Modal(logModalEl);
    }
    if (editModalEl && window.bootstrap) {
      this.modals.edit = new bootstrap.Modal(editModalEl);
    }
    if (deleteModalEl && window.bootstrap) {
      this.modals.delete = new bootstrap.Modal(deleteModalEl);
    }
    if (receiptModalEl && window.bootstrap) {
      this.modals.receipt = new bootstrap.Modal(receiptModalEl);
    }

    this.bindEvents();
    this.populatePgDropdowns();
    this.loadStats();
    this.loadExpenses();
  },

  bindEvents() {
    // Add Expense Form
    const logForm = document.getElementById("logExpenseForm");
    if (logForm) {
      logForm.addEventListener("submit", (e) => this.submitAddExpense(e));
    }

    // Edit Expense Form
    const editForm = document.getElementById("editExpenseForm");
    if (editForm) {
      editForm.addEventListener("submit", (e) => this.submitEditExpense(e));
    }

    // Delete Confirmation
    const confirmDeleteBtn = document.getElementById("confirmDeleteExpenseBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeleteExpense());
    }

    // Upload Receipt Form
    const receiptForm = document.getElementById("uploadReceiptForm");
    if (receiptForm) {
      receiptForm.addEventListener("submit", (e) => this.submitUploadReceipt(e));
    }

    // Filter Controls
    const searchInput = document.getElementById("expenseSearchInput");
    if (searchInput) {
      searchInput.addEventListener("input", () => this.debounce(() => this.loadExpenses(), 300));
    }

    const pgFilter = document.getElementById("expensePgFilter");
    if (pgFilter) {
      pgFilter.addEventListener("change", () => {
        this.loadStats();
        this.loadExpenses();
      });
    }

    const categoryFilter = document.getElementById("expenseCategoryFilter");
    if (categoryFilter) {
      categoryFilter.addEventListener("change", () => this.loadExpenses());
    }

    const monthFilter = document.getElementById("expenseMonthFilter");
    if (monthFilter) {
      monthFilter.addEventListener("change", () => {
        this.loadStats();
        this.loadExpenses();
      });
    }

    const refreshBtn = document.getElementById("refreshExpensesBtn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        this.loadStats();
        this.loadExpenses();
      });
    }

    // Export CSV Button
    const exportBtn = document.getElementById("exportExpensesCsvBtn");
    if (exportBtn) {
      exportBtn.addEventListener("click", () => this.exportCsv());
    }

    // Tab Shown Listener
    const expensesTabBtn = document.getElementById("nav-expenses-tab");
    if (expensesTabBtn) {
      expensesTabBtn.addEventListener("shown.bs.tab", () => {
        this.populatePgDropdowns();
        this.loadStats();
        this.loadExpenses();
      });
    }
  },

  debounceTimer: null,
  debounce(func, delay) {
    clearTimeout(this.debounceTimer);
    this.debounceTimer = setTimeout(func, delay);
  },

  async populatePgDropdowns() {
    try {
      const pgs = await apiFetch("/pgs");
      const filterSelect = document.getElementById("expensePgFilter");
      const addSelect = document.getElementById("logExpensePg");
      const editSelect = document.getElementById("editExpensePg");

      const pgOptions = pgs
        .map((p) => `<option value="${p.id}">${this.escapeHtml(p.name)} (${this.escapeHtml(p.city)})</option>`)
        .join("");

      if (filterSelect) {
        const curVal = filterSelect.value;
        filterSelect.innerHTML = `<option value="all">All Properties</option>${pgOptions}`;
        if (curVal) filterSelect.value = curVal;
      }

      const modalOptions = `<option value="0">Global / General Overhead (All Properties)</option>${pgOptions}`;
      if (addSelect) addSelect.innerHTML = modalOptions;
      if (editSelect) editSelect.innerHTML = modalOptions;
    } catch (err) {
      console.warn("Could not load PGs for expense dropdowns:", err);
    }
  },

  async loadStats() {
    const pgFilter = document.getElementById("expensePgFilter");
    const monthFilter = document.getElementById("expenseMonthFilter");

    const pgId = pgFilter && pgFilter.value !== "all" ? pgFilter.value : "";
    const billingMonth = monthFilter ? monthFilter.value : "";

    let url = "/expenses/stats";
    const params = [];
    if (pgId) params.push(`pg_id=${encodeURIComponent(pgId)}`);
    if (billingMonth && billingMonth !== "all") params.push(`billing_month=${encodeURIComponent(billingMonth)}`);
    if (params.length > 0) url += `?${params.join("&")}`;

    try {
      const stats = await apiFetch(url);
      this.renderStats(stats);
    } catch (err) {
      console.error("Failed to load expense stats:", err);
    }
  },

  renderStats(stats) {
    // KPI Cards
    const expMonthEl = document.getElementById("statExpensesMonth");
    const grossMonthEl = document.getElementById("statGrossCollectedMonth");
    const netProfitEl = document.getElementById("statNetProfitMonth");
    const marginEl = document.getElementById("statProfitMarginPercent");
    const expAllEl = document.getElementById("statExpensesAllTime");

    if (expMonthEl) expMonthEl.textContent = `₹${(stats.total_expenses_month || 0).toLocaleString("en-IN")}`;
    if (grossMonthEl) grossMonthEl.textContent = `₹${(stats.gross_collected_month || 0).toLocaleString("en-IN")}`;
    if (expAllEl) expAllEl.textContent = `₹${(stats.total_expenses_all_time || 0).toLocaleString("en-IN")}`;

    if (netProfitEl) {
      const net = stats.net_profit_month || 0;
      netProfitEl.textContent = `₹${net.toLocaleString("en-IN")}`;
      if (net >= 0) {
        netProfitEl.className = "fs-4 fw-bold text-success";
      } else {
        netProfitEl.className = "fs-4 fw-bold text-danger";
      }
    }

    if (marginEl) {
      const margin = stats.profit_margin_percent || 0;
      marginEl.textContent = `${margin}%`;
      marginEl.className = margin >= 0 ? "fs-4 fw-bold text-success" : "fs-4 fw-bold text-danger";
    }

    // Category Breakdown Progress Bars
    const breakdownContainer = document.getElementById("expenseCategoryBreakdown");
    if (breakdownContainer) {
      if (!stats.category_breakdown || stats.category_breakdown.length === 0) {
        breakdownContainer.innerHTML = `
          <div class="text-center py-4 text-muted small">
            <i class="bi bi-pie-chart fs-3 d-block mb-1 opacity-50"></i>
            No expenses logged for this billing period yet.
          </div>
        `;
      } else {
        const catColors = {
          "Electricity": "bg-warning",
          "Food & Mess": "bg-danger",
          "Water": "bg-info",
          "Wi-Fi & Internet": "bg-primary",
          "Salaries": "bg-success",
          "Maintenance & Repairs": "bg-secondary",
          "Lease / Rent": "bg-dark",
          "Other": "bg-secondary"
        };

        breakdownContainer.innerHTML = stats.category_breakdown
          .map((item) => {
            const barColor = catColors[item.category] || "bg-primary";
            return `
              <div class="mb-3">
                <div class="d-flex justify-content-between align-items-center small mb-1">
                  <span class="fw-semibold text-dark">
                    <i class="bi bi-dot ${barColor} fs-5 align-middle"></i> ${this.escapeHtml(item.category)}
                  </span>
                  <div>
                    <span class="fw-bold text-dark">₹${item.amount.toLocaleString("en-IN")}</span>
                    <span class="text-muted ms-1">(${item.percent}%)</span>
                  </div>
                </div>
                <div class="progress expense-progress-bar">
                  <div
                    class="progress-bar ${barColor}"
                    role="progressbar"
                    style="width: ${Math.min(100, item.percent)}%;"
                    aria-valuenow="${item.percent}"
                    aria-valuemin="0"
                    aria-valuemax="100"
                  ></div>
                </div>
              </div>
            `;
          })
          .join("");
      }
    }

    // Net Financial Health Widget
    const netSummaryEl = document.getElementById("expenseNetHealthSummary");
    if (netSummaryEl) {
      const gross = stats.gross_collected_month || 0;
      const exp = stats.total_expenses_month || 0;
      const net = stats.net_profit_month || 0;
      const isProfitable = net >= 0;

      netSummaryEl.innerHTML = `
        <div class="p-3 rounded-3 ${isProfitable ? 'bg-success-subtle text-success-emphasis border border-success-subtle' : 'bg-danger-subtle text-danger-emphasis border border-danger-subtle'}">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <span class="fw-bold small text-uppercase tracking-wider">
              <i class="bi ${isProfitable ? 'bi-graph-up-arrow' : 'bi-graph-down-arrow'} me-1"></i>
              ${isProfitable ? 'Operating Profit' : 'Operating Deficit'}
            </span>
            <span class="badge ${isProfitable ? 'bg-success' : 'bg-danger'}">${stats.profit_margin_percent}% Margin</span>
          </div>
          <div class="fs-3 fw-bold mb-1">₹${net.toLocaleString("en-IN")}</div>
          <p class="small mb-0 text-muted">
            Rent Inflow: <strong>₹${gross.toLocaleString("en-IN")}</strong> | Operational Outflow: <strong>₹${exp.toLocaleString("en-IN")}</strong>
          </p>
        </div>
      `;
    }
  },

  async loadExpenses() {
    const searchInput = document.getElementById("expenseSearchInput");
    const pgFilter = document.getElementById("expensePgFilter");
    const categoryFilter = document.getElementById("expenseCategoryFilter");
    const monthFilter = document.getElementById("expenseMonthFilter");

    const search = searchInput ? searchInput.value.trim() : "";
    const pgId = pgFilter && pgFilter.value !== "all" ? pgFilter.value : "";
    const category = categoryFilter && categoryFilter.value !== "all" ? categoryFilter.value : "";
    const billingMonth = monthFilter ? monthFilter.value : "";

    let url = "/expenses";
    const params = [];
    if (search) params.push(`search=${encodeURIComponent(search)}`);
    if (pgId) params.push(`pg_id=${encodeURIComponent(pgId)}`);
    if (category) params.push(`category=${encodeURIComponent(category)}`);
    if (billingMonth && billingMonth !== "all") params.push(`billing_month=${encodeURIComponent(billingMonth)}`);
    if (params.length > 0) url += `?${params.join("&")}`;

    const tableBody = document.getElementById("expensesTableBody");
    if (tableBody) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-4 text-muted">
            <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
            Loading expense records...
          </td>
        </tr>
      `;
    }

    try {
      this.expenses = await apiFetch(url);
      this.renderExpensesTable();
    } catch (err) {
      console.error("Failed to load expenses:", err);
      if (tableBody) {
        tableBody.innerHTML = `
          <tr>
            <td colspan="7" class="text-center py-4 text-danger">
              <i class="bi bi-exclamation-triangle me-1"></i> Failed to load expenses: ${this.escapeHtml(err.message)}
            </td>
          </tr>
        `;
      }
    }
  },

  renderExpensesTable() {
    const tableBody = document.getElementById("expensesTableBody");
    const countBadge = document.getElementById("expensesCountBadge");
    if (countBadge) countBadge.textContent = this.expenses.length;

    if (!tableBody) return;

    if (this.expenses.length === 0) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-5 text-muted">
            <div class="mb-2"><i class="bi bi-wallet2 fs-2 opacity-50"></i></div>
            <div class="fw-semibold">No operational expenses found</div>
            <div class="small">Log electricity, food, Wi-Fi, salaries or maintenance bills to track net profitability.</div>
            <button class="btn btn-outline-primary btn-sm rounded-pill mt-3" onclick="ExpensesManager.openAddModal()">
              <i class="bi bi-plus-lg me-1"></i> Log First Expense
            </button>
          </td>
        </tr>
      `;
      return;
    }

    tableBody.innerHTML = this.expenses
      .map((e) => {
        const catBadgeClass = this.getCategoryBadgeClass(e.category);
        const receiptHtml = e.receipt_document
          ? `
            <a
              href="${CONFIG.API_BASE_URL.replace('/api', '')}/uploads/${encodeURIComponent(e.receipt_document)}"
              target="_blank"
              class="btn btn-outline-info btn-xs py-1 px-2 rounded-pill small d-inline-flex align-items-center gap-1"
              title="View Attached Invoice / Receipt"
            >
              <i class="bi bi-file-earmark-check-fill text-success"></i> Bill
            </a>
          `
          : `
            <button
              type="button"
              class="btn btn-outline-secondary btn-xs py-1 px-2 rounded-pill small"
              onclick="ExpensesManager.openUploadReceiptModal(${e.id}, '${this.escapeHtml(e.title)}')"
              title="Upload Invoice / Receipt File"
            >
              <i class="bi bi-upload"></i> Add
            </button>
          `;

        return `
          <tr>
            <td class="align-middle">
              <div class="fw-semibold text-dark">${this.formatDate(e.expense_date)}</div>
              <div class="text-muted small" style="font-size: 0.72rem;">Month: ${this.escapeHtml(e.billing_month || "-")}</div>
            </td>
            <td class="align-middle">
              <span class="badge bg-light text-dark border">
                <i class="bi bi-building me-1 text-primary"></i> ${this.escapeHtml(e.pg_name || "Overhead")}
              </span>
            </td>
            <td class="align-middle">
              <div class="fw-bold text-dark">${this.escapeHtml(e.title)}</div>
              <div><span class="badge ${catBadgeClass} small" style="font-size: 0.72rem;">${this.escapeHtml(e.category)}</span></div>
              ${e.notes ? `<div class="text-muted small mt-1" style="font-size: 0.72rem;"><i class="bi bi-chat-left-text me-1"></i>${this.escapeHtml(e.notes)}</div>` : ""}
            </td>
            <td class="align-middle">
              <div class="fs-6 fw-bold text-dark">₹${(e.amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
            </td>
            <td class="align-middle">
              <span class="badge bg-light text-secondary border small">${this.escapeHtml(e.payment_mode || "Cash")}</span>
              ${e.reference_number ? `<div class="text-muted small mt-1" style="font-size: 0.7rem;"><i class="bi bi-hash"></i>${this.escapeHtml(e.reference_number)}</div>` : ""}
            </td>
            <td class="align-middle">
              ${receiptHtml}
            </td>
            <td class="align-middle text-end">
              <div class="btn-group btn-group-sm">
                <button
                  type="button"
                  class="btn btn-outline-primary"
                  onclick="ExpensesManager.openEditModal(${e.id})"
                  title="Edit Expense Record"
                >
                  <i class="bi bi-pencil"></i>
                </button>
                <button
                  type="button"
                  class="btn btn-outline-danger"
                  onclick="ExpensesManager.openDeleteModal(${e.id}, '${this.escapeHtml(e.title)}')"
                  title="Delete Expense"
                >
                  <i class="bi bi-trash3"></i>
                </button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  },

  getCategoryBadgeClass(category) {
    switch (category) {
      case "Electricity":
        return "category-badge-electricity";
      case "Food & Mess":
        return "category-badge-food";
      case "Water":
        return "category-badge-water";
      case "Wi-Fi & Internet":
        return "category-badge-wifi";
      case "Salaries":
        return "category-badge-salaries";
      case "Maintenance & Repairs":
        return "category-badge-maintenance";
      case "Lease / Rent":
        return "category-badge-lease";
      default:
        return "category-badge-other";
    }
  },

  openAddModal() {
    const form = document.getElementById("logExpenseForm");
    if (form) form.reset();

    const dateInput = document.getElementById("logExpenseDate");
    const monthInput = document.getElementById("logExpenseMonth");
    const today = new Date();
    const yyyy = today.getFullYear();
    const mm = String(today.getMonth() + 1).padStart(2, "0");
    const dd = String(today.getDate()).padStart(2, "0");

    if (dateInput) dateInput.value = `${yyyy}-${mm}-${dd}`;
    if (monthInput) monthInput.value = `${yyyy}-${mm}`;

    const alertEl = document.getElementById("logExpenseAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.log) this.modals.log.show();
  },

  async submitAddExpense(e) {
    e.preventDefault();
    const alertEl = document.getElementById("logExpenseAlert");
    const spinner = document.getElementById("logExpenseSpinner");
    const submitBtn = document.getElementById("logExpenseSubmitBtn");

    if (alertEl) alertEl.classList.add("d-none");

    const pgIdVal = parseInt(document.getElementById("logExpensePg").value, 10);
    const title = document.getElementById("logExpenseTitle").value.trim();
    const category = document.getElementById("logExpenseCategory").value;
    const amount = parseFloat(document.getElementById("logExpenseAmount").value);
    const expenseDate = document.getElementById("logExpenseDate").value;
    const billingMonth = document.getElementById("logExpenseMonth").value;
    const paymentMode = document.getElementById("logExpenseMode").value;
    const referenceNumber = document.getElementById("logExpenseRef").value.trim();
    const notes = document.getElementById("logExpenseNotes").value.trim();

    if (!title || isNaN(amount) || amount <= 0 || !expenseDate) {
      if (alertEl) {
        alertEl.textContent = "Please fill in all mandatory fields with valid values.";
        alertEl.classList.remove("d-none");
      }
      return;
    }

    const payload = {
      pg_id: isNaN(pgIdVal) || pgIdVal === 0 ? null : pgIdVal,
      title,
      category,
      amount,
      expense_date: expenseDate,
      billing_month: billingMonth || expenseDate.substring(0, 7),
      payment_mode: paymentMode || "Cash",
      reference_number: referenceNumber || null,
      notes: notes || null,
    };

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      await apiFetch("/expenses", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast("Expense logged successfully!", "success");
      if (this.modals.log) this.modals.log.hide();
      this.loadStats();
      this.loadExpenses();
    } catch (err) {
      console.error("Failed to log expense:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to save expense record.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async openEditModal(id) {
    const expense = this.expenses.find((e) => e.id === id);
    if (!expense) return;

    this.currentEditExpense = expense;
    document.getElementById("editExpenseId").value = expense.id;
    document.getElementById("editExpensePg").value = expense.pg_id ? expense.pg_id : "0";
    document.getElementById("editExpenseTitle").value = expense.title;
    document.getElementById("editExpenseCategory").value = expense.category;
    document.getElementById("editExpenseAmount").value = expense.amount;
    document.getElementById("editExpenseDate").value = expense.expense_date ? expense.expense_date.substring(0, 10) : "";
    document.getElementById("editExpenseMonth").value = expense.billing_month || "";
    document.getElementById("editExpenseMode").value = expense.payment_mode || "Cash";
    document.getElementById("editExpenseRef").value = expense.reference_number || "";
    document.getElementById("editExpenseNotes").value = expense.notes || "";

    const alertEl = document.getElementById("editExpenseAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.edit) this.modals.edit.show();
  },

  async submitEditExpense(e) {
    e.preventDefault();
    const id = document.getElementById("editExpenseId").value;
    const alertEl = document.getElementById("editExpenseAlert");
    const spinner = document.getElementById("editExpenseSpinner");
    const submitBtn = document.getElementById("editExpenseSubmitBtn");

    if (alertEl) alertEl.classList.add("d-none");

    const pgIdVal = parseInt(document.getElementById("editExpensePg").value, 10);
    const title = document.getElementById("editExpenseTitle").value.trim();
    const category = document.getElementById("editExpenseCategory").value;
    const amount = parseFloat(document.getElementById("editExpenseAmount").value);
    const expenseDate = document.getElementById("editExpenseDate").value;
    const billingMonth = document.getElementById("editExpenseMonth").value;
    const paymentMode = document.getElementById("editExpenseMode").value;
    const referenceNumber = document.getElementById("editExpenseRef").value.trim();
    const notes = document.getElementById("editExpenseNotes").value.trim();

    const payload = {
      pg_id: isNaN(pgIdVal) || pgIdVal === 0 ? 0 : pgIdVal,
      title,
      category,
      amount,
      expense_date: expenseDate,
      billing_month: billingMonth,
      payment_mode: paymentMode,
      reference_number: referenceNumber || null,
      notes: notes || null,
    };

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      await apiFetch(`/expenses/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });

      this.showToast("Expense record updated successfully!", "success");
      if (this.modals.edit) this.modals.edit.hide();
      this.loadStats();
      this.loadExpenses();
    } catch (err) {
      console.error("Failed to update expense:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to update expense.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openDeleteModal(id, title) {
    this.currentDeleteId = id;
    const titleEl = document.getElementById("deleteExpenseTitleDisplay");
    if (titleEl) titleEl.textContent = title;
    if (this.modals.delete) this.modals.delete.show();
  },

  async confirmDeleteExpense() {
    if (!this.currentDeleteId) return;

    const spinner = document.getElementById("deleteExpenseSpinner");
    const confirmBtn = document.getElementById("confirmDeleteExpenseBtn");

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (confirmBtn) confirmBtn.disabled = true;

      await apiFetch(`/expenses/${this.currentDeleteId}`, {
        method: "DELETE",
      });

      this.showToast("Expense deleted successfully.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      this.loadStats();
      this.loadExpenses();
    } catch (err) {
      console.error("Failed to delete expense:", err);
      this.showToast(err.message || "Failed to delete expense.", "danger");
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (confirmBtn) confirmBtn.disabled = false;
    }
  },

  openUploadReceiptModal(id, title) {
    this.currentReceiptId = id;
    document.getElementById("uploadReceiptExpenseId").value = id;
    const titleEl = document.getElementById("uploadReceiptExpenseTitle");
    if (titleEl) titleEl.textContent = title;

    const fileInput = document.getElementById("receiptFileInput");
    if (fileInput) fileInput.value = "";

    const alertEl = document.getElementById("uploadReceiptAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.receipt) this.modals.receipt.show();
  },

  async submitUploadReceipt(e) {
    e.preventDefault();
    const id = this.currentReceiptId;
    const fileInput = document.getElementById("receiptFileInput");
    const alertEl = document.getElementById("uploadReceiptAlert");
    const spinner = document.getElementById("uploadReceiptSpinner");
    const submitBtn = document.getElementById("uploadReceiptSubmitBtn");

    if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
      if (alertEl) {
        alertEl.textContent = "Please choose a receipt file to upload.";
        alertEl.classList.remove("d-none");
      }
      return;
    }

    const formData = new FormData();
    formData.append("file", fileInput.files[0]);

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      const token = Auth.getToken();
      const response = await fetch(`${CONFIG.API_BASE_URL}/expenses/${id}/receipt`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      });

      if (!response.ok) {
        const errJson = await response.json();
        throw new Error(errJson.detail || "Failed to upload receipt.");
      }

      this.showToast("Receipt file uploaded successfully!", "success");
      if (this.modals.receipt) this.modals.receipt.hide();
      this.loadExpenses();
    } catch (err) {
      console.error("Failed to upload receipt:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to upload file.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  exportCsv() {
    const pgFilter = document.getElementById("expensePgFilter");
    const categoryFilter = document.getElementById("expenseCategoryFilter");
    const monthFilter = document.getElementById("expenseMonthFilter");

    const pgId = pgFilter && pgFilter.value !== "all" ? pgFilter.value : "";
    const category = categoryFilter && categoryFilter.value !== "all" ? categoryFilter.value : "";
    const billingMonth = monthFilter ? monthFilter.value : "";

    let url = `${CONFIG.API_BASE_URL}/reports/export/expenses`;
    const params = [];
    if (pgId) params.push(`pg_id=${encodeURIComponent(pgId)}`);
    if (category) params.push(`category=${encodeURIComponent(category)}`);
    if (billingMonth && billingMonth !== "all") params.push(`billing_month=${encodeURIComponent(billingMonth)}`);
    if (params.length > 0) url += `?${params.join("&")}`;

    const token = Auth.getToken();
    fetch(url, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    })
      .then((res) => {
        if (!res.ok) throw new Error("Export failed");
        return res.blob();
      })
      .then((blob) => {
        const downloadUrl = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = downloadUrl;
        a.download = `expenses_${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        this.showToast("Expenses exported to CSV successfully!", "success");
      })
      .catch((err) => {
        console.error("Export failed:", err);
        this.showToast("Failed to download CSV export.", "danger");
      });
  },

  formatDate(dateStr) {
    if (!dateStr) return "-";
    try {
      const d = new Date(dateStr);
      return d.toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
    } catch {
      return dateStr;
    }
  },

  showToast(message, type = "info") {
    if (typeof PGsManager !== "undefined" && PGsManager.showToast) {
      PGsManager.showToast(message, type);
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

// Initialize ExpensesManager on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  ExpensesManager.init();
});
