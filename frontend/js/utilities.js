/**
 * utilities.js - Room Electricity & Utility Meter Billing Engine
 * Vanilla JS (ES6+) controller for PG Management System
 */

class UtilityManager {
    constructor() {
        this.readings = [];
        this.stats = null;
        this.currentFilter = {
            pg_id: "",
            billing_cycle: "",
            search: ""
        };
        this.activeOccupantsCount = 1;
        this.initEventListeners();
    }

    init() {
        this.populateCycleFilter();
        this.loadProperties();
        this.loadStats();
        this.loadReadings();
    }

    populateCycleFilter() {
        const cycleSelect = document.getElementById("utility-cycle-filter");
        const modalCycleSelect = document.getElementById("u-billing-cycle");
        const today = new Date();
        const options = [];

        // Generate current and past 6 months
        for (let i = 0; i < 7; i++) {
            const d = new Date(today.getFullYear(), today.getMonth() - i, 1);
            const val = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
            const label = d.toLocaleDateString("en-US", { month: "short", year: "numeric" });
            options.push({ val, label });
        }

        if (cycleSelect) {
            cycleSelect.innerHTML = `<option value="">All Billing Cycles</option>` +
                options.map(o => `<option value="${o.val}" ${o.val === options[0].val ? "selected" : ""}>${o.label}</option>`).join("");
            this.currentFilter.billing_cycle = options[0].val;
        }

        if (modalCycleSelect) {
            modalCycleSelect.innerHTML = options.map(o => `<option value="${o.val}">${o.label}</option>`).join("");
        }
    }

