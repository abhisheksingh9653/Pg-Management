/**
 * access_control.js - Biometric, RFID Keycard & Smart Turnstile Access Control Desk
 * Milestone 27: Pure Vanilla JS (ES6+) implementation with zero build tooling.
 */

class AccessControlManager {
    constructor() {
        this.devices = [];
        this.credentials = [];
        this.logs = [];
        this.stats = null;
        this.properties = [];
        this.residents = [];
        this.staffMembers = [];
        this.currentView = "devices"; // "devices", "credentials", "logs", or "simulator"

        this.filter = {
            pg_id: "",
            status: "All",
            type: "All",
            search: ""
        };

        this.activeDevice = null;
        this.activeCredential = null;

        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadResidentsAndStaff();
        this.loadStats();
        this.loadDevices();
        this.loadCredentials();
        this.loadLogs();
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for access control desk:", err);
        }
    }

    async loadResidentsAndStaff() {
        try {
            const [custData, staffData] = await Promise.all([
                apiFetch("/customers").catch(() => []),
                apiFetch("/staff").catch(() => [])
            ]);
            this.residents = Array.isArray(custData) ? custData : (custData.items || []);
            this.staffMembers = Array.isArray(staffData) ? staffData : (staffData.items || []);
            this.populateAssignmentDropdowns();
        } catch (err) {
            console.error("Failed to load residents/staff for credential assignment:", err);
        }
    }

    populatePropertyDropdowns() {
        const filterSelect = document.getElementById("access-pg-filter");
        const devPgSelect = document.getElementById("dev-pg-id");
        const credPgSelect = document.getElementById("cred-pg-id");
        const simPgSelect = document.getElementById("sim-pg-filter");

        const optionsHtml = this.properties.map(p => 
            `<option value="${p.id}">${this.escapeHtml(p.name)}</option>`
        ).join("");

        if (filterSelect) {
            filterSelect.innerHTML = `<option value="">All PG Properties</option>` + optionsHtml;
            filterSelect.value = this.filter.pg_id || "";
        }
        if (devPgSelect) {
            devPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (credPgSelect) {
            credPgSelect.innerHTML = `<option value="">Select Property...</option>` + optionsHtml;
        }
        if (simPgSelect) {
            simPgSelect.innerHTML = `<option value="">Filter Devices by Property...</option>` + optionsHtml;
        }
    }

    populateAssignmentDropdowns() {
        const custSelect = document.getElementById("cred-customer-id");
        const staffSelect = document.getElementById("cred-staff-id");

        if (custSelect) {
            custSelect.innerHTML = `<option value="">-- None (Unassigned / Guest) --</option>` +
                this.residents.map(r => `<option value="${r.id}">${this.escapeHtml(r.name)} (Room ${this.escapeHtml(r.room_no || 'N/A')})</option>`).join("");
        }

        if (staffSelect) {
            staffSelect.innerHTML = `<option value="">-- None (Resident Card) --</option>` +
                this.staffMembers.map(s => `<option value="${s.id}">${this.escapeHtml(s.name)} (${this.escapeHtml(s.role || 'Staff')})</option>`).join("");
        }
    }

    initEventListeners() {
        // PG Filter
        const pgSelect = document.getElementById("access-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.filter.pg_id = e.target.value;
                this.loadStats();
                this.loadDevices();
                this.loadCredentials();
                this.loadLogs();
            });
        }

        // Sub-Desk View Switcher Buttons
        const viewDevicesBtn = document.getElementById("view-subdesk-devices");
        const viewCredsBtn = document.getElementById("view-subdesk-credentials");
        const viewLogsBtn = document.getElementById("view-subdesk-logs");
        const viewSimBtn = document.getElementById("view-subdesk-simulator");

        if (viewDevicesBtn) {
            viewDevicesBtn.addEventListener("click", () => this.switchView("devices"));
        }
        if (viewCredsBtn) {
            viewCredsBtn.addEventListener("click", () => this.switchView("credentials"));
        }
        if (viewLogsBtn) {
            viewLogsBtn.addEventListener("click", () => this.switchView("logs"));
        }
        if (viewSimBtn) {
            viewSimBtn.addEventListener("click", () => this.switchView("simulator"));
        }

        // Status filter
        const statusSelect = document.getElementById("access-status-filter");
        if (statusSelect) {
            statusSelect.addEventListener("change", (e) => {
                this.filter.status = e.target.value;
                if (this.currentView === "devices") this.loadDevices();
                else if (this.currentView === "credentials") this.loadCredentials();
                else if (this.currentView === "logs") this.loadLogs();
            });
        }

        // Search Input
        const searchInput = document.getElementById("access-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.filter.search = e.target.value;
                    if (this.currentView === "devices") this.loadDevices();
                    else if (this.currentView === "credentials") this.loadCredentials();
                    else if (this.currentView === "logs") this.loadLogs();
                }, 350);
            });
        }

        // Device form submission
        const devForm = document.getElementById("create-device-form");
        if (devForm) {
            devForm.addEventListener("submit", (e) => this.handleSaveDevice(e));
        }

        // Credential form submission
        const credForm = document.getElementById("create-credential-form");
        if (credForm) {
            credForm.addEventListener("submit", (e) => this.handleSaveCredential(e));
        }

        // Emergency Override form
        const overrideForm = document.getElementById("emergency-override-form");
        if (overrideForm) {
            overrideForm.addEventListener("submit", (e) => this.handleEmergencyOverride(e));
        }

        // Hardware Simulator form
        const simForm = document.getElementById("simulator-punch-form");
        if (simForm) {
            simForm.addEventListener("submit", (e) => this.handleSimulatePunch(e));
        }

        // CSV Export buttons
        const exportLogsBtn = document.getElementById("access-export-logs-btn");
        if (exportLogsBtn) {
            exportLogsBtn.addEventListener("click", () => this.exportCsv("logs"));
        }
        const exportDevicesBtn = document.getElementById("access-export-devices-btn");
        if (exportDevicesBtn) {
            exportDevicesBtn.addEventListener("click", () => this.exportCsv("devices"));
        }
        const exportCredsBtn = document.getElementById("access-export-creds-btn");
        if (exportCredsBtn) {
            exportCredsBtn.addEventListener("click", () => this.exportCsv("credentials"));
        }
    }

    switchView(view) {
        this.currentView = view;

        const subdesks = ["devices", "credentials", "logs", "simulator"];
        subdesks.forEach(sd => {
            const el = document.getElementById(`subdesk-access-${sd}`);
            const btn = document.getElementById(`view-subdesk-${sd}`);
            if (el) {
                if (sd === view) {
                    el.classList.remove("d-none");
                } else {
                    el.classList.add("d-none");
                }
            }
            if (btn) {
                if (sd === view) {
                    btn.classList.add("btn-primary");
                    btn.classList.remove("btn-outline-primary");
                } else {
                    btn.classList.remove("btn-primary");
                    btn.classList.add("btn-outline-primary");
                }
            }
        });

        if (view === "devices") this.loadDevices();
        else if (view === "credentials") this.loadCredentials();
        else if (view === "logs") this.loadLogs();
        else if (view === "simulator") this.prepareSimulator();
    }

    async loadStats() {
        try {
            let url = "/access-control/stats";
            if (this.filter.pg_id) {
                url += `?pg_id=${encodeURIComponent(this.filter.pg_id)}`;
            }
            const data = await apiFetch(url);
            this.stats = data;
            this.renderStatsRibbon();
        } catch (err) {
            console.error("Failed to load access control stats:", err);
        }
    }

    renderStatsRibbon() {
        if (!this.stats) return;

        const s = this.stats;
        this.setText("stat-total-devices", s.total_devices ?? 0);
        this.setText("stat-online-devices", s.online_devices ?? 0);
        this.setText("stat-active-credentials", s.active_credentials ?? 0);
        this.setText("stat-today-punches", s.today_punches ?? 0);
        this.setText("stat-today-entries", s.today_entries ?? 0);
        this.setText("stat-today-exits", s.today_exits ?? 0);
        this.setText("stat-security-alerts", s.security_alerts ?? 0);
        this.setText("stat-curfew-lockouts", s.curfew_lockouts_today ?? 0);

        // Sidebar badge
        const badge = document.getElementById("accessNavBadge");
        if (badge) {
            badge.textContent = s.online_devices ?? 0;
            badge.className = (s.security_alerts > 0) ? "badge bg-danger ms-auto" : "badge bg-info ms-auto";
        }
    }

    async loadDevices() {
        const tableBody = document.getElementById("access-devices-table-body");
        if (!tableBody) return;

        tableBody.innerHTML = `<tr><td colspan="8" class="text-center py-4"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading access terminals...</td></tr>`;

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.search) params.append("search", this.filter.search);

            const queryString = params.toString();
            const url = `/access-control/devices${queryString ? `?${queryString}` : ""}`;
            this.devices = await apiFetch(url);
            this.renderDevicesTable();
            this.populateSimulatorDeviceDropdown();
        } catch (err) {
            console.error("Error loading devices:", err);
            tableBody.innerHTML = `<tr><td colspan="8" class="text-center text-danger py-4">Failed to load devices: ${this.escapeHtml(err.message || 'Error')}</td></tr>`;
        }
    }

    renderDevicesTable() {
        const tableBody = document.getElementById("access-devices-table-body");
        if (!tableBody) return;

        if (!this.devices || this.devices.length === 0) {
            tableBody.innerHTML = `<tr><td colspan="8" class="text-center text-muted py-4">No access devices registered matching this filter.</td></tr>`;
            return;
        }

        tableBody.innerHTML = this.devices.map(d => {
            const statusBadge = d.status === "Online"
                ? `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-circle-fill me-1 small"></i>Online</span>`
                : (d.status === "Offline" 
                    ? `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-x-circle me-1"></i>Offline</span>`
                    : `<span class="badge bg-warning-subtle text-warning border border-warning-subtle"><i class="bi bi-wrench me-1"></i>Maintenance</span>`);

            let overrideBadge = "";
            if (d.emergency_override === "Lockdown") {
                overrideBadge = `<span class="badge bg-danger animate-pulse"><i class="bi bi-shield-lock-fill me-1"></i>LOCKDOWN</span>`;
            } else if (d.emergency_override === "Fire Safety Free Exit") {
                overrideBadge = `<span class="badge bg-warning text-dark"><i class="bi bi-fire me-1"></i>FREE EXIT</span>`;
            } else {
                overrideBadge = `<span class="badge bg-secondary-subtle text-secondary">Normal</span>`;
            }

            const curfewBadge = d.curfew_lockout_enabled
                ? `<span class="badge bg-purple-subtle text-purple border" title="${d.curfew_start_time} - ${d.curfew_end_time}"><i class="bi bi-moon-stars me-1"></i>${d.curfew_start_time}-${d.curfew_end_time}</span>`
                : `<span class="badge bg-light text-muted">Disabled</span>`;

            return `
                <tr>
                    <td>
                        <span class="badge bg-dark font-monospace">${this.escapeHtml(d.device_code)}</span>
                    </td>
                    <td>
                        <div class="fw-bold text-dark">${this.escapeHtml(d.device_name)}</div>
                        <small class="text-muted"><i class="bi bi-geo-alt me-1"></i>${this.escapeHtml(d.location)}</small>
                    </td>
                    <td>
                        <span class="badge bg-info-subtle text-info border">${this.escapeHtml(d.device_type)}</span>
                        <div class="small text-muted">${this.escapeHtml(d.direction_mode)}</div>
                    </td>
                    <td>
                        <span class="small font-monospace text-secondary">${this.escapeHtml(d.ip_address || 'DHCP')}</span>
                    </td>
                    <td>${statusBadge}</td>
                    <td>${curfewBadge}</td>
                    <td>${overrideBadge}</td>
                    <td class="text-end text-nowrap">
                        <button class="btn btn-sm btn-outline-primary me-1" onclick="accessControlMgr.openEditDeviceModal(${d.id})" title="Edit Device">
                            <i class="bi bi-pencil"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-warning me-1" onclick="accessControlMgr.openDeviceOverrideModal(${d.id})" title="Emergency Override">
                            <i class="bi bi-shield-exclamation"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-danger" onclick="accessControlMgr.confirmDeleteDevice(${d.id})" title="Delete Terminal">
                            <i class="bi bi-trash"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join("");
    }

    async loadCredentials() {
        const tableBody = document.getElementById("access-credentials-table-body");
        if (!tableBody) return;

        tableBody.innerHTML = `<tr><td colspan="8" class="text-center py-4"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading credentials registry...</td></tr>`;

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("status", this.filter.status);
            if (this.filter.search) params.append("search", this.filter.search);

            const queryString = params.toString();
            const url = `/access-control/credentials${queryString ? `?${queryString}` : ""}`;
            this.credentials = await apiFetch(url);
            this.renderCredentialsTable();
            this.populateSimulatorCardPresets();
        } catch (err) {
            console.error("Error loading credentials:", err);
            tableBody.innerHTML = `<tr><td colspan="8" class="text-center text-danger py-4">Failed to load credentials: ${this.escapeHtml(err.message || 'Error')}</td></tr>`;
        }
    }

    renderCredentialsTable() {
        const tableBody = document.getElementById("access-credentials-table-body");
        if (!tableBody) return;

        if (!this.credentials || this.credentials.length === 0) {
            tableBody.innerHTML = `<tr><td colspan="8" class="text-center text-muted py-4">No access credentials found matching filter.</td></tr>`;
            return;
        }

        tableBody.innerHTML = this.credentials.map(c => {
            let statusBadge = "";
            if (c.status === "Active") {
                statusBadge = `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-check-circle me-1"></i>Active</span>`;
            } else if (c.status === "Lost / Blocked") {
                statusBadge = `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-slash-circle me-1"></i>Lost / Blocked</span>`;
            } else if (c.status === "Suspended") {
                statusBadge = `<span class="badge bg-warning-subtle text-warning border border-warning-subtle"><i class="bi bi-pause-circle me-1"></i>Suspended</span>`;
            } else {
                statusBadge = `<span class="badge bg-secondary-subtle text-secondary">${this.escapeHtml(c.status)}</span>`;
            }

            const exemptBadge = c.curfew_exempt
                ? `<span class="badge bg-info-subtle text-info border"><i class="bi bi-shield-check me-1"></i>24/7 Curfew Exempt</span>`
                : `<span class="badge bg-light text-muted">Standard Curfew</span>`;

            const holderSub = c.room_number 
                ? `<span class="badge bg-light text-dark border">Room ${this.escapeHtml(c.room_number)}</span>`
                : (c.staff_id ? `<span class="badge bg-secondary-subtle text-dark">Staff</span>` : `<span class="badge bg-light text-muted">Unassigned</span>`);

            return `
                <tr>
                    <td>
                        <span class="badge bg-dark font-monospace">${this.escapeHtml(c.card_number)}</span>
                    </td>
                    <td>
                        <div class="fw-bold text-dark">${this.escapeHtml(c.holder_name)}</div>
                        <div>${holderSub}</div>
                    </td>
                    <td>
                        <span class="badge bg-primary-subtle text-primary border">${this.escapeHtml(c.credential_type)}</span>
                    </td>
                    <td>
                        <span class="fw-semibold text-secondary small">${this.escapeHtml(c.access_tier)}</span>
                    </td>
                    <td>${statusBadge}</td>
                    <td>${exemptBadge}</td>
                    <td>
                        <small class="text-muted">${c.allowed_floors ? this.escapeHtml(c.allowed_floors) : 'All Floors'}</small>
                    </td>
                    <td class="text-end text-nowrap">
                        ${c.status === "Active" 
                            ? `<button class="btn btn-sm btn-outline-danger me-1" onclick="accessControlMgr.toggleCredentialStatus(${c.id}, 'Lost / Blocked')" title="Block / Report Lost"><i class="bi bi-slash-circle"></i> Block</button>`
                            : `<button class="btn btn-sm btn-outline-success me-1" onclick="accessControlMgr.toggleCredentialStatus(${c.id}, 'Active')" title="Reactivate"><i class="bi bi-check-circle"></i> Activate</button>`
                        }
                        <button class="btn btn-sm btn-outline-primary me-1" onclick="accessControlMgr.openEditCredentialModal(${c.id})" title="Edit Details">
                            <i class="bi bi-pencil"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-danger" onclick="accessControlMgr.confirmDeleteCredential(${c.id})" title="Delete Credential">
                            <i class="bi bi-trash"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join("");
    }

    async loadLogs() {
        const tableBody = document.getElementById("access-logs-table-body");
        if (!tableBody) return;

        tableBody.innerHTML = `<tr><td colspan="7" class="text-center py-4"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Loading live telemetry stream...</td></tr>`;

        try {
            const params = new URLSearchParams();
            if (this.filter.pg_id) params.append("pg_id", this.filter.pg_id);
            if (this.filter.status && this.filter.status !== "All") params.append("access_result", this.filter.status);
            if (this.filter.search) params.append("search", this.filter.search);
            params.append("limit", "50");

            const queryString = params.toString();
            const url = `/access-control/logs${queryString ? `?${queryString}` : ""}`;
            this.logs = await apiFetch(url);
            this.renderLogsTable();
        } catch (err) {
            console.error("Error loading access logs:", err);
            tableBody.innerHTML = `<tr><td colspan="7" class="text-center text-danger py-4">Failed to load telemetry stream: ${this.escapeHtml(err.message || 'Error')}</td></tr>`;
        }
    }

    renderLogsTable() {
        const tableBody = document.getElementById("access-logs-table-body");
        if (!tableBody) return;

        if (!this.logs || this.logs.length === 0) {
            tableBody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No telemetry events logged yet.</td></tr>`;
            return;
        }

        tableBody.innerHTML = this.logs.map(l => {
            let resultBadge = "";
            if (l.access_result === "Granted") {
                resultBadge = `<span class="badge bg-success-subtle text-success border border-success-subtle"><i class="bi bi-check2-circle me-1"></i>Granted</span>`;
            } else if (l.access_result.includes("Curfew")) {
                resultBadge = `<span class="badge bg-danger-subtle text-danger border border-danger-subtle"><i class="bi bi-moon-stars me-1"></i>Curfew Lockout</span>`;
            } else if (l.access_result.includes("Lockdown")) {
                resultBadge = `<span class="badge bg-danger animate-pulse"><i class="bi bi-shield-x me-1"></i>Lockdown Blocked</span>`;
            } else {
                resultBadge = `<span class="badge bg-warning-subtle text-warning border border-warning-subtle"><i class="bi bi-exclamation-triangle me-1"></i>${this.escapeHtml(l.access_result)}</span>`;
            }

            const directionBadge = l.direction === "Entry"
                ? `<span class="badge bg-primary-subtle text-primary"><i class="bi bi-arrow-right me-1"></i>Entry</span>`
                : `<span class="badge bg-secondary-subtle text-secondary"><i class="bi bi-arrow-left me-1"></i>Exit</span>`;

            const timeStr = l.event_time ? new Date(l.event_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : "-";
            const dateStr = l.event_time ? new Date(l.event_time).toLocaleDateString([], { month: 'short', day: 'numeric' }) : "";

            return `
                <tr>
                    <td>
                        <div class="fw-bold font-monospace small">${timeStr}</div>
                        <small class="text-muted">${dateStr}</small>
                    </td>
                    <td>
                        <div class="fw-semibold text-dark">${this.escapeHtml(l.device_name || 'Terminal')}</div>
                        <small class="text-muted"><i class="bi bi-geo-alt me-1"></i>${this.escapeHtml(l.device_location || '-')}</small>
                    </td>
                    <td>
                        <span class="badge bg-dark font-monospace">${this.escapeHtml(l.raw_card_uid)}</span>
                    </td>
                    <td>
                        <div class="fw-bold text-dark">${this.escapeHtml(l.holder_name)}</div>
                    </td>
                    <td>${directionBadge}</td>
                    <td>${resultBadge}</td>
                    <td>
                        <small class="text-secondary">${this.escapeHtml(l.reason || '-')}</small>
                    </td>
                </tr>
            `;
        }).join("");
    }

    prepareSimulator() {
        this.populateSimulatorDeviceDropdown();
        this.populateSimulatorCardPresets();
    }

    populateSimulatorDeviceDropdown() {
        const simSelect = document.getElementById("sim-device-code");
        if (!simSelect) return;

        if (!this.devices || this.devices.length === 0) {
            simSelect.innerHTML = `<option value="">No devices registered</option>`;
            return;
        }

        simSelect.innerHTML = this.devices.map(d => 
            `<option value="${d.device_code}">${this.escapeHtml(d.device_name)} (${d.device_code} - ${d.status})</option>`
        ).join("");
    }

    populateSimulatorCardPresets() {
        const presetContainer = document.getElementById("sim-card-presets");
        if (!presetContainer) return;

        if (!this.credentials || this.credentials.length === 0) {
            presetContainer.innerHTML = `<span class="text-muted small">No issued credentials to test.</span>`;
            return;
        }

        presetContainer.innerHTML = this.credentials.slice(0, 6).map(c => `
            <button type="button" class="btn btn-sm btn-outline-secondary me-1 mb-1 font-monospace" onclick="accessControlMgr.selectSimulatorCard('${c.card_number}')">
                <i class="bi bi-credit-card me-1"></i>${this.escapeHtml(c.holder_name)} (${this.escapeHtml(c.card_number)})
            </button>
        `).join("");
    }

    selectSimulatorCard(cardNumber) {
        const input = document.getElementById("sim-card-uid");
        if (input) {
            input.value = cardNumber;
        }
    }

    async handleSimulatePunch(e) {
        e.preventDefault();
        const devCode = document.getElementById("sim-device-code")?.value;
        const cardUid = document.getElementById("sim-card-uid")?.value?.trim();
        const direction = document.querySelector('input[name="sim-direction"]:checked')?.value || "Entry";
        const resultCard = document.getElementById("sim-result-card");

        if (!devCode || !cardUid) {
            showToast("Please select a device and provide a card UID / scan string", "warning");
            return;
        }

        try {
            const punchPayload = {
                device_code: devCode,
                raw_card_uid: cardUid,
                direction: direction
            };

            const resp = await apiFetch("/access-control/telemetry/punch", {
                method: "POST",
                body: JSON.stringify(punchPayload)
            });

            if (resultCard) {
                resultCard.classList.remove("d-none");
                const isGranted = resp.access_result === "Granted";
                const isCurfew = resp.access_result.includes("Curfew");
                const isLockdown = resp.access_result.includes("Lockdown");

                let alertClass = isGranted ? "alert-success" : (isCurfew ? "alert-warning" : "alert-danger");
                let iconClass = isGranted ? "bi-check-circle-fill" : "bi-x-circle-fill";

                resultCard.innerHTML = `
                    <div class="alert ${alertClass} d-flex align-items-center mb-0 shadow-sm">
                        <i class="bi ${iconClass} fs-2 me-3"></i>
                        <div>
                            <h5 class="alert-heading mb-1 fw-bold">${this.escapeHtml(resp.access_result)}</h5>
                            <div class="mb-1">${this.escapeHtml(resp.message)}</div>
                            <div class="small">
                                <strong>Relay:</strong> ${resp.relay_trigger ? `<span class="badge bg-success">PULSE HIGH (${resp.unlock_duration_seconds}s)</span>` : '<span class="badge bg-secondary">LOCKED</span>'}
                                <strong class="ms-2">Buzzer:</strong> ${resp.buzz_alarm ? '<span class="badge bg-danger">ALARM ON</span>' : '<span class="badge bg-secondary">OFF</span>'}
                                <strong class="ms-2">Holder:</strong> ${this.escapeHtml(resp.holder_name)}
                                <strong class="ms-2">Terminal:</strong> ${this.escapeHtml(resp.device_name)}
                            </div>
                        </div>
                    </div>
                `;
            }

            showToast(`Punch processed: ${resp.access_result}`, resp.relay_trigger ? "success" : "danger");
            this.loadStats();
            this.loadLogs();
        } catch (err) {
            console.error("Simulation error:", err);
            showToast(`Simulation failed: ${err.message}`, "danger");
        }
    }

    openCreateDeviceModal() {
        this.activeDevice = null;
        const form = document.getElementById("create-device-form");
        if (form) form.reset();
        this.setText("deviceModalTitle", "Register Access Device / Turnstile");

        const modalEl = document.getElementById("createAccessDeviceModal");
        if (modalEl) {
            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        }
    }

    openEditDeviceModal(id) {
        const dev = this.devices.find(d => d.id === id);
        if (!dev) return;

        this.activeDevice = dev;
        this.setText("deviceModalTitle", `Edit Access Device #${dev.id}`);

        this.setValue("dev-pg-id", dev.pg_id);
        this.setValue("dev-name", dev.device_name);
        this.setValue("dev-code", dev.device_code);
        this.setValue("dev-type", dev.device_type);
        this.setValue("dev-location", dev.location);
        this.setValue("dev-ip", dev.ip_address || "");
        this.setValue("dev-status", dev.status);
        this.setValue("dev-direction", dev.direction_mode);
        this.setValue("dev-curfew-enabled", dev.curfew_lockout_enabled ? "true" : "false");
        this.setValue("dev-curfew-start", dev.curfew_start_time || "22:30");
        this.setValue("dev-curfew-end", dev.curfew_end_time || "06:00");
        this.setValue("dev-override", dev.emergency_override || "Normal");

        const modalEl = document.getElementById("createAccessDeviceModal");
        if (modalEl) {
            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        }
    }

    async handleSaveDevice(e) {
        e.preventDefault();

        const pgId = parseInt(document.getElementById("dev-pg-id")?.value);
        const name = document.getElementById("dev-name")?.value?.trim();
        const code = document.getElementById("dev-code")?.value?.trim();
        const type = document.getElementById("dev-type")?.value;
        const location = document.getElementById("dev-location")?.value?.trim();
        const ip = document.getElementById("dev-ip")?.value?.trim();
        const status = document.getElementById("dev-status")?.value;
        const direction = document.getElementById("dev-direction")?.value;
        const curfewEnabled = document.getElementById("dev-curfew-enabled")?.value === "true";
        const curfewStart = document.getElementById("dev-curfew-start")?.value;
        const curfewEnd = document.getElementById("dev-curfew-end")?.value;
        const override = document.getElementById("dev-override")?.value;

        if (!pgId || !name || !location) {
            showToast("Please provide property, device name, and location", "warning");
            return;
        }

        const payload = {
            pg_id: pgId,
            device_name: name,
            device_code: code || undefined,
            device_type: type,
            location: location,
            ip_address: ip || null,
            status: status,
            direction_mode: direction,
            curfew_lockout_enabled: curfewEnabled,
            curfew_start_time: curfewStart,
            curfew_end_time: curfewEnd,
            emergency_override: override
        };

        try {
            if (this.activeDevice) {
                await apiFetch(`/access-control/devices/${this.activeDevice.id}`, {
                    method: "PUT",
                    body: JSON.stringify(payload)
                });
                showToast("Device updated successfully", "success");
            } else {
                await apiFetch("/access-control/devices", {
                    method: "POST",
                    body: JSON.stringify(payload)
                });
                showToast("New access device registered successfully", "success");
            }

            const modalEl = document.getElementById("createAccessDeviceModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadDevices();
        } catch (err) {
            console.error("Save device failed:", err);
            showToast(`Failed to save device: ${err.message}`, "danger");
        }
    }

    async confirmDeleteDevice(id) {
        if (!confirm(`Are you sure you want to delete access device #${id}? Historical logs will remain.`)) {
            return;
        }
        try {
            await apiFetch(`/access-control/devices/${id}`, { method: "DELETE" });
            showToast("Access device removed successfully", "success");
            this.loadStats();
            this.loadDevices();
        } catch (err) {
            console.error("Delete device error:", err);
            showToast(`Failed to remove device: ${err.message}`, "danger");
        }
    }

    openCreateCredentialModal() {
        this.activeCredential = null;
        const form = document.getElementById("create-credential-form");
        if (form) form.reset();
        this.setText("credentialModalTitle", "Issue New Access Keycard / Biometric");

        const modalEl = document.getElementById("createAccessCredentialModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    openEditCredentialModal(id) {
        const cred = this.credentials.find(c => c.id === id);
        if (!cred) return;

        this.activeCredential = cred;
        this.setText("credentialModalTitle", `Edit Access Credential #${cred.id}`);

        this.setValue("cred-pg-id", cred.pg_id);
        this.setValue("cred-holder-name", cred.holder_name);
        this.setValue("cred-card-number", cred.card_number);
        this.setValue("cred-type", cred.credential_type);
        this.setValue("cred-status", cred.status);
        this.setValue("cred-tier", cred.access_tier);
        this.setValue("cred-curfew-exempt", cred.curfew_exempt ? "true" : "false");
        this.setValue("cred-allowed-floors", cred.allowed_floors || "All");
        this.setValue("cred-customer-id", cred.customer_id || "");
        this.setValue("cred-staff-id", cred.staff_id || "");
        this.setValue("cred-notes", cred.notes || "");

        const modalEl = document.getElementById("createAccessCredentialModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleSaveCredential(e) {
        e.preventDefault();

        const pgId = parseInt(document.getElementById("cred-pg-id")?.value);
        const holderName = document.getElementById("cred-holder-name")?.value?.trim();
        const cardNumber = document.getElementById("cred-card-number")?.value?.trim();
        const type = document.getElementById("cred-type")?.value;
        const status = document.getElementById("cred-status")?.value;
        const tier = document.getElementById("cred-tier")?.value;
        const curfewExempt = document.getElementById("cred-curfew-exempt")?.value === "true";
        const floors = document.getElementById("cred-allowed-floors")?.value?.trim();
        const custId = parseInt(document.getElementById("cred-customer-id")?.value) || null;
        const staffId = parseInt(document.getElementById("cred-staff-id")?.value) || null;
        const notes = document.getElementById("cred-notes")?.value?.trim();

        if (!pgId || !holderName) {
            showToast("Please provide property and holder name", "warning");
            return;
        }

        const payload = {
            pg_id: pgId,
            holder_name: holderName,
            card_number: cardNumber || undefined,
            credential_type: type,
            status: status,
            access_tier: tier,
            curfew_exempt: curfewExempt,
            allowed_floors: floors || "All",
            customer_id: custId,
            staff_id: staffId,
            notes: notes || null
        };

        try {
            if (this.activeCredential) {
                await apiFetch(`/access-control/credentials/${this.activeCredential.id}`, {
                    method: "PUT",
                    body: JSON.stringify(payload)
                });
                showToast("Credential updated successfully", "success");
            } else {
                await apiFetch("/access-control/credentials", {
                    method: "POST",
                    body: JSON.stringify(payload)
                });
                showToast("Access credential issued successfully", "success");
            }

            const modalEl = document.getElementById("createAccessCredentialModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadCredentials();
        } catch (err) {
            console.error("Save credential failed:", err);
            showToast(`Failed to issue credential: ${err.message}`, "danger");
        }
    }

    async toggleCredentialStatus(id, newStatus) {
        try {
            await apiFetch(`/access-control/credentials/${id}/toggle-status?new_status=${encodeURIComponent(newStatus)}`, {
                method: "PUT"
            });
            showToast(`Credential status updated to ${newStatus}`, "success");
            this.loadStats();
            this.loadCredentials();
        } catch (err) {
            console.error("Toggle status error:", err);
            showToast(`Failed to update status: ${err.message}`, "danger");
        }
    }

    async confirmDeleteCredential(id) {
        if (!confirm(`Are you sure you want to delete access credential #${id}?`)) {
            return;
        }
        try {
            await apiFetch(`/access-control/credentials/${id}`, { method: "DELETE" });
            showToast("Access credential deleted successfully", "success");
            this.loadStats();
            this.loadCredentials();
        } catch (err) {
            console.error("Delete credential error:", err);
            showToast(`Failed to delete credential: ${err.message}`, "danger");
        }
    }

    openDeviceOverrideModal(deviceId = null) {
        const modalEl = document.getElementById("emergencyOverrideModal");
        const devSelect = document.getElementById("override-devices");
        if (devSelect) {
            devSelect.innerHTML = `<option value="">All Terminals in Property</option>` +
                this.devices.map(d => `<option value="${d.id}" ${deviceId === d.id ? 'selected' : ''}>${this.escapeHtml(d.device_name)} (${d.device_code})</option>`).join("");
        }
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleEmergencyOverride(e) {
        e.preventDefault();
        const mode = document.getElementById("override-mode")?.value;
        const devVal = document.getElementById("override-devices")?.value;
        const notes = document.getElementById("override-notes")?.value?.trim();

        const payload = {
            override_mode: mode,
            device_ids: devVal ? [parseInt(devVal)] : null,
            notes: notes || null
        };

        try {
            let url = "/access-control/emergency-override";
            if (this.filter.pg_id) {
                url += `?pg_id=${encodeURIComponent(this.filter.pg_id)}`;
            }

            const res = await apiFetch(url, {
                method: "POST",
                body: JSON.stringify(payload)
            });

            showToast(res.message || "Emergency override applied", mode === "Normal" ? "info" : "warning");

            const modalEl = document.getElementById("emergencyOverrideModal");
            if (modalEl) {
                bootstrap.Modal.getInstance(modalEl)?.hide();
            }

            this.loadStats();
            this.loadDevices();
        } catch (err) {
            console.error("Override failed:", err);
            showToast(`Failed to apply emergency override: ${err.message}`, "danger");
        }
    }

    async exportCsv(type = "logs") {
        try {
            let url = `/access-control/export?export_type=${type}`;
            if (this.filter.pg_id) {
                url += `&pg_id=${encodeURIComponent(this.filter.pg_id)}`;
            }

            const token = localStorage.getItem("token");
            const response = await fetch(`${API_BASE_URL}${url}`, {
                headers: {
                    "Authorization": `Bearer ${token}`
                }
            });

            if (!response.ok) throw new Error("Failed to export CSV");

            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = `access_${type}_${new Date().toISOString().slice(0, 10)}.csv`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(downloadUrl);

            showToast(`Exported ${type} CSV successfully`, "success");
        } catch (err) {
            console.error("Export error:", err);
            showToast(`Export failed: ${err.message}`, "danger");
        }
    }

    // Helpers
    escapeHtml(text) {
        if (!text) return "";
        return String(text)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    setText(id, val) {
        const el = document.getElementById(id);
        if (el) el.textContent = val;
    }

    setValue(id, val) {
        const el = document.getElementById(id);
        if (el) el.value = val;
    }
}

// Global initialization
let accessControlMgr = null;
document.addEventListener("DOMContentLoaded", () => {
    accessControlMgr = new AccessControlManager();

    // Trigger load when Access Control nav tab is clicked
    const accessTab = document.getElementById("nav-access-tab");
    if (accessTab) {
        accessTab.addEventListener("shown.bs.tab", () => {
            accessControlMgr.init();
        });
    }
});
