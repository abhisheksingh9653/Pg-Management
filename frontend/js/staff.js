/**
 * staff.js - Staff, Housekeeping & Service Task Roster Desk
 * Vanilla JS (ES6+) controller for PG Management System
 */

class StaffManager {
    constructor() {
        this.staffList = [];
        this.requests = [];
        this.salaries = [];
        this.stats = null;
        this.properties = [];

        this.staffFilter = {
            pg_id: "",
            role: "All",
            status: "All",
            search: ""
        };

        this.hkFilter = {
            pg_id: "",
            status: "All",
            service_type: "All",
            search: ""
        };

        this.salaryFilter = {
            pg_id: "",
            month: ""
        };

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.populateMonthFilter();
        this.loadStats();
        this.loadStaff();
        this.loadHousekeepingRequests();
        this.loadSalaries();
    }

    populateMonthFilter() {
        const salaryMonthSelect = document.getElementById("staff-salary-month-filter");
        const modalSalaryMonth = document.getElementById("salary-month-input");
        const today = new Date();
        const options = [];

        for (let i = 0; i < 7; i++) {
            const d = new Date(today.getFullYear(), today.getMonth() - i, 1);
            const val = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
            const label = d.toLocaleDateString("en-US", { month: "short", year: "numeric" });
            options.push({ val, label });
        }

        if (salaryMonthSelect) {
            salaryMonthSelect.innerHTML = `<option value="">All Payout Months</option>` +
                options.map(o => `<option value="${o.val}">${o.label}</option>`).join("");
        }

        if (modalSalaryMonth) {
            modalSalaryMonth.innerHTML = options.map(o => `<option value="${o.val}">${o.label}</option>`).join("");
        }
    }