    initEventListeners() {
        // PG filter
        const pgSelect = document.getElementById("utility-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.currentFilter.pg_id = e.target.value;
                this.loadStats();
                this.loadReadings();
            });
        }

        // Cycle filter
        const cycleSelect = document.getElementById("utility-cycle-filter");
        if (cycleSelect) {
            cycleSelect.addEventListener("change", (e) => {
                this.currentFilter.billing_cycle = e.target.value;
                this.loadStats();
                this.loadReadings();
            });
        }

        // Search input
        const searchInput = document.getElementById("utility-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.currentFilter.search = e.target.value;
                    this.loadReadings();
                }, 300);
            });
        }

        // Export button
        const exportBtn = document.getElementById("btnExportUtilityCsv");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.exportCsv());
        }

        // Refresh button
        const refreshBtn = document.getElementById("btnRefreshUtilities");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", () => {
                this.loadStats();
                this.loadReadings();
            });
        }

        // Add reading form bindings
        const addReadingForm = document.getElementById("recordMeterForm");
        if (addReadingForm) {
            addReadingForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleCreateReading();
            });

            // On room selection change -> fetch previous reading & active roommates
            const roomSelect = document.getElementById("u-room-select");
            const pgModalSelect = document.getElementById("u-pg-select");

            const triggerRoomLookup = () => {
                const pgId = pgModalSelect?.value;
                const roomNo = roomSelect?.value;
                if (pgId && roomNo) {
                    this.fetchRoomPreviousDetails(pgId, roomNo);
                }
            };

            if (roomSelect) roomSelect.addEventListener("change", triggerRoomLookup);
            if (pgModalSelect) pgModalSelect.addEventListener("change", () => {
                this.populateModalRooms(pgModalSelect.value);
            });

            // Auto-calculation on numbers change
            const prevInput = document.getElementById("u-prev-reading");
            const currInput = document.getElementById("u-curr-reading");
            const rateInput = document.getElementById("u-rate-per-unit");

            const updateCalc = () => {
                const prev = parseFloat(prevInput?.value || 0);
                const curr = parseFloat(currInput?.value || 0);
                const rate = parseFloat(rateInput?.value || 10);
                const unitsEl = document.getElementById("u-calc-units");
                const totalEl = document.getElementById("u-calc-total");
                const splitEl = document.getElementById("u-calc-split");

                if (curr >= prev) {
                    const units = Math.max(0, curr - prev);
                    const total = units * rate;
                    const count = Math.max(1, this.activeOccupantsCount);
                    const perHead = total / count;

                    if (unitsEl) unitsEl.textContent = `${units.toFixed(2)} kWh`;
                    if (totalEl) totalEl.textContent = `₹${total.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;
                    if (splitEl) splitEl.textContent = `₹${perHead.toFixed(2)} / roommate (${count} sharing)`;
                } else {
                    if (unitsEl) unitsEl.textContent = "Invalid reading";
                    if (totalEl) totalEl.textContent = "₹0.00";
                    if (splitEl) splitEl.textContent = "Current < Previous";
                }
            };

            if (prevInput) prevInput.addEventListener("input", updateCalc);
            if (currInput) currInput.addEventListener("input", updateCalc);
            if (rateInput) rateInput.addEventListener("input", updateCalc);
        }

        // Settle payment modal form
        const settleForm = document.getElementById("settleSplitPaymentForm");
        if (settleForm) {
            settleForm.addEventListener("submit", (e) => {
                e.preventDefault();
                this.handleSettleSplit();
            });
        }
    }

    async loadProperties() {
        try {
            const pgs = await apiRequest("/pgs");
            const filterEl = document.getElementById("utility-pg-filter");
            const modalPgEl = document.getElementById("u-pg-select");

            if (filterEl) {
                filterEl.innerHTML = `<option value="">All PG Properties</option>` +
                    pgs.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
            }

            if (modalPgEl) {
                modalPgEl.innerHTML = `<option value="">Select Property...</option>` +
                    pgs.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
                if (pgs.length > 0) {
                    modalPgEl.value = pgs[0].id;
                    this.populateModalRooms(pgs[0].id);
                }
            }
        } catch (err) {
            console.error("[UtilityManager] Failed to load properties:", err);
        }
    }

    async populateModalRooms(pgId) {
        const roomSelect = document.getElementById("u-room-select");
        if (!roomSelect || !pgId) return;

        try {
            const matrix = await apiRequest("/rooms/occupancy-matrix");
            const pgRooms = (matrix?.floors || [])
                .flatMap(f => f.rooms)
                .filter(r => String(r.pg_id) === String(pgId) || !r.pg_id);

            if (pgRooms.length > 0) {
                roomSelect.innerHTML = `<option value="">Select Room...</option>` +
                    pgRooms.map(r => `<option value="${r.room_number}">Room ${r.room_number} (${r.occupied_beds}/${r.sharing_type} Occupied)</option>`).join("");
            } else {
                // Fallback: simple numeric room list
                const fallbackRooms = ["101", "102", "103", "104", "201", "202", "203", "204", "301", "302", "303"];
                roomSelect.innerHTML = `<option value="">Select Room...</option>` +
                    fallbackRooms.map(r => `<option value="${r}">Room ${r}</option>`).join("");
            }
        } catch {
            const fallbackRooms = ["101", "102", "103", "104", "201", "202", "203", "204"];
            roomSelect.innerHTML = `<option value="">Select Room...</option>` +
                fallbackRooms.map(r => `<option value="${r}">Room ${r}</option>`).join("");
        }
    }

    async fetchRoomPreviousDetails(pgId, roomNo) {
        try {
            const info = await apiRequest(`/utilities/room-previous-reading?pg_id=${pgId}&room_number=${encodeURIComponent(roomNo)}`);
            const prevInput = document.getElementById("u-prev-reading");
            const meterInput = document.getElementById("u-meter-number");
            const occupantsListEl = document.getElementById("u-occupants-preview-list");
            const occupantBadgeEl = document.getElementById("u-occupants-count-badge");

            if (prevInput) prevInput.value = info.last_reading || 0;
            if (meterInput) meterInput.value = info.meter_number || `MTR-${roomNo}`;

            const occupants = info.active_occupants || [];
            this.activeOccupantsCount = occupants.length || 1;

            if (occupantBadgeEl) occupantBadgeEl.textContent = `${occupants.length} Resident(s)`;

            if (occupantsListEl) {
                if (occupants.length === 0) {
                    occupantsListEl.innerHTML = `<div class="text-muted small fst-italic">Room currently vacant &mdash; meter bill will be archived without split.</div>`;
                } else {
                    occupantsListEl.innerHTML = occupants.map(o => `
                        <div class="d-flex align-items-center justify-content-between p-2 bg-white rounded-2 border mb-1">
                            <div>
                                <span class="fw-semibold text-dark small">${escapeHtml(o.customer_name)}</span>
                                <small class="text-muted ms-1">(${escapeHtml(o.bed_no || "Bed")})</small>
                            </div>
                            <span class="badge bg-primary-subtle text-primary rounded-pill small">${(100 / occupants.length).toFixed(1)}% Share</span>
                        </div>
                    `).join("");
                }
            }

            // Trigger re-calc
            const currInput = document.getElementById("u-curr-reading");
            if (currInput) currInput.dispatchEvent(new Event("input"));
        } catch (err) {
            console.error("[UtilityManager] Error looking up room info:", err);
        }
    }

    async loadStats() {
        try {
            let url = "/utilities/stats?";
            if (this.currentFilter.pg_id) url += `pg_id=${this.currentFilter.pg_id}&`;
            if (this.currentFilter.billing_cycle) url += `billing_cycle=${encodeURIComponent(this.currentFilter.billing_cycle)}&`;

            this.stats = await apiRequest(url);
            this.renderStatsCards();
        } catch (err) {
            console.error("[UtilityManager] Error loading stats:", err);
        }
    }

    renderStatsCards() {
        if (!this.stats) return;
        const s = this.stats;

        const setVal = (id, val) => {
            const el = document.getElementById(id);
            if (el) el.textContent = val;
        };

        setVal("stat-utility-units", `${s.total_units_consumed.toLocaleString("en-IN", { minimumFractionDigits: 1 })} kWh`);
        setVal("stat-utility-billed", `₹${s.total_bill_amount.toLocaleString("en-IN")}`);
        setVal("stat-utility-collected", `₹${s.total_collected_amount.toLocaleString("en-IN")}`);
        setVal("stat-utility-pending", `₹${s.total_pending_amount.toLocaleString("en-IN")}`);
        setVal("stat-utility-rooms", `${s.total_rooms_metered} Rooms`);

        // Badge counter for pending bills
        const badge = document.getElementById("utilitiesNavBadge");
        if (badge) {
            if (s.unpaid_splits_count > 0) {
                badge.textContent = s.unpaid_splits_count;
                badge.classList.remove("d-none");
            } else {
                badge.classList.add("d-none");
            }
        }
    }

    async loadReadings() {
        const tableBody = document.getElementById("utilitiesTableBody");
        if (tableBody) {
            tableBody.innerHTML = `
                <tr>
                    <td colspan="9" class="text-center py-4 text-muted">
                        <div class="spinner-border spinner-border-sm text-primary me-2"></div> Loading electricity meter logs...
                    </td>
                </tr>
            `;
        }

        try {
            let url = "/utilities/readings?";
            if (this.currentFilter.pg_id) url += `pg_id=${this.currentFilter.pg_id}&`;
            if (this.currentFilter.billing_cycle) url += `billing_cycle=${encodeURIComponent(this.currentFilter.billing_cycle)}&`;
            if (this.currentFilter.search) url += `search=${encodeURIComponent(this.currentFilter.search)}&`;

            this.readings = await apiRequest(url);
            this.renderReadingsTable();
        } catch (err) {
            console.error("[UtilityManager] Error loading readings:", err);
            if (tableBody) {
                tableBody.innerHTML = `<tr><td colspan="9" class="text-center py-4 text-danger">Failed to load meter readings: ${escapeHtml(err.message)}</td></tr>`;
            }
        }
    }

    renderReadingsTable() {
        const tbody = document.getElementById("utilitiesTableBody");
        if (!tbody) return;

        if (this.readings.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="9" class="text-center py-5 text-muted">
                        <i class="bi bi-lightning-charge fs-3 d-block mb-2 text-warning"></i>
                        No electricity sub-meter readings found for this billing cycle.
                        <div class="mt-2">
                            <button class="btn btn-sm btn-primary rounded-pill px-3" data-bs-toggle="modal" data-bs-target="#recordMeterModal">
                                <i class="bi bi-plus-circle me-1"></i> Record First Room Reading
                            </button>
                        </div>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.readings.map(r => {
            const paidSplits = r.splits.filter(s => s.status === "Paid").length;
            const totalSplits = r.splits.length;

            let splitBadge = `<span class="badge bg-secondary-subtle text-secondary">No Occupants</span>`;
            if (totalSplits > 0) {
                if (paidSplits === totalSplits) {
                    splitBadge = `<span class="badge bg-success-subtle text-success">${paidSplits}/${totalSplits} Paid</span>`;
                } else if (paidSplits > 0) {
                    splitBadge = `<span class="badge bg-warning-subtle text-warning-emphasis">${paidSplits}/${totalSplits} Paid</span>`;
                } else {
                    splitBadge = `<span class="badge bg-danger-subtle text-danger">0/${totalSplits} Paid</span>`;
                }
            }

            return `
                <tr>
                    <td class="ps-3 fw-bold text-dark">
                        <i class="bi bi-door-closed text-primary me-1"></i>Room ${escapeHtml(r.room_number)}
                    </td>
                    <td>
                        <span class="badge bg-light text-dark font-monospace border">${escapeHtml(r.meter_number)}</span>
                        <div class="small text-muted" style="font-size: 0.72rem;">${escapeHtml(r.pg_name || "")}</div>
                    </td>
                    <td>
                        <span class="fw-semibold text-secondary">${escapeHtml(r.billing_cycle)}</span>
                    </td>
                    <td class="font-monospace small">
                        ${r.previous_reading.toFixed(1)} &rarr; <strong>${r.current_reading.toFixed(1)}</strong>
                    </td>
                    <td>
                        <span class="badge bg-warning-subtle text-warning-emphasis font-monospace px-2 py-1">
                            <i class="bi bi-lightning-fill me-1 text-warning"></i>${r.units_consumed.toFixed(1)} kWh
                        </span>
                    </td>
                    <td class="fw-bold text-dark">
                        ₹${r.total_amount.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        <div class="text-muted small fw-normal" style="font-size: 0.7rem;">@ ₹${r.rate_per_unit}/unit</div>
                    </td>
                    <td>
                        <div>${splitBadge}</div>
                        <small class="text-muted" style="font-size: 0.72rem;">${r.occupant_count} roommate(s)</small>
                    </td>
                    <td>
                        <span class="badge ${r.status === 'Paid' ? 'bg-success' : 'bg-primary'} px-2 py-1 rounded-pill">${r.status}</span>
                    </td>
                    <td class="text-end pe-3">
                        <div class="btn-group btn-group-sm">
                            <button class="btn btn-outline-primary" title="View Roommate Split Breakdown" onclick="window.utilityManager.openBreakdownModal(${r.id})">
                                <i class="bi bi-people-fill me-1"></i>Split
                            </button>
                            <button class="btn btn-outline-danger" title="Delete Reading" onclick="window.utilityManager.deleteReading(${r.id})">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    async handleCreateReading() {
        const pgId = document.getElementById("u-pg-select")?.value;
        const roomNo = document.getElementById("u-room-select")?.value;
        const meterNo = document.getElementById("u-meter-number")?.value;
        const cycle = document.getElementById("u-billing-cycle")?.value;
        const prev = parseFloat(document.getElementById("u-prev-reading")?.value || 0);
        const curr = parseFloat(document.getElementById("u-curr-reading")?.value || 0);
        const rate = parseFloat(document.getElementById("u-rate-per-unit")?.value || 10);
        const dateVal = document.getElementById("u-reading-date")?.value;
        const notes = document.getElementById("u-notes")?.value;
        const submitBtn = document.getElementById("btnSubmitMeterReading");

        if (!pgId || !roomNo || !cycle) {
            showToast("Please select property, room number, and billing cycle", "warning");
            return;
        }

        if (curr < prev) {
            showToast("Current meter reading cannot be lower than previous reading", "danger");
            return;
        }

        try {
            if (submitBtn) submitBtn.disabled = true;

            await apiRequest("/utilities/readings", {
                method: "POST",
                body: JSON.stringify({
                    pg_id: parseInt(pgId),
                    room_number: roomNo,
                    meter_number: meterNo || `MTR-${roomNo}`,
                    billing_cycle: cycle,
                    previous_reading: prev,
                    current_reading: curr,
                    rate_per_unit: rate,
                    reading_date: dateVal || new Date().toISOString().split("T")[0],
                    notes: notes || null
                })
            });

            showToast(`Meter reading recorded and split for Room ${roomNo}!`, "success");
            const modalEl = document.getElementById("recordMeterModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            document.getElementById("recordMeterForm")?.reset();
            this.loadStats();
            this.loadReadings();
        } catch (err) {
            showToast(err.message || "Failed to save meter reading", "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    openBreakdownModal(readingId) {
        const reading = this.readings.find(r => r.id === readingId);
        if (!reading) return;

        const modalEl = document.getElementById("utilityBreakdownModal");
        if (!modalEl) return;

        // Populate header details
        document.getElementById("ub-room-no").textContent = `Room ${reading.room_number}`;
        document.getElementById("ub-meter-no").textContent = reading.meter_number;
        document.getElementById("ub-cycle").textContent = reading.billing_cycle;
        document.getElementById("ub-range").textContent = `${reading.previous_reading} → ${reading.current_reading} kWh`;
        document.getElementById("ub-units").textContent = `${reading.units_consumed} kWh`;
        document.getElementById("ub-total").textContent = `₹${reading.total_amount.toLocaleString("en-IN")}`;
        document.getElementById("ub-rate").textContent = `₹${reading.rate_per_unit}/unit`;

        // Render splits table
        const splitsTbody = document.getElementById("ub-splits-tbody");
        if (splitsTbody) {
            if (reading.splits.length === 0) {
                splitsTbody.innerHTML = `<tr><td colspan="6" class="text-center py-3 text-muted">No resident bill splits recorded for this room.</td></tr>`;
            } else {
                splitsTbody.innerHTML = reading.splits.map(s => {
                    const statusBadge = s.status === "Paid"
                        ? `<span class="badge bg-success-subtle text-success"><i class="bi bi-check-circle me-1"></i>Paid</span>`
                        : `<span class="badge bg-danger-subtle text-danger"><i class="bi bi-clock me-1"></i>Due</span>`;

                    const payBtn = s.status !== "Paid"
                        ? `<button class="btn btn-sm btn-outline-success rounded-pill px-3 py-1" onclick="window.utilityManager.openSettleModal(${s.id}, '${escapeHtml(s.customer_name)}', ${s.amount})"><i class="bi bi-cash-stack me-1"></i>Collect</button>`
                        : `<small class="text-muted font-monospace">${escapeHtml(s.payment_mode || "Paid")}</small>`;

                    return `
                        <tr>
                            <td class="ps-3">
                                <div class="fw-bold text-dark">${escapeHtml(s.customer_name)}</div>
                                <small class="text-muted">${escapeHtml(s.customer_phone || "")} &bull; ${escapeHtml(s.customer_bed || "Bed")}</small>
                            </td>
                            <td><span class="badge bg-light text-dark border">${s.share_percentage}%</span></td>
                            <td class="font-monospace">${s.units_share.toFixed(1)} kWh</td>
                            <td class="fw-bold text-dark">₹${s.amount.toLocaleString("en-IN")}</td>
                            <td>${statusBadge}</td>
                            <td class="text-end pe-3">${payBtn}</td>
                        </tr>
                    `;
                }).join("");
            }
        }

        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }

    openSettleModal(splitId, residentName, amount) {
        const modalEl = document.getElementById("settleSplitPaymentModal");
        if (!modalEl) return;

        document.getElementById("settle-split-id").value = splitId;
        document.getElementById("settle-resident-name").textContent = residentName;
        document.getElementById("settle-amount").textContent = `₹${amount.toLocaleString("en-IN")}`;
        document.getElementById("settle-txn-ref").value = "";
        document.getElementById("settle-notes").value = "";

        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }

    async handleSettleSplit() {
        const splitId = document.getElementById("settle-split-id")?.value;
        const mode = document.getElementById("settle-mode")?.value;
        const ref = document.getElementById("settle-txn-ref")?.value;
        const notes = document.getElementById("settle-notes")?.value;
        const submitBtn = document.getElementById("btnSubmitSettleSplit");

        if (!splitId) return;

        try {
            if (submitBtn) submitBtn.disabled = true;

            await apiRequest(`/utilities/splits/${splitId}/pay`, {
                method: "PUT",
                body: JSON.stringify({
                    payment_mode: mode || "UPI",
                    transaction_ref: ref || null,
                    notes: notes || null
                })
            });

            showToast("Utility payment recorded successfully!", "success");
            const settleModal = document.getElementById("settleSplitPaymentModal");
            if (settleModal) bootstrap.Modal.getInstance(settleModal)?.hide();

            // Hide breakdown modal and reload
            const breakdownModal = document.getElementById("utilityBreakdownModal");
            if (breakdownModal) bootstrap.Modal.getInstance(breakdownModal)?.hide();

            this.loadStats();
            this.loadReadings();
        } catch (err) {
            showToast(err.message || "Failed to record payment", "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    async deleteReading(readingId) {
        if (!confirm("Are you sure you want to delete this meter reading? All roommate bill splits will be deleted.")) return;

        try {
            await apiRequest(`/utilities/readings/${readingId}`, { method: "DELETE" });
            showToast("Meter reading deleted successfully", "success");
            this.loadStats();
            this.loadReadings();
        } catch (err) {
            showToast(err.message || "Failed to delete reading", "danger");
        }
    }

    exportCsv() {
        let url = `${CONFIG.API_BASE_URL}/utilities/export?`;
        if (this.currentFilter.pg_id) url += `pg_id=${this.currentFilter.pg_id}&`;
        if (this.currentFilter.billing_cycle) url += `billing_cycle=${encodeURIComponent(this.currentFilter.billing_cycle)}&`;

        const token = Auth.getToken();
        fetch(url, { headers: { Authorization: `Bearer ${token}` } })
            .then(res => {
                if (!res.ok) throw new Error("Export failed");
                return res.blob();
            })
            .then(blob => {
                const downloadUrl = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = downloadUrl;
                a.download = `electricity_utility_ledger_${this.currentFilter.billing_cycle || "all"}.csv`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                showToast("Electricity utility ledger downloaded successfully", "success");
            })
            .catch(err => showToast(err.message || "Export failed", "danger"));
    }
}

// Global instance
window.utilityManager = new UtilityManager();
document.addEventListener("DOMContentLoaded", () => {
    const tabEl = document.getElementById("nav-utilities-tab");
    if (tabEl) {
        tabEl.addEventListener("shown.bs.tab", () => {
            window.utilityManager.init();
        });
    }
});
