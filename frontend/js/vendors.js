/**
 * vendors.js - Vendors Directory, Maintenance Work Orders & AMC Contracts Desk
 * Milestone 26: Pure Vanilla JS (ES6+) implementation with zero build tooling.
 */

class VendorsManager {
    constructor() {
        this.vendors = [];
        this.workOrders = [];
        this.amcContracts = [];
        this.stats = null;
        this.properties = [];
        this.currentView = "work_orders"; // "work_orders", "amc", or "vendors"

        this.filter = {
            pg_id: "",
            category: "All",
            status: "All",
            priority: "All",
            search: ""
        };

        this.activeWorkOrder = null;
        this.activeAMC = null;
        this.activeVendor = null;

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadStats();
        this.loadVendors();
        this.loadWorkOrders();
        this.loadAMCContracts();
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for vendor desk:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("vendor-pg-filter");
        const woPgSelect = document.getElementById("wo-pg-id");
        const amcPgSelect = document.getElementById("amc-pg-id");
        const vPgSelect = document.getElementById("vendor-add-pg-id");

        const optionsHtml = this.properties.map(p => 
            `<option value="${p.id}">${this.escapeHtml(p.name)}</option>`
        ).join("");

        if (filterSelect) {
            filterSelect.innerHTML = `<option value="">All PG Properties</option>` + optionsHtml;
            filterSelect.value = this.filter.pg_id || "";
        }
        if (woPgSelect) {
            woPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (amcPgSelect) {
            amcPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (vPgSelect) {
            vPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
    }

    initEventListeners() {
        // PG Filter
        const pgSelect = document.getElementById("vendor-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.filter.pg_id = e.target.value;
                this.loadStats();
                this.loadVendors();
                this.loadWorkOrders();
                this.loadAMCContracts();
            });
        }

        // Sub-Desk View Switcher Buttons
        const viewWoBtn = document.getElementById("view-subdesk-workorders");
        const viewAmcBtn = document.getElementById("view-subdesk-amc");
        const viewVendorsBtn = document.getElementById("view-subdesk-vendors");

        if (viewWoBtn) {
            viewWoBtn.addEventListener("click", () => this.switchView("work_orders"));
        }
        if (viewAmcBtn) {
            viewAmcBtn.addEventListener("click", () => this.switchView("amc"));
        }
        if (viewVendorsBtn) {
            viewVendorsBtn.addEventListener("click", () => this.switchView("vendors"));
        }

        // Search Input
        const searchInput = document.getElementById("vendor-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.filter.search = e.target.value.trim();
                    if (this.currentView === "work_orders") this.loadWorkOrders();
                    else if (this.currentView === "amc") this.loadAMCContracts();
                    else this.loadVendors();
                }, 300);
            });
        }

        // Status filter pills for Work Orders
        const woStatusPills = document.querySelectorAll(".wo-status-pill");
        woStatusPills.forEach(pill => {
            pill.addEventListener("click", () => {
                woStatusPills.forEach(p => {
                    p.classList.remove("active", "btn-primary");
                    p.classList.add("btn-outline-secondary");
                });
                pill.classList.remove("btn-outline-secondary");
                pill.classList.add("active", "btn-primary");

                this.filter.status = pill.getAttribute("data-status") || "All";
                this.loadWorkOrders();
            });
        });

        // Forms
        const createVForm = document.getElementById("createVendorForm");
        if (createVForm) createVForm.addEventListener("submit", (e) => this.handleCreateVendor(e));

        const editVForm = document.getElementById("editVendorForm");
        if (editVForm) editVForm.addEventListener("submit", (e) => this.handleUpdateVendor(e));

        const createWoForm = document.getElementById("createWorkOrderForm");
        if (createWoForm) createWoForm.addEventListener("submit", (e) => this.handleCreateWorkOrder(e));

        const invoiceWoForm = document.getElementById("invoiceWorkOrderForm");
        if (invoiceWoForm) invoiceWoForm.addEventListener("submit", (e) => this.handleInvoiceWorkOrder(e));

        const createAmcForm = document.getElementById("createAMCForm");
        if (createAmcForm) createAmcForm.addEventListener("submit", (e) => this.handleCreateAMC(e));

        const serviceLogForm = document.getElementById("logAMCServiceForm");
        if (serviceLogForm) serviceLogForm.addEventListener("submit", (e) => this.handleLogAMCService(e));

        const renewAmcForm = document.getElementById("renewAMCForm");
        if (renewAmcForm) renewAmcForm.addEventListener("submit", (e) => this.handleRenewAMC(e));

        // Export CSV button
        const exportBtn = document.getElementById("exportVendorCsvBtn");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.handleExportCSV());
        }
    }

    switchView(viewName) {
        this.currentView = viewName;
        const woSubdesk = document.getElementById("workOrdersSubdesk");
        const amcSubdesk = document.getElementById("amcSubdesk");
        const vendorsSubdesk = document.getElementById("vendorsDirectorySubdesk");

        const btnWo = document.getElementById("view-subdesk-workorders");
        const btnAmc = document.getElementById("view-subdesk-amc");
        const btnV = document.getElementById("view-subdesk-vendors");

        [btnWo, btnAmc, btnV].forEach(b => {
            if (b) {
                b.classList.remove("btn-primary", "text-white");
                b.classList.add("btn-outline-secondary");
            }
        });

        if (woSubdesk) woSubdesk.classList.add("d-none");
        if (amcSubdesk) amcSubdesk.classList.add("d-none");
        if (vendorsSubdesk) vendorsSubdesk.classList.add("d-none");

        if (viewName === "work_orders") {
            if (woSubdesk) woSubdesk.classList.remove("d-none");
            if (btnWo) {
                btnWo.classList.add("btn-primary", "text-white");
                btnWo.classList.remove("btn-outline-secondary");
            }
            this.loadWorkOrders();
        } else if (viewName === "amc") {
            if (amcSubdesk) amcSubdesk.classList.remove("d-none");
            if (btnAmc) {
                btnAmc.classList.add("btn-primary", "text-white");
                btnAmc.classList.remove("btn-outline-secondary");
            }
            this.loadAMCContracts();
        } else {
            if (vendorsSubdesk) vendorsSubdesk.classList.remove("d-none");
            if (btnV) {
                btnV.classList.add("btn-primary", "text-white");
                btnV.classList.remove("btn-outline-secondary");
            }
            this.loadVendors();
        }
    }

    async loadStats() {
        try {
            const url = this.filter.pg_id ? `/vendors/stats?pg_id=${this.filter.pg_id}` : `/vendors/stats`;
            const stats = await apiFetch(url);
            this.stats = stats;
            this.renderStats(stats);
        } catch (err) {
            console.error("Failed to load vendor stats:", err);
        }
    }

    renderStats(stats) {
        if (!stats) return;
        const totalVEl = document.getElementById("stat-total-vendors");
        const activeWoEl = document.getElementById("stat-active-workorders");
        const emergWoEl = document.getElementById("stat-emergency-workorders");
        const activeAmcEl = document.getElementById("stat-active-amcs");
        const amcDueEl = document.getElementById("stat-amc-due-soon");
        const spendEl = document.getElementById("stat-maintenance-spend");
        const badgeEl = document.getElementById("vendorNavBadge");

        if (totalVEl) totalVEl.textContent = stats.total_vendors || 0;
        if (activeWoEl) activeWoEl.textContent = stats.active_work_orders || 0;
        if (emergWoEl) emergWoEl.textContent = stats.emergency_work_orders || 0;
        if (activeAmcEl) activeAmcEl.textContent = stats.active_amc_contracts || 0;
        if (amcDueEl) amcDueEl.textContent = stats.amc_services_due_soon || 0;
        if (spendEl) spendEl.textContent = `₹${(stats.total_maintenance_expenses || 0).toLocaleString('en-IN')}`;

        if (badgeEl) {
            const count = (stats.emergency_work_orders || 0) + (stats.amc_services_due_soon || 0);
            if (count > 0) {
                badgeEl.textContent = count;
                badgeEl.classList.remove("d-none");
            } else {
                badgeEl.classList.add("d-none");
            }
        }
    }

    // =========================================================================
    // WORK ORDERS LOGIC
    // =========================================================================

    async loadWorkOrders() {
        const tbody = document.getElementById("workOrdersTableBody");
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted small"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading work orders...</td></tr>`;
        }

        try {
            let params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.search) params.append("search", this.filter.search);

            const url = `/vendors/work-orders/list?${params.toString()}`;
            const orders = await apiFetch(url);
            this.workOrders = Array.isArray(orders) ? orders : [];
            this.renderWorkOrders(this.workOrders);
        } catch (err) {
            console.error("Failed to load work orders:", err);
            if (tbody) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger small">Error loading work orders.</td></tr>`;
            }
        }
    }

    renderWorkOrders(orders) {
        const tbody = document.getElementById("workOrdersTableBody");
        if (!tbody) return;

        if (orders.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <i class="bi bi-tools display-6 d-block mb-2 text-secondary opacity-50"></i>
                        No maintenance work orders found matching current filters.
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = orders.map(wo => {
            const priorityBadge = this.getPriorityBadge(wo.priority);
            const statusBadge = this.getStatusBadge(wo.status);

            const vendorDisplay = wo.vendor_name ? `
                <div class="fw-semibold text-dark">${this.escapeHtml(wo.vendor_name)}</div>
                <div class="text-muted small font-monospace"><i class="bi bi-telephone me-1"></i>${this.escapeHtml(wo.vendor_phone || "N/A")}</div>
            ` : `<span class="badge bg-secondary-subtle text-secondary border">Unassigned</span>`;

            const costDisplay = wo.status === "Invoiced & Paid" ? `
                <div class="fw-bold text-success">₹${(wo.final_cost || 0).toLocaleString('en-IN')}</div>
                <div class="text-muted small">Inv: ${this.escapeHtml(wo.invoice_number || "-")}</div>
            ` : `
                <div class="text-dark fw-semibold">Est: ₹${(wo.estimated_cost || 0).toLocaleString('en-IN')}</div>
                <div class="text-muted small">Pending Final Bill</div>
            `;

            return `
                <tr>
                    <td class="ps-3 align-middle">
                        <span class="badge bg-light text-dark border font-monospace px-2 py-1">${this.escapeHtml(wo.work_order_number)}</span>
                        <div class="text-muted small mt-1">${this.escapeHtml(wo.pg_name || "General")}</div>
                    </td>
                    <td class="align-middle">
                        <div class="fw-semibold text-dark">${this.escapeHtml(wo.title)}</div>
                        <div class="text-muted small">
                            <span class="badge bg-info-subtle text-info border me-1">${this.escapeHtml(wo.category)}</span>
                            ${wo.room_number ? `<i class="bi bi-door-open me-1"></i>${this.escapeHtml(wo.room_number)}` : ""}
                        </div>
                    </td>
                    <td class="align-middle">${priorityBadge}</td>
                    <td class="align-middle">${vendorDisplay}</td>
                    <td class="align-middle">${costDisplay}</td>
                    <td class="align-middle">${statusBadge}</td>
                    <td class="pe-3 align-middle text-end">
                        <div class="btn-group btn-group-sm">
                            ${wo.status !== "Invoiced & Paid" ? `
                                <button class="btn btn-outline-success" title="Invoice & Settle" onclick="window.vendorsManager.openInvoiceModal(${wo.id})">
                                    <i class="bi bi-cash-stack"></i>
                                </button>
                            ` : ""}
                            <button class="btn btn-outline-primary" title="Edit Order" onclick="window.vendorsManager.openEditWorkOrderModal(${wo.id})">
                                <i class="bi bi-pencil"></i>
                            </button>
                            <button class="btn btn-outline-danger" title="Delete" onclick="window.vendorsManager.deleteWorkOrder(${wo.id})">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    getPriorityBadge(priority) {
        if (!priority) return `<span class="badge bg-secondary">Medium</span>`;
        if (priority.includes("Critical") || priority.includes("Emergency")) {
            return `<span class="badge bg-danger rounded-pill px-2 py-1"><i class="bi bi-exclamation-triangle-fill me-1"></i>${this.escapeHtml(priority)}</span>`;
        }
        if (priority === "High") {
            return `<span class="badge bg-warning text-dark rounded-pill px-2 py-1"><i class="bi bi-arrow-up-circle-fill me-1"></i>High</span>`;
        }
        if (priority === "Low") {
            return `<span class="badge bg-light text-secondary border rounded-pill px-2 py-1">Low</span>`;
        }
        return `<span class="badge bg-info-subtle text-info border rounded-pill px-2 py-1">Medium</span>`;
    }

    getStatusBadge(status) {
        if (status === "Invoiced & Paid") {
            return `<span class="badge bg-success rounded-pill px-2 py-1"><i class="bi bi-check-circle-fill me-1"></i>Invoiced & Paid</span>`;
        }
        if (status === "Completed") {
            return `<span class="badge bg-primary rounded-pill px-2 py-1"><i class="bi bi-check2 me-1"></i>Completed</span>`;
        }
        if (status === "Assigned / In Progress") {
            return `<span class="badge bg-warning text-dark rounded-pill px-2 py-1"><i class="bi bi-clock-history me-1"></i>In Progress</span>`;
        }
        if (status === "Cancelled") {
            return `<span class="badge bg-secondary rounded-pill px-2 py-1">Cancelled</span>`;
        }
        return `<span class="badge bg-secondary-subtle text-secondary border rounded-pill px-2 py-1">Draft</span>`;
    }

    openCreateWorkOrderModal() {
        this.populateVendorDropdown("wo-vendor-id");
        const modal = new bootstrap.Modal(document.getElementById("createWorkOrderModal"));
        modal.show();
    }

    populateVendorDropdown(elementId) {
        const select = document.getElementById(elementId);
        if (!select) return;

        const options = this.vendors.map(v => 
            `<option value="${v.id}">${this.escapeHtml(v.name)} (${this.escapeHtml(v.category)})</option>`
        ).join("");

        select.innerHTML = `<option value="">Select Service Vendor (Optional)...</option>` + options;
    }

    async handleCreateWorkOrder(e) {
        e.preventDefault();
        const pgId = document.getElementById("wo-pg-id").value;
        const vendorIdVal = document.getElementById("wo-vendor-id").value;
        const title = document.getElementById("wo-title").value.trim();
        const category = document.getElementById("wo-category").value;
        const priority = document.getElementById("wo-priority").value;
        const roomNumber = document.getElementById("wo-room-number").value.trim();
        const estCost = parseFloat(document.getElementById("wo-estimated-cost").value) || 0.0;
        const schedDate = document.getElementById("wo-scheduled-date").value || null;
        const desc = document.getElementById("wo-description").value.trim();

        if (!pgId || !title) {
            alert("Property and Title are required.");
            return;
        }

        const payload = {
            pg_id: parseInt(pgId),
            vendor_id: vendorIdVal ? parseInt(vendorIdVal) : null,
            title,
            category,
            priority,
            room_number: roomNumber || null,
            estimated_cost: estCost,
            scheduled_date: schedDate,
            description: desc || null
        };

        try {
            await apiFetch("/vendors/work-orders", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            bootstrap.Modal.getInstance(document.getElementById("createWorkOrderModal")).hide();
            document.getElementById("createWorkOrderForm").reset();
            this.showToast("Work Order created successfully!", "success");
            this.loadStats();
            this.loadWorkOrders();
        } catch (err) {
            alert("Failed to create work order: " + (err.message || err));
        }
    }

    openInvoiceModal(workOrderId) {
        const wo = this.workOrders.find(w => w.id === workOrderId);
        if (!wo) return;

        this.activeWorkOrder = wo;
        document.getElementById("inv-wo-id").value = wo.id;
        document.getElementById("inv-wo-ref").textContent = wo.work_order_number;
        document.getElementById("inv-wo-title").textContent = wo.title;
        document.getElementById("inv-wo-vendor").textContent = wo.vendor_name || "Unassigned Contractor";
        document.getElementById("inv-wo-cost").value = wo.final_cost || wo.estimated_cost || 0.0;
        document.getElementById("inv-wo-bill-no").value = `INV-${wo.work_order_number}`;

        const modal = new bootstrap.Modal(document.getElementById("invoiceWorkOrderModal"));
        modal.show();
    }

    async handleInvoiceWorkOrder(e) {
        e.preventDefault();
        const woId = document.getElementById("inv-wo-id").value;
        const cost = parseFloat(document.getElementById("inv-wo-cost").value) || 0.0;
        const invoiceNum = document.getElementById("inv-wo-bill-no").value.trim();
        const payMode = document.getElementById("inv-wo-paymode").value;
        const autoExp = document.getElementById("inv-wo-auto-expense").checked;

        try {
            await apiFetch(`/vendors/work-orders/${woId}/invoice-and-pay`, {
                method: "POST",
                body: JSON.stringify({
                    final_cost: cost,
                    invoice_number: invoiceNum,
                    payment_mode: payMode,
                    auto_create_expense: autoExp
                })
            });

            bootstrap.Modal.getInstance(document.getElementById("invoiceWorkOrderModal")).hide();
            this.showToast("Work order invoiced and auto-synced to expense ledger!", "success");
            this.loadStats();
            this.loadWorkOrders();
        } catch (err) {
            alert("Failed to invoice work order: " + (err.message || err));
        }
    }

    async deleteWorkOrder(woId) {
        if (!confirm("Are you sure you want to delete this work order?")) return;
        try {
            await apiFetch(`/vendors/work-orders/${woId}`, { method: "DELETE" });
            this.showToast("Work order deleted successfully.", "info");
            this.loadStats();
            this.loadWorkOrders();
        } catch (err) {
            alert("Failed to delete work order: " + (err.message || err));
        }
    }

    // =========================================================================
    // AMC CONTRACTS LOGIC
    // =========================================================================

    async loadAMCContracts() {
        const tbody = document.getElementById("amcTableBody");
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted small"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading AMC contracts...</td></tr>`;
        }

        try {
            let params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.search) params.append("search", this.filter.search);

            const url = `/vendors/amc/list?${params.toString()}`;
            const contracts = await apiFetch(url);
            this.amcContracts = Array.isArray(contracts) ? contracts : [];
            this.renderAMCContracts(this.amcContracts);
        } catch (err) {
            console.error("Failed to load AMC contracts:", err);
            if (tbody) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger small">Error loading AMC contracts.</td></tr>`;
            }
        }
    }

    renderAMCContracts(contracts) {
        const tbody = document.getElementById("amcTableBody");
        if (!tbody) return;

        if (contracts.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <i class="bi bi-shield-check display-6 d-block mb-2 text-secondary opacity-50"></i>
                        No Annual Maintenance Contracts (AMC) registered yet.
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = contracts.map(amc => {
            const nextDuePill = this.getNextServicePill(amc.next_service_due, amc.days_until_next_service);
            const statusBadge = amc.status === "Active" ? `<span class="badge bg-success rounded-pill px-2 py-1">Active</span>` :
                                amc.status === "Renewed" ? `<span class="badge bg-info text-white rounded-pill px-2 py-1">Renewed</span>` :
                                `<span class="badge bg-secondary rounded-pill px-2 py-1">${this.escapeHtml(amc.status)}</span>`;

            return `
                <tr>
                    <td class="ps-3 align-middle">
                        <span class="badge bg-light text-dark border font-monospace px-2 py-1">${this.escapeHtml(amc.contract_number)}</span>
                        <div class="text-muted small mt-1">${this.escapeHtml(amc.pg_name || "General")}</div>
                    </td>
                    <td class="align-middle">
                        <div class="fw-semibold text-dark">${this.escapeHtml(amc.title)}</div>
                        <div class="text-primary small fw-semibold"><i class="bi bi-gear-fill me-1"></i>${this.escapeHtml(amc.equipment_name)}</div>
                    </td>
                    <td class="align-middle">
                        <div class="fw-semibold text-dark">${this.escapeHtml(amc.vendor_name || "N/A")}</div>
                        <div class="text-muted small font-monospace"><i class="bi bi-telephone me-1"></i>${this.escapeHtml(amc.vendor_phone || "")}</div>
                    </td>
                    <td class="align-middle">
                        <span class="badge bg-primary-subtle text-primary border">${this.escapeHtml(amc.service_frequency)}</span>
                        <div class="text-dark small fw-semibold mt-1">₹${(amc.annual_fee || 0).toLocaleString('en-IN')}/yr</div>
                    </td>
                    <td class="align-middle">${nextDuePill}</td>
                    <td class="align-middle">${statusBadge}</td>
                    <td class="pe-3 align-middle text-end">
                        <div class="btn-group btn-group-sm">
                            <button class="btn btn-outline-success" title="Log Service Visit" onclick="window.vendorsManager.openLogServiceModal(${amc.id})">
                                <i class="bi bi-clipboard-check"></i>
                            </button>
                            <button class="btn btn-outline-primary" title="1-Click Renew" onclick="window.vendorsManager.openRenewAMCModal(${amc.id})">
                                <i class="bi bi-arrow-repeat"></i>
                            </button>
                            <button class="btn btn-outline-secondary" title="View Service History" onclick="window.vendorsManager.openServiceHistoryModal(${amc.id})">
                                <i class="bi bi-clock-history"></i>
                            </button>
                            <button class="btn btn-outline-danger" title="Delete" onclick="window.vendorsManager.deleteAMC(${amc.id})">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    getNextServicePill(nextDue, daysLeft) {
        if (!nextDue) return `<span class="badge bg-light text-muted border">Not Scheduled</span>`;
        if (daysLeft < 0) {
            return `<span class="badge bg-danger rounded-pill px-2 py-1"><i class="bi bi-exclamation-circle me-1"></i>Overdue (${Math.abs(daysLeft)}d ago)</span><div class="text-muted small mt-1 font-monospace">${nextDue}</div>`;
        }
        if (daysLeft <= 14) {
            return `<span class="badge bg-warning text-dark rounded-pill px-2 py-1"><i class="bi bi-alarm me-1"></i>Due in ${daysLeft} days</span><div class="text-muted small mt-1 font-monospace">${nextDue}</div>`;
        }
        return `<span class="badge bg-success-subtle text-success border rounded-pill px-2 py-1"><i class="bi bi-calendar-check me-1"></i>In ${daysLeft} days</span><div class="text-muted small mt-1 font-monospace">${nextDue}</div>`;
    }

    openCreateAMCModal() {
        this.populateVendorDropdown("amc-vendor-id");
        const modal = new bootstrap.Modal(document.getElementById("createAMCModal"));
        modal.show();
    }

    async handleCreateAMC(e) {
        e.preventDefault();
        const pgId = document.getElementById("amc-pg-id").value;
        const vendorId = document.getElementById("amc-vendor-id").value;
        const title = document.getElementById("amc-title").value.trim();
        const equipment = document.getElementById("amc-equipment").value.trim();
        const startDate = document.getElementById("amc-start-date").value;
        const endDate = document.getElementById("amc-end-date").value;
        const freq = document.getElementById("amc-frequency").value;
        const fee = parseFloat(document.getElementById("amc-annual-fee").value) || 0.0;
        const scope = document.getElementById("amc-scope").value.trim();
        const autoExp = document.getElementById("amc-record-expense").checked;

        if (!pgId || !vendorId || !title || !equipment || !startDate || !endDate) {
            alert("Please fill all mandatory AMC contract fields.");
            return;
        }

        const payload = {
            pg_id: parseInt(pgId),
            vendor_id: parseInt(vendorId),
            title,
            equipment_name: equipment,
            start_date: startDate,
            end_date: endDate,
            service_frequency: freq,
            annual_fee: fee,
            service_scope: scope || null,
            record_initial_expense: autoExp
        };

        try {
            await apiFetch("/vendors/amc", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            bootstrap.Modal.getInstance(document.getElementById("createAMCModal")).hide();
            document.getElementById("createAMCForm").reset();
            this.showToast("AMC Contract registered successfully!", "success");
            this.loadStats();
            this.loadAMCContracts();
        } catch (err) {
            alert("Failed to register AMC contract: " + (err.message || err));
        }
    }

    openLogServiceModal(amcId) {
        const amc = this.amcContracts.find(a => a.id === amcId);
        if (!amc) return;

        this.activeAMC = amc;
        document.getElementById("log-amc-id").value = amc.id;
        document.getElementById("log-amc-title").textContent = amc.title;
        document.getElementById("log-amc-equipment").textContent = amc.equipment_name;
        document.getElementById("log-amc-vendor").textContent = amc.vendor_name || "N/A";
        document.getElementById("log-service-date").value = new Date().toISOString().split("T")[0];

        const modal = new bootstrap.Modal(document.getElementById("logAMCServiceModal"));
        modal.show();
    }

    async handleLogAMCService(e) {
        e.preventDefault();
        const amcId = document.getElementById("log-amc-id").value;
        const sDate = document.getElementById("log-service-date").value;
        const techName = document.getElementById("log-tech-name").value.trim();
        const summary = document.getElementById("log-work-summary").value.trim();
        const parts = document.getElementById("log-parts-replaced").value.trim();
        const charges = parseFloat(document.getElementById("log-extra-charges").value) || 0.0;
        const nextDays = parseInt(document.getElementById("log-next-days").value) || 30;

        if (!sDate || !summary) {
            alert("Service date and work summary are required.");
            return;
        }

        const payload = {
            service_date: sDate,
            technician_name: techName || null,
            work_summary: summary,
            parts_replaced: parts || null,
            additional_charges: charges,
            update_next_service_due_days: nextDays
        };

        try {
            await apiFetch(`/vendors/amc/${amcId}/service-logs`, {
                method: "POST",
                body: JSON.stringify(payload)
            });

            bootstrap.Modal.getInstance(document.getElementById("logAMCServiceModal")).hide();
            document.getElementById("logAMCServiceForm").reset();
            this.showToast("Service visit recorded and next cycle scheduled!", "success");
            this.loadStats();
            this.loadAMCContracts();
        } catch (err) {
            alert("Failed to record service log: " + (err.message || err));
        }
    }

    openRenewAMCModal(amcId) {
        const amc = this.amcContracts.find(a => a.id === amcId);
        if (!amc) return;

        this.activeAMC = amc;
        document.getElementById("renew-amc-id").value = amc.id;
        document.getElementById("renew-amc-title").textContent = amc.title;
        document.getElementById("renew-amc-equipment").textContent = amc.equipment_name;
        document.getElementById("renew-amc-fee").value = amc.annual_fee || 0;

        // Auto default start date = end date + 1 day
        const oldEnd = new Date(amc.end_date);
        oldEnd.setDate(oldEnd.getDate() + 1);
        document.getElementById("renew-amc-start-date").value = oldEnd.toISOString().split("T")[0];

        const newEnd = new Date(oldEnd);
        newEnd.setFullYear(newEnd.getFullYear() + 1);
        document.getElementById("renew-amc-end-date").value = newEnd.toISOString().split("T")[0];

        const modal = new bootstrap.Modal(document.getElementById("renewAMCModal"));
        modal.show();
    }

    async handleRenewAMC(e) {
        e.preventDefault();
        const amcId = document.getElementById("renew-amc-id").value;
        const sDate = document.getElementById("renew-amc-start-date").value;
        const eDate = document.getElementById("renew-amc-end-date").value;
        const fee = parseFloat(document.getElementById("renew-amc-fee").value) || 0.0;
        const notes = document.getElementById("renew-amc-notes").value.trim();

        try {
            await apiFetch(`/vendors/amc/${amcId}/renew`, {
                method: "POST",
                body: JSON.stringify({
                    new_start_date: sDate,
                    new_end_date: eDate,
                    annual_fee: fee,
                    notes: notes || null
                })
            });

            bootstrap.Modal.getInstance(document.getElementById("renewAMCModal")).hide();
            this.showToast("AMC Contract extended with 1-click renewal!", "success");
            this.loadStats();
            this.loadAMCContracts();
        } catch (err) {
            alert("Failed to renew AMC: " + (err.message || err));
        }
    }

    openServiceHistoryModal(amcId) {
        const amc = this.amcContracts.find(a => a.id === amcId);
        if (!amc) return;

        document.getElementById("history-amc-title").textContent = `${amc.title} (${amc.equipment_name})`;
        const container = document.getElementById("amcServiceHistoryList");

        if (!amc.service_logs || amc.service_logs.length === 0) {
            container.innerHTML = `<div class="p-4 text-center text-muted">No maintenance service visits logged yet for this contract.</div>`;
        } else {
            container.innerHTML = amc.service_logs.map(log => `
                <div class="list-group-item p-3">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                        <span class="fw-bold text-dark"><i class="bi bi-calendar-event me-1 text-primary"></i>${log.service_date}</span>
                        ${log.additional_charges > 0 ? `<span class="badge bg-warning text-dark">Extra: ₹${log.additional_charges}</span>` : `<span class="badge bg-success-subtle text-success">Routine Visit</span>`}
                    </div>
                    <div class="text-dark small mb-1">${this.escapeHtml(log.work_summary)}</div>
                    ${log.parts_replaced ? `<div class="text-muted small"><i class="bi bi-wrench me-1"></i>Replaced: <strong>${this.escapeHtml(log.parts_replaced)}</strong></div>` : ""}
                    <div class="text-muted small mt-1 d-flex justify-content-between">
                        <span>Technician: ${this.escapeHtml(log.technician_name || "Field Engineer")}</span>
                        <span>Signoff: ${this.escapeHtml(log.supervisor_signoff || "Verified")}</span>
                    </div>
                </div>
            `).join("");
        }

        const modal = new bootstrap.Modal(document.getElementById("amcServiceHistoryModal"));
        modal.show();
    }

    async deleteAMC(amcId) {
        if (!confirm("Are you sure you want to delete this AMC contract?")) return;
        try {
            await apiFetch(`/vendors/amc/${amcId}`, { method: "DELETE" });
            this.showToast("AMC contract deleted successfully.", "info");
            this.loadStats();
            this.loadAMCContracts();
        } catch (err) {
            alert("Failed to delete AMC contract: " + (err.message || err));
        }
    }

    // =========================================================================
    // VENDOR DIRECTORY LOGIC
    // =========================================================================

    async loadVendors() {
        const grid = document.getElementById("vendorsDirectoryGrid");
        if (grid) {
            grid.innerHTML = `<div class="col-12 text-center py-5 text-muted"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading contractor directory...</div>`;
        }

        try {
            let params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.category && this.filter.category !== "All") params.append("category", this.filter.category);
            if (this.filter.search) params.append("search", this.filter.search);

            const url = `/vendors?${params.toString()}`;
            const data = await apiFetch(url);
            this.vendors = Array.isArray(data) ? data : [];
            this.renderVendors(this.vendors);
        } catch (err) {
            console.error("Failed to load vendors:", err);
            if (grid) {
                grid.innerHTML = `<div class="col-12 text-center py-5 text-danger">Error loading vendor directory.</div>`;
            }
        }
    }

    renderVendors(vendors) {
        const grid = document.getElementById("vendorsDirectoryGrid");
        if (!grid) return;

        if (vendors.length === 0) {
            grid.innerHTML = `
                <div class="col-12 text-center py-5 text-muted">
                    <i class="bi bi-people display-6 d-block mb-2 text-secondary opacity-50"></i>
                    No vendors or service contractors found. Click "Register New Vendor" to add one.
                </div>
            `;
            return;
        }

        grid.innerHTML = vendors.map(v => {
            const catIcon = this.getCategoryIcon(v.category);
            const stars = "★".repeat(Math.round(v.rating || 5)) + "☆".repeat(5 - Math.round(v.rating || 5));

            return `
                <div class="col-md-6 col-lg-4 mb-4">
                    <div class="card h-100 border-0 shadow-sm rounded-4 p-3 vendor-card">
                        <div class="d-flex justify-content-between align-items-start mb-2">
                            <div class="d-flex align-items-center gap-2">
                                <div class="rounded-3 p-2 bg-primary-subtle text-primary">
                                    <i class="bi ${catIcon} fs-5"></i>
                                </div>
                                <div>
                                    <h6 class="fw-bold mb-0 text-dark">${this.escapeHtml(v.name)}</h6>
                                    <span class="badge bg-light text-secondary border small">${this.escapeHtml(v.category)}</span>
                                </div>
                            </div>
                            <span class="badge bg-success-subtle text-success border rounded-pill px-2 py-1">${this.escapeHtml(v.status)}</span>
                        </div>

                        <div class="small text-muted mb-2">
                            <div><i class="bi bi-person me-1"></i>Contact: <strong class="text-dark">${this.escapeHtml(v.contact_person || "Operations Desk")}</strong></div>
                            <div><i class="bi bi-telephone me-1"></i>Phone: <a href="tel:${v.phone}" class="text-decoration-none fw-semibold font-monospace">${this.escapeHtml(v.phone)}</a></div>
                            ${v.email ? `<div><i class="bi bi-envelope me-1"></i>Email: ${this.escapeHtml(v.email)}</div>` : ""}
                            ${v.gstin ? `<div><i class="bi bi-file-earmark-text me-1"></i>GSTIN: <span class="font-monospace">${this.escapeHtml(v.gstin)}</span></div>` : ""}
                        </div>

                        <div class="d-flex justify-content-between align-items-center mt-auto pt-2 border-top">
                            <div class="text-warning small" title="Rating: ${v.rating}/5">
                                ${stars} <span class="text-muted ms-1">(${v.rating})</span>
                            </div>
                            <div class="btn-group btn-group-sm">
                                <button class="btn btn-outline-primary" title="Edit Vendor" onclick="window.vendorsManager.openEditVendorModal(${v.id})">
                                    <i class="bi bi-pencil"></i>
                                </button>
                                <button class="btn btn-outline-danger" title="Delete Vendor" onclick="window.vendorsManager.deleteVendor(${v.id})">
                                    <i class="bi bi-trash"></i>
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            `;
        }).join("");
    }

    getCategoryIcon(category) {
        if (!category) return "bi-tools";
        if (category.includes("Lift") || category.includes("Elevator")) return "bi-arrow-up-down";
        if (category.includes("AC") || category.includes("HVAC")) return "bi-snow";
        if (category.includes("Plumbing")) return "bi-droplet-fill";
        if (category.includes("Electrical")) return "bi-lightning-charge-fill";
        if (category.includes("RO") || category.includes("Water")) return "bi-water";
        if (category.includes("Pest")) return "bi-shield-shaded";
        if (category.includes("Fire")) return "bi-fire";
        return "bi-tools";
    }

    openCreateVendorModal() {
        const modal = new bootstrap.Modal(document.getElementById("createVendorModal"));
        modal.show();
    }

    async handleCreateVendor(e) {
        e.preventDefault();
        const pgId = document.getElementById("vendor-add-pg-id").value;
        const name = document.getElementById("vendor-add-name").value.trim();
        const category = document.getElementById("vendor-add-category").value;
        const contactPerson = document.getElementById("vendor-add-contact").value.trim();
        const phone = document.getElementById("vendor-add-phone").value.trim();
        const email = document.getElementById("vendor-add-email").value.trim();
        const gstin = document.getElementById("vendor-add-gstin").value.trim();
        const bank = document.getElementById("vendor-add-bank").value.trim();
        const address = document.getElementById("vendor-add-address").value.trim();
        const rating = parseFloat(document.getElementById("vendor-add-rating").value) || 5.0;

        if (!pgId || !name || !phone) {
            alert("Property, Business Name, and Phone are required.");
            return;
        }

        const payload = {
            pg_id: parseInt(pgId),
            name,
            category,
            contact_person: contactPerson || null,
            phone,
            email: email || null,
            gstin: gstin || null,
            bank_details: bank || null,
            address: address || null,
            rating,
            status: "Active"
        };

        try {
            await apiFetch("/vendors", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            bootstrap.Modal.getInstance(document.getElementById("createVendorModal")).hide();
            document.getElementById("createVendorForm").reset();
            this.showToast("Vendor registered successfully!", "success");
            this.loadStats();
            this.loadVendors();
        } catch (err) {
            alert("Failed to create vendor: " + (err.message || err));
        }
    }

    openEditVendorModal(vId) {
        const v = this.vendors.find(item => item.id === vId);
        if (!v) return;

        this.activeVendor = v;
        document.getElementById("edit-v-id").value = v.id;
        document.getElementById("edit-v-name").value = v.name;
        document.getElementById("edit-v-category").value = v.category;
        document.getElementById("edit-v-contact").value = v.contact_person || "";
        document.getElementById("edit-v-phone").value = v.phone;
        document.getElementById("edit-v-email").value = v.email || "";
        document.getElementById("edit-v-gstin").value = v.gstin || "";
        document.getElementById("edit-v-bank").value = v.bank_details || "";
        document.getElementById("edit-v-rating").value = v.rating || 5.0;
        document.getElementById("edit-v-status").value = v.status || "Active";

        const modal = new bootstrap.Modal(document.getElementById("editVendorModal"));
        modal.show();
    }

    async handleUpdateVendor(e) {
        e.preventDefault();
        const vId = document.getElementById("edit-v-id").value;
        const name = document.getElementById("edit-v-name").value.trim();
        const category = document.getElementById("edit-v-category").value;
        const contactPerson = document.getElementById("edit-v-contact").value.trim();
        const phone = document.getElementById("edit-v-phone").value.trim();
        const email = document.getElementById("edit-v-email").value.trim();
        const gstin = document.getElementById("edit-v-gstin").value.trim();
        const bank = document.getElementById("edit-v-bank").value.trim();
        const rating = parseFloat(document.getElementById("edit-v-rating").value) || 5.0;
        const status = document.getElementById("edit-v-status").value;

        try {
            await apiFetch(`/vendors/${vId}`, {
                method: "PUT",
                body: JSON.stringify({
                    name,
                    category,
                    contact_person: contactPerson || null,
                    phone,
                    email: email || null,
                    gstin: gstin || null,
                    bank_details: bank || null,
                    rating,
                    status
                })
            });

            bootstrap.Modal.getInstance(document.getElementById("editVendorModal")).hide();
            this.showToast("Vendor updated successfully!", "success");
            this.loadStats();
            this.loadVendors();
        } catch (err) {
            alert("Failed to update vendor: " + (err.message || err));
        }
    }

    async deleteVendor(vId) {
        if (!confirm("Are you sure you want to delete this vendor? This will also remove linked work orders.")) return;
        try {
            await apiFetch(`/vendors/${vId}`, { method: "DELETE" });
            this.showToast("Vendor deleted successfully.", "info");
            this.loadStats();
            this.loadVendors();
        } catch (err) {
            alert("Failed to delete vendor: " + (err.message || err));
        }
    }

    handleExportCSV() {
        const type = this.currentView === "amc" ? "amc" :
                     this.currentView === "vendors" ? "vendors" : "work_orders";
        const pgParam = this.filter.pg_id ? `&pg_id=${this.filter.pg_id}` : "";
        window.open(`${API_BASE_URL}/vendors/export?export_type=${type}${pgParam}`, "_blank");
    }

    showToast(message, type = "success") {
        if (typeof showToast === "function") {
            showToast(message, type);
        } else {
            alert(message);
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

// Global initialization
document.addEventListener("DOMContentLoaded", () => {
    window.vendorsManager = new VendorsManager();
    const vendorTab = document.getElementById("nav-vendors-tab");
    if (vendorTab) {
        vendorTab.addEventListener("shown.bs.tab", () => {
            window.vendorsManager.init();
        });
    }
});
