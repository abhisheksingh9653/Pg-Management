/**
 * Maintenance & Complaints Management Module
 * Connects with /api/complaints endpoints (ticketing, room issues, resolution notes, stats)
 */

const ComplaintsManager = {
  complaints: [],
  filteredComplaints: [],
  currentResolveId: null,
  currentDeleteId: null,
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const addModalEl = document.getElementById("addComplaintModal");
    const resolveModalEl = document.getElementById("resolveComplaintModal");
    const deleteModalEl = document.getElementById("deleteComplaintModal");

    if (addModalEl && window.bootstrap) {
      this.modals.add = new bootstrap.Modal(addModalEl);
    }
    if (resolveModalEl && window.bootstrap) {
      this.modals.resolve = new bootstrap.Modal(resolveModalEl);
    }
    if (deleteModalEl && window.bootstrap) {
      this.modals.delete = new bootstrap.Modal(deleteModalEl);
    }

    this.bindEvents();
    this.loadStats();
    this.loadComplaints();
  },

  bindEvents() {
    // Add Complaint Form Submit
    const addForm = document.getElementById("addComplaintForm");
    if (addForm) {
      addForm.addEventListener("submit", (e) => this.submitAddComplaint(e));
    }

    // Resolve Complaint Form Submit
    const resolveForm = document.getElementById("resolveComplaintForm");
    if (resolveForm) {
      resolveForm.addEventListener("submit", (e) => this.submitResolveComplaint(e));
    }

    // Delete Complaint Confirm Button
    const confirmDeleteBtn = document.getElementById("confirmDeleteComplaintBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeleteComplaint());
    }

    // Filters
    const searchInput = document.getElementById("complaintSearchInput");
    const pgFilter = document.getElementById("complaintPgFilter");
    const categoryFilter = document.getElementById("complaintCategoryFilter");
    const statusFilter = document.getElementById("complaintStatusFilter");
    const refreshBtn = document.getElementById("refreshComplaintsBtn");

    if (searchInput) {
      searchInput.addEventListener("input", () => this.applyLocalFilters());
    }
    if (pgFilter) {
      pgFilter.addEventListener("change", () => this.applyLocalFilters());
    }
    if (categoryFilter) {
      categoryFilter.addEventListener("change", () => this.applyLocalFilters());
    }
    if (statusFilter) {
      statusFilter.addEventListener("change", () => this.applyLocalFilters());
    }
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        this.loadComplaints();
        this.loadStats();
      });
    }

    // Dynamic resident dropdown when PG changes in Add Complaint modal
    const addPgSelect = document.getElementById("addComplaintPg");
    if (addPgSelect) {
      addPgSelect.addEventListener("change", () => {
        const pgId = parseInt(addPgSelect.value);
        this.populateResidentSelect(pgId);
      });
    }

    // When tab is shown, refresh data & property dropdowns
    const tabEl = document.getElementById("nav-complaints-tab");
    if (tabEl) {
      tabEl.addEventListener("shown.bs.tab", () => {
        this.populatePgDropdowns();
        this.loadStats();
        this.loadComplaints();
      });
    }
  },

  populatePgDropdowns() {
    const pgs = PGsManager.pgs || [];
    const filterSelect = document.getElementById("complaintPgFilter");
    const addSelect = document.getElementById("addComplaintPg");

    if (filterSelect) {
      const currentVal = filterSelect.value;
      filterSelect.innerHTML = '<option value="all">All Properties</option>' +
        pgs.map((pg) => `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`).join("");
      filterSelect.value = currentVal || "all";
    }

    if (addSelect) {
      const currentVal = addSelect.value;
      addSelect.innerHTML = '<option value="" disabled selected>Select Property...</option>' +
        pgs.map((pg) => `<option value="${pg.id}">${this.escapeHtml(pg.name)} (${this.escapeHtml(pg.city || "")})</option>`).join("");
      if (currentVal) addSelect.value = currentVal;
    }
  },

  populateResidentSelect(pgId) {
    const residentSelect = document.getElementById("addComplaintResident");
    if (!residentSelect) return;

    const customers = CustomersManager.customers || [];
    const filtered = customers.filter((c) => c.pg_id === pgId && c.status === "active");

    residentSelect.innerHTML = '<option value="">No specific resident</option>' +
      filtered.map((c) => `<option value="${c.id}">${this.escapeHtml(c.name)} (Room ${this.escapeHtml(c.room_no)})</option>`).join("");
  },

  async loadStats() {
    try {
      const stats = await apiFetch("/complaints/stats");
      const openCountEl = document.getElementById("complaintsOpenCount");
      const inProgCountEl = document.getElementById("complaintsInProgCount");
      const urgentCountEl = document.getElementById("complaintsUrgentCount");
      const resolvedCountEl = document.getElementById("complaintsResolvedCount");
      const navBadgeEl = document.getElementById("complaintsNavBadge");

      if (openCountEl) openCountEl.textContent = stats.open || 0;
      if (inProgCountEl) inProgCountEl.textContent = stats.in_progress || 0;
      if (urgentCountEl) urgentCountEl.textContent = stats.urgent || 0;
      if (resolvedCountEl) resolvedCountEl.textContent = stats.resolved || 0;

      if (navBadgeEl) {
        const pendingCount = (stats.open || 0) + (stats.in_progress || 0);
        navBadgeEl.textContent = pendingCount;
        if (pendingCount > 0) {
          navBadgeEl.classList.remove("d-none");
        } else {
          navBadgeEl.classList.add("d-none");
        }
      }
    } catch (err) {
      console.warn("Failed to load complaint stats:", err);
    }
  },

  async loadComplaints() {
    const container = document.getElementById("complaintsListContainer");
    if (container) {
      container.innerHTML = `
        <div class="text-center py-5 text-muted">
          <div class="spinner-border text-primary me-2" role="status"></div>
          Loading maintenance tickets...
        </div>
      `;
    }

    try {
      const list = await apiFetch("/complaints");
      this.complaints = Array.isArray(list) ? list : [];
      this.populatePgDropdowns();
      this.applyLocalFilters();
    } catch (err) {
      if (container) {
        container.innerHTML = `
          <div class="alert alert-danger m-3">
            <i class="bi bi-exclamation-triangle-fill me-2"></i>Failed to load tickets: ${this.escapeHtml(err.message)}
          </div>
        `;
      }
    }
  },

  applyLocalFilters() {
    const search = (document.getElementById("complaintSearchInput")?.value || "").toLowerCase().trim();
    const pgFilter = document.getElementById("complaintPgFilter")?.value || "all";
    const catFilter = document.getElementById("complaintCategoryFilter")?.value || "all";
    const statusFilter = document.getElementById("complaintStatusFilter")?.value || "all";

    this.filteredComplaints = this.complaints.filter((item) => {
      if (pgFilter !== "all" && String(item.pg_id) !== String(pgFilter)) return false;
      if (catFilter !== "all" && item.category !== catFilter) return false;
      if (statusFilter !== "all" && item.status.toLowerCase() !== statusFilter.toLowerCase()) return false;

      if (search) {
        const titleMatch = (item.title || "").toLowerCase().includes(search);
        const roomMatch = (item.room_no || "").toLowerCase().includes(search);
        const descMatch = (item.description || "").toLowerCase().includes(search);
        const resMatch = (item.customer_name || "").toLowerCase().includes(search);
        const pgMatch = (item.pg_name || "").toLowerCase().includes(search);
        if (!titleMatch && !roomMatch && !descMatch && !resMatch && !pgMatch) return false;
      }

      return true;
    });

    const container = document.getElementById("complaintsListContainer");
    this.renderComplaints(container, this.filteredComplaints);
  },

  renderComplaints(container, list) {
    if (!container) return;

    if (!list || list.length === 0) {
      container.innerHTML = `
        <div class="text-center py-5">
          <i class="bi bi-shield-check text-success fs-1 mb-2 d-block"></i>
          <h6 class="fw-bold text-dark">No Maintenance Issues Found</h6>
          <p class="text-muted small mb-3">All rooms are in good condition or no tickets match the current filters.</p>
          <button class="btn btn-outline-primary btn-sm rounded-pill px-3" onclick="ComplaintsManager.openAddModal()">
            <i class="bi bi-plus-lg me-1"></i> Log New Ticket
          </button>
        </div>
      `;
      return;
    }

    const categoryIcons = {
      Plumbing: "bi-droplet-half text-info",
      Electrical: "bi-lightning-charge text-warning",
      "Wi-Fi": "bi-wifi text-primary",
      "Wi-Fi / Internet": "bi-wifi text-primary",
      Cleaning: "bi-stars text-secondary",
      Carpentry: "bi-hammer text-danger",
      Other: "bi-tools text-secondary",
    };

    const priorityBadges = {
      Urgent: "bg-danger text-white",
      High: "bg-warning-subtle text-warning-emphasis border border-warning-subtle",
      Medium: "bg-info-subtle text-info-emphasis border border-info-subtle",
      Low: "bg-secondary-subtle text-secondary border",
    };

    const statusBadges = {
      Open: "badge bg-danger-subtle text-danger border border-danger-subtle",
      "In Progress": "badge bg-warning-subtle text-warning-emphasis border border-warning-subtle",
      Resolved: "badge bg-success-subtle text-success border border-success-subtle",
    };

    container.innerHTML = `
      <div class="table-responsive">
        <table class="table table-hover table-sm align-middle mb-0 small">
          <thead class="table-light">
            <tr>
              <th>Issue & Category</th>
              <th>Property & Room</th>
              <th>Resident</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Logged On</th>
              <th class="text-end">Actions</th>
            </tr>
          </thead>
          <tbody>
            ${list
              .map((item) => {
                const iconClass = categoryIcons[item.category] || "bi-tools text-secondary";
                const pBadge = priorityBadges[item.priority] || "bg-secondary text-white";
                const sBadge = statusBadges[item.status] || "badge bg-secondary text-white";
                const createdDate = new Date(item.created_at).toLocaleDateString(undefined, {
                  month: "short",
                  day: "numeric",
                });

                return `
                <tr id="complaint-row-${item.id}">
                  <td class="align-middle" style="max-width: 260px;">
                    <div class="d-flex align-items-start gap-2">
                      <div class="mt-1 fs-5"><i class="bi ${iconClass}"></i></div>
                      <div>
                        <div class="fw-bold text-dark">${this.escapeHtml(item.title)}</div>
                        <div class="text-muted small" style="display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden;">
                          ${this.escapeHtml(item.description || "No extra notes")}
                        </div>
                        ${
                          item.resolution_notes
                            ? `<div class="text-success small fw-medium mt-1"><i class="bi bi-check2-all me-1"></i>${this.escapeHtml(item.resolution_notes)}</div>`
                            : ""
                        }
                      </div>
                    </div>
                  </td>

                  <td class="align-middle">
                    <div class="fw-semibold text-dark">${this.escapeHtml(item.pg_name || "PG")}</div>
                    <span class="badge bg-light text-secondary border small">
                      <i class="bi bi-door-open me-1 text-primary"></i>Room ${this.escapeHtml(item.room_no)}
                    </span>
                  </td>

                  <td class="align-middle">
                    ${
                      item.customer_name
                        ? `<div>
                             <div class="fw-medium text-dark">${this.escapeHtml(item.customer_name)}</div>
                             ${
                               item.customer_phone
                                 ? `<a href="https://wa.me/91${this.escapeHtml(item.customer_phone)}?text=${encodeURIComponent(`Hello ${item.customer_name}, regarding your maintenance ticket '${item.title}' for Room ${item.room_no}: The status is now ${item.status.toUpperCase()}.`)}" target="_blank" class="text-success text-decoration-none small" title="Notify Resident on WhatsApp">
                                      <i class="bi bi-whatsapp me-1"></i>+91 ${this.escapeHtml(item.customer_phone)}
                                    </a>`
                                 : ""
                             }
                           </div>`
                        : `<span class="text-muted">-</span>`
                    }
                  </td>

                  <td class="align-middle">
                    <span class="badge ${pBadge} rounded-pill px-2 py-1">${this.escapeHtml(item.priority)}</span>
                  </td>

                  <td class="align-middle">
                    <span class="${sBadge} px-2 py-1 rounded-pill">${this.escapeHtml(item.status)}</span>
                  </td>

                  <td class="align-middle text-muted">${createdDate}</td>

                  <td class="align-middle text-end">
                    <div class="btn-group btn-group-sm">
                      <button
                        type="button"
                        class="btn btn-outline-success"
                        onclick="ComplaintsManager.openResolveModal(${item.id})"
                        title="Update Status / Add Resolution Notes"
                      >
                        <i class="bi bi-check2-circle me-1"></i> Update
                      </button>
                      <button
                        type="button"
                        class="btn btn-outline-danger"
                        onclick="ComplaintsManager.openDeleteModal(${item.id})"
                        title="Delete Ticket"
                      >
                        <i class="bi bi-trash"></i>
                      </button>
                    </div>
                  </td>
                </tr>
              `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  },

  openAddModal(preselectedPgId = null) {
    const alertBox = document.getElementById("addComplaintAlert");
    if (alertBox) alertBox.classList.add("d-none");

    const form = document.getElementById("addComplaintForm");
    if (form) form.reset();

    this.populatePgDropdowns();

    const pgSelect = document.getElementById("addComplaintPg");
    if (pgSelect && preselectedPgId) {
      pgSelect.value = preselectedPgId;
      this.populateResidentSelect(preselectedPgId);
    }

    if (this.modals.add) this.modals.add.show();
  },

  async submitAddComplaint(e) {
    e.preventDefault();
    const alertBox = document.getElementById("addComplaintAlert");
    const spinner = document.getElementById("addComplaintSpinner");
    const submitBtn = document.getElementById("addComplaintSubmitBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;

    const pgId = parseInt(document.getElementById("addComplaintPg")?.value);
    const roomNo = document.getElementById("addComplaintRoom")?.value?.trim();
    const custIdVal = document.getElementById("addComplaintResident")?.value;
    const customerId = custIdVal ? parseInt(custIdVal) : null;
    const category = document.getElementById("addComplaintCategory")?.value;
    const priority = document.getElementById("addComplaintPriority")?.value;
    const title = document.getElementById("addComplaintTitle")?.value?.trim();
    const description = document.getElementById("addComplaintDesc")?.value?.trim();

    try {
      await apiFetch("/complaints", {
        method: "POST",
        body: {
          pg_id: pgId,
          room_no: roomNo,
          customer_id: customerId,
          category: category,
          priority: priority,
          title: title,
          description: description || null,
        },
      });

      if (this.modals.add) this.modals.add.hide();
      this.showToast("Maintenance ticket logged successfully!", "success");
      this.loadComplaints();
      this.loadStats();
    } catch (err) {
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to create complaint ticket.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openResolveModal(id) {
    const complaint = this.complaints.find((c) => c.id === id);
    if (!complaint) return;

    this.currentResolveId = id;
    const idInput = document.getElementById("resolveComplaintId");
    const titleText = document.getElementById("resolveComplaintTitleText");
    const subtitleText = document.getElementById("resolveComplaintSubtitleText");
    const statusSelect = document.getElementById("resolveComplaintStatus");
    const notesInput = document.getElementById("resolveComplaintNotes");
    const alertBox = document.getElementById("resolveComplaintAlert");

    if (idInput) idInput.value = id;
    if (titleText) titleText.textContent = complaint.title;
    if (subtitleText) subtitleText.textContent = `${complaint.pg_name || "PG"} • Room ${complaint.room_no} • Category: ${complaint.category}`;
    if (statusSelect) statusSelect.value = complaint.status || "Resolved";
    if (notesInput) notesInput.value = complaint.resolution_notes || "";
    if (alertBox) alertBox.classList.add("d-none");

    if (this.modals.resolve) this.modals.resolve.show();
  },

  async submitResolveComplaint(e) {
    e.preventDefault();
    const id = this.currentResolveId;
    if (!id) return;

    const alertBox = document.getElementById("resolveComplaintAlert");
    const spinner = document.getElementById("resolveComplaintSpinner");
    const submitBtn = document.getElementById("resolveComplaintSubmitBtn");

    if (alertBox) alertBox.classList.add("d-none");
    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;

    const status = document.getElementById("resolveComplaintStatus")?.value;
    const notes = document.getElementById("resolveComplaintNotes")?.value?.trim();

    try {
      await apiFetch(`/complaints/${id}`, {
        method: "PUT",
        body: {
          status: status,
          resolution_notes: notes || null,
        },
      });

      if (this.modals.resolve) this.modals.resolve.hide();
      this.showToast(`Ticket status updated to ${status}!`, "success");
      this.loadComplaints();
      this.loadStats();
    } catch (err) {
      if (alertBox) {
        alertBox.textContent = err.message || "Failed to update ticket.";
        alertBox.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openDeleteModal(id) {
    this.currentDeleteId = id;
    if (this.modals.delete) this.modals.delete.show();
  },

  async confirmDeleteComplaint() {
    const id = this.currentDeleteId;
    if (!id) return;

    const spinner = document.getElementById("deleteComplaintSpinner");
    const confirmBtn = document.getElementById("confirmDeleteComplaintBtn");

    if (spinner) spinner.classList.remove("d-none");
    if (confirmBtn) confirmBtn.disabled = true;

    try {
      await apiFetch(`/complaints/${id}`, { method: "DELETE" });
      if (this.modals.delete) this.modals.delete.hide();
      this.showToast("Maintenance ticket deleted.", "info");
      this.loadComplaints();
      this.loadStats();
    } catch (err) {
      this.showToast(err.message || "Failed to delete ticket.", "danger");
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (confirmBtn) confirmBtn.disabled = false;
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

// Initialize ComplaintsManager on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  ComplaintsManager.init();
});
