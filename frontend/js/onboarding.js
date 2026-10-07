/**
 * onboarding.js - Resident Move-In Onboarding & Police Verification Desk
 * Form-10 Police Verification Submissions, Legal Declarations, Room Check-In Checklist & Thana Jurisdiction Registers
 * Vanilla JS (ES6+) controller for PG Management System
 */

class OnboardingManager {
    constructor() {
        this.records = [];
        this.stats = null;
        this.properties = [];
        this.currentRecordId = null;

        this.filter = {
            pg_id: "",
            status: "All",
            search: ""
        };

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadStats();
        this.loadRecords();
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for onboarding desk:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("onboard-pg-filter");
        const optionsHtml = this.properties.map(p =>
            `<option value="${p.id}">${this.escapeHtml(p.name)}</option>`
        ).join("");

        if (filterSelect) {
            filterSelect.innerHTML = `<option value="">All PG Properties</option>` + optionsHtml;
            filterSelect.value = this.filter.pg_id || "";
        }
    }

    async loadStats() {
        try {
            const query = this.filter.pg_id ? `?pg_id=${this.filter.pg_id}` : "";
            const stats = await apiFetch(`/onboarding/stats${query}`);
            this.stats = stats;
            this.renderStats(stats);
        } catch (err) {
            console.error("Failed to load onboarding stats:", err);
        }
    }

    renderStats(stats) {
        const totalEl = document.getElementById("stat-onboard-total");
        const verifiedEl = document.getElementById("stat-onboard-verified");
        const submittedEl = document.getElementById("stat-onboard-submitted");
        const pendingEl = document.getElementById("stat-onboard-pending");
        const overdueEl = document.getElementById("stat-onboard-overdue");
        const complianceEl = document.getElementById("stat-onboard-compliance");
        const navBadge = document.getElementById("onboardingPendingNavBadge");

        if (totalEl) totalEl.textContent = stats.total_active_residents || 0;
        if (verifiedEl) verifiedEl.textContent = stats.verified_count || 0;
        if (submittedEl) submittedEl.textContent = stats.submitted_count || 0;
        if (pendingEl) pendingEl.textContent = stats.pending_verification || 0;
        if (overdueEl) overdueEl.textContent = stats.overdue_submissions || 0;
        if (complianceEl) complianceEl.textContent = `${stats.compliance_percentage || 0}%`;

        if (navBadge) {
            const pending = stats.pending_verification || 0;
            if (pending > 0) {
                navBadge.textContent = pending;
                navBadge.classList.remove("d-none");
            } else {
                navBadge.classList.add("d-none");
            }
        }
    }