    initEventListeners() {
        // Staff filters
        const staffPgFilter = document.getElementById("staff-pg-filter");
        if (staffPgFilter) {
            staffPgFilter.addEventListener("change", (e) => {
                this.staffFilter.pg_id = e.target.value;
                this.loadStaff();
                this.loadStats();
            });
        }

        const staffRoleFilter = document.getElementById("staff-role-filter");
        if (staffRoleFilter) {
            staffRoleFilter.addEventListener("change", (e) => {
                this.staffFilter.role = e.target.value;
                this.loadStaff();
            });
        }

        const staffStatusFilter = document.getElementById("staff-status-filter");
        if (staffStatusFilter) {
            staffStatusFilter.addEventListener("change", (e) => {
                this.staffFilter.status = e.target.value;
                this.loadStaff();
            });
        }

        const staffSearchInput = document.getElementById("staff-search-input");
        if (staffSearchInput) {
            let timer;
            staffSearchInput.addEventListener("input", (e) => {
                clearTimeout(timer);
                timer = setTimeout(() => {
                    this.staffFilter.search = e.target.value;
                    this.loadStaff();
                }, 300);
            });
        }

        // Housekeeping filters
        const hkPgFilter = document.getElementById("hk-pg-filter");
        if (hkPgFilter) {
            hkPgFilter.addEventListener("change", (e) => {
                this.hkFilter.pg_id = e.target.value;
                this.loadHousekeepingRequests();
                this.loadStats();
            });
        }

        const hkStatusFilter = document.getElementById("hk-status-filter");
        if (hkStatusFilter) {
            hkStatusFilter.addEventListener("change", (e) => {
                this.hkFilter.status = e.target.value;
                this.loadHousekeepingRequests();
            });
        }

        const hkServiceFilter = document.getElementById("hk-service-filter");
        if (hkServiceFilter) {
            hkServiceFilter.addEventListener("change", (e) => {
                this.hkFilter.service_type = e.target.value;
                this.loadHousekeepingRequests();
            });
        }

        const hkSearchInput = document.getElementById("hk-search-input");
        if (hkSearchInput) {
            let timer;
            hkSearchInput.addEventListener("input", (e) => {
                clearTimeout(timer);
                timer = setTimeout(() => {
                    this.hkFilter.search = e.target.value;
                    this.loadHousekeepingRequests();
                }, 300);
            });
        }

        // Salary month filter
        const salMonthFilter = document.getElementById("staff-salary-month-filter");
        if (salMonthFilter) {
            salMonthFilter.addEventListener("change", (e) => {
                this.salaryFilter.month = e.target.value;
                this.loadSalaries();
            });
        }

        // Forms
        const addStaffForm = document.getElementById("addStaffForm");
        if (addStaffForm) {
            addStaffForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleSaveStaff();
            });
        }

        const assignTaskForm = document.getElementById("assignHousekeepingForm");
        if (assignTaskForm) {
            assignTaskForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleAssignTask();
            });
        }

        const salaryForm = document.getElementById("recordStaffSalaryForm");
        if (salaryForm) {
            salaryForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleRecordSalary();
            });
        }

        // Refresh & Export
        const btnRefresh = document.getElementById("btnRefreshStaffDesk");
        if (btnRefresh) {
            btnRefresh.addEventListener("click", () => {
                this.loadStats();
                this.loadStaff();
                this.loadHousekeepingRequests();
                this.loadSalaries();
            });
        }

        const btnExport = document.getElementById("btnExportStaffCsv");
        if (btnExport) {
            btnExport.addEventListener("click", () => this.exportCsv());
        }
    }

    async loadProperties() {
        try {
            this.properties = await apiFetch("/pgs");
            const staffPgSelect = document.getElementById("staff-pg-filter");
            const hkPgSelect = document.getElementById("hk-pg-filter");
            const modalStaffPg = document.getElementById("staff-property-select");

            const options = `<option value="">All PG Properties</option>` +
                this.properties.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");

            if (staffPgSelect) staffPgSelect.innerHTML = options;
            if (hkPgSelect) hkPgSelect.innerHTML = options;

            if (modalStaffPg) {
                modalStaffPg.innerHTML = `<option value="">Assign to All / General</option>` +
                    this.properties.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
            }
        } catch (err) {
            console.error("Failed to load PG properties:", err);
        }
    }

    async loadStats() {
        try {
            const pgId = this.staffFilter.pg_id || this.hkFilter.pg_id || "";
            const url = `/staff/stats${pgId ? `?pg_id=${pgId}` : ""}`;
            this.stats = await apiFetch(url);

            const elTotalStaff = document.getElementById("stat-staff-total");
            const elActiveStaff = document.getElementById("stat-staff-active");
            const elPendingTasks = document.getElementById("stat-staff-pending-tasks");
            const elCompletedToday = document.getElementById("stat-staff-completed-today");
            const elAvgRating = document.getElementById("stat-staff-avg-rating");
            const elTotalWages = document.getElementById("stat-staff-total-wages");
            const navBadge = document.getElementById("staffTasksNavBadge");

            if (elTotalStaff) elTotalStaff.textContent = this.stats.total_staff || 0;
            if (elActiveStaff) elActiveStaff.textContent = this.stats.active_staff || 0;
            if (elPendingTasks) elPendingTasks.textContent = this.stats.pending_housekeeping_requests || 0;
            if (elCompletedToday) elCompletedToday.textContent = this.stats.completed_today || 0;
            if (elAvgRating) elAvgRating.textContent = `${Number(this.stats.average_rating || 5.0).toFixed(1)} ★`;
            if (elTotalWages) elTotalWages.textContent = `₹${Number(this.stats.total_wages_this_month || 0).toLocaleString("en-IN")}`;

            if (navBadge) {
                const pending = this.stats.pending_housekeeping_requests || 0;
                if (pending > 0) {
                    navBadge.textContent = pending;
                    navBadge.classList.remove("d-none");
                } else {
                    navBadge.classList.add("d-none");
                }
            }
        } catch (err) {
            console.error("Failed to load staff stats:", err);
        }
    }

    async loadStaff() {
        const tbody = document.getElementById("staffRosterTableBody");
        if (!tbody) return;

        try {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted"><span class="spinner-border spinner-border-sm me-2"></span>Loading staff roster...</td></tr>`;

            const params = new URLSearchParams();
            if (this.staffFilter.pg_id) params.append("pg_id", this.staffFilter.pg_id);
            if (this.staffFilter.role && this.staffFilter.role !== "All") params.append("role", this.staffFilter.role);
            if (this.staffFilter.status && this.staffFilter.status !== "All") params.append("status", this.staffFilter.status);
            if (this.staffFilter.search) params.append("search", this.staffFilter.search);

            const url = `/staff${params.toString() ? `?${params.toString()}` : ""}`;
            this.staffList = await apiFetch(url);

            if (!this.staffList || this.staffList.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-5 text-muted">
                    <i class="bi bi-people display-6 d-block mb-2 text-secondary opacity-50"></i>
                    No staff members registered. Click <strong>Add Staff Member</strong> to build your roster.
                </td></tr>`;
                return;
            }

            tbody.innerHTML = this.staffList.map(s => {
                const statusBadge = s.status === "active"
                    ? `<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-check-circle-fill me-1"></i>Active</span>`
                    : (s.status === "on_leave"
                        ? `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i class="bi bi-clock-history me-1"></i>On Leave</span>`
                        : `<span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle px-2 py-1">Inactive</span>`);

                const roleBadge = this.getRoleBadge(s.role);

                return `
                    <tr>
                        <td class="ps-3">
                            <div class="d-flex align-items-center gap-2">
                                <div class="avatar-sm rounded-circle bg-primary-subtle text-primary fw-bold d-flex align-items-center justify-content-center" style="width: 38px; height: 38px; font-size: 0.9rem;">
                                    ${escapeHtml(s.name.substring(0, 2).toUpperCase())}
                                </div>
                                <div>
                                    <div class="fw-bold text-dark">${escapeHtml(s.name)}</div>
                                    <small class="text-muted"><i class="bi bi-telephone me-1"></i>${escapeHtml(s.phone)}</small>
                                </div>
                            </div>
                        </td>
                        <td>${roleBadge}</td>
                        <td>
                            <div class="small fw-semibold text-dark"><i class="bi bi-building me-1 text-muted"></i>${escapeHtml(s.pg_name || "All Properties")}</div>
                            <small class="text-muted"><i class="bi bi-clock me-1"></i>${escapeHtml(s.shift_timings)}</small>
                        </td>
                        <td>
                            <div class="fw-bold text-dark">₹${Number(s.monthly_salary || 0).toLocaleString("en-IN")}</div>
                            <small class="text-muted">per month</small>
                        </td>
                        <td>${statusBadge}</td>
                        <td>
                            <span class="badge ${s.active_tasks_count > 0 ? "bg-info-subtle text-info-emphasis border border-info-subtle" : "bg-light text-muted border"} px-2 py-1">
                                <i class="bi bi-list-task me-1"></i>${s.active_tasks_count || 0} active
                            </span>
                        </td>
                        <td class="text-end pe-3">
                            <div class="btn-group btn-group-sm">
                                <button type="button" class="btn btn-outline-success" title="Record Salary Payout" onclick="window.staffManager.openSalaryModal(${s.id})">
                                    <i class="bi bi-cash-stack"></i>
                                </button>
                                <button type="button" class="btn btn-outline-primary" title="Edit Staff Member" onclick="window.staffManager.openEditStaffModal(${s.id})">
                                    <i class="bi bi-pencil"></i>
                                </button>
                                <button type="button" class="btn btn-outline-danger" title="Delete Staff Member" onclick="window.staffManager.deleteStaff(${s.id}, '${escapeHtml(s.name)}')">
                                    <i class="bi bi-trash"></i>
                                </button>
                            </div>
                        </td>
                    </tr>
                `;
            }).join("");

        } catch (err) {
            console.error("Failed to load staff roster:", err);
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-1"></i>Failed to load staff: ${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async loadHousekeepingRequests() {
        const tbody = document.getElementById("housekeepingTasksTableBody");
        if (!tbody) return;

        try {
            tbody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-muted"><span class="spinner-border spinner-border-sm me-2"></span>Loading cleaning tasks...</td></tr>`;

            const params = new URLSearchParams();
            if (this.hkFilter.pg_id) params.append("pg_id", this.hkFilter.pg_id);
            if (this.hkFilter.status && this.hkFilter.status !== "All") params.append("status", this.hkFilter.status);
            if (this.hkFilter.service_type && this.hkFilter.service_type !== "All") params.append("service_type", this.hkFilter.service_type);
            if (this.hkFilter.search) params.append("search", this.hkFilter.search);

            const url = `/staff/housekeeping/requests${params.toString() ? `?${params.toString()}` : ""}`;
            this.requests = await apiFetch(url);

            if (!this.requests || this.requests.length === 0) {
                tbody.innerHTML = `<tr><td colspan="8" class="text-center py-5 text-muted">
                    <i class="bi bi-check2-all display-6 d-block mb-2 text-success opacity-50"></i>
                    All caught up! No active housekeeping requests match your filters.
                </td></tr>`;
                return;
            }

            tbody.innerHTML = this.requests.map(r => {
                const statusBadge = this.getHkStatusBadge(r.status);
                const assignedBadge = r.assigned_staff_id
                    ? `<span class="badge bg-light text-dark border px-2 py-1"><i class="bi bi-person-check-fill text-success me-1"></i>${escapeHtml(r.assigned_staff_name)}</span>`
                    : `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i class="bi bi-person-dash me-1"></i>Unassigned</span>`;

                const ratingHtml = r.rating
                    ? `<div class="text-warning small">${"★".repeat(r.rating)}${"☆".repeat(5 - r.rating)} <span class="text-muted fw-normal" style="font-size:0.75rem;">(${r.rating}/5)</span></div>${r.feedback ? `<small class="text-muted d-block text-truncate" style="max-width:180px;" title="${escapeHtml(r.feedback)}">"${escapeHtml(r.feedback)}"</small>` : ""}`
                    : `<span class="text-muted small">-</span>`;

                return `
                    <tr>
                        <td class="ps-3">
                            <span class="badge bg-primary-subtle text-primary border border-primary-subtle fs-6 px-2 py-1 font-monospace">
                                Room ${escapeHtml(r.room_number)}
                            </span>
                            <small class="text-muted d-block" style="font-size: 0.75rem;">${escapeHtml(r.pg_name || "PG")}</small>
                        </td>
                        <td>
                            <div class="fw-semibold text-dark">${this.getServiceTypeIcon(r.service_type)} ${escapeHtml(r.service_type)}</div>
                            <small class="text-muted"><i class="bi bi-clock me-1"></i>${escapeHtml(r.time_slot)}</small>
                        </td>
                        <td>
                            <div class="fw-bold text-dark">${escapeHtml(r.customer_name || "Resident")}</div>
                            <small class="text-muted">${escapeHtml(r.customer_phone || "")}</small>
                        </td>
                        <td>
                            <div class="small fw-semibold text-dark">${escapeHtml(r.requested_date)}</div>
                            ${r.special_instructions ? `<small class="text-muted d-block text-truncate" style="max-width: 160px;" title="${escapeHtml(r.special_instructions)}"><i class="bi bi-info-circle me-1"></i>${escapeHtml(r.special_instructions)}</small>` : ""}
                        </td>
                        <td>${assignedBadge}</td>
                        <td>${statusBadge}</td>
                        <td>${ratingHtml}</td>
                        <td class="text-end pe-3">
                            <div class="btn-group btn-group-sm">
                                <button type="button" class="btn btn-outline-primary" title="Assign / Reassign Staff" onclick="window.staffManager.openAssignModal(${r.id})">
                                    <i class="bi bi-person-plus"></i>
                                </button>
                                <button type="button" class="btn btn-outline-success" title="Update Status" onclick="window.staffManager.quickUpdateStatus(${r.id}, '${r.status}')">
                                    <i class="bi bi-arrow-repeat"></i>
                                </button>
                                <button type="button" class="btn btn-outline-danger" title="Remove Task" onclick="window.staffManager.deleteHousekeepingRequest(${r.id})">
                                    <i class="bi bi-trash"></i>
                                </button>
                            </div>
                        </td>
                    </tr>
                `;
            }).join("");

        } catch (err) {
            console.error("Failed to load housekeeping requests:", err);
            tbody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-1"></i>Failed to load tasks: ${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async loadSalaries() {
        const tbody = document.getElementById("staffSalariesTableBody");
        if (!tbody) return;

        try {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-3 text-muted"><span class="spinner-border spinner-border-sm me-2"></span>Loading salary ledger...</td></tr>`;

            const params = new URLSearchParams();
            if (this.salaryFilter.pg_id) params.append("pg_id", this.salaryFilter.pg_id);
            if (this.salaryFilter.month) params.append("month", this.salaryFilter.month);

            const url = `/staff/salaries${params.toString() ? `?${params.toString()}` : ""}`;
            this.salaries = await apiFetch(url);

            if (!this.salaries || this.salaries.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No salary disbursements recorded for this cycle.</td></tr>`;
                return;
            }

            tbody.innerHTML = this.salaries.map(s => `
                <tr>
                    <td class="ps-3">
                        <div class="fw-bold text-dark">${escapeHtml(s.staff_name)}</div>
                        <small class="text-muted">${escapeHtml(s.staff_role)}</small>
                    </td>
                    <td><span class="badge bg-light text-dark border font-monospace px-2 py-1">${escapeHtml(s.salary_month)}</span></td>
                    <td class="fw-bold text-success">₹${Number(s.amount || 0).toLocaleString("en-IN")}</td>
                    <td>${escapeHtml(s.payment_date)}</td>
                    <td><span class="badge bg-secondary-subtle text-secondary px-2 py-1">${escapeHtml(s.payment_mode)}</span></td>
                    <td><span class="small font-monospace text-muted">${escapeHtml(s.transaction_ref || "-")}</span></td>
                    <td class="pe-3"><small class="text-muted">${escapeHtml(s.notes || "-")}</small></td>
                </tr>
            `).join("");

        } catch (err) {
            console.error("Failed to load salaries:", err);
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-3 text-danger">Failed to load salaries: ${escapeHtml(err.message)}</td></tr>`;
        }
    }

    getRoleBadge(role) {
        switch (role) {
            case "Housekeeping":
                return `<span class="badge bg-info-subtle text-info-emphasis border border-info-subtle px-2 py-1"><i class="bi bi-brush me-1"></i>Housekeeping</span>`;
            case "Cook":
                return `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i class="bi bi-egg-fried me-1"></i>Cook</span>`;
            case "Security Guard":
                return `<span class="badge bg-dark-subtle text-dark border border-dark-subtle px-2 py-1"><i class="bi bi-shield-lock me-1"></i>Security</span>`;
            case "Electrician":
                return `<span class="badge bg-primary-subtle text-primary border border-primary-subtle px-2 py-1"><i class="bi bi-lightning-charge me-1"></i>Electrician</span>`;
            case "Plumber":
                return `<span class="badge bg-teal-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-wrench-adjustable me-1"></i>Plumber</span>`;
            default:
                return `<span class="badge bg-secondary-subtle text-secondary border px-2 py-1"><i class="bi bi-person me-1"></i>${escapeHtml(role)}</span>`;
        }
    }

    getHkStatusBadge(status) {
        switch (status) {
            case "Requested":
                return `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i class="bi bi-hourglass-split me-1"></i>Requested</span>`;
            case "Assigned":
                return `<span class="badge bg-info-subtle text-info-emphasis border border-info-subtle px-2 py-1"><i class="bi bi-person-check me-1"></i>Assigned</span>`;
            case "In Progress":
                return `<span class="badge bg-primary-subtle text-primary border border-primary-subtle px-2 py-1"><i class="bi bi-arrow-repeat me-1 spinner-border spinner-border-sm" style="width:0.6rem;height:0.6rem;"></i> In Progress</span>`;
            case "Completed":
                return `<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-check2-circle me-1"></i>Completed</span>`;
            case "Cancelled":
                return `<span class="badge bg-danger-subtle text-danger border border-danger-subtle px-2 py-1"><i class="bi bi-x-circle me-1"></i>Cancelled</span>`;
            default:
                return `<span class="badge bg-secondary-subtle text-secondary">${escapeHtml(status)}</span>`;
        }
    }

    getServiceTypeIcon(type) {
        switch (type) {
            case "Room Cleaning": return `<i class="bi bi-stars text-primary me-1"></i>`;
            case "Deep Bathroom Clean": return `<i class="bi bi-droplet-half text-info me-1"></i>`;
            case "Bed Linen Change": return `<i class="bi bi-layers text-success me-1"></i>`;
            case "Dusting & Mopping": return `<i class="bi bi-brush text-warning me-1"></i>`;
            case "Trash Disposal": return `<i class="bi bi-trash text-secondary me-1"></i>`;
            default: return `<i class="bi bi-card-checklist me-1"></i>`;
        }
    }

    openAddStaffModal() {
        const form = document.getElementById("addStaffForm");
        if (form) form.reset();
        const staffIdField = document.getElementById("edit-staff-id");
        if (staffIdField) staffIdField.value = "";
        const modalTitle = document.getElementById("addStaffModalLabel");
        if (modalTitle) modalTitle.textContent = "Add New Staff Member";

        const modal = new bootstrap.Modal(document.getElementById("addStaffModal"));
        modal.show();
    }

    openEditStaffModal(staffId) {
        const staff = this.staffList.find(s => s.id === staffId);
        if (!staff) return;

        document.getElementById("edit-staff-id").value = staff.id;
        document.getElementById("staff-name-input").value = staff.name;
        document.getElementById("staff-phone-input").value = staff.phone;
        document.getElementById("staff-role-select").value = staff.role;
        document.getElementById("staff-shift-input").value = staff.shift_timings;
        document.getElementById("staff-salary-input").value = staff.monthly_salary;
        document.getElementById("staff-status-select").value = staff.status;
        document.getElementById("staff-property-select").value = staff.pg_id || "";
        document.getElementById("staff-id-proof-input").value = staff.id_proof_number || "";
        document.getElementById("staff-notes-input").value = staff.notes || "";

        const modalTitle = document.getElementById("addStaffModalLabel");
        if (modalTitle) modalTitle.textContent = "Edit Staff Member Details";

        const modal = new bootstrap.Modal(document.getElementById("addStaffModal"));
        modal.show();
    }

    async handleSaveStaff() {
        const staffId = document.getElementById("edit-staff-id").value;
        const pgIdVal = document.getElementById("staff-property-select").value;

        const payload = {
            name: document.getElementById("staff-name-input").value.trim(),
            phone: document.getElementById("staff-phone-input").value.trim(),
            role: document.getElementById("staff-role-select").value,
            shift_timings: document.getElementById("staff-shift-input").value.trim(),
            monthly_salary: parseFloat(document.getElementById("staff-salary-input").value || 0),
            status: document.getElementById("staff-status-select").value,
            pg_id: pgIdVal ? parseInt(pgIdVal) : null,
            id_proof_number: document.getElementById("staff-id-proof-input").value.trim() || null,
            notes: document.getElementById("staff-notes-input").value.trim() || null
        };

        try {
            if (staffId) {
                await apiFetch(`/staff/${staffId}`, {
                    method: "PUT",
                    body: payload
                });
                showToast("Staff member details updated successfully", "success");
            } else {
                await apiFetch("/staff", {
                    method: "POST",
                    body: payload
                });
                showToast("New staff member registered successfully", "success");
            }

            const modalEl = document.getElementById("addStaffModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadStaff();
        } catch (err) {
            showToast(err.message || "Failed to save staff member", "danger");
        }
    }

    async deleteStaff(staffId, staffName) {
        if (!confirm(`Are you sure you want to remove "${staffName}" from the staff roster?`)) {
            return;
        }

        try {
            await apiFetch(`/staff/${staffId}`, { method: "DELETE" });
            showToast(`Staff member "${staffName}" deleted successfully`, "success");
            this.loadStats();
            this.loadStaff();
        } catch (err) {
            showToast(err.message || "Failed to delete staff member", "danger");
        }
    }

    openAssignModal(requestId) {
        const req = this.requests.find(r => r.id === requestId);
        if (!req) return;

        document.getElementById("assign-task-id").value = req.id;
        document.getElementById("assign-task-room").textContent = `Room ${req.room_number}`;
        document.getElementById("assign-task-service").textContent = req.service_type;

        // Populate staff dropdown
        const staffSelect = document.getElementById("assign-staff-select");
        if (staffSelect) {
            staffSelect.innerHTML = `<option value="">Select Staff Member</option>` +
                this.staffList
                    .filter(s => s.status === "active")
                    .map(s => `<option value="${s.id}" ${req.assigned_staff_id === s.id ? "selected" : ""}>${escapeHtml(s.name)} (${escapeHtml(s.role)})</option>`)
                    .join("");
        }

        const modal = new bootstrap.Modal(document.getElementById("assignHousekeepingModal"));
        modal.show();
    }

    async handleAssignTask() {
        const taskId = document.getElementById("assign-task-id").value;
        const staffIdVal = document.getElementById("assign-staff-select").value;

        if (!staffIdVal) {
            showToast("Please select a staff member to assign.", "warning");
            return;
        }

        try {
            await apiFetch(`/staff/housekeeping/requests/${taskId}/assign`, {
                method: "PUT",
                body: {
                    assigned_staff_id: parseInt(staffIdVal),
                    status: "Assigned"
                }
            });

            showToast("Staff assigned to cleaning task successfully", "success");
            const modalEl = document.getElementById("assignHousekeepingModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadHousekeepingRequests();
            this.loadStaff();
        } catch (err) {
            showToast(err.message || "Failed to assign staff", "danger");
        }
    }

    async quickUpdateStatus(requestId, currentStatus) {
        const statuses = ["Requested", "Assigned", "In Progress", "Completed", "Cancelled"];
        const nextStatus = currentStatus === "Requested" ? "In Progress"
            : (currentStatus === "Assigned" ? "In Progress"
                : (currentStatus === "In Progress" ? "Completed" : "In Progress"));

        const notes = prompt(`Update task status to "${nextStatus}"? (Enter optional completion notes):`, "");
        if (notes === null) return; // User pressed cancel

        try {
            await apiFetch(`/staff/housekeeping/requests/${requestId}/status`, {
                method: "PUT",
                body: {
                    status: nextStatus,
                    completion_notes: notes.trim() || null
                }
            });

            showToast(`Task marked as "${nextStatus}"`, "success");
            this.loadStats();
            this.loadHousekeepingRequests();
            this.loadStaff();
        } catch (err) {
            showToast(err.message || "Failed to update status", "danger");
        }
    }

    async deleteHousekeepingRequest(requestId) {
        if (!confirm("Are you sure you want to remove this housekeeping task?")) {
            return;
        }

        try {
            await apiFetch(`/staff/housekeeping/requests/${requestId}`, { method: "DELETE" });
            showToast("Housekeeping task removed successfully", "success");
            this.loadStats();
            this.loadHousekeepingRequests();
            this.loadStaff();
        } catch (err) {
            showToast(err.message || "Failed to delete task", "danger");
        }
    }

    openSalaryModal(staffId) {
        const staff = this.staffList.find(s => s.id === staffId);
        if (!staff) return;

        document.getElementById("salary-staff-id").value = staff.id;
        document.getElementById("salary-staff-name-display").textContent = `${staff.name} (${staff.role})`;
        document.getElementById("salary-amount-input").value = staff.monthly_salary || 0;
        document.getElementById("salary-date-input").value = new Date().toISOString().split("T")[0];

        const today = new Date();
        const currentMonthVal = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}`;
        const monthSelect = document.getElementById("salary-month-input");
        if (monthSelect) monthSelect.value = currentMonthVal;

        const modal = new bootstrap.Modal(document.getElementById("recordStaffSalaryModal"));
        modal.show();
    }

    async handleRecordSalary() {
        const staffId = parseInt(document.getElementById("salary-staff-id").value);
        const staff = this.staffList.find(s => s.id === staffId);

        const payload = {
            staff_id: staffId,
            pg_id: staff ? staff.pg_id : null,
            salary_month: document.getElementById("salary-month-input").value,
            amount: parseFloat(document.getElementById("salary-amount-input").value),
            payment_date: document.getElementById("salary-date-input").value || null,
            payment_mode: document.getElementById("salary-mode-select").value,
            transaction_ref: document.getElementById("salary-ref-input").value.trim() || null,
            notes: document.getElementById("salary-notes-input").value.trim() || null,
            sync_to_expenses: document.getElementById("salary-sync-expense-check").checked
        };

        try {
            await apiFetch("/staff/salaries", {
                method: "POST",
                body: payload
            });

            showToast("Salary disbursement recorded successfully", "success");
            const modalEl = document.getElementById("recordStaffSalaryModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadSalaries();
        } catch (err) {
            showToast(err.message || "Failed to disburse salary", "danger");
        }
    }

    exportCsv() {
        const pgId = this.staffFilter.pg_id || "";
        const token = localStorage.getItem(CONFIG.TOKEN_KEY);
        const url = `${CONFIG.API_BASE_URL}/staff/export${pgId ? `?pg_id=${pgId}` : ""}`;

        fetch(url, {
            headers: token ? { "Authorization": `Bearer ${token}` } : {}
        })
            .then(res => {
                if (!res.ok) throw new Error("Export failed");
                return res.blob();
            })
            .then(blob => {
                const downloadUrl = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = downloadUrl;
                a.download = `staff_housekeeping_roster_${new Date().toISOString().split("T")[0]}.csv`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                showToast("Staff & housekeeping roster downloaded successfully", "success");
            })
            .catch(err => showToast(err.message || "Export failed", "danger"));
    }
}

// Global instance
window.staffManager = new StaffManager();
document.addEventListener("DOMContentLoaded", () => {
    const tabEl = document.getElementById("nav-staff-tab");
    if (tabEl) {
        tabEl.addEventListener("shown.bs.tab", () => {
            window.staffManager.init();
        });
    }
});
