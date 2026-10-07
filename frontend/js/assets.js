/**
 * assets.js - Asset & Inventory Management Desk
 * Appliance & Furniture Tagging, Room Audits, Maintenance History & Warranty Alerts
 * Vanilla JS (ES6+) controller for PG Management System
 */

class AssetManager {
    constructor() {
        this.assets = [];
        this.stats = null;
        this.properties = [];
        this.warrantyAlerts = [];
        this.currentAuditAssetId = null;
        this.currentMaintAssetId = null;

        this.filter = {
            pg_id: "",
            category: "All",
            status: "All",
            room_number: "",
            search: ""
        };

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadStats();
        this.loadAssets();
        this.checkWarrantyAlerts();
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for assets desk:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("asset-pg-filter");
        const addPgSelect = document.getElementById("asset-add-pg");
        const editPgSelect = document.getElementById("asset-edit-pg");
        const invPgSelect = document.getElementById("inv-room-pg");

        const optionsHtml = this.properties.map(p => 
            `<option value="${p.id}">${this.escapeHtml(p.name)}</option>`
        ).join("");

        if (filterSelect) {
            filterSelect.innerHTML = `<option value="">All PG Properties</option>` + optionsHtml;
            filterSelect.value = this.filter.pg_id || "";
        }
        if (addPgSelect) {
            addPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (editPgSelect) {
            editPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (invPgSelect) {
            invPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
    }

    initEventListeners() {
        // PG Filter
        const pgFilter = document.getElementById("asset-pg-filter");
        if (pgFilter) {
            pgFilter.addEventListener("change", (e) => {
                this.filter.pg_id = e.target.value;
                this.loadStats();
                this.loadAssets();
            });
        }

        // Category Filter
        const catFilter = document.getElementById("asset-category-filter");
        if (catFilter) {
            catFilter.addEventListener("change", (e) => {
                this.filter.category = e.target.value;
                this.loadAssets();
            });
        }

        // Status Filter
        const statusFilter = document.getElementById("asset-status-filter");
        if (statusFilter) {
            statusFilter.addEventListener("change", (e) => {
                this.filter.status = e.target.value;
                this.loadAssets();
            });
        }

        // Search Input
        const searchInput = document.getElementById("asset-search-input");
        if (searchInput) {
            let timer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(timer);
                timer = setTimeout(() => {
                    this.filter.search = e.target.value.trim();
                    this.loadAssets();
                }, 300);
            });
        }

        // Refresh Desk
        const refreshBtn = document.getElementById("btnRefreshAssetsDesk");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", () => {
                this.loadStats();
                this.loadAssets();
                this.checkWarrantyAlerts();
                showToast("Asset & inventory desk refreshed", "info");
            });
        }

        // CSV Export
        const exportBtn = document.getElementById("btnExportAssetsCsv");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.exportCsv());
        }

        // Add Asset Form
        const addForm = document.getElementById("addAssetForm");
        if (addForm) {
            addForm.addEventListener("submit", (e) => this.handleAddAsset(e));
        }

        // Edit Asset Form
        const editForm = document.getElementById("editAssetForm");
        if (editForm) {
            editForm.addEventListener("submit", (e) => this.handleEditAsset(e));
        }

        // Audit Form
        const auditForm = document.getElementById("recordAssetAuditForm");
        if (auditForm) {
            auditForm.addEventListener("submit", (e) => this.handleRecordAudit(e));
        }

        // Maintenance Form
        const maintForm = document.getElementById("recordAssetMaintForm");
        if (maintForm) {
            maintForm.addEventListener("submit", (e) => this.handleRecordMaintenance(e));
        }

        // Room inventory inspection trigger
        const invInspectBtn = document.getElementById("btnInspectRoomInventory");
        if (invInspectBtn) {
            invInspectBtn.addEventListener("click", () => this.inspectRoomInventory());
        }
    }

    async loadStats() {
        try {
            const query = this.filter.pg_id ? `?pg_id=${encodeURIComponent(this.filter.pg_id)}` : "";
            const data = await apiFetch(`/assets/stats${query}`);
            this.stats = data;

            document.getElementById("asset-stat-total").textContent = data.total_assets || 0;
            document.getElementById("asset-stat-operational").textContent = data.operational_assets ?? data.operational ?? 0;
            document.getElementById("asset-stat-maintenance").textContent = data.under_maintenance || 0;
            document.getElementById("asset-stat-damaged").textContent = data.damaged_or_broken || 0;
            document.getElementById("asset-stat-value").textContent = `₹${(data.total_asset_value || 0).toLocaleString("en-IN")}`;
            document.getElementById("asset-stat-warranty-soon").textContent = data.warranty_expiring_soon || 0;

            const badge = document.getElementById("assetsWarrantyNavBadge");
            if (badge) {
                if (data.warranty_expiring_soon > 0) {
                    badge.textContent = `${data.warranty_expiring_soon} Alerts`;
                    badge.classList.remove("d-none");
                } else {
                    badge.classList.add("d-none");
                }
            }
        } catch (err) {
            console.error("Failed to load asset stats:", err);
        }
    }

    async checkWarrantyAlerts() {
        try {
            const query = this.filter.pg_id ? `?pg_id=${encodeURIComponent(this.filter.pg_id)}` : "";
            const data = await apiFetch(`/assets/warranty-alerts${query}`);
            this.warrantyAlerts = Array.isArray(data) ? data : [];
            
            const badge = document.getElementById("assetsWarrantyNavBadge");
            if (badge) {
                if (this.warrantyAlerts.length > 0) {
                    badge.textContent = `${this.warrantyAlerts.length} Expiring`;
                    badge.classList.remove("d-none");
                } else {
                    badge.classList.add("d-none");
                }
            }
        } catch (err) {
            console.error("Failed to check warranty alerts:", err);
        }
    }

    async loadAssets() {
        const tbody = document.getElementById("assetsTableBody");
        if (!tbody) return;

        tbody.innerHTML = `
            <tr>
                <td colspan="7" class="text-center py-4 text-muted">
                    <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
                    Loading asset inventory records...
                </td>
            </tr>
        `;

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.category && this.filter.category !== "All") params.append("category", this.filter.category);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.room_number) params.append("room_number", this.filter.room_number);
            if (this.filter.search) params.append("search", this.filter.search);

            const queryString = params.toString() ? `?${params.toString()}` : "";
            const data = await apiFetch(`/assets${queryString}`);
            this.assets = Array.isArray(data) ? data : [];

            if (this.assets.length === 0) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center py-5 text-muted">
                            <i class="bi bi-box-seam fs-1 text-secondary opacity-50 d-block mb-2"></i>
                            <div class="fw-semibold">No assets found matching criteria</div>
                            <small class="text-muted">Register a new room appliance, furniture or common asset above.</small>
                        </td>
                    </tr>
                `;
                return;
            }

            tbody.innerHTML = this.assets.map(asset => this.renderAssetRow(asset)).join("");
        } catch (err) {
            console.error("Failed to load assets:", err);
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-4 text-danger">
                        <i class="bi bi-exclamation-triangle-fill me-1"></i>
                        Failed to load assets: ${this.escapeHtml(err.message)}
                    </td>
                </tr>
            `;
        }
    }

    renderAssetRow(a) {
        // Category Icon & Badge
        let catIcon = "bi-box-seam";
        if (a.category === "Electrical Appliances") catIcon = "bi-lightning-charge-fill text-warning";
        else if (a.category === "Furniture") catIcon = "bi-lamp-fill text-info";
        else if (a.category === "Common Area Amenities") catIcon = "bi-tv-fill text-primary";
        else if (a.category === "Safety & Security") catIcon = "bi-shield-shaded text-danger";
        else if (a.category === "Plumbing & Fixtures") catIcon = "bi-droplet-fill text-cyan";

        // Status badge
        let statusBadge = "bg-success";
        if (a.status === "Under Maintenance") statusBadge = "bg-warning text-dark";
        else if (a.status === "Damaged") statusBadge = "bg-danger";
        else if (a.status === "Decommissioned") statusBadge = "bg-secondary";

        // Condition badge
        let condBadge = "bg-success-subtle text-success";
        if (a.condition === "Fair") condBadge = "bg-info-subtle text-info";
        else if (a.condition === "Needs Repair") condBadge = "bg-warning-subtle text-warning-emphasis";
        else if (a.condition === "Broken") condBadge = "bg-danger-subtle text-danger";

        // Warranty indicator
        let warrantyText = "No Warranty";
        let warrantyBadge = "badge bg-light text-muted border";
        if (a.warranty_expiry) {
            const expDate = new Date(a.warranty_expiry).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
            if (a.is_warranty_valid) {
                if (a.days_to_warranty_expiry <= 30) {
                    warrantyText = `<i class="bi bi-exclamation-circle-fill text-warning me-1"></i>Expiring (${a.days_to_warranty_expiry}d)`;
                    warrantyBadge = "badge bg-warning-subtle text-warning-emphasis border border-warning";
                } else {
                    warrantyText = `<i class="bi bi-shield-check text-success me-1"></i>Valid (${expDate})`;
                    warrantyBadge = "badge bg-success-subtle text-success border border-success-subtle";
                }
            } else {
                warrantyText = `<i class="bi bi-x-circle text-danger me-1"></i>Expired (${expDate})`;
                warrantyBadge = "badge bg-danger-subtle text-danger border border-danger-subtle";
            }
        }

        // Location text
        let locationText = `<span class="badge bg-secondary-subtle text-dark border"><i class="bi bi-building me-1"></i>${this.escapeHtml(a.location_type)}</span>`;
        if (a.room_number) {
            locationText = `<span class="badge bg-primary-subtle text-primary border"><i class="bi bi-door-closed me-1"></i>Room ${this.escapeHtml(a.room_number)}</span>`;
        }

        const costFormatted = a.purchase_cost ? `₹${Number(a.purchase_cost).toLocaleString("en-IN")}` : "—";
        const maintCostFormatted = a.total_maintenance_cost ? `₹${Number(a.total_maintenance_cost).toLocaleString("en-IN")}` : "₹0";

        return `
            <tr>
                <td class="ps-3">
                    <div class="d-flex align-items-center gap-2">
                        <div class="rounded-circle bg-light d-flex align-items-center justify-content-center" style="width: 36px; height: 36px;">
                            <i class="bi ${catIcon} fs-5"></i>
                        </div>
                        <div>
                            <div class="fw-bold text-dark">${this.escapeHtml(a.name)}</div>
                            <div class="small font-monospace text-primary fw-semibold">${this.escapeHtml(a.asset_tag)}</div>
                            <div class="text-muted" style="font-size: 0.72rem;">
                                ${a.brand ? this.escapeHtml(a.brand) : ""} ${a.model_number ? `(${this.escapeHtml(a.model_number)})` : ""}
                            </div>
                        </div>
                    </div>
                </td>
                <td>
                    <div class="fw-semibold text-dark small">${this.escapeHtml(a.category)}</div>
                    <div class="mt-1">${locationText}</div>
                </td>
                <td>
                    <span class="badge ${condBadge} px-2 py-1">${this.escapeHtml(a.condition)}</span>
                    <div class="text-muted mt-1" style="font-size: 0.7rem;">
                        ${a.last_inspected_at ? `Audited: ${new Date(a.last_inspected_at).toLocaleDateString("en-IN")}` : "Never audited"}
                    </div>
                </td>
                <td>
                    <span class="badge ${statusBadge} px-2 py-1">${this.escapeHtml(a.status)}</span>
                </td>
                <td>
                    <div class="small fw-semibold text-dark">${costFormatted}</div>
                    <div class="text-muted" style="font-size: 0.7rem;">Maint: ${maintCostFormatted}</div>
                </td>
                <td>
                    <span class="${warrantyBadge}">${warrantyText}</span>
                </td>
                <td class="pe-3 text-end">
                    <div class="btn-group btn-group-sm">
                        <button type="button" class="btn btn-outline-info" title="Physical Audit & Inspection" onclick="window.assetManager.openAuditModal(${a.id})">
                            <i class="bi bi-clipboard-check"></i>
                        </button>
                        <button type="button" class="btn btn-outline-warning" title="Log Service & Maintenance" onclick="window.assetManager.openMaintenanceModal(${a.id})">
                            <i class="bi bi-tools"></i>
                        </button>
                        <button type="button" class="btn btn-outline-secondary" title="Edit Asset Info" onclick="window.assetManager.openEditModal(${a.id})">
                            <i class="bi bi-pencil"></i>
                        </button>
                        <button type="button" class="btn btn-outline-danger" title="Delete Asset" onclick="window.assetManager.deleteAsset(${a.id})">
                            <i class="bi bi-trash"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }

    openAddModal() {
        const form = document.getElementById("addAssetForm");
        if (form) form.reset();

        // Default random asset tag
        const tagInput = document.getElementById("asset-add-tag");
        if (tagInput) {
            tagInput.value = `AST-${Math.floor(1000 + Math.random() * 9000)}`;
        }

        const dateInput = document.getElementById("asset-add-purchase-date");
        if (dateInput) {
            dateInput.value = new Date().toISOString().split("T")[0];
        }

        const modalEl = document.getElementById("addAssetModal");
        if (modalEl && window.bootstrap) {
            const modal = new bootstrap.Modal(modalEl);
            modal.show();
        }
    }

    async handleAddAsset(e) {
        e.preventDefault();
        const payload = {
            pg_id: parseInt(document.getElementById("asset-add-pg").value, 10),
            asset_tag: document.getElementById("asset-add-tag").value.trim(),
            name: document.getElementById("asset-add-name").value.trim(),
            category: document.getElementById("asset-add-category").value,
            location_type: document.getElementById("asset-add-location-type").value,
            room_number: document.getElementById("asset-add-room").value.trim() || null,
            brand: document.getElementById("asset-add-brand").value.trim() || null,
            model_number: document.getElementById("asset-add-model").value.trim() || null,
            serial_number: document.getElementById("asset-add-serial").value.trim() || null,
            purchase_date: document.getElementById("asset-add-purchase-date").value || null,
            purchase_cost: parseFloat(document.getElementById("asset-add-cost").value) || null,
            warranty_expiry: document.getElementById("asset-add-warranty").value || null,
            condition: document.getElementById("asset-add-condition").value,
            status: document.getElementById("asset-add-status").value,
            notes: document.getElementById("asset-add-notes").value.trim() || null
        };

        try {
            await apiFetch("/assets", {
                method: "POST",
                body: payload
            });

            showToast("Asset registered successfully", "success");
            const modalEl = document.getElementById("addAssetModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadAssets();
            this.checkWarrantyAlerts();
        } catch (err) {
            showToast(err.message || "Failed to register asset", "danger");
        }
    }

    async openEditModal(id) {
        try {
            const asset = await apiFetch(`/assets/${id}`);
            document.getElementById("asset-edit-id").value = asset.id;
            document.getElementById("asset-edit-pg").value = asset.pg_id;
            document.getElementById("asset-edit-tag").value = asset.asset_tag;
            document.getElementById("asset-edit-name").value = asset.name;
            document.getElementById("asset-edit-category").value = asset.category;
            document.getElementById("asset-edit-location-type").value = asset.location_type;
            document.getElementById("asset-edit-room").value = asset.room_number || "";
            document.getElementById("asset-edit-brand").value = asset.brand || "";
            document.getElementById("asset-edit-model").value = asset.model_number || "";
            document.getElementById("asset-edit-serial").value = asset.serial_number || "";
            document.getElementById("asset-edit-purchase-date").value = asset.purchase_date || "";
            document.getElementById("asset-edit-cost").value = asset.purchase_cost || "";
            document.getElementById("asset-edit-warranty").value = asset.warranty_expiry || "";
            document.getElementById("asset-edit-condition").value = asset.condition;
            document.getElementById("asset-edit-status").value = asset.status;
            document.getElementById("asset-edit-notes").value = asset.notes || "";

            const modalEl = document.getElementById("editAssetModal");
            if (modalEl && window.bootstrap) {
                const modal = new bootstrap.Modal(modalEl);
                modal.show();
            }
        } catch (err) {
            showToast(err.message || "Failed to fetch asset details", "danger");
        }
    }

    async handleEditAsset(e) {
        e.preventDefault();
        const id = document.getElementById("asset-edit-id").value;
        const payload = {
            pg_id: parseInt(document.getElementById("asset-edit-pg").value, 10),
            asset_tag: document.getElementById("asset-edit-tag").value.trim(),
            name: document.getElementById("asset-edit-name").value.trim(),
            category: document.getElementById("asset-edit-category").value,
            location_type: document.getElementById("asset-edit-location-type").value,
            room_number: document.getElementById("asset-edit-room").value.trim() || null,
            brand: document.getElementById("asset-edit-brand").value.trim() || null,
            model_number: document.getElementById("asset-edit-model").value.trim() || null,
            serial_number: document.getElementById("asset-edit-serial").value.trim() || null,
            purchase_date: document.getElementById("asset-edit-purchase-date").value || null,
            purchase_cost: parseFloat(document.getElementById("asset-edit-cost").value) || null,
            warranty_expiry: document.getElementById("asset-edit-warranty").value || null,
            condition: document.getElementById("asset-edit-condition").value,
            status: document.getElementById("asset-edit-status").value,
            notes: document.getElementById("asset-edit-notes").value.trim() || null
        };

        try {
            await apiFetch(`/assets/${id}`, {
                method: "PUT",
                body: payload
            });

            showToast("Asset updated successfully", "success");
            const modalEl = document.getElementById("editAssetModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadAssets();
            this.checkWarrantyAlerts();
        } catch (err) {
            showToast(err.message || "Failed to update asset", "danger");
        }
    }

    async openAuditModal(id) {
        this.currentAuditAssetId = id;
        try {
            const asset = await apiFetch(`/assets/${id}`);
            document.getElementById("audit-asset-name").textContent = asset.name;
            document.getElementById("audit-asset-tag").textContent = asset.asset_tag;
            document.getElementById("audit-asset-location").textContent = asset.room_number ? `Room ${asset.room_number}` : asset.location_type;
            document.getElementById("audit-current-condition").textContent = asset.condition;

            // Pre-select current condition
            document.getElementById("audit-condition-select").value = asset.condition;
            document.getElementById("audit-action-input").value = "";
            document.getElementById("audit-penalty-input").value = "0";
            document.getElementById("audit-notes-input").value = "";

            // Load audit history
            this.loadAuditHistory(id);

            const modalEl = document.getElementById("assetAuditModal");
            if (modalEl && window.bootstrap) {
                const modal = new bootstrap.Modal(modalEl);
                modal.show();
            }
        } catch (err) {
            showToast(err.message || "Failed to open audit modal", "danger");
        }
    }

    async loadAuditHistory(id) {
        const historyContainer = document.getElementById("auditHistoryList");
        if (!historyContainer) return;

        historyContainer.innerHTML = `<div class="text-muted small text-center py-2">Loading audit history...</div>`;

        try {
            const audits = await apiFetch(`/assets/${id}/audits`);
            if (!Array.isArray(audits) || audits.length === 0) {
                historyContainer.innerHTML = `<div class="text-muted small text-center py-3">No prior audit inspections recorded for this asset.</div>`;
                return;
            }

            historyContainer.innerHTML = audits.map(aud => `
                <div class="border-bottom py-2 small">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                        <span class="fw-bold text-dark">${new Date(aud.audit_date).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</span>
                        <span class="badge bg-secondary-subtle text-dark border">${this.escapeHtml(aud.condition_found)}</span>
                    </div>
                    <div class="text-muted" style="font-size: 0.75rem;">
                        Inspector: <strong class="text-dark">${this.escapeHtml(aud.audited_by || "Admin")}</strong>
                        ${aud.estimated_penalty > 0 ? ` • Penalty/Charge: <span class="text-danger fw-bold">₹${aud.estimated_penalty}</span>` : ""}
                    </div>
                    ${aud.action_required ? `<div class="text-primary mt-1" style="font-size: 0.75rem;"><i class="bi bi-arrow-right me-1"></i>${this.escapeHtml(aud.action_required)}</div>` : ""}
                    ${aud.notes ? `<div class="text-secondary mt-1" style="font-size: 0.72rem;">${this.escapeHtml(aud.notes)}</div>` : ""}
                </div>
            `).join("");
        } catch (err) {
            historyContainer.innerHTML = `<div class="text-danger small">Failed to load history</div>`;
        }
    }

    async handleRecordAudit(e) {
        e.preventDefault();
        if (!this.currentAuditAssetId) return;

        const payload = {
            condition_found: document.getElementById("audit-condition-select").value,
            action_required: document.getElementById("audit-action-input").value.trim() || null,
            estimated_penalty: parseFloat(document.getElementById("audit-penalty-input").value) || 0.0,
            notes: document.getElementById("audit-notes-input").value.trim() || null
        };

        try {
            await apiFetch(`/assets/${this.currentAuditAssetId}/audit`, {
                method: "POST",
                body: payload
            });

            showToast("Physical condition audit recorded successfully", "success");
            const modalEl = document.getElementById("assetAuditModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadAssets();
        } catch (err) {
            showToast(err.message || "Failed to record physical audit", "danger");
        }
    }

    async openMaintenanceModal(id) {
        this.currentMaintAssetId = id;
        try {
            const asset = await apiFetch(`/assets/${id}`);
            document.getElementById("maint-asset-name").textContent = asset.name;
            document.getElementById("maint-asset-tag").textContent = asset.asset_tag;
            document.getElementById("maint-asset-location").textContent = asset.room_number ? `Room ${asset.room_number}` : asset.location_type;

            const form = document.getElementById("recordAssetMaintForm");
            if (form) form.reset();

            const dateInput = document.getElementById("maint-service-date");
            if (dateInput) dateInput.value = new Date().toISOString().split("T")[0];

            this.loadMaintenanceHistory(id);

            const modalEl = document.getElementById("assetMaintenanceModal");
            if (modalEl && window.bootstrap) {
                const modal = new bootstrap.Modal(modalEl);
                modal.show();
            }
        } catch (err) {
            showToast(err.message || "Failed to open maintenance modal", "danger");
        }
    }

    async loadMaintenanceHistory(id) {
        const historyContainer = document.getElementById("maintHistoryList");
        if (!historyContainer) return;

        historyContainer.innerHTML = `<div class="text-muted small text-center py-2">Loading service logs...</div>`;

        try {
            const logs = await apiFetch(`/assets/${id}/maintenance`);
            if (!Array.isArray(logs) || logs.length === 0) {
                historyContainer.innerHTML = `<div class="text-muted small text-center py-3">No maintenance logs recorded for this asset yet.</div>`;
                return;
            }

            historyContainer.innerHTML = logs.map(log => `
                <div class="border-bottom py-2 small">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                        <span class="fw-bold text-dark">${this.escapeHtml(log.service_type)}</span>
                        <span class="fw-bold text-success">₹${(log.cost || 0).toLocaleString("en-IN")}</span>
                    </div>
                    <div class="text-muted" style="font-size: 0.75rem;">
                        Date: ${new Date(log.service_date).toLocaleDateString("en-IN")}
                        ${log.technician_name ? ` • Technician: ${this.escapeHtml(log.technician_name)} (${this.escapeHtml(log.technician_phone || "")})` : ""}
                    </div>
                    ${log.work_summary ? `<div class="text-secondary mt-1" style="font-size: 0.75rem;">${this.escapeHtml(log.work_summary)}</div>` : ""}
                    ${log.synced_expense_id ? `<span class="badge bg-success-subtle text-success border mt-1" style="font-size: 0.68rem;"><i class="bi bi-sync me-1"></i>Synced to Expenses (ID #${log.synced_expense_id})</span>` : ""}
                </div>
            `).join("");
        } catch (err) {
            historyContainer.innerHTML = `<div class="text-danger small">Failed to load history</div>`;
        }
    }

    async handleRecordMaintenance(e) {
        e.preventDefault();
        if (!this.currentMaintAssetId) return;

        const syncToExpenses = document.getElementById("maint-sync-expense-check").checked;
        const payload = {
            service_type: document.getElementById("maint-service-type").value,
            service_date: document.getElementById("maint-service-date").value || new Date().toISOString().split("T")[0],
            cost: parseFloat(document.getElementById("maint-cost").value) || 0.0,
            technician_name: document.getElementById("maint-technician-name").value.trim() || null,
            technician_phone: document.getElementById("maint-technician-phone").value.trim() || null,
            work_summary: document.getElementById("maint-work-summary").value.trim(),
            next_service_due: document.getElementById("maint-next-due").value || null,
            sync_to_expenses: syncToExpenses
        };

        try {
            await apiFetch(`/assets/${this.currentMaintAssetId}/maintenance?sync_to_expenses=${syncToExpenses}`, {
                method: "POST",
                body: payload
            });

            showToast("Service log recorded & expense synced", "success");
            const modalEl = document.getElementById("assetMaintenanceModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            this.loadStats();
            this.loadAssets();
        } catch (err) {
            showToast(err.message || "Failed to record maintenance", "danger");
        }
    }

    openWarrantyAlertsModal() {
        const container = document.getElementById("warrantyAlertsModalList");
        if (!container) return;

        if (this.warrantyAlerts.length === 0) {
            container.innerHTML = `
                <div class="text-center py-5 text-muted">
                    <i class="bi bi-shield-check text-success fs-1 d-block mb-2"></i>
                    <h6>All Assets Under Valid Warranty</h6>
                    <p class="small mb-0">No appliances or equipment have warranties expiring in the next 30 days.</p>
                </div>
            `;
        } else {
            container.innerHTML = `
                <div class="table-responsive">
                    <table class="table table-hover align-middle mb-0">
                        <thead class="table-light small">
                            <tr>
                                <th>Asset Tag & Name</th>
                                <th>Category & Location</th>
                                <th>Purchase Date</th>
                                <th>Warranty Expiry</th>
                                <th>Status</th>
                                <th class="text-end">Action</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${this.warrantyAlerts.map(a => `
                                <tr>
                                    <td>
                                        <div class="fw-bold text-dark">${this.escapeHtml(a.name)}</div>
                                        <div class="font-monospace small text-primary">${this.escapeHtml(a.asset_tag)}</div>
                                    </td>
                                    <td>
                                        <div class="small fw-semibold">${this.escapeHtml(a.category)}</div>
                                        <div class="text-muted small">${a.room_number ? `Room ${this.escapeHtml(a.room_number)}` : this.escapeHtml(a.location_type)}</div>
                                    </td>
                                    <td class="small text-muted">${a.purchase_date || "—"}</td>
                                    <td>
                                        <div class="small fw-bold text-danger">${a.warranty_expiry}</div>
                                        <span class="badge bg-warning-subtle text-warning-emphasis">${a.days_to_warranty_expiry} days remaining</span>
                                    </td>
                                    <td><span class="badge bg-success">${this.escapeHtml(a.status)}</span></td>
                                    <td class="text-end">
                                        <button class="btn btn-sm btn-outline-warning" onclick="bootstrap.Modal.getInstance(document.getElementById('warrantyAlertsModal')).hide(); window.assetManager.openMaintenanceModal(${a.id})">
                                            <i class="bi bi-tools me-1"></i>Service
                                        </button>
                                    </td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            `;
        }

        const modalEl = document.getElementById("warrantyAlertsModal");
        if (modalEl && window.bootstrap) {
            const modal = new bootstrap.Modal(modalEl);
            modal.show();
        }
    }

    openRoomInventoryModal() {
        const modalEl = document.getElementById("roomInventoryModal");
        if (modalEl && window.bootstrap) {
            const modal = new bootstrap.Modal(modalEl);
            modal.show();
        }
    }

    async inspectRoomInventory() {
        const pgId = document.getElementById("inv-room-pg").value;
        const roomNo = document.getElementById("inv-room-number").value.trim();
        const container = document.getElementById("inv-room-results");

        if (!roomNo) {
            showToast("Please enter a room number to inspect", "warning");
            return;
        }

        container.innerHTML = `<div class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Fetching room asset inventory...</div>`;

        try {
            const params = new URLSearchParams({ room_number: roomNo });
            if (pgId) params.append("pg_id", pgId);

            const assets = await apiFetch(`/assets/room-inventory?${params.toString()}`);
            if (!Array.isArray(assets) || assets.length === 0) {
                container.innerHTML = `
                    <div class="alert alert-info small mb-0">
                        <i class="bi bi-info-circle me-1"></i>No assets currently tagged or registered for Room <strong>${this.escapeHtml(roomNo)}</strong>.
                    </div>
                `;
                return;
            }

            container.innerHTML = `
                <div class="table-responsive">
                    <table class="table table-sm table-bordered align-middle mb-0">
                        <thead class="table-light small">
                            <tr>
                                <th>Asset Tag</th>
                                <th>Name & Item</th>
                                <th>Category</th>
                                <th>Condition</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${assets.map(a => `
                                <tr>
                                    <td class="font-monospace small fw-bold text-primary">${this.escapeHtml(a.asset_tag)}</td>
                                    <td>
                                        <div class="fw-semibold text-dark">${this.escapeHtml(a.name)}</div>
                                        <div class="text-muted" style="font-size: 0.72rem;">${a.brand || ""} ${a.model_number || ""}</div>
                                    </td>
                                    <td class="small">${this.escapeHtml(a.category)}</td>
                                    <td><span class="badge bg-secondary-subtle text-dark">${this.escapeHtml(a.condition)}</span></td>
                                    <td><span class="badge bg-success">${this.escapeHtml(a.status)}</span></td>
                                    <td>
                                        <button class="btn btn-xs btn-outline-info py-0 px-2" onclick="bootstrap.Modal.getInstance(document.getElementById('roomInventoryModal')).hide(); window.assetManager.openAuditModal(${a.id})">Audit</button>
                                    </td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            `;
        } catch (err) {
            container.innerHTML = `<div class="alert alert-danger small mb-0">${this.escapeHtml(err.message)}</div>`;
        }
    }

    async deleteAsset(id) {
        if (!confirm("Are you sure you want to delete this asset record? All maintenance logs and condition audits will be permanently removed.")) {
            return;
        }

        try {
            await apiFetch(`/assets/${id}`, {
                method: "DELETE"
            });

            showToast("Asset deleted successfully", "success");
            this.loadStats();
            this.loadAssets();
            this.checkWarrantyAlerts();
        } catch (err) {
            showToast(err.message || "Failed to delete asset", "danger");
        }
    }

    exportCsv() {
        const pgId = this.filter.pg_id || "";
        const token = localStorage.getItem(CONFIG.TOKEN_KEY);
        const url = `${CONFIG.API_BASE_URL}/assets/export${pgId ? `?pg_id=${pgId}` : ""}`;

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
                a.download = `pg_asset_inventory_${new Date().toISOString().split("T")[0]}.csv`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                showToast("Asset inventory CSV downloaded successfully", "success");
            })
            .catch(err => showToast(err.message || "Export failed", "danger"));
    }

    escapeHtml(str) {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
}

// Global instance & Lazy load
window.assetManager = new AssetManager();
document.addEventListener("DOMContentLoaded", () => {
    const tabEl = document.getElementById("nav-assets-tab");
    if (tabEl) {
        tabEl.addEventListener("shown.bs.tab", () => {
            window.assetManager.init();
        });
    }
});
