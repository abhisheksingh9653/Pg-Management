/**
 * visitors.js - Visitor & Guest Stay Desk, Overnight Gate Pass Approval Engine & Security Entry Register
 * Vanilla JS (ES6+) controller for PG Management System
 */

class VisitorManager {
    constructor() {
        this.passes = [];
        this.stats = null;
        this.currentFilter = {
            pg_id: "",
            status: "All",
            visit_type: "All",
            search: ""
        };
        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadStats();
        this.loadPasses();
    }

    initEventListeners() {
        // PG filter
        const pgSelect = document.getElementById("visitor-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.currentFilter.pg_id = e.target.value;
                this.loadStats();
                this.loadPasses();
            });
        }

        // Status filter buttons / select
        const statusSelect = document.getElementById("visitor-status-filter");
        if (statusSelect) {
            statusSelect.addEventListener("change", (e) => {
                this.currentFilter.status = e.target.value;
                this.loadPasses();
            });
        }

        // Visit type filter
        const typeSelect = document.getElementById("visitor-type-filter");
        if (typeSelect) {
            typeSelect.addEventListener("change", (e) => {
                this.currentFilter.visit_type = e.target.value;
                this.loadPasses();
            });
        }

        // Search input
        const searchInput = document.getElementById("visitor-search-input");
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

        // Quick Gate Punch Console form
        const gatePunchForm = document.getElementById("quickGatePunchForm");
        if (gatePunchForm) {
            gatePunchForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleQuickPunch();
            });
        }

        // Walk-in visitor modal form
        const addVisitorForm = document.getElementById("addVisitorForm");
        if (addVisitorForm) {
            addVisitorForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleCreateVisitor();
            });

            // Auto-calculate nights and charges on date changes
            const arrInput = document.getElementById("v-expected-arrival");
            const depInput = document.getElementById("v-expected-departure");
            const typeInput = document.getElementById("v-visit-type");
            const rateInput = document.getElementById("v-charge-rate");

            const updateCalc = () => {
                if (typeInput && typeInput.value === "Overnight Stay" && arrInput.value && depInput.value) {
                    const arr = new Date(arrInput.value);
                    const dep = new Date(depInput.value);
                    const diffDays = Math.max(1, Math.ceil((dep - arr) / (1000 * 60 * 60 * 24)));
                    const rate = parseFloat(rateInput ? rateInput.value : 500) || 500;
                    const total = diffDays * rate;
                    const calcEl = document.getElementById("v-calc-summary");
                    if (calcEl) {
                        calcEl.innerHTML = `<span class="badge bg-primary text-white">${diffDays} Night(s)</span> × ₹${rate}/night = <strong>₹${total.toLocaleString('en-IN')}</strong>`;
                    }
                } else {
                    const calcEl = document.getElementById("v-calc-summary");
                    if (calcEl) calcEl.innerHTML = `<span class="badge bg-secondary">Day Visit — No overnight surcharge</span>`;
                }
            };

            if (arrInput) arrInput.addEventListener("change", updateCalc);
            if (depInput) depInput.addEventListener("change", updateCalc);
            if (typeInput) typeInput.addEventListener("change", () => {
                const chargeContainer = document.getElementById("v-charge-container");
                if (chargeContainer) {
                    chargeContainer.style.display = typeInput.value === "Overnight Stay" ? "block" : "none";
                }
                updateCalc();
            });
            if (rateInput) rateInput.addEventListener("input", updateCalc);
        }

        // Review & Approval modal form
        const reviewForm = document.getElementById("reviewVisitorForm");
        if (reviewForm) {
            reviewForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleReviewSubmit();
            });
        }
    }

    async loadProperties() {
        try {
            const res = await apiRequest("/pgs");
            const pgs = res || [];
            const selectEl = document.getElementById("visitor-pg-filter");
            const walkinPgEl = document.getElementById("v-pg-id");
            if (selectEl) {
                selectEl.innerHTML = `<option value="">All PG Properties</option>` +
                    pgs.map(p => `<option value="${p.id}">${escapeHtml(p.name)} (${p.city})</option>`).join("");
            }
            if (walkinPgEl) {
                walkinPgEl.innerHTML = pgs.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
                this.loadResidentsForPg(walkinPgEl.value);
                walkinPgEl.addEventListener("change", (e) => this.loadResidentsForPg(e.target.value));
            }
        } catch (err) {
            console.error("Failed to load properties for visitor desk:", err);
        }
    }

    async loadResidentsForPg(pgId) {
        const custSelect = document.getElementById("v-customer-id");
        if (!custSelect) return;
        try {
            const url = pgId ? `/customers?pg_id=${pgId}&status=active` : `/customers?status=active`;
            const residents = await apiRequest(url) || [];
            custSelect.innerHTML = residents.map(r =>
                `<option value="${r.id}">${escapeHtml(r.name)} (Room ${r.room_no || 'N/A'}) - ${r.phone}</option>`
            ).join("");
        } catch (err) {
            console.error("Failed to load residents for walk-in visitor modal:", err);
        }
    }

    async loadStats() {
        try {
            let url = "/visitors/stats";
            if (this.currentFilter.pg_id) {
                url += `?pg_id=${this.currentFilter.pg_id}`;
            }
            const stats = await apiRequest(url);
            this.stats = stats;
            this.renderStats(stats);
        } catch (err) {
            console.error("Failed to fetch visitor stats:", err);
        }
    }

    renderStats(stats) {
        if (!stats) return;
        const totalEl = document.getElementById("v-stat-today");
        const insideEl = document.getElementById("v-stat-inside");
        const pendingEl = document.getElementById("v-stat-pending");
        const overstayEl = document.getElementById("v-stat-overstay");
        const revenueEl = document.getElementById("v-stat-revenue");

        if (totalEl) totalEl.textContent = stats.total_visitors_today ?? 0;
        if (insideEl) insideEl.textContent = stats.currently_inside_pg ?? 0;
        if (pendingEl) pendingEl.textContent = stats.pending_overnight_requests ?? 0;
        if (overstayEl) overstayEl.textContent = stats.overstay_alerts ?? 0;
        if (revenueEl) revenueEl.textContent = `₹${(stats.total_guest_charges_month || 0).toLocaleString('en-IN')}`;
    }

    async loadPasses() {
        try {
            let url = `/visitors?limit=100`;
            if (this.currentFilter.pg_id) url += `&pg_id=${encodeURIComponent(this.currentFilter.pg_id)}`;
            if (this.currentFilter.status && this.currentFilter.status !== "All") url += `&status=${encodeURIComponent(this.currentFilter.status)}`;
            if (this.currentFilter.visit_type && this.currentFilter.visit_type !== "All") url += `&visit_type=${encodeURIComponent(this.currentFilter.visit_type)}`;
            if (this.currentFilter.search) url += `&search=${encodeURIComponent(this.currentFilter.search)}`;

            const passes = await apiRequest(url);
            this.passes = passes || [];
            this.renderPassesTable(this.passes);
        } catch (err) {
            console.error("Failed to load visitor passes:", err);
        }
    }

    renderPassesTable(passes) {
        const tbody = document.getElementById("visitors-table-body");
        if (!tbody) return;

        if (!passes || passes.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" class="text-center py-5 text-muted">
                        <i class="bi bi-person-badge-fill display-5 d-block mb-2 text-secondary"></i>
                        <h5>No visitor passes found</h5>
                        <p class="small text-muted mb-0">Try clearing filters or register a new walk-in visitor entry.</p>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = passes.map(p => {
            const isInside = p.status === "Checked In";
            const isPending = p.status === "Pending";
            const isApproved = p.status === "Approved";
            const isOverstay = p.is_overstayed;

            // Status Badge styling
            let statusBadge = "";
            if (isOverstay) {
                statusBadge = `<span class="badge bg-danger text-white"><i class="bi bi-exclamation-triangle-fill me-1"></i>Overstay Alert</span>`;
            } else if (p.status === "Checked In") {
                statusBadge = `<span class="badge bg-success text-white"><span class="spinner-grow spinner-grow-sm me-1" role="status" style="width: 0.5rem; height: 0.5rem;"></span>Inside Premises</span>`;
            } else if (p.status === "Approved") {
                statusBadge = `<span class="badge bg-primary text-white"><i class="bi bi-check-circle-fill me-1"></i>Approved (Gate Ready)</span>`;
            } else if (p.status === "Pending") {
                statusBadge = `<span class="badge bg-warning text-dark"><i class="bi bi-hourglass-split me-1"></i>Approval Pending</span>`;
            } else if (p.status === "Checked Out") {
                statusBadge = `<span class="badge bg-secondary text-white"><i class="bi bi-box-arrow-right me-1"></i>Checked Out</span>`;
            } else if (p.status === "Rejected") {
                statusBadge = `<span class="badge bg-dark text-white"><i class="bi bi-x-circle-fill me-1"></i>Rejected</span>`;
            } else {
                statusBadge = `<span class="badge bg-light text-dark">${escapeHtml(p.status)}</span>`;
            }

            // Visit Type Badge
            const typeBadge = p.visit_type === "Overnight Stay"
                ? `<span class="badge bg-purple text-white" style="background-color: #6f42c1;"><i class="bi bi-moon-stars-fill me-1"></i>Overnight (${p.total_nights}n)</span>`
                : `<span class="badge bg-info text-dark"><i class="bi bi-sun-fill me-1"></i>Day Visit</span>`;

            // Timings
            const arrStr = new Date(p.expected_arrival).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' });
            const depStr = new Date(p.expected_departure).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' });
            const checkInStr = p.actual_check_in ? `<br><small class="text-success"><i class="bi bi-box-arrow-in-right"></i> In: ${new Date(p.actual_check_in).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small>` : '';
            const checkOutStr = p.actual_check_out ? `<br><small class="text-secondary"><i class="bi bi-box-arrow-right"></i> Out: ${new Date(p.actual_check_out).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small>` : '';

            // Surcharge Info
            let chargeHtml = `<span class="text-muted small">₹0</span>`;
            if (p.total_charges > 0) {
                const settledBadge = p.is_charge_settled
                    ? `<span class="badge bg-success-subtle text-success small ms-1">Paid</span>`
                    : `<span class="badge bg-warning-subtle text-warning small ms-1">Pending</span>`;
                chargeHtml = `<strong class="text-dark">₹${p.total_charges.toLocaleString('en-IN')}</strong>${settledBadge}`;
            }

            // Action Buttons
            let actionBtns = ``;
            if (p.status === "Pending") {
                actionBtns += `<button class="btn btn-sm btn-outline-success me-1" onclick="window.visitorManager.openReviewModal(${p.id}, 'Approved')" title="Approve Request"><i class="bi bi-check-lg"></i></button>`;
                actionBtns += `<button class="btn btn-sm btn-outline-danger me-1" onclick="window.visitorManager.openReviewModal(${p.id}, 'Rejected')" title="Reject Request"><i class="bi bi-x-lg"></i></button>`;
            } else if (p.status === "Approved") {
                actionBtns += `<button class="btn btn-sm btn-success me-1" onclick="window.visitorManager.gatePunchById(${p.id}, 'check_in')" title="Gate Check In"><i class="bi bi-box-arrow-in-right me-1"></i>Check In</button>`;
            } else if (p.status === "Checked In") {
                actionBtns += `<button class="btn btn-sm btn-danger me-1" onclick="window.visitorManager.gatePunchById(${p.id}, 'check_out')" title="Gate Check Out"><i class="bi bi-box-arrow-right me-1"></i>Check Out</button>`;
            }

            actionBtns += `<button class="btn btn-sm btn-outline-primary me-1" onclick="window.visitorManager.showGatePassModal(${p.id})" title="View Digital Gate Pass"><i class="bi bi-upc-scan"></i></button>`;
            actionBtns += `<button class="btn btn-sm btn-outline-secondary" onclick="window.visitorManager.deletePass(${p.id})" title="Delete Record"><i class="bi bi-trash"></i></button>`;

            return `
                <tr>
                    <td class="align-middle">
                        <span class="badge bg-dark font-monospace text-light px-2 py-1 fs-6">${escapeHtml(p.pass_code)}</span>
                    </td>
                    <td class="align-middle">
                        <div class="fw-semibold text-dark">${escapeHtml(p.visitor_name)}</div>
                        <small class="text-muted"><i class="bi bi-telephone"></i> ${escapeHtml(p.visitor_phone)} • <span class="badge bg-light text-dark">${escapeHtml(p.relationship)}</span></small>
                    </td>
                    <td class="align-middle">
                        <div class="fw-medium">${escapeHtml(p.customer_name || 'Resident')}</div>
                        <small class="text-muted"><i class="bi bi-door-closed"></i> ${escapeHtml(p.customer_room || 'Room N/A')}</small>
                    </td>
                    <td class="align-middle">${typeBadge}</td>
                    <td class="align-middle small">
                        <div><i class="bi bi-clock"></i> ${arrStr} &rarr; ${depStr}</div>
                        ${checkInStr}
                        ${checkOutStr}
                    </td>
                    <td class="align-middle">${statusBadge}</td>
                    <td class="align-middle">${chargeHtml}</td>
                    <td class="align-middle text-end text-nowrap">${actionBtns}</td>
                </tr>
            `;
        }).join("");
    }

    async handleQuickPunch() {
        const inputEl = document.getElementById("quick-gate-code-input");
        const actionEl = document.getElementById("quick-gate-action");
        if (!inputEl || !inputEl.value.trim()) {
            showToast("Please enter a 6-digit pass code or scan code", "warning");
            return;
        }

        const passCode = inputEl.value.trim().toUpperCase();
        const action = actionEl ? actionEl.value : "check_in";

        try {
            const res = await apiRequest("/visitors/punch", {
                method: "POST",
                body: JSON.stringify({
                    pass_code: passCode,
                    action: action,
                    gate_notes: "Scanned at Security Gate Console"
                })
            });

            showToast(`Gate Punch Success! Visitor ${res.visitor_name} marked as ${res.status}`, "success");
            inputEl.value = "";
            this.loadStats();
            this.loadPasses();
        } catch (err) {
            showToast(err.message || "Gate punch failed. Please verify pass code.", "danger");
        }
    }

    async gatePunchById(visitorId, action) {
        try {
            const res = await apiRequest("/visitors/punch", {
                method: "POST",
                body: JSON.stringify({
                    visitor_id: visitorId,
                    action: action,
                    gate_notes: "Admin console action"
                })
            });

            showToast(`Gate ${action === 'check_in' ? 'Check-In' : 'Check-Out'} successful for ${res.visitor_name}`, "success");
            this.loadStats();
            this.loadPasses();
        } catch (err) {
            showToast(err.message || "Failed to punch gate entry", "danger");
        }
    }

    openWalkInModal() {
        const form = document.getElementById("addVisitorForm");
        if (form) form.reset();

        // Default timings: arrival now, departure in 4 hours
        const now = new Date();
        const later = new Date(now.getTime() + 4 * 60 * 60 * 1000);

        const toLocalISO = (d) => {
            const pad = (n) => String(n).padStart(2, '0');
            return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
        };

        const arrEl = document.getElementById("v-expected-arrival");
        const depEl = document.getElementById("v-expected-departure");
        if (arrEl) arrEl.value = toLocalISO(now);
        if (depEl) depEl.value = toLocalISO(later);

        const chargeContainer = document.getElementById("v-charge-container");
        if (chargeContainer) chargeContainer.style.display = "none";

        const modalEl = document.getElementById("addVisitorModal");
        if (modalEl) {
            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        }
    }

    async handleCreateVisitor() {
        const pgId = document.getElementById("v-pg-id")?.value;
        const custId = document.getElementById("v-customer-id")?.value;
        const name = document.getElementById("v-name")?.value.trim();
        const phone = document.getElementById("v-phone")?.value.trim();
        const rel = document.getElementById("v-relationship")?.value;
        const visitType = document.getElementById("v-visit-type")?.value;
        const idType = document.getElementById("v-id-type")?.value;
        const idNum = document.getElementById("v-id-num")?.value.trim();
        const arr = document.getElementById("v-expected-arrival")?.value;
        const dep = document.getElementById("v-expected-departure")?.value;
        const purpose = document.getElementById("v-purpose")?.value.trim();
        const rate = parseFloat(document.getElementById("v-charge-rate")?.value || 500);

        if (!custId || !name || !phone || !arr || !dep) {
            showToast("Please fill in all required fields", "warning");
            return;
        }

        try {
            const res = await apiRequest("/visitors", {
                method: "POST",
                body: JSON.stringify({
                    pg_id: pgId ? parseInt(pgId) : null,
                    customer_id: parseInt(custId),
                    visitor_name: name,
                    visitor_phone: phone,
                    relationship: rel,
                    visit_type: visitType,
                    id_proof_type: idType,
                    id_proof_number: idNum,
                    expected_arrival: new Date(arr).toISOString(),
                    expected_departure: new Date(dep).toISOString(),
                    purpose: purpose,
                    charge_per_night: visitType === "Overnight Stay" ? rate : 0.0
                })
            });

            showToast(`Visitor pass created! Code: ${res.pass_code}`, "success");
            const modalEl = document.getElementById("addVisitorModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadPasses();
        } catch (err) {
            showToast(err.message || "Failed to register visitor", "danger");
        }
    }

    openReviewModal(visitorId, suggestedStatus = "Approved") {
        const p = this.passes.find(x => x.id === visitorId);
        if (!p) return;

        document.getElementById("review-visitor-id").value = p.id;
        document.getElementById("review-visitor-name").textContent = p.visitor_name;
        document.getElementById("review-visitor-type").textContent = p.visit_type;
        document.getElementById("review-visitor-nights").textContent = `${p.total_nights} night(s)`;
        document.getElementById("review-visitor-charge").textContent = `₹${p.total_charges}`;
        document.getElementById("review-visitor-resident").textContent = `${p.customer_name} (${p.customer_room})`;
        document.getElementById("review-status-select").value = suggestedStatus;
        document.getElementById("review-settled-check").checked = p.is_charge_settled;
        document.getElementById("review-notes").value = p.admin_notes || "";

        const modalEl = document.getElementById("reviewVisitorModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleReviewSubmit() {
        const id = document.getElementById("review-visitor-id").value;
        const status = document.getElementById("review-status-select").value;
        const isSettled = document.getElementById("review-settled-check").checked;
        const notes = document.getElementById("review-notes").value.trim();

        try {
            await apiRequest(`/visitors/${id}`, {
                method: "PUT",
                body: JSON.stringify({
                    status: status,
                    is_charge_settled: isSettled,
                    admin_notes: notes
                })
            });

            showToast(`Visitor pass updated to ${status}`, "success");
            const modalEl = document.getElementById("reviewVisitorModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadPasses();
        } catch (err) {
            showToast(err.message || "Failed to update visitor pass", "danger");
        }
    }

    showGatePassModal(visitorId) {
        const p = this.passes.find(x => x.id === visitorId);
        if (!p) return;

        const content = document.getElementById("gate-pass-badge-content");
        if (!content) return;

        const arrStr = new Date(p.expected_arrival).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
        const depStr = new Date(p.expected_departure).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });

        content.innerHTML = `
            <div class="card border-2 border-primary shadow-sm" style="background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);">
                <div class="card-header bg-primary text-white d-flex justify-content-between align-items-center py-3">
                    <div>
                        <h5 class="mb-0 fw-bold"><i class="bi bi-shield-check me-2"></i>SECURITY GATE PASS</h5>
                        <small class="text-white-50">${escapeHtml(p.pg_name || 'PG Residency')}</small>
                    </div>
                    <span class="badge bg-white text-primary px-3 py-2 fs-6 fw-bold">${escapeHtml(p.visit_type)}</span>
                </div>
                <div class="card-body p-4 text-center">
                    <div class="mb-3">
                        <span class="text-muted small text-uppercase fw-bold letter-spacing-1">Pass Verification Code</span>
                        <div class="display-4 fw-bold font-monospace text-primary my-2 p-2 bg-white rounded border border-2 border-primary-subtle d-inline-block px-4">
                            ${escapeHtml(p.pass_code)}
                        </div>
                    </div>

                    <div class="row g-3 text-start bg-white p-3 rounded shadow-sm border mb-3">
                        <div class="col-6">
                            <span class="text-muted small d-block">Visitor Name</span>
                            <strong>${escapeHtml(p.visitor_name)}</strong>
                        </div>
                        <div class="col-6">
                            <span class="text-muted small d-block">Phone / Mobile</span>
                            <strong>${escapeHtml(p.visitor_phone)}</strong>
                        </div>
                        <div class="col-6">
                            <span class="text-muted small d-block">Hosting Resident</span>
                            <span>${escapeHtml(p.customer_name)} (${escapeHtml(p.customer_room)})</span>
                        </div>
                        <div class="col-6">
                            <span class="text-muted small d-block">Relationship</span>
                            <span class="badge bg-secondary-subtle text-secondary">${escapeHtml(p.relationship)}</span>
                        </div>
                        <div class="col-6">
                            <span class="text-muted small d-block">ID Proof</span>
                            <span>${escapeHtml(p.id_proof_type)}: ${escapeHtml(p.id_proof_number || 'Verified')}</span>
                        </div>
                        <div class="col-6">
                            <span class="text-muted small d-block">Pass Status</span>
                            <span class="badge bg-success">${escapeHtml(p.status)}</span>
                        </div>
                        <div class="col-12 border-top pt-2">
                            <span class="text-muted small d-block">Valid Slot</span>
                            <span>${arrStr} &rarr; ${depStr}</span>
                        </div>
                        ${p.total_charges > 0 ? `
                        <div class="col-12 border-top pt-2 bg-light rounded p-2">
                            <div class="d-flex justify-content-between">
                                <span>Overnight Accommodation Charge (${p.total_nights} Nights):</span>
                                <strong class="text-primary">₹${p.total_charges} ${p.is_charge_settled ? '(Paid)' : '(Unpaid)'}</strong>
                            </div>
                        </div>` : ''}
                    </div>

                    <div class="small text-muted fst-italic">
                        Please present this gate pass barcode/code to the security guard at the reception entrance upon entry and departure.
                    </div>
                </div>
            </div>
        `;

        const modalEl = document.getElementById("gatePassModal");
        if (modalEl) bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }

    async openGateRegisterModal() {
        try {
            const todayStr = new Date().toISOString().split('T')[0];
            let url = `/visitors/gate-register?date_str=${todayStr}`;
            if (this.currentFilter.pg_id) url += `&pg_id=${this.currentFilter.pg_id}`;

            const reg = await apiRequest(url);
            const container = document.getElementById("gate-register-content");
            if (!container) return;

            const rows = (reg.entries || []).map((e, idx) => `
                <tr>
                    <td class="text-center">${idx + 1}</td>
                    <td class="font-monospace fw-bold">${escapeHtml(e.pass_code)}</td>
                    <td><strong>${escapeHtml(e.visitor_name)}</strong><br><small class="text-muted">${escapeHtml(e.visitor_phone)}</small></td>
                    <td>${escapeHtml(e.customer_name)} (${escapeHtml(e.customer_room)})</td>
                    <td>${escapeHtml(e.visit_type)}</td>
                    <td>${e.actual_check_in ? new Date(e.actual_check_in).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '-'}</td>
                    <td>${e.actual_check_out ? new Date(e.actual_check_out).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '-'}</td>
                    <td><span class="badge bg-light text-dark border">${escapeHtml(e.status)}</span></td>
                    <td><div style="border-bottom: 1px dotted #999; height: 20px;"></div></td>
                </tr>
            `).join("");

            container.innerHTML = `
                <div class="p-3" id="printableGateRegister">
                    <div class="text-center mb-4 border-bottom pb-3">
                        <h4 class="fw-bold mb-1"><i class="bi bi-shield-shaded me-2"></i>DAILY SECURITY GATE ENTRY REGISTER</h4>
                        <p class="text-muted mb-0">Property: <strong>${escapeHtml(reg.pg_name)}</strong> • Date: <strong>${reg.date}</strong> • Total Recorded Entries: <strong>${reg.total_entries}</strong></p>
                    </div>

                    <table class="table table-bordered table-sm align-middle">
                        <thead class="table-light">
                            <tr>
                                <th style="width: 50px;" class="text-center">#</th>
                                <th>Pass Code</th>
                                <th>Visitor Name & Phone</th>
                                <th>Resident & Room</th>
                                <th>Visit Type</th>
                                <th>In Time</th>
                                <th>Out Time</th>
                                <th>Status</th>
                                <th style="width: 120px;">Guard Sig</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${rows || '<tr><td colspan="9" class="text-center py-4 text-muted">No gate entries logged for this date</td></tr>'}
                        </tbody>
                    </table>

                    <div class="d-flex justify-content-between mt-5 pt-4 text-muted small border-top">
                        <div>Duty Guard Name & ID: ______________________</div>
                        <div>Caretaker Signature: ______________________</div>
                        <div>System Stamp: ${new Date().toLocaleString()}</div>
                    </div>
                </div>
            `;

            const modalEl = document.getElementById("gateRegisterModal");
            if (modalEl) bootstrap.Modal.getOrCreateInstance(modalEl).show();
        } catch (err) {
            showToast("Failed to generate gate register: " + err.message, "danger");
        }
    }

    async deletePass(passId) {
        if (!confirm("Are you sure you want to delete this visitor pass record?")) return;
        try {
            await apiRequest(`/visitors/${passId}`, { method: "DELETE" });
            showToast("Visitor pass deleted successfully", "success");
            this.loadStats();
            this.loadPasses();
        } catch (err) {
            showToast(err.message || "Failed to delete pass", "danger");
        }
    }
}

// Global initialization
window.visitorManager = new VisitorManager();
document.addEventListener("DOMContentLoaded", () => {
    // If on dashboard, bind tab activation
    const tabEl = document.getElementById("nav-visitors-tab");
    if (tabEl) {
        tabEl.addEventListener("shown.bs.tab", () => {
            window.visitorManager.init();
        });
    }
});
