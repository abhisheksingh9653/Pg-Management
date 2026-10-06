/**
 * PG (Property) Management Module
 * Connects with /api/pgs endpoints (CRUD, search, status filtering, customer guards)
 */

const PGsManager = {
  pgs: [],
  filteredPGs: [],
  currentEditId: null,
  currentDeleteId: null,
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const addModalEl = document.getElementById("addPgModal");
    const editModalEl = document.getElementById("editPgModal");
    const deleteModalEl = document.getElementById("deletePgModal");

    if (addModalEl && window.bootstrap) {
      this.modals.add = new bootstrap.Modal(addModalEl);
    }
    if (editModalEl && window.bootstrap) {
      this.modals.edit = new bootstrap.Modal(editModalEl);
    }
    if (deleteModalEl && window.bootstrap) {
      this.modals.delete = new bootstrap.Modal(deleteModalEl);
    }

    // Attach Event Listeners
    this.bindEvents();

    // Fetch Initial PG List
    this.loadPGs();
  },

  bindEvents() {
    // Add PG Form Submit
    const addForm = document.getElementById("addPgForm");
    if (addForm) {
      addForm.addEventListener("submit", (e) => this.submitAddPG(e));
    }

    // Edit PG Form Submit
    const editForm = document.getElementById("editPgForm");
    if (editForm) {
      editForm.addEventListener("submit", (e) => this.submitEditPG(e));
    }

    // Delete PG Confirm Button
    const confirmDeleteBtn = document.getElementById("confirmDeletePgBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeletePG());
    }

    // Search and Status Filters
    const searchInput = document.getElementById("pgSearchInput");
    const statusFilter = document.getElementById("pgStatusFilter");
    const refreshBtn = document.getElementById("refreshPgsBtn");

    if (searchInput) {
      searchInput.addEventListener("input", () => this.applyLocalFilters());
    }

    if (statusFilter) {
      statusFilter.addEventListener("change", () => this.applyLocalFilters());
    }

    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        refreshBtn.classList.add("fa-spin");
        this.loadPGs().finally(() => {
          refreshBtn.classList.remove("fa-spin");
        });
      });
    }
  },

  async loadPGs() {
    const gridContainer = document.getElementById("pgsGridContainer");
    if (gridContainer) {
      this.renderLoadingSkeleton(gridContainer);
    }

    try {
      const data = await apiFetch("/pgs");
      this.pgs = Array.isArray(data) ? data : [];
      this.updateStats();
      this.applyLocalFilters();
    } catch (error) {
      console.error("Failed to fetch PGs:", error);
      if (gridContainer) {
        gridContainer.innerHTML = `
          <div class="col-12">
            <div class="alert alert-danger d-flex align-items-center justify-content-between p-3">
              <div>
                <i class="bi bi-exclamation-triangle-fill me-2 fs-5"></i>
                <span>Failed to load PG properties: ${this.escapeHtml(error.message)}</span>
              </div>
              <button class="btn btn-sm btn-outline-danger" onclick="PGsManager.loadPGs()">
                <i class="bi bi-arrow-clockwise me-1"></i> Retry
              </button>
            </div>
          </div>
        `;
      }
    }
  },

  updateStats() {
    const total = this.pgs.length;
    const active = this.pgs.filter((p) => p.status === "active").length;
    const inactive = this.pgs.filter((p) => p.status === "inactive").length;
    const totalResidents = this.pgs.reduce((sum, p) => sum + (p.customer_count || 0), 0);

    const totalEl = document.getElementById("statTotalPgs");
    const activeEl = document.getElementById("statActivePgs");
    const inactiveEl = document.getElementById("statInactivePgs");
    const residentsEl = document.getElementById("statTotalResidents");

    if (totalEl) totalEl.textContent = total;
    if (activeEl) activeEl.textContent = active;
    if (inactiveEl) inactiveEl.textContent = inactive;
    if (residentsEl) residentsEl.textContent = totalResidents;
  },

  applyLocalFilters() {
    const searchInput = document.getElementById("pgSearchInput");
    const statusFilter = document.getElementById("pgStatusFilter");

    const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
    const status = statusFilter ? statusFilter.value : "all";

    this.filteredPGs = this.pgs.filter((pg) => {
      const matchesSearch =
        !query ||
        (pg.name && pg.name.toLowerCase().includes(query)) ||
        (pg.city && pg.city.toLowerCase().includes(query)) ||
        (pg.address && pg.address.toLowerCase().includes(query));

      const matchesStatus = status === "all" || pg.status === status;

      return matchesSearch && matchesStatus;
    });

    const gridContainer = document.getElementById("pgsGridContainer");
    if (gridContainer) {
      this.renderPGList(gridContainer, this.filteredPGs);
    }
  },

  renderPGList(container, list) {
    if (!list || list.length === 0) {
      const isFiltered = this.pgs.length > 0;
      container.innerHTML = `
        <div class="col-12">
          <div class="empty-state-card">
            <div class="empty-state-icon">
              <i class="bi bi-buildings"></i>
            </div>
            <h4 class="fw-bold mb-2">${isFiltered ? "No Matching PGs Found" : "No PG Properties Added Yet"}</h4>
            <p class="text-muted mb-4 small" style="max-width: 460px; margin: 0 auto;">
              ${
                isFiltered
                  ? "Try clearing your search query or changing the status filter to see all your properties."
                  : "Start managing your properties by adding your first PG building. You will then be able to register customers, rooms, and track fees."
              }
            </p>
            ${
              isFiltered
                ? `<button class="btn btn-outline-secondary btn-sm" onclick="document.getElementById('pgSearchInput').value=''; document.getElementById('pgStatusFilter').value='all'; PGsManager.applyLocalFilters();">
                    <i class="bi bi-x-circle me-1"></i> Clear Filters
                   </button>`
                : `<button class="btn btn-primary" onclick="PGsManager.openAddModal()">
                    <i class="bi bi-plus-circle me-1"></i> Add First PG Property
                   </button>`
            }
          </div>
        </div>
      `;
      return;
    }

    container.innerHTML = list
      .map((pg) => {
        const isActive = pg.status === "active";
        const statusBadge = isActive
          ? `<span class="badge-status-active">Active</span>`
          : `<span class="badge-status-inactive">Inactive</span>`;

        const addressText = [pg.address, pg.city].filter(Boolean).join(", ") || "No address provided";
        const phoneFormatted = pg.contact_number
          ? `<a href="tel:${this.escapeHtml(pg.contact_number)}" class="text-decoration-none text-dark">
               <i class="bi bi-telephone-fill text-primary me-1"></i>+91 ${this.escapeHtml(pg.contact_number)}
             </a>`
          : `<span class="text-muted"><i class="bi bi-telephone me-1"></i>Not provided</span>`;

        const residentsCount = pg.customer_count || 0;
        const descriptionText = pg.description
          ? this.escapeHtml(pg.description)
          : "<em>No description specified.</em>";

        const createdDate = pg.created_at
          ? new Date(pg.created_at).toLocaleDateString(undefined, {
              year: "numeric",
              month: "short",
              day: "numeric",
            })
          : "-";

        return `
        <div class="col-md-6 col-lg-4">
          <div class="pg-card" id="pg-card-${pg.id}">
            <div class="pg-card-header d-flex align-items-start justify-content-between">
              <div>
                <h5 class="fw-bold mb-1 text-truncate" title="${this.escapeHtml(pg.name)}" style="max-width: 220px;">
                  ${this.escapeHtml(pg.name)}
                </h5>
                <span class="badge bg-light text-secondary border">
                  <i class="bi bi-geo-alt me-1 text-danger"></i>${this.escapeHtml(pg.city || "Unknown City")}
                </span>
              </div>
              <div>${statusBadge}</div>
            </div>

            <div class="pg-card-body">
              <div class="small mb-2 text-muted d-flex align-items-start">
                <i class="bi bi-pin-map text-secondary me-2 mt-1"></i>
                <span class="text-truncate" title="${this.escapeHtml(addressText)}">${this.escapeHtml(addressText)}</span>
              </div>

              <div class="small mb-3">
                ${phoneFormatted}
              </div>

              <p class="small text-muted mb-3" style="min-height: 38px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;">
                ${descriptionText}
              </p>

              <div class="d-flex align-items-center justify-content-between pt-2 border-top">
                <span class="resident-counter-badge" title="Active residents assigned to this PG">
                  <i class="bi bi-people-fill"></i> ${residentsCount} Residents
                </span>
                <span class="small text-muted" title="Added on ${createdDate}">
                  <i class="bi bi-calendar3 me-1"></i>${createdDate}
                </span>
              </div>
            </div>

            <div class="pg-card-footer">
              <div class="btn-group btn-group-sm">
                <button
                  type="button"
                  class="btn btn-outline-secondary"
                  onclick="PGsManager.openEditModal(${pg.id})"
                  title="Edit PG Details"
                >
                  <i class="bi bi-pencil-square me-1"></i> Edit
                </button>
                <button
                  type="button"
                  class="btn btn-outline-danger"
                  onclick="PGsManager.openDeleteModal(${pg.id})"
                  title="Delete PG Property"
                >
                  <i class="bi bi-trash"></i>
                </button>
              </div>

              <button
                type="button"
                class="btn btn-primary btn-sm"
                onclick="PGsManager.handleManageCustomers(${pg.id}, '${this.escapeHtml(pg.name)}')"
                title="Manage Customers (Step 4)"
              >
                <i class="bi bi-person-lines-fill me-1"></i> Customers
              </button>
            </div>
          </div>
        </div>
      `;
      })
      .join("");
  },

  renderLoadingSkeleton(container) {
    container.innerHTML = Array(3)
      .fill(0)
      .map(
        () => `
      <div class="col-md-6 col-lg-4">
        <div class="pg-card p-3">
          <div class="d-flex justify-content-between mb-3">
            <div class="skeleton-box" style="width: 60%; height: 24px;"></div>
            <div class="skeleton-box" style="width: 25%; height: 20px;"></div>
          </div>
          <div class="skeleton-box mb-2" style="width: 80%; height: 16px;"></div>
          <div class="skeleton-box mb-3" style="width: 50%; height: 16px;"></div>
          <div class="skeleton-box mb-3" style="width: 100%; height: 38px;"></div>
          <div class="d-flex justify-content-between pt-3 border-top">
            <div class="skeleton-box" style="width: 30%; height: 24px;"></div>
            <div class="skeleton-box" style="width: 35%; height: 28px;"></div>
          </div>
        </div>
      </div>
    `
      )
      .join("");
  },

  openAddModal() {
    const form = document.getElementById("addPgForm");
    if (form) form.reset();
    const alertBox = document.getElementById("addPgAlert");
    if (alertBox) alertBox.classList.add("d-none");

    if (this.modals.add) {
      this.modals.add.show();
    }
  },

  async submitAddPG(e) {
    e.preventDefault();
    const alertBox = document.getElementById("addPgAlert");
    const submitBtn = document.getElementById("addPgSubmitBtn");
    const spinner = document.getElementById("addPgSpinner");

    if (alertBox) alertBox.classList.add("d-none");

    const name = document.getElementById("addPgName").value.trim();
    const city = document.getElementById("addPgCity").value.trim();
    const address = document.getElementById("addPgAddress").value.trim();
    const contactNumber = document.getElementById("addPgContact").value.trim();
    const description = document.getElementById("addPgDescription").value.trim();
    const status = document.getElementById("addPgStatus").value;

    if (!name || name.length < 2) {
      this.showModalError(alertBox, "PG Name must be at least 2 characters.");
      return;
    }

    if (contactNumber && !/^[6-9]\d{9}$/.test(contactNumber.replace(/[\s\-\(\)\+]/g, "").slice(-10))) {
      this.showModalError(alertBox, "Please provide a valid 10-digit Indian phone number starting with 6-9.");
      return;
    }

    const payload = {
      name,
      city: city || null,
      address: address || null,
      contact_number: contactNumber || null,
      description: description || null,
      status: status || "active",
    };

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      const created = await apiFetch("/pgs", {
        method: "POST",
        body: payload,
      });

      this.showToast(`Property "${created.name}" created successfully!`, "success");
      if (this.modals.add) this.modals.add.hide();
      await this.loadPGs();
    } catch (error) {
      this.showModalError(alertBox, error.message || "Failed to create PG property.");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  openEditModal(pgId) {
    const pg = this.pgs.find((p) => p.id === pgId);
    if (!pg) return;

    this.currentEditId = pgId;
    const alertBox = document.getElementById("editPgAlert");
    if (alertBox) alertBox.classList.add("d-none");

    document.getElementById("editPgId").value = pg.id;
    document.getElementById("editPgName").value = pg.name || "";
    document.getElementById("editPgCity").value = pg.city || "";
    document.getElementById("editPgAddress").value = pg.address || "";
    document.getElementById("editPgContact").value = pg.contact_number || "";
    document.getElementById("editPgDescription").value = pg.description || "";
    document.getElementById("editPgStatus").value = pg.status || "active";

    if (this.modals.edit) {
      this.modals.edit.show();
    }
  },

  async submitEditPG(e) {
    e.preventDefault();
    if (!this.currentEditId) return;

    const alertBox = document.getElementById("editPgAlert");
    const submitBtn = document.getElementById("editPgSubmitBtn");
    const spinner = document.getElementById("editPgSpinner");

    if (alertBox) alertBox.classList.add("d-none");

    const name = document.getElementById("editPgName").value.trim();
    const city = document.getElementById("editPgCity").value.trim();
    const address = document.getElementById("editPgAddress").value.trim();
    const contactNumber = document.getElementById("editPgContact").value.trim();
    const description = document.getElementById("editPgDescription").value.trim();
    const status = document.getElementById("editPgStatus").value;

    if (!name || name.length < 2) {
      this.showModalError(alertBox, "PG Name must be at least 2 characters.");
      return;
    }

    if (contactNumber && !/^[6-9]\d{9}$/.test(contactNumber.replace(/[\s\-\(\)\+]/g, "").slice(-10))) {
      this.showModalError(alertBox, "Please provide a valid 10-digit Indian phone number starting with 6-9.");
      return;
    }

    const payload = {
      name,
      city: city || null,
      address: address || null,
      contact_number: contactNumber || null,
      description: description || null,
      status: status || "active",
    };

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      const updated = await apiFetch(`/pgs/${this.currentEditId}`, {
        method: "PUT",
        body: payload,
      });

      this.showToast(`Property "${updated.name}" updated successfully!`, "success");
      if (this.modals.edit) this.modals.edit.hide();
      await this.loadPGs();
    } catch (error) {
      this.showModalError(alertBox, error.message || "Failed to update PG property.");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  openDeleteModal(pgId) {
    const pg = this.pgs.find((p) => p.id === pgId);
    if (!pg) return;

    this.currentDeleteId = pgId;
    const nameEl = document.getElementById("deletePgNameDisplay");
    const warningEl = document.getElementById("deletePgCustomerWarning");
    const confirmBtn = document.getElementById("confirmDeletePgBtn");

    if (nameEl) nameEl.textContent = pg.name;

    const count = pg.customer_count || 0;
    if (count > 0) {
      if (warningEl) {
        warningEl.innerHTML = `
          <div class="alert alert-warning small mb-0">
            <i class="bi bi-shield-exclamation me-1"></i>
            <strong>Active Residents Guard:</strong> This PG currently has <strong>${count} customer(s)</strong> enrolled.
            The system cannot delete a PG with active customers (Section 5.3). You must reassign or remove all customers first.
          </div>
        `;
        warningEl.classList.remove("d-none");
      }
      if (confirmBtn) {
        confirmBtn.disabled = true;
        confirmBtn.title = "Cannot delete while customers exist";
      }
    } else {
      if (warningEl) warningEl.classList.add("d-none");
      if (confirmBtn) {
        confirmBtn.disabled = false;
        confirmBtn.title = "Confirm Deletion";
      }
    }

    if (this.modals.delete) {
      this.modals.delete.show();
    }
  },

  async confirmDeletePG() {
    if (!this.currentDeleteId) return;

    const confirmBtn = document.getElementById("confirmDeletePgBtn");
    const spinner = document.getElementById("deletePgSpinner");

    if (confirmBtn) confirmBtn.disabled = true;
    if (spinner) spinner.classList.remove("d-none");

    try {
      await apiFetch(`/pgs/${this.currentDeleteId}`, {
        method: "DELETE",
      });

      this.showToast("PG property deleted successfully.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      await this.loadPGs();
    } catch (error) {
      this.showToast(error.message || "Failed to delete PG property.", "danger");
    } finally {
      if (confirmBtn) confirmBtn.disabled = false;
      if (spinner) spinner.classList.add("d-none");
    }
  },

  handleManageCustomers(pgId, pgName) {
    // Switch to customers tab
    const custTabTrigger = document.getElementById("nav-customers-tab");
    if (custTabTrigger && window.bootstrap) {
      const tab = new bootstrap.Tab(custTabTrigger);
      tab.show();
    }
    // Set customer PG filter and apply
    const pgFilter = document.getElementById("customerPgFilter");
    if (pgFilter) {
      pgFilter.value = String(pgId);
      if (window.CustomersManager) {
        CustomersManager.applyLocalFilters();
      }
    }
    this.showToast(`Viewing residents for property "${pgName}"`, "success");
  },

  showModalError(alertBox, message) {
    if (alertBox) {
      alertBox.textContent = message;
      alertBox.classList.remove("d-none");
    } else {
      this.showToast(message, "danger");
    }
  },

  showToast(message, type = "success") {
    let container = document.getElementById("toastContainer");
    if (!container) {
      container = document.createElement("div");
      container.id = "toastContainer";
      container.className = "toast-container-fixed";
      document.body.appendChild(container);
    }

    const toast = document.createElement("div");
    toast.className = `custom-toast toast-${type}`;

    let icon = "bi-check-circle-fill text-success";
    if (type === "danger") icon = "bi-exclamation-octagon-fill text-danger";
    if (type === "warning") icon = "bi-exclamation-triangle-fill text-warning";

    toast.innerHTML = `
      <i class="bi ${icon} fs-5 mt-1"></i>
      <div class="flex-grow-1">
        <div class="small fw-semibold text-dark">${this.escapeHtml(message)}</div>
      </div>
      <button type="button" class="btn-close btn-close-sm" aria-label="Close"></button>
    `;

    const closeBtn = toast.querySelector(".btn-close");
    closeBtn.addEventListener("click", () => toast.remove());

    container.appendChild(toast);

    setTimeout(() => {
      if (toast.parentElement) {
        toast.remove();
      }
    }, 4500);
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

// Initialize on page ready
document.addEventListener("DOMContentLoaded", () => {
  PGsManager.init();
});
