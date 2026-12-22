/**
 * Expenses Management (Simple add/edit/view & monthly category summary)
 */
const Expenses = {
  list: [],
  modal: null,

  async load() {
    const month = document.getElementById("expMonthFilter").value || currentMonth();
    const pgId = document.getElementById("expPgFilter").value;
    const cat = document.getElementById("expCatFilter").value;
    const params = new URLSearchParams({ billing_month: month });
    if (pgId) params.set("pg_id", pgId);
    if (cat && cat !== "all") params.set("category", cat);

    const statsParams = new URLSearchParams({ billing_month: month });
    if (pgId) statsParams.set("pg_id", pgId);

    const [items, stats] = await Promise.all([
      apiFetch(`/expenses?${params.toString()}`),
      apiFetch(`/expenses/stats?${statsParams.toString()}`),
    ]);
    this.list = items;
    this.render(stats);
  },

  render(stats) {
    document.getElementById("expStatMonth").textContent = formatINR(stats.total_expenses_month);
    document.getElementById("expStatCount").textContent = `${this.list.length} entries`;

    const breakdown = stats.category_breakdown || [];
    const brEl = document.getElementById("expBreakdown");
    if (!breakdown.length) {
      brEl.innerHTML = `<span class="text-muted">No expenses for selected month.</span>`;
    } else {
      brEl.innerHTML = `<div class="d-flex flex-wrap gap-2">` +
        breakdown.map((b) => `<span class="status-pill status-gray">${esc(b.category)}: <strong>${formatINR(b.amount)}</strong> (${b.percent}%)</span>`).join("") +
        `</div>`;
    }

    const tbody = document.getElementById("expensesTableBody");
    if (!this.list.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state"><i class="bi bi-wallet2"></i>No expenses recorded.</td></tr>`;
      return;
    }
    tbody.innerHTML = this.list.map((e) => `
      <tr>
        <td class="small">${formatDate(e.expense_date)}</td>
        <td>
          <div class="fw-medium">${esc(e.title)}</div>
          ${e.notes ? `<div class="small text-muted">${esc(e.notes)}</div>` : ""}
        </td>
        <td><span class="status-pill status-blue">${esc(e.category)}</span></td>
        <td class="small text-muted">${esc(e.pg_name || "All Properties")}</td>
        <td class="small">${esc(e.payment_mode)}</td>
        <td class="fw-semibold text-danger">${formatINR(e.amount)}</td>
        <td class="text-end text-nowrap">
          <button class="btn btn-sm btn-outline-secondary py-0 px-2" onclick="Expenses.openModal(${e.id})"><i class="bi bi-pencil"></i></button>
          <button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1" onclick="Expenses.remove(${e.id}, '${esc(e.title)}')"><i class="bi bi-trash"></i></button>
        </td>
      </tr>
    `).join("");
  },

  openModal(id = null) {
    if (!this.modal) this.modal = new bootstrap.Modal(document.getElementById("expenseModal"));
    const exp = id ? this.list.find((x) => x.id === id) : null;
    document.getElementById("expenseModalTitle").textContent = exp ? "Edit Expense" : "Add Expense";
    document.getElementById("expId").value = exp ? exp.id : "";
    document.getElementById("expTitle").value = exp ? exp.title : "";
    const catSel = document.getElementById("expCategory");
    const targetCat = exp ? exp.category : "Electricity";
    if (![...catSel.options].some((o) => o.value === targetCat)) {
      const opt = document.createElement("option");
      opt.value = targetCat;
      opt.textContent = targetCat;
      catSel.appendChild(opt);
    }
    catSel.value = targetCat;
    document.getElementById("expAmount").value = exp ? exp.amount : "";
    document.getElementById("expDate").value = exp ? exp.expense_date : todayISO();
    document.getElementById("expPgId").value = exp && exp.pg_id ? String(exp.pg_id) : "";
    document.getElementById("expMode").value = exp ? exp.payment_mode : "UPI";
    document.getElementById("expNotes").value = exp ? (exp.notes || "") : "";
    this.modal.show();
  },

  async save(e) {
    e.preventDefault();
    const id = document.getElementById("expId").value;
    const expDate = document.getElementById("expDate").value;
    const pgVal = document.getElementById("expPgId").value;
    const payload = {
      title: document.getElementById("expTitle").value.trim(),
      category: document.getElementById("expCategory").value,
      amount: Number(document.getElementById("expAmount").value),
      expense_date: expDate,
      billing_month: expDate.slice(0, 7),
      pg_id: pgVal ? Number(pgVal) : null,
      payment_mode: document.getElementById("expMode").value,
      notes: document.getElementById("expNotes").value.trim() || null,
    };
    try {
      await apiFetch(id ? `/expenses/${id}` : "/expenses", { method: id ? "PUT" : "POST", body: payload });
      this.modal.hide();
      showToast(id ? "Expense updated." : "Expense added.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async remove(id, title) {
    if (!confirm(`Delete expense "${title}"?`)) return;
    try {
      await apiFetch(`/expenses/${id}`, { method: "DELETE" });
      showToast("Expense deleted.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    document.getElementById("expMonthFilter").addEventListener("change", () => this.load());
    document.getElementById("expPgFilter").addEventListener("change", () => this.load());
    document.getElementById("expCatFilter").addEventListener("change", () => this.load());
    document.getElementById("expenseForm").addEventListener("submit", (e) => this.save(e));
  },
};
