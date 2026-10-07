/**
 * agreements.js - Digital Rental Agreements, E-Signatures, Stamp Duty & Tenant Document Vault
 * Milestone 25: Pure Vanilla JS implementation with zero npm build tooling.
 */

class AgreementsManager {
    constructor() {
        this.agreements = [];
        this.documents = [];
        this.stats = null;
        this.properties = [];
        this.customers = [];
        this.currentView = "agreements"; // "agreements" or "documents"
        this.currentFilter = {
            pg_id: "",
            status: "All",
            expiring_days: "",
            search: ""
        };
        this.activeAgreement = null;
        this.activeDocument = null;
        this.initEventListeners();
    }

    init() {
        this.loadProperties();
        this.loadCustomers();
        this.loadStats();
        this.loadAgreements();
        this.loadDocuments();
    }

    initEventListeners() {
        // PG Filter
        const pgSelect = document.getElementById("agreement-pg-filter");
        if (pgSelect) {
            pgSelect.addEventListener("change", (e) => {
                this.currentFilter.pg_id = e.target.value;
                this.loadStats();
                this.loadAgreements();
                this.loadDocuments();
            });
        }

        // Status Filter Pills
        const statusPills = document.querySelectorAll(".agreement-status-pill");
        statusPills.forEach(pill => {
            pill.addEventListener("click", () => {
                statusPills.forEach(p => {
                    p.classList.remove("active", "btn-primary");
                    p.classList.add("btn-outline-secondary");
                });
                pill.classList.remove("btn-outline-secondary");
                pill.classList.add("active", "btn-primary");

                const statusVal = pill.getAttribute("data-status") || "All";
                if (statusVal === "expiring_soon") {
                    this.currentFilter.status = "All";
                    this.currentFilter.expiring_days = "30";
                } else {
                    this.currentFilter.status = statusVal;
                    this.currentFilter.expiring_days = "";
                }
                this.loadAgreements();
            });
        });

        // Search Input
        const searchInput = document.getElementById("agreement-search-input");
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener("input", (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    this.currentFilter.search = e.target.value.trim();
                    this.loadAgreements();
                }, 300);
            });
        }

        // Sub-desk View Switcher
        const viewAgreementsBtn = document.getElementById("view-subdesk-agreements");
        const viewDocumentsBtn = document.getElementById("view-subdesk-documents");
        if (viewAgreementsBtn && viewDocumentsBtn) {
            viewAgreementsBtn.addEventListener("click", () => {
                this.switchView("agreements");
            });
            viewDocumentsBtn.addEventListener("click", () => {
                this.switchView("documents");
            });
        }

        // Create Agreement Form Submission
        const createForm = document.getElementById("createAgreementForm");
        if (createForm) {
            createForm.addEventListener("submit", (e) => this.handleCreateAgreement(e));
        }

        // Start date change auto-calculates 11 months end date
        const startDateInput = document.getElementById("new-agr-start-date");
        if (startDateInput) {
            startDateInput.addEventListener("change", () => {
                this.autoCalculateEndDate("new-agr-start-date", "new-agr-end-date");
            });
        }

        // Customer selection auto-fills PG, Room, Bed, and Rent
        const custSelect = document.getElementById("new-agr-customer-id");
        if (custSelect) {
            custSelect.addEventListener("change", (e) => {
                this.handleCustomerSelection(e.target.value);
            });
        }

        // E-Sign Form Submission
        const signForm = document.getElementById("signAgreementForm");
        if (signForm) {
            signForm.addEventListener("submit", (e) => this.handleSignAgreement(e));
        }

        // Renew Form Submission
        const renewForm = document.getElementById("renewAgreementForm");
        if (renewForm) {
            renewForm.addEventListener("submit", (e) => this.handleRenewAgreement(e));
        }

        // Renew start date change auto-calculates 11 months end date
        const renewStartInput = document.getElementById("renew-start-date");
        if (renewStartInput) {
            renewStartInput.addEventListener("change", () => {
                this.autoCalculateEndDate("renew-start-date", "renew-end-date");
            });
        }

        // Upload Document Form Submission
        const uploadDocForm = document.getElementById("uploadDocumentForm");
        if (uploadDocForm) {
            uploadDocForm.addEventListener("submit", (e) => this.handleUploadDocument(e));
        }

        // Verify Document Form Submission
        const verifyDocForm = document.getElementById("verifyDocumentForm");
        if (verifyDocForm) {
            verifyDocForm.addEventListener("submit", (e) => this.handleVerifyDocument(e));
        }

        // CSV Export Button
        const exportBtn = document.getElementById("exportAgreementsCsvBtn");
        if (exportBtn) {
            exportBtn.addEventListener("click", () => this.exportCsv());
        }
    }

    switchView(viewName) {
        this.currentView = viewName;
        const agDesk = document.getElementById("agreementsSubdesk");
        const docDesk = document.getElementById("documentsSubdesk");
        const btnAg = document.getElementById("view-subdesk-agreements");
        const btnDoc = document.getElementById("view-subdesk-documents");

        if (viewName === "agreements") {
            if (agDesk) agDesk.classList.remove("d-none");
            if (docDesk) docDesk.classList.add("d-none");
            if (btnAg) {
                btnAg.classList.add("btn-primary", "text-white");
                btnAg.classList.remove("btn-outline-primary");
            }
            if (btnDoc) {
                btnDoc.classList.remove("btn-primary", "text-white");
                btnDoc.classList.add("btn-outline-primary");
            }
        } else {
            if (agDesk) agDesk.classList.add("d-none");
            if (docDesk) docDesk.classList.remove("d-none");
            if (btnDoc) {
                btnDoc.classList.add("btn-primary", "text-white");
                btnDoc.classList.remove("btn-outline-primary");
            }
            if (btnAg) {
                btnAg.classList.remove("btn-primary", "text-white");
                btnAg.classList.add("btn-outline-primary");
            }
        }
    }

    autoCalculateEndDate(startInputId, endInputId) {
        const startVal = document.getElementById(startInputId)?.value;
        if (!startVal) return;
        const s = new Date(startVal);
        if (isNaN(s.getTime())) return;

        // 11 calendar months later minus 1 day
        const end = new Date(s);
        end.setMonth(end.getMonth() + 11);
        end.setDate(end.getDate() - 1);

        const yyyy = end.getFullYear();
        const mm = String(end.getMonth() + 1).padStart(2, "0");
        const dd = String(end.getDate()).padStart(2, "0");
        const targetInput = document.getElementById(endInputId);
        if (targetInput) {
            targetInput.value = `${yyyy}-${mm}-${dd}`;
        }
    }

    async loadProperties() {
        try {
            const data = await apiFetch("/pgs");
            this.properties = Array.isArray(data) ? data : (data.items || []);
            this.populatePropertyDropdowns();
        } catch (err) {
            console.error("Failed to load properties for agreements:", err);
        }
    }

    populatePropertyDropdowns() {
        const selects = [
            document.getElementById("agreement-pg-filter"),
            document.getElementById("new-agr-pg-id"),
            document.getElementById("doc-pg-id")
        ];

        selects.forEach(sel => {
            if (!sel) return;
            const currentVal = sel.value;
            const isFilter = sel.id === "agreement-pg-filter";
            sel.innerHTML = isFilter ? '<option value="">All Properties / Branches</option>' : '<option value="">Select PG Property</option>';

            this.properties.forEach(pg => {
                const opt = document.createElement("option");
                opt.value = pg.id;
                opt.textContent = `${pg.name} (${pg.city || "Branch"})`;
                sel.appendChild(opt);
            });

            if (currentVal) sel.value = currentVal;
        });
    }

    async loadCustomers() {
        try {
            const data = await apiFetch("/customers");
            this.customers = Array.isArray(data) ? data : (data.items || []);
            this.populateCustomerDropdowns();
        } catch (err) {
            console.error("Failed to load customers for agreements:", err);
        }
    }

    populateCustomerDropdowns() {
        const selects = [
            document.getElementById("new-agr-customer-id"),
            document.getElementById("doc-customer-id")
        ];

        selects.forEach(sel => {
            if (!sel) return;
            sel.innerHTML = '<option value="">Select Resident / Tenant</option>';
            this.customers.forEach(c => {
                const opt = document.createElement("option");
                opt.value = c.id;
                opt.textContent = `${c.name} - Room ${c.room_number || "N/A"} (${c.phone})`;
                sel.appendChild(opt);
            });
        });
    }

    handleCustomerSelection(customerId) {
        if (!customerId) return;
        const cust = this.customers.find(c => String(c.id) === String(customerId));
        if (!cust) return;

        if (cust.pg_id) {
            const pgSel = document.getElementById("new-agr-pg-id");
            if (pgSel) pgSel.value = cust.pg_id;
        }
        const roomInput = document.getElementById("new-agr-room-no");
        if (roomInput && cust.room_number) roomInput.value = cust.room_number;

        const bedInput = document.getElementById("new-agr-bed-no");
        if (bedInput && cust.bed_number) bedInput.value = cust.bed_number;

        const rentInput = document.getElementById("new-agr-rent");
        if (rentInput && cust.monthly_rent) rentInput.value = cust.monthly_rent;

        const depositInput = document.getElementById("new-agr-deposit");
        if (depositInput && cust.deposit_amount) depositInput.value = cust.deposit_amount;
    }

    async loadStats() {
        try {
            let url = "/agreements/stats";
            if (this.currentFilter.pg_id) {
                url += `?pg_id=${this.currentFilter.pg_id}`;
            }
            this.stats = await apiFetch(url);
            this.renderStats();
        } catch (err) {
            console.error("Failed to load agreement stats:", err);
        }
    }

    renderStats() {
        if (!this.stats) return;

        const totalEl = document.getElementById("stat-total-agreements");
        const pendingEl = document.getElementById("stat-pending-agreements");
        const executedEl = document.getElementById("stat-executed-agreements");
        const expiringEl = document.getElementById("stat-expiring-agreements");
        const vaultEl = document.getElementById("stat-vault-documents");

        if (totalEl) totalEl.textContent = this.stats.total_agreements ?? 0;
        if (pendingEl) pendingEl.textContent = this.stats.pending_resident_signature ?? 0;
        if (executedEl) executedEl.textContent = this.stats.fully_executed ?? 0;
        if (expiringEl) expiringEl.textContent = this.stats.expiring_in_30_days ?? 0;
        if (vaultEl) vaultEl.textContent = this.stats.total_documents_in_vault ?? 0;

        // Update nav badge
        const expiringBadge = document.getElementById("agreementsExpiringBadge");
        if (expiringBadge) {
            const count = this.stats.expiring_in_30_days || 0;
            if (count > 0) {
                expiringBadge.textContent = count;
                expiringBadge.classList.remove("d-none");
            } else {
                expiringBadge.classList.add("d-none");
            }
        }
    }

    async loadAgreements() {
        try {
            let url = "/agreements";
            const params = new URLSearchParams();
            if (this.currentFilter.pg_id) params.append("pg_id", this.currentFilter.pg_id);
            if (this.currentFilter.status && this.currentFilter.status !== "All") params.append("status", this.currentFilter.status);
            if (this.currentFilter.expiring_days) params.append("expiring_days", this.currentFilter.expiring_days);
            if (this.currentFilter.search) params.append("search", this.currentFilter.search);

            if (params.toString()) url += `?${params.toString()}`;

            this.agreements = await apiFetch(url);
            this.renderAgreements();
        } catch (err) {
            console.error("Failed to load agreements:", err);
            const tbody = document.getElementById("agreementsTableBody");
            if (tbody) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger">Failed to load rental agreements: ${err.message}</td></tr>`;
            }
        }
    }

    renderAgreements() {
        const tbody = document.getElementById("agreementsTableBody");
        if (!tbody) return;

        if (!this.agreements || this.agreements.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-muted">
                        <i class="bi bi-file-earmark-text fs-1 d-block mb-2 text-secondary opacity-50"></i>
                        <span class="fw-semibold">No rental agreements found matching criteria.</span>
                        <div class="small mt-1">Click "Generate 11-Month Agreement" to draft an agreement with stamp duty.</div>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.agreements.map(a => {
            // Status Badge
            let statusBadge = "";
            if (a.status === "Fully Executed") {
                statusBadge = '<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-patch-check-fill me-1"></i>Fully Executed</span>';
            } else if (a.status === "Pending Resident Signature") {
                statusBadge = '<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i class="bi bi-pen me-1"></i>Pending Resident Sign</span>';
            } else if (a.status === "Renewed") {
                statusBadge = '<span class="badge bg-info-subtle text-info border border-info-subtle px-2 py-1"><i class="bi bi-arrow-repeat me-1"></i>Renewed</span>';
            } else if (a.status === "Expired") {
                statusBadge = '<span class="badge bg-danger-subtle text-danger border border-danger-subtle px-2 py-1"><i class="bi bi-exclamation-octagon me-1"></i>Expired</span>';
            } else {
                statusBadge = `<span class="badge bg-secondary-subtle text-secondary px-2 py-1">${a.status}</span>`;
            }

            // Expiry pill
            let expiryPill = "";
            if (a.days_remaining !== null && a.days_remaining !== undefined) {
                if (a.days_remaining < 0) {
                    expiryPill = `<span class="badge bg-danger text-white ms-1">Overdue ${Math.abs(a.days_remaining)}d</span>`;
                } else if (a.days_remaining <= 30) {
                    expiryPill = `<span class="badge bg-danger-subtle text-danger border border-danger-subtle ms-1"><i class="bi bi-hourglass-split me-1"></i>${a.days_remaining}d left</span>`;
                } else {
                    expiryPill = `<span class="badge bg-light text-muted border ms-1">${a.days_remaining}d left</span>`;
                }
            }

            // Seal preview
            let sealPreview = "";
            if (a.digital_seal_hash) {
                const shortSeal = a.digital_seal_hash.substring(0, 10) + "...";
                sealPreview = `<span class="badge bg-dark-subtle text-dark font-monospace" title="${a.digital_seal_hash}"><i class="bi bi-fingerprint me-1"></i>${shortSeal}</span>`;
            } else {
                sealPreview = '<span class="small text-muted font-monospace"><i class="bi bi-hourglass me-1"></i>Seal pending</span>';
            }

            // E-Stamp pill
            const stampPill = a.e_stamp_number 
                ? `<div class="small font-monospace text-primary fw-semibold"><i class="bi bi-award me-1"></i>${a.e_stamp_number} (₹${a.e_stamp_amount || 100})</div>`
                : '<div class="small text-muted">No stamp ref</div>';

            return `
                <tr>
                    <td class="ps-3">
                        <div class="fw-bold text-dark font-monospace">${a.agreement_number}</div>
                        <div class="small text-muted">Created ${new Date(a.created_at).toLocaleDateString()}</div>
                        ${stampPill}
                    </td>
                    <td>
                        <div class="fw-bold text-dark">${escapeHtml(a.customer_name || "Unknown Resident")}</div>
                        <div class="small text-muted">${escapeHtml(a.pg_name || "PG Property")}</div>
                        <div class="small text-secondary">Room: <span class="fw-semibold text-dark">${a.room_number || "N/A"}</span> | Bed: <span class="fw-semibold text-dark">${a.bed_number || "N/A"}</span></div>
                    </td>
                    <td>
                        <div class="fw-semibold text-dark">${a.start_date} <span class="text-muted">to</span> ${a.end_date}</div>
                        <div class="d-flex align-items-center mt-1">
                            <span class="small text-muted">11-Mo Lease</span>
                            ${expiryPill}
                        </div>
                    </td>
                    <td>
                        <div class="fw-bold text-success">₹${Number(a.monthly_rent || 0).toLocaleString()} <span class="small text-muted fw-normal">/mo</span></div>
                        <div class="small text-muted">Deposit: ₹${Number(a.security_deposit || 0).toLocaleString()}</div>
                    </td>
                    <td>
                        <div class="mb-1">${statusBadge}</div>
                        <div>${sealPreview}</div>
                    </td>
                    <td>
                        <div class="small text-dark">
                            <strong>Mgr:</strong> ${a.manager_signatory_name || "Signed"} 
                            <i class="bi bi-check-circle-fill text-success ms-1"></i>
                        </div>
                        <div class="small ${a.resident_signed_at ? "text-dark" : "text-danger"}">
                            <strong>Res:</strong> ${a.resident_signed_at ? `${a.resident_signatory_name || "Signed"} <i class="bi bi-check-circle-fill text-success ms-1"></i>` : '<span class="badge bg-warning-subtle text-warning-emphasis">Awaiting Sign</span>'}
                        </div>
                    </td>
                    <td class="pe-3 text-end">
                        <div class="btn-group btn-group-sm">
                            <button type="button" class="btn btn-outline-primary" title="View / Print Printable Agreement" onclick="window.agreementsManager.openViewModal(${a.id})">
                                <i class="bi bi-printer"></i>
                            </button>
                            ${!a.resident_signed_at ? `
                                <button type="button" class="btn btn-outline-warning" title="E-Sign on behalf of Resident" onclick="window.agreementsManager.openSignModal(${a.id}, 'resident')">
                                    <i class="bi bi-pen"></i>
                                </button>
                            ` : ""}
                            ${a.status !== "Renewed" ? `
                                <button type="button" class="btn btn-outline-success" title="1-Click Auto-Renewal (11 Months)" onclick="window.agreementsManager.openRenewModal(${a.id})">
                                    <i class="bi bi-arrow-repeat"></i>
                                </button>
                            ` : ""}
                            <button type="button" class="btn btn-outline-danger" title="Delete Agreement" onclick="window.agreementsManager.deleteAgreement(${a.id}, '${escapeHtml(a.agreement_number)}')">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    async loadDocuments() {
        try {
            let url = "/documents";
            const params = new URLSearchParams();
            if (this.currentFilter.pg_id) params.append("pg_id", this.currentFilter.pg_id);
            if (params.toString()) url += `?${params.toString()}`;

            this.documents = await apiFetch(url);
            this.renderDocuments();
        } catch (err) {
            console.error("Failed to load documents vault:", err);
            const tbody = document.getElementById("documentsTableBody");
            if (tbody) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-danger">Failed to load tenant document vault: ${err.message}</td></tr>`;
            }
        }
    }

    renderDocuments() {
        const tbody = document.getElementById("documentsTableBody");
        if (!tbody) return;

        if (!this.documents || this.documents.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" class="text-center py-5 text-muted">
                        <i class="bi bi-safe fs-1 d-block mb-2 text-secondary opacity-50"></i>
                        <span class="fw-semibold">No tenant documents in vault.</span>
                        <div class="small mt-1">Upload Government IDs, PAN cards, or police acknowledgments.</div>
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.documents.map(d => {
            let statusBadge = "";
            if (d.verification_status === "Verified / Approved") {
                statusBadge = '<span class="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i class="bi bi-shield-fill-check me-1"></i>Verified</span>';
            } else if (d.verification_status === "Rejected / Re-upload Required") {
                statusBadge = '<span class="badge bg-danger-subtle text-danger border border-danger-subtle px-2 py-1"><i class="bi bi-shield-x me-1"></i>Rejected</span>';
            } else {
                statusBadge = '<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i class="bi bi-hourglass-split me-1"></i>Pending Review</span>';
            }

            return `
                <tr>
                    <td class="ps-3">
                        <div class="fw-bold text-dark">${escapeHtml(d.customer_name || "Resident")}</div>
                        <div class="small text-muted">Cust ID: #${d.customer_id}</div>
                    </td>
                    <td>
                        <span class="badge bg-light text-dark border"><i class="bi bi-file-earmark-person me-1"></i>${escapeHtml(d.document_type)}</span>
                    </td>
                    <td>
                        <div class="fw-semibold text-dark">${escapeHtml(d.document_title)}</div>
                        <div class="small font-monospace text-muted">${escapeHtml(d.document_number || "No Document No")}</div>
                    </td>
                    <td>
                        <a href="${escapeHtml(d.file_url)}" target="_blank" class="btn btn-sm btn-outline-secondary rounded-pill px-3 py-1">
                            <i class="bi bi-box-arrow-up-right me-1"></i>View Asset
                        </a>
                    </td>
                    <td>
                        <div class="mb-1">${statusBadge}</div>
                        ${d.verified_at ? `<div class="small text-muted">By ${escapeHtml(d.verified_by || "Admin")} on ${new Date(d.verified_at).toLocaleDateString()}</div>` : ""}
                        ${d.rejection_reason ? `<div class="small text-danger mt-1"><strong>Reason:</strong> ${escapeHtml(d.rejection_reason)}</div>` : ""}
                    </td>
                    <td class="pe-3 text-end">
                        <div class="btn-group btn-group-sm">
                            <button type="button" class="btn btn-outline-success" title="Review & Verify Document" onclick="window.agreementsManager.openVerifyModal(${d.id})">
                                <i class="bi bi-shield-check"></i>
                            </button>
                            <button type="button" class="btn btn-outline-danger" title="Delete Document" onclick="window.agreementsManager.deleteDocument(${d.id}, '${escapeHtml(d.document_title)}')">
                                <i class="bi bi-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    openCreateAgreementModal() {
        const form = document.getElementById("createAgreementForm");
        if (form) form.reset();

        // Default start date to today
        const today = new Date().toISOString().split("T")[0];
        const startInput = document.getElementById("new-agr-start-date");
        if (startInput) {
            startInput.value = today;
            this.autoCalculateEndDate("new-agr-start-date", "new-agr-end-date");
        }

        // Random stamp duty ref
        const stampInput = document.getElementById("new-agr-stamp-number");
        if (stampInput) {
            stampInput.value = `IN-KA${Math.floor(100000000000 + Math.random() * 900000000000)}N`;
        }

        const modalEl = document.getElementById("createAgreementModal");
        if (modalEl) {
            const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        }
    }

    async handleCreateAgreement(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("submitCreateAgreementBtn");
        if (submitBtn) submitBtn.disabled = true;

        try {
            const payload = {
                customer_id: parseInt(document.getElementById("new-agr-customer-id").value, 10),
                pg_id: parseInt(document.getElementById("new-agr-pg-id").value, 10),
                room_number: document.getElementById("new-agr-room-no").value.trim() || undefined,
                bed_number: document.getElementById("new-agr-bed-no").value.trim() || undefined,
                start_date: document.getElementById("new-agr-start-date").value,
                end_date: document.getElementById("new-agr-end-date").value || undefined,
                lock_in_period_months: parseInt(document.getElementById("new-agr-lock-in").value, 10) || 1,
                notice_period_days: parseInt(document.getElementById("new-agr-notice-days").value, 10) || 30,
                monthly_rent: parseFloat(document.getElementById("new-agr-rent").value),
                security_deposit: parseFloat(document.getElementById("new-agr-deposit").value || 0),
                maintenance_charges: parseFloat(document.getElementById("new-agr-maintenance").value || 0),
                utility_terms: document.getElementById("new-agr-utility-terms").value.trim() || undefined,
                house_rules: document.getElementById("new-agr-house-rules").value.trim() || undefined,
                e_stamp_number: document.getElementById("new-agr-stamp-number").value.trim() || undefined,
                e_stamp_amount: parseFloat(document.getElementById("new-agr-stamp-amount").value || 100),
                manager_signatory_name: document.getElementById("new-agr-manager-name").value.trim() || "PG Manager",
                pre_sign_manager: document.getElementById("new-agr-presign").checked
            };

            const created = await apiFetch("/agreements", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            showToast(`Agreement ${created.agreement_number} generated successfully!`, "success");

            const modalEl = document.getElementById("createAgreementModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadAgreements();
        } catch (err) {
            console.error("Failed to create agreement:", err);
            showToast(`Error creating agreement: ${err.message}`, "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    openSignModal(agreementId, defaultRole = "resident") {
        const a = this.agreements.find(item => item.id === agreementId);
        if (!a) return;
        this.activeAgreement = a;

        document.getElementById("sign-agreement-id").value = a.id;
        document.getElementById("sign-agr-number").textContent = a.agreement_number;
        document.getElementById("sign-resident-name").textContent = a.customer_name || "Resident";
        document.getElementById("sign-pg-name").textContent = a.pg_name || "PG Property";
        document.getElementById("sign-tenure").textContent = `${a.start_date} to ${a.end_date}`;

        const roleSelect = document.getElementById("sign-role");
        if (roleSelect) roleSelect.value = defaultRole;

        const nameInput = document.getElementById("sign-signatory-name");
        if (nameInput) {
            nameInput.value = defaultRole === "resident" ? (a.customer_name || "") : "PG Property Manager";
        }

        const modalEl = document.getElementById("signAgreementModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleSignAgreement(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("submitSignAgreementBtn");
        if (submitBtn) submitBtn.disabled = true;

        try {
            const agreementId = document.getElementById("sign-agreement-id").value;
            const role = document.getElementById("sign-role").value;
            const signatory_name = document.getElementById("sign-signatory-name").value.trim();

            const updated = await apiFetch(`/agreements/${agreementId}/sign`, {
                method: "POST",
                body: JSON.stringify({ role, signatory_name })
            });

            if (updated.status === "Fully Executed") {
                showToast(`Agreement ${updated.agreement_number} signed & Fully Executed! Cryptographic Seal applied.`, "success");
            } else {
                showToast(`Agreement ${updated.agreement_number} signed by ${role}.`, "info");
            }

            const modalEl = document.getElementById("signAgreementModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadAgreements();
        } catch (err) {
            console.error("Failed to sign agreement:", err);
            showToast(`Error signing agreement: ${err.message}`, "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    async openViewModal(agreementId) {
        try {
            const printData = await apiFetch(`/agreements/${agreementId}/printable`);
            this.renderPrintableAgreement(printData);

            const modalEl = document.getElementById("viewAgreementModal");
            if (modalEl) {
                bootstrap.Modal.getOrCreateInstance(modalEl).show();
            }
        } catch (err) {
            console.error("Failed to load printable agreement:", err);
            showToast(`Failed to load agreement: ${err.message}`, "danger");
        }
    }

    renderPrintableAgreement(doc) {
        const container = document.getElementById("printableAgreementSheet");
        if (!container) return;

        container.innerHTML = `
            <div class="legal-agreement-document p-4 bg-white text-dark shadow-sm rounded border">
                <!-- E-Stamp Duty Header Banner -->
                <div class="stamp-duty-header border border-2 border-dark p-3 mb-4 rounded bg-light">
                    <div class="d-flex justify-content-between align-items-center border-bottom pb-2 mb-2">
                        <div>
                            <span class="badge bg-dark text-uppercase font-monospace mb-1">Government of India / State e-Stamp Certificate</span>
                            <h5 class="fw-bold mb-0 text-dark">CERTIFICATE OF E-STAMP DUTY</h5>
                        </div>
                        <div class="text-end">
                            <div class="font-monospace fw-bold text-primary fs-6">${doc.e_stamp_number || "IN-KA994820194829N"}</div>
                            <div class="badge bg-success-subtle text-success border border-success-subtle">Stamp Duty Paid: ₹${doc.e_stamp_amount || 100}</div>
                        </div>
                    </div>
                    <div class="row g-2 small">
                        <div class="col-6"><strong>First Party (Landlord / Licensor):</strong> ${escapeHtml(doc.landlord_name || doc.pg_name)}</div>
                        <div class="col-6"><strong>Second Party (Resident / Licensee):</strong> ${escapeHtml(doc.resident_name)}</div>
                        <div class="col-6"><strong>Property Location:</strong> ${escapeHtml(doc.pg_name)} - Room ${doc.room_number || "N/A"}, Bed ${doc.bed_number || "N/A"}</div>
                        <div class="col-6"><strong>Agreement Ref Number:</strong> <span class="font-monospace fw-bold">${doc.agreement_number}</span></div>
                    </div>
                </div>

                <!-- Title -->
                <div class="text-center my-4">
                    <h4 class="fw-bold text-uppercase text-decoration-underline" style="letter-spacing: 1px;">
                        RESIDENTIAL TENANCY & PG ACCOMMODATION AGREEMENT
                    </h4>
                    <p class="text-muted small">Standard 11-Month Periodic Tenancy Agreement under Indian Contract & Tenancy Law</p>
                </div>

                <!-- Recitals -->
                <div class="legal-body small lh-lg mb-4">
                    <p>
                        This Agreement is made on this <strong>${doc.start_date}</strong> between <strong>${escapeHtml(doc.landlord_name || doc.pg_name)}</strong> 
                        (hereinafter referred to as the <em>"Lessor / Licensor"</em>) of the ONE PART and 
                        <strong>${escapeHtml(doc.resident_name)}</strong>, resident of Room <strong>${doc.room_number || "N/A"}</strong>, 
                        Bed <strong>${doc.bed_number || "N/A"}</strong>, Mobile: <strong>${doc.resident_phone || "N/A"}</strong> 
                        (hereinafter referred to as the <em>"Lessee / Licensee"</em>) of the OTHER PART.
                    </p>

                    <h6 class="fw-bold text-dark mt-3 mb-2">1. TERMS AND DURATION OF TENANCY</h6>
                    <p>
                        The tenancy hereby agreed shall commence on <strong>${doc.start_date}</strong> and expire on 
                        <strong>${doc.end_date}</strong>, comprising a total duration of <strong>${doc.tenure_months || 11} calendar months</strong>. 
                        Upon completion of 11 months, this agreement may be renewed mutually subject to revised terms.
                    </p>

                    <h6 class="fw-bold text-dark mt-3 mb-2">2. RENT, SECURITY DEPOSIT & MAINTENANCE</h6>
                    <p>
                        The Lessee agrees to pay a monthly rent of <strong>₹${Number(doc.monthly_rent || 0).toLocaleString()}</strong> 
                        payable on or before the 5th day of every calendar month. An interest-free refundable security deposit of 
                        <strong>₹${Number(doc.security_deposit || 0).toLocaleString()}</strong> has been deposited with the Lessor. 
                        Maintenance charges are stipulated at <strong>₹${Number(doc.maintenance_charges || 0).toLocaleString()}</strong> per month.
                    </p>

                    <h6 class="fw-bold text-dark mt-3 mb-2">3. LOCK-IN PERIOD & NOTICE PERIOD</h6>
                    <p>
                        The lock-in period for this tenancy is <strong>${doc.lock_in_period_months || 1} month(s)</strong>. Either party may terminate 
                        this agreement after the lock-in period by giving a prior written notice of at least <strong>${doc.notice_period_days || 30} days</strong>.
                    </p>

                    <h6 class="fw-bold text-dark mt-3 mb-2">4. HOUSE RULES & UTILITY TERMS</h6>
                    <p>
                        <strong>Utility Terms:</strong> ${escapeHtml(doc.utility_terms || "Electricity per sub-meter reading, high-speed WiFi and water included in standard occupancy.")}
                    </p>
                    <p>
                        <strong>Code of Conduct:</strong> ${escapeHtml(doc.house_rules || "Zero tolerance for illicit substances, loud noise during night hours (10:30 PM - 6:00 AM), guest visits governed by PG visitor policy.")}
                    </p>
                </div>

                <!-- Signatures & Digital Seal Box -->
                <div class="border border-2 p-3 rounded bg-light mt-4">
                    <div class="row g-3">
                        <div class="col-6 border-end">
                            <h6 class="fw-bold text-dark mb-1"><i class="bi bi-pen-fill text-primary me-1"></i>LESSOR / PG MANAGER</h6>
                            <div class="small">Signatory: <strong>${escapeHtml(doc.manager_signatory_name || "PG Manager")}</strong></div>
                            <div class="small text-muted">Signed Date: ${doc.manager_signed_at ? new Date(doc.manager_signed_at).toLocaleString() : "Pending"}</div>
                            <div class="badge bg-success-subtle text-success border border-success-subtle mt-2">
                                <i class="bi bi-check-circle-fill me-1"></i>Digitally Signed
                            </div>
                        </div>
                        <div class="col-6">
                            <h6 class="fw-bold text-dark mb-1"><i class="bi bi-pen-fill text-warning-emphasis me-1"></i>LESSEE / RESIDENT</h6>
                            <div class="small">Signatory: <strong>${escapeHtml(doc.resident_signatory_name || doc.resident_name)}</strong></div>
                            <div class="small text-muted">Signed Date: ${doc.resident_signed_at ? new Date(doc.resident_signed_at).toLocaleString() : "Awaiting Signature"}</div>
                            <div class="small text-muted">IP Stamp: ${doc.resident_signature_ip || "127.0.0.1"}</div>
                            ${doc.resident_signed_at ? `
                                <div class="badge bg-success-subtle text-success border border-success-subtle mt-2">
                                    <i class="bi bi-check-circle-fill me-1"></i>Digitally Signed
                                </div>
                            ` : '<div class="badge bg-warning-subtle text-warning-emphasis mt-2">Signature Pending</div>'}
                        </div>
                    </div>

                    <!-- Digital Seal Stamp -->
                    ${doc.digital_seal_hash ? `
                        <div class="mt-3 pt-3 border-top d-flex align-items-center justify-content-between">
                            <div>
                                <span class="badge bg-dark font-monospace"><i class="bi bi-fingerprint me-1"></i>SHA-256 DIGITAL SEAL</span>
                                <div class="font-monospace small text-muted text-break mt-1" style="font-size: 0.75rem;">
                                    ${doc.digital_seal_hash}
                                </div>
                            </div>
                            <div class="text-end ps-3">
                                <span class="badge bg-success text-white px-3 py-2 fs-6">
                                    <i class="bi bi-patch-check-fill me-1"></i>AUTHENTICATED
                                </span>
                            </div>
                        </div>
                    ` : ""}
                </div>
            </div>
        `;
    }

    openRenewModal(agreementId) {
        const a = this.agreements.find(item => item.id === agreementId);
        if (!a) return;
        this.activeAgreement = a;

        document.getElementById("renew-agreement-id").value = a.id;
        document.getElementById("renew-agr-number").textContent = a.agreement_number;
        document.getElementById("renew-resident-name").textContent = a.customer_name || "Resident";
        document.getElementById("renew-old-dates").textContent = `${a.start_date} to ${a.end_date}`;

        // Calculate new start date (old end date + 1 day)
        const oldEnd = new Date(a.end_date);
        oldEnd.setDate(oldEnd.getDate() + 1);
        const yyyy = oldEnd.getFullYear();
        const mm = String(oldEnd.getMonth() + 1).padStart(2, "0");
        const dd = String(oldEnd.getDate()).padStart(2, "0");
        const newStartStr = `${yyyy}-${mm}-${dd}`;

        const renewStartInput = document.getElementById("renew-start-date");
        if (renewStartInput) {
            renewStartInput.value = newStartStr;
            this.autoCalculateEndDate("renew-start-date", "renew-end-date");
        }

        const rentInput = document.getElementById("renew-rent");
        if (rentInput) rentInput.value = a.monthly_rent;

        const depositInput = document.getElementById("renew-deposit");
        if (depositInput) depositInput.value = a.security_deposit;

        const stampInput = document.getElementById("renew-stamp-number");
        if (stampInput) {
            stampInput.value = `IN-KA${Math.floor(100000000000 + Math.random() * 900000000000)}N`;
        }

        const modalEl = document.getElementById("renewAgreementModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleRenewAgreement(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("submitRenewAgreementBtn");
        if (submitBtn) submitBtn.disabled = true;

        try {
            const agreementId = document.getElementById("renew-agreement-id").value;
            const payload = {
                new_start_date: document.getElementById("renew-start-date").value,
                new_end_date: document.getElementById("renew-end-date").value || undefined,
                monthly_rent: parseFloat(document.getElementById("renew-rent").value),
                security_deposit: parseFloat(document.getElementById("renew-deposit").value || 0),
                e_stamp_number: document.getElementById("renew-stamp-number").value.trim() || undefined,
                e_stamp_amount: parseFloat(document.getElementById("renew-stamp-amount").value || 100),
                notes: document.getElementById("renew-notes").value.trim() || undefined
            };

            const renewed = await apiFetch(`/agreements/${agreementId}/renew`, {
                method: "POST",
                body: JSON.stringify(payload)
            });

            showToast(`1-Click Auto-Renewal successful! New Agreement: ${renewed.agreement_number}`, "success");

            const modalEl = document.getElementById("renewAgreementModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadAgreements();
        } catch (err) {
            console.error("Failed to renew agreement:", err);
            showToast(`Error renewing agreement: ${err.message}`, "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    async deleteAgreement(agreementId, agreementNumber) {
        if (!confirm(`Are you sure you want to delete agreement ${agreementNumber}? This action cannot be undone.`)) {
            return;
        }

        try {
            await apiFetch(`/agreements/${agreementId}`, { method: "DELETE" });
            showToast(`Agreement ${agreementNumber} deleted successfully.`, "info");
            this.loadStats();
            this.loadAgreements();
        } catch (err) {
            console.error("Failed to delete agreement:", err);
            showToast(`Error deleting agreement: ${err.message}`, "danger");
        }
    }

    openUploadDocumentModal() {
        const form = document.getElementById("uploadDocumentForm");
        if (form) form.reset();

        const modalEl = document.getElementById("uploadDocumentModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleUploadDocument(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("submitUploadDocBtn");
        if (submitBtn) submitBtn.disabled = true;

        try {
            const payload = {
                customer_id: parseInt(document.getElementById("doc-customer-id").value, 10),
                pg_id: parseInt(document.getElementById("doc-pg-id").value, 10) || undefined,
                document_type: document.getElementById("doc-type").value,
                document_title: document.getElementById("doc-title").value.trim(),
                document_number: document.getElementById("doc-number").value.trim() || undefined,
                file_url: document.getElementById("doc-file-url").value.trim(),
                notes: document.getElementById("doc-notes").value.trim() || undefined
            };

            const created = await apiFetch("/documents", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            showToast(`Document "${created.document_title}" securely vaulted!`, "success");

            const modalEl = document.getElementById("uploadDocumentModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadDocuments();
        } catch (err) {
            console.error("Failed to upload document:", err);
            showToast(`Error uploading document: ${err.message}`, "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    openVerifyModal(docId) {
        const d = this.documents.find(item => item.id === docId);
        if (!d) return;
        this.activeDocument = d;

        document.getElementById("verify-doc-id").value = d.id;
        document.getElementById("verify-doc-title").textContent = d.document_title;
        document.getElementById("verify-doc-type").textContent = d.document_type;
        document.getElementById("verify-doc-resident").textContent = d.customer_name || "Resident";
        document.getElementById("verify-doc-url").href = d.file_url;

        const statusSelect = document.getElementById("verify-doc-status");
        if (statusSelect) statusSelect.value = d.verification_status;

        const reasonBox = document.getElementById("verify-rejection-box");
        const reasonInput = document.getElementById("verify-rejection-reason");
        if (statusSelect && reasonBox) {
            const toggleReason = () => {
                if (statusSelect.value === "Rejected / Re-upload Required") {
                    reasonBox.classList.remove("d-none");
                } else {
                    reasonBox.classList.add("d-none");
                }
            };
            statusSelect.onchange = toggleReason;
            toggleReason();
        }

        const modalEl = document.getElementById("verifyDocumentModal");
        if (modalEl) {
            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
    }

    async handleVerifyDocument(e) {
        e.preventDefault();
        const submitBtn = document.getElementById("submitVerifyDocBtn");
        if (submitBtn) submitBtn.disabled = true;

        try {
            const docId = document.getElementById("verify-doc-id").value;
            const status = document.getElementById("verify-doc-status").value;
            const rejection_reason = document.getElementById("verify-rejection-reason")?.value.trim() || undefined;

            await apiFetch(`/documents/${docId}/verify`, {
                method: "PUT",
                body: JSON.stringify({
                    status,
                    verified_by: "PG Manager / Compliance Desk",
                    rejection_reason
                })
            });

            showToast(`Tenant document verification status updated to "${status}".`, "success");

            const modalEl = document.getElementById("verifyDocumentModal");
            if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();

            this.loadStats();
            this.loadDocuments();
        } catch (err) {
            console.error("Failed to verify document:", err);
            showToast(`Error verifying document: ${err.message}`, "danger");
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    }

    async deleteDocument(docId, title) {
        if (!confirm(`Are you sure you want to remove "${title}" from the document vault?`)) {
            return;
        }

        try {
            await apiFetch(`/documents/${docId}`, { method: "DELETE" });
            showToast(`Document "${title}" removed from vault.`, "info");
            this.loadStats();
            this.loadDocuments();
        } catch (err) {
            console.error("Failed to delete document:", err);
            showToast(`Error deleting document: ${err.message}`, "danger");
        }
    }

    exportCsv() {
        let url = `${CONFIG.API_BASE_URL}/agreements/export`;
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
            a.download = `rental_agreements_register_${new Date().toISOString().split("T")[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            showToast("Rental Agreements Register exported successfully!", "success");
        })
        .catch(err => {
            console.error("CSV download error:", err);
            showToast(`Export error: ${err.message}`, "danger");
        });
    }
}

// Global instance
window.agreementsManager = new AgreementsManager();
document.addEventListener("DOMContentLoaded", () => {
    const tabBtn = document.getElementById("nav-agreements-tab");
    if (tabBtn) {
        tabBtn.addEventListener("shown.bs.tab", () => {
            window.agreementsManager.init();
        });
    }
});
