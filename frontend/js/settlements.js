/**
 * Settlements & Move-Out Clearance Management Module
 * Connects with /api/settlements endpoints:
 * - Real-time statistics (total deposits, refunds, deductions retained)
 * - Move-out candidate evaluation & auto-dues deduction
 * - Room inspection checklist & physical handover records
 * - Deposit refund settlement calculation & payout tracking
 * - Printable No-Dues Clearance Certificate generation
 */

const SettlementsManager = {
  settlements: [],
  candidates: [],
  currentCandidate: null,
  currentCertificate: null,
  activeFilterPg: "",
  activeFilterStatus: "",
  activeSearchQuery: "",

  modals: {
    create: null,
    edit: null,
    certificate: null,
    delete: null,
  },

  init() {
    const createModalEl = document.getElementById("createSettlementModal");
    const editModalEl = document.getElementById("editSettlementModal");
    const certModalEl = document.getElementById("certificateModal");
    const deleteModalEl = document.getElementById("deleteSettlementModal");

    if (createModalEl && window.bootstrap) {
      this.modals.create = new bootstrap.Modal(createModalEl);
    }
    if (editModalEl && window.bootstrap) {
      this.modals.edit = new bootstrap.Modal(editModalEl);
    }
    if (certModalEl && window.bootstrap) {
      this.modals.certificate = new bootstrap.Modal(certModalEl);
    }
    if (deleteModalEl && window.bootstrap) {
      this.modals.delete = new bootstrap.Modal(deleteModalEl);
    }

    this.bindEvents();
    this.loadStats();
    this.loadSettlements();
  },

  bindEvents() {
    // PG Filter change
    const pgFilter = document.getElementById("settlementsPgFilter");
    if (pgFilter) {
      pgFilter.addEventListener("change", (e) => {
        this.activeFilterPg = e.target.value;
        this.loadSettlements();
      });
    }

    // Status Filter change
    const statusFilter = document.getElementById("settlementsStatusFilter");
    if (statusFilter) {
      statusFilter.addEventListener("change", (e) => {
        this.activeFilterStatus = e.target.value;
        this.loadSettlements();
      });
    }

    // Search input
    const searchInput = document.getElementById("settlementsSearchInput");
    if (searchInput) {
      let debounceTimer;
      searchInput.addEventListener("input", (e) => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
          this.activeSearchQuery = e.target.value.trim();
          this.loadSettlements();
        }, 300);
      });
    }

    // Refresh button
    const refreshBtn = document.getElementById("refreshSettlementsBtn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        this.loadStats();
        this.loadSettlements();
      });
    }

    // Open create settlement button
    const openCreateBtn = document.getElementById("openCreateSettlementBtn");
    if (openCreateBtn) {
      openCreateBtn.addEventListener("click", () => this.openCreateModal());
    }

    // Resident selection inside Create Modal (triggers auto-calculation)
    const residentSelect = document.getElementById("settlementResidentSelect");
    if (residentSelect) {
      residentSelect.addEventListener("change", (e) => {
        const custId = e.target.value;
        if (custId) {
          this.fetchCandidateDetails(custId);
        } else {
          this.resetCandidateForm();
        }
      });
    }

    // Real-time deduction calculator inputs
    const deductionInputs = [
      "settleUnpaidRent",
      "settleUtilityCharges",
      "settleDamageCharges",
      "settleCleaningCharges",
      "settleOtherDeductions",
      "settleDepositHeld",
    ];
    deductionInputs.forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("input", () => this.recalculateNetRefund());
      }
    });

    // Create Settlement form submission
    const createForm = document.getElementById("createSettlementForm");
    if (createForm) {
      createForm.addEventListener("submit", (e) => this.handleCreateSettlement(e));
    }

    // Edit Settlement form submission
    const editForm = document.getElementById("editSettlementForm");
    if (editForm) {
      editForm.addEventListener("submit", (e) => this.handleUpdateSettlement(e));
    }

    // Confirm Delete button
    const confirmDeleteBtn = document.getElementById("confirmDeleteSettlementBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.handleDeleteSettlement());
    }

    // Print certificate button
    const printCertBtn = document.getElementById("printCertificateBtn");
    if (printCertBtn) {
      printCertBtn.addEventListener("click", () => {
        window.print();
      });
    }
  },

  async loadStats() {
    try {
      const stats = await apiFetch("/settlements/stats");
      const totalEl = document.getElementById("settleStatTotal");
      const pendingEl = document.getElementById("settleStatPending");
      const refundedEl = document.getElementById("settleStatRefunded");
      const deductionsEl = document.getElementById("settleStatDeductions");
      const depositsEl = document.getElementById("settleStatActiveDeposits");

      if (totalEl) totalEl.textContent = stats.total_settlements || 0;
      if (pendingEl) pendingEl.textContent = stats.pending_inspections || 0;
      if (refundedEl) refundedEl.textContent = `₹${(stats.total_refunded_amount || 0).toLocaleString("en-IN")}`;
      if (deductionsEl) deductionsEl.textContent = `₹${(stats.total_deductions_retained || 0).toLocaleString("en-IN")}`;
      if (depositsEl) depositsEl.textContent = `₹${(stats.total_deposits_held_in_system || 0).toLocaleString("en-IN")}`;

      // Navigation badge
      const navBadge = document.getElementById("settlementsNavBadge");
      if (navBadge) {
        navBadge.textContent = stats.pending_inspections || 0;
        navBadge.classList.toggle("d-none", (stats.pending_inspections || 0) === 0);
      }
    } catch (err) {
      console.error("[Settlements] Error loading stats:", err);
    }
  },

  async loadSettlements() {
    const tableBody = document.getElementById("settlementsTableBody");
    const emptyState = document.getElementById("settlementsEmptyState");
    const loadingState = document.getElementById("settlementsLoadingState");

    if (loadingState) loadingState.classList.remove("d-none");
    if (emptyState) emptyState.classList.add("d-none");
    if (tableBody) tableBody.innerHTML = "";

    try {
      let queryParams = [];
      if (this.activeFilterPg) queryParams.push(`pg_id=${encodeURIComponent(this.activeFilterPg)}`);
      if (this.activeFilterStatus) queryParams.push(`status=${encodeURIComponent(this.activeFilterStatus)}`);
      if (this.activeSearchQuery) queryParams.push(`search=${encodeURIComponent(this.activeSearchQuery)}`);

      const url = `/settlements${queryParams.length > 0 ? "?" + queryParams.join("&") : ""}`;
      const data = await apiFetch(url);
      this.settlements = data || [];

      if (loadingState) loadingState.classList.add("d-none");

      if (this.settlements.length === 0) {
        if (emptyState) emptyState.classList.remove("d-none");
        return;
      }

      if (tableBody) {
        tableBody.innerHTML = this.settlements.map((s) => this.renderSettlementRow(s)).join("");
      }
    } catch (err) {
      console.error("[Settlements] Error loading settlements:", err);
      if (loadingState) loadingState.classList.add("d-none");
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="8" class="text-center text-danger py-4"><i class="bi bi-exclamation-triangle me-2"></i>Failed to load settlements: ${this.escapeHtml(err.message)}</td></tr>`;
      }
    }
  },

  renderSettlementRow(s) {
    const statusBadges = {
      pending: '<span class="badge bg-warning-subtle text-warning border border-warning-subtle px-2 py-1"><i class="bi bi-clock-history me-1"></i>Pending Inspection</span>',
      under_inspection: '<span class="badge bg-info-subtle text-info border border-info-subtle px-2 py-1"><i class="bi bi-search me-1"></i>Under Inspection</span>',
      approved: '<span class="badge bg-primary-subtle text-primary border border-primary-subtle px-2 py-1"><i class="bi bi-check2-circle me-1"></i>Approved</span>',
      refunded: '<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-cash-stack me-1"></i>Refunded</span>',
      forfeited: '<span class="badge bg-danger-subtle text-danger border border-danger-subtle px-2 py-1"><i class="bi bi-x-circle me-1"></i>Forfeited</span>',
    };

    const statusBadge = statusBadges[s.status] || `<span class="badge bg-secondary px-2 py-1">${s.status}</span>`;
    const vacateDateFormatted = s.vacate_date ? new Date(s.vacate_date).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "-";
    const depositFormatted = `₹${(s.security_deposit_held || 0).toLocaleString("en-IN")}`;
    const deductionsFormatted = s.total_deductions > 0 ? `<span class="text-danger fw-semibold">-₹${(s.total_deductions || 0).toLocaleString("en-IN")}</span>` : `<span class="text-muted">₹0</span>`;
    const refundFormatted = `<span class="text-success fw-bold">₹${(s.net_refund_amount || 0).toLocaleString("en-IN")}</span>`;

    const inspectionPill = s.room_inspection_passed
      ? '<span class="badge bg-success-subtle text-success small" title="Inspection Passed"><i class="bi bi-check-lg"></i> Passed</span>'
      : '<span class="badge bg-danger-subtle text-danger small" title="Inspection Incomplete"><i class="bi bi-exclamation-circle"></i> Pending</span>';

    return `
      <tr class="align-middle">
        <td>
          <div class="fw-bold text-dark font-monospace small">${this.escapeHtml(s.settlement_number)}</div>
          <div class="text-muted" style="font-size: 0.75rem;">Vacate: ${vacateDateFormatted}</div>
        </td>
        <td>
          <div class="fw-semibold text-dark">${this.escapeHtml(s.customer_name)}</div>
          <div class="text-muted small"><i class="bi bi-telephone me-1"></i>${this.escapeHtml(s.customer_phone)}</div>
        </td>
        <td>
          <div class="small fw-medium">${this.escapeHtml(s.pg_name || "-")}</div>
          <div class="text-secondary small">Room ${this.escapeHtml(s.room_no || "-")} · ${this.escapeHtml(s.bed_no || "-")}</div>
        </td>
        <td>
          <div>${inspectionPill}</div>
          <div class="text-muted" style="font-size: 0.75rem;">${s.keys_returned ? '<i class="bi bi-key-fill text-primary"></i> Keys' : '<i class="bi bi-key text-muted"></i> No Keys'}</div>
        </td>
        <td class="text-end">
          <div class="small">${depositFormatted}</div>
          <div style="font-size: 0.75rem;">${deductionsFormatted}</div>
        </td>
        <td class="text-end">
          <div>${refundFormatted}</div>
          <div class="text-muted" style="font-size: 0.75rem;">${s.refund_payment_mode || "Unpaid"}</div>
        </td>
        <td class="text-center">
          ${statusBadge}
        </td>
        <td class="text-end">
          <div class="btn-group btn-group-sm">
            <button class="btn btn-outline-primary" onclick="SettlementsManager.viewCertificate(${s.id})" title="Print No-Dues Certificate">
              <i class="bi bi-file-earmark-check"></i>
            </button>
            <button class="btn btn-outline-secondary" onclick="SettlementsManager.openEditModal(${s.id})" title="Edit Inspection & Payout">
              <i class="bi bi-pencil"></i>
            </button>
            <button class="btn btn-outline-danger" onclick="SettlementsManager.openDeleteModal(${s.id}, '${this.escapeHtml(s.settlement_number)}')" title="Delete Settlement">
              <i class="bi bi-trash"></i>
            </button>
          </div>
        </td>
      </tr>
    `;
  },

  async openCreateModal() {
    // Populate residents dropdown
    const select = document.getElementById("settlementResidentSelect");
    if (!select) return;

    select.innerHTML = '<option value="">-- Choose a Resident to Settle --</option>';

    try {
      // Fetch residents list
      const customers = await apiFetch("/customers?limit=300");
      customers.forEach((c) => {
        const option = document.createElement("option");
        option.value = c.id;
        const statusTag = c.status === "active" ? "[Active]" : "[Vacated]";
        option.textContent = `${statusTag} ${c.name} (Room ${c.room_no || "-"} · ${c.pg_name || "PG"})`;
        select.appendChild(option);
      });

      this.resetCandidateForm();
      const today = new Date().toISOString().split("T")[0];
      const vacateDateEl = document.getElementById("settleVacateDate");
      if (vacateDateEl) vacateDateEl.value = today;

      const noticeDateEl = document.getElementById("settleNoticeDate");
      if (noticeDateEl) noticeDateEl.value = today;

      if (this.modals.create) this.modals.create.show();
    } catch (err) {
      console.error("[Settlements] Error fetching residents for create modal:", err);
      this.showToast("Failed to load residents: " + err.message, "danger");
    }
  },

  async fetchCandidateDetails(customerId) {
    const cardEl = document.getElementById("candidateInfoCard");
    const spinnerEl = document.getElementById("candidateLoadingSpinner");
    if (spinnerEl) spinnerEl.classList.remove("d-none");
    if (cardEl) cardEl.classList.add("d-none");

    try {
      const candidate = await apiFetch(`/settlements/candidate/${customerId}`);
      this.currentCandidate = candidate;

      if (spinnerEl) spinnerEl.classList.add("d-none");
      if (cardEl) cardEl.classList.remove("d-none");

      // Fill preview card
      document.getElementById("candidateCardName").textContent = candidate.customer_name;
      document.getElementById("candidateCardRoom").textContent = `Room ${candidate.room_no || "-"} (${candidate.bed_no || "-"}) · ${candidate.pg_name || "-"}`;
      document.getElementById("candidateCardDeposit").textContent = `₹${candidate.security_deposit_held.toLocaleString("en-IN")}`;
      document.getElementById("candidateCardPendingRent").textContent = `₹${candidate.calculated_pending_dues.toLocaleString("en-IN")}`;

      // Populate financial fields
      document.getElementById("settleDepositHeld").value = candidate.security_deposit_held;
      document.getElementById("settleUnpaidRent").value = candidate.calculated_pending_dues;
      document.getElementById("settleUtilityCharges").value = 0;
      document.getElementById("settleDamageCharges").value = 0;
      document.getElementById("settleCleaningCharges").value = 0;
      document.getElementById("settleOtherDeductions").value = 0;

      // Suggest reasons if pending rent exists
      const reasonEl = document.getElementById("settleDeductionReasons");
      if (reasonEl && candidate.calculated_pending_dues > 0) {
        reasonEl.value = `Pending rent deduction of ₹${candidate.calculated_pending_dues.toLocaleString("en-IN")}`;
      }

      this.recalculateNetRefund();
    } catch (err) {
      console.error("[Settlements] Error evaluating candidate:", err);
      if (spinnerEl) spinnerEl.classList.add("d-none");
      this.showToast("Failed to fetch resident settlement details: " + err.message, "danger");
    }
  },

  recalculateNetRefund() {
    const deposit = parseFloat(document.getElementById("settleDepositHeld")?.value) || 0;
    const unpaidRent = parseFloat(document.getElementById("settleUnpaidRent")?.value) || 0;
    const utility = parseFloat(document.getElementById("settleUtilityCharges")?.value) || 0;
    const damages = parseFloat(document.getElementById("settleDamageCharges")?.value) || 0;
    const cleaning = parseFloat(document.getElementById("settleCleaningCharges")?.value) || 0;
    const other = parseFloat(document.getElementById("settleOtherDeductions")?.value) || 0;

    const totalDeductions = unpaidRent + utility + damages + cleaning + other;
    const netRefund = Math.max(0, deposit - totalDeductions);

    const totalDeductionsDisplay = document.getElementById("settleTotalDeductionsDisplay");
    const netRefundDisplay = document.getElementById("settleNetRefundDisplay");

    if (totalDeductionsDisplay) totalDeductionsDisplay.textContent = `₹${totalDeductions.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
    if (netRefundDisplay) netRefundDisplay.textContent = `₹${netRefund.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
  },

  resetCandidateForm() {
    this.currentCandidate = null;
    const cardEl = document.getElementById("candidateInfoCard");
    if (cardEl) cardEl.classList.add("d-none");

    document.getElementById("settleDepositHeld").value = 0;
    document.getElementById("settleUnpaidRent").value = 0;
    document.getElementById("settleUtilityCharges").value = 0;
    document.getElementById("settleDamageCharges").value = 0;
    document.getElementById("settleCleaningCharges").value = 0;
    document.getElementById("settleOtherDeductions").value = 0;
    document.getElementById("settleDeductionReasons").value = "";
    document.getElementById("settleInspectionNotes").value = "";

    this.recalculateNetRefund();
  },

  async handleCreateSettlement(e) {
    e.preventDefault();
    const alertBox = document.getElementById("createSettlementAlert");
    const submitBtn = document.getElementById("submitCreateSettlementBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (submitBtn) submitBtn.disabled = true;

    const custId = parseInt(document.getElementById("settlementResidentSelect").value);
    if (!custId) {
      if (alertBox) {
        alertBox.textContent = "Please select a resident to process clearance.";
        alertBox.classList.remove("d-none");
      }
      if (submitBtn) submitBtn.disabled = false;
      return;
    }

    const payload = {
      customer_id: custId,
      vacate_date: document.getElementById("settleVacateDate").value,
      notice_date: document.getElementById("settleNoticeDate").value || null,
      keys_returned: document.getElementById("settleKeysReturned").checked,
      room_inspection_passed: document.getElementById("settleInspectionPassed").checked,
      inspection_notes: document.getElementById("settleInspectionNotes").value.trim() || null,
      inventory_checklist: document.getElementById("settleInventoryChecklist").value.trim() || null,
      security_deposit_held: parseFloat(document.getElementById("settleDepositHeld").value) || 0,
      unpaid_rent_deduction: parseFloat(document.getElementById("settleUnpaidRent").value) || 0,
      utility_charges_deduction: parseFloat(document.getElementById("settleUtilityCharges").value) || 0,
      damage_repair_deduction: parseFloat(document.getElementById("settleDamageCharges").value) || 0,
      cleaning_charges_deduction: parseFloat(document.getElementById("settleCleaningCharges").value) || 0,
      other_deductions: parseFloat(document.getElementById("settleOtherDeductions").value) || 0,
      deduction_reasons: document.getElementById("settleDeductionReasons").value.trim() || null,
      status: document.getElementById("settleStatusSelect").value,
      refund_payment_mode: document.getElementById("settlePaymentMode").value || null,
      refund_transaction_ref: document.getElementById("settleTransactionRef").value.trim() || null,
      refund_paid_date: document.getElementById("settlePaidDate").value || null,
      tenant_bank_account: document.getElementById("settleBankAccount").value.trim() || null,
      tenant_forwarding_address: document.getElementById("settleForwardingAddress").value.trim() || null,
      auto_vacate_customer: document.getElementById("settleAutoVacate").checked,
    };

    try {
      const res = await apiFetch("/settlements", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast(`Move-out clearance ${res.settlement_number} created successfully!`, "success");
      if (this.modals.create) this.modals.create.hide();
      this.loadStats();
      this.loadSettlements();
      if (typeof CustomersManager !== "undefined" && CustomersManager.loadCustomers) {
        CustomersManager.loadCustomers();
      }
    } catch (err) {
      console.error("[Settlements] Create settlement failed:", err);
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to create settlement.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async openEditModal(settlementId) {
    try {
      const s = await apiFetch(`/settlements/${settlementId}`);
      document.getElementById("editSettleId").value = s.id;
      document.getElementById("editSettleNumber").textContent = s.settlement_number;
      document.getElementById("editSettleResident").textContent = `${s.customer_name} (Room ${s.room_no || "-"})`;
      document.getElementById("editSettleDepositDisplay").textContent = `₹${s.security_deposit_held.toLocaleString("en-IN")}`;

      document.getElementById("editSettleVacateDate").value = s.vacate_date || "";
      document.getElementById("editSettleKeysReturned").checked = s.keys_returned;
      document.getElementById("editSettleInspectionPassed").checked = s.room_inspection_passed;
      document.getElementById("editSettleInspectionNotes").value = s.inspection_notes || "";
      document.getElementById("editSettleInventoryChecklist").value = s.inventory_checklist || "";

      document.getElementById("editSettleUnpaidRent").value = s.unpaid_rent_deduction || 0;
      document.getElementById("editSettleUtilityCharges").value = s.utility_charges_deduction || 0;
      document.getElementById("editSettleDamageCharges").value = s.damage_repair_deduction || 0;
      document.getElementById("editSettleCleaningCharges").value = s.cleaning_charges_deduction || 0;
      document.getElementById("editSettleOtherDeductions").value = s.other_deductions || 0;
      document.getElementById("editSettleDeductionReasons").value = s.deduction_reasons || "";

      document.getElementById("editSettleStatusSelect").value = s.status;
      document.getElementById("editSettlePaymentMode").value = s.refund_payment_mode || "";
      document.getElementById("editSettleTransactionRef").value = s.refund_transaction_ref || "";
      document.getElementById("editSettlePaidDate").value = s.refund_paid_date || "";
      document.getElementById("editSettleBankAccount").value = s.tenant_bank_account || "";
      document.getElementById("editSettleForwardingAddress").value = s.tenant_forwarding_address || "";

      this.recalculateEditNetRefund(s.security_deposit_held);

      const alertBox = document.getElementById("editSettlementAlert");
      if (alertBox) alertBox.classList.add("d-none");

      if (this.modals.edit) this.modals.edit.show();
    } catch (err) {
      console.error("[Settlements] Error opening edit modal:", err);
      this.showToast("Failed to fetch settlement details: " + err.message, "danger");
    }
  },

  recalculateEditNetRefund(depositHeld) {
    const deposit = depositHeld || 0;
    const unpaidRent = parseFloat(document.getElementById("editSettleUnpaidRent")?.value) || 0;
    const utility = parseFloat(document.getElementById("editSettleUtilityCharges")?.value) || 0;
    const damages = parseFloat(document.getElementById("editSettleDamageCharges")?.value) || 0;
    const cleaning = parseFloat(document.getElementById("editSettleCleaningCharges")?.value) || 0;
    const other = parseFloat(document.getElementById("editSettleOtherDeductions")?.value) || 0;

    const totalDeductions = unpaidRent + utility + damages + cleaning + other;
    const netRefund = Math.max(0, deposit - totalDeductions);

    const netRefundDisplay = document.getElementById("editSettleNetRefundDisplay");
    if (netRefundDisplay) netRefundDisplay.textContent = `₹${netRefund.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
  },

  async handleUpdateSettlement(e) {
    e.preventDefault();
    const settleId = document.getElementById("editSettleId").value;
    const alertBox = document.getElementById("editSettlementAlert");
    const submitBtn = document.getElementById("submitEditSettlementBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (submitBtn) submitBtn.disabled = true;

    const payload = {
      vacate_date: document.getElementById("editSettleVacateDate").value,
      keys_returned: document.getElementById("editSettleKeysReturned").checked,
      room_inspection_passed: document.getElementById("editSettleInspectionPassed").checked,
      inspection_notes: document.getElementById("editSettleInspectionNotes").value.trim() || null,
      inventory_checklist: document.getElementById("editSettleInventoryChecklist").value.trim() || null,
      unpaid_rent_deduction: parseFloat(document.getElementById("editSettleUnpaidRent").value) || 0,
      utility_charges_deduction: parseFloat(document.getElementById("editSettleUtilityCharges").value) || 0,
      damage_repair_deduction: parseFloat(document.getElementById("editSettleDamageCharges").value) || 0,
      cleaning_charges_deduction: parseFloat(document.getElementById("editSettleCleaningCharges").value) || 0,
      other_deductions: parseFloat(document.getElementById("editSettleOtherDeductions").value) || 0,
      deduction_reasons: document.getElementById("editSettleDeductionReasons").value.trim() || null,
      status: document.getElementById("editSettleStatusSelect").value,
      refund_payment_mode: document.getElementById("editSettlePaymentMode").value || null,
      refund_transaction_ref: document.getElementById("editSettleTransactionRef").value.trim() || null,
      refund_paid_date: document.getElementById("editSettlePaidDate").value || null,
      tenant_bank_account: document.getElementById("editSettleBankAccount").value.trim() || null,
      tenant_forwarding_address: document.getElementById("editSettleForwardingAddress").value.trim() || null,
    };

    try {
      const res = await apiFetch(`/settlements/${settleId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });

      this.showToast(`Settlement ${res.settlement_number} updated successfully!`, "success");
      if (this.modals.edit) this.modals.edit.hide();
      this.loadStats();
      this.loadSettlements();
      if (typeof CustomersManager !== "undefined" && CustomersManager.loadCustomers) {
        CustomersManager.loadCustomers();
      }
    } catch (err) {
      console.error("[Settlements] Update settlement failed:", err);
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to update settlement.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async viewCertificate(settlementId) {
    try {
      const cert = await apiFetch(`/settlements/${settlementId}/certificate`);
      this.currentCertificate = cert;

      // Populate certificate fields
      document.getElementById("certSettlementNo").textContent = cert.settlement_number;
      document.getElementById("certIssueDate").textContent = new Date(cert.issue_date).toLocaleDateString("en-IN", { day: "2-digit", month: "long", year: "numeric" });
      document.getElementById("certPgName").textContent = cert.property_name;
      document.getElementById("certPgAddress").textContent = cert.property_address || "-";
      document.getElementById("certPgContact").textContent = cert.property_contact || "-";
      document.getElementById("certLandlord").textContent = cert.landlord_name;

      document.getElementById("certResidentName").textContent = cert.resident_name;
      document.getElementById("certResidentPhone").textContent = cert.resident_phone;
      document.getElementById("certRoomBed").textContent = `Room ${cert.room_no || "-"} · Bed ${cert.bed_no || "-"}`;
      document.getElementById("certStayDuration").textContent = cert.stay_duration;

      document.getElementById("certInspectionRemarks").textContent = cert.inspection_remarks || "Room handover verified and key received.";
      document.getElementById("certDepositHeld").textContent = `₹${cert.security_deposit.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certUnpaidRent").textContent = `₹${cert.unpaid_rent_deduction.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certDamageCharges").textContent = `₹${cert.damages_deduction.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certCleaningCharges").textContent = `₹${cert.cleaning_deduction.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certUtilityCharges").textContent = `₹${cert.utility_deduction.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certOtherDeductions").textContent = `₹${cert.other_deduction.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certTotalDeductions").textContent = `₹${cert.total_deductions.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
      document.getElementById("certNetRefund").textContent = `₹${cert.net_refund_amount.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;

      document.getElementById("certPayoutMode").textContent = cert.payout_mode || "Pending";
      document.getElementById("certTxnRef").textContent = cert.transaction_ref || "-";
      document.getElementById("certStatusBadge").textContent = cert.refund_status;
      document.getElementById("certHash").textContent = cert.certificate_verification_hash;

      if (this.modals.certificate) this.modals.certificate.show();
    } catch (err) {
      console.error("[Settlements] Error fetching certificate:", err);
      this.showToast("Failed to generate certificate: " + err.message, "danger");
    }
  },

  openDeleteModal(id, number) {
    document.getElementById("deleteSettleId").value = id;
    document.getElementById("deleteSettleNumberDisplay").textContent = number;
    if (this.modals.delete) this.modals.delete.show();
  },

  async handleDeleteSettlement() {
    const id = document.getElementById("deleteSettleId").value;
    const confirmBtn = document.getElementById("confirmDeleteSettlementBtn");
    if (confirmBtn) confirmBtn.disabled = true;

    try {
      await apiFetch(`/settlements/${id}`, { method: "DELETE" });
      this.showToast("Settlement record deleted.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      this.loadStats();
      this.loadSettlements();
    } catch (err) {
      console.error("[Settlements] Error deleting settlement:", err);
      this.showToast("Failed to delete settlement: " + err.message, "danger");
    } finally {
      if (confirmBtn) confirmBtn.disabled = false;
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
  },
};

// Initialize when DOM content is ready
document.addEventListener("DOMContentLoaded", () => {
  SettlementsManager.init();
});