    async loadRecords() {
        const tbody = document.getElementById("onboardingTableBody");
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
                        Loading move-in onboarding registers & police verification records...
                    </td>
                </tr>
            `;
        }

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.search) params.append("search", this.filter.search);

            const queryString = params.toString() ? `?${params.toString()}` : "";
            const data = await apiFetch(`/onboarding${queryString}`);
            this.records = Array.isArray(data) ? data : [];
            this.renderRecordsTable();
        } catch (err) {
            console.error("Failed to load onboarding records:", err);
            if (tbody) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center py-4 text-danger">
                            <i class="bi bi-exclamation-triangle-fill me-2"></i>
                            Failed to load onboarding register: ${this.escapeHtml(err.message || "Unknown error")}
                        </td>
                    </tr>
                `;
            }
        }
    }

    renderRecordsTable() {
        const tbody = document.getElementById("onboardingTableBody");
        if (!tbody) return;

        if (!this.records || this.records.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5">
                        <div class="text-muted">
                            <i class="bi bi-shield-check display-6 d-block mb-3 text-secondary opacity-50"></i>
                            <h6 class="fw-semibold text-secondary">No resident onboarding records found</h6>
                            <p class="small text-muted mb-0">No records match your selected property or status filter.</p>
                        </div>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.records.map(r => this.renderRecordRow(r)).join("");
    }

    renderRecordRow(r) {
        const statusBadge = this.getStatusBadge(r.police_verification_status, r.is_overdue);
        const joiningDateStr = r.joining_date ? new Date(r.joining_date).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' }) : "N/A";

        return `
            <tr class="align-middle">
                <td class="ps-3">
                    <div class="fw-bold text-dark">${this.escapeHtml(r.customer_name)}</div>
                    <div class="small text-muted d-flex align-items-center gap-1">
                        <span class="badge bg-primary-subtle text-primary border border-primary-subtle font-monospace">Room ${this.escapeHtml(r.customer_room || 'N/A')}</span>
                        <span>•</span>
                        <span>Bed ${this.escapeHtml(r.customer_bed || '1')}</span>
                    </div>
                    <div class="small text-muted" style="font-size: 0.75rem;"><i class="bi bi-building me-1"></i>${this.escapeHtml(r.pg_name)}</div>
                </td>
                <td>
                    <div class="small fw-semibold text-dark">${this.escapeHtml(r.id_proof_type || 'Aadhaar Card')}</div>
                    <div class="small font-monospace text-muted">${this.escapeHtml(r.id_proof_number || 'Pending Upload')}</div>
                    ${r.id_document_verified ? 
                        `<span class="badge bg-success-subtle text-success border border-success-subtle mt-1" style="font-size: 0.65rem;"><i class="bi bi-patch-check-fill me-1"></i>KYC Verified</span>` : 
                        `<span class="badge bg-warning-subtle text-warning border border-warning-subtle mt-1" style="font-size: 0.65rem;"><i class="bi bi-clock me-1"></i>Unverified Doc</span>`
                    }
                </td>
                <td>
                    <div class="small text-dark text-truncate" style="max-width: 220px;" title="${this.escapeHtml(r.permanent_address || '')}">
                        <i class="bi bi-geo-alt text-danger me-1"></i>${this.escapeHtml(r.permanent_address || 'Not Provided')}
                    </div>
                    <div class="small text-muted mt-1">
                        <i class="bi bi-people text-secondary me-1"></i>${this.escapeHtml(r.father_or_guardian_name || 'Guardian: N/A')}
                        ${r.father_or_guardian_phone ? `(<span class="font-monospace">${this.escapeHtml(r.father_or_guardian_phone)}</span>)` : ''}
                    </div>
                </td>
                <td>
                    <div class="small fw-semibold text-dark">${this.escapeHtml(r.occupation_type || 'Corporate')}</div>
                    <div class="small text-muted text-truncate" style="max-width: 180px;">${this.escapeHtml(r.workplace_or_college || 'Not Specified')}</div>
                    ${r.work_id_or_student_id ? `<div class="font-monospace text-muted" style="font-size: 0.7rem;">ID: ${this.escapeHtml(r.work_id_or_student_id)}</div>` : ''}
                </td>
                <td>
                    <div class="small fw-semibold text-dark">
                        <i class="bi bi-shield-shaded text-primary me-1"></i>${this.escapeHtml(r.police_station_name || 'Local Thana')}
                    </div>
                    ${r.acknowledgment_number ? `
                        <div class="small text-success font-monospace mt-1">
                            <i class="bi bi-receipt me-1"></i>Ref: ${this.escapeHtml(r.acknowledgment_number)}
                        </div>
                    ` : '<div class="small text-muted fst-italic">No Ack Ref Logged</div>'}
                </td>
                <td>
                    ${statusBadge}
                    <div class="small text-muted mt-1" style="font-size: 0.7rem;">Check-In: ${joiningDateStr}</div>
                </td>
                <td class="pe-3 text-end">
                    <div class="d-flex align-items-center justify-content-end gap-1">
                        <button type="button" class="btn btn-outline-primary btn-sm px-2 py-1 shadow-sm d-flex align-items-center gap-1"
                                title="Print Official Form-10 Police Verification Sheet"
                                onclick="onboardingManager.openPoliceFormModal(${r.id})">
                            <i class="bi bi-printer"></i>
                            <span class="d-none d-md-inline">Form-10</span>
                        </button>
                        <button type="button" class="btn btn-outline-success btn-sm px-2 py-1"
                                title="Update Police Verification Status"
                                onclick="onboardingManager.openStatusModal(${r.id}, '${this.escapeHtml(r.customer_name)}', '${this.escapeHtml(r.police_verification_status)}', '${this.escapeHtml(r.acknowledgment_number || '')}')">
                            <i class="bi bi-check2-circle"></i>
                        </button>
                        <div class="dropdown d-inline-block">
                            <button class="btn btn-light btn-sm px-2 py-1 border" type="button" data-bs-toggle="dropdown">
                                <i class="bi bi-three-dots-vertical"></i>
                            </button>
                            <ul class="dropdown-menu dropdown-menu-end shadow-sm">
                                <li><a class="dropdown-item small" href="javascript:void(0)" onclick="onboardingManager.openEditModal(${r.id})"><i class="bi bi-pencil me-2 text-warning"></i>Edit Details & Checklist</a></li>
                                <li><a class="dropdown-item small" href="javascript:void(0)" onclick="onboardingManager.openPoliceFormModal(${r.id})"><i class="bi bi-file-earmark-pdf me-2 text-primary"></i>View Police Declaration</a></li>
                            </ul>
                        </div>
                    </div>
                </td>
            </tr>
        `;
    }

    getStatusBadge(status, isOverdue) {
        if (status === "Verified / Stamped") {
            return `<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1 d-inline-flex align-items-center gap-1">
                <i class="bi bi-patch-check-fill"></i> Verified / Stamped
            </span>`;
        } else if (status === "Submitted to Police") {
            return `<span class="badge bg-info-subtle text-info border border-info-subtle px-2 py-1 d-inline-flex align-items-center gap-1">
                <i class="bi bi-send-check-fill"></i> Submitted to Police
            </span>`;
        } else if (isOverdue) {
            return `<span class="badge bg-danger text-white border border-danger shadow-sm px-2 py-1 d-inline-flex align-items-center gap-1">
                <span class="spinner-grow spinner-grow-sm text-white" style="width: 0.4rem; height: 0.4rem;" role="status"></span>
                Action Overdue (>7d)
            </span>`;
        } else {
            return `<span class="badge bg-warning text-dark border border-warning px-2 py-1 d-inline-flex align-items-center gap-1">
                <i class="bi bi-hourglass-split"></i> Pending Submission
            </span>`;
        }
    }

    // ==========================================
    // MODAL HANDLERS
    // ==========================================

    openStatusModal(recordId, residentName, currentStatus, ackNumber) {
        this.currentRecordId = recordId;
        const modalEl = document.getElementById("onboardStatusModal");
        if (!modalEl) return;

        document.getElementById("status-resident-name").textContent = residentName;
        document.getElementById("status-select").value = currentStatus || "Submitted to Police";
        document.getElementById("status-ack-input").value = ackNumber || "";
        document.getElementById("status-notes-input").value = "";

        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        modal.show();
    }

    async handleStatusSubmit(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("statusSubmitBtn");
        const statusVal = document.getElementById("status-select").value;
        const ackNo = document.getElementById("status-ack-input").value.trim();
        const notes = document.getElementById("status-notes-input").value.trim();

        try {
            submitBtn.disabled = true;

            await apiFetch(`/onboarding/${this.currentRecordId}/status`, {
                method: "PUT",
                body: JSON.stringify({
                    police_verification_status: statusVal,
                    acknowledgment_number: ackNo || null,
                    notes: notes || null
                })
            });

            this.showToast("Police verification status updated successfully!", "success");

            const modalEl = document.getElementById("onboardStatusModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadRecords();
        } catch (err) {
            this.showToast("Failed to update status: " + err.message, "danger");
        } finally {
            submitBtn.disabled = false;
        }
    }

    async openPoliceFormModal(recordId) {
        const modalEl = document.getElementById("policeFormModal");
        if (!modalEl) return;

        try {
            const form = await apiFetch(`/onboarding/${recordId}/police-form`);

            document.getElementById("form10-pg-name").textContent = form.pg_property_name;
            document.getElementById("form10-pg-address").textContent = form.pg_property_address;
            document.getElementById("form10-thana").textContent = form.police_jurisdiction_thana;
            document.getElementById("form10-hash").textContent = form.digital_compliance_hash;
            document.getElementById("form10-resident-name").textContent = form.resident_name;
            document.getElementById("form10-phone").textContent = form.resident_phone;
            document.getElementById("form10-room").textContent = `${form.room_number} (Bed: ${form.bed_number || '1'})`;
            document.getElementById("form10-checkin").textContent = form.joining_date;
            document.getElementById("form10-id-proof").textContent = `${form.id_proof_type} - ${form.id_proof_number}`;
            document.getElementById("form10-perm-address").textContent = form.permanent_address;
            document.getElementById("form10-guardian").textContent = `${form.father_or_guardian_name} (${form.father_or_guardian_phone})`;
            document.getElementById("form10-occupation").textContent = form.occupation;
            document.getElementById("form10-workplace").textContent = `${form.workplace_or_institution} (ID: ${form.work_or_student_id || 'N/A'})`;
            document.getElementById("form10-declaration").textContent = form.declaration_text;
            document.getElementById("form10-status-badge").textContent = form.verification_status;
            document.getElementById("form10-ack-no").textContent = form.acknowledgment_number ? `Ack Ref: ${form.acknowledgment_number}` : 'Awaiting Police Acknowledgment';

            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        } catch (err) {
            this.showToast("Failed to generate Police Verification Sheet: " + err.message, "danger");
        }
    }

    async openEditModal(recordId) {
        this.currentRecordId = recordId;
        const modalEl = document.getElementById("editOnboardingModal");
        if (!modalEl) return;

        try {
            const r = await apiFetch(`/onboarding/${recordId}`);

            document.getElementById("edit-onboard-name").textContent = r.customer_name;
            document.getElementById("edit-onboard-station").value = r.police_station_name || "";
            document.getElementById("edit-onboard-status").value = r.police_verification_status || "Pending";
            document.getElementById("edit-onboard-ack").value = r.acknowledgment_number || "";
            document.getElementById("edit-onboard-perm-address").value = r.permanent_address || "";
            document.getElementById("edit-onboard-guardian-name").value = r.father_or_guardian_name || "";
            document.getElementById("edit-onboard-guardian-phone").value = r.father_or_guardian_phone || "";
            document.getElementById("edit-onboard-occupation").value = r.occupation_type || "Corporate Employee";
            document.getElementById("edit-onboard-workplace").value = r.workplace_or_college || "";
            document.getElementById("edit-onboard-work-id").value = r.work_id_or_student_id || "";
            document.getElementById("edit-onboard-checklist").value = r.checkin_checklist || "";
            document.getElementById("edit-onboard-notes").value = r.notes || "";

            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        } catch (err) {
            this.showToast("Failed to fetch onboarding details: " + err.message, "danger");
        }
    }

    async handleEditSubmit(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("editOnboardSubmitBtn");

        const station = document.getElementById("edit-onboard-station").value.trim();
        const status = document.getElementById("edit-onboard-status").value;
        const ack = document.getElementById("edit-onboard-ack").value.trim();
        const permAddress = document.getElementById("edit-onboard-perm-address").value.trim();
        const guardianName = document.getElementById("edit-onboard-guardian-name").value.trim();
        const guardianPhone = document.getElementById("edit-onboard-guardian-phone").value.trim();
        const occupation = document.getElementById("edit-onboard-occupation").value.trim();
        const workplace = document.getElementById("edit-onboard-workplace").value.trim();
        const workId = document.getElementById("edit-onboard-work-id").value.trim();
        const checklist = document.getElementById("edit-onboard-checklist").value.trim();
        const notes = document.getElementById("edit-onboard-notes").value.trim();

        try {
            submitBtn.disabled = true;

            const payload = {
                police_station_name: station,
                police_verification_status: status,
                acknowledgment_number: ack || null,
                permanent_address: permAddress,
                father_or_guardian_name: guardianName,
                father_or_guardian_phone: guardianPhone,
                occupation_type: occupation,
                workplace_or_college: workplace,
                work_id_or_student_id: workId,
                checkin_checklist: checklist,
                notes: notes || null
            };

            await apiFetch(`/onboarding/${this.currentRecordId}`, {
                method: "PUT",
                body: JSON.stringify(payload)
            });

            this.showToast("Onboarding & verification records saved!", "success");

            const modalEl = document.getElementById("editOnboardingModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadRecords();
        } catch (err) {
            this.showToast("Failed to save changes: " + err.message, "danger");
        } finally {
            submitBtn.disabled = false;
        }
    }

    exportCsv() {
        const token = Auth.getToken();
        const params = new URLSearchParams();
        if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
        if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);

        const url = `${CONFIG.API_BASE_URL}/onboarding/export?${params.toString()}`;

        fetch(url, {
            headers: {
                "Authorization": `Bearer ${token}`
            }
        })
        .then(res => {
            if (!res.ok) throw new Error("Failed to export police verification register");
            return res.blob();
        })
        .then(blob => {
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = `police_verification_register_${new Date().toISOString().split('T')[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            this.showToast("Police verification register exported successfully!", "success");
        })
        .catch(err => {
            this.showToast(err.message, "danger");
        });
    }

    initEventListeners() {
        // Tab activation
        const tabBtn = document.getElementById("nav-onboarding-tab");
        if (tabBtn) {
            tabBtn.addEventListener("shown.bs.tab", () => {
                this.init();
            });
        }

        // Filters
        const pgFilter = document.getElementById("onboard-pg-filter");
        if (pgFilter) {
            pgFilter.addEventListener("change", (e) => {
                this.filter.pg_id = e.target.value;
                this.loadStats();
                this.loadRecords();
            });
        }

        const statusFilter = document.getElementById("onboard-status-filter");
        if (statusFilter) {
            statusFilter.addEventListener("change", (e) => {
                this.filter.status = e.target.value;
                this.loadRecords();
            });
        }

        const searchInput = document.getElementById("onboard-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.filter.search = e.target.value.trim();
                    this.loadRecords();
                }, 300);
            });
        }

        // Refresh button
        const refreshBtn = document.getElementById("btnRefreshOnboarding");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", () => {
                this.loadStats();
                this.loadRecords();
            });
        }

        // Export button
        const exportBtn = document.getElementById("btnExportOnboardingCsv");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.exportCsv());
        }

        // Forms
        const statusForm = document.getElementById("onboardStatusForm");
        if (statusForm) {
            statusForm.addEventListener("submit", (e) => this.handleStatusSubmit(e));
        }

        const editForm = document.getElementById("editOnboardingForm");
        if (editForm) {
            editForm.addEventListener("submit", (e) => this.handleEditSubmit(e));
        }
    }

    showToast(message, type = "info") {
        if (window.showToast) {
            window.showToast(message, type);
        } else {
            console.log(`[Toast ${type}]: ${message}`);
        }
    }

    escapeHtml(str) {
        if (!str) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
}

// Global instance
const onboardingManager = new OnboardingManager();
