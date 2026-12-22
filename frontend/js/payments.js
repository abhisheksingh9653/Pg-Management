/**
 * Rent & Payments (Pending Dues, Record Payment, Receipts, Basic Rent Reminders)
 */
const Payments = {
  payments: [],
  pending: [],
  activeTenants: [],
  modal: null,
  receiptModal: null,

  async load() {
    const month = document.getElementById("payMonthFilter").value || currentMonth();
    const pgId = document.getElementById("payPgFilter").value;
    const params = new URLSearchParams({ billing_month: month });
    if (pgId) params.set("pg_id", pgId);

    const [stats, pending, history] = await Promise.all([
      apiFetch(`/payments/stats?${params.toString()}`),
      apiFetch(`/payments/pending-dues?${params.toString()}`),
      apiFetch(`/payments?${params.toString()}`),
    ]);

    this.pending = pending;
    this.payments = history;

    document.getElementById("payStatCollected").textContent = formatINR(stats.total_collected_month);
    document.getElementById("payStatPending").textContent = formatINR(stats.total_pending_dues);
    document.getElementById("payStatDueCount").textContent = stats.pending_residents_count ?? 0;

    this.renderPending();
    this.renderHistory();
  },

  renderPending() {
    const tbody = document.getElementById("pendingDuesBody");
    if (!this.pending.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state"><i class="bi bi-check-circle text-success"></i>All active tenants have paid for this month!</td></tr>`;
      return;
    }
    tbody.innerHTML = this.pending.map((d) => {
      const st = paymentStatusInfo(d.status);
      const waMsg = encodeURIComponent(
        `Hi ${d.customer_name}, friendly reminder that your PG rent balance for ${d.billing_month} (${d.pg_name}, Room ${d.room_no}) is ${formatINR(d.balance_due)}. Please pay at your earliest convenience. Thank you!`
      );
      const cleanPhone = String(d.customer_phone || "").replace(/\D/g, "").slice(-10);
      return `
        <tr>
          <td>
            <div class="fw-semibold">${esc(d.customer_name)}</div>
            <div class="small text-muted">${esc(d.customer_phone)}</div>
          </td>
          <td class="small">${esc(d.pg_name)} &bull; Room ${esc(d.room_no)}</td>
          <td>${formatINR(d.monthly_rent)}</td>
          <td class="text-success">${formatINR(d.amount_paid)}</td>
          <td class="fw-semibold text-danger">${formatINR(d.balance_due)}</td>
          <td><span class="status-pill ${st.cls}">${st.label}</span></td>
          <td class="text-end text-nowrap">
            <button class="btn btn-sm btn-success py-0 px-2" onclick="Payments.openModalForDue(${d.customer_id}, ${d.balance_due}, ${d.monthly_rent})">Record</button>
            ${cleanPhone ? `<a href="https://wa.me/91${cleanPhone}?text=${waMsg}" target="_blank" class="btn btn-sm btn-outline-success py-0 px-2 ms-1" title="Send WhatsApp reminder"><i class="bi bi-whatsapp"></i></a>` : ""}
          </td>
        </tr>
      `;
    }).join("");
  },

  renderHistory() {
    const tbody = document.getElementById("paymentsHistoryBody");
    if (!this.payments.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="empty-state"><i class="bi bi-receipt"></i>No payments recorded for this month.</td></tr>`;
      return;
    }
    tbody.innerHTML = this.payments.map((p) => {
      const st = paymentStatusInfo(p.status);
      return `
        <tr>
          <td class="small fw-medium">${esc(p.receipt_number)}</td>
          <td>
            <div class="fw-semibold">${esc(p.customer_name || "-")}</div>
            <div class="small text-muted">Room ${esc(p.room_no || "-")}</div>
          </td>
          <td class="small">${esc(p.billing_month)}</td>
          <td class="small">${formatDate(p.payment_date)}</td>
          <td class="small">${esc(p.payment_mode)}</td>
          <td class="fw-semibold">${formatINR(p.amount_paid)}</td>
          <td><span class="status-pill ${st.cls}">${st.label}</span></td>
          <td class="text-end text-nowrap">
            <button class="btn btn-sm btn-outline-primary py-0 px-2" title="Receipt" onclick="Payments.showReceipt(${p.id})"><i class="bi bi-printer"></i></button>
            <button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1" title="Delete" onclick="Payments.remove(${p.id}, '${esc(p.receipt_number)}')"><i class="bi bi-trash"></i></button>
          </td>
        </tr>
      `;
    }).join("");
  },

  async ensureActiveTenants() {
    this.activeTenants = await apiFetch("/customers?status=active");
    const sel = document.getElementById("payTenantId");
    sel.innerHTML = this.activeTenants
      .map((t) => `<option value="${t.id}" data-rent="${t.monthly_rent}">${esc(t.name)} - ${esc(t.pg_name || "")} Room ${esc(t.room_no)} (${formatINR(t.monthly_rent)})</option>`)
      .join("");
  },

  async openModal(prefill = null) {
    if (!this.modal) this.modal = new bootstrap.Modal(document.getElementById("paymentModal"));
    await this.ensureActiveTenants();
    if (!this.activeTenants.length) {
      showToast("No active tenants found.", "warning");
      return;
    }
    const sel = document.getElementById("payTenantId");
    document.getElementById("payId").value = "";
    document.getElementById("paymentModalTitle").textContent = "Record Rent Payment";
    document.getElementById("payTenantGroup").classList.remove("d-none");
    document.getElementById("payMonth").value = document.getElementById("payMonthFilter").value || currentMonth();
    document.getElementById("payDate").value = todayISO();
    document.getElementById("payMode").value = "UPI";
    document.getElementById("payRef").value = "";
    document.getElementById("payNotes").value = "";

    if (prefill) {
      sel.value = String(prefill.customer_id);
      document.getElementById("payAmount").value = prefill.amount;
      document.getElementById("payTotalDue").value = prefill.total_due;
    } else {
      const opt = sel.options[sel.selectedIndex];
      const rent = opt ? Number(opt.dataset.rent || 0) : 0;
      document.getElementById("payAmount").value = rent;
      document.getElementById("payTotalDue").value = rent;
    }
    this.modal.show();
  },

  openModalForDue(customerId, balanceDue, monthlyRent) {
    this.openModal({ customer_id: customerId, amount: balanceDue, total_due: monthlyRent });
  },

  async save(e) {
    e.preventDefault();
    const payload = {
      customer_id: Number(document.getElementById("payTenantId").value),
      billing_month: document.getElementById("payMonth").value,
      payment_date: document.getElementById("payDate").value,
      amount_paid: Number(document.getElementById("payAmount").value),
      total_due: document.getElementById("payTotalDue").value ? Number(document.getElementById("payTotalDue").value) : null,
      payment_mode: document.getElementById("payMode").value,
      transaction_reference: document.getElementById("payRef").value.trim() || null,
      notes: document.getElementById("payNotes").value.trim() || null,
    };
    try {
      const created = await apiFetch("/payments", { method: "POST", body: payload });
      this.modal.hide();
      showToast(`Payment saved (${created.receipt_number}).`);
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async showReceipt(id) {
    if (!this.receiptModal) this.receiptModal = new bootstrap.Modal(document.getElementById("receiptModal"));
    try {
      const r = await apiFetch(`/payments/${id}/receipt`);
      const st = paymentStatusInfo(r.status);
      document.getElementById("printableReceipt").innerHTML = `
        <div class="border rounded p-3">
          <div class="d-flex justify-content-between align-items-start border-bottom pb-2 mb-3">
            <div>
              <h5 class="fw-bold mb-0">${esc(r.property.name)}</h5>
              <div class="small text-muted">${esc([r.property.address, r.property.city].filter(Boolean).join(", "))}</div>
              ${r.property.contact_number ? `<div class="small text-muted">Phone: ${esc(r.property.contact_number)}</div>` : ""}
            </div>
            <div class="text-end">
              <div class="fw-bold small">${esc(r.receipt_number)}</div>
              <div class="small text-muted">${formatDate(r.payment_date)}</div>
              <span class="status-pill ${st.cls} mt-1">${st.label}</span>
            </div>
          </div>
          <div class="row g-2 small mb-3">
            <div class="col-6"><span class="text-muted d-block">Tenant</span><strong>${esc(r.customer.name)}</strong> (${esc(r.customer.phone)})</div>
            <div class="col-6"><span class="text-muted d-block">Room / Bed</span><strong>Room ${esc(r.customer.room_no)}</strong> ${esc(r.customer.bed_no || "")}</div>
            <div class="col-6"><span class="text-muted d-block">Billing Month</span><strong>${esc(r.billing_month)}</strong></div>
            <div class="col-6"><span class="text-muted d-block">Payment Mode</span><strong>${esc(r.payment_mode)}</strong> ${r.transaction_reference ? `(${esc(r.transaction_reference)})` : ""}</div>
          </div>
          <table class="table table-sm mb-2">
            <tr><td>Monthly Rent Due</td><td class="text-end">${formatINR(r.total_due)}</td></tr>
            <tr><td><strong>Amount Paid</strong></td><td class="text-end text-success"><strong>${formatINR(r.amount_paid)}</strong></td></tr>
            <tr><td>Balance Remaining</td><td class="text-end ${r.balance_remaining > 0 ? "text-danger" : ""}">${formatINR(r.balance_remaining)}</td></tr>
          </table>
          ${r.notes ? `<div class="small text-muted">Notes: ${esc(r.notes)}</div>` : ""}
        </div>
      `;
      this.receiptModal.show();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async remove(id, receiptNo) {
    if (!confirm(`Delete payment receipt ${receiptNo}?`)) return;
    try {
      await apiFetch(`/payments/${id}`, { method: "DELETE" });
      showToast("Payment deleted.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async exportCsv() {
    const month = document.getElementById("payMonthFilter").value;
    const pgId = document.getElementById("payPgFilter").value;
    const params = new URLSearchParams();
    if (month) params.set("billing_month", month);
    if (pgId) params.set("pg_id", pgId);
    try {
      const res = await fetch(`${CONFIG.API_BASE_URL}/reports/export/payments?${params.toString()}`, {
        headers: { Authorization: `Bearer ${Auth.getToken()}` },
      });
      if (!res.ok) throw new Error("Export failed.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `payments_${month || "all"}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    document.getElementById("payMonthFilter").addEventListener("change", () => this.load());
    document.getElementById("payPgFilter").addEventListener("change", () => this.load());
    document.getElementById("paymentForm").addEventListener("submit", (e) => this.save(e));
    document.getElementById("payTenantId").addEventListener("change", (e) => {
      const opt = e.target.options[e.target.selectedIndex];
      const rent = opt ? Number(opt.dataset.rent || 0) : 0;
      document.getElementById("payAmount").value = rent;
      document.getElementById("payTotalDue").value = rent;
    });
  },
};
