/**
 * Room & Bed Allocation Matrix Controller
 * Connects with /api/rooms endpoints.
 */

const RoomsManager = {
  matrixData: null,
  currentEditRoomId: null,
  currentDeleteRoomId: null,
  modals: {},

  init() {
    // Initialize Bootstrap Modals
    const addModalEl = document.getElementById("addRoomModal");
    const bulkModalEl = document.getElementById("bulkGenerateRoomsModal");
    const editModalEl = document.getElementById("editRoomModal");
    const deleteModalEl = document.getElementById("deleteRoomModal");
    const transferModalEl = document.getElementById("transferResidentModal");

    if (addModalEl && window.bootstrap) {
      this.modals.add = new bootstrap.Modal(addModalEl);
    }
    if (bulkModalEl && window.bootstrap) {
      this.modals.bulk = new bootstrap.Modal(bulkModalEl);
    }
    if (editModalEl && window.bootstrap) {
      this.modals.edit = new bootstrap.Modal(editModalEl);
    }
    if (deleteModalEl && window.bootstrap) {
      this.modals.delete = new bootstrap.Modal(deleteModalEl);
    }
    if (transferModalEl && window.bootstrap) {
      this.modals.transfer = new bootstrap.Modal(transferModalEl);
    }

    this.bindEvents();
    this.populatePgDropdowns();
    this.loadMatrix();
  },

  bindEvents() {
    // Add Room Form
    const addForm = document.getElementById("addRoomForm");
    if (addForm) {
      addForm.addEventListener("submit", (e) => this.submitAddRoom(e));
    }

    // Bulk Generate Rooms Form
    const bulkForm = document.getElementById("bulkGenerateRoomsForm");
    if (bulkForm) {
      bulkForm.addEventListener("submit", (e) => this.submitBulkRooms(e));
    }

    // Edit Room Form
    const editForm = document.getElementById("editRoomForm");
    if (editForm) {
      editForm.addEventListener("submit", (e) => this.submitEditRoom(e));
    }

    // Delete Confirmation
    const confirmDeleteBtn = document.getElementById("confirmDeleteRoomBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeleteRoom());
    }

    // Transfer Resident Form
    const transferForm = document.getElementById("transferResidentForm");
    if (transferForm) {
      transferForm.addEventListener("submit", (e) => this.submitTransfer(e));
    }

    // Filter Controls
    const pgFilter = document.getElementById("roomPgFilter");
    if (pgFilter) {
      pgFilter.addEventListener("change", () => this.loadMatrix());
    }

    const floorFilter = document.getElementById("roomFloorFilter");
    if (floorFilter) {
      floorFilter.addEventListener("change", () => this.loadMatrix());
    }

    const statusFilter = document.getElementById("roomStatusFilter");
    if (statusFilter) {
      statusFilter.addEventListener("change", () => this.renderMatrix());
    }

    const searchInput = document.getElementById("roomSearchInput");
    if (searchInput) {
      searchInput.addEventListener("input", () => this.debounce(() => this.renderMatrix(), 250));
    }

    const refreshBtn = document.getElementById("refreshRoomsBtn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => this.loadMatrix());
    }

    // Tab Shown Listener
    const roomsTabBtn = document.getElementById("nav-rooms-tab");
    if (roomsTabBtn) {
      roomsTabBtn.addEventListener("shown.bs.tab", () => {
        this.populatePgDropdowns();
        this.loadMatrix();
      });
    }

    // Transfer PG change handler for dynamic rooms dropdown
    const transferPgSelect = document.getElementById("transferNewPg");
    if (transferPgSelect) {
      transferPgSelect.addEventListener("change", () => this.populateTransferVacancies());
    }
  },

  debounceTimer: null,
  debounce(func, delay) {
    clearTimeout(this.debounceTimer);
    this.debounceTimer = setTimeout(func, delay);
  },

  async populatePgDropdowns() {
    try {
      const pgs = await apiFetch("/pgs");
      const filterSelect = document.getElementById("roomPgFilter");
      const addSelect = document.getElementById("addRoomPg");
      const bulkSelect = document.getElementById("bulkRoomPg");
      const transferPgSelect = document.getElementById("transferNewPg");

      const pgOptions = pgs
        .map((p) => `<option value="${p.id}">${this.escapeHtml(p.name)} (${this.escapeHtml(p.city)})</option>`)
        .join("");

      if (filterSelect) {
        const curVal = filterSelect.value;
        filterSelect.innerHTML = `<option value="all">All Properties</option>${pgOptions}`;
        if (curVal) filterSelect.value = curVal;
      }

      if (addSelect) addSelect.innerHTML = pgOptions;
      if (bulkSelect) bulkSelect.innerHTML = pgOptions;
      if (transferPgSelect) transferPgSelect.innerHTML = pgOptions;
    } catch (err) {
      console.warn("Could not load PGs for rooms dropdowns:", err);
    }
  },

  async loadMatrix() {
    const pgFilter = document.getElementById("roomPgFilter");
    const floorFilter = document.getElementById("roomFloorFilter");

    const pgId = pgFilter && pgFilter.value !== "all" ? pgFilter.value : "";
    const floor = floorFilter && floorFilter.value !== "all" ? floorFilter.value : "";

    let url = "/rooms/occupancy-matrix";
    const params = [];
    if (pgId) params.push(`pg_id=${encodeURIComponent(pgId)}`);
    if (floor) params.push(`floor=${encodeURIComponent(floor)}`);
    if (params.length > 0) url += `?${params.join("&")}`;

    const container = document.getElementById("roomsMatrixContainer");
    if (container) {
      container.innerHTML = `
        <div class="text-center py-5 text-muted">
          <div class="spinner-border spinner-border-sm text-primary me-2" role="status"></div>
          Building room and bed allocation matrix...
        </div>
      `;
    }

    try {
      this.matrixData = await apiFetch(url);
      this.renderSummary(this.matrixData.summary);
      this.renderMatrix();
    } catch (err) {
      console.error("Failed to load occupancy matrix:", err);
      if (container) {
        container.innerHTML = `
          <div class="alert alert-danger">
            <i class="bi bi-exclamation-triangle-fill me-2"></i> Failed to load rooms matrix: ${this.escapeHtml(err.message)}
          </div>
        `;
      }
    }
  },

  renderSummary(summary) {
    if (!summary) return;

    const totalRoomsEl = document.getElementById("matrixTotalRooms");
    const totalBedsEl = document.getElementById("matrixTotalBeds");
    const occupiedBedsEl = document.getElementById("matrixOccupiedBeds");
    const vacantBedsEl = document.getElementById("matrixVacantBeds");
    const occRateEl = document.getElementById("matrixOccupancyRate");
    const occProgressEl = document.getElementById("matrixOccupancyProgressBar");

    if (totalRoomsEl) totalRoomsEl.textContent = summary.total_rooms;
    if (totalBedsEl) totalBedsEl.textContent = summary.total_capacity_beds;
    if (occupiedBedsEl) occupiedBedsEl.textContent = summary.occupied_beds;
    if (vacantBedsEl) vacantBedsEl.textContent = summary.vacant_beds;
    if (occRateEl) occRateEl.textContent = `${summary.occupancy_rate_percent}%`;

    if (occProgressEl) {
      occProgressEl.style.width = `${summary.occupancy_rate_percent}%`;
      occProgressEl.className = "progress-bar";
      if (summary.occupancy_rate_percent >= 80) {
        occProgressEl.classList.add("bg-success");
      } else if (summary.occupancy_rate_percent >= 50) {
        occProgressEl.classList.add("bg-info");
      } else {
        occProgressEl.classList.add("bg-warning");
      }
    }
  },

  renderMatrix() {
    const container = document.getElementById("roomsMatrixContainer");
    if (!container || !this.matrixData) return;

    const statusFilter = document.getElementById("roomStatusFilter");
    const searchInput = document.getElementById("roomSearchInput");

    const statusVal = statusFilter ? statusFilter.value : "all";
    const searchVal = searchInput ? searchInput.value.trim().toLowerCase() : "";

    const floors = this.matrixData.floors || [];
    if (floors.length === 0) {
      container.innerHTML = `
        <div class="card border p-5 text-center text-muted rounded-3 shadow-sm">
          <div class="mb-3"><i class="bi bi-grid-3x3-gap fs-1 text-primary opacity-50"></i></div>
          <h5 class="fw-bold text-dark">No Rooms Configured</h5>
          <p class="small text-muted mb-3">Add rooms individually or use the rapid 1-click bulk room generator to build your visual floor plan.</p>
          <div class="d-flex justify-content-center gap-2">
            <button class="btn btn-outline-primary btn-sm rounded-pill" onclick="RoomsManager.openAddModal()">
              <i class="bi bi-plus-lg me-1"></i> Add Room
            </button>
            <button class="btn btn-primary btn-sm rounded-pill" onclick="RoomsManager.openBulkModal()">
              <i class="bi bi-lightning-charge-fill me-1"></i> Bulk Generate Rooms
            </button>
          </div>
        </div>
      `;
      return;
    }

    let renderedHtml = "";
    let visibleRoomsCount = 0;

    for (const floor of floors) {
      // Filter rooms in this floor
      const matchedRooms = floor.rooms.filter((rm) => {
        // Status match
        if (statusVal === "fully_occupied" && rm.vacant_count > 0) return false;
        if (statusVal === "vacancies" && rm.vacant_count === 0) return false;
        if (statusVal === "empty" && rm.occupied_count > 0) return false;

        // Search match
        if (searchVal) {
          const matchNum = rm.room_number.toLowerCase().includes(searchVal);
          const matchOcc = rm.beds.some((b) => b.customer && b.customer.name.toLowerCase().includes(searchVal));
          if (!matchNum && !matchOcc) return false;
        }

        return true;
      });

      if (matchedRooms.length === 0) continue;
      visibleRoomsCount += matchedRooms.length;

      renderedHtml += `
        <div class="mb-5">
          <!-- Floor Header -->
          <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
            <div class="d-flex align-items-center gap-2">
              <span class="floor-header-badge fw-bold small">
                <i class="bi bi-layers-fill me-1"></i> ${this.escapeHtml(floor.floor_name)}
              </span>
              <span class="text-muted small">
                (${matchedRooms.length} room${matchedRooms.length > 1 ? 's' : ''})
              </span>
            </div>
            <div class="small">
              <span class="badge bg-success-subtle text-success border border-success-subtle me-1">
                ${floor.occupied_beds} Occupied
              </span>
              <span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle">
                ${floor.vacant_beds} Vacant
              </span>
            </div>
          </div>

          <!-- Rooms Grid for this floor -->
          <div class="row g-3">
            ${matchedRooms.map((rm) => this.renderRoomCard(rm)).join("")}
          </div>
        </div>
      `;
    }

    if (visibleRoomsCount === 0) {
      container.innerHTML = `
        <div class="card border p-4 text-center text-muted rounded-3 shadow-sm">
          <i class="bi bi-search fs-2 opacity-50 mb-2"></i>
          <div class="fw-semibold">No rooms match your filter criteria</div>
          <div class="small text-muted">Try resetting search keywords or status filters.</div>
        </div>
      `;
      return;
    }

    container.innerHTML = renderedHtml;
  },

  renderRoomCard(rm) {
    const isFull = rm.vacant_count === 0;
    const isEmpty = rm.occupied_count === 0;

    let badgeClass = "bg-warning-subtle text-warning-emphasis border border-warning-subtle";
    if (isFull) badgeClass = "bg-success-subtle text-success border border-success-subtle";
    if (isEmpty) badgeClass = "bg-secondary-subtle text-secondary border border-secondary-subtle";

    const amenitiesHtml = `
      <div class="d-flex align-items-center gap-1 small text-muted">
        ${rm.has_attached_bathroom ? '<span title="Attached Washroom" class="badge bg-light text-secondary border">🚿 Bath</span>' : ''}
        ${rm.has_ac ? '<span title="Air Conditioner" class="badge bg-light text-primary border">❄️ AC</span>' : ''}
        ${rm.has_balcony ? '<span title="Balcony View" class="badge bg-light text-success border">🌿 Balcony</span>' : ''}
      </div>
    `;

    return `
      <div class="col-md-6 col-lg-4">
        <div class="room-matrix-card h-100 d-flex flex-column">
          <!-- Room Card Header -->
          <div class="p-3 border-bottom bg-light bg-opacity-50 d-flex justify-content-between align-items-start">
            <div>
              <div class="d-flex align-items-center gap-2 mb-1">
                <h5 class="fw-bold text-dark mb-0">Room ${this.escapeHtml(rm.room_number)}</h5>
                <span class="badge bg-primary-subtle text-primary border border-primary-subtle small">
                  ${rm.sharing_type}-Sharing
                </span>
              </div>
              <div class="text-muted small" style="font-size: 0.72rem;">
                <i class="bi bi-building me-1"></i> ${this.escapeHtml(rm.pg_name)} | Rent: ₹${rm.base_rent.toLocaleString("en-IN")}/mo
              </div>
            </div>

            <div class="d-flex align-items-center gap-1">
              <span class="badge ${badgeClass} small" style="font-size: 0.72rem;">
                ${this.escapeHtml(rm.status)}
              </span>

              ${rm.id > 0 ? `
                <div class="dropdown">
                  <button class="btn btn-link btn-sm text-secondary p-0 ms-1" type="button" data-bs-toggle="dropdown" aria-expanded="false">
                    <i class="bi bi-three-dots-vertical"></i>
                  </button>
                  <ul class="dropdown-menu dropdown-menu-end shadow-sm small">
                    <li>
                      <a class="dropdown-item" href="#" onclick="RoomsManager.openEditModal(${rm.id}); return false;">
                        <i class="bi bi-pencil me-2 text-primary"></i> Edit Room
                      </a>
                    </li>
                    <li>
                      <a class="dropdown-item text-danger" href="#" onclick="RoomsManager.openDeleteModal(${rm.id}, '${this.escapeHtml(rm.room_number)}'); return false;">
                        <i class="bi bi-trash3 me-2"></i> Delete Room
                      </a>
                    </li>
                  </ul>
                </div>
              ` : ''}
            </div>
          </div>

          <!-- Amenities Mini Row -->
          <div class="px-3 pt-2 pb-1">
            ${amenitiesHtml}
          </div>

          <!-- Beds Slot Container -->
          <div class="p-3 flex-grow-1 d-flex flex-column gap-2">
            ${rm.beds.map((b) => this.renderBedSlot(b, rm)).join("")}
          </div>
        </div>
      </div>
    `;
  },

  renderBedSlot(bed, room) {
    if (bed.is_occupied && bed.customer) {
      const c = bed.customer;
      return `
        <div class="bed-slot-card bed-slot-occupied d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <div class="rounded-circle bg-success text-white d-flex align-items-center justify-content-center" style="width: 32px; height: 32px;">
              <i class="bi bi-person-fill fs-6"></i>
            </div>
            <div>
              <div class="fw-bold text-dark small mb-0">${this.escapeHtml(c.name)}</div>
              <div class="text-muted small" style="font-size: 0.7rem;">
                <span class="badge bg-success-subtle text-success py-0 px-1 me-1">${this.escapeHtml(bed.bed_no)}</span>
                <i class="bi bi-telephone text-muted"></i> ${this.escapeHtml(c.phone)}
              </div>
            </div>
          </div>

          <div>
            <button
              type="button"
              class="btn btn-outline-secondary btn-xs py-1 px-2 rounded-pill small"
              onclick="RoomsManager.openTransferModal(${c.id}, ${room.pg_id}, '${this.escapeHtml(room.room_number)}', '${this.escapeHtml(bed.bed_no)}')"
              title="Transfer to another room/bed"
            >
              <i class="bi bi-arrow-left-right"></i> Transfer
            </button>
          </div>
        </div>
      `;
    } else {
      return `
        <div class="bed-slot-card bed-slot-vacant d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <div class="rounded-circle bg-light border text-secondary d-flex align-items-center justify-content-center" style="width: 32px; height: 32px;">
              <i class="bi bi-layout-sidebar-inset fs-6"></i>
            </div>
            <div>
              <div class="fw-semibold text-secondary small">${this.escapeHtml(bed.bed_no)}</div>
              <div class="text-muted small" style="font-size: 0.7rem;">Vacant Bed Available</div>
            </div>
          </div>

          <div>
            <button
              type="button"
              class="btn btn-outline-primary btn-xs py-1 px-2 rounded-pill small"
              onclick="RoomsManager.quickAssignVacantBed(${room.pg_id}, '${this.escapeHtml(room.room_number)}', '${this.escapeHtml(bed.bed_no)}')"
              title="Register resident into this vacant bed"
            >
              <i class="bi bi-plus-lg"></i> Assign
            </button>
          </div>
        </div>
      `;
    }
  },

  openAddModal() {
    const form = document.getElementById("addRoomForm");
    if (form) form.reset();

    const alertEl = document.getElementById("addRoomAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.add) this.modals.add.show();
  },

  async submitAddRoom(e) {
    e.preventDefault();
    const alertEl = document.getElementById("addRoomAlert");
    const spinner = document.getElementById("addRoomSpinner");
    const submitBtn = document.getElementById("addRoomSubmitBtn");

    if (alertEl) alertEl.classList.add("d-none");

    const pgId = parseInt(document.getElementById("addRoomPg").value, 10);
    const roomNumber = document.getElementById("addRoomNumber").value.trim();
    const floor = document.getElementById("addRoomFloor").value.trim();
    const sharingType = parseInt(document.getElementById("addRoomSharing").value, 10);
    const baseRent = parseFloat(document.getElementById("addRoomRent").value);
    const hasBath = document.getElementById("addRoomBath").checked;
    const hasAc = document.getElementById("addRoomAc").checked;
    const hasBalcony = document.getElementById("addRoomBalcony").checked;

    if (!roomNumber || isNaN(pgId) || isNaN(sharingType)) {
      if (alertEl) {
        alertEl.textContent = "Please provide valid room details.";
        alertEl.classList.remove("d-none");
      }
      return;
    }

    const payload = {
      pg_id: pgId,
      room_number: roomNumber,
      floor: floor || "1st Floor",
      sharing_type: sharingType,
      base_rent: isNaN(baseRent) ? 0.0 : baseRent,
      has_attached_bathroom: hasBath,
      has_ac: hasAc,
      has_balcony: hasBalcony,
    };

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      await apiFetch("/rooms", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast(`Room ${roomNumber} created successfully!`, "success");
      if (this.modals.add) this.modals.add.hide();
      this.loadMatrix();
    } catch (err) {
      console.error("Failed to create room:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to create room.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openBulkModal() {
    const form = document.getElementById("bulkGenerateRoomsForm");
    if (form) form.reset();

    const alertEl = document.getElementById("bulkRoomsAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.bulk) this.modals.bulk.show();
  },

  async submitBulkRooms(e) {
    e.preventDefault();
    const alertEl = document.getElementById("bulkRoomsAlert");
    const spinner = document.getElementById("bulkRoomsSpinner");
    const submitBtn = document.getElementById("bulkRoomsSubmitBtn");

    if (alertEl) alertEl.classList.add("d-none");

    const pgId = parseInt(document.getElementById("bulkRoomPg").value, 10);
    const floor = document.getElementById("bulkRoomFloor").value.trim();
    const prefix = document.getElementById("bulkRoomPrefix").value.trim();
    const startNum = parseInt(document.getElementById("bulkRoomStart").value, 10);
    const count = parseInt(document.getElementById("bulkRoomCount").value, 10);
    const sharingType = parseInt(document.getElementById("bulkRoomSharing").value, 10);
    const baseRent = parseFloat(document.getElementById("bulkRoomRent").value);
    const hasBath = document.getElementById("bulkRoomBath").checked;
    const hasAc = document.getElementById("bulkRoomAc").checked;
    const hasBalcony = document.getElementById("bulkRoomBalcony").checked;

    const payload = {
      pg_id: pgId,
      floor: floor || "1st Floor",
      prefix: prefix,
      start_number: startNum || 1,
      count: count || 5,
      sharing_type: sharingType || 2,
      base_rent: isNaN(baseRent) ? 8000.0 : baseRent,
      has_attached_bathroom: hasBath,
      has_ac: hasAc,
      has_balcony: hasBalcony,
    };

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      const res = await apiFetch("/rooms/bulk-generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast(res.message || "Bulk rooms created successfully!", "success");
      if (this.modals.bulk) this.modals.bulk.hide();
      this.loadMatrix();
    } catch (err) {
      console.error("Bulk generate failed:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to generate rooms.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async openEditModal(roomId) {
    this.currentEditRoomId = roomId;
    const alertEl = document.getElementById("editRoomAlert");
    if (alertEl) alertEl.classList.add("d-none");

    try {
      const room = await apiFetch(`/rooms/${roomId}`);
      document.getElementById("editRoomId").value = room.id;
      document.getElementById("editRoomNumber").value = room.room_number;
      document.getElementById("editRoomFloor").value = room.floor;
      document.getElementById("editRoomSharing").value = room.sharing_type;
      document.getElementById("editRoomRent").value = room.base_rent;
      document.getElementById("editRoomBath").checked = room.has_attached_bathroom;
      document.getElementById("editRoomAc").checked = room.has_ac;
      document.getElementById("editRoomBalcony").checked = room.has_balcony;

      if (this.modals.edit) this.modals.edit.show();
    } catch (err) {
      this.showToast(`Failed to load room details: ${err.message}`, "danger");
    }
  },

  async submitEditRoom(e) {
    e.preventDefault();
    const id = this.currentEditRoomId;
    const alertEl = document.getElementById("editRoomAlert");
    const spinner = document.getElementById("editRoomSpinner");
    const submitBtn = document.getElementById("editRoomSubmitBtn");

    if (alertEl) alertEl.classList.add("d-none");

    const payload = {
      room_number: document.getElementById("editRoomNumber").value.trim(),
      floor: document.getElementById("editRoomFloor").value.trim(),
      sharing_type: parseInt(document.getElementById("editRoomSharing").value, 10),
      base_rent: parseFloat(document.getElementById("editRoomRent").value),
      has_attached_bathroom: document.getElementById("editRoomBath").checked,
      has_ac: document.getElementById("editRoomAc").checked,
      has_balcony: document.getElementById("editRoomBalcony").checked,
    };

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      await apiFetch(`/rooms/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });

      this.showToast("Room configuration updated successfully!", "success");
      if (this.modals.edit) this.modals.edit.hide();
      this.loadMatrix();
    } catch (err) {
      console.error("Failed to update room:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to update room.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openDeleteModal(roomId, roomNumber) {
    this.currentDeleteRoomId = roomId;
    const nameEl = document.getElementById("deleteRoomNumberDisplay");
    if (nameEl) nameEl.textContent = roomNumber;
    if (this.modals.delete) this.modals.delete.show();
  },

  async confirmDeleteRoom() {
    if (!this.currentDeleteRoomId) return;

    const spinner = document.getElementById("deleteRoomSpinner");
    const confirmBtn = document.getElementById("confirmDeleteRoomBtn");

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (confirmBtn) confirmBtn.disabled = true;

      await apiFetch(`/rooms/${this.currentDeleteRoomId}`, {
        method: "DELETE",
      });

      this.showToast("Room deleted successfully.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      this.loadMatrix();
    } catch (err) {
      console.error("Failed to delete room:", err);
      this.showToast(err.message || "Failed to delete room.", "danger");
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (confirmBtn) confirmBtn.disabled = false;
    }
  },

  async openTransferModal(customerId, defaultPgId, defaultRoomNo, defaultBedNo) {
    const alertEl = document.getElementById("transferResidentAlert");
    if (alertEl) alertEl.classList.add("d-none");

    const residentSelect = document.getElementById("transferCustomerSelect");
    const transferPgSelect = document.getElementById("transferNewPg");

    try {
      // Pre-populate active residents list
      const customers = await apiFetch("/customers?status=active");
      if (residentSelect) {
        residentSelect.innerHTML = customers
          .map((c) => `<option value="${c.id}" ${c.id === customerId ? 'selected' : ''}>${this.escapeHtml(c.name)} (Room ${this.escapeHtml(c.room_no)}, ${this.escapeHtml(c.pg_name || 'PG')})</option>`)
          .join("");
      }

      if (transferPgSelect && defaultPgId) {
        transferPgSelect.value = defaultPgId;
      }

      await this.populateTransferVacancies();

      if (this.modals.transfer) this.modals.transfer.show();
    } catch (err) {
      this.showToast(`Failed to open transfer dialog: ${err.message}`, "danger");
    }
  },

  async populateTransferVacancies() {
    const transferPgSelect = document.getElementById("transferNewPg");
    const vacancySelect = document.getElementById("transferVacancySelect");
    if (!transferPgSelect || !vacancySelect) return;

    const pgId = transferPgSelect.value;
    try {
      const vacancies = await apiFetch(`/rooms/vacancies?pg_id=${encodeURIComponent(pgId)}`);
      if (vacancies.length === 0) {
        vacancySelect.innerHTML = '<option value="">-- No Vacant Beds in this Property --</option>';
      } else {
        vacancySelect.innerHTML = vacancies
          .map((v) => `<option value="${v.room_number}||${v.bed_no}||${v.base_rent}">Room ${v.room_number} (${v.floor}) - ${v.bed_no} (Rent: ₹${v.base_rent})</option>`)
          .join("");
      }
    } catch (err) {
      console.warn("Failed to load vacancies:", err);
    }
  },

  async submitTransfer(e) {
    e.preventDefault();
    const alertEl = document.getElementById("transferResidentAlert");
    const spinner = document.getElementById("transferResidentSpinner");
    const submitBtn = document.getElementById("transferResidentSubmitBtn");

    if (alertEl) alertEl.classList.add("d-none");

    const customerId = parseInt(document.getElementById("transferCustomerSelect").value, 10);
    const newPgId = parseInt(document.getElementById("transferNewPg").value, 10);
    const vacancyVal = document.getElementById("transferVacancySelect").value;
    const reason = document.getElementById("transferReason").value.trim();

    if (!vacancyVal) {
      if (alertEl) {
        alertEl.textContent = "Please select a vacant room and bed destination.";
        alertEl.classList.remove("d-none");
      }
      return;
    }

    const [newRoomNo, newBedNo, baseRent] = vacancyVal.split("||");

    const payload = {
      customer_id: customerId,
      new_pg_id: newPgId,
      new_room_no: newRoomNo,
      new_bed_no: newBedNo,
      new_monthly_rent: parseFloat(baseRent) || null,
      reason: reason || "Room transfer requested by manager",
    };

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      const res = await apiFetch("/rooms/transfer", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast(res.message || "Resident transferred successfully!", "success");
      if (this.modals.transfer) this.modals.transfer.hide();
      this.loadMatrix();
    } catch (err) {
      console.error("Transfer failed:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to transfer resident.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  quickAssignVacantBed(pgId, roomNo, bedNo) {
    // Switch to Residents tab and open Add Customer modal with prefilled Room & Bed
    const custTabBtn = document.getElementById("nav-customers-tab");
    if (custTabBtn) {
      const tab = new bootstrap.Tab(custTabBtn);
      tab.show();
    }

    setTimeout(() => {
      if (typeof CustomersManager !== "undefined" && CustomersManager.openAddModal) {
        CustomersManager.openAddModal();
        const pgSelect = document.getElementById("addCustomerPgId");
        const roomInput = document.getElementById("addCustomerRoom");
        const bedInput = document.getElementById("addCustomerBed");

        if (pgSelect) pgSelect.value = pgId;
        if (roomInput) roomInput.value = roomNo;
        if (bedInput) bedInput.value = bedNo;
      }
    }, 150);
  },

  showToast(message, type = "info") {
    if (typeof PGsManager !== "undefined" && PGsManager.showToast) {
      PGsManager.showToast(message, type);
    }
  },

  escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  },
};

// Initialize RoomsManager on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  RoomsManager.init();
});
