/**
 * inquiries.js - Prospective Tenant Inquiries, Bed Reservation & Token Advance CRM
 * Handles lead pipeline, site visit scheduling, token advance bed holds,
 * and 1-click conversion to active resident customer.
 */

class InquiriesManager {
    constructor() {
        this.inquiries = [];
        this.stats = null;
        this.properties = [];
        this.rooms = [];
        this.currentFilter = {
            pg_id: "",
            status: "All",
            lead_source: "All",
            preferred_sharing: "All",
            search: ""
        };
        this.activeInquiry = null;
        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadStats();
        this.loadInquiries();
    }

    initEventListeners() {
        // PG Filter
        const pgSelect = document.getElementById("inquiry-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.currentFilter.pg_id = e.target.value;
                this.loadStats();
                this.loadInquiries();
                if (e.target.value) {
                    this.loadRooms(e.target.value);
                }
            });
        }

        // Status Filter Pills
        const statusPills = document.querySelectorAll(".inquiry-status-pill");
        statusPills.forEach(pill => {
            pill.addEventListener("click", (e) => {
                statusPills.forEach(p => p.classList.remove("active", "btn-primary"));
                statusPills.forEach(p => p.classList.add("btn-outline-secondary"));
                pill.classList.remove("btn-outline-secondary");
                pill.classList.add("active", "btn-primary");
                this.currentFilter.status = pill.getAttribute("data-status") || "All";
                this.loadInquiries();
            });
        });

        // Source Filter
        const sourceSelect = document.getElementById("inquiry-source-filter");
        if (sourceSelect) {
            sourceSelect.addEventListener("change", (e) => {
                this.currentFilter.lead_source = e.target.value;
                this.loadInquiries();
            });
        }

        // Sharing Filter
        const sharingSelect = document.getElementById("inquiry-sharing-filter");
        if (sharingSelect) {
            sharingSelect.addEventListener("change", (e) => {
                this.currentFilter.preferred_sharing = e.target.value;
                this.loadInquiries();
            });
        }

        // Search Input
        const searchInput = document.getElementById("inquiry-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.currentFilter.search = e.target.value.trim();
                    this.loadInquiries();
                }, 300);
            });
        }

        // Create Inquiry Form Submission
        const createForm = document.getElementById("createInquiryForm");
        if (createForm) {
            createForm.addEventListener("submit", (e) => this.handleCreateInquiry(e));
        }

        // Reserve Bed Form Submission
        const reserveForm = document.getElementById("reserveBedForm");
        if (reserveForm) {
            reserveForm.addEventListener("submit", (e) => this.handleReserveBed(e));
        }

        // Convert Lead Form Submission
        const convertForm = document.getElementById("convertLeadForm");
        if (convertForm) {
            convertForm.addEventListener("submit", (e) => this.handleConvertLead(e));
        }

        // Edit Inquiry Form Submission
        const editForm = document.getElementById("editInquiryForm");
        if (editForm) {
            editForm.addEventListener("submit", (e) => this.handleEditInquiry(e));
        }

        // Release Reservation Form Submission
        const releaseForm = document.getElementById("releaseReservationForm");
        if (releaseForm) {
            releaseForm.addEventListener("submit", (e) => this.handleReleaseReservation(e));
        }

        // CSV Export Button
        const exportBtn = document.getElementById("exportInquiriesCsvBtn");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.exportCsv());
        }
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
            if (this.properties.length > 0) {
                this.loadRooms(this.properties[0].id);
            }
        } catch (err) {
            console.error("Failed to load properties for Inquiries CRM:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("inquiry-pg-filter");
        const modalSelect = document.getElementById("new-inquiry-pg-id");

        if (filterSelect) {
            filterSelect.innerHTML = `<option value="">All PG Properties</option>` +
                this.properties.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
        }

        if (modalSelect) {
            modalSelect.innerHTML = `<option value="">Select Property...</option>` +
                this.properties.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
            if (this.properties.length > 0) {
                modalSelect.value = this.properties[0].id;
            }
        }
    }

    async loadRooms(pgId) {
        if (!pgId) return;
        try {
            const data = await apiFetch(`/rooms?pg_id=${pgId}`);
            this.rooms = Array.isArray(data) ? data : (data.items || []);
            this.populateRoomDropdowns();
        } catch (err) {
            console.error("Failed to load rooms for Inquiries CRM:", err);
        }
    }

    populateRoomDropdowns() {
        const reserveRoomSelect = document.getElementById("reserve-room-number");
        const convertRoomSelect = document.getElementById("convert-room-number");

        const options = this.rooms.length > 0
            ? this.rooms.map(r => `<option value="${r.room_number}">Room ${r.room_number} (${r.sharing_type}-Sharing, Base ₹${r.base_rent.toLocaleString('en-IN')})</option>`).join("")
            : `<option value="101">Room 101 (Default)</option><option value="102">Room 102</option><option value="201">Room 201</option><option value="202">Room 202</option>`;

        if (reserveRoomSelect) {
            reserveRoomSelect.innerHTML = `<option value="">Select Room...</option>` + options;
        }
        if (convertRoomSelect) {
            convertRoomSelect.innerHTML = `<option value="">Select Room...</option>` + options;
        }
    }

    async loadStats() {
        try {
            let url = "/inquiries/stats";
            if (this.currentFilter.pg_id) {
                url += `?pg_id=${this.currentFilter.pg_id}`;
            }
            this.stats = await apiFetch(url);
            this.renderStats();
        } catch (err) {
            console.error("Failed to load Inquiries stats:", err);
        }
    }

    renderStats() {
        if (!this.stats) return;

        const elActive = document.getElementById("inquiry-stat-active");
        const elVisits = document.getElementById("inquiry-stat-visits");
        const elReserved = document.getElementById("inquiry-stat-reserved");
        const elConverted = document.getElementById("inquiry-stat-converted");
        const elTokenHeld = document.getElementById("inquiry-stat-token-held");
        const navBadge = document.getElementById("inquiriesActiveNavBadge");

        if (elActive) elActive.textContent = this.stats.total_active_leads || 0;
        if (elVisits) elVisits.textContent = this.stats.site_visits_scheduled || 0;
        if (elReserved) elReserved.textContent = this.stats.reserved_beds_count || 0;
        if (elConverted) elConverted.textContent = this.stats.converted_this_month || 0;
        if (elTokenHeld) elTokenHeld.textContent = `₹${(this.stats.total_token_advance_held || 0).toLocaleString('en-IN')}`;

        if (navBadge) {
            const activeCount = (this.stats.total_active_leads || 0);
            navBadge.textContent = activeCount;
            navBadge.style.display = activeCount > 0 ? "inline-block" : "none";
        }
    }

    async loadInquiries() {
        const tbody = document.getElementById("inquiriesTableBody");
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading prospect leads & reservations...</td></tr>`;
        }

        try {
            const params = new URLSearchParams();
            if (this.currentFilter.pg_id) params.append("pg_id", this.currentFilter.pg_id);
            if (this.currentFilter.status && this.currentFilter.status !== "All") params.append("status", this.currentFilter.status);
            if (this.currentFilter.lead_source && this.currentFilter.lead_source !== "All") params.append("lead_source", this.currentFilter.lead_source);
            if (this.currentFilter.preferred_sharing && this.currentFilter.preferred_sharing !== "All") params.append("preferred_sharing", this.currentFilter.preferred_sharing);
            if (this.currentFilter.search) params.append("search", this.currentFilter.search);

            const queryString = params.toString() ? `?${params.toString()}` : "";
            const data = await apiFetch(`/inquiries${queryString}`);
            this.inquiries = Array.isArray(data) ? data : [];
            this.renderTable();
        } catch (err) {
            console.error("Failed to load inquiries list:", err);
            if (tbody) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-1"></i> Failed to load inquiries: ${escapeHtml(err.message)}</td></tr>`;
            }
        }
    }

    renderTable() {
        const tbody = document.getElementById("inquiriesTableBody");
        if (!tbody) return;

        if (this.inquiries.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <i class="bi bi-person-lines-fill display-6 d-block mb-2 text-secondary opacity-50"></i>
                        No prospective inquiries found matching current filters.
                        <div class="mt-2">
                            <button class="btn btn-sm btn-primary" onclick="window.inquiriesManager.openCreateInquiryModal()">
                                <i class="bi bi-plus-lg me-1"></i> Log Walk-in / Phone Lead
                            </button>
                        </div>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.inquiries.map(inq => {
            const statusBadge = this.getStatusBadge(inq.status);
            const sourceBadge = this.getSourceBadge(inq.lead_source);

            // Bed Reservation & Token Badge
            let reservationCol = `<span class="text-muted small"><i class="bi bi-dash"></i> None</span>`;
            if (inq.status === "Bed Reserved (Token Paid)" || inq.reserved_room_number) {
                const isHeld = inq.token_status === "Held";
                const isApplied = inq.token_status === "Applied to Rent/Deposit";
                const tokenClass = isHeld ? "bg-warning text-dark border-warning" : (isApplied ? "bg-success text-white" : "bg-secondary text-white");
                const tokenText = inq.token_amount_paid > 0 ? `₹${inq.token_amount_paid.toLocaleString('en-IN')}` : "₹0";

                reservationCol = `
                    <div>
                        <span class="badge bg-dark text-warning border border-warning font-monospace">
                            <i class="bi bi-door-closed me-1"></i>Rm ${escapeHtml(inq.reserved_room_number || "N/A")} • ${escapeHtml(inq.reserved_bed_number || "Bed")}
                        </span>
                        <div class="mt-1">
                            <span class="badge ${tokenClass}">
                                <i class="bi bi-currency-rupee"></i>${tokenText} (${escapeHtml(inq.token_status)})
                            </span>
                        </div>
                    </div>
                `;
            }

            // Expected move in / date
            const moveInStr = inq.expected_move_in_date
                ? new Date(inq.expected_move_in_date).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
                : "Flexible";

            return `
                <tr>
                    <td>
                        <span class="badge bg-light text-dark border font-monospace px-2 py-1">${escapeHtml(inq.inquiry_number)}</span>
                        <div class="small text-muted mt-1"><i class="bi bi-clock me-1"></i>${this.formatDateTime(inq.created_at)}</div>
                    </td>
                    <td>
                        <div class="fw-bold text-dark">${escapeHtml(inq.prospect_name)}</div>
                        <div class="small text-muted"><i class="bi bi-telephone me-1"></i>${escapeHtml(inq.phone)}</div>
                        ${inq.email ? `<div class="small text-muted"><i class="bi bi-envelope me-1"></i>${escapeHtml(inq.email)}</div>` : ''}
                    </td>
                    <td>
                        <div class="small fw-semibold text-primary">${escapeHtml(inq.preferred_sharing)}</div>
                        <div class="small text-muted">Budget: ₹${(inq.budget_max || 0).toLocaleString('en-IN')}/mo</div>
                        <div class="small text-muted"><i class="bi bi-calendar-event me-1"></i>Move-in: ${moveInStr}</div>
                    </td>
                    <td>
                        ${sourceBadge}
                        <div class="small text-muted mt-1">${escapeHtml(inq.pg_name || "PG Property")}</div>
                    </td>
                    <td>
                        ${statusBadge}
                        ${inq.visit_scheduled_at ? `
                            <div class="small text-info mt-1">
                                <i class="bi bi-calendar2-check me-1"></i>Visit: ${this.formatDateTime(inq.visit_scheduled_at)}
                            </div>
                        ` : ''}
                    </td>
                    <td>
                        ${reservationCol}
                    </td>
                    <td class="text-end text-nowrap">
                        <div class="dropdown d-inline-block">
                            <button class="btn btn-sm btn-outline-secondary dropdown-toggle" type="button" data-bs-toggle="dropdown" aria-expanded="false">
                                <i class="bi bi-gear me-1"></i> Actions
                            </button>
                            <ul class="dropdown-menu dropdown-menu-end shadow-sm">
                                <li>
                                    <a class="dropdown-item" href="javascript:void(0)" onclick="window.inquiriesManager.openEditInquiryModal(${inq.id})">
                                        <i class="bi bi-pencil-square text-primary me-2"></i> Update Lead / Schedule Visit
                                    </a>
                                </li>
                                ${inq.status !== "Converted to Resident" ? `
                                    <li>
                                        <a class="dropdown-item" href="javascript:void(0)" onclick="window.inquiriesManager.openReserveBedModal(${inq.id})">
                                            <i class="bi bi-bookmark-check text-warning me-2"></i> Reserve Bed & Accept Token
                                        </a>
                                    </li>
                                    <li>
                                        <a class="dropdown-item text-success fw-semibold" href="javascript:void(0)" onclick="window.inquiriesManager.openConvertLeadModal(${inq.id})">
                                            <i class="bi bi-person-check-fill text-success me-2"></i> 1-Click Convert to Resident
                                        </a>
                                    </li>
                                ` : ''}
                                ${inq.token_status === "Held" ? `
                                    <li>
                                        <a class="dropdown-item text-danger" href="javascript:void(0)" onclick="window.inquiriesManager.openReleaseReservationModal(${inq.id})">
                                            <i class="bi bi-x-circle text-danger me-2"></i> Release Bed (Refund / Forfeit)
                                        </a>
                                    </li>
                                ` : ''}
                                <li><hr class="dropdown-divider"></li>
                                <li>
                                    <a class="dropdown-item text-danger" href="javascript:void(0)" onclick="window.inquiriesManager.deleteInquiry(${inq.id})">
                                        <i class="bi bi-trash text-danger me-2"></i> Delete Lead
                                    </a>
                                </li>
                            </ul>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    getStatusBadge(status) {
        switch (status) {
            case "New Inquiry":
                return `<span class="badge bg-info text-dark"><i class="bi bi-star me-1"></i>New Inquiry</span>`;
            case "Site Visit Scheduled":
                return `<span class="badge bg-primary text-white"><i class="bi bi-calendar2-event me-1"></i>Visit Scheduled</span>`;
            case "Visited / Interested":
                return `<span class="badge bg-teal text-white" style="background-color: #20c997;"><i class="bi bi-eye me-1"></i>Visited / Warm</span>`;
            case "Bed Reserved (Token Paid)":
                return `<span class="badge bg-warning text-dark border border-warning"><i class="bi bi-lock-fill me-1"></i>Bed Held (Token Paid)</span>`;
            case "Converted to Resident":
                return `<span class="badge bg-success text-white"><i class="bi bi-check-circle-fill me-1"></i>Converted Resident</span>`;
            case "Lost / Dropped":
                return `<span class="badge bg-secondary text-white"><i class="bi bi-x-circle me-1"></i>Lost / Dropped</span>`;
            default:
                return `<span class="badge bg-light text-dark">${escapeHtml(status)}</span>`;
        }
    }

    getSourceBadge(source) {
        switch (source) {
            case "Google Maps":
                return `<span class="badge bg-light text-primary border"><i class="bi bi-geo-alt me-1"></i>Google Maps</span>`;
            case "Walk-in":
                return `<span class="badge bg-light text-success border"><i class="bi bi-person-walking me-1"></i>Walk-in</span>`;
            case "Website / QR Walk-in":
                return `<span class="badge bg-light text-info border"><i class="bi bi-qr-code me-1"></i>Website / QR</span>`;
            case "Referral":
                return `<span class="badge bg-light text-warning border"><i class="bi bi-people me-1"></i>Referral</span>`;
            case "JustDial / Web":
                return `<span class="badge bg-light text-danger border"><i class="bi bi-globe me-1"></i>JustDial / Web</span>`;
            case "Phone Call":
                return `<span class="badge bg-light text-secondary border"><i class="bi bi-telephone me-1"></i>Phone Call</span>`;
            default:
                return `<span class="badge bg-light text-muted border">${escapeHtml(source || 'Walk-in')}</span>`;
        }
    }

    formatDateTime(dtStr) {
        if (!dtStr) return "";
        try {
            const d = new Date(dtStr);
            return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' }) + ' ' +
                   d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
        } catch {
            return dtStr;
        }
    }

    openCreateInquiryModal() {
        const form = document.getElementById("createInquiryForm");
        if (form) form.reset();

        const moveInInput = document.getElementById("new-inquiry-movein");
        if (moveInInput) {
            const nextWeek = new Date();
            nextWeek.setDate(nextWeek.getDate() + 7);
            moveInInput.value = nextWeek.toISOString().split("T")[0];
        }

        const modalEl = document.getElementById("createInquiryModal");
        if (modalEl) {
            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        }
    }

    async handleCreateInquiry(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("saveInquiryBtn");
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Saving Lead...`;
        }

        try {
            const payload = {
                pg_id: parseInt(document.getElementById("new-inquiry-pg-id").value),
                prospect_name: document.getElementById("new-inquiry-name").value.trim(),
                phone: document.getElementById("new-inquiry-phone").value.trim(),
                email: document.getElementById("new-inquiry-email").value.trim() || null,
                gender: document.getElementById("new-inquiry-gender").value,
                lead_source: document.getElementById("new-inquiry-source").value,
                preferred_sharing: document.getElementById("new-inquiry-sharing").value,
                budget_max: parseFloat(document.getElementById("new-inquiry-budget").value) || 0.0,
                expected_move_in_date: document.getElementById("new-inquiry-movein").value || null,
                status: document.getElementById("new-inquiry-status").value || "New Inquiry",
                notes: document.getElementById("new-inquiry-notes").value.trim() || null,
            };

            const created = await apiFetch("/inquiries", {
                method: "POST",
                body: payload
            });

            showToast(`Lead ${created.inquiry_number} for ${created.prospect_name} registered successfully!`, "success");

            const modalEl = document.getElementById("createInquiryModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadInquiries();
        } catch (err) {
            console.error("Failed to create inquiry:", err);
            showToast(`Error saving lead: ${err.message}`, "danger");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = `<i class="bi bi-check-lg me-1"></i>Save Lead`;
            }
        }
    }

    openReserveBedModal(inquiryId) {
        const inq = this.inquiries.find(i => i.id === inquiryId);
        if (!inq) return;

        this.activeInquiry = inq;
        this.loadRooms(inq.pg_id);

        document.getElementById("reserve-inquiry-id").value = inq.id;
        document.getElementById("reserve-prospect-name").textContent = inq.prospect_name;
        document.getElementById("reserve-inquiry-number").textContent = inq.inquiry_number;
        document.getElementById("reserve-token-amount").value = inq.token_amount_paid > 0 ? inq.token_amount_paid : 2000;
        document.getElementById("reserve-room-number").value = inq.reserved_room_number || "";
        document.getElementById("reserve-bed-number").value = inq.reserved_bed_number || "Bed A";

        const validUntilInput = document.getElementById("reserve-valid-until");
        if (validUntilInput) {
            const validDate = new Date();
            validDate.setDate(validDate.getDate() + 3);
            validUntilInput.value = validDate.toISOString().slice(0, 16);
        }

        const modalEl = document.getElementById("reserveBedModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleReserveBed(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("confirmReserveBtn");
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Reserving Bed...`;
        }

        try {
            const inqId = parseInt(document.getElementById("reserve-inquiry-id").value);
            const payload = {
                room_number: document.getElementById("reserve-room-number").value.trim(),
                bed_number: document.getElementById("reserve-bed-number").value.trim() || "Bed A",
                token_amount_paid: parseFloat(document.getElementById("reserve-token-amount").value),
                token_payment_mode: document.getElementById("reserve-payment-mode").value,
                token_payment_ref: document.getElementById("reserve-payment-ref").value.trim() || null,
                reservation_valid_until: document.getElementById("reserve-valid-until").value ? new Date(document.getElementById("reserve-valid-until").value).toISOString() : null,
                notes: document.getElementById("reserve-notes").value.trim() || null,
            };

            const updated = await apiFetch(`/inquiries/${inqId}/reserve-bed`, {
                method: "POST",
                body: payload
            });

            showToast(`Bed ${updated.reserved_room_number} (${updated.reserved_bed_number}) held with ₹${updated.token_amount_paid.toLocaleString('en-IN')} Token Advance!`, "success");

            const modalEl = document.getElementById("reserveBedModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadInquiries();
        } catch (err) {
            console.error("Failed to reserve bed:", err);
            showToast(`Error reserving bed: ${err.message}`, "danger");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = `<i class="bi bi-lock-fill me-1"></i>Confirm Bed Hold & Accept Token`;
            }
        }
    }

    openConvertLeadModal(inquiryId) {
        const inq = this.inquiries.find(i => i.id === inquiryId);
        if (!inq) return;

        this.activeInquiry = inq;
        this.loadRooms(inq.pg_id);

        document.getElementById("convert-inquiry-id").value = inq.id;
        document.getElementById("convert-prospect-name").textContent = inq.prospect_name;
        document.getElementById("convert-prospect-phone").textContent = inq.phone;
        document.getElementById("convert-inquiry-number").textContent = inq.inquiry_number;

        // Auto-fill form values
        document.getElementById("convert-join-date").value = inq.expected_move_in_date || new Date().toISOString().split("T")[0];
        document.getElementById("convert-rent").value = inq.budget_max > 0 ? inq.budget_max : 8500;
        document.getElementById("convert-deposit").value = (inq.budget_max > 0 ? inq.budget_max * 2 : 17000);
        document.getElementById("convert-room-number").value = inq.reserved_room_number || "";
        document.getElementById("convert-bed-number").value = inq.reserved_bed_number || "Bed A";

        // Token credit preview
        const tokenBadge = document.getElementById("convert-token-credit-info");
        if (tokenBadge) {
            if (inq.token_amount_paid > 0 && inq.token_status === "Held") {
                tokenBadge.innerHTML = `
                    <div class="alert alert-success d-flex align-items-center py-2 px-3 mb-3">
                        <i class="bi bi-check-circle-fill fs-5 me-2 text-success"></i>
                        <div>
                            <strong>₹${inq.token_amount_paid.toLocaleString('en-IN')} Token Advance Paid</strong> (${inq.token_payment_mode || 'UPI'}) will be automatically credited to the resident's security deposit ledger!
                        </div>
                    </div>
                `;
            } else {
                tokenBadge.innerHTML = `
                    <div class="alert alert-info py-2 px-3 mb-3 small">
                        <i class="bi bi-info-circle me-1"></i> No active token advance recorded. Full deposit will be payable on move-in.
                    </div>
                `;
            }
        }

        const modalEl = document.getElementById("convertLeadModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleConvertLead(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("confirmConvertBtn");
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Converting to Resident...`;
        }

        try {
            const inqId = parseInt(document.getElementById("convert-inquiry-id").value);
            const payload = {
                joining_date: document.getElementById("convert-join-date").value,
                monthly_rent: parseFloat(document.getElementById("convert-rent").value),
                security_deposit: parseFloat(document.getElementById("convert-deposit").value),
                room_number: document.getElementById("convert-room-number").value.trim(),
                bed_number: document.getElementById("convert-bed-number").value.trim(),
                apply_token_to: document.getElementById("convert-apply-token").value,
                emergency_contact_name: document.getElementById("convert-guardian-name").value.trim() || null,
                emergency_contact_phone: document.getElementById("convert-guardian-phone").value.trim() || null,
                id_proof_type: document.getElementById("convert-id-type").value,
                id_proof_number: document.getElementById("convert-id-number").value.trim() || null,
                notes: document.getElementById("convert-notes").value.trim() || null,
            };

            const converted = await apiFetch(`/inquiries/${inqId}/convert`, {
                method: "POST",
                body: payload
            });

            showToast(`Success! ${converted.prospect_name} successfully converted to an active resident customer!`, "success");

            const modalEl = document.getElementById("convertLeadModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadInquiries();

            // Notify other managers if present
            if (typeof window.customersManager !== "undefined") {
                window.customersManager.loadCustomers?.();
            }
        } catch (err) {
            console.error("Failed to convert lead:", err);
            showToast(`Error converting lead: ${err.message}`, "danger");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = `<i class="bi bi-person-check-fill me-1"></i>Confirm 1-Click Conversion`;
            }
        }
    }

    openEditInquiryModal(inquiryId) {
        const inq = this.inquiries.find(i => i.id === inquiryId);
        if (!inq) return;

        this.activeInquiry = inq;
        document.getElementById("edit-inquiry-id").value = inq.id;
        document.getElementById("edit-inquiry-ref").textContent = inq.inquiry_number;
        document.getElementById("edit-prospect-name").value = inq.prospect_name;
        document.getElementById("edit-phone").value = inq.phone;
        document.getElementById("edit-email").value = inq.email || "";
        document.getElementById("edit-status").value = inq.status;
        document.getElementById("edit-sharing").value = inq.preferred_sharing;
        document.getElementById("edit-budget").value = inq.budget_max;
        document.getElementById("edit-assigned-staff").value = inq.assigned_staff || "";

        const visitInput = document.getElementById("edit-visit-time");
        if (visitInput) {
            visitInput.value = inq.visit_scheduled_at ? inq.visit_scheduled_at.slice(0, 16) : "";
        }

        document.getElementById("edit-visit-notes").value = inq.visit_notes || "";
        document.getElementById("edit-notes").value = inq.notes || "";
        document.getElementById("edit-lost-reason").value = inq.lost_reason || "";

        const modalEl = document.getElementById("editInquiryModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleEditInquiry(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("saveEditInquiryBtn");
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Updating...`;
        }

        try {
            const inqId = parseInt(document.getElementById("edit-inquiry-id").value);
            const visitVal = document.getElementById("edit-visit-time").value;

            const payload = {
                prospect_name: document.getElementById("edit-prospect-name").value.trim(),
                phone: document.getElementById("edit-phone").value.trim(),
                email: document.getElementById("edit-email").value.trim() || null,
                status: document.getElementById("edit-status").value,
                preferred_sharing: document.getElementById("edit-sharing").value,
                budget_max: parseFloat(document.getElementById("edit-budget").value) || 0.0,
                assigned_staff: document.getElementById("edit-assigned-staff").value.trim() || null,
                visit_scheduled_at: visitVal ? new Date(visitVal).toISOString() : null,
                visit_notes: document.getElementById("edit-visit-notes").value.trim() || null,
                notes: document.getElementById("edit-notes").value.trim() || null,
                lost_reason: document.getElementById("edit-lost-reason").value.trim() || null,
            };

            await apiFetch(`/inquiries/${inqId}`, {
                method: "PUT",
                body: payload
            });

            showToast("Inquiry updated successfully!", "success");

            const modalEl = document.getElementById("editInquiryModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadInquiries();
        } catch (err) {
            console.error("Failed to update inquiry:", err);
            showToast(`Error updating inquiry: ${err.message}`, "danger");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = `<i class="bi bi-check-lg me-1"></i>Save Changes`;
            }
        }
    }

    openReleaseReservationModal(inquiryId) {
        const inq = this.inquiries.find(i => i.id === inquiryId);
        if (!inq) return;

        this.activeInquiry = inq;
        document.getElementById("release-inquiry-id").value = inq.id;
        document.getElementById("release-prospect-name").textContent = inq.prospect_name;
        document.getElementById("release-token-amount").textContent = `₹${(inq.token_amount_paid || 0).toLocaleString('en-IN')}`;
        document.getElementById("release-bed-info").textContent = `Room ${inq.reserved_room_number || 'N/A'} (${inq.reserved_bed_number || 'Bed'})`;

        const modalEl = document.getElementById("releaseReservationModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleReleaseReservation(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("confirmReleaseBtn");
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Processing...`;
        }

        try {
            const inqId = parseInt(document.getElementById("release-inquiry-id").value);
            const payload = {
                action: document.getElementById("release-action").value,
                reason: document.getElementById("release-reason").value.trim() || null,
            };

            const updated = await apiFetch(`/inquiries/${inqId}/release-reservation`, {
                method: "POST",
                body: payload
            });

            showToast(`Bed hold released. Token marked as '${updated.token_status}'.`, "info");

            const modalEl = document.getElementById("releaseReservationModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadInquiries();
        } catch (err) {
            console.error("Failed to release reservation:", err);
            showToast(`Error releasing reservation: ${err.message}`, "danger");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = `<i class="bi bi-check2-circle me-1"></i>Confirm Release`;
            }
        }
    }

    async deleteInquiry(inquiryId) {
        const inq = this.inquiries.find(i => i.id === inquiryId);
        const name = inq ? inq.prospect_name : "lead";
        if (!confirm(`Are you sure you want to permanently delete lead record for '${name}'?`)) {
            return;
        }

        try {
            await apiFetch(`/inquiries/${inquiryId}`, { method: "DELETE" });
            showToast(`Inquiry for ${name} deleted successfully!`, "info");
            this.loadStats();
            this.loadInquiries();
        } catch (err) {
            console.error("Failed to delete inquiry:", err);
            showToast(`Error deleting inquiry: ${err.message}`, "danger");
        }
    }

    exportCsv() {
        let url = `${CONFIG.API_BASE_URL}/inquiries/export`;
        const params = new URLSearchParams();
        if (this.currentFilter.pg_id) params.append("pg_id", this.currentFilter.pg_id);
        if (this.currentFilter.status && this.currentFilter.status !== "All") params.append("status", this.currentFilter.status);
        if (params.toString()) url += `?${params.toString()}`;

        const token = localStorage.getItem(CONFIG.TOKEN_KEY);
        fetch(url, {
            headers: token ? { "Authorization": `Bearer ${token}` } : {}
        })
        .then(res => {
            if (!res.ok) throw new Error("CSV Export failed");
            return res.blob();
        })
        .then(blob => {
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = `leads_inquiries_${new Date().toISOString().split("T")[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            showToast("Leads & Bed Reservation register exported successfully!", "success");
        })
        .catch(err => {
            console.error("CSV download error:", err);
            showToast(`Export error: ${err.message}`, "danger");
        });
    }
}

// Global initialization
window.inquiriesManager = new InquiriesManager();
document.addEventListener("DOMContentLoaded", () => {
    // Loaded when inquiries tab is activated or directly
    const tabBtn = document.getElementById("nav-inquiries-tab");
    if (tabBtn) {
        tabBtn.addEventListener("shown.bs.tab", () => {
            window.inquiriesManager.init();
        });
    }
});
