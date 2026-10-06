/**
 * Communications Hub & Automated Rent Reminders Module
 * Handles rent reminder queues, batch WhatsApp reminder dispatches,
 * welcome onboarding kits, and audit history logging.
 */

const CommunicationsManager = {
  candidates: [],
  logs: [],
  properties: [],
  currentCandidate: null,
  currentPreviewLog: null,
  modals: {},

  init() {
    // Initialize Bootstrap modals
    const singleModalEl = document.getElementById("singleReminderModal");
    const batchModalEl = document.getElementById("batchRemindersModal");
    const previewModalEl = document.getElementById("previewCommunicationModal");

    if (singleModalEl && window.bootstrap) {
      this.modals.single = new bootstrap.Modal(singleModalEl);
    }
    if (batchModalEl && window.bootstrap) {
      this.modals.batch = new bootstrap.Modal(batchModalEl);
    }
    if (previewModalEl && window.bootstrap) {
      this.modals.preview = new bootstrap.Modal(previewModalEl);
    }

    this.bindEvents();
    this.loadProperties();
    this.loadStats();
    this.loadCandidates();
    this.loadLogs();
  },

  bindEvents() {
    // Open Batch Reminders Modal Trigger
    const openBatchBtn = document.getElementById("openBatchRemindersModalBtn");
    if (openBatchBtn) {
      openBatchBtn.addEventListener("click", () => this.openBatchModal());
    }

    // Single Reminder Form Submit
    const singleForm = document.getElementById("singleReminderForm");
    if (singleForm) {
      singleForm.addEventListener("submit", (e) => this.submitSingleReminder(e));
    }

    // Single Reminder Type Change (updates template preview)
    const singleTypeSelect = document.getElementById("singleCommTypeSelect");
    if (singleTypeSelect) {
      singleTypeSelect.addEventListener("change", () => this.onSingleTypeChanged());
    }

    // Direct WhatsApp Button in Single Modal
    const directWaBtn = document.getElementById("openDirectWhatsAppBtn");
    if (directWaBtn) {
      directWaBtn.addEventListener("click", () => this.openDirectWhatsAppFromModal());
    }

    // Batch Reminders Form Submit
    const batchForm = document.getElementById("batchRemindersForm");
    if (batchForm) {
      batchForm.addEventListener("submit", (e) => this.submitBatchReminders(e));
    }

    // Filter controls for Reminder Queue
    const queuePgFilter = document.getElementById("commQueuePgFilter");
    if (queuePgFilter) {
      queuePgFilter.addEventListener("change", () => this.loadCandidates());
    }

    const queueUrgencyFilter = document.getElementById("commQueueUrgencyFilter");
    if (queueUrgencyFilter) {
      queueUrgencyFilter.addEventListener("change", () => this.loadCandidates());
    }

    const queueSearchInput = document.getElementById("commQueueSearchInput");
    if (queueSearchInput) {
      queueSearchInput.addEventListener("input", () => this.renderCandidates());
    }

    const refreshQueueBtn = document.getElementById("refreshCommQueueBtn");
    if (refreshQueueBtn) {
      refreshQueueBtn.addEventListener("click", () => {
        this.loadStats();
        this.loadCandidates();
      });
    }

    // Filter controls for Logs
    const logsPgFilter = document.getElementById("commLogsPgFilter");
    if (logsPgFilter) {
      logsPgFilter.addEventListener("change", () => this.loadLogs());
    }

    const logsTypeFilter = document.getElementById("commLogsTypeFilter");
    if (logsTypeFilter) {
      logsTypeFilter.addEventListener("change", () => this.loadLogs());
    }

    const logsChannelFilter = document.getElementById("commLogsChannelFilter");
    if (logsChannelFilter) {
      logsChannelFilter.addEventListener("change", () => this.loadLogs());
    }

    const logsSearchInput = document.getElementById("commLogsSearchInput");
    if (logsSearchInput) {
      logsSearchInput.addEventListener("input", () => this.loadLogs());
    }

    const refreshLogsBtn = document.getElementById("refreshCommLogsBtn");
    if (refreshLogsBtn) {
      refreshLogsBtn.addEventListener("click", () => this.loadLogs());
    }

    // Preview Modal Buttons
    const copyPreviewBtn = document.getElementById("copyPreviewCommBtn");
    if (copyPreviewBtn) {
      copyPreviewBtn.addEventListener("click", () => {
        const bodyEl = document.getElementById("previewCommBodyDisplay");
        if (bodyEl) {
          navigator.clipboard.writeText(bodyEl.textContent || "");
          if (window.showToast) {
            window.showToast("Message text copied to clipboard!", "success");
          }
        }
      });
    }

    const openPreviewWaBtn = document.getElementById("openPreviewWhatsAppBtn");
    if (openPreviewWaBtn) {
      openPreviewWaBtn.addEventListener("click", () => {
        if (this.currentPreviewLog && this.currentPreviewLog.whatsapp_url) {
          window.open(this.currentPreviewLog.whatsapp_url, "_blank");
        }
      });
    }

    // Listen for tab activation to auto-refresh
    const tabEl = document.getElementById("nav-comms-tab");
    if (tabEl) {
      tabEl.addEventListener("shown.bs.tab", () => {
        this.loadProperties();
        this.loadStats();
        this.loadCandidates();
        this.loadLogs();
      });
    }
  },

  async loadProperties() {
    try {
      this.properties = await apiFetch("/pgs");
      this.populatePropertyDropdowns();
    } catch (e) {
      console.warn("Could not load properties for communications:", e);
    }
  },

  populatePropertyDropdowns() {
    const queueSelect = document.getElementById("commQueuePgFilter");
    const logsSelect = document.getElementById("commLogsPgFilter");
    const batchSelect = document.getElementById("batchRemindersPgSelect");

    const buildOptions = (allLabel = "All Properties") => {
      let html = `<option value="all">${allLabel}</option>`;
      this.properties.forEach((pg) => {
        html += `<option value="${pg.id}">${escapeHtml(pg.name)}</option>`;
      });
      return html;
    };

    if (queueSelect && queueSelect.options.length <= 1) {
      queueSelect.innerHTML = buildOptions();
    }
    if (logsSelect && logsSelect.options.length <= 1) {
      logsSelect.innerHTML = buildOptions();
    }
    if (batchSelect && batchSelect.options.length <= 1) {
      batchSelect.innerHTML = buildOptions();
    }
  },

  async loadStats() {
    try {
      const stats = await apiFetch("/communications/stats");

      const monthSentEl = document.getElementById("commMetricMonthSent");
      const totalDispEl = document.getElementById("commMetricTotalDispatches");
      const dueCandEl = document.getElementById("commMetricDueCandidates");
      const overdueCandEl = document.getElementById("commMetricOverdueCandidates");
      const queueBadge = document.getElementById("commQueueBadgeCount");
      const batchPreview = document.getElementById("batchRemindersCountPreview");

      if (monthSentEl) monthSentEl.textContent = stats.dispatches_this_month;
      if (totalDispEl) totalDispEl.textContent = stats.total_dispatches;
      if (dueCandEl) dueCandEl.textContent = stats.pending_dues_candidates;
      if (overdueCandEl) overdueCandEl.textContent = stats.critical_overdue_candidates;
      if (queueBadge) queueBadge.textContent = stats.pending_dues_candidates;
      if (batchPreview) batchPreview.textContent = `${stats.pending_dues_candidates} residents`;
    } catch (e) {
      console.error("Error loading communications stats:", e);
    }
  },

  async loadCandidates() {
    const tableBody = document.getElementById("commQueueTableBody");
    if (!tableBody) return;

    tableBody.innerHTML = `
      <tr>
        <td colspan="6" class="text-center py-4 text-muted">
          <span class="spinner-border spinner-border-sm me-2"></span>
          Checking resident payment status...
        </td>
      </tr>
    `;

    try {
      const pgVal = document.getElementById("commQueuePgFilter")?.value;
      const urgencyVal = document.getElementById("commQueueUrgencyFilter")?.value;

      let query = "/communications/due-candidates?";
      if (pgVal && pgVal !== "all") query += `pg_id=${encodeURIComponent(pgVal)}&`;
      if (urgencyVal && urgencyVal !== "all") query += `filter_type=${encodeURIComponent(urgencyVal)}&`;

      this.candidates = await apiFetch(query);
      this.renderCandidates();
    } catch (e) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="6" class="text-center text-danger py-4">
            <i class="bi bi-exclamation-triangle-fill me-1"></i> Failed to load reminder candidates: ${escapeHtml(e.message)}
          </td>
        </tr>
      `;
    }
  },

  renderCandidates() {
    const tableBody = document.getElementById("commQueueTableBody");
    if (!tableBody) return;

    const searchTerm = (document.getElementById("commQueueSearchInput")?.value || "").toLowerCase().trim();

    const filtered = this.candidates.filter((c) => {
      if (!searchTerm) return true;
      return (
        c.name.toLowerCase().includes(searchTerm) ||
        c.phone.toLowerCase().includes(searchTerm) ||
        c.room_no.toLowerCase().includes(searchTerm) ||
        c.pg_name.toLowerCase().includes(searchTerm)
      );
    });

    if (filtered.length === 0) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="6" class="text-center py-5 text-muted">
            <div class="mb-2">
              <i class="bi bi-check-circle-fill text-success" style="font-size: 2.2rem;"></i>
            </div>
            <div class="fw-semibold text-dark">No Pending Rent Reminders!</div>
            <small class="text-muted">All active residents are caught up on their rent payments for this billing cycle.</small>
          </td>
        </tr>
      `;
      return;
    }

    tableBody.innerHTML = filtered
      .map((c) => {
        let statusBadge = "";
        if (c.status === "overdue") {
          statusBadge = `<span class="badge status-badge-overdue"><i class="bi bi-exclamation-octagon-fill me-1"></i>Overdue (${c.days_overdue}d)</span>`;
        } else if (c.status === "due_today") {
          statusBadge = `<span class="badge status-badge-due-today"><i class="bi bi-bell-fill me-1"></i>Due Today</span>`;
        } else {
          statusBadge = `<span class="badge status-badge-due-soon"><i class="bi bi-clock-history me-1"></i>Due Soon</span>`;
        }

        const bedDisplay = c.bed_no ? `Room ${escapeHtml(c.room_no)}, ${escapeHtml(c.bed_no)}` : `Room ${escapeHtml(c.room_no)}`;
        const lastRemindStr = c.last_reminded_at
          ? new Date(c.last_reminded_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
          : '<span class="text-muted fst-italic">Never</span>';

        return `
          <tr>
            <td>
              <div class="d-flex align-items-center gap-2">
                <div class="rounded-circle bg-primary-subtle text-primary fw-bold d-flex align-items-center justify-content-center" style="width: 36px; height: 36px; font-size: 0.85rem;">
                  ${escapeHtml(c.name.charAt(0).toUpperCase())}
                </div>
                <div>
                  <div class="fw-bold text-dark">${escapeHtml(c.name)}</div>
                  <div class="small text-muted">
                    <a href="tel:${escapeHtml(c.phone)}" class="text-decoration-none text-muted"><i class="bi bi-telephone me-1"></i>${escapeHtml(c.phone)}</a>
                  </div>
                </div>
              </div>
            </td>
            <td>
              <div class="fw-semibold text-dark">${escapeHtml(c.pg_name)}</div>
              <div class="small text-muted"><i class="bi bi-door-closed me-1"></i>${bedDisplay}</div>
            </td>
            <td>
              <div class="fw-bold text-danger">Rs. ${c.balance_due.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
              <div class="small text-muted" style="font-size: 0.75rem;">Rent: Rs. ${c.monthly_rent.toLocaleString("en-IN")}</div>
            </td>
            <td>${statusBadge}</td>
            <td class="small text-secondary">${lastRemindStr}</td>
            <td class="text-end">
              <div class="d-inline-flex gap-1">
                <button
                  type="button"
                  class="btn btn-whatsapp btn-sm px-2 py-1 d-inline-flex align-items-center gap-1 shadow-sm"
                  onclick="CommunicationsManager.sendViaWhatsAppDirect(${c.customer_id})"
                  title="Open in WhatsApp directly and record log"
                >
                  <i class="bi bi-whatsapp"></i>
                  <span>WhatsApp</span>
                </button>
                <button
                  type="button"
                  class="btn btn-outline-primary btn-sm px-2 py-1"
                  onclick="CommunicationsManager.openSingleReminderModal(${c.customer_id})"
                  title="Customize message, send email or view preview"
                >
                  <i class="bi bi-pencil-square"></i>
                </button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  },

  async loadLogs() {
    const tableBody = document.getElementById("commLogsTableBody");
    if (!tableBody) return;

    tableBody.innerHTML = `
      <tr>
        <td colspan="7" class="text-center py-4 text-muted">
          <span class="spinner-border spinner-border-sm me-2"></span>
          Loading dispatch logs...
        </td>
      </tr>
    `;

    try {
      const pgVal = document.getElementById("commLogsPgFilter")?.value;
      const typeVal = document.getElementById("commLogsTypeFilter")?.value;
      const chanVal = document.getElementById("commLogsChannelFilter")?.value;
      const searchVal = document.getElementById("commLogsSearchInput")?.value;

      let query = "/communications/logs?limit=50&";
      if (pgVal && pgVal !== "all") query += `pg_id=${encodeURIComponent(pgVal)}&`;
      if (typeVal && typeVal !== "all") query += `message_type=${encodeURIComponent(typeVal)}&`;
      if (chanVal && chanVal !== "all") query += `channel=${encodeURIComponent(chanVal)}&`;
      if (searchVal && searchVal.trim()) query += `search=${encodeURIComponent(searchVal.trim())}&`;

      this.logs = await apiFetch(query);
      this.renderLogs();
    } catch (e) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center text-danger py-4">
            <i class="bi bi-exclamation-triangle-fill me-1"></i> Failed to load dispatch history: ${escapeHtml(e.message)}
          </td>
        </tr>
      `;
    }
  },

  renderLogs() {
    const tableBody = document.getElementById("commLogsTableBody");
    const badgeEl = document.getElementById("commLogsBadgeCount");
    if (badgeEl) badgeEl.textContent = this.logs.length;

    if (!tableBody) return;

    if (this.logs.length === 0) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-5 text-muted">
            <i class="bi bi-chat-left-dots fs-2 text-muted mb-2 d-block"></i>
            <div>No communication dispatches found matching filters.</div>
          </td>
        </tr>
      `;
      return;
    }

    tableBody.innerHTML = this.logs
      .map((log) => {
        const dateStr = new Date(log.sent_at).toLocaleString("en-IN", {
          day: "numeric",
          month: "short",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        });

        // Type badge
        let typeBadge = "";
        switch (log.message_type) {
          case "rent_reminder":
            typeBadge = `<span class="badge bg-warning text-dark"><i class="bi bi-bell-fill me-1"></i>Rent Reminder</span>`;
            break;
          case "overdue_notice":
            typeBadge = `<span class="badge bg-danger"><i class="bi bi-exclamation-octagon-fill me-1"></i>Overdue Notice</span>`;
            break;
          case "welcome_kit":
            typeBadge = `<span class="badge bg-info text-dark"><i class="bi bi-gift-fill me-1"></i>Welcome Kit</span>`;
            break;
          case "payment_receipt":
            typeBadge = `<span class="badge bg-success"><i class="bi bi-receipt me-1"></i>Receipt</span>`;
            break;
          default:
            typeBadge = `<span class="badge bg-secondary">${escapeHtml(log.message_type)}</span>`;
        }

        // Channel badge
        let chanBadge = "";
        if (log.channel === "whatsapp") {
          chanBadge = `<span class="badge channel-badge-whatsapp"><i class="bi bi-whatsapp me-1"></i>WhatsApp</span>`;
        } else if (log.channel === "email") {
          chanBadge = `<span class="badge channel-badge-email"><i class="bi bi-envelope-fill me-1"></i>Email</span>`;
        } else {
          chanBadge = `<span class="badge channel-badge-both"><i class="bi bi-broadcast me-1"></i>Both</span>`;
        }

        return `
          <tr>
            <td class="small fw-semibold text-secondary text-nowrap">${dateStr}</td>
            <td>
              <div class="fw-bold text-dark">${escapeHtml(log.recipient_name)}</div>
              <div class="small text-muted">${escapeHtml(log.recipient_phone)}</div>
            </td>
            <td><span class="badge bg-light text-dark border">${escapeHtml(log.pg_name || "General")}</span></td>
            <td>${typeBadge}</td>
            <td>${chanBadge}</td>
            <td><span class="badge bg-success-subtle text-success border border-success-subtle">Sent</span></td>
            <td class="text-end">
              <div class="d-inline-flex gap-1">
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm px-2 py-1"
                  onclick="CommunicationsManager.openPreviewModal(${log.id})"
                  title="View full message text"
                >
                  <i class="bi bi-eye"></i>
                </button>
                ${
                  log.whatsapp_url
                    ? `<button
                        type="button"
                        class="btn btn-outline-success btn-sm px-2 py-1"
                        onclick="window.open('${escapeHtml(log.whatsapp_url)}', '_blank')"
                        title="Reopen in WhatsApp"
                      >
                        <i class="bi bi-whatsapp"></i>
                      </button>`
                    : ""
                }
                <button
                  type="button"
                  class="btn btn-outline-danger btn-sm px-2 py-1"
                  onclick="CommunicationsManager.deleteLog(${log.id})"
                  title="Delete log record"
                >
                  <i class="bi bi-trash3"></i>
                </button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  },

  openSingleReminderModal(customerId) {
    const candidate = this.candidates.find((c) => c.customer_id === customerId);
    if (!candidate) return;

    this.currentCandidate = candidate;

    document.getElementById("singleCommCustomerId").value = candidate.customer_id;
    document.getElementById("singleCommPhoneRaw").value = candidate.phone;
    document.getElementById("singleCommWaUrl").value = candidate.suggested_whatsapp_url;

    document.getElementById("singleCommNameDisplay").textContent = candidate.name;
    document.getElementById("singleCommPhoneDisplay").textContent = candidate.phone;
    document.getElementById("singleCommRoomDisplay").textContent = `${candidate.pg_name} (Room ${candidate.room_no}) • Due: Rs. ${candidate.balance_due.toLocaleString("en-IN")}`;

    const typeSelect = document.getElementById("singleCommTypeSelect");
    if (typeSelect) {
      typeSelect.value = candidate.status === "overdue" ? "overdue_notice" : "rent_reminder";
    }

    const messageTextarea = document.getElementById("singleCommMessageText");
    if (messageTextarea) {
      messageTextarea.value = candidate.preview_message;
    }

    const alertEl = document.getElementById("singleReminderAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.single) {
      this.modals.single.show();
    }
  },

  onSingleTypeChanged() {
    if (!this.currentCandidate) return;
    const type = document.getElementById("singleCommTypeSelect")?.value;
    const msgEl = document.getElementById("singleCommMessageText");
    if (!msgEl) return;

    if (type === "welcome_kit") {
      msgEl.value = `🎉 *WELCOME TO ${this.currentCandidate.pg_name}!*\n\nDear ${this.currentCandidate.name},\nWe are thrilled to welcome you to our PG!\nRoom: ${this.currentCandidate.room_no}\nRent: Rs. ${this.currentCandidate.monthly_rent}\n\nResident Portal: http://127.0.0.1:5500/tenant.html\nLogin: ${this.currentCandidate.phone}\n— Management`;
    } else if (type === "payment_receipt") {
      msgEl.value = `✅ *PAYMENT RECEIPT*\n\nDear ${this.currentCandidate.name},\nThank you for your rent payment for ${this.currentCandidate.billing_month} at ${this.currentCandidate.pg_name}.\nRemaining balance: Rs. ${this.currentCandidate.balance_due}\n\n— Management`;
    } else if (type === "overdue_notice") {
      msgEl.value = `⚠️ *URGENT: OVERDUE RENT PAYMENT NOTICE*\n\nDear ${this.currentCandidate.name},\nYour rent for ${this.currentCandidate.billing_month} at ${this.currentCandidate.pg_name} is OVERDUE.\nPending Balance: *Rs. ${this.currentCandidate.balance_due}*\n\nPlease clear the balance immediately.\n— Management`;
    } else {
      msgEl.value = this.currentCandidate.preview_message;
    }
  },

  openDirectWhatsAppFromModal() {
    const phone = document.getElementById("singleCommPhoneRaw")?.value;
    const text = document.getElementById("singleCommMessageText")?.value;
    if (!phone || !text) return;

    let cleanPhone = phone.replace(/\D/g, "");
    if (cleanPhone.length === 10) cleanPhone = "91" + cleanPhone;

    const url = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(text)}`;
    window.open(url, "_blank");

    // Also auto-record the log in the backend!
    this.submitSingleReminder(null, true);
  },

  async sendViaWhatsAppDirect(customerId) {
    const candidate = this.candidates.find((c) => c.customer_id === customerId);
    if (!candidate) return;

    // Open WhatsApp Web/Mobile
    window.open(candidate.suggested_whatsapp_url, "_blank");

    // Automatically record dispatch in audit log!
    try {
      await apiFetch("/communications/send", {
        method: "POST",
        body: JSON.stringify({
          customer_id: candidate.customer_id,
          message_type: candidate.status === "overdue" ? "overdue_notice" : "rent_reminder",
          channel: "whatsapp",
          custom_message: candidate.preview_message,
          billing_month: candidate.billing_month,
        }),
      });

      if (window.showToast) {
        window.showToast(`WhatsApp reminder dispatched and logged for ${candidate.name}!`, "success");
      }
      this.loadStats();
      this.loadCandidates();
      this.loadLogs();
    } catch (e) {
      console.warn("Could not auto-log WhatsApp direct dispatch:", e);
    }
  },

  async submitSingleReminder(e, silent = false) {
    if (e && e.preventDefault) e.preventDefault();

    const customerId = parseInt(document.getElementById("singleCommCustomerId")?.value, 10);
    const msgType = document.getElementById("singleCommTypeSelect")?.value;
    const channel = document.getElementById("singleCommChannelSelect")?.value;
    const customMessage = document.getElementById("singleCommMessageText")?.value;

    const spinner = document.getElementById("singleReminderSpinner");
    const submitBtn = document.getElementById("singleReminderSubmitBtn");
    const alertEl = document.getElementById("singleReminderAlert");

    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;
    if (alertEl) alertEl.classList.add("d-none");

    try {
      const res = await apiFetch("/communications/send", {
        method: "POST",
        body: JSON.stringify({
          customer_id: customerId,
          message_type: msgType,
          channel: channel,
          custom_message: customMessage,
        }),
      });

      if (!silent) {
        if (this.modals.single) this.modals.single.hide();
        if (window.showToast) {
          window.showToast(`Notification recorded and dispatched to ${res.recipient_name}!`, "success");
        }
      }

      this.loadStats();
      this.loadCandidates();
      this.loadLogs();
    } catch (err) {
      if (alertEl) {
        alertEl.textContent = err.message || "Failed to record reminder.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openBatchModal() {
    this.loadStats();
    const alertEl = document.getElementById("batchRemindersAlert");
    if (alertEl) alertEl.classList.add("d-none");

    if (this.modals.batch) {
      this.modals.batch.show();
    }
  },

  async submitBatchReminders(e) {
    if (e) e.preventDefault();

    const pgVal = document.getElementById("batchRemindersPgSelect")?.value;
    const filterType = document.getElementById("batchRemindersFilterSelect")?.value;
    const channel = document.getElementById("batchRemindersChannelSelect")?.value;

    const spinner = document.getElementById("batchRemindersSpinner");
    const submitBtn = document.getElementById("batchRemindersSubmitBtn");
    const alertEl = document.getElementById("batchRemindersAlert");

    if (spinner) spinner.classList.remove("d-none");
    if (submitBtn) submitBtn.disabled = true;
    if (alertEl) alertEl.classList.add("d-none");

    try {
      const payload = {
        filter_type: filterType,
        channel: channel,
      };
      if (pgVal && pgVal !== "all") {
        payload.pg_id = parseInt(pgVal, 10);
      }

      const res = await apiFetch("/communications/batch-reminders", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (this.modals.batch) this.modals.batch.hide();

      if (window.showToast) {
        window.showToast(`Success! ${res.dispatched_count} rent reminders generated & recorded in audit history!`, "success");
      }

      this.loadStats();
      this.loadCandidates();
      this.loadLogs();
    } catch (err) {
      if (alertEl) {
        alertEl.textContent = err.message || "Batch reminder dispatch failed.";
        alertEl.classList.remove("d-none");
      }
    } finally {
      if (spinner) spinner.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
    }
  },

  openPreviewModal(logId) {
    const log = this.logs.find((l) => l.id === logId);
    if (!log) return;

    this.currentPreviewLog = log;

    document.getElementById("previewCommRecipientDisplay").textContent = `${log.recipient_name} (${log.recipient_phone})`;
    const dateStr = new Date(log.sent_at).toLocaleString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
    document.getElementById("previewCommMetaDisplay").textContent = `${log.pg_name || "General"} • Sent at ${dateStr}`;

    const badgesEl = document.getElementById("previewCommBadgesDisplay");
    if (badgesEl) {
      badgesEl.innerHTML = `
        <span class="badge bg-secondary me-1">${escapeHtml(log.message_type)}</span>
        <span class="badge bg-dark">${escapeHtml(log.channel.toUpperCase())}</span>
      `;
    }

    const bodyEl = document.getElementById("previewCommBodyDisplay");
    if (bodyEl) {
      bodyEl.textContent = log.message_body;
    }

    const waBtn = document.getElementById("openPreviewWhatsAppBtn");
    if (waBtn) {
      waBtn.style.display = log.whatsapp_url ? "inline-flex" : "none";
    }

    if (this.modals.preview) {
      this.modals.preview.show();
    }
  },

  async deleteLog(logId) {
    if (!confirm("Are you sure you want to delete this communication dispatch record?")) {
      return;
    }

    try {
      await apiFetch(`/communications/logs/${logId}`, { method: "DELETE" });
      if (window.showToast) {
        window.showToast("Communication log deleted successfully", "success");
      }
      this.loadStats();
      this.loadLogs();
    } catch (e) {
      alert("Failed to delete log: " + e.message);
    }
  },
};

// Auto-initialize when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
  CommunicationsManager.init();
});
