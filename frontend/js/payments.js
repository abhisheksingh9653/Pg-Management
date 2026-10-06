/**
 * Payments & Fee Management Module
 * Connects with /api/payments endpoints (fee collection, receipts, monthly dues, financial stats)
 */

const PaymentsManager = {
  payments: [],
  filteredPayments: [],
  pendingDues: [],
  selectedBillingMonth: "",
  currentReceiptId: null,
  lastReceiptData: null,
  currentDeleteId: null,
  modals: {},

  init() {
    // Set default billing month to current YYYY-MM
    const today = new Date();
    const curYear = today.getFullYear();
    const curMonth = String(today.getMonth() + 1).padStart(2, "0");
    this.selectedBillingMonth = `${curYear}-${curMonth}`;

    const monthInput = document.getElementById("paymentMonthFilter");
    if (monthInput) {
      monthInput.value = this.selectedBillingMonth;
    }

    // Initialize Bootstrap modals
    const recordModalEl = document.getElementById("recordPaymentModal");
    const receiptModalEl = document.getElementById("receiptModal");
    const deleteModalEl = document.getElementById("deletePaymentModal");
    const pendingModalEl = document.getElementById("pendingDuesModal");

    if (recordModalEl && window.bootstrap) this.modals.record = new bootstrap.Modal(recordModalEl);
    if (receiptModalEl && window.bootstrap) this.modals.receipt = new bootstrap.Modal(receiptModalEl);
    if (deleteModalEl && window.bootstrap) this.modals.delete = new bootstrap.Modal(deleteModalEl);
    if (pendingModalEl && window.bootstrap) this.modals.pending = new bootstrap.Modal(pendingModalEl);

    // Bind event listeners
    this.bindEvents();

    // Initial load
    this.loadPayments();
    this.loadPaymentStats();
  },

  bindEvents() {
    // Record payment form submit
    const recordForm = document.getElementById("recordPaymentForm");
    if (recordForm) {
      recordForm.addEventListener("submit", (e) => this.submitRecordPayment(e));
    }

    // Delete payment confirm
    const confirmDeleteBtn = document.getElementById("confirmDeletePaymentBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeletePayment());
    }

    // Filter controls
    const searchInput = document.getElementById("paymentSearchInput");
    const pgFilter = document.getElementById("paymentPgFilter");
    const statusFilter = document.getElementById("paymentStatusFilter");
    const modeFilter = document.getElementById("paymentModeFilter");
    const monthFilter = document.getElementById("paymentMonthFilter");
    const refreshBtn = document.getElementById("refreshPaymentsBtn");
    const printReceiptBtn = document.getElementById("printReceiptBtn");

    if (searchInput) searchInput.addEventListener("input", () => this.applyLocalFilters());
    if (pgFilter) pgFilter.addEventListener("change", () => this.applyLocalFilters());
    if (statusFilter) statusFilter.addEventListener("change", () => this.applyLocalFilters());
    if (modeFilter) modeFilter.addEventListener("change", () => this.applyLocalFilters());

    if (monthFilter) {
      monthFilter.addEventListener("change", () => {
        this.selectedBillingMonth = monthFilter.value || "";
        this.loadPayments();
        this.loadPaymentStats();
      });
    }

    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        this.loadPayments();
        this.loadPaymentStats();
      });
    }

    if (printReceiptBtn) {
      printReceiptBtn.addEventListener("click", () => {
        window.print();
      });
    }

    const shareReceiptWhatsAppBtn = document.getElementById("shareReceiptWhatsAppBtn");
    if (shareReceiptWhatsAppBtn) {
      shareReceiptWhatsAppBtn.addEventListener("click", () => {
        this.shareReceiptWhatsApp();
      });
    }

    // Resident change in record payment form -> auto-fill rent
    const residentSelect = document.getElementById("recordPaymentCustomer");
    if (residentSelect) {
      residentSelect.addEventListener("change", () => {
        const custId = parseInt(residentSelect.value);
        const customers = CustomersManager.customers || [];
        const cust = customers.find((c) => c.id === custId);
        if (cust) {
          const dueInput = document.getElementById("recordPaymentTotalDue");
          const amountInput = document.getElementById("recordPaymentAmount");
          if (dueInput) dueInput.value = cust.monthly_rent;
          if (amountInput && !amountInput.value) amountInput.value = cust.monthly_rent;
        }
      });
    }
  },

  populateDropdowns() {
    const pgs = PGsManager.pgs || [];
    const customers = CustomersManager.customers || [];

    // Payment toolbar PG filter
    const pgSelect = document.getElementById("paymentPgFilter");
    if (pgSelect) {
      const cur = pgSelect.value;
      pgSelect.innerHTML = `<option value="all">All Properties</option>` +
        pgs.map((p) => `<option value="${p.id}">${this.escapeHtml(p.name)}</option>`).join("");
      pgSelect.value = cur || "all";
    }

    // Record payment customer select
    const custSelect = document.getElementById("recordPaymentCustomer");
    if (custSelect) {
      custSelect.innerHTML = `<option value="" disabled selected>-- Select Resident --</option>` +
        customers
          .filter((c) => c.status === "active")
          .map(
            (c) =>
              `<option value="${c.id}">${this.escapeHtml(c.name)} (Room ${this.escapeHtml(c.room_no)} - ${this.escapeHtml(c.pg_name || "PG")}) - Rent: ₹${c.monthly_rent}</option>`
          )
          .join("");
    }
  },

  async loadPayments() {
    const tbody = document.getElementById("paymentsTableBody");
    if (tbody) {
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-4 text-muted">
            <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
            Loading billing records...
          </td>
        </tr>
      `;
    }

    try {
      let endpoint = "/payments";
      if (this.selectedBillingMonth) {
        endpoint += `?billing_month=${encodeURIComponent(this.selectedBillingMonth)}`;
      }

      const data = await apiFetch(endpoint);
      this.payments = Array.isArray(data) ? data : [];
      this.populateDropdowns();
      this.applyLocalFilters();
    } catch (err) {
      console.error("Failed to load payments:", err);
      if (tbody) {
        tbody.innerHTML = `
          <tr>
            <td colspan="7" class="text-center py-4 text-danger">
              <i class="bi bi-exclamation-triangle-fill me-1"></i>
              Failed to load payments: ${this.escapeHtml(err.message)}
            </td>
          </tr>
        `;
      }
    }
  },

  async loadPaymentStats() {
    try {
      let endpoint = "/payments/stats";
      if (this.selectedBillingMonth) {
        endpoint += `?billing_month=${encodeURIComponent(this.selectedBillingMonth)}`;
      }

      const stats = await apiFetch(endpoint);
      const colMonthEl = document.getElementById("statCollectedMonth");
      const pendingDuesEl = document.getElementById("statPendingDues");
      const paidCountEl = document.getElementById("statPaidCount");
      const pendingCountEl = document.getElementById("statPendingCount");

      if (colMonthEl) colMonthEl.textContent = `₹${Number(stats.total_collected_month).toLocaleString("en-IN")}`;
      if (pendingDuesEl) pendingDuesEl.textContent = `₹${Number(stats.total_pending_dues).toLocaleString("en-IN")}`;
      if (paidCountEl) paidCountEl.textContent = stats.paid_transactions_count;
      if (pendingCountEl) pendingCountEl.textContent = stats.pending_residents_count;
    } catch (err) {
      console.warn("Could not load payment stats:", err);
    }
  },

  applyLocalFilters() {
    const searchInput = document.getElementById("paymentSearchInput");
    const pgFilter = document.getElementById("paymentPgFilter");
    const statusFilter = document.getElementById("paymentStatusFilter");
    const modeFilter = document.getElementById("paymentModeFilter");

    const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
    const pgId = pgFilter ? pgFilter.value : "all";
    const status = statusFilter ? statusFilter.value : "all";
    const mode = modeFilter ? modeFilter.value : "all";

    this.filteredPayments = this.payments.filter((p) => {
      const matchesSearch =
        !query ||
        (p.customer_name && p.customer_name.toLowerCase().includes(query)) ||
        (p.receipt_number && p.receipt_number.toLowerCase().includes(query)) ||
        (p.room_no && p.room_no.toLowerCase().includes(query)) ||
        (p.transaction_reference && p.transaction_reference.toLowerCase().includes(query)) ||
        (p.pg_name && p.pg_name.toLowerCase().includes(query));

      const matchesPg = pgId === "all" || String(p.pg_id) === String(pgId);
      const matchesStatus = status === "all" || p.status === status;
      const matchesMode = mode === "all" || p.payment_mode === mode;

      return matchesSearch && matchesPg && matchesStatus && matchesMode;
    });

    const tbody = document.getElementById("paymentsTableBody");
    const countBadge = document.getElementById("paymentResultCount");

    if (countBadge) {
      countBadge.textContent = `${this.filteredPayments.length} Records`;
    }

    if (tbody) {
      this.renderPaymentsTable(tbody, this.filteredPayments);
    }
  },

  renderPaymentsTable(tbody, list) {
    if (!list || list.length === 0) {
      const isFiltered = this.payments.length > 0;
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-5">
            <div class="empty-state-icon mx-auto mb-2" style="width: 56px; height: 56px; font-size: 1.5rem; background: #e0f2fe; color: #0284c7;">
              <i class="bi bi-receipt-cutoff"></i>
            </div>
            <h6 class="fw-bold text-dark mb-1">
              ${isFiltered ? "No Payment Records Match Criteria" : `No Payments Recorded for ${this.selectedBillingMonth || 'this period'}`}
            </h6>
            <p class="text-muted small mb-3">
              ${
                isFiltered
                  ? "Try resetting your filter parameters or selecting a different billing month."
                  : "Record rent receipts for your active residents to track monthly revenue."
              }
            </p>
            <button class="btn btn-primary btn-sm" onclick="PaymentsManager.openRecordModal()">
              <i class="bi bi-cash-stack me-1"></i> Record First Payment
            </button>
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = list
      .map((p) => {
        let badgeClass = "badge-paid";
        let statusLabel = "Paid";
        if (p.status === "partial") {
          badgeClass = "badge-partial";
          statusLabel = "Partial";
        } else if (p.status === "unpaid") {
          badgeClass = "badge-unpaid";
          statusLabel = "Unpaid";
        }

        const dateStr = p.payment_date
          ? new Date(p.payment_date).toLocaleDateString(undefined, {
              year: "numeric",
              month: "short",
              day: "numeric",
            })
          : "-";

        const amountFormatted = `₹${Number(p.amount_paid).toLocaleString("en-IN")}`;
        const dueFormatted = `₹${Number(p.total_due).toLocaleString("en-IN")}`;

        return `
          <tr id="payment-row-${p.id}">
            <td class="align-middle">
              <span class="badge bg-light text-dark border font-monospace px-2 py-1">
                ${this.escapeHtml(p.receipt_number)}
              </span>
              <div class="small text-muted mt-1">
                <i class="bi bi-calendar3 me-1"></i>${dateStr}
              </div>
            </td>

            <td class="align-middle">
              <div class="fw-semibold text-dark">${this.escapeHtml(p.customer_name || "Resident")}</div>
              <div class="small text-muted">
                <span>${this.escapeHtml(p.pg_name || "PG")}</span> • 
                <span class="badge bg-secondary-subtle text-secondary px-1">Rm ${this.escapeHtml(p.room_no || "-")}</span>
              </div>
            </td>

            <td class="align-middle">
              <span class="badge bg-info-subtle text-info fw-semibold px-2 py-1">
                ${this.escapeHtml(p.billing_month)}
              </span>
            </td>

            <td class="align-middle">
              <div class="fw-bold text-success">${amountFormatted}</div>
              ${
                p.total_due > p.amount_paid
                  ? `<div class="small text-danger">Due: ${dueFormatted}</div>`
                  : `<div class="small text-muted">Total: ${dueFormatted}</div>`
              }
            </td>

            <td class="align-middle small">
              <div class="fw-medium text-dark">
                <i class="bi bi-wallet2 me-1 text-primary"></i>${this.escapeHtml(p.payment_mode)}
              </div>
              ${
                p.transaction_reference
                  ? `<div class="text-muted font-monospace" style="font-size: 0.75rem;">Ref: ${this.escapeHtml(p.transaction_reference)}</div>`
                  : ""
              }
            </td>

            <td class="align-middle">
              <span class="badge ${badgeClass} px-2 py-1 rounded-pill">${statusLabel}</span>
            </td>

            <td class="align-middle text-end">
              <div class="btn-group btn-group-sm">
                <button
                  type="button"
                  class="btn btn-outline-primary"
                  onclick="PaymentsManager.openReceiptModal(${p.id})"
                  title="View / Print Receipt"
                >
                  <i class="bi bi-receipt me-1"></i> Receipt
                </button>
                <button
                  type="button"
                  class="btn btn-outline-danger"
                  onclick="PaymentsManager.openDeleteModal(${p.id})"
                  title="Delete Payment Record"
                >
                  <i class="bi bi-trash"></i>
                </button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  },

  openRecordModal(customerId = null, dueAmount = null, billingMonth = null) {
    const form = document.getElementById("recordPaymentForm");
    if (form) form.reset();
    const alertBox = document.getElementById("recordPaymentAlert");
    if (alertBox) alertBox.classList.add("d-none");

    this.populateDropdowns();

    const monthInput = document.getElementById("recordPaymentMonth");
    const dateInput = document.getElementById("recordPaymentDate");
    const custSelect = document.getElementById("recordPaymentCustomer");
    const dueInput = document.getElementById("recordPaymentTotalDue");
    const amountInput = document.getElementById("recordPaymentAmount");

    if (monthInput) monthInput.value = billingMonth || this.selectedBillingMonth;
    if (dateInput) dateInput.value = new Date().toISOString().split("T")[0];

    if (customerId && custSelect) {
      custSelect.value = customerId;
    }

    if (dueAmount && dueInput) {
      dueInput.value = dueAmount;
      if (amountInput) amountInput.value = dueAmount;
    }

    if (this.modals.record) this.modals.record.show();
  },

  async submitRecordPayment(e) {
    e.preventDefault();
    const alertBox = document.getElementById("recordPaymentAlert");
    const submitBtn = document.getElementById("recordPaymentSubmitBtn");
    const spinner = document.getElementById("recordPaymentSpinner");

    if (alertBox) alertBox.classList.add("d-none");

    const custId = parseInt(document.getElementById("recordPaymentCustomer").value);
    const billingMonth = document.getElementById("recordPaymentMonth").value.trim();
    const paymentDate = document.getElementById("recordPaymentDate").value;
    const amountPaid = parseFloat(document.getElementById("recordPaymentAmount").value);
    const totalDue = parseFloat(document.getElementById("recordPaymentTotalDue").value || 0);
    const paymentMode = document.getElementById("recordPaymentMode").value;
    const reference = document.getElementById("recordPaymentRef").value.trim();
    const notes = document.getElementById("recordPaymentNotes").value.trim();

    if (!custId || isNaN(custId)) {
      this.showModalError(alertBox, "Please select a resident.");
      return;
    }
    if (!billingMonth || !/^\d{4}-(0[1-9]|1[0-2])$/.test(billingMonth)) {
      this.showModalError(alertBox, "Please provide a valid billing month (YYYY-MM).");
      return;
    }
    if (isNaN(amountPaid) || amountPaid <= 0) {
      this.showModalError(alertBox, "Please enter a valid payment amount greater than zero.");
      return;
    }

    const payload = {
      customer_id: custId,
      amount_paid: amountPaid,
      total_due: totalDue > 0 ? totalDue : amountPaid,
      billing_month: billingMonth,
      payment_date: paymentDate,
      payment_mode: paymentMode,
      transaction_reference: reference || null,
      notes: notes || null,
    };

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      const created = await apiFetch("/payments", {
        method: "POST",
        body: payload,
      });

      PGsManager.showToast(`Payment recorded! Receipt #${created.receipt_number}`, "success");
      if (this.modals.record) this.modals.record.hide();
      await this.loadPayments();
      await this.loadPaymentStats();
    } catch (err) {
      this.showModalError(alertBox, err.message || "Failed to record payment.");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  async openReceiptModal(paymentId) {
    this.currentReceiptId = paymentId;
    const container = document.getElementById("receiptContent");
    if (container) {
      container.innerHTML = `
        <div class="text-center py-4 text-muted">
          <div class="spinner-border text-primary me-2" role="status"></div>
          Generating receipt preview...
        </div>
      `;
    }

    if (this.modals.receipt) this.modals.receipt.show();

    try {
      const data = await apiFetch(`/payments/${paymentId}/receipt`);
      if (container) {
        this.renderReceipt(container, data);
      }
    } catch (err) {
      if (container) {
        container.innerHTML = `
          <div class="alert alert-danger">
            <i class="bi bi-exclamation-triangle-fill me-1"></i> Failed to load receipt: ${this.escapeHtml(err.message)}
          </div>
        `;
      }
    }
  },

  renderReceipt(container, d) {
    this.lastReceiptData = d;
    const pDate = new Date(d.payment_date).toLocaleDateString(undefined, {
      year: "numeric",
      month: "long",
      day: "numeric",
    });

    container.innerHTML = `
      <div class="p-4 bg-white border rounded-3 shadow-sm printable-receipt-box">
        <!-- Receipt Header -->
        <div class="d-flex justify-content-between align-items-start border-bottom pb-3 mb-3">
          <div>
            <h4 class="fw-bold mb-1 text-primary">${this.escapeHtml(d.property.name)}</h4>
            <div class="small text-muted">${this.escapeHtml(d.property.address || "")}, ${this.escapeHtml(d.property.city || "")}</div>
            <div class="small text-muted"><i class="bi bi-telephone me-1"></i>${this.escapeHtml(d.property.contact_number || "Contact Admin")}</div>
          </div>
          <div class="text-end">
            <span class="badge bg-success-subtle text-success border border-success-subtle px-3 py-1 fs-6">RENT RECEIPT</span>
            <div class="font-monospace fw-bold text-dark mt-2">${this.escapeHtml(d.receipt_number)}</div>
            <div class="small text-muted">Date: ${pDate}</div>
          </div>
        </div>

        <!-- Receipt Details Table -->
        <div class="row g-3 mb-3">
          <div class="col-sm-6">
            <div class="p-2 bg-light rounded small">
              <strong class="text-muted d-block">Received From:</strong>
              <div class="fw-bold text-dark fs-6">${this.escapeHtml(d.customer.name)}</div>
              <div>Phone: +91 ${this.escapeHtml(d.customer.phone)}</div>
              <div>Room ${this.escapeHtml(d.customer.room_no)} ${d.customer.bed_no ? `(Bed: ${this.escapeHtml(d.customer.bed_no)})` : ""}</div>
            </div>
          </div>
          <div class="col-sm-6">
            <div class="p-2 bg-light rounded small">
              <strong class="text-muted d-block">Payment Details:</strong>
              <div>Billing Month: <span class="badge bg-primary-subtle text-primary">${this.escapeHtml(d.billing_month)}</span></div>
              <div>Payment Mode: <strong>${this.escapeHtml(d.payment_mode)}</strong></div>
              ${d.transaction_reference ? `<div>Ref: <code>${this.escapeHtml(d.transaction_reference)}</code></div>` : ""}
            </div>
          </div>
        </div>

        <!-- Payment Breakdown -->
        <div class="table-responsive mb-3">
          <table class="table table-bordered table-sm small align-middle mb-0">
            <thead class="table-light">
              <tr>
                <th>Description</th>
                <th class="text-end">Total Due</th>
                <th class="text-end">Amount Paid</th>
                <th class="text-end">Remaining Balance</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Monthly Accommodation & Maintenance (${this.escapeHtml(d.billing_month)})</td>
                <td class="text-end">₹${Number(d.total_due).toLocaleString("en-IN")}</td>
                <td class="text-end fw-bold text-success">₹${Number(d.amount_paid).toLocaleString("en-IN")}</td>
                <td class="text-end text-danger">₹${Number(d.balance_remaining).toLocaleString("en-IN")}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Footer / Signature & Digital Verification -->
        <div class="row align-items-center pt-3 border-top g-2">
          <div class="col-8">
            <div class="small text-muted">
              <div>Authorized Landlord: <strong>${this.escapeHtml(d.landlord.name)}</strong></div>
              <div>Digital Receipt ID: <span class="badge bg-light text-dark font-monospace">${this.escapeHtml(d.receipt_number)}</span></div>
              <div class="mt-1" style="font-size: 0.72rem;">Digitally verified by PG Management System.</div>
            </div>
          </div>
          <div class="col-4 text-end">
            <img 
              src="https://api.qrserver.com/v1/create-qr-code/?size=90x90&data=${encodeURIComponent(`Receipt:${d.receipt_number}|Paid:₹${d.amount_paid}|Resident:${d.customer.name}|PG:${d.property.name}`)}" 
              alt="Digital Receipt Verification QR" 
              class="border rounded p-1 bg-white shadow-sm" 
              style="width: 68px; height: 68px;"
              title="Digital Receipt Verification"
            />
            <div class="text-muted" style="font-size: 0.65rem;">Verified Receipt</div>
          </div>
        </div>
      </div>
    `;
  },

  async openPendingDuesModal() {
    const container = document.getElementById("pendingDuesList");
    if (container) {
      container.innerHTML = `
        <div class="text-center py-4 text-muted">
          <div class="spinner-border text-warning me-2" role="status"></div>
          Calculating pending balances...
        </div>
      `;
    }

    if (this.modals.pending) this.modals.pending.show();

    try {
      let endpoint = "/payments/pending-dues";
      if (this.selectedBillingMonth) {
        endpoint += `?billing_month=${encodeURIComponent(this.selectedBillingMonth)}`;
      }

      const list = await apiFetch(endpoint);
      this.pendingDues = Array.isArray(list) ? list : [];

      if (!this.pendingDues || this.pendingDues.length === 0) {
        container.innerHTML = `
          <div class="text-center py-4">
            <i class="bi bi-check-circle-fill text-success fs-1 mb-2 d-block"></i>
            <h6 class="fw-bold text-dark">No Pending Dues!</h6>
            <p class="text-muted small mb-0">All active residents have fully cleared their rent for ${this.selectedBillingMonth}.</p>
          </div>
        `;
        return;
      }

      container.innerHTML = `
        <div class="table-responsive">
          <table class="table table-hover table-sm small align-middle mb-0">
            <thead class="table-light">
              <tr>
                <th>Resident & Property</th>
                <th>Room</th>
                <th>Monthly Rent</th>
                <th>Paid So Far</th>
                <th>Pending Balance</th>
                <th class="text-end">Action</th>
              </tr>
            </thead>
            <tbody>
              ${this.pendingDues
                .map(
                  (item) => `
                <tr>
                  <td>
                    <div class="fw-semibold text-dark">${this.escapeHtml(item.customer_name)}</div>
                    <div class="text-muted small">${this.escapeHtml(item.pg_name)}</div>
                  </td>
                  <td>Room ${this.escapeHtml(item.room_no)}</td>
                  <td>₹${Number(item.monthly_rent).toLocaleString("en-IN")}</td>
                  <td class="text-success">₹${Number(item.amount_paid).toLocaleString("en-IN")}</td>
                  <td class="text-danger fw-bold">₹${Number(item.balance_due).toLocaleString("en-IN")}</td>
                  <td class="text-end">
                    <div class="d-flex justify-content-end gap-1">
                      <button
                        type="button"
                        class="btn btn-sm btn-outline-success rounded-pill px-2"
                        title="Send WhatsApp Payment Reminder"
                        onclick="PaymentsManager.sendWhatsAppReminder('${this.escapeHtml(item.customer_name)}', '${this.escapeHtml(item.customer_phone || '')}', ${item.balance_due}, '${this.escapeHtml(item.billing_month)}', '${this.escapeHtml(item.pg_name)}', '${this.escapeHtml(item.room_no)}')"
                      >
                        <i class="bi bi-whatsapp"></i> Remind
                      </button>
                      <button
                        type="button"
                        class="btn btn-sm btn-outline-primary rounded-pill px-2"
                        title="Show UPI QR Code"
                        onclick="PaymentsManager.showUpiQr('${this.escapeHtml(item.customer_name)}', ${item.balance_due}, '${this.escapeHtml(item.billing_month)}', '${this.escapeHtml(item.pg_name)}')"
                      >
                        <i class="bi bi-qr-code"></i> UPI
                      </button>
                      <button
                        class="btn btn-sm btn-primary rounded-pill px-3"
                        onclick="PaymentsManager.modals.pending.hide(); PaymentsManager.openRecordModal(${item.customer_id}, ${item.balance_due}, '${item.billing_month}')"
                      >
                        <i class="bi bi-credit-card me-1"></i> Collect
                      </button>
                    </div>
                  </td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;
    } catch (err) {
      if (container) {
        container.innerHTML = `
          <div class="alert alert-danger small">
            Failed to fetch pending dues: ${this.escapeHtml(err.message)}
          </div>
        `;
      }
    }
  },

  openDeleteModal(paymentId) {
    this.currentDeleteId = paymentId;
    if (this.modals.delete) this.modals.delete.show();
  },

  async confirmDeletePayment() {
    if (!this.currentDeleteId) return;

    const btn = document.getElementById("confirmDeletePaymentBtn");
    const spinner = document.getElementById("deletePaymentSpinner");

    if (btn) btn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      await apiFetch(`/payments/${this.currentDeleteId}`, { method: "DELETE" });
      PGsManager.showToast("Payment record deleted successfully.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      await this.loadPayments();
      await this.loadPaymentStats();
    } catch (err) {
      PGsManager.showToast(err.message || "Failed to delete payment.", "danger");
    } finally {
      if (btn) btn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  showModalError(alertBox, message) {
    if (alertBox) {
      alertBox.textContent = message;
      alertBox.classList.remove("d-none");
    }
  },

  showUpiQr(residentName, amount, billingMonth, pgName) {
    const titleEl = document.getElementById("upiQrModalTitle");
    const subEl = document.getElementById("upiQrModalSubtitle");
    const amtEl = document.getElementById("upiQrAmount");
    const imgEl = document.getElementById("upiQrImage");
    const intentBtn = document.getElementById("upiIntentBtn");

    if (titleEl) titleEl.textContent = `${residentName} - Rent Payment`;
    if (subEl) subEl.textContent = `${pgName || "PG Accommodation"} • Month: ${billingMonth}`;
    if (amtEl) amtEl.textContent = `₹${Number(amount).toLocaleString("en-IN")}`;

    // NPCI UPI URI Specification
    const upiUri = `upi://pay?pa=landlord@upi&pn=${encodeURIComponent(pgName || "PG Manager")}&am=${amount}&cu=INR&tn=${encodeURIComponent(`Rent ${billingMonth} - ${residentName}`)}`;
    const qrUrl = `https://api.qrserver.com/v1/create-qr-code/?size=200x200&margin=4&data=${encodeURIComponent(upiUri)}`;

    if (imgEl) {
      imgEl.src = qrUrl;
    }

    if (intentBtn) {
      intentBtn.href = upiUri;
      intentBtn.classList.remove("d-none");
    }

    const modalEl = document.getElementById("upiQrModal");
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  },

  sendWhatsAppReminder(customerName, phone, balanceDue, billingMonth, pgName, roomNo) {
    let cleanPhone = (phone || "").replace(/\D/g, "");
    if (cleanPhone.length === 10) {
      cleanPhone = "91" + cleanPhone;
    }
    const message = `Hello ${customerName}, this is a gentle reminder regarding your pending rent for Room ${roomNo || "-"} at ${pgName || "the PG"}.
Billing Month: ${billingMonth}
Pending Balance: ₹${Number(balanceDue).toLocaleString("en-IN")}

Kindly arrange to clear the dues at your earliest convenience via UPI or bank transfer. Thank you!`;

    const url = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(message)}`;
    window.open(url, "_blank");
  },

  shareReceiptWhatsApp() {
    if (!this.lastReceiptData) return;
    const d = this.lastReceiptData;
    let cleanPhone = (d.customer && d.customer.phone ? d.customer.phone : "").replace(/\D/g, "");
    if (cleanPhone.length === 10) {
      cleanPhone = "91" + cleanPhone;
    }
    const message = `Dear ${d.customer.name}, here is your rent payment confirmation:
Receipt No: ${d.receipt_number}
Property: ${d.property.name} (Room ${d.customer.room_no})
Billing Month: ${d.billing_month}
Amount Paid: ₹${Number(d.amount_paid).toLocaleString("en-IN")}
Balance Due: ₹${Number(d.balance_remaining).toLocaleString("en-IN")}
Status: ${d.status.toUpperCase()}

Thank you for your timely payment!`;

    const url = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(message)}`;
    window.open(url, "_blank");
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

// Initialize PaymentsManager on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  PaymentsManager.init();
});
