/**
 * gate_passes.js - Resident Gate Pass, Curfew Monitoring & Digital Movement Register
 * Vanilla JS (ES6+) controller for PG Management System
 */

class GatePassesManager {
    constructor() {
        this.passes = [];
        this.stats = null;
        this.properties = [];
        this.customers = [];
        this.currentFilter = {
            pg_id: "",
            status: "All",
            pass_type: "All",
            search: ""
        };
        this.activePunchPass = null;
        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadCustomers();
        this.loadStats();
        this.loadPasses();
    }

    initEventListeners() {
        // PG filter
        const pgSelect = document.getElementById("gatepass-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.currentFilter.pg_id = e.target.value;
                this.loadStats();
                this.loadPasses();
                this.filterCustomerDropdown(e.target.value);
            });
        }

        // Status filter
        const statusSelect = document.getElementById("gatepass-status-filter");
        if (statusSelect) {
            statusSelect.addEventListener("change", (e) => {
                this.currentFilter.status = e.target.value;
                this.loadPasses();
            });
        }

        // Pass Type filter
        const typeSelect = document.getElementById("gatepass-type-filter");
        if (typeSelect) {
            typeSelect.addEventListener("change", (e) => {
                this.currentFilter.pass_type = e.target.value;
                this.loadPasses();
            });
        }

        // Search input
        const searchInput = document.getElementById("gatepass-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.currentFilter.search = e.target.value.trim();
                    this.loadPasses();
                }, 300);
            });
        }

        // Quick Security Pass Code Punch Console
        const quickPunchForm = document.getElementById("quickGatePassPunchForm");
        if (quickPunchForm) {
            quickPunchForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleQuickPunchLookup();
            });
        }

        // Create Gate Pass Form
        const createForm = document.getElementById("createGatePassForm");
        if (createForm) {
            createForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleCreateGatePass();
            });
        }

        // Gate Punch Action Form (Inside Modal)
        const punchConfirmBtn = document.getElementById("confirmGatePunchBtn");
        if (punchConfirmBtn) {
            punchConfirmBtn.addEventListener("click", () => {
                this.executeGatePunch();
            });
        }

        // PG selection change in create modal to auto-filter residents
        const modalPgSelect = document.getElementById("gp-modal-pg");
        if (modalPgSelect) {
            modalPgSelect.addEventListener("change", (e) => {
                this.filterCustomerDropdown(e.target.value, "gp-modal-customer");
            });
        }

        // Resident selection in create modal to auto-populate emergency contact
        const modalCustSelect = document.getElementById("gp-modal-customer");
        if (modalCustSelect) {
            modalCustSelect.addEventListener("change", (e) => {
                const custId = parseInt(e.target.value, 10);
                const cust = this.customers.find(c => c.id === custId);
                if (cust && cust.emergency_contact_phone) {
                    const guardianInput = document.getElementById("gp-modal-guardian-phone");
                    if (guardianInput && !guardianInput.value) {
                        guardianInput.value = cust.emergency_contact_phone;
                    }
                }
            });
        }
    }

    async fetchWithAuth(url, options = {}) {
        const token = localStorage.getItem("token");
        const headers = {
            "Content-Type": "application/json",
            ...(options.headers || {})
        };
        if (token) {
            headers["Authorization"] = `Bearer ${token}`;
        }
        const res = await fetch(url, { ...options, headers });
        if (res.status === 401) {
            if (typeof handleLogout === "function") {
                handleLogout();
            } else {
                localStorage.removeItem("token");
                window.location.href = "index.html";
            }
            throw new Error("Session expired. Please log in again.");
        }
        return res;
    }

    async loadProperties() {
        try {
            const res = await this.fetchWithAuth("/api/pgs");
            if (res.ok) {
                this.properties = await res.json();
                this.populatePropertyDropdowns();
            }
        } catch (err) {
            console.error("Error loading properties:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("gatepass-pg-filter");
        const modalSelect = document.getElementById("gp-modal-pg");

        if (filterSelect) {
            const currentVal = filterSelect.value;
            filterSelect.innerHTML = '<option value="">All PG Properties</option>';
            this.properties.forEach(pg => {
                filterSelect.innerHTML += `<option value="${pg.id}">${escapeHtml(pg.name)}</option>`;
            });
            if (currentVal) filterSelect.value = currentVal;
        }

        if (modalSelect) {
            modalSelect.innerHTML = '<option value="">Select PG Property</option>';
            this.properties.forEach(pg => {
                modalSelect.innerHTML += `<option value="${pg.id}">${escapeHtml(pg.name)}</option>`;
            });
        }
    }

    async loadCustomers() {
        try {
            const res = await this.fetchWithAuth("/api/customers");
            if (res.ok) {
                this.customers = await res.json();
                this.filterCustomerDropdown("", "gp-modal-customer");
            }
        } catch (err) {
            console.error("Error loading customers:", err);
        }
    }

    filterCustomerDropdown(pgId = "", targetId = "gp-modal-customer") {
        const custSelect = document.getElementById(targetId);
        if (!custSelect) return;

        custSelect.innerHTML = '<option value="">Select Resident</option>';
        const filtered = this.customers.filter(c => {
            const matchPg = !pgId || String(c.pg_id) === String(pgId);
            const isActive = c.status === "active";
            return matchPg && isActive;
        });

        filtered.forEach(c => {
            custSelect.innerHTML += `<option value="${c.id}">${escapeHtml(c.name)} (Room ${escapeHtml(c.room_no || 'N/A')}, Bed ${escapeHtml(c.bed_no || '1')})</option>`;
        });
    }

    async loadStats() {
        try {
            let url = "/api/gate-passes/stats";
            if (this.currentFilter.pg_id) {
                url += `?pg_id=${encodeURIComponent(this.currentFilter.pg_id)}`;
            }
            const res = await this.fetchWithAuth(url);
            if (res.ok) {
                this.stats = await res.json();
                this.renderStats();
            }
        } catch (err) {
            console.error("Error loading gate pass stats:", err);
        }
    }

    renderStats() {
        if (!this.stats) return;

        const outsideElem = document.getElementById("gate-stat-outside");
        const breachesElem = document.getElementById("gate-stat-breaches");
        const todayElem = document.getElementById("gate-stat-today");
        const pendingElem = document.getElementById("gate-stat-pending");
        const returnedElem = document.getElementById("gate-stat-returned");
        const navBadge = document.getElementById("gatePassesActiveNavBadge");

        if (outsideElem) outsideElem.textContent = this.stats.total_active_outside || 0;
        if (breachesElem) {
            breachesElem.textContent = this.stats.curfew_breaches || 0;
            if (this.stats.curfew_breaches > 0) {
                breachesElem.parentElement.classList.add("text-danger", "fw-bold");
            } else {
                breachesElem.parentElement.classList.remove("text-danger", "fw-bold");
            }
        }
        if (todayElem) todayElem.textContent = this.stats.today_requests || 0;
        if (pendingElem) pendingElem.textContent = this.stats.pending_approval || 0;
        if (returnedElem) returnedElem.textContent = this.stats.total_returned_history || 0;

        if (navBadge) {
            const totalActive = (this.stats.total_active_outside || 0);
            navBadge.textContent = totalActive;
            navBadge.style.display = totalActive > 0 ? "inline-block" : "none";
            if (this.stats.curfew_breaches > 0) {
                navBadge.className = "badge bg-danger ms-1 animate__animated animate__pulse animate__infinite";
            } else {
                navBadge.className = "badge bg-warning text-dark ms-1";
            }
        }
    }

    async loadPasses() {
        const tbody = document.getElementById("gatePassesTableBody");
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" class="text-center py-4">
                        <div class="spinner-border text-primary spinner-border-sm me-2" role="status"></div>
                        <span class="text-muted">Loading resident gate passes & curfew movement register...</span>
                    </td>
                </tr>
            `;
        }

        try {
            const params = new URLSearchParams();
            if (this.currentFilter.pg_id) params.append("pg_id", this.currentFilter.pg_id);
            if (this.currentFilter.status && this.currentFilter.status !== "All") params.append("status", this.currentFilter.status);
            if (this.currentFilter.pass_type && this.currentFilter.pass_type !== "All") params.append("pass_type", this.currentFilter.pass_type);
            if (this.currentFilter.search) params.append("search", this.currentFilter.search);

            const res = await this.fetchWithAuth(`/api/gate-passes?${params.toString()}`);
            if (res.ok) {
                this.passes = await res.json();
                this.renderPassesTable();
            } else {
                if (tbody) {
                    tbody.innerHTML = `
                        <tr>
                            <td colspan="8" class="text-center py-4 text-danger">
                                <i class="fas fa-exclamation-triangle me-2"></i>Failed to load gate passes. Please try again.
                            </td>
                        </tr>
                    `;
                }
            }
        } catch (err) {
            console.error("Error loading gate passes:", err);
            if (tbody) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="8" class="text-center py-4 text-danger">
                            <i class="fas fa-exclamation-circle me-2"></i>Network error loading gate passes.
                        </td>
                    </tr>
                `;
            }
        }
    }

    renderPassesTable() {
        const tbody = document.getElementById("gatePassesTableBody");
        if (!tbody) return;

        if (!this.passes || this.passes.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" class="text-center py-5">
                        <div class="text-muted mb-2"><i class="fas fa-id-badge fa-3x text-secondary opacity-50"></i></div>
                        <h6 class="fw-semibold text-secondary">No resident gate passes found</h6>
                        <p class="text-muted small mb-0">No movements match the selected filters. Use "+ Issue Resident Pass" to log a night-out or leave pass.</p>
                    </td>
                </tr>
            `;
            return;
        }

        let html = "";
        this.passes.forEach(p => {
            const statusBadge = this.getStatusBadge(p.status, p.is_overdue);
            const passTypeBadge = this.getPassTypeBadge(p.pass_type);
            const departureStr = this.formatDateTime(p.departure_datetime);
            const returnStr = this.formatDateTime(p.expected_return_datetime);
            const exitStr = p.actual_exit_at ? this.formatDateTime(p.actual_exit_at) : '<span class="text-muted fst-italic">Pending exit</span>';
            const returnDoneStr = p.actual_return_at ? this.formatDateTime(p.actual_return_at) : '<span class="text-muted fst-italic">Not returned</span>';

            const guardianHtml = p.guardian_contact 
                ? `<div><i class="fas fa-phone-alt text-success me-1 small"></i><span class="small font-monospace">${escapeHtml(p.guardian_contact)}</span> ${p.guardian_notified ? '<span class="badge bg-success-subtle text-success border border-success-subtle ms-1" style="font-size:0.65rem;">Notified</span>' : ''}</div>`
                : '<span class="text-muted small">Not provided</span>';

            html += `
                <tr class="${p.is_overdue ? 'table-danger' : ''}">
                    <td>
                        <span class="badge bg-dark font-monospace px-2 py-1 fs-7">
                            <i class="fas fa-barcode me-1 text-warning"></i>${escapeHtml(p.pass_code)}
                        </span>
                        <div class="small text-muted mt-1" style="font-size:0.75rem;">
                            Issued: ${this.formatDate(p.created_at)}
                        </div>
                    </td>
                    <td>
                        <div class="fw-bold text-dark">${escapeHtml(p.customer_name)}</div>
                        <div class="small text-muted">
                            <i class="fas fa-door-open me-1"></i>Room ${escapeHtml(p.customer_room || 'N/A')} (Bed ${escapeHtml(p.customer_bed || '1')})
                        </div>
                        <div class="small text-primary">
                            <i class="fas fa-building me-1"></i>${escapeHtml(p.pg_name || 'PG')}
                        </div>
                    </td>
                    <td>
                        ${passTypeBadge}
                        <div class="small text-muted mt-1 text-truncate" style="max-width: 170px;" title="${escapeHtml(p.purpose || 'No purpose')}">
                            ${escapeHtml(p.purpose || 'General leave')}
                        </div>
                    </td>
                    <td>
                        <div class="small">
                            <span class="text-muted">Out:</span> <strong>${departureStr}</strong>
                        </div>
                        <div class="small mt-1">
                            <span class="text-muted">Due:</span> <strong class="${p.is_overdue ? 'text-danger' : 'text-dark'}">${returnStr}</strong>
                        </div>
                    </td>
                    <td>
                        <div class="small">
                            <span class="text-muted">Exit:</span> ${exitStr}
                        </div>
                        <div class="small mt-1">
                            <span class="text-muted">In:</span> ${returnDoneStr}
                        </div>
                    </td>
                    <td>
                        ${statusBadge}
                        ${guardianHtml}
                    </td>
                    <td>
                        <div class="small text-muted text-truncate" style="max-width: 180px;" title="${escapeHtml(p.destination_address || 'N/A')}">
                            <i class="fas fa-map-marker-alt text-danger me-1"></i>${escapeHtml(p.destination_address || 'Local / In-city')}
                        </div>
                        ${p.gate_security_notes ? `<div class="small text-secondary text-truncate mt-1" style="max-width: 180px;" title="${escapeHtml(p.gate_security_notes)}"><i class="fas fa-shield-alt me-1"></i>${escapeHtml(p.gate_security_notes)}</div>` : ''}
                    </td>
                    <td class="text-end">
                        <div class="btn-group btn-group-sm">
                            <button class="btn btn-outline-primary" title="View Digital Gate Pass & QR Token" onclick="gatePassesManager.openDigitalPassModal(${p.id})">
                                <i class="fas fa-qrcode"></i>
                            </button>
                            ${(p.status === "Approved" || p.status === "Out (Active)" || p.status === "Curfew Breach") ? `
                                <button class="btn ${p.status === 'Approved' ? 'btn-outline-warning' : 'btn-outline-success'}" title="Gate Punch Out / In" onclick="gatePassesManager.openGatePunchModal(${p.id})">
                                    <i class="fas ${p.status === 'Approved' ? 'fa-sign-out-alt' : 'fa-sign-in-alt'}"></i>
                                </button>
                            ` : ''}
                            <button class="btn btn-outline-danger" title="Delete Pass Record" onclick="gatePassesManager.deleteGatePass(${p.id})">
                                <i class="fas fa-trash-alt"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        });

        tbody.innerHTML = html;
    }

    getStatusBadge(status, isOverdue) {
        if (isOverdue || status === "Curfew Breach") {
            return '<span class="badge bg-danger text-white border border-danger shadow-sm"><i class="fas fa-exclamation-triangle me-1"></i>Curfew Breach</span>';
        }
        switch (status) {
            case "Approved":
                return '<span class="badge bg-info-subtle text-info border border-info-subtle"><i class="fas fa-check-circle me-1"></i>Approved (Gate Ready)</span>';
            case "Out (Active)":
                return '<span class="badge bg-warning text-dark border border-warning shadow-sm"><i class="fas fa-walking me-1"></i>Out (Active)</span>';
            case "Returned":
                return '<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="fas fa-home me-1"></i>Returned</span>';
            case "Pending Approval":
                return '<span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle"><i class="fas fa-clock me-1"></i>Pending Warden</span>';
            case "Rejected":
                return '<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="fas fa-times-circle me-1"></i>Rejected</span>';
            case "Cancelled":
                return '<span class="badge bg-light text-muted border"><i class="fas fa-ban me-1"></i>Cancelled</span>';
            default:
                return `<span class="badge bg-secondary">${escapeHtml(status)}</span>`;
        }
    }

    getPassTypeBadge(type) {
        switch (type) {
            case "Night-Out Stay":
                return '<span class="badge bg-primary-subtle text-primary border border-primary-subtle"><i class="fas fa-moon me-1"></i>Night-Out Stay</span>';
            case "Late-Night Entry":
                return '<span class="badge bg-warning-subtle text-dark border border-warning-subtle"><i class="fas fa-clock me-1"></i>Late-Night Entry</span>';
            case "Weekend Travel / Home Visit":
                return '<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="fas fa-suitcase-rolling me-1"></i>Home / Weekend</span>';
            case "Office Night Shift":
                return '<span class="badge bg-dark-subtle text-dark border border-dark-subtle"><i class="fas fa-laptop-code me-1"></i>Office Night Shift</span>';
            case "Emergency Leave":
                return '<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="fas fa-ambulance me-1"></i>Emergency Leave</span>';
            default:
                return `<span class="badge bg-secondary">${escapeHtml(type)}</span>`;
        }
    }

    formatDateTime(dtStr) {
        if (!dtStr) return "N/A";
        const d = new Date(dtStr);
        if (isNaN(d.getTime())) return dtStr;
        return d.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            hour: "2-digit",
            minute: "2-digit",
            hour12: true
        });
    }

    formatDate(dtStr) {
        if (!dtStr) return "N/A";
        const d = new Date(dtStr);
        if (isNaN(d.getTime())) return dtStr;
        return d.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric"
        });
    }

    // =========================================================================
    // QUICK SECURITY CODE LOOKUP & GATE PUNCH
    // =========================================================================

    async handleQuickPunchLookup() {
        const input = document.getElementById("quick-pass-code");
        if (!input || !input.value.trim()) return;

        const code = input.value.trim().toUpperCase();
        try {
            const res = await this.fetchWithAuth("/api/gate-passes/verify-code", {
                method: "POST",
                body: JSON.stringify({ pass_code: code })
            });

            if (res.ok) {
                const pass = await res.json();
                input.value = "";
                this.openGatePunchModal(pass.id, pass);
            } else {
                const errData = await res.json().catch(() => ({}));
                showToast(errData.detail || `Pass code '${code}' not found or invalid.`, "danger");
            }
        } catch (err) {
            console.error("Error looking up pass code:", err);
            showToast("Network error verifying gate pass code.", "danger");
        }
    }

    openGatePunchModal(passId, preloadedPass = null) {
        const pass = preloadedPass || this.passes.find(p => p.id === passId);
        if (!pass) return;

        this.activePunchPass = pass;

        const codeElem = document.getElementById("punch-modal-pass-code");
        const residentElem = document.getElementById("punch-modal-resident");
        const typeElem = document.getElementById("punch-modal-type");
        const timingElem = document.getElementById("punch-modal-timing");
        const notesInput = document.getElementById("punch-modal-notes");
        const punchActionSelect = document.getElementById("punch-modal-action");

        if (codeElem) codeElem.textContent = pass.pass_code;
        if (residentElem) residentElem.textContent = `${pass.customer_name} (Room ${pass.customer_room || 'N/A'}, ${pass.pg_name || 'PG'})`;
        if (typeElem) typeElem.textContent = pass.pass_type;
        if (timingElem) timingElem.textContent = `Out: ${this.formatDateTime(pass.departure_datetime)} | Due Back: ${this.formatDateTime(pass.expected_return_datetime)}`;
        if (notesInput) notesInput.value = "";

        // Default smart action based on current status
        if (punchActionSelect) {
            if (pass.status === "Approved") {
                punchActionSelect.value = "punch_out";
            } else if (pass.status === "Out (Active)" || pass.status === "Curfew Breach") {
                punchActionSelect.value = "punch_in";
            }
        }

        const modal = new bootstrap.Modal(document.getElementById("gatePunchModal"));
        modal.show();
    }

    async executeGatePunch() {
        if (!this.activePunchPass) return;

        const actionSelect = document.getElementById("punch-modal-action");
        const notesInput = document.getElementById("punch-modal-notes");

        const action = actionSelect ? actionSelect.value : "punch_out";
        const notes = notesInput ? notesInput.value.trim() : "";

        try {
            const res = await this.fetchWithAuth(`/api/gate-passes/${this.activePunchPass.id}/punch`, {
                method: "POST",
                body: JSON.stringify({ action, notes })
            });

            if (res.ok) {
                const updated = await res.json();
                showToast(`Pass ${updated.pass_code} successfully clocked ${action === 'punch_out' ? 'OUT of PG' : 'BACK IN'}!`, "success");
                const modal = bootstrap.Modal.getInstance(document.getElementById("gatePunchModal"));
                if (modal) modal.hide();
                this.loadStats();
                this.loadPasses();
            } else {
                const errData = await res.json().catch(() => ({}));
                showToast(errData.detail || "Failed to log gate movement punch.", "danger");
            }
        } catch (err) {
            console.error("Error executing gate punch:", err);
            showToast("Network error executing gate punch.", "danger");
        }
    }

    // =========================================================================
    // CREATE GATE PASS (ADMIN / WARDEN)
    // =========================================================================

    openCreatePassModal() {
        const form = document.getElementById("createGatePassForm");
        if (form) form.reset();

        // Prefill default departure and return datetimes
        const depInput = document.getElementById("gp-modal-dep-time");
        const retInput = document.getElementById("gp-modal-ret-time");

        const now = new Date();
        const tonight = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 20, 0, 0);
        const tomorrowMorning = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 8, 0, 0);

        if (depInput) depInput.value = this.toLocalISOString(tonight);
        if (retInput) retInput.value = this.toLocalISOString(tomorrowMorning);

        // Pre-select current PG filter if active
        if (this.currentFilter.pg_id) {
            const pgSelect = document.getElementById("gp-modal-pg");
            if (pgSelect) {
                pgSelect.value = this.currentFilter.pg_id;
                this.filterCustomerDropdown(this.currentFilter.pg_id, "gp-modal-customer");
            }
        }

        const modal = new bootstrap.Modal(document.getElementById("createGatePassModal"));
        modal.show();
    }

    toLocalISOString(date) {
        const pad = (n) => String(n).padStart(2, "0");
        return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
    }

    async handleCreateGatePass() {
        const pgId = parseInt(document.getElementById("gp-modal-pg").value, 10);
        const customerId = parseInt(document.getElementById("gp-modal-customer").value, 10);
        const passType = document.getElementById("gp-modal-pass-type").value;
        const departure = document.getElementById("gp-modal-dep-time").value;
        const expectedReturn = document.getElementById("gp-modal-ret-time").value;
        const destination = document.getElementById("gp-modal-destination").value.trim();
        const purpose = document.getElementById("gp-modal-purpose").value.trim();
        const guardianContact = document.getElementById("gp-modal-guardian-phone").value.trim();
        const guardianNotified = document.getElementById("gp-modal-guardian-notified").checked;
        const approvedBy = document.getElementById("gp-modal-approved-by").value.trim() || "Warden / Manager";

        if (!pgId || !customerId) {
            showToast("Please select PG Property and Resident.", "warning");
            return;
        }

        if (!departure || !expectedReturn) {
            showToast("Please specify departure and expected return times.", "warning");
            return;
        }

        if (new Date(departure) >= new Date(expectedReturn)) {
            showToast("Expected return time must be strictly after departure time.", "warning");
            return;
        }

        const payload = {
            pg_id: pgId,
            customer_id: customerId,
            pass_type: passType,
            departure_datetime: departure,
            expected_return_datetime: expectedReturn,
            destination_address: destination || null,
            purpose: purpose || null,
            guardian_contact: guardianContact || null,
            guardian_notified: guardianNotified,
            approved_by: approvedBy
        };

        try {
            const res = await this.fetchWithAuth("/api/gate-passes", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            if (res.ok) {
                const created = await res.json();
                showToast(`Gate pass issued successfully! Pass Code: ${created.pass_code}`, "success");
                const modal = bootstrap.Modal.getInstance(document.getElementById("createGatePassModal"));
                if (modal) modal.hide();
                this.loadStats();
                this.loadPasses();
            } else {
                const errData = await res.json().catch(() => ({}));
                showToast(errData.detail || "Failed to create gate pass.", "danger");
            }
        } catch (err) {
            console.error("Error creating gate pass:", err);
            showToast("Network error creating gate pass.", "danger");
        }
    }

    // =========================================================================
    // DIGITAL PASS CARD & TOKEN PREVIEW
    // =========================================================================

    openDigitalPassModal(passId) {
        const pass = this.passes.find(p => p.id === passId);
        if (!pass) return;

        const codeDisplay = document.getElementById("digipass-code");
        const residentName = document.getElementById("digipass-resident");
        const roomBed = document.getElementById("digipass-room-bed");
        const pgName = document.getElementById("digipass-pg");
        const passType = document.getElementById("digipass-type");
        const validFrom = document.getElementById("digipass-from");
        const validUntil = document.getElementById("digipass-until");
        const statusBadge = document.getElementById("digipass-status");
        const destAddress = document.getElementById("digipass-destination");
        const purpose = document.getElementById("digipass-purpose");
        const guardianInfo = document.getElementById("digipass-guardian");
        const approvalInfo = document.getElementById("digipass-approval");

        if (codeDisplay) codeDisplay.textContent = pass.pass_code;
        if (residentName) residentName.textContent = pass.customer_name;
        if (roomBed) roomBed.textContent = `Room ${pass.customer_room || 'N/A'} • Bed ${pass.customer_bed || '1'}`;
        if (pgName) pgName.textContent = pass.pg_name || 'PG Accommodation';
        if (passType) passType.textContent = pass.pass_type;
        if (validFrom) validFrom.textContent = this.formatDateTime(pass.departure_datetime);
        if (validUntil) validUntil.textContent = this.formatDateTime(pass.expected_return_datetime);
        if (statusBadge) statusBadge.innerHTML = this.getStatusBadge(pass.status, pass.is_overdue);
        if (destAddress) destAddress.textContent = pass.destination_address || 'Not specified';
        if (purpose) purpose.textContent = pass.purpose || 'Personal / General night leave';
        if (guardianInfo) guardianInfo.textContent = pass.guardian_contact ? `${pass.guardian_contact} ${pass.guardian_notified ? '(Parent / Guardian Verified)' : ''}` : 'On File with Administration';
        if (approvalInfo) approvalInfo.textContent = `Authorized by: ${pass.approved_by || 'Hostel Administration'}`;

        const modal = new bootstrap.Modal(document.getElementById("digitalGatePassModal"));
        modal.show();
    }

    // =========================================================================
    // DELETE PASS
    // =========================================================================

    async deleteGatePass(passId) {
        if (!confirm("Are you sure you want to permanently delete this gate pass record?")) return;

        try {
            const res = await this.fetchWithAuth(`/api/gate-passes/${passId}`, {
                method: "DELETE"
            });

            if (res.ok) {
                showToast("Gate pass record deleted.", "success");
                this.loadStats();
                this.loadPasses();
            } else {
                const errData = await res.json().catch(() => ({}));
                showToast(errData.detail || "Failed to delete pass record.", "danger");
            }
        } catch (err) {
            console.error("Error deleting gate pass:", err);
            showToast("Network error deleting gate pass.", "danger");
        }
    }

    // =========================================================================
    // CSV EXPORT
    // =========================================================================

    async exportCSV() {
        try {
            let url = "/api/gate-passes/export";
            if (this.currentFilter.pg_id) {
                url += `?pg_id=${encodeURIComponent(this.currentFilter.pg_id)}`;
            }
            const res = await this.fetchWithAuth(url);
            if (res.ok) {
                const blob = await res.blob();
                const downloadUrl = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = downloadUrl;
                const timestamp = new Date().toISOString().split("T")[0];
                a.download = `gate_movement_register_${timestamp}.csv`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(downloadUrl);
                showToast("Gate Movement Register CSV downloaded successfully.", "success");
            } else {
                showToast("Failed to download movement register CSV.", "danger");
            }
        } catch (err) {
            console.error("Error exporting gate passes CSV:", err);
            showToast("Network error during CSV export.", "danger");
        }
    }
}

// Global instance initialization
let gatePassesManager;
document.addEventListener("DOMContentLoaded", () => {
    gatePassesManager = new GatePassesManager();

    // Hook into tab switch to load passes lazily or on activation
    const gatePassesTabBtn = document.getElementById("nav-gatepasses-tab");
    if (gatePassesTabBtn) {
        gatePassesTabBtn.addEventListener("shown.bs.tab", () => {
            gatePassesManager.init();
        });
    }
});
