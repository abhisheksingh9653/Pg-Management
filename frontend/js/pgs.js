/**
 * PG Management (under Settings -> PG Properties) & Account helpers
 */
const PGs = {
  list: [],
  modal: null,

  async load() {
    this.list = await apiFetch("/pgs");
    this.populateDropdowns();
    this.renderSettingsTable();
    return this.list;
  },

  populateDropdowns() {
    const filterIds = [
      "dashPgFilter",
      "tenantPgFilter",
      "roomsPgFilter",
      "payPgFilter",
      "expPgFilter",
      "compPgFilter",
      "noticePgFilter",
    ];
    const allOpts = `<option value="">All PGs</option>` +
      this.list.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
    filterIds.forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        const cur = el.value;
        el.innerHTML = allOpts;
        if (cur) el.value = cur;
      }
    });

    const reqIds = ["tenPgId", "rmPgId", "trPgId", "cmpPgId"];
    const reqOpts = this.list.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
    reqIds.forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = reqOpts;
    });

    const optIds = ["expPgId", "ntcPgId"];
    const optOpts = `<option value="">All Properties</option>` + reqOpts;
    optIds.forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = optOpts;
    });
  },

  renderSettingsTable() {
    const tbody = document.getElementById("settingsPgTableBody");
    if (!tbody) return;
    if (!this.list.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="empty-state"><i class="bi bi-building"></i>No PGs added yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = this.list.map((p) => `
      <tr>
        <td class="fw-semibold">${esc(p.name)}</td>
        <td class="small text-muted">${esc([p.city, p.address].filter(Boolean).join(" - ") || "-")}</td>
        <td class="small">${esc(p.contact_number || "-")}</td>
        <td><span class="status-pill status-blue">${p.customer_count || 0}</span></td>
        <td><span class="status-pill ${p.status === "active" ? "status-green" : "status-gray"}">${esc(p.status)}</span></td>
        <td class="text-end text-nowrap">
          <button class="btn btn-sm btn-outline-secondary py-0 px-2" onclick="PGs.openModal(${p.id})"><i class="bi bi-pencil"></i></button>
          <button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1" onclick="PGs.remove(${p.id}, '${esc(p.name)}')"><i class="bi bi-trash"></i></button>
        </td>
      </tr>
    `).join("");
  },

  openModal(id = null) {
    if (!this.modal) this.modal = new bootstrap.Modal(document.getElementById("pgModal"));
    const pg = id ? this.list.find((p) => p.id === id) : null;
    document.getElementById("pgModalTitle").textContent = pg ? "Edit PG" : "Add PG";
    document.getElementById("pgId").value = pg ? pg.id : "";
    document.getElementById("pgName").value = pg ? pg.name : "";
    document.getElementById("pgCity").value = pg ? (pg.city || "") : "";
    document.getElementById("pgContact").value = pg ? (pg.contact_number || "") : "";
    document.getElementById("pgAddress").value = pg ? (pg.address || "") : "";
    document.getElementById("pgStatus").value = pg ? pg.status : "active";
    this.modal.show();
  },

  async save(e) {
    e.preventDefault();
    const id = document.getElementById("pgId").value;
    const payload = {
      name: document.getElementById("pgName").value.trim(),
      city: document.getElementById("pgCity").value.trim() || null,
      contact_number: document.getElementById("pgContact").value.trim() || null,
      address: document.getElementById("pgAddress").value.trim() || null,
      status: document.getElementById("pgStatus").value,
    };
    try {
      await apiFetch(id ? `/pgs/${id}` : "/pgs", { method: id ? "PUT" : "POST", body: payload });
      this.modal.hide();
      showToast(id ? "PG updated." : "PG added.");
      await this.load();
      await App.loadDashboard();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async remove(id, name) {
    if (!confirm(`Delete PG "${name}"?`)) return;
    try {
      await apiFetch(`/pgs/${id}`, { method: "DELETE" });
      showToast("PG deleted.");
      await this.load();
      await App.loadDashboard();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    document.getElementById("pgForm").addEventListener("submit", (e) => this.save(e));
    document.getElementById("changePasswordForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const cur = document.getElementById("curPwd").value;
      const np = document.getElementById("newPwd").value;
      const cp = document.getElementById("confirmPwd").value;
      if (np !== cp) {
        showToast("New passwords do not match.", "danger");
        return;
      }
      try {
        await apiFetch("/auth/change-password", {
          method: "POST",
          body: { current_password: cur, new_password: np },
        });
        e.target.reset();
        showToast("Password changed successfully.");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });
  },
};
