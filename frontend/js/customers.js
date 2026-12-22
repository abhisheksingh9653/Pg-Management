/**
 * Tenant Management (Add, Edit, Checkout with Deposit Settlement, Delete)
 */
const Tenants = {
  list: [],
  modal: null,
  checkoutModal: null,
  currentDeposit: 0,

  async load() {
    const search = document.getElementById("tenantSearch").value.trim();
    const pgId = document.getElementById("tenantPgFilter").value;
    const status = document.getElementById("tenantStatusFilter").value;
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (pgId) params.set("pg_id", pgId);
    if (status) params.set("status", status);

    this.list = await apiFetch(`/customers?${params.toString()}`);
    this.render();
    return this.list;
  },

  render() {
    const tbody = document.getElementById("tenantsTableBody");
    if (!this.list.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state"><i class="bi bi-people"></i>No tenants found.</td></tr>`;
      return;
    }
    tbody.innerHTML = this.list.map((c) => {
      const isActive = c.status === "active";
      const idLink = c.id_proof_document
        ? `<a href="${CONFIG.API_BASE_URL.replace("/api", "")}/uploads/${encodeURIComponent(c.id_proof_document)}" target="_blank" class="small text-decoration-none ms-1" title="View ID proof"><i class="bi bi-paperclip"></i></a>`
        : "";
      return `
        <tr>
          <td>
            <div class="fw-semibold">${esc(c.name)}${idLink}</div>
            <div class="small text-muted">${esc(c.phone)}</div>
          </td>
          <td>
            <div>${esc(c.pg_name || "-")}</div>
            <div class="small text-muted">Room ${esc(c.room_no)}${c.bed_no ? ` &bull; ${esc(c.bed_no)}` : ""}</div>
          </td>
          <td class="fw-medium">${formatINR(c.monthly_rent)}</td>
          <td>${formatINR(c.security_deposit)}</td>
          <td class="small">${formatDate(c.joining_date)}</td>
          <td>
            <span class="status-pill ${isActive ? "status-green" : "status-gray"}">
              ${isActive ? "Active" : "Checked Out"}
            </span>
          </td>
          <td class="text-end text-nowrap">
            ${isActive ? `<button class="btn btn-sm btn-outline-warning py-0 px-2" title="Check out" onclick="Tenants.openCheckout(${c.id})">Check Out</button>` : ""}
            <button class="btn btn-sm btn-outline-secondary py-0 px-2 ms-1" title="Edit" onclick="Tenants.openModal(${c.id})"><i class="bi bi-pencil"></i></button>
            <button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1" title="Delete" onclick="Tenants.remove(${c.id}, '${esc(c.name)}')"><i class="bi bi-trash"></i></button>
          </td>
        </tr>
      `;
    }).join("");
  },

  openModal(id = null) {
    if (!this.modal) this.modal = new bootstrap.Modal(document.getElementById("tenantModal"));
    if (!PGs.list.length) {
      showToast("Please add a PG property in Settings first.", "warning");
      return;
    }
    const c = id ? this.list.find((x) => x.id === id) : null;
    document.getElementById("tenantModalTitle").textContent = c ? "Edit Tenant" : "Add Tenant";
    document.getElementById("tenId").value = c ? c.id : "";
    document.getElementById("tenName").value = c ? c.name : "";
    document.getElementById("tenPhone").value = c ? c.phone : "";
    document.getElementById("tenPgId").value = c ? c.pg_id : PGs.list[0].id;
    document.getElementById("tenPgId").disabled = !!c;
    document.getElementById("tenRoom").value = c ? c.room_no : "";
    document.getElementById("tenBed").value = c ? (c.bed_no || "") : "";
    document.getElementById("tenRent").value = c ? c.monthly_rent : "";
    document.getElementById("tenDeposit").value = c ? c.security_deposit : 0;
    document.getElementById("tenJoinDate").value = c ? c.joining_date : todayISO();
    document.getElementById("tenEmName").value = c ? (c.emergency_contact_name || "") : "";
    document.getElementById("tenEmPhone").value = c ? (c.emergency_contact_phone || "") : "";
    document.getElementById("tenIdType").value = c ? (c.id_proof_type || "") : "";
    document.getElementById("tenIdNo").value = c ? (c.id_proof_number || "") : "";
    document.getElementById("tenIdFile").value = "";
    this.modal.show();
  },

  async save(e) {
    e.preventDefault();
    const id = document.getElementById("tenId").value;
    const payload = {
      name: document.getElementById("tenName").value.trim(),
      phone: document.getElementById("tenPhone").value.trim(),
      room_no: document.getElementById("tenRoom").value.trim(),
      bed_no: document.getElementById("tenBed").value.trim() || null,
      monthly_rent: Number(document.getElementById("tenRent").value || 0),
      security_deposit: Number(document.getElementById("tenDeposit").value || 0),
      joining_date: document.getElementById("tenJoinDate").value,
      emergency_contact_name: document.getElementById("tenEmName").value.trim() || null,
      emergency_contact_phone: document.getElementById("tenEmPhone").value.trim() || null,
      id_proof_type: document.getElementById("tenIdType").value || null,
      id_proof_number: document.getElementById("tenIdNo").value.trim() || null,
    };
    if (!id) {
      payload.pg_id = Number(document.getElementById("tenPgId").value);
      payload.status = "active";
    }

    try {
      const saved = await apiFetch(id ? `/customers/${id}` : "/customers", {
        method: id ? "PUT" : "POST",
        body: payload,
      });

      const fileInput = document.getElementById("tenIdFile");
      if (fileInput.files && fileInput.files[0]) {
        const fd = new FormData();
        fd.append("file", fileInput.files[0]);
        await apiFetch(`/customers/${saved.id}/upload-document`, { method: "POST", body: fd });
      }

      this.modal.hide();
      showToast(id ? "Tenant updated." : "Tenant added.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  openCheckout(id) {
    if (!this.checkoutModal) this.checkoutModal = new bootstrap.Modal(document.getElementById("checkoutModal"));
    const c = this.list.find((x) => x.id === id);
    if (!c) return;
    this.currentDeposit = Number(c.security_deposit || 0);
    document.getElementById("coTenantId").value = c.id;
    document.getElementById("coTenantName").textContent = c.name;
    document.getElementById("coDepositDisplay").textContent = formatINR(this.currentDeposit);
    document.getElementById("coDate").value = todayISO();
    document.getElementById("coDeductions").value = 0;
    document.getElementById("coMode").value = "UPI";
    document.getElementById("coRef").value = "";
    document.getElementById("coNotes").value = "";
    this.updateRefundPreview();
    this.checkoutModal.show();
  },

  updateRefundPreview() {
    const ded = Number(document.getElementById("coDeductions").value || 0);
    const refund = Math.max(0, this.currentDeposit - ded);
    const extra = Math.max(0, ded - this.currentDeposit);
    document.getElementById("coNetRefund").textContent = extra > 0
      ? `₹0 (Balance due: ${formatINR(extra)})`
      : formatINR(refund);
  },

  async submitCheckout(e) {
    e.preventDefault();
    const id = document.getElementById("coTenantId").value;
    try {
      const res = await apiFetch(`/customers/${id}/checkout`, {
        method: "POST",
        body: {
          leaving_date: document.getElementById("coDate").value,
          deductions: Number(document.getElementById("coDeductions").value || 0),
          refund_mode: document.getElementById("coMode").value,
          refund_reference: document.getElementById("coRef").value.trim() || null,
          deduction_notes: document.getElementById("coNotes").value.trim() || null,
        },
      });
      this.checkoutModal.hide();
      showToast(res.message || "Tenant checked out.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async remove(id, name) {
    if (!confirm(`Delete tenant "${name}" and their payment history?`)) return;
    try {
      await apiFetch(`/customers/${id}`, { method: "DELETE" });
      showToast("Tenant deleted.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    let timer = null;
    document.getElementById("tenantSearch").addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => this.load(), 250);
    });
    document.getElementById("tenantPgFilter").addEventListener("change", () => this.load());
    document.getElementById("tenantStatusFilter").addEventListener("change", () => this.load());
    document.getElementById("tenantForm").addEventListener("submit", (e) => this.save(e));
    document.getElementById("checkoutForm").addEventListener("submit", (e) => this.submitCheckout(e));
    document.getElementById("coDeductions").addEventListener("input", () => this.updateRefundPreview());
  },
};
