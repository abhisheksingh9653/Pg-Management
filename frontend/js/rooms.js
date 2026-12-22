/**
 * Room & Bed Management + Room Shifting
 */
const Rooms = {
  matrix: null,
  modal: null,
  transferModal: null,
  flatRooms: [],

  async load() {
    const pgId = document.getElementById("roomsPgFilter").value;
    const params = pgId ? `?pg_id=${pgId}` : "";
    this.matrix = await apiFetch(`/rooms/occupancy-matrix${params}`);
    this.render();
  },

  render() {
    const sum = this.matrix?.summary || {};
    document.getElementById("rmTotalRooms").textContent = sum.total_rooms ?? 0;
    document.getElementById("rmTotalBeds").textContent = sum.total_capacity_beds ?? 0;
    document.getElementById("rmOccupiedBeds").textContent = sum.occupied_beds ?? 0;
    document.getElementById("rmFreeBeds").textContent = sum.vacant_beds ?? 0;

    const floors = this.matrix?.floors || [];
    this.flatRooms = floors.flatMap((f) => f.rooms || []);

    const grid = document.getElementById("roomsGrid");
    if (!this.flatRooms.length) {
      grid.innerHTML = `<div class="col-12"><div class="panel empty-state"><i class="bi bi-door-open"></i>No rooms added yet. Click "Add Room" to get started.</div></div>`;
      return;
    }

    grid.innerHTML = this.flatRooms.map((r) => {
      const badgeCls = r.vacant_count === 0 ? "status-red" : (r.occupied_count > 0 ? "status-amber" : "status-green");
      const badgeText = r.vacant_count === 0 ? "Full" : `${r.vacant_count} Available`;
      const bedsHtml = (r.beds || []).map((b) => {
        if (b.is_occupied && b.customer) {
          return `
            <div class="bed-slot bed-occupied">
              <span><strong>${esc(b.bed_no)}</strong> &middot; ${esc(b.customer.name)}</span>
              <span class="small text-muted">Occupied</span>
            </div>
          `;
        }
        return `
          <div class="bed-slot bed-free">
            <span><strong>${esc(b.bed_no)}</strong></span>
            <span class="small fw-semibold">Available</span>
          </div>
        `;
      }).join("");

      const isVirtual = r.id <= 0;
      return `
        <div class="col-12 col-md-6 col-xl-4">
          <div class="room-card">
            <div class="d-flex justify-content-between align-items-start gap-2">
              <div>
                <div class="fw-bold">Room ${esc(r.room_number)}</div>
                <div class="small text-muted">${esc(r.pg_name)} &bull; ${r.sharing_type}-Sharing &bull; ${r.occupied_count}/${r.total_beds} occupied</div>
              </div>
              <span class="status-pill ${badgeCls}">${badgeText}</span>
            </div>
            <div class="d-flex flex-column gap-1">${bedsHtml}</div>
            <div class="d-flex justify-content-between align-items-center pt-2 border-top mt-auto">
              <span class="small text-muted">Rent: <strong>${formatINR(r.base_rent)}</strong></span>
              ${isVirtual
                ? `<span class="small text-muted">Auto-detected</span>`
                : `<div>
                    <button class="btn btn-sm btn-outline-secondary py-0 px-2" onclick="Rooms.openModal(${r.id})"><i class="bi bi-pencil"></i></button>
                    <button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1" onclick="Rooms.remove(${r.id}, '${esc(r.room_number)}')"><i class="bi bi-trash"></i></button>
                  </div>`
              }
            </div>
          </div>
        </div>
      `;
    }).join("");
  },

  openModal(id = null) {
    if (!this.modal) this.modal = new bootstrap.Modal(document.getElementById("roomModal"));
    if (!PGs.list.length) {
      showToast("Please add a PG property in Settings first.", "warning");
      return;
    }
    const r = id ? this.flatRooms.find((x) => x.id === id) : null;
    document.getElementById("roomModalTitle").textContent = r ? `Edit Room ${r.room_number}` : "Add Room";
    document.getElementById("rmId").value = r ? r.id : "";
    document.getElementById("rmPgId").value = r ? r.pg_id : (document.getElementById("roomsPgFilter").value || PGs.list[0].id);
    document.getElementById("rmPgId").disabled = !!r;
    document.getElementById("rmNumber").value = r ? r.room_number : "";
    document.getElementById("rmFloor").value = r ? r.floor : "1st Floor";
    document.getElementById("rmSharing").value = r ? r.sharing_type : 2;
    document.getElementById("rmRent").value = r ? r.base_rent : 0;
    this.modal.show();
  },

  async save(e) {
    e.preventDefault();
    const id = document.getElementById("rmId").value;
    const payload = {
      room_number: document.getElementById("rmNumber").value.trim(),
      floor: document.getElementById("rmFloor").value.trim() || "1st Floor",
      sharing_type: Number(document.getElementById("rmSharing").value),
      base_rent: Number(document.getElementById("rmRent").value || 0),
    };
    if (!id) payload.pg_id = Number(document.getElementById("rmPgId").value);
    try {
      await apiFetch(id ? `/rooms/${id}` : "/rooms", { method: id ? "PUT" : "POST", body: payload });
      this.modal.hide();
      showToast(id ? "Room updated." : "Room added.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async remove(id, roomNo) {
    if (!confirm(`Delete Room ${roomNo}?`)) return;
    try {
      await apiFetch(`/rooms/${id}`, { method: "DELETE" });
      showToast("Room deleted.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  async openTransferModal() {
    if (!this.transferModal) this.transferModal = new bootstrap.Modal(document.getElementById("transferModal"));
    const activeTenants = await apiFetch("/customers?status=active");
    if (!activeTenants.length) {
      showToast("No active tenants available to shift.", "warning");
      return;
    }
    document.getElementById("trTenantId").innerHTML = activeTenants
      .map((t) => `<option value="${t.id}" data-pg="${t.pg_id}">${esc(t.name)} (Room ${esc(t.room_no)} / ${esc(t.bed_no || "-")})</option>`)
      .join("");
    document.getElementById("trPgId").value = activeTenants[0].pg_id;
    document.getElementById("trRoom").value = "";
    document.getElementById("trBed").value = "Bed-A";
    document.getElementById("trRent").value = "";
    document.getElementById("trReason").value = "";
    this.transferModal.show();
  },

  async submitTransfer(e) {
    e.preventDefault();
    const newRent = document.getElementById("trRent").value;
    try {
      const res = await apiFetch("/rooms/transfer", {
        method: "POST",
        body: {
          customer_id: Number(document.getElementById("trTenantId").value),
          new_pg_id: Number(document.getElementById("trPgId").value),
          new_room_no: document.getElementById("trRoom").value.trim(),
          new_bed_no: document.getElementById("trBed").value.trim(),
          new_monthly_rent: newRent ? Number(newRent) : null,
          reason: document.getElementById("trReason").value.trim() || null,
        },
      });
      this.transferModal.hide();
      showToast(res.message || "Tenant shifted successfully.");
      await this.load();
    } catch (err) {
      showToast(err.message, "danger");
    }
  },

  init() {
    document.getElementById("roomsPgFilter").addEventListener("change", () => this.load());
    document.getElementById("roomForm").addEventListener("submit", (e) => this.save(e));
    document.getElementById("transferForm").addEventListener("submit", (e) => this.submitTransfer(e));
  },
};
