/**
 * parcels.js - Resident Parcel & Courier Delivery Desk
 * Security Gate Inward Logging, Storage Rack Allocation, Resident Pickup OTP Verification & Handover Audit Log
 * Vanilla JS (ES6+) controller for PG Management System
 */

class ParcelManager {
    constructor() {
        this.parcels = [];
        this.stats = null;
        this.properties = [];
        this.customersByPg = {};
        this.currentHandoverParcelId = null;
        this.currentEditParcelId = null;

        this.filter = {
            pg_id: "",
            status: "All",
            carrier: "All",
            search: ""
        };

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadStats();
        this.loadParcels();
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for parcels desk:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("parcel-pg-filter");
        const inwardPgSelect = document.getElementById("inward-parcel-pg");
        const editPgSelect = document.getElementById("edit-parcel-pg");

        const optionsHtml = this.properties.map(p =>
            `<option value="${p.id}">${this.escapeHtml(p.name)}</option>`
        ).join("");

        if (filterSelect) {
            filterSelect.innerHTML = `<option value="">All PG Properties</option>` + optionsHtml;
            filterSelect.value = this.filter.pg_id || "";
        }
        if (inwardPgSelect) {
            inwardPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (editPgSelect) {
            editPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
    }

    async loadResidentsForPg(pgId, targetSelectId, selectedCustomerId = null) {
        const targetSelect = document.getElementById(targetSelectId);
        if (!targetSelect) return;

        if (!pgId) {
            targetSelect.innerHTML = `<option value="">Select a property first...</option>`;
            targetSelect.disabled = true;
            return;
        }

        targetSelect.disabled = true;
        targetSelect.innerHTML = `<option value="">Loading active residents...</option>`;

        try {
            let customers = this.customersByPg[pgId];
            if (!customers) {
                const data = await apiFetch(`/customers?pg_id=${pgId}&status=Active`);
                customers = Array.isArray(data) ? data : (data.items || []);
                this.customersByPg[pgId] = customers;
            }

            if (customers.length === 0) {
                targetSelect.innerHTML = `<option value="">No active residents found in this PG</option>`;
                targetSelect.disabled = true;
                return;
            }

            targetSelect.innerHTML = `<option value="">Select Resident...</option>` + customers.map(c => {
                const roomInfo = c.room_no ? `Room ${c.room_no}` : (c.room_id ? `Room #${c.room_id}` : "Unallocated");
                return `<option value="${c.id}" ${selectedCustomerId && c.id == selectedCustomerId ? "selected" : ""}>
                    ${this.escapeHtml(c.name)} (${roomInfo}${c.phone ? ' • ' + c.phone : ''})
                </option>`;
            }).join("");

            targetSelect.disabled = false;
        } catch (err) {
            console.error("Failed to load residents for PG:", err);
            targetSelect.innerHTML = `<option value="">Error loading residents</option>`;
            targetSelect.disabled = true;
        }
    }

    async loadStats() {
        try {
            const query = this.filter.pg_id ? `?pg_id=${this.filter.pg_id}` : "";
            const stats = await apiFetch(`/parcels/stats${query}`);
            this.stats = stats;
            this.renderStats(stats);
        } catch (err) {
            console.error("Failed to load parcel statistics:", err);
        }
    }

    renderStats(stats) {
        const inwardTodayEl = document.getElementById("stat-parcels-inward-today");
        const awaitingEl = document.getElementById("stat-parcels-awaiting");
        const collectedTodayEl = document.getElementById("stat-parcels-collected-today");
        const overdueEl = document.getElementById("stat-parcels-overdue");
        const totalEl = document.getElementById("stat-parcels-total");
        const navBadge = document.getElementById("parcelsAwaitingNavBadge");

        if (inwardTodayEl) inwardTodayEl.textContent = stats.inward_today ?? stats.total_inward_today ?? 0;
        if (awaitingEl) awaitingEl.textContent = stats.awaiting_pickup || 0;
        if (collectedTodayEl) collectedTodayEl.textContent = stats.collected_today || 0;
        if (overdueEl) overdueEl.textContent = stats.overdue_packages || 0;
        if (totalEl) totalEl.textContent = stats.total_all_time || 0;

        if (navBadge) {
            const count = stats.awaiting_pickup || 0;
            if (count > 0) {
                navBadge.textContent = count;
                navBadge.classList.remove("d-none");
            } else {
                navBadge.classList.add("d-none");
            }
        }
    }

    async loadParcels() {
        const tbody = document.getElementById("parcelsTableBody");
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
                        Loading parcel registers and storage rack inventory...
                    </td>
                </tr>
            `;
        }

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.carrier && this.filter.carrier !== "All") params.append("carrier", this.filter.carrier);
            if (this.filter.search) params.append("search", this.filter.search);

            const queryString = params.toString() ? `?${params.toString()}` : "";
            const data = await apiFetch(`/parcels${queryString}`);
            this.parcels = Array.isArray(data) ? data : [];
            this.renderParcelsTable();
        } catch (err) {
            console.error("Failed to load parcels:", err);
            if (tbody) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center py-4 text-danger">
                            <i class="bi bi-exclamation-triangle-fill me-2"></i>
                            Failed to load parcels: ${this.escapeHtml(err.message || "Unknown error")}
                        </td>
                    </tr>
                `;
            }
        }
    }

