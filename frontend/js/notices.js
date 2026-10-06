/**
 * Digital Notice Board & WhatsApp Announcements Manager
 * Connects with /api/notices endpoints (creation, pinning, priority, property targeting, WhatsApp broadcast)
 */

const NoticesManager = {
  notices: [],
  filteredNotices: [],
  currentEditNotice: null,
  currentDeleteId: null,
  currentBroadcastNotice: null,
  currentBroadcastText: "",
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const addModalEl = document.getElementById("addNoticeModal");
    const editModalEl = document.getElementById("editNoticeModal");
    const deleteModalEl = document.getElementById("deleteNoticeModal");
    const broadcastModalEl = document.getElementById("broadcastNoticeModal");

    if (addModalEl && window.bootstrap) {
      this.modals.add = new bootstrap.Modal(addModalEl);
    }
    if (editModalEl && window.bootstrap) {
      this.modals.edit = new bootstrap.Modal(editModalEl);
    }
    if (deleteModalEl && window.bootstrap) {
      this.modals.delete = new bootstrap.Modal(deleteModalEl);
    }
    if (broadcastModalEl && window.bootstrap) {
      this.modals.broadcast = new bootstrap.Modal(broadcastModalEl);
    }

    this.bindEvents();
    this.loadNotices();
  },

  bindEvents() {
    // Add Notice Form Submit
    const addForm = document.getElementById("addNoticeForm");
    if (addForm) {
      addForm.addEventListener("submit", (e) => this.submitAddNotice(e));
    }

    // Edit Notice Form Submit
    const editForm = document.getElementById("editNoticeForm");
    if (editForm) {
      editForm.addEventListener("submit", (e) => this.submitEditNotice(e));
    }

    // Delete Notice Confirm Button
    const confirmDeleteBtn = document.getElementById("confirmDeleteNoticeBtn");
    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener("click", () => this.confirmDeleteNotice());
    }

    // Copy WhatsApp Broadcast Text Button
    const copyBroadcastBtn = document.getElementById("copyBroadcastTextBtn");
    if (copyBroadcastBtn) {
      copyBroadcastBtn.addEventListener("click", () => this.copyBroadcastText());
    }

    // Filter controls
    const searchInput = document.getElementById("noticeSearchInput");
    const pgFilter = document.getElementById("noticePgFilter");
    const categoryFilter = document.getElementById("noticeCategoryFilter");
    const priorityFilter = document.getElementById("noticePriorityFilter");
    const refreshBtn = document.getElementById("refreshNoticesBtn");

    if (searchInput) {
      searchInput.addEventListener("input", () => this.applyLocalFilters());
    }
    if (pgFilter) {
      pgFilter.addEventListener("change", () => this.applyLocalFilters());
    }
    if (categoryFilter) {
      categoryFilter.addEventListener("change", () => this.applyLocalFilters());
    }
    if (priorityFilter) {
      priorityFilter.addEventListener("change", () => this.applyLocalFilters());
    }
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => this.loadNotices());
    }

    // Tab Activation Hook
    const tabEl = document.getElementById("nav-notices-tab");
    if (tabEl) {
      tabEl.addEventListener("shown.bs.tab", () => {
        this.populatePgDropdowns();
        this.loadNotices();
      });
    }
  },

  populatePgDropdowns() {
    const pgs = (typeof PGsManager !== "undefined" && PGsManager.pgs) ? PGsManager.pgs : [];

    // Filter select
    const filterSelect = document.getElementById("noticePgFilter");
    if (filterSelect) {
      const currentVal = filterSelect.value;
      filterSelect.innerHTML = `<option value="all">All Properties</option>`;
      pgs.forEach((pg) => {
        filterSelect.innerHTML += `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`;
      });
      if (currentVal) filterSelect.value = currentVal;
    }

    // Add modal select
    const addPgSelect = document.getElementById("addNoticePg");
    if (addPgSelect) {
      const currentVal = addPgSelect.value;
      addPgSelect.innerHTML = `<option value="0">All Properties (Global Notice)</option>`;
      pgs.forEach((pg) => {
        addPgSelect.innerHTML += `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`;
      });
      if (currentVal) addPgSelect.value = currentVal;
    }

    // Edit modal select
    const editPgSelect = document.getElementById("editNoticePg");
    if (editPgSelect) {
      editPgSelect.innerHTML = `<option value="0">All Properties (Global Notice)</option>`;
      pgs.forEach((pg) => {
        editPgSelect.innerHTML += `<option value="${pg.id}">${this.escapeHtml(pg.name)}</option>`;
      });
    }
  },

  async loadNotices() {
    try {
      const data = await apiFetch("/notices");
      this.notices = Array.isArray(data) ? data : [];
      this.updateStats();
      this.applyLocalFilters();
    } catch (err) {
      console.error("Failed to load notices:", err);
      const container = document.getElementById("noticesListContainer");
      if (container) {
        container.innerHTML = `
          <div class="col-12 text-center py-5">
            <div class="text-danger mb-2"><i class="bi bi-exclamation-triangle-fill fs-3"></i></div>
            <div class="fw-semibold text-danger">Error Loading Notices</div>
            <div class="small text-muted mb-3">${this.escapeHtml(err.message || "Could not retrieve announcements.")}</div>
            <button class="btn btn-outline-primary btn-sm rounded-pill" onclick="NoticesManager.loadNotices()">Try Again</button>
          </div>
        `;
      }
    }
  },

  updateStats() {
    const total = this.notices.length;
    const pinned = this.notices.filter((n) => n.is_pinned).length;
    const urgent = this.notices.filter((n) => n.priority && n.priority.toLowerCase() === "urgent").length;
    const propertySpecific = this.notices.filter((n) => n.pg_id !== null).length;

    const totalEl = document.getElementById("noticesTotalCount");
    const pinnedEl = document.getElementById("noticesPinnedCount");
    const urgentEl = document.getElementById("noticesUrgentCount");
    const pgEl = document.getElementById("noticesPgCount");
    const badgeEl = document.getElementById("noticesNavBadge");

    if (totalEl) totalEl.textContent = total;
    if (pinnedEl) pinnedEl.textContent = pinned;
    if (urgentEl) urgentEl.textContent = urgent;
    if (pgEl) pgEl.textContent = propertySpecific;

    if (badgeEl) {
      const urgentOrPinned = pinned + urgent;
      badgeEl.textContent = urgentOrPinned;
      badgeEl.className = urgent > 0 
        ? "badge bg-danger rounded-pill ms-1" 
        : pinned > 0 
          ? "badge bg-warning text-dark rounded-pill ms-1" 
          : "badge bg-secondary rounded-pill ms-1";
    }
  },

  applyLocalFilters() {
    const searchInput = document.getElementById("noticeSearchInput");
    const pgFilter = document.getElementById("noticePgFilter");
    const categoryFilter = document.getElementById("noticeCategoryFilter");
    const priorityFilter = document.getElementById("noticePriorityFilter");

    const term = searchInput ? searchInput.value.toLowerCase().trim() : "";
    const pgVal = pgFilter ? pgFilter.value : "all";
    const categoryVal = categoryFilter ? categoryFilter.value : "all";
    const priorityVal = priorityFilter ? priorityFilter.value : "all";

    this.filteredNotices = this.notices.filter((notice) => {
      // Search filter
      if (term) {
        const titleMatch = notice.title && notice.title.toLowerCase().includes(term);
        const msgMatch = notice.message && notice.message.toLowerCase().includes(term);
        const catMatch = notice.category && notice.category.toLowerCase().includes(term);
        const pgMatch = notice.pg_name && notice.pg_name.toLowerCase().includes(term);
        if (!titleMatch && !msgMatch && !catMatch && !pgMatch) {
          return false;
        }
      }

      // PG filter
      if (pgVal !== "all") {
        const filterPgId = parseInt(pgVal);
        if (notice.pg_id !== null && notice.pg_id !== filterPgId) {
          return false;
        }
      }

      // Category filter
      if (categoryVal !== "all") {
        if (!notice.category || notice.category.toLowerCase() !== categoryVal.toLowerCase()) {
          return false;
        }
      }

      // Priority filter
      if (priorityVal !== "all") {
        if (!notice.priority || notice.priority.toLowerCase() !== priorityVal.toLowerCase()) {
          return false;
        }
      }

      return true;
    });

    this.renderNotices();
  },

  renderNotices() {
    const container = document.getElementById("noticesListContainer");
    if (!container) return;

    if (this.filteredNotices.length === 0) {
      container.innerHTML = `
        <div class="col-12 text-center py-5">
          <div class="rounded-circle bg-light d-inline-flex align-items-center justify-content-center p-4 mb-3 border">
            <i class="bi bi-megaphone fs-1 text-muted"></i>
          </div>
          <h6 class="fw-bold text-dark mb-1">No Announcements Found</h6>
          <p class="text-muted small mb-3">No notices match your current filter criteria or none have been published yet.</p>
          <button class="btn btn-primary btn-sm rounded-pill px-3" data-bs-toggle="modal" data-bs-target="#addNoticeModal">
            <i class="bi bi-plus-lg me-1"></i> Post Announcement
          </button>
        </div>
      `;
      return;
    }

    let html = "";
    this.filteredNotices.forEach((notice) => {
      const priorityClass = this.getPriorityClass(notice.priority);
      const priorityBadge = this.getPriorityBadge(notice.priority);
      const categoryBadge = this.getCategoryBadge(notice.category);
      const isPinned = notice.is_pinned;
      const cardPinnedClass = isPinned ? "pinned" : "";
      const formattedDate = this.formatDate(notice.created_at);

      html += `
        <div class="col-md-6 col-lg-4">
          <div class="notice-card ${cardPinnedClass} ${priorityClass} h-100 p-4">
            ${isPinned ? `
              <div class="notice-pin-badge">
                <i class="bi bi-pin-angle-fill"></i> Pinned
              </div>
            ` : ""}

            <div class="d-flex align-items-center gap-2 mb-2 flex-wrap" style="${isPinned ? 'padding-right: 70px;' : ''}">
              ${priorityBadge}
              ${categoryBadge}
            </div>

            <h5 class="fw-bold text-dark mb-2 mt-1" style="line-height: 1.35; font-size: 1.1rem;">
              ${this.escapeHtml(notice.title)}
            </h5>

            <div class="d-flex align-items-center gap-3 text-muted small mb-3" style="font-size: 0.78rem;">
              <span>
                <i class="bi bi-building me-1 text-primary"></i>
                <strong>${this.escapeHtml(notice.pg_name || "All Properties")}</strong>
              </span>
              <span>
                <i class="bi bi-calendar3 me-1"></i>
                ${formattedDate}
              </span>
            </div>

            <p class="text-secondary small mb-4 flex-grow-1" style="white-space: pre-line; line-height: 1.55;">
              ${this.escapeHtml(notice.message)}
            </p>

            <div class="pt-3 border-top d-flex align-items-center justify-content-between mt-auto">
              <!-- WhatsApp Broadcast Button -->
              <button
                type="button"
                class="btn btn-outline-success btn-sm rounded-pill d-flex align-items-center gap-1 px-3"
                onclick="NoticesManager.openWhatsAppBroadcast(${notice.id})"
                title="Send via WhatsApp to tenants"
              >
                <i class="bi bi-whatsapp"></i>
                <span>Broadcast</span>
              </button>

              <div class="d-flex align-items-center gap-1">
                <!-- Toggle Pin Button -->
                <button
                  type="button"
                  class="btn btn-sm ${isPinned ? 'btn-warning text-dark' : 'btn-outline-warning'} rounded-circle p-2"
                  onclick="NoticesManager.togglePin(${notice.id}, ${!isPinned})"
                  title="${isPinned ? 'Unpin Notice' : 'Pin to Top'}"
                  style="width: 32px; height: 32px; display: inline-flex; align-items: center; justify-content: center;"
                >
                  <i class="bi ${isPinned ? 'bi-pin-fill' : 'bi-pin'}"></i>
                </button>

                <!-- Edit Button -->
                <button
                  type="button"
                  class="btn btn-sm btn-outline-primary rounded-circle p-2"
                  onclick="NoticesManager.openEditModal(${notice.id})"
                  title="Edit Announcement"
                  style="width: 32px; height: 32px; display: inline-flex; align-items: center; justify-content: center;"
                >
                  <i class="bi bi-pencil"></i>
                </button>

                <!-- Delete Button -->
                <button
                  type="button"
                  class="btn btn-sm btn-outline-danger rounded-circle p-2"
                  onclick="NoticesManager.openDeleteModal(${notice.id})"
                  title="Delete Announcement"
                  style="width: 32px; height: 32px; display: inline-flex; align-items: center; justify-content: center;"
                >
                  <i class="bi bi-trash"></i>
                </button>
              </div>
            </div>
          </div>
        </div>
      `;
    });

    container.innerHTML = html;
  },

  getPriorityClass(priority) {
    if (!priority) return "priority-normal";
    switch (priority.toLowerCase()) {
      case "urgent":
        return "priority-urgent";
      case "important":
        return "priority-important";
      default:
        return "priority-normal";
    }
  },

  getPriorityBadge(priority) {
    const p = (priority || "Normal").toLowerCase();
    if (p === "urgent") {
      return `<span class="badge bg-danger rounded-pill px-2 py-1"><i class="bi bi-exclamation-octagon-fill me-1"></i>Urgent</span>`;
    } else if (p === "important") {
      return `<span class="badge bg-warning text-dark border border-warning rounded-pill px-2 py-1"><i class="bi bi-exclamation-triangle-fill me-1"></i>Important</span>`;
    }
    return `<span class="badge bg-primary-subtle text-primary border border-primary-subtle rounded-pill px-2 py-1"><i class="bi bi-info-circle-fill me-1"></i>Normal</span>`;
  },

  getCategoryBadge(category) {
    const c = (category || "General").toLowerCase();
    let icon = "bi-tag-fill";
    let bg = "bg-light text-dark border";

    if (c === "maintenance") {
      icon = "bi-tools";
      bg = "bg-info-subtle text-info-emphasis border border-info-subtle";
    } else if (c === "rules") {
      icon = "bi-shield-check";
      bg = "bg-danger-subtle text-danger-emphasis border border-danger-subtle";
    } else if (c === "event") {
      icon = "bi-calendar-event";
      bg = "bg-success-subtle text-success-emphasis border border-success-subtle";
    } else if (c === "urgent alert") {
      icon = "bi-fire";
      bg = "bg-danger text-white";
    } else if (c === "billing") {
      icon = "bi-currency-rupee";
      bg = "bg-primary-subtle text-primary border border-primary-subtle";
    }

    return `<span class="badge ${bg} rounded-pill px-2 py-1"><i class="bi ${icon} me-1"></i>${this.escapeHtml(category || "General")}</span>`;
  },

  formatDate(dateStr) {
    if (!dateStr) return "-";
    try {
      const d = new Date(dateStr);
      return d.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      });
    } catch {
      return dateStr;
    }
  },

  async togglePin(noticeId, newPinStatus) {
    try {
      await apiFetch(`/notices/${noticeId}`, {
        method: "PUT",
        body: JSON.stringify({ is_pinned: newPinStatus }),
      });
      this.showToast(
        newPinStatus ? "Notice pinned to the top!" : "Notice unpinned.",
        "success"
      );
      this.loadNotices();
    } catch (err) {
      console.error("Failed to toggle pin:", err);
      this.showToast(err.message || "Failed to update pin status.", "danger");
    }
  },

  openWhatsAppBroadcast(noticeId) {
    const notice = this.notices.find((n) => n.id === noticeId);
    if (!notice) return;

    this.currentBroadcastNotice = notice;
    const propertyLabel = notice.pg_name || "All PG Branches";
    const dateFormatted = this.formatDate(notice.created_at);

    // Formatted broadcast message for WhatsApp
    const message = 
`📢 *PG ANNOUNCEMENT*
━━━━━━━━━━━━━━━━━━━━
📌 *${notice.title.toUpperCase()}*
🏢 Property: ${propertyLabel}
🏷️ Category: ${notice.category} | Priority: ${notice.priority}
━━━━━━━━━━━━━━━━━━━━

${notice.message}

━━━━━━━━━━━━━━━━━━━━
🗓️ Date: ${dateFormatted}
📍 Management Office`;

    this.currentBroadcastText = message;

    const previewEl = document.getElementById("broadcastNoticePreview");
    if (previewEl) {
      previewEl.textContent = message;
    }

    const openWhatsAppLink = document.getElementById("openWhatsAppWebBtn");
    if (openWhatsAppLink) {
      openWhatsAppLink.href = `https://api.whatsapp.com/send?text=${encodeURIComponent(message)}`;
    }

    if (this.modals.broadcast) {
      this.modals.broadcast.show();
    }
  },

  async copyBroadcastText() {
    if (!this.currentBroadcastText) return;
    try {
      await navigator.clipboard.writeText(this.currentBroadcastText);
      const copyBtn = document.getElementById("copyBroadcastTextBtn");
      if (copyBtn) {
        const originalHtml = copyBtn.innerHTML;
        copyBtn.innerHTML = `<i class="bi bi-check-lg me-1 text-success"></i> Copied to Clipboard!`;
        setTimeout(() => {
          copyBtn.innerHTML = originalHtml;
        }, 2500);
      }
      this.showToast("WhatsApp broadcast message copied!", "success");
    } catch {
      this.showToast("Clipboard copy failed. Please select text manually.", "warning");
    }
  },

  openEditModal(noticeId) {
    const notice = this.notices.find((n) => n.id === noticeId);
    if (!notice) return;

    this.currentEditNotice = notice;
    this.populatePgDropdowns();

    document.getElementById("editNoticeId").value = notice.id;
    document.getElementById("editNoticeTitle").value = notice.title;
    document.getElementById("editNoticeMessage").value = notice.message;
    document.getElementById("editNoticeCategory").value = notice.category || "General";
    document.getElementById("editNoticePriority").value = notice.priority || "Normal";
    document.getElementById("editNoticePinned").checked = !!notice.is_pinned;

    const pgSelect = document.getElementById("editNoticePg");
    if (pgSelect) {
      pgSelect.value = notice.pg_id ? notice.pg_id : "0";
    }

    const alertEl = document.getElementById("editNoticeAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.edit) {
      this.modals.edit.show();
    }
  },

  async submitAddNotice(e) {
    e.preventDefault();
    const alertEl = document.getElementById("addNoticeAlert");
    const spinner = document.getElementById("addNoticeSpinner");
    const submitBtn = document.getElementById("addNoticeSubmitBtn");

    const pgVal = document.getElementById("addNoticePg").value;
    const pgId = pgVal === "0" ? null : parseInt(pgVal);
    const title = document.getElementById("addNoticeTitle").value.trim();
    const message = document.getElementById("addNoticeMessage").value.trim();
    const category = document.getElementById("addNoticeCategory").value;
    const priority = document.getElementById("addNoticePriority").value;
    const isPinned = document.getElementById("addNoticePinned").checked;

    if (!title || !message) {
      if (alertEl) {
        alertEl.textContent = "Please fill in all required fields.";
        alertEl.classList.remove("d-none");
      }
      return;
    }

    try {
      if (alertEl) alertEl.classList.add("d-none");
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      const payload = {
        pg_id: pgId,
        title,
        message,
        category,
        priority,
        is_pinned: isPinned,
      };

      await apiFetch("/notices", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      this.showToast("Announcement published successfully!", "success");
      if (this.modals.add) this.modals.add.hide();
      document.getElementById("addNoticeForm").reset();
      this.loadNotices();
    } catch (err) {
      console.error("Failed to post notice:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to publish announcement.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  async submitEditNotice(e) {
    e.preventDefault();
    const alertEl = document.getElementById("editNoticeAlert");
    const spinner = document.getElementById("editNoticeSpinner");
    const submitBtn = document.getElementById("editNoticeSubmitBtn");

    const noticeId = document.getElementById("editNoticeId").value;
    const pgVal = document.getElementById("editNoticePg").value;
    const pgId = pgVal === "0" ? 0 : parseInt(pgVal); // 0 triggers backend to set null
    const title = document.getElementById("editNoticeTitle").value.trim();
    const message = document.getElementById("editNoticeMessage").value.trim();
    const category = document.getElementById("editNoticeCategory").value;
    const priority = document.getElementById("editNoticePriority").value;
    const isPinned = document.getElementById("editNoticePinned").checked;

    try {
      if (alertEl) alertEl.classList.add("d-none");
      if (spinner) spinner.classList.remove("d-none");
      if (submitBtn) submitBtn.disabled = true;

      const payload = {
        pg_id: pgId,
        title,
        message,
        category,
        priority,
        is_pinned: isPinned,
      };

      await apiFetch(`/notices/${noticeId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });

      this.showToast("Announcement updated successfully!", "success");
      if (this.modals.edit) this.modals.edit.hide();
      this.loadNotices();
    } catch (err) {
      console.error("Failed to update notice:", err);
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to update announcement.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openDeleteModal(noticeId) {
    this.currentDeleteId = noticeId;
    if (this.modals.delete) {
      this.modals.delete.show();
    }
  },

  async confirmDeleteNotice() {
    if (!this.currentDeleteId) return;
    const spinner = document.getElementById("deleteNoticeSpinner");
    const confirmBtn = document.getElementById("confirmDeleteNoticeBtn");

    try {
      if (spinner) spinner.classList.remove("d-none");
      if (confirmBtn) confirmBtn.disabled = true;

      await apiFetch(`/notices/${this.currentDeleteId}`, {
        method: "DELETE",
      });

      this.showToast("Announcement deleted successfully.", "success");
      if (this.modals.delete) this.modals.delete.hide();
      this.loadNotices();
    } catch (err) {
      console.error("Failed to delete notice:", err);
      this.showToast(err.message || "Failed to delete announcement.", "danger");
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (confirmBtn) confirmBtn.disabled = false;
    }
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

// Initialize NoticesManager on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  NoticesManager.init();
});
