/**
 * laundry.js - Smart Laundry, Linen Exchange & Valet Concierge Desk
 * Milestone 28: Pure Vanilla JS (ES6+) implementation with zero build tooling.
 */

class LaundryManager {
    constructor() {
        this.orders = [];
        this.linenRecords = [];
        this.quotas = [];
        this.stats = null;
        this.properties = [];
        this.residents = [];
        this.currentView = "orders"; // "orders", "linen", "quotas"

        this.filter = {
            pg_id: "",
            status: "All",
            service_type: "All",
            search: ""
        };

        this.activeOrder = null;
        this.activeLinen = null;

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadResidents();
        this.loadStats();
        this.loadOrders();
        this.loadLinen();
        this.loadQuotas();
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for laundry desk:", err);
        }
    }

    async loadResidents() {
        try {
            const data = await apiFetch("/customers");
            this.residents = Array.isArray(data) ? data : (data.items || []);
            this.populateResidentDropdowns();
        } catch (err) {
            console.error("Failed to load residents for laundry desk:", err);
        }
    }

    populatePropertyDropdowns() {
        const selects = [
            document.getElementById("laundryPropertyFilter"),
            document.getElementById("lnd-order-pg"),
            document.getElementById("linen-pg-select")
        ];

        selects.forEach(sel => {
            if (!sel) return;
            const currentVal = sel.value;
            const isFilter = sel.id === "laundryPropertyFilter";
            
            sel.innerHTML = isFilter ? '<option value="">All Properties</option>' : '<option value="" disabled selected>Select PG Property</option>';
            
            this.properties.forEach(pg => {
                const opt = document.createElement("option");
                opt.value = pg.id;
                opt.textContent = `${pg.name} (${pg.city || "Branch"})`;
                sel.appendChild(opt);
            });

            if (currentVal) sel.value = currentVal;
            else if (!isFilter && this.properties.length > 0) sel.value = this.properties[0].id;
        });
    }

    populateResidentDropdowns() {
        const selects = [
            document.getElementById("lnd-order-customer"),
            document.getElementById("linen-customer-select")
        ];

        selects.forEach(sel => {
            if (!sel) return;
            const currentVal = sel.value;
            sel.innerHTML = '<option value="" disabled selected>Select Resident / Bed</option>';
            
            this.residents.forEach(res => {
                const opt = document.createElement("option");
                opt.value = res.id;
                opt.textContent = `${res.name} — Room ${res.room_no || "-"} (${res.bed_no || "Bed"})`;
                opt.dataset.room = res.room_no || "";
                opt.dataset.bed = res.bed_no || "";
                opt.dataset.pgId = res.pg_id || "";
                sel.appendChild(opt);
            });

            if (currentVal) sel.value = currentVal;
        });
    }

    async loadStats() {
        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);

            const stats = await apiFetch(`/laundry/stats?${params.toString()}`);
            this.stats = stats;
            this.renderStatsRibbon();
        } catch (err) {
            console.error("Failed to load laundry stats:", err);
        }
    }

    renderStatsRibbon() {
        if (!this.stats) return;

        const setTxt = (id, val) => {
            const el = document.getElementById(id);
            if (el) el.textContent = val;
        };

        setTxt("laundryActiveBags", this.stats.active_orders);
        setTxt("laundryInWash", this.stats.in_wash_cycle);
        setTxt("laundryReadyPickup", this.stats.ready_for_pickup);
        setTxt("laundryDeliveredToday", this.stats.delivered_today);
        setTxt("laundryLinenDue", this.stats.linen_exchanges_due);
        setTxt("laundryBilledRevenue", `₹${Number(this.stats.total_billed_amount).toLocaleString("en-IN")}`);

        // Update Nav Badge
        const navBadge = document.getElementById("laundryNavBadge");
        if (navBadge) {
            navBadge.textContent = this.stats.active_orders;
            navBadge.className = `badge rounded-pill ms-1 ${this.stats.active_orders > 0 ? "bg-primary" : "bg-secondary"}`;
        }
    }

    async loadOrders() {
        const tbody = document.getElementById("laundryOrdersTableBody");
        if (tbody) tbody.innerHTML = '<tr><td colspan="9" class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm me-2 text-primary"></div>Loading laundry batches...</td></tr>';

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.service_type && this.filter.service_type !== "All") params.append("service_type", this.filter.service_type);
            if (this.filter.search) params.append("search", this.filter.search);

            const orders = await apiFetch(`/laundry/orders?${params.toString()}`);
            this.orders = Array.isArray(orders) ? orders : [];
            this.renderOrdersTable();
        } catch (err) {
            console.error("Failed to load laundry orders:", err);
            if (tbody) tbody.innerHTML = '<tr><td colspan="9" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-2"></i>Failed to load laundry records.</td></tr>';
        }
    }

    renderOrdersTable() {
        const tbody = document.getElementById("laundryOrdersTableBody");
        if (!tbody) return;

        if (this.orders.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="9" class="text-center py-5 text-muted">
                        <i class="bi bi-droplet-half fs-1 text-secondary opacity-50 d-block mb-2"></i>
                        <p class="mb-1 fw-semibold">No laundry orders found</p>
                        <small class="text-muted">Register a new laundry bag intake or adjust search filters.</small>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.orders.map(order => {
            const statusBadge = this.getStatusBadge(order.status);
            const serviceBadge = this.getServiceTypeBadge(order.service_type);
            const expressTag = order.express_service 
                ? '<span class="badge bg-warning text-dark px-1 py-0 ms-1 fw-bold"><i class="bi bi-lightning-charge-fill me-1"></i>24H</span>' 
                : '';

            const pieceTooltip = `Shirts: ${order.shirt_count || 0}, Pants: ${order.pant_count || 0}, Innerwear: ${order.innerwear_count || 0}, Towels: ${order.towel_count || 0}, Bed Linen: ${order.bedsheet_count || 0}`;

            const paymentBadge = order.total_amount > 0 
                ? (order.payment_status === "Paid / Ledger Billed"
                    ? '<span class="badge bg-success-subtle text-success border border-success-subtle">Paid (Ledger)</span>'
                    : `<span class="badge bg-danger-subtle text-danger border border-danger-subtle">₹${order.total_amount} Due</span>`)
                : '<span class="badge bg-light text-secondary border">Free Quota</span>';

            const billButton = (order.total_amount > 0 && order.payment_status !== "Paid / Ledger Billed")
                ? `<button class="btn btn-xs btn-outline-success" onclick="laundryManager.billToLedger(${order.id})" title="1-Click Bill to Financial Ledger"><i class="bi bi-currency-rupee me-1"></i>Bill</button>`
                : '';

            return `
                <tr>
                    <td>
                        <span class="font-monospace fw-bold text-primary">${order.order_number}</span>
                        <div><span class="badge bg-dark font-monospace px-2 py-1"><i class="bi bi-upc-scan me-1 text-info"></i>${order.bag_tag_code}</span></div>
                    </td>
                    <td>
                        <div class="fw-semibold text-dark">${this.escapeHtml(order.customer_name || "Unknown")}</div>
                        <div class="small text-muted"><span class="badge bg-light text-secondary border">Room ${order.customer_room || "-"}</span></div>
                    </td>
                    <td>
                        <div>${serviceBadge}${expressTag}</div>
                        <small class="text-muted" title="${pieceTooltip}"><i class="bi bi-tag me-1"></i>${order.total_pieces} pcs • <strong>${order.total_weight_kg} kg</strong></small>
                    </td>
                    <td>
                        <div>${statusBadge}</div>
                        <small class="text-muted d-block font-monospace">${this.formatDateTime(order.intake_date)}</small>
                    </td>
                    <td>
                        <div class="small">
                            <div>Free: <span class="text-success fw-semibold">${order.quota_free_applied_kg}kg</span></div>
                            <div>Billable: <span class="text-danger fw-semibold">${order.billable_weight_kg}kg</span></div>
                        </div>
                    </td>
                    <td>
                        <div>${paymentBadge}</div>
                        ${order.total_amount > 0 ? `<div class="small text-muted">Rate: ₹${order.rate_per_kg}/kg</div>` : ''}
                    </td>
                    <td>
                        <div class="small text-muted font-monospace">${this.formatDate(order.expected_delivery_date) || "-"}</div>
                        ${order.actual_delivered_at ? `<div class="small text-success"><i class="bi bi-check2-circle me-1"></i>${this.formatDate(order.actual_delivered_at)}</div>` : ''}
                    </td>
                    <td>
                        ${order.rating ? `<span class="text-warning">${'★'.repeat(order.rating)}${'☆'.repeat(5 - order.rating)}</span>` : '<span class="text-muted small">No review</span>'}
                        ${order.notes ? `<div class="small text-truncate text-muted" style="max-width: 140px;" title="${this.escapeHtml(order.notes)}">${this.escapeHtml(order.notes)}</div>` : ''}
                    </td>
                    <td class="text-end">
                        <div class="btn-group btn-group-sm">
                            <button class="btn btn-outline-primary" onclick="laundryManager.openStatusModal(${order.id})" title="Advance Status">
                                <i class="bi bi-arrow-repeat"></i>
                            </button>
                            ${billButton}
                            <button class="btn btn-outline-danger" onclick="laundryManager.deleteOrder(${order.id})" title="Delete Order">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    getStatusBadge(status) {
        switch (status) {
            case "Intake / Received":
                return '<span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle"><i class="bi bi-inbox me-1"></i>Intake</span>';
            case "In Washing Machine":
                return '<span class="badge bg-primary-subtle text-primary border border-primary-subtle"><i class="bi bi-droplet-half me-1"></i>In Wash</span>';
            case "Drying & Ironing":
                return '<span class="badge bg-info-subtle text-info border border-info-subtle"><i class="bi bi-wind me-1"></i>Drying/Iron</span>';
            case "Ready for Pickup":
                return '<span class="badge bg-warning-subtle text-warning border border-warning-subtle"><i class="bi bi-box-seam me-1"></i>Ready for Pickup</span>';
            case "Delivered / Returned":
                return '<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-check-circle-fill me-1"></i>Delivered</span>';
            case "Cancelled":
                return '<span class="badge bg-danger-subtle text-danger border border-danger-subtle">Cancelled</span>';
            default:
                return `<span class="badge bg-light text-dark border">${status}</span>`;
        }
    }

    getServiceTypeBadge(type) {
        switch (type) {
            case "Wash & Iron":
                return '<span class="badge bg-primary px-2 py-1"><i class="bi bi-shield-check me-1"></i>Wash & Iron</span>';
            case "Wash & Fold":
                return '<span class="badge bg-info text-dark px-2 py-1"><i class="bi bi-layers me-1"></i>Wash & Fold</span>';
            case "Premium Dry Clean":
                return '<span class="badge bg-purple text-white px-2 py-1" style="background:#6f42c1;"><i class="bi bi-gem me-1"></i>Dry Clean</span>';
            case "Steam Pressing":
                return '<span class="badge bg-secondary px-2 py-1"><i class="bi bi-steam me-1"></i>Steam Press</span>';
            default:
                return `<span class="badge bg-light text-dark border">${type}</span>`;
        }
    }

    async loadLinen() {
        const tbody = document.getElementById("linenTableBody");
        if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm me-2 text-primary"></div>Loading linen roster...</td></tr>';

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);

            const linen = await apiFetch(`/laundry/linen?${params.toString()}`);
            this.linenRecords = Array.isArray(linen) ? linen : [];
            this.renderLinenTable();
        } catch (err) {
            console.error("Failed to load linen records:", err);
            if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-2"></i>Failed to load linen register.</td></tr>';
        }
    }

    renderLinenTable() {
        const tbody = document.getElementById("linenTableBody");
        if (!tbody) return;

        if (this.linenRecords.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <i class="bi bi-calendar-check fs-1 text-secondary opacity-50 d-block mb-2"></i>
                        <p class="mb-1 fw-semibold">No linen exchange schedules recorded</p>
                        <small class="text-muted">Schedule regular bedsheet/linen changes for rooms and beds.</small>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.linenRecords.map(item => {
            const isDue = item.status === "Due" || item.status === "Overdue";
            const statusBadge = isDue
                ? '<span class="badge bg-warning text-dark"><i class="bi bi-clock-history me-1"></i>Due / Pending</span>'
                : (item.status === "Issued / Replaced" 
                    ? '<span class="badge bg-success"><i class="bi bi-check-circle me-1"></i>Replaced & Clean</span>'
                    : '<span class="badge bg-secondary">In Central Wash</span>');

            const stars = item.cleanliness_rating 
                ? '<span class="text-warning">' + '★'.repeat(item.cleanliness_rating) + '☆'.repeat(5 - item.cleanliness_rating) + '</span>' 
                : '<span class="text-muted small">Not rated</span>';

            const actionBtn = isDue
                ? `<button class="btn btn-xs btn-success" onclick="laundryManager.markLinenReplaced(${item.id})"><i class="bi bi-check-lg me-1"></i>Mark Replaced</button>`
                : '';

            return `
                <tr>
                    <td>
                        <span class="badge bg-dark fs-6 px-2 py-1">Room ${item.room_number || "-"}</span>
                        <div class="small text-muted font-monospace mt-1">${item.bed_number || "Bed"}</div>
                    </td>
                    <td>
                        <div class="fw-semibold text-dark">${this.escapeHtml(item.customer_name || "Unknown")}</div>
                        <small class="text-muted">${this.escapeHtml(item.pg_name || "-")}</small>
                    </td>
                    <td>
                        <span class="badge bg-info-subtle text-info border border-info-subtle">${item.items_issued}</span>
                    </td>
                    <td>
                        <span class="font-monospace">${this.formatDate(item.cycle_date)}</span>
                    </td>
                    <td>${statusBadge}</td>
                    <td>
                        <div>${stars}</div>
                        <small class="text-muted"><i class="bi bi-person me-1"></i>${this.escapeHtml(item.staff_handler || "-")}</small>
                    </td>
                    <td class="text-end">
                        <div class="btn-group btn-group-sm">
                            ${actionBtn}
                            <button class="btn btn-outline-danger" onclick="laundryManager.deleteLinen(${item.id})" title="Delete Record">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    async loadQuotas() {
        const tbody = document.getElementById("laundryQuotasTableBody");
        if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm me-2 text-primary"></div>Loading quotas...</td></tr>';

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);

            const quotas = await apiFetch(`/laundry/quotas?${params.toString()}`);
            this.quotas = Array.isArray(quotas) ? quotas : [];
            this.renderQuotasTable();
        } catch (err) {
            console.error("Failed to load quotas:", err);
            if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-danger"><i class="bi bi-exclamation-triangle me-2"></i>Failed to load quotas.</td></tr>';
        }
    }

    renderQuotasTable() {
        const tbody = document.getElementById("laundryQuotasTableBody");
        if (!tbody) return;

        if (this.quotas.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-muted">No resident wash quotas found for current billing month.</td></tr>';
            return;
        }

        tbody.innerHTML = this.quotas.map(q => {
            const percent = Math.min(100, Math.round((q.used_kg / (q.allocated_kg || 1)) * 100));
            const barColor = percent > 90 ? "bg-danger" : (percent > 60 ? "bg-warning" : "bg-success");

            return `
                <tr>
                    <td>
                        <div class="fw-semibold text-dark">${this.escapeHtml(q.customer_name || "Resident")}</div>
                        <span class="badge bg-light text-secondary border">Room ${q.customer_room || "-"}</span>
                    </td>
                    <td>
                        <span class="badge bg-secondary font-monospace">${q.month_year}</span>
                    </td>
                    <td><strong>${q.allocated_kg} kg</strong></td>
                    <td class="text-danger fw-bold">${q.used_kg} kg</td>
                    <td class="text-success fw-bold">${q.remaining_kg} kg</td>
                    <td>
                        <div class="d-flex align-items-center gap-2">
                            <div class="progress flex-grow-1" style="height: 6px;">
                                <div class="progress-bar ${barColor}" role="progressbar" style="width: ${percent}%;"></div>
                            </div>
                            <span class="small font-monospace text-muted">${percent}%</span>
                        </div>
                    </td>
                    <td>
                        ${q.extra_spent > 0 
                            ? `<span class="badge bg-danger-subtle text-danger border border-danger-subtle">₹${q.extra_spent} Extra</span>`
                            : '<span class="badge bg-light text-muted border">₹0</span>'}
                    </td>
                </tr>
            `;
        }).join("");
    }

    // Handlers
    async handleCreateOrder(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("submitLaundryOrderBtn");
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Saving...';
        }

        try {
            const payload = {
                pg_id: parseInt(document.getElementById("lnd-order-pg").value, 10),
                customer_id: parseInt(document.getElementById("lnd-order-customer").value, 10),
                service_type: document.getElementById("lnd-order-service").value,
                bag_tag_code: document.getElementById("lnd-order-tag").value.trim() || undefined,
                shirt_count: parseInt(document.getElementById("lnd-order-shirts").value || "0", 10),
                pant_count: parseInt(document.getElementById("lnd-order-pants").value || "0", 10),
                innerwear_count: parseInt(document.getElementById("lnd-order-innerwear").value || "0", 10),
                towel_count: parseInt(document.getElementById("lnd-order-towels").value || "0", 10),
                bedsheet_count: parseInt(document.getElementById("lnd-order-bedsheets").value || "0", 10),
                other_count: parseInt(document.getElementById("lnd-order-other").value || "0", 10),
                total_weight_kg: parseFloat(document.getElementById("lnd-order-weight").value || "0.0"),
                express_service: document.getElementById("lnd-order-express").checked,
                rate_per_kg: parseFloat(document.getElementById("lnd-order-rate").value || "50.0"),
                extra_charges: parseFloat(document.getElementById("lnd-order-extra").value || "0.0"),
                expected_delivery_date: document.getElementById("lnd-order-delivery-date").value || undefined,
                notes: document.getElementById("lnd-order-notes").value.trim() || undefined,
            };

            await apiFetch("/laundry/orders", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            const modalEl = document.getElementById("createLaundryOrderModal");
            if (modalEl) {
                const modal = bootstrap.Modal.getInstance(modalEl);
                if (modal) modal.hide();
            }

            document.getElementById("createLaundryOrderForm").reset();
            showToast("Laundry order batch registered successfully!", "success");
            this.init();
        } catch (err) {
            console.error("Failed to register laundry order:", err);
            showToast(err.message || "Failed to register laundry order", "danger");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<i class="bi bi-save me-1"></i>Save Laundry Batch';
            }
        }
    }

    openStatusModal(orderId) {
        const order = this.orders.find(o => o.id === orderId);
        if (!order) return;
        this.activeOrder = order;

        document.getElementById("modalStatusOrderNum").textContent = `${order.order_number} (${order.bag_tag_code})`;
        document.getElementById("modalStatusResident").textContent = `${order.customer_name} (Room ${order.customer_room})`;
        document.getElementById("statusSelect").value = order.status;
        document.getElementById("statusNotes").value = "";

        const modal = new bootstrap.Modal(document.getElementById("updateLaundryStatusModal"));
        modal.show();
    }

    async handleUpdateStatus(e) {
        e.preventDefault();
        if (!this.activeOrder) return;

        const newStatus = document.getElementById("statusSelect").value;
        const notes = document.getElementById("statusNotes").value.trim();

        try {
            await apiFetch(`/laundry/orders/${this.activeOrder.id}/status`, {
                method: "POST",
                body: JSON.stringify({ status: newStatus, notes: notes || undefined })
            });

            const modalEl = document.getElementById("updateLaundryStatusModal");
            if (modalEl) {
                const modal = bootstrap.Modal.getInstance(modalEl);
                if (modal) modal.hide();
            }

            showToast(`Order status updated to '${newStatus}'!`, "success");
            this.loadStats();
            this.loadOrders();
        } catch (err) {
            console.error("Failed to update laundry status:", err);
            showToast(err.message || "Failed to update status", "danger");
        }
    }

    async billToLedger(orderId) {
        const order = this.orders.find(o => o.id === orderId);
        if (!order) return;

        if (!confirm(`Bill ₹${order.total_amount} surcharge for order ${order.order_number} directly to Financial Ledger?`)) {
            return;
        }

        try {
            const resp = await apiFetch(`/laundry/orders/${orderId}/bill-to-ledger`, {
                method: "POST",
                body: JSON.stringify({ payment_mode: "UPI", notes: "Settled via front desk cashier." })
            });

            showToast(resp.message || "Successfully billed to Financial Ledger!", "success");
            this.loadStats();
            this.loadOrders();
        } catch (err) {
            console.error("Failed to bill order to ledger:", err);
            showToast(err.message || "Failed to bill to ledger", "danger");
        }
    }

    async handleRecordLinen(e) {
        e.preventDefault();
        const customerSelect = document.getElementById("linen-customer-select");
        const selectedOpt = customerSelect.options[customerSelect.selectedIndex];

        try {
            const payload = {
                pg_id: parseInt(document.getElementById("linen-pg-select").value, 10),
                customer_id: parseInt(customerSelect.value, 10),
                room_number: selectedOpt ? selectedOpt.dataset.room : "",
                bed_number: selectedOpt ? selectedOpt.dataset.bed : "",
                cycle_date: document.getElementById("linen-date").value || undefined,
                items_issued: document.getElementById("linen-items").value,
                status: document.getElementById("linen-status").value,
                staff_handler: document.getElementById("linen-staff").value.trim() || undefined,
                notes: document.getElementById("linen-notes").value.trim() || undefined,
            };

            await apiFetch("/laundry/linen", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            const modalEl = document.getElementById("recordLinenModal");
            if (modalEl) {
                const modal = bootstrap.Modal.getInstance(modalEl);
                if (modal) modal.hide();
            }

            document.getElementById("recordLinenForm").reset();
            showToast("Linen exchange recorded successfully!", "success");
            this.loadStats();
            this.loadLinen();
        } catch (err) {
            console.error("Failed to record linen exchange:", err);
            showToast(err.message || "Failed to record linen exchange", "danger");
        }
    }

    async markLinenReplaced(linenId) {
        try {
            await apiFetch(`/laundry/linen/${linenId}/status`, {
                method: "PUT",
                body: JSON.stringify({ status: "Issued / Replaced", cleanliness_rating: 5 })
            });
            showToast("Linen exchange marked as 'Issued / Replaced'!", "success");
            this.loadStats();
            this.loadLinen();
        } catch (err) {
            console.error("Failed to update linen status:", err);
            showToast(err.message || "Failed to update linen status", "danger");
        }
    }

    async deleteOrder(orderId) {
        if (!confirm("Are you sure you want to delete this laundry batch order?")) return;
        try {
            await apiFetch(`/laundry/orders/${orderId}`, { method: "DELETE" });
            showToast("Laundry order deleted successfully", "success");
            this.loadStats();
            this.loadOrders();
        } catch (err) {
            console.error("Failed to delete laundry order:", err);
            showToast(err.message || "Failed to delete order", "danger");
        }
    }

    async deleteLinen(linenId) {
        if (!confirm("Are you sure you want to delete this linen exchange record?")) return;
        try {
            await apiFetch(`/laundry/linen/${linenId}`, { method: "DELETE" });
            showToast("Linen record deleted successfully", "success");
            this.loadStats();
            this.loadLinen();
        } catch (err) {
            console.error("Failed to delete linen record:", err);
            showToast(err.message || "Failed to delete linen record", "danger");
        }
    }

    exportCSV(type = "orders") {
        const pgId = this.filter.pg_id ? `&pg_id=${this.filter.pg_id}` : "";
        const token = Auth.getToken();
        const url = `${CONFIG.API_BASE}/laundry/export?export_type=${type}${pgId}`;
        
        fetch(url, {
            headers: { "Authorization": `Bearer ${token}` }
        })
        .then(res => res.blob())
        .then(blob => {
            const blobUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = blobUrl;
            a.download = `laundry_${type}_${new Date().toISOString().slice(0, 10)}.csv`;
            document.body.appendChild(a);
            a.click();
            a.remove();
        })
        .catch(err => {
            console.error("CSV Export failed:", err);
            showToast("Failed to download CSV export", "danger");
        });
    }

    // Helper functions
    formatDate(d) {
        if (!d) return "-";
        const dt = new Date(d);
        return isNaN(dt) ? d : dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
    }

    formatDateTime(d) {
        if (!d) return "-";
        const dt = new Date(d);
        return isNaN(dt) ? d : dt.toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
    }

    escapeHtml(str) {
        if (!str) return "";
        return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    }

    initEventListeners() {
        // Tab activate listener
        document.addEventListener("shown.bs.tab", (e) => {
            if (e.target && e.target.id === "nav-laundry-tab") {
                this.init();
            }
        });

        // Filter listeners
        const propFilter = document.getElementById("laundryPropertyFilter");
        if (propFilter) {
            propFilter.addEventListener("change", (e) => {
                this.filter.pg_id = e.target.value;
                this.loadStats();
                this.loadOrders();
                this.loadLinen();
                this.loadQuotas();
            });
        }

        const statusFilter = document.getElementById("laundryStatusFilter");
        if (statusFilter) {
            statusFilter.addEventListener("change", (e) => {
                this.filter.status = e.target.value;
                this.loadOrders();
            });
        }

        const serviceFilter = document.getElementById("laundryServiceFilter");
        if (serviceFilter) {
            serviceFilter.addEventListener("change", (e) => {
                this.filter.service_type = e.target.value;
                this.loadOrders();
            });
        }

        const searchInput = document.getElementById("laundrySearchInput");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.filter.search = e.target.value.trim();
                    this.loadOrders();
                }, 300);
            });
        }

        // Sub-tabs switcher (Batches, Linen, Quotas)
        document.querySelectorAll(".laundry-subnav-btn").forEach(btn => {
            btn.addEventListener("click", (e) => {
                document.querySelectorAll(".laundry-subnav-btn").forEach(b => b.classList.remove("active", "btn-primary", "btn-outline-primary"));
                btn.classList.add("active", "btn-primary");
                
                const view = btn.dataset.view;
                this.currentView = view;
                document.querySelectorAll(".laundry-subview").forEach(v => v.classList.add("d-none"));
                const targetView = document.getElementById(`laundry-view-${view}`);
                if (targetView) targetView.classList.remove("d-none");
            });
        });

        // Form submits
        const orderForm = document.getElementById("createLaundryOrderForm");
        if (orderForm) {
            orderForm.addEventListener("submit", (e) => this.handleCreateOrder(e));
        }

        const statusForm = document.getElementById("updateLaundryStatusForm");
        if (statusForm) {
            statusForm.addEventListener("submit", (e) => this.handleUpdateStatus(e));
        }

        const linenForm = document.getElementById("recordLinenForm");
        if (linenForm) {
            linenForm.addEventListener("submit", (e) => this.handleRecordLinen(e));
        }
    }
}

// Global instance initialization
document.addEventListener("DOMContentLoaded", () => {
    window.laundryManager = new LaundryManager();
});
