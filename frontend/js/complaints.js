/**
 * Complaints Management (Pending, In Progress, Resolved)
 */
const Complaints = {
  list: [],
  createModal: null,
  updateModal: null,

  async load() {
    const pgId = document.getElementById("compPgFilter").value;
    const status = document.getElementById("compStatusFilter").value;
    const params = new URLSearchParams();
    if (pgId) params.set("pg_id", pgId);
    if (status) params.set("status", status);

    const statsParams = pgId ? `?pg_id=${pgId}` : "";
    const [items, stats] = await Promise.all([
      apiFetch(`/complaints?${params.toString()}`),
      apiFetch(`/complaints/stats${statsParams}`),
    ]);
    this.list = items;
    document.getElementById("compStatPending").textContent = stats.open ?? 0;
    document.getElementById("compStatProgress").textContent = stats.in_progress ?? 0;
    document.getElementById("compStatResolved").textContent = stats.resolved ?? 0;
    this.render();
  },

  render() {
    const tbody = document.getElementById("complaintsTableBody");
    if (!this.list.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state"><i class="bi bi-check2-circle"></i>No complaints found.</td></tr>`;
      return;
    }
    tbody.innerHTML = this.list.map((c) => {
      const st = complaintStatusInfo(c.status);
      return `
        <tr>
          <td class="small text-nowrap">${formatDate(c.created_at)}</td>
          <td class="small">
            <div class="fw-semibold">Room ${esc(c.room_no)}</div>
            <div class="text-muted">${esc(c.pg_name || "-")}</div>
          </td>
          <td>
            <div class="fw-medium">${esc(c.title)}</div>
            ${c.description ? `<div class="small text-muted">${esc(c.description)}</div>` : ""}
            ${c.resolution_notes ? `<div class="small text-success mt-1">Note: ${esc(c.resolution_notes)}</div>` : ""}
          </td>
          <td><span class="status-pill ${st.cls}">${st.label}</span></td>
          <td class="text-end text-nowrap">
            <button class="btn btn-sm btn-outline-primary py-0 px-2" onclick="Complaints.openUpdateModal(${c.id})">Update</button>
          </td>
        </tr>
      `;
    }).join("");
  },

  openCreateModal() {
    if (!this.createModal) this.createModal = new bootstrap.Modal(document.getElementById("complaintCreateModal"));
    if (!PGs.list.length) {
      showToast("Please add a PG property in Settings first.", "warning");
      return;
    }
    document.getElementById("cmpPgId").value = PGs.list[0].id;
    document.getElementById("cmpRoom").value = "";
    document.getElementById("cmpTitle").value = "";
    document.getElementById("cmpCategory").value = "Plumbing";
    document.getElementById("cmpDesc").value = "";
    this.createModal.show();
  },

  async create(e) {
    e.preventDefault();
    try {
      await apiFetch("/complaints", {
        method: "POST",
        body: {
          pg_id: Number(document.getElementById("cmpPgId").value),
          room_no: document.getElementById("cmpRoom").value.trim(),
          title: document.getElementById("cmpTitle").value.trim(),
          category: document.getElementById("cmpCategory").value,
          description: document.getElementById("cmpDesc").value.trim() || null,
          priority: "Medium",
        },
      });
      this.createModal.hide();
      showToast("Complaint added.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  openUpdateModal(id) {
    if (!this.updateModal) this.updateModal = new bootstrap.Modal(document.getElementById("complaintUpdateModal"));
    const c = this.list.find((x) => x.id === id);
    if (!c) return;
    document.getElementById("cmpUpdId").value = c.id;
    document.getElementById("cmpUpdTitle").textContent = `Room ${c.room_no}: ${c.title}`;
    const raw = (c.status || "Open").toLowerCase();
    document.getElementById("cmpUpdStatus").value =
      raw === "resolved" ? "Resolved" : (raw === "in progress" ? "In Progress" : "Open");
    document.getElementById("cmpUpdNotes").value = c.resolution_notes || "";
    this.updateModal.show();
  },

  async update(e) {
    e.preventDefault();
    const id = document.getElementById("cmpUpdId").value;
    try {
      await apiFetch(`/complaints/${id}`, {
        method: "PUT",
        body: {
          status: document.getElementById("cmpUpdStatus").value,
          resolution_notes: document.getElementById("cmpUpdNotes").value.trim() || null,
        },
      });
      this.updateModal.hide();
      showToast("Complaint updated.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    document.getElementById("compPgFilter").addEventListener("change", () => this.load());
    document.getElementById("compStatusFilter").addEventListener("change", () => this.load());
    document.getElementById("complaintCreateForm").addEventListener("submit", (e) => this.create(e));
    document.getElementById("complaintUpdateForm").addEventListener("submit", (e) => this.update(e));
  },
};
