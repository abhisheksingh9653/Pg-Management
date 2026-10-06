/**
 * Customers / Residents Management Module
 * Connects with /api/customers endpoints (CRUD, search, stats, vacate, ID document upload)
 */

const CustomersManager = {
  customers: [],
  filteredCustomers: [],
  currentEditId: null,
  currentDeleteId: null,
  currentVacateId: null,
  currentViewId: null,
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const addModalEl = document.getElementById("addCustomerModal");
    const editModalEl = document.getElementById("editCustomerModal");
    const viewModalEl = document.getElementById("viewCustomerModal");
    const vacateModalEl = document.getElementById("vacateCustomerModal");
    const deleteModalEl = document.getElementById("deleteCustomerModal");

    if (addModalEl && window.bootstrap) this.modals.add = new bootstrap.Modal(addModalEl);
    if (editModalEl && window.bootstrap) this.modals.edit = new bootstrap.Modal(editModalEl);
    if (viewModalEl && window.bootstrap) this.modals.view = new bootstrap.Modal(viewModalEl);
    if (vacateModalEl && window.bootstrap) this.modals.vacate = new bootstrap.Modal(vacateModalEl);
    if (deleteModalEl && window.bootstrap) this.modals.delete = new bootstrap.Modal(deleteModalEl);

    // Bind event listeners
    this.bindEvents();

    // Load initial customers
    this.loadCustomers();
    this.loadCustomerStats();
  },

  bindEvents() {
    // Add customer form submit
    const addForm = document.getElementById("addCustomerForm");
    if (addForm) {
      addForm.addEventListener("submit", (e) => this.submitAddCustomer(e));
    }

    // Edit customer form submit
    const editForm = document.getElementById("editCustomerForm");
    if (editForm) {
      editForm.addEventListener("submit", (e) => this.submitEditCustomer(e));
    }

    // Vacate confirm button
    const confirmVacateBtn = document.getElementById("confirmVacateCustomerBtn");
    if (confirmVacateBtn) {
      confirmVacateBtn.addEventListener("click", () => this.confirmVacateCustomer());
    }

    // Delete confirm button
    const confirmDeleteBtn = document.getElementById("confirmDeleteCustomerBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeleteCustomer());
    }

    // Document upload form
    const docUploadForm = document.getElementById("customerDocUploadForm");
    if (docUploadForm) {
      docUploadForm.addEventListener("submit", (e) => this.submitUploadDocument(e));
    }

    // Search and filter triggers
    const searchInput = document.getElementById("customerSearchInput");
    const pgFilter = document.getElementById("customerPgFilter");
    const statusFilter = document.getElementById("customerStatusFilter");
    const refreshBtn = document.getElementById("refreshCustomersBtn");

    if (searchInput) searchInput.addEventListener("input", () => this.applyLocalFilters());
    if (pgFilter) pgFilter.addEventListener("change", () => this.applyLocalFilters());
    if (statusFilter) statusFilter.addEventListener("change", () => this.applyLocalFilters());

    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        this.loadCustomers();
        this.loadCustomerStats();
      });
    }

    // Populate PG dropdowns when modals or filters open
    this.populatePgDropdowns();
  },

  populatePgDropdowns() {
    const pgs = PGsManager.pgs || [];

    // Filter dropdown in toolbar
    const filterSelect = document.getElementById("customerPgFilter");
    if (filterSelect) {
      const currentVal = filterSelect.value;
      filterSelect.innerHTML = `<option value="all">All Properties</option>` +
        pgs.map((p) => `<option value="${p.id}">${this.escapeHtml(p.name)} (${this.escapeHtml(p.city || "")})</option>`).join("");
      filterSelect.value = currentVal || "all";
    }

    // Add modal PG select
    const addSelect = document.getElementById("addCustomerPgId");
    if (addSelect) {
      addSelect.innerHTML = `<option value="" disabled selected>-- Select PG Property --</option>` +
        pgs.filter(p => p.status === 'active').map((p) => `<option value="${p.id}">${this.escapeHtml(p.name)} (${this.escapeHtml(p.city || "")})</option>`).join("");
    }

    // Edit modal PG select
    const editSelect = document.getElementById("editCustomerPgId");
    if (editSelect) {
      editSelect.innerHTML = pgs.map((p) => `<option value="${p.id}">${this.escapeHtml(p.name)} (${this.escapeHtml(p.city || "")})</option>`).join("");
    }
  },

  async loadCustomers() {
    const container = document.getElementById("customersTableBody");
    if (container) {
      container.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-4 text-muted">
            <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
            Loading residents data...
          </td>
        </tr>
      `;
    }

    try {
      const data = await apiFetch("/customers");
      this.customers = Array.isArray(data) ? data : [];
      this.populatePgDropdowns();
      this.applyLocalFilters();
      this.loadCustomerStats();
    } catch (error) {
      console.error("Failed to load customers:", error);
      if (container) {
        container.innerHTML = `
          <tr>
            <td colspan="7" class="text-center py-4 text-danger">
              <i class="bi bi-exclamation-triangle-fill me-1"></i>
              Failed to load residents: ${this.escapeHtml(error.message)}
            </td>
          </tr>
        `;
      }
    }
  },

  async loadCustomerStats() {
    try {
      const stats = await apiFetch("/customers/stats");
      const totalEl = document.getElementById("statTotalResidentsCount");
      const activeEl = document.getElementById("statActiveResidentsCount");
      const vacatedEl = document.getElementById("statVacatedResidentsCount");
      const rentRollEl = document.getElementById("statMonthlyRentRoll");

      if (totalEl) totalEl.textContent = stats.total_customers;
      if (activeEl) activeEl.textContent = stats.active_customers;
      if (vacatedEl) vacatedEl.textContent = stats.vacated_customers;
      if (rentRollEl) {
        rentRollEl.textContent = `₹${Number(stats.total_monthly_rent).toLocaleString("en-IN")}`;
      }
    } catch (e) {
      console.warn("Could not load customer stats:", e);
    }
  },

  applyLocalFilters() {
    const searchInput = document.getElementById("customerSearchInput");
    const pgFilter = document.getElementById("customerPgFilter");
    const statusFilter = document.getElementById("customerStatusFilter");

    const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
    const pgId = pgFilter ? pgFilter.value : "all";
    const status = statusFilter ? statusFilter.value : "all";

    this.filteredCustomers = this.customers.filter((c) => {
      const matchesSearch =
        !query ||
        (c.name && c.name.toLowerCase().includes(query)) ||
        (c.phone && c.phone.includes(query)) ||
        (c.room_no && c.room_no.toLowerCase().includes(query)) ||
        (c.bed_no && c.bed_no.toLowerCase().includes(query)) ||
        (c.pg_name && c.pg_name.toLowerCase().includes(query));

      const matchesPg = pgId === "all" || String(c.pg_id) === String(pgId);
      const matchesStatus = status === "all" || c.status === status;

      return matchesSearch && matchesPg && matchesStatus;
    });

    const tbody = document.getElementById("customersTableBody");
    const countBadge = document.getElementById("customerResultCount");

    if (countBadge) {
      countBadge.textContent = `${this.filteredCustomers.length} Residents`;
    }

    if (tbody) {
      this.renderCustomerTable(tbody, this.filteredCustomers);
    }
  },

  renderCustomerTable(tbody, list) {
    if (!list || list.length === 0) {
      const isFiltered = this.customers.length > 0;
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-5">
            <div class="empty-state-icon mx-auto mb-2" style="width: 56px; height: 56px; font-size: 1.5rem;">
              <i class="bi bi-person-x"></i>
            </div>
            <h6 class="fw-bold text-dark mb-1">
              ${isFiltered ? "No Residents Match Your Filters" : "No Residents Registered Yet"}
            </h6>
            <p class="text-muted small mb-3">
              ${
                isFiltered
                  ? "Try adjusting or clearing your search criteria and filters."
                  : "Onboard your first customer to assign them a room and manage payments."
              }
            </p>
            ${
              isFiltered
                ? `<button class="btn btn-outline-secondary btn-sm" onclick="CustomersManager.clearFilters()">Clear Filters</button>`
                : `<button class="btn btn-primary btn-sm" onclick="CustomersManager.openAddModal()"><i class="bi bi-person-plus me-1"></i> Register Resident</button>`
            }
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = list
      .map((c) => {
        const isActive = c.status === "active";
        const statusBadge = isActive
          ? `<span class="badge-status-active">Active</span>`
          : `<span class="badge bg-secondary-subtle text-secondary px-2 py-1 rounded-pill small">Vacated</span>`;

        const roomBedText = `Room ${this.escapeHtml(c.room_no)}${c.bed_no ? ` / ${this.escapeHtml(c.bed_no)}` : ""}`;
        const rentText = `₹${Number(c.monthly_rent).toLocaleString("en-IN")}`;
        const depositText = c.security_deposit > 0 ? `₹${Number(c.security_deposit).toLocaleString("en-IN")}` : "-";

        const joiningDate = c.joining_date
          ? new Date(c.joining_date).toLocaleDateString(undefined, {
              year: "numeric",
              month: "short",
              day: "numeric",
            })
          : "-";

        const hasDoc = !!c.id_proof_document;
        const docBadge = hasDoc
          ? `<a href="${CONFIG.API_BASE_URL.replace('/api', '')}/uploads/${this.escapeHtml(c.id_proof_document)}" target="_blank" class="badge bg-info-subtle text-info text-decoration-none px-2 py-1" title="View Uploaded ID Document">
               <i class="bi bi-file-earmark-check me-1"></i>${this.escapeHtml(c.id_proof_type || "Document")}
             </a>`
          : `<span class="text-muted small">${this.escapeHtml(c.id_proof_type || "None")}</span>`;

        return `
          <tr id="cust-row-${c.id}">
            <td class="align-middle">
              <div class="d-flex align-items-center gap-2">
                <div class="rounded-circle bg-primary-subtle text-primary fw-bold d-flex align-items-center justify-content-center" style="width: 36px; height: 36px; font-size: 0.85rem;">
                  ${this.escapeHtml(c.name.charAt(0).toUpperCase())}
                </div>
                <div>
                  <div class="fw-semibold text-dark">${this.escapeHtml(c.name)}</div>
                  <div class="small text-muted d-flex align-items-center gap-2">
                    <a href="tel:${this.escapeHtml(c.phone)}" class="text-decoration-none text-muted" title="Call Resident">
                      <i class="bi bi-telephone me-1"></i>+91 ${this.escapeHtml(c.phone)}
                    </a>
                    <a href="https://wa.me/91${this.escapeHtml(c.phone)}?text=${encodeURIComponent(`Hello ${c.name}, greeting from ${c.pg_name || 'PG Management'}!`)}" target="_blank" class="text-success text-decoration-none" title="Chat on WhatsApp">
                      <i class="bi bi-whatsapp"></i>
                    </a>
                  </div>
                </div>
              </div>
            </td>

            <td class="align-middle">
              <div class="fw-medium text-dark small">${this.escapeHtml(c.pg_name || "Assigned PG")}</div>
              <span class="badge bg-light text-secondary border small mt-1">
                <i class="bi bi-door-open me-1 text-primary"></i>${roomBedText}
              </span>
            </td>

            <td class="align-middle">
              <div class="fw-semibold text-dark">${rentText}<span class="text-muted small fw-normal">/mo</span></div>
              <div class="text-muted small">Dep: ${depositText}</div>
            </td>

            <td class="align-middle small">
              <div><i class="bi bi-calendar-check me-1 text-muted"></i>${joiningDate}</div>
              ${
                c.leaving_date
                  ? `<div class="text-muted mt-1"><i class="bi bi-calendar-x me-1 text-danger"></i>${new Date(c.leaving_date).toLocaleDateString()}</div>`
                  : ""
              }
            </td>

            <td class="align-middle">
              ${docBadge}
            </td>

            <td class="align-middle">
              ${statusBadge}
            </td>

            <td class="align-middle text-end">
              <div class="btn-group btn-group-sm">
                <button
                  type="button"
                  class="btn btn-outline-secondary"
                  onclick="CustomersManager.openViewModal(${c.id})"
                  title="View Profile & Upload Document"
                >
                  <i class="bi bi-eye"></i>
                </button>
                <button
                  type="button"
                  class="btn btn-outline-secondary"
                  onclick="CustomersManager.openEditModal(${c.id})"
                  title="Edit Resident Details"
                >
                  <i class="bi bi-pencil"></i>
                </button>
                ${
                  isActive
                    ? `<button
                        type="button"
                        class="btn btn-outline-success"
                        onclick="PaymentsManager.openRecordModal(${c.id}, ${c.monthly_rent})"
                        title="Record Rent Payment"
                      >
                        <i class="bi bi-currency-rupee"></i>
                      </button>
                      <button
                        type="button"
                        class="btn btn-outline-warning"
                        onclick="CustomersManager.openVacateModal(${c.id})"
                        title="Mark as Vacated"
                      >
                        <i class="bi bi-box-arrow-right"></i>
                      </button>`
                    : ""
                }
                <button
                  type="button"
                  class="btn btn-outline-danger"
                  onclick="CustomersManager.openDeleteModal(${c.id})"
                  title="Delete Resident"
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

  clearFilters() {
    const s = document.getElementById("customerSearchInput");
    const p = document.getElementById("customerPgFilter");
    const st = document.getElementById("customerStatusFilter");
    if (s) s.value = "";
    if (p) p.value = "all";
    if (st) st.value = "all";
    this.applyLocalFilters();
  },

  openAddModal(preselectedPgId = null) {
    const form = document.getElementById("addCustomerForm");
    if (form) form.reset();
    const alertBox = document.getElementById("addCustomerAlert");
    if (alertBox) alertBox.classList.add("d-none");

    this.populatePgDropdowns();

    const pgSelect = document.getElementById("addCustomerPgId");
    if (pgSelect && preselectedPgId) {
      pgSelect.value = preselectedPgId;
    }

    // Set today's date default
    const dateInput = document.getElementById("addCustomerJoiningDate");
    if (dateInput) {
      dateInput.value = new Date().toISOString().split("T")[0];
    }

    if (this.modals.add) this.modals.add.show();
  },

  async submitAddCustomer(e) {
    e.preventDefault();
    const alertBox = document.getElementById("addCustomerAlert");
    const submitBtn = document.getElementById("addCustomerSubmitBtn");
    const spinner = document.getElementById("addCustomerSpinner");

    if (alertBox) alertBox.classList.add("d-none");

    const pgId = document.getElementById("addCustomerPgId").value;
    const name = document.getElementById("addCustomerName").value.trim();
    const phone = document.getElementById("addCustomerPhone").value.trim();
    const email = document.getElementById("addCustomerEmail").value.trim();
    const roomNo = document.getElementById("addCustomerRoom").value.trim();
    const bedNo = document.getElementById("addCustomerBed").value.trim();
    const joiningDate = document.getElementById("addCustomerJoiningDate").value;
    const monthlyRent = parseFloat(document.getElementById("addCustomerRent").value);
    const securityDeposit = parseFloat(document.getElementById("addCustomerDeposit").value || 0);
    const idProofType = document.getElementById("addCustomerIdType").value;
    const idProofNumber = document.getElementById("addCustomerIdNumber").value.trim();
    const emergencyName = document.getElementById("addCustomerEmergencyName").value.trim();
    const emergencyPhone = document.getElementById("addCustomerEmergencyPhone").value.trim();
    const address = document.getElementById("addCustomerAddress").value.trim();
    const notes = document.getElementById("addCustomerNotes").value.trim();

    if (!pgId) {
      this.showModalError(alertBox, "Please select a PG Property.");
      return;
    }
    if (!name || name.length < 2) {
      this.showModalError(alertBox, "Name must be at least 2 characters.");
      return;
    }
    if (!/^[6-9]\d{9}$/.test(phone.replace(/[\s\-\(\)\+]/g, "").slice(-10))) {
      this.showModalError(alertBox, "Phone number must be a valid 10-digit Indian number.");
      return;
    }
    if (isNaN(monthlyRent) || monthlyRent < 0) {
      this.showModalError(alertBox, "Please enter a valid monthly rent amount.");
      return;
    }

    const payload = {
      pg_id: parseInt(pgId),
      name,
      phone,
      email: email || null,
      room_no: roomNo,
      bed_no: bedNo || null,
      joining_date: joiningDate,
      monthly_rent: monthlyRent,
      security_deposit: securityDeposit,
      id_proof_type: idProofType || null,
      id_proof_number: idProofNumber || null,
      emergency_contact_name: emergencyName || null,
      emergency_contact_phone: emergencyPhone || null,
      address: address || null,
      status: "active",
      notes: notes || null,
    };

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      const created = await apiFetch("/customers", {
        method: "POST",
        body: payload,
      });

      PGsManager.showToast(`Resident "${created.name}" registered successfully!`, "success");
      if (this.modals.add) this.modals.add.hide();
      await this.loadCustomers();
      // Also update PG counts on PG tab
      if (typeof PGsManager.loadPGs === "function") {
        PGsManager.loadPGs();
      }
    } catch (err) {
      this.showModalError(alertBox, err.message || "Failed to register resident.");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  openEditModal(customerId) {
    const c = this.customers.find((cust) => cust.id === customerId);
    if (!c) return;

    this.currentEditId = customerId;
    const alertBox = document.getElementById("editCustomerAlert");
    if (alertBox) alertBox.classList.add("d-none");

    this.populatePgDropdowns();

    document.getElementById("editCustomerId").value = c.id;
    document.getElementById("editCustomerPgId").value = c.pg_id;
    document.getElementById("editCustomerName").value = c.name || "";
    document.getElementById("editCustomerPhone").value = c.phone || "";
    document.getElementById("editCustomerEmail").value = c.email || "";
    document.getElementById("editCustomerRoom").value = c.room_no || "";
    document.getElementById("editCustomerBed").value = c.bed_no || "";
    document.getElementById("editCustomerJoiningDate").value = c.joining_date || "";
    document.getElementById("editCustomerRent").value = c.monthly_rent || 0;
    document.getElementById("editCustomerDeposit").value = c.security_deposit || 0;
    document.getElementById("editCustomerIdType").value = c.id_proof_type || "";
    document.getElementById("editCustomerIdNumber").value = c.id_proof_number || "";
    document.getElementById("editCustomerEmergencyName").value = c.emergency_contact_name || "";
    document.getElementById("editCustomerEmergencyPhone").value = c.emergency_contact_phone || "";
    document.getElementById("editCustomerStatus").value = c.status || "active";
    document.getElementById("editCustomerAddress").value = c.address || "";
    document.getElementById("editCustomerNotes").value = c.notes || "";

    if (this.modals.edit) this.modals.edit.show();
  },

  async submitEditCustomer(e) {
    e.preventDefault();
    if (!this.currentEditId) return;

    const alertBox = document.getElementById("editCustomerAlert");
    const submitBtn = document.getElementById("editCustomerSubmitBtn");
    const spinner = document.getElementById("editCustomerSpinner");

    if (alertBox) alertBox.classList.add("d-none");

    const pgId = document.getElementById("editCustomerPgId").value;
    const name = document.getElementById("editCustomerName").value.trim();
    const phone = document.getElementById("editCustomerPhone").value.trim();
    const email = document.getElementById("editCustomerEmail").value.trim();
    const roomNo = document.getElementById("editCustomerRoom").value.trim();
    const bedNo = document.getElementById("editCustomerBed").value.trim();
    const joiningDate = document.getElementById("editCustomerJoiningDate").value;
    const monthlyRent = parseFloat(document.getElementById("editCustomerRent").value);
    const securityDeposit = parseFloat(document.getElementById("editCustomerDeposit").value || 0);
    const idProofType = document.getElementById("editCustomerIdType").value;
    const idProofNumber = document.getElementById("editCustomerIdNumber").value.trim();
    const emergencyName = document.getElementById("editCustomerEmergencyName").value.trim();
    const emergencyPhone = document.getElementById("editCustomerEmergencyPhone").value.trim();
    const status = document.getElementById("editCustomerStatus").value;
    const address = document.getElementById("editCustomerAddress").value.trim();
    const notes = document.getElementById("editCustomerNotes").value.trim();

    const payload = {
      name,
      phone,
      email: email || null,
      room_no: roomNo,
      bed_no: bedNo || null,
      joining_date: joiningDate,
      monthly_rent: monthlyRent,
      security_deposit: securityDeposit,
      id_proof_type: idProofType || null,
      id_proof_number: idProofNumber || null,
      emergency_contact_name: emergencyName || null,
      emergency_contact_phone: emergencyPhone || null,
      status,
      address: address || null,
      notes: notes || null,
    };

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      const updated = await apiFetch(`/customers/${this.currentEditId}`, {
        method: "PUT",
        body: payload,
      });

      PGsManager.showToast(`Resident "${updated.name}" updated successfully!`, "success");
      if (this.modals.edit) this.modals.edit.hide();
      await this.loadCustomers();
    } catch (err) {
      this.showModalError(alertBox, err.message || "Failed to update resident.");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  openViewModal(customerId) {
    const c = this.customers.find((cust) => cust.id === customerId);
    if (!c) return;

    this.currentViewId = customerId;
    const alertBox = document.getElementById("customerDocAlert");
    if (alertBox) alertBox.classList.add("d-none");

    document.getElementById("viewCustomerName").textContent = c.name;
    document.getElementById("viewCustomerPhone").textContent = `+91 ${c.phone}`;
    document.getElementById("viewCustomerEmail").textContent = c.email || "Not provided";
    document.getElementById("viewCustomerPg").textContent = c.pg_name || "N/A";
    document.getElementById("viewCustomerRoomBed").textContent = `Room ${c.room_no} ${c.bed_no ? `(Bed: ${c.bed_no})` : ""}`;
    document.getElementById("viewCustomerRent").textContent = `₹${Number(c.monthly_rent).toLocaleString("en-IN")}`;
    document.getElementById("viewCustomerDeposit").textContent = `₹${Number(c.security_deposit).toLocaleString("en-IN")}`;
    document.getElementById("viewCustomerEmergency").textContent = c.emergency_contact_name
      ? `${c.emergency_contact_name} (${c.emergency_contact_phone || "No phone"})`
      : "None";
    document.getElementById("viewCustomerAddress").textContent = c.address || "None provided";
    document.getElementById("viewCustomerNotes").textContent = c.notes || "None";

    // Tenant Portal credentials
    const portalPhoneEl = document.getElementById("viewCustomerPortalPhone");
    const portalPinEl = document.getElementById("viewCustomerPortalPin");
    if (portalPhoneEl) portalPhoneEl.textContent = c.phone || "-";
    if (portalPinEl) {
      const cleanPhone = (c.phone || "").replace(/\D/g, "");
      portalPinEl.textContent = cleanPhone.slice(-4) || "1234";
    }

    // Document status
    const docBox = document.getElementById("viewCustomerDocSection");
    if (c.id_proof_document) {
      const url = `${CONFIG.API_BASE_URL.replace('/api', '')}/uploads/${c.id_proof_document}`;
      docBox.innerHTML = `
        <div class="alert alert-success d-flex align-items-center justify-content-between p-2 mb-2">
          <div>
            <i class="bi bi-file-earmark-check-fill text-success fs-5 me-2"></i>
            <span class="small fw-semibold">${this.escapeHtml(c.id_proof_type || "ID Proof")}: ${this.escapeHtml(c.id_proof_number || c.id_proof_document)}</span>
          </div>
          <a href="${url}" target="_blank" class="btn btn-sm btn-outline-success">
            <i class="bi bi-box-arrow-up-right me-1"></i> View Document
          </a>
        </div>
      `;
    } else {
      docBox.innerHTML = `
        <div class="alert alert-light border small text-muted p-2 mb-2">
          <i class="bi bi-info-circle me-1"></i> No ID document has been uploaded yet. Upload one below.
        </div>
      `;
    }

    if (this.modals.view) this.modals.view.show();
  },

  async submitUploadDocument(e) {
    e.preventDefault();
    if (!this.currentViewId) return;

    const fileInput = document.getElementById("customerDocFile");
    const alertBox = document.getElementById("customerDocAlert");
    const submitBtn = document.getElementById("customerDocSubmitBtn");

    if (alertBox) alertBox.classList.add("d-none");

    if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
      this.showModalError(alertBox, "Please select a file to upload.");
      return;
    }

    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append("file", file);

    if (submitBtn) submitBtn.disabled = true;

    try {
      const res = await apiFetch(`/customers/${this.currentViewId}/upload-document`, {
        method: "POST",
        body: formData,
      });

      PGsManager.showToast("ID Document uploaded successfully!", "success");
      fileInput.value = "";
      await this.loadCustomers();
      this.openViewModal(this.currentViewId);
    } catch (err) {
      this.showModalError(alertBox, err.message || "File upload failed.");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openVacateModal(customerId) {
    const c = this.customers.find((cust) => cust.id === customerId);
    if (!c) return;

    this.currentVacateId = customerId;
    document.getElementById("vacateCustomerNameDisplay").textContent = c.name;
    document.getElementById("vacateCustomerDate").value = new Date().toISOString().split("T")[0];

    if (this.modals.vacate) this.modals.vacate.show();
  },

  async confirmVacateCustomer() {
    if (!this.currentVacateId) return;

    const dateVal = document.getElementById("vacateCustomerDate").value;
    const confirmBtn = document.getElementById("confirmVacateCustomerBtn");
    const spinner = document.getElementById("vacateCustomerSpinner");

    if (confirmBtn) confirmBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      const res = await apiFetch(`/customers/${this.currentVacateId}/vacate?leaving_date=${dateVal}`, {
        method: "POST",
      });

      PGsManager.showToast(`Resident "${res.name}" marked as vacated.`, "warning");
      if (this.modals.vacate) this.modals.vacate.hide();
      await this.loadCustomers();
      if (typeof PGsManager.loadPGs === "function") {
        PGsManager.loadPGs();
      }
    } catch (err) {
      PGsManager.showToast(err.message || "Failed to mark resident as vacated.", "danger");
    } finally {
      if (confirmBtn) confirmBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  openDeleteModal(customerId) {
    const c = this.customers.find((cust) => cust.id === customerId);
    if (!c) return;

    this.currentDeleteId = customerId;
    document.getElementById("deleteCustomerNameDisplay").textContent = c.name;

    if (this.modals.delete) this.modals.delete.show();
  },

  async confirmDeleteCustomer() {
    if (!this.currentDeleteId) return;

    const confirmBtn = document.getElementById("confirmDeleteCustomerBtn");
    const spinner = document.getElementById("deleteCustomerSpinner");

    if (confirmBtn) confirmBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      await apiFetch(`/customers/${this.currentDeleteId}`, {
        method: "DELETE",
      });

      PGsManager.showToast("Resident record deleted successfully.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      await this.loadCustomers();
      if (typeof PGsManager.loadPGs === "function") {
        PGsManager.loadPGs();
      }
    } catch (err) {
      PGsManager.showToast(err.message || "Failed to delete resident.", "danger");
    } finally {
      if (confirmBtn) confirmBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  showModalError(alertBox, message) {
    if (alertBox) {
      alertBox.textContent = message;
      alertBox.classList.remove("d-none");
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

// Initialize CustomersManager on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  CustomersManager.init();
});
