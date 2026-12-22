/**
 * Notices & Announcements
 */
const Notices = {
  list: [],
  modal: null,

  async load() {
    const pgId = document.getElementById("noticePgFilter").value;
    const params = pgId ? `?pg_id=${pgId}` : "";
    this.list = await apiFetch(`/notices${params}`);
    this.render();
  },

  render() {
    const container = document.getElementById("noticesList");
    if (!this.list.length) {
      container.innerHTML = `<div class="col-12"><div class="panel empty-state"><i class="bi bi-megaphone"></i>No notices posted yet.</div></div>`;
      return;
    }
    container.innerHTML = this.list.map((n) => `
      <div class="col-12 col-md-6">
        <div class="panel h-100">
          <div class="panel-body">
            <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
              <div>
                <h3 class="h6 fw-bold mb-1">
                  ${n.is_pinned ? `<i class="bi bi-pin-angle-fill text-primary me-1"></i>` : ""}${esc(n.title)}
                </h3>
                <div class="d-flex flex-wrap gap-1">
                  <span class="status-pill status-blue">${esc(n.category)}</span>
                  <span class="status-pill status-gray">${esc(n.pg_name || "All Properties")}</span>
                </div>
              </div>
              <div class="text-nowrap">
                <button class="btn btn-sm btn-outline-secondary py-0 px-2" onclick="Notices.openModal(${n.id})"><i class="bi bi-pencil"></i></button>
                <button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1" onclick="Notices.remove(${n.id})"><i class="bi bi-trash"></i></button>
              </div>
            </div>
            <p class="small mb-2" style="white-space:pre-line;">${esc(n.message)}</p>
            <div class="small text-muted">${formatDate(n.created_at)}</div>
          </div>
        </div>
      </div>
    `).join("");
  },

  openModal(id = null) {
    if (!this.modal) this.modal = new bootstrap.Modal(document.getElementById("noticeModal"));
    const n = id ? this.list.find((x) => x.id === id) : null;
    document.getElementById("noticeModalTitle").textContent = n ? "Edit Notice" : "Post Notice";
    document.getElementById("ntcId").value = n ? n.id : "";
    document.getElementById("ntcTitle").value = n ? n.title : "";
    const catSel = document.getElementById("ntcCategory");
    const targetCat = n ? n.category : "General";
    if (![...catSel.options].some((o) => o.value === targetCat)) {
      const opt = document.createElement("option");
      opt.value = targetCat;
      opt.textContent = targetCat;
      catSel.appendChild(opt);
    }
    catSel.value = targetCat;
    document.getElementById("ntcPgId").value = n && n.pg_id ? String(n.pg_id) : "";
    document.getElementById("ntcMessage").value = n ? n.message : "";
    document.getElementById("ntcPinned").checked = n ? !!n.is_pinned : false;
    this.modal.show();
  },

  async save(e) {
    e.preventDefault();
    const id = document.getElementById("ntcId").value;
    const pgVal = document.getElementById("ntcPgId").value;
    const payload = {
      title: document.getElementById("ntcTitle").value.trim(),
      category: document.getElementById("ntcCategory").value,
      pg_id: pgVal ? Number(pgVal) : (id ? 0 : null),
      message: document.getElementById("ntcMessage").value.trim(),
      is_pinned: document.getElementById("ntcPinned").checked,
      priority: "Normal",
    };
    try {
      await apiFetch(id ? `/notices/${id}` : "/notices", { method: id ? "PUT" : "POST", body: payload });
      this.modal.hide();
      showToast(id ? "Notice updated." : "Notice published.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async remove(id) {
    if (!confirm("Delete this notice?")) return;
    try {
      await apiFetch(`/notices/${id}`, { method: "DELETE" });
      showToast("Notice deleted.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    document.getElementById("noticePgFilter").addEventListener("change", () => this.load());
    document.getElementById("noticeForm").addEventListener("submit", (e) => this.save(e));
  },
};