    renderParcelsTable() {
        const tbody = document.getElementById("parcelsTableBody");
        if (!tbody) return;

        if (!this.parcels || this.parcels.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5">
                        <div class="text-muted">
                            <i class="bi bi-box2 display-6 d-block mb-3 text-secondary opacity-50"></i>
                            <h6 class="fw-semibold text-secondary">No courier or parcel deliveries found</h6>
                            <p class="small text-muted mb-3">No incoming packages match your current filter criteria.</p>
                            <button type="button" class="btn btn-primary btn-sm rounded-pill px-3 shadow-sm" onclick="parcelManager.openInwardModal()">
                                <i class="bi bi-plus-circle me-1"></i> Log Inward Parcel
                            </button>
                        </div>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.parcels.map(p => this.renderParcelRow(p)).join("");
    }

    renderParcelRow(p) {
        const carrierMeta = this.getCarrierBadge(p.carrier);
        const statusBadge = this.getStatusBadge(p.status);
        const receivedDate = p.received_at ? new Date(p.received_at).toLocaleString([], {
            month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
        }) : "N/A";

        // Secret OTP UI (masked by default with quick reveal button)
        const otpDisplay = p.status === 'Collected' 
            ? `<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-check-circle me-1"></i>Verified</span>`
            : `<div class="d-flex align-items-center gap-1 font-monospace">
                 <span class="badge bg-dark text-warning border px-2 py-1 shadow-sm letter-spacing-1" id="otp-text-${p.id}">••••</span>
                 <button type="button" class="btn btn-sm btn-link p-0 text-muted" title="Reveal / Hide OTP" onclick="parcelManager.toggleOtp(${p.id}, '${p.pickup_otp}')">
                     <i class="bi bi-eye" id="otp-icon-${p.id}"></i>
                 </button>
                 <button type="button" class="btn btn-sm btn-link p-0 text-primary ms-1" title="Copy OTP" onclick="parcelManager.copyText('${p.pickup_otp}', 'Pickup OTP')">
                     <i class="bi bi-clipboard"></i>
                 </button>
               </div>`;

        // Action buttons based on status
        let actionButtons = "";
        if (p.status === 'Awaiting Pickup') {
            actionButtons = `
                <button type="button" class="btn btn-success btn-sm px-2 py-1 fw-semibold shadow-sm d-flex align-items-center gap-1"
                        onclick="parcelManager.openHandoverModal(${p.id}, '${this.escapeHtml(p.customer_name)}', '${this.escapeHtml(p.tracking_number || '')}', '${this.escapeHtml(p.room_no || '')}', '${p.pickup_otp}')">
                    <i class="bi bi-shield-check"></i> Verify & Handover
                </button>
                <button type="button" class="btn btn-outline-info btn-sm px-2 py-1" title="Send SMS/WhatsApp Notification with OTP"
                        onclick="parcelManager.notifyResident(${p.id})">
                    <i class="bi bi-bell-fill"></i>
                </button>
                <div class="dropdown d-inline-block">
                    <button class="btn btn-light btn-sm px-2 py-1 border" type="button" data-bs-toggle="dropdown">
                        <i class="bi bi-three-dots-vertical"></i>
                    </button>
                    <ul class="dropdown-menu dropdown-menu-end shadow-sm">
                        <li><a class="dropdown-item small" href="javascript:void(0)" onclick="parcelManager.openEditModal(${p.id})"><i class="bi bi-pencil me-2 text-warning"></i>Edit / Re-rack</a></li>
                        <li><a class="dropdown-item small" href="javascript:void(0)" onclick="parcelManager.returnParcel(${p.id})"><i class="bi bi-arrow-return-left me-2 text-info"></i>Return / Disposed</a></li>
                        <li><hr class="dropdown-divider"></li>
                        <li><a class="dropdown-item small text-danger" href="javascript:void(0)" onclick="parcelManager.deleteParcel(${p.id})"><i class="bi bi-trash me-2"></i>Delete</a></li>
                    </ul>
                </div>
            `;
        } else if (p.status === 'Collected') {
            const collectedTime = p.collected_at ? new Date(p.collected_at).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : "Recently";
            actionButtons = `
                <button type="button" class="btn btn-outline-secondary btn-sm px-2 py-1 d-flex align-items-center gap-1"
                        onclick="parcelManager.openDetailsModal(${p.id})">
                    <i class="bi bi-file-text"></i> Audit Receipt
                </button>
                <button type="button" class="btn btn-outline-danger btn-sm px-2 py-1" title="Delete Log" onclick="parcelManager.deleteParcel(${p.id})">
                    <i class="bi bi-trash"></i>
                </button>
            `;
        } else {
            // Returned / Disposed
            actionButtons = `
                <button type="button" class="btn btn-outline-secondary btn-sm px-2 py-1" onclick="parcelManager.openDetailsModal(${p.id})">
                    <i class="bi bi-info-circle"></i> Info
                </button>
                <button type="button" class="btn btn-outline-danger btn-sm px-2 py-1" onclick="parcelManager.deleteParcel(${p.id})">
                    <i class="bi bi-trash"></i>
                </button>
            `;
        }

        return `
            <tr class="align-middle">
                <td class="ps-3">
                    <div class="d-flex align-items-center gap-2">
                        <div class="rounded-3 p-2 text-center" style="background: ${carrierMeta.bg}; color: ${carrierMeta.color}; min-width: 40px; height: 40px; display: flex; align-items: center; justify-content: center;">
                            <i class="${carrierMeta.icon} fs-5"></i>
                        </div>
                        <div>
                            <div class="fw-bold text-dark d-flex align-items-center gap-1">
                                <span>${this.escapeHtml(p.carrier)}</span>
                                <span class="badge bg-light text-secondary border font-monospace ms-1" style="font-size: 0.7rem;">${this.escapeHtml(p.package_type || 'Standard')}</span>
                            </div>
                            <div class="small text-muted d-flex align-items-center gap-1 font-monospace">
                                <span>AWB: ${this.escapeHtml(p.tracking_number || 'N/A')}</span>
                                ${p.tracking_number ? `
                                    <button type="button" class="btn btn-sm btn-link p-0 text-muted" title="Copy Tracking AWB" onclick="parcelManager.copyText('${p.tracking_number}', 'Tracking AWB')">
                                        <i class="bi bi-clipboard" style="font-size: 0.75rem;"></i>
                                    </button>
                                ` : ''}
                            </div>
                        </div>
                    </div>
                </td>
                <td>
                    <div class="fw-semibold text-dark">${this.escapeHtml(p.customer_name)}</div>
                    <div class="small text-muted d-flex align-items-center gap-1">
                        <span class="badge bg-info-subtle text-info border border-info-subtle">Room ${this.escapeHtml(p.room_no || 'N/A')}</span>
                        <span>•</span>
                        <span>${this.escapeHtml(p.pg_name || '')}</span>
                    </div>
                    ${p.customer_phone ? `<div class="small text-muted font-monospace"><i class="bi bi-telephone text-secondary me-1"></i>${this.escapeHtml(p.customer_phone)}</div>` : ''}
                </td>
                <td>
                    <div class="d-flex align-items-center gap-2">
                        <span class="badge bg-warning-subtle text-dark border border-warning px-2 py-1 font-monospace fw-bold">
                            <i class="bi bi-geo-alt-fill text-warning me-1"></i>${this.escapeHtml(p.storage_location)}
                        </span>
                    </div>
                </td>
                <td>
                    <div class="small fw-semibold text-dark">${receivedDate}</div>
                    <div class="text-muted" style="font-size: 0.75rem;"><i class="bi bi-person-badge me-1"></i>By: ${this.escapeHtml(p.received_by || 'Gate')}</div>
                </td>
                <td>
                    ${otpDisplay}
                </td>
                <td>
                    ${statusBadge}
                </td>
                <td class="pe-3 text-end">
                    <div class="d-flex align-items-center justify-content-end gap-1">
                        ${actionButtons}
                    </div>
                </td>
            </tr>
        `;
    }

    getCarrierBadge(carrier) {
        const c = (carrier || "").toLowerCase();
        if (c.includes("amazon")) {
            return { icon: "bi bi-box-seam-fill", bg: "#fef3c7", color: "#d97706" }; // Amber
        } else if (c.includes("flipkart")) {
            return { icon: "bi bi-bag-check-fill", bg: "#dbeafe", color: "#1d4ed8" }; // Blue
        } else if (c.includes("blue dart") || c.includes("bluedart")) {
            return { icon: "bi bi-lightning-charge-fill", bg: "#fee2e2", color: "#b91c1c" }; // Red
        } else if (c.includes("dtdc")) {
            return { icon: "bi bi-send-fill", bg: "#e0e7ff", color: "#4338ca" }; // Indigo
        } else if (c.includes("blinkit") || c.includes("zepto") || c.includes("instamart")) {
            return { icon: "bi bi-stopwatch-fill", bg: "#fef08a", color: "#854d0e" }; // Yellow
        } else if (c.includes("delhivery")) {
            return { icon: "bi bi-truck-flatbed", bg: "#f3e8ff", color: "#7e22ce" }; // Purple
        } else if (c.includes("speed post") || c.includes("post")) {
            return { icon: "bi bi-envelope-paper-fill", bg: "#ffedd5", color: "#c2410c" }; // Orange
        } else {
            return { icon: "bi bi-box2-heart-fill", bg: "#f1f5f9", color: "#475569" }; // Slate
        }
    }

    getStatusBadge(status) {
        if (status === "Awaiting Pickup") {
            return `<span class="badge bg-warning text-dark border border-warning shadow-sm px-2 py-1 d-inline-flex align-items-center gap-1">
                <span class="spinner-grow spinner-grow-sm text-dark" style="width: 0.45rem; height: 0.45rem;" role="status"></span>
                Awaiting Pickup
            </span>`;
        } else if (status === "Collected") {
            return `<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1 d-inline-flex align-items-center gap-1">
                <i class="bi bi-check-circle-fill"></i> Collected
            </span>`;
        } else {
            return `<span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle px-2 py-1">
                <i class="bi bi-arrow-return-left me-1"></i> ${this.escapeHtml(status)}
            </span>`;
        }
    }

    toggleOtp(parcelId, actualOtp) {
        const textEl = document.getElementById(`otp-text-${parcelId}`);
        const iconEl = document.getElementById(`otp-icon-${parcelId}`);
        if (!textEl || !iconEl) return;

        if (textEl.textContent === "••••") {
            textEl.textContent = actualOtp;
            textEl.classList.remove("text-warning");
            textEl.classList.add("text-success", "fw-bold");
            iconEl.classList.remove("bi-eye");
            iconEl.classList.add("bi-eye-slash");
        } else {
            textEl.textContent = "••••";
            textEl.classList.remove("text-success", "fw-bold");
            textEl.classList.add("text-warning");
            iconEl.classList.remove("bi-eye-slash");
            iconEl.classList.add("bi-eye");
        }
    }

    copyText(text, label) {
        if (!text) return;
        navigator.clipboard.writeText(text).then(() => {
            this.showToast(`${label} copied to clipboard!`, "info");
        }).catch(() => {
            // Fallback
            const el = document.createElement("textarea");
            el.value = text;
            document.body.appendChild(el);
            el.select();
            document.execCommand("copy");
            document.body.removeChild(el);
            this.showToast(`${label} copied to clipboard!`, "info");
        });
    }

    // ==========================================
    // MODAL ACTIONS
    // ==========================================

    openInwardModal() {
        const modalEl = document.getElementById("inwardParcelModal");
        if (!modalEl) return;

        // Reset form
        document.getElementById("inwardParcelForm").reset();
        document.getElementById("inwardParcelAlert").classList.add("d-none");
        document.getElementById("inward-tracking").value = "AWB-" + Math.floor(10000000 + Math.random() * 90000000);
        document.getElementById("inward-received-by").value = "Security Gate (Main)";
        document.getElementById("inward-storage").value = "Rack A-1";

        // Pre-select current filter PG if available
        const pgSelect = document.getElementById("inward-parcel-pg");
        if (pgSelect) {
            if (this.filter.pg_id) {
                pgSelect.value = this.filter.pg_id;
                this.loadResidentsForPg(this.filter.pg_id, "inward-resident-select");
            } else if (this.properties.length > 0) {
                pgSelect.value = this.properties[0].id;
                this.loadResidentsForPg(this.properties[0].id, "inward-resident-select");
            }
        }

        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        modal.show();
    }

    async handleInwardSubmit(e) {
        e.preventDefault();
        const alertBox = document.getElementById("inwardParcelAlert");
        const submitBtn = document.getElementById("inwardParcelSubmitBtn");
        const spinner = document.getElementById("inwardParcelSpinner");

        const pgId = parseInt(document.getElementById("inward-parcel-pg").value, 10);
        const customerId = parseInt(document.getElementById("inward-resident-select").value, 10);
        const carrier = document.getElementById("inward-carrier").value;
        const tracking = document.getElementById("inward-tracking").value.trim();
        const pkgType = document.getElementById("inward-package-type").value;
        const storageLocation = document.getElementById("inward-storage").value.trim();
        const receivedBy = document.getElementById("inward-received-by").value.trim();
        const notes = document.getElementById("inward-notes").value.trim();

        if (!pgId || !customerId || !carrier || !storageLocation) {
            alertBox.textContent = "Please fill in all mandatory fields (PG, Resident, Carrier, Storage Rack).";
            alertBox.classList.remove("d-none");
            return;
        }

        try {
            submitBtn.disabled = true;
            spinner.classList.remove("d-none");
            alertBox.classList.add("d-none");

            const payload = {
                pg_id: pgId,
                customer_id: customerId,
                carrier: carrier,
                tracking_number: tracking || null,
                package_type: pkgType || "Standard Box",
                storage_location: storageLocation,
                received_by: receivedBy || "Security Gate",
                notes: notes || null
            };

            const created = await apiFetch("/parcels", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            this.showToast(`Parcel logged! 4-Digit Pickup OTP generated: ${created.pickup_otp}`, "success");

            const modalEl = document.getElementById("inwardParcelModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadParcels();
        } catch (err) {
            alertBox.textContent = err.message || "Failed to log parcel inward.";
            alertBox.classList.remove("d-none");
        } finally {
            submitBtn.disabled = false;
            spinner.classList.add("d-none");
        }
    }

    openHandoverModal(parcelId, residentName, trackingNo, roomNo, secretOtp) {
        this.currentHandoverParcelId = parcelId;
        const modalEl = document.getElementById("handoverParcelModal");
        if (!modalEl) return;

        document.getElementById("handoverParcelForm").reset();
        document.getElementById("handoverParcelAlert").classList.add("d-none");

        document.getElementById("handover-resident-name").textContent = residentName || "Resident";
        document.getElementById("handover-room-no").textContent = roomNo || "N/A";
        document.getElementById("handover-tracking-awb").textContent = trackingNo || "N/A";
        document.getElementById("handover-secret-hint").textContent = `Hint for Gate Attendant: ${secretOtp}`;
        document.getElementById("handover-collected-by").value = "Resident";

        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        modal.show();

        setTimeout(() => {
            const otpInput = document.getElementById("handover-otp-input");
            if (otpInput) otpInput.focus();
        }, 300);
    }

    async handleHandoverSubmit(e) {
        e.preventDefault();
        const alertBox = document.getElementById("handoverParcelAlert");
        const submitBtn = document.getElementById("handoverSubmitBtn");
        const spinner = document.getElementById("handoverSpinner");

        const otp = document.getElementById("handover-otp-input").value.trim();
        const collectedBy = document.getElementById("handover-collected-by").value.trim() || "Resident";

        if (!otp || otp.length !== 4) {
            alertBox.textContent = "Please enter the valid 4-digit numeric pickup OTP presented by the resident.";
            alertBox.classList.remove("d-none");
            return;
        }

        try {
            submitBtn.disabled = true;
            spinner.classList.remove("d-none");
            alertBox.classList.add("d-none");

            const res = await apiFetch(`/parcels/${this.currentHandoverParcelId}/handover`, {
                method: "POST",
                body: JSON.stringify({
                    pickup_otp: otp,
                    collected_by: collectedBy
                })
            });

            this.showToast(`Handover verified & logged successfully to ${collectedBy}!`, "success");

            const modalEl = document.getElementById("handoverParcelModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadParcels();
        } catch (err) {
            alertBox.textContent = err.message || "OTP verification failed! Please re-verify the 4-digit code.";
            alertBox.classList.remove("d-none");
        } finally {
            submitBtn.disabled = false;
            spinner.classList.add("d-none");
        }
    }

    async openEditModal(parcelId) {
        this.currentEditParcelId = parcelId;
        const modalEl = document.getElementById("editParcelModal");
        if (!modalEl) return;

        try {
            const p = await apiFetch(`/parcels/${parcelId}`);

            document.getElementById("editParcelForm").reset();
            document.getElementById("editParcelAlert").classList.add("d-none");

            document.getElementById("edit-carrier").value = p.carrier;
            document.getElementById("edit-tracking").value = p.tracking_number || "";
            document.getElementById("edit-package-type").value = p.package_type || "Standard Box";
            document.getElementById("edit-storage").value = p.storage_location || "";
            document.getElementById("edit-status").value = p.status;
            document.getElementById("edit-notes").value = p.notes || "";

            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        } catch (err) {
            this.showToast("Failed to load parcel details: " + err.message, "danger");
        }
    }

    async handleEditSubmit(e) {
        e.preventDefault();
        const alertBox = document.getElementById("editParcelAlert");
        const submitBtn = document.getElementById("editParcelSubmitBtn");
        const spinner = document.getElementById("editParcelSpinner");

        const carrier = document.getElementById("edit-carrier").value;
        const tracking = document.getElementById("edit-tracking").value.trim();
        const pkgType = document.getElementById("edit-package-type").value;
        const storageLocation = document.getElementById("edit-storage").value.trim();
        const status = document.getElementById("edit-status").value;
        const notes = document.getElementById("edit-notes").value.trim();

        try {
            submitBtn.disabled = true;
            spinner.classList.remove("d-none");
            alertBox.classList.add("d-none");

            const payload = {
                carrier: carrier,
                tracking_number: tracking || null,
                package_type: pkgType,
                storage_location: storageLocation,
                status: status,
                notes: notes || null
            };

            await apiFetch(`/parcels/${this.currentEditParcelId}`, {
                method: "PUT",
                body: JSON.stringify(payload)
            });

            this.showToast("Parcel details updated successfully!", "success");

            const modalEl = document.getElementById("editParcelModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadParcels();
        } catch (err) {
            alertBox.textContent = err.message || "Failed to update parcel.";
            alertBox.classList.remove("d-none");
        } finally {
            submitBtn.disabled = false;
            spinner.classList.add("d-none");
        }
    }

    async openDetailsModal(parcelId) {
        const modalEl = document.getElementById("parcelDetailsModal");
        if (!modalEl) return;

        try {
            const p = await apiFetch(`/parcels/${parcelId}`);

            const receivedTime = p.received_at ? new Date(p.received_at).toLocaleString() : "N/A";
            const collectedTime = p.collected_at ? new Date(p.collected_at).toLocaleString() : "Not collected yet";

            document.getElementById("detail-parcel-carrier").textContent = p.carrier;
            document.getElementById("detail-parcel-awb").textContent = p.tracking_number || "N/A";
            document.getElementById("detail-parcel-resident").textContent = `${p.customer_name} (Room ${p.room_no || 'N/A'})`;
            document.getElementById("detail-parcel-pg").textContent = p.pg_name || "PG";
            document.getElementById("detail-parcel-storage").textContent = p.storage_location;
            document.getElementById("detail-parcel-received").textContent = `${receivedTime} (by ${p.received_by || 'Gate'})`;
            document.getElementById("detail-parcel-collected").textContent = `${collectedTime} (by ${p.collected_by || 'Resident'})`;
            document.getElementById("detail-parcel-status").innerHTML = this.getStatusBadge(p.status);
            document.getElementById("detail-parcel-notes").textContent = p.notes || "None";

            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        } catch (err) {
            this.showToast("Failed to fetch audit details: " + err.message, "danger");
        }
    }

    async notifyResident(parcelId) {
        try {
            const res = await apiFetch(`/parcels/${parcelId}/notify`, { method: "POST" });
            this.showToast(res.message || "Notification sent to resident with secret OTP!", "success");
            this.loadParcels();
        } catch (err) {
            this.showToast("Failed to send notification: " + err.message, "danger");
        }
    }

    async returnParcel(parcelId) {
        const reason = prompt("Enter return / disposal reason (e.g. resident not residing here, unclaimed >14 days):", "Unclaimed package returned to carrier");
        if (reason === null) return;

        try {
            await apiFetch(`/parcels/${parcelId}/return`, {
                method: "POST",
                body: JSON.stringify({ return_notes: reason })
            });
            this.showToast("Package marked as Returned / Disposed.", "info");
            this.loadStats();
            this.loadParcels();
        } catch (err) {
            this.showToast("Failed to update parcel status: " + err.message, "danger");
        }
    }

    async deleteParcel(parcelId) {
        if (!confirm("Are you sure you want to permanently delete this parcel record?")) return;

        try {
            await apiFetch(`/parcels/${parcelId}`, { method: "DELETE" });
            this.showToast("Parcel record deleted.", "info");
            this.loadStats();
            this.loadParcels();
        } catch (err) {
            this.showToast("Failed to delete parcel: " + err.message, "danger");
        }
    }

    exportCsv() {
        const token = Auth.getToken();
        const params = new URLSearchParams();
        if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
        if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);

        const url = `${CONFIG.API_BASE_URL}/parcels/export?${params.toString()}`;
        
        // Fetch with auth and download as blob
        fetch(url, {
            headers: {
                "Authorization": `Bearer ${token}`
            }
        })
        .then(res => {
            if (!res.ok) throw new Error("Failed to export parcel register");
            return res.blob();
        })
        .then(blob => {
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = `parcel_register_${new Date().toISOString().split('T')[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            this.showToast("Parcel delivery register exported successfully!", "success");
        })
        .catch(err => {
            this.showToast(err.message, "danger");
        });
    }

    initEventListeners() {
        // Tab activation
        const tabBtn = document.getElementById("nav-parcels-tab");
        if (tabBtn) {
            tabBtn.addEventListener("shown.bs.tab", () => {
                this.init();
            });
        }

        // Filters
        const pgFilter = document.getElementById("parcel-pg-filter");
        if (pgFilter) {
            pgFilter.addEventListener("change", (e) => {
                this.filter.pg_id = e.target.value;
                this.loadStats();
                this.loadParcels();
            });
        }

        const statusFilter = document.getElementById("parcel-status-filter");
        if (statusFilter) {
            statusFilter.addEventListener("change", (e) => {
                this.filter.status = e.target.value;
                this.loadParcels();
            });
        }

        const carrierFilter = document.getElementById("parcel-carrier-filter");
        if (carrierFilter) {
            carrierFilter.addEventListener("change", (e) => {
                this.filter.carrier = e.target.value;
                this.loadParcels();
            });
        }

        const searchInput = document.getElementById("parcel-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.filter.search = e.target.value.trim();
                    this.loadParcels();
                }, 300);
            });
        }

        // Refresh button
        const refreshBtn = document.getElementById("btnRefreshParcels");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", () => {
                this.loadStats();
                this.loadParcels();
            });
        }

        // Export button
        const exportBtn = document.getElementById("btnExportParcelsCsv");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.exportCsv());
        }

        // Inward modal button
        const btnInward = document.getElementById("btnInwardParcel");
        if (btnInward) {
            btnInward.addEventListener("click", () => this.openInwardModal());
        }

        // PG select change in inward modal
        const inwardPgSelect = document.getElementById("inward-parcel-pg");
        if (inwardPgSelect) {
            inwardPgSelect.addEventListener("change", (e) => {
                this.loadResidentsForPg(e.target.value, "inward-resident-select");
            });
        }

        // Forms
        const inwardForm = document.getElementById("inwardParcelForm");
        if (inwardForm) {
            inwardForm.addEventListener("submit", (e) => this.handleInwardSubmit(e));
        }

        const handoverForm = document.getElementById("handoverParcelForm");
        if (handoverForm) {
            handoverForm.addEventListener("submit", (e) => this.handleHandoverSubmit(e));
        }

        const editForm = document.getElementById("editParcelForm");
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
const parcelManager = new ParcelManager();
