const CURRENCIES = {
  INR: { symbol: "₹", locale: "en-IN", code: "INR" },
  USD: { symbol: "$", locale: "en-US", code: "USD" },
  EUR: { symbol: "€", locale: "de-DE", code: "EUR" },
  GBP: { symbol: "£", locale: "en-GB", code: "GBP" },
};

const PALETTE = [
  "#4f46e5",
  "#059669",
  "#d97706",
  "#db2777",
  "#0284c7",
  "#7c3aed",
  "#ea580c",
  "#0d9488",
];

const state = {
  expenses: [],
  categories: [],
  summary: null,
  overall: null,
  budget: null,
  budgetConfig: null,
  currency: localStorage.getItem("expense_currency") || "INR",
  soundEnabled: localStorage.getItem("expense_sound_alert") !== "false",
  filters: {
    search: "",
    category: "all",
    date_from: "",
    date_to: "",
    sort_by: "date_desc",
  },
  editingId: null,
  deletingExpense: null,
};

const el = {};

document.addEventListener("DOMContentLoaded", () => {
  cacheElements();
  applyCurrency(state.currency);
  applySoundSetting(state.soundEnabled);
  bindEvents();
  fetchExpenses();
});

function cacheElements() {
  const ids = [
    "currencySelect",
    "openBudgetModalBtn",
    "budgetNavDot",
    "budgetNavLabel",
    "openMailModalBtn",
    "exportBtn",
    "openAddModalBtn",
    "budgetStrip",
    "budgetStatusPill",
    "budgetStripText",
    "budgetProgressTrack",
    "budgetProgressFill",
    "soundToggleBtn",
    "soundToggleLabel",
    "quickSendAlertBtn",
    "configureBudgetStripBtn",
    "kpiTotal",
    "kpiTotalMeta",
    "kpiCount",
    "kpiCountMeta",
    "kpiAverage",
    "kpiHighestMeta",
    "kpiTopCategory",
    "kpiTopCategoryMeta",
    "trendRangeBadge",
    "trendChartContainer",
    "categoryBreakdownContainer",
    "tableCountPill",
    "quickFilterPills",
    "clearFiltersBtn",
    "overviewDateLabel",
    "searchInput",
    "clearSearchBtn",
    "categoryFilter",
    "dateFromFilter",
    "dateToFilter",
    "sortFilter",
    "tableWrap",
    "expenseTableBody",
    "emptyState",
    "emptyTitle",
    "emptyDesc",
    "emptyAddBtn",
    "seedDemoBtn",
    "emptyResetBtn",
    "expenseModal",
    "modalTitle",
    "modalSubtitle",
    "closeModalBtn",
    "cancelModalBtn",
    "expenseForm",
    "expenseIdInput",
    "categoryChips",
    "categoryInput",
    "categoryError",
    "amountInput",
    "amountError",
    "modalCurrencySymbol",
    "dateInput",
    "dateError",
    "descriptionInput",
    "descCounter",
    "descriptionError",
    "saveExpenseBtn",
    "mailModal",
    "closeMailModalBtn",
    "mailForm",
    "mailRecipientInput",
    "mailSubjectInput",
    "mailBodyInput",
    "mailFormError",
    "copyMailBodyBtn",
    "openMailClientBtn",
    "sendSmtpMailBtn",
    "budgetModal",
    "closeBudgetModalBtn",
    "budgetForm",
    "budgetLimitInput",
    "budgetCurrencySym",
    "alertThresholdInput",
    "recipientEmailInput",
    "autoEmailCheckbox",
    "soundAlertCheckbox",
    "smtpStatusBadge",
    "smtpHostInput",
    "smtpPortInput",
    "smtpUserInput",
    "smtpPassInput",
    "budgetFormError",
    "testSoundBtn",
    "sendTestAlertBtn",
    "cancelBudgetBtn",
    "saveBudgetBtn",
    "deleteModal",
    "closeDeleteModalBtn",
    "cancelDeleteBtn",
    "confirmDeleteBtn",
    "deletePreview",
    "toastContainer",
    "chartTooltip",
  ];
  ids.forEach((id) => {
    el[id] = document.getElementById(id);
  });
}

function bindEvents() {
  el.currencySelect?.addEventListener("change", (e) => {
    applyCurrency(e.target.value);
    renderDashboard();
  });

  el.openMailModalBtn?.addEventListener("click", openMailModal);

  el.exportBtn?.addEventListener("click", () => {
    const query = buildQueryString();
    window.location.href = `/api/expenses/export${query ? `?${query}` : ""}`;
    showToast("Exporting expenses to CSV...", "success");
  });

  el.openAddModalBtn?.addEventListener("click", () => openExpenseModal());
  el.emptyAddBtn?.addEventListener("click", () => openExpenseModal());
  el.seedDemoBtn?.addEventListener("click", handleSeedDemo);
  el.emptyResetBtn?.addEventListener("click", resetFilters);
  el.clearFiltersBtn?.addEventListener("click", resetFilters);

  el.openBudgetModalBtn?.addEventListener("click", openBudgetModal);
  el.configureBudgetStripBtn?.addEventListener("click", openBudgetModal);
  el.quickSendAlertBtn?.addEventListener("click", handleSendAlertNow);
  el.soundToggleBtn?.addEventListener("click", () => {
    const next = !state.soundEnabled;
    applySoundSetting(next);
    if (next) {
      playLimitAlertSound();
      showToast("Budget limit sound alert enabled.", "success");
    } else {
      showToast("Budget limit sound alert muted.", "success");
    }
  });

  let searchTimer = null;
  el.searchInput?.addEventListener("input", (e) => {
    state.filters.search = e.target.value;
    el.clearSearchBtn?.classList.toggle("hidden", !state.filters.search);
    clearTimeout(searchTimer);
    searchTimer = setTimeout(fetchExpenses, 180);
  });

  el.clearSearchBtn?.addEventListener("click", () => {
    el.searchInput.value = "";
    state.filters.search = "";
    el.clearSearchBtn.classList.add("hidden");
    fetchExpenses();
  });

  el.categoryFilter?.addEventListener("change", (e) => {
    state.filters.category = e.target.value;
    fetchExpenses();
  });

  el.dateFromFilter?.addEventListener("change", (e) => {
    state.filters.date_from = e.target.value;
    fetchExpenses();
  });

  el.dateToFilter?.addEventListener("change", (e) => {
    state.filters.date_to = e.target.value;
    fetchExpenses();
  });

  el.sortFilter?.addEventListener("change", (e) => {
    state.filters.sort_by = e.target.value;
    fetchExpenses();
  });

  // Expense modal
  el.closeModalBtn?.addEventListener("click", closeExpenseModal);
  el.cancelModalBtn?.addEventListener("click", closeExpenseModal);
  el.expenseModal?.addEventListener("click", (e) => {
    if (e.target === el.expenseModal) closeExpenseModal();
  });

  el.categoryChips?.addEventListener("click", (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    el.categoryInput.value = chip.dataset.category;
    syncCategoryChips();
    clearFieldError("category");
  });

  el.categoryInput?.addEventListener("input", () => {
    syncCategoryChips();
    clearFieldError("category");
  });
  el.amountInput?.addEventListener("input", () => clearFieldError("amount"));
  el.dateInput?.addEventListener("input", () => clearFieldError("date"));
  el.descriptionInput?.addEventListener("input", () => {
    updateDescriptionCounter();
    clearFieldError("description");
  });
  el.expenseForm?.addEventListener("submit", handleExpenseSubmit);

  // Mail modal
  el.closeMailModalBtn?.addEventListener("click", closeMailModal);
  el.mailModal?.addEventListener("click", (e) => {
    if (e.target === el.mailModal) closeMailModal();
  });
  el.copyMailBodyBtn?.addEventListener("click", handleCopyMailReport);
  el.openMailClientBtn?.addEventListener("click", handleOpenMailApp);
  el.mailForm?.addEventListener("submit", handleSendSmtpMail);

  // Budget modal
  el.closeBudgetModalBtn?.addEventListener("click", closeBudgetModal);
  el.cancelBudgetBtn?.addEventListener("click", closeBudgetModal);
  el.budgetModal?.addEventListener("click", (e) => {
    if (e.target === el.budgetModal) closeBudgetModal();
  });
  el.budgetForm?.addEventListener("submit", handleBudgetSubmit);
  el.sendTestAlertBtn?.addEventListener("click", handleSendAlertNow);
  el.testSoundBtn?.addEventListener("click", () => {
    playLimitAlertSound(true);
    showToast("Playing budget limit alert chime.", "warning");
  });

  // Delete modal
  el.closeDeleteModalBtn?.addEventListener("click", closeDeleteModal);
  el.cancelDeleteBtn?.addEventListener("click", closeDeleteModal);
  el.deleteModal?.addEventListener("click", (e) => {
    if (e.target === el.deleteModal) closeDeleteModal();
  });
  el.confirmDeleteBtn?.addEventListener("click", handleConfirmDelete);

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (el.expenseModal && !el.expenseModal.classList.contains("hidden")) closeExpenseModal();
      if (el.mailModal && !el.mailModal.classList.contains("hidden")) closeMailModal();
      if (el.budgetModal && !el.budgetModal.classList.contains("hidden")) closeBudgetModal();
      if (el.deleteModal && !el.deleteModal.classList.contains("hidden")) closeDeleteModal();
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      el.searchInput?.focus();
    }
  });
}

function applyCurrency(code) {
  state.currency = CURRENCIES[code] ? code : "INR";
  if (el.currencySelect) el.currencySelect.value = state.currency;
  const sym = CURRENCIES[state.currency].symbol;
  if (el.modalCurrencySymbol) el.modalCurrencySymbol.textContent = sym;
  if (el.budgetCurrencySym) el.budgetCurrencySym.textContent = sym;
  localStorage.setItem("expense_currency", state.currency);
}

function getCurrencySymbol() {
  return (CURRENCIES[state.currency] || CURRENCIES.INR).symbol;
}

function formatMoney(value) {
  const cfg = CURRENCIES[state.currency] || CURRENCIES.INR;
  const num = Number(value || 0);
  return `${cfg.symbol}${num.toLocaleString(cfg.locale, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function buildQueryString() {
  const params = new URLSearchParams();
  if (state.filters.search.trim()) params.set("search", state.filters.search.trim());
  if (state.filters.category && state.filters.category !== "all") {
    params.set("category", state.filters.category);
  }
  if (state.filters.date_from) params.set("date_from", state.filters.date_from);
  if (state.filters.date_to) params.set("date_to", state.filters.date_to);
  if (state.filters.sort_by) params.set("sort_by", state.filters.sort_by);
  return params.toString();
}

function hasActiveFilters() {
  return Boolean(
    state.filters.search.trim() ||
      (state.filters.category && state.filters.category !== "all") ||
      state.filters.date_from ||
      state.filters.date_to
  );
}

function resetFilters() {
  state.filters = {
    search: "",
    category: "all",
    date_from: "",
    date_to: "",
    sort_by: "date_desc",
  };
  el.searchInput.value = "";
  el.clearSearchBtn.classList.add("hidden");
  el.categoryFilter.value = "all";
  el.dateFromFilter.value = "";
  el.dateToFilter.value = "";
  el.sortFilter.value = "date_desc";
  fetchExpenses();
}

async function fetchExpenses() {
  try {
    const query = buildQueryString();
    const res = await fetch(`/api/expenses${query ? `?${query}` : ""}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to load expenses.");

    state.expenses = data.expenses || [];
    state.summary = data.summary || {};
    state.overall = data.overall || {};
    state.categories = data.categories || [];
    state.budget = data.budget || null;
    state.budgetConfig = data.budget_config || null;
    renderDashboard();
  } catch (err) {
    showToast(err.message || "Unable to fetch expenses.", "error");
  }
}

function renderDashboard() {
  if (el.overviewDateLabel) {
    const nowLabel = new Date().toLocaleDateString("en-US", {
      weekday: "long",
      month: "short",
      day: "numeric",
      year: "numeric",
    });
    el.overviewDateLabel.textContent = `${nowLabel} · Real-time expense tracking & budget alerts`;
  }
  populateCategoryFilter();
  renderQuickFilterPills();
  renderBudgetStrip();
  renderKPIs();
  renderTrendChart();
  renderCategoryBreakdown();
  renderTable();
}

function renderQuickFilterPills() {
  if (!el.quickFilterPills) return;
  const breakdown = (state.overall && state.overall.category_breakdown) || [];
  const totalCount = (state.overall && state.overall.expense_count) || 0;

  if (totalCount === 0) {
    el.quickFilterPills.innerHTML = "";
    return;
  }

  const activeCat = state.filters.category.toLowerCase();
  const pills = [
    `<button type="button" class="quick-pill ${activeCat === "all" ? "active" : ""}" data-cat="all">
      All <span class="quick-pill-count">${totalCount}</span>
    </button>`,
  ];

  breakdown.slice(0, 6).forEach((item) => {
    const isActive = activeCat === item.category.toLowerCase();
    pills.push(
      `<button type="button" class="quick-pill ${isActive ? "active" : ""}" data-cat="${escapeHtml(item.category)}">
        ${escapeHtml(item.category)} <span class="quick-pill-count">${item.count}</span>
      </button>`
    );
  });

  el.quickFilterPills.innerHTML = pills.join("");
  el.quickFilterPills.querySelectorAll(".quick-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.filters.category = btn.dataset.cat;
      if (el.categoryFilter) el.categoryFilter.value = state.filters.category;
      fetchExpenses();
    });
  });
}

function renderBudgetStrip() {
  const b = state.budget;
  if (!b || !b.enabled) {
    if (el.budgetNavDot) el.budgetNavDot.className = "status-dot";
    if (el.budgetNavLabel) el.budgetNavLabel.textContent = "Budget Alert";
    if (el.budgetStatusPill) {
      el.budgetStatusPill.className = "budget-pill";
      el.budgetStatusPill.textContent = "Budget Alert Inactive";
    }
    if (el.budgetStripText) {
      el.budgetStripText.textContent =
        "Set a budget limit to trigger automatic alerts when spending crosses your threshold.";
    }
    el.budgetProgressTrack?.classList.add("hidden");
    el.quickSendAlertBtn?.classList.add("hidden");
    return;
  }

  const pct = Math.min(b.percent_used, 100);
  if (el.budgetNavDot) el.budgetNavDot.className = `status-dot ${b.status}`;
  if (el.budgetNavLabel) el.budgetNavLabel.textContent = `Budget ${b.percent_used}%`;

  const statusTextMap = {
    ok: "On Track",
    warning: "Approaching Limit",
    exceeded: "Budget Exceeded",
  };

  if (el.budgetStatusPill) {
    el.budgetStatusPill.className = `budget-pill ${b.status}`;
    el.budgetStatusPill.textContent = statusTextMap[b.status] || "Active";
  }

  const remText =
    b.remaining >= 0
      ? `${formatMoney(b.remaining)} remaining`
      : `${formatMoney(Math.abs(b.remaining))} over limit`;

  if (el.budgetStripText) {
    el.budgetStripText.textContent = `${formatMoney(b.total_spend)} / ${formatMoney(b.budget_limit)} (${b.percent_used}% used · ${remText} · alert at ${b.alert_threshold_pct}%)`;
  }

  el.budgetProgressTrack?.classList.remove("hidden");
  if (el.budgetProgressFill) {
    el.budgetProgressFill.className = `budget-progress-fill ${b.status}`;
    el.budgetProgressFill.style.width = `${Math.max(pct, 2)}%`;
  }

  el.quickSendAlertBtn?.classList.toggle("hidden", !b.alert_triggered);
}

function populateCategoryFilter() {
  const current = state.filters.category;
  const options = ['<option value="all">All Categories</option>'];
  state.categories.forEach((cat) => {
    const selected = cat.toLowerCase() === current.toLowerCase() ? "selected" : "";
    options.push(`<option value="${escapeHtml(cat)}" ${selected}>${escapeHtml(cat)}</option>`);
  });
  el.categoryFilter.innerHTML = options.join("");
}

function renderKPIs() {
  const summary = state.summary || {};
  const overall = state.overall || {};
  const filtered = hasActiveFilters();

  el.kpiTotal.textContent = formatMoney(summary.total_amount || 0);
  el.kpiTotalMeta.textContent = filtered
    ? `Filtered (Overall: ${formatMoney(overall.total_amount || 0)})`
    : "Across all recorded entries";

  const count = summary.expense_count || 0;
  const catCount = (summary.category_breakdown || []).length;
  el.kpiCount.textContent = String(count);
  el.kpiCountMeta.textContent = `${catCount} ${catCount === 1 ? "category" : "categories"} in view`;

  el.kpiAverage.textContent = formatMoney(summary.average_amount || 0);
  el.kpiHighestMeta.textContent = summary.highest_expense
    ? `Highest: ${formatMoney(summary.highest_expense.amount)} (${summary.highest_expense.category})`
    : "Highest: —";

  if (summary.top_category) {
    el.kpiTopCategory.textContent = summary.top_category.category;
    el.kpiTopCategoryMeta.textContent = `${formatMoney(summary.top_category.total)} (${summary.top_category.percentage}%)`;
  } else {
    el.kpiTopCategory.textContent = "—";
    el.kpiTopCategoryMeta.textContent = "No expenses yet";
  }
}

function getCategoryColor(category) {
  let hash = 0;
  for (let i = 0; i < category.length; i += 1) {
    hash = category.charCodeAt(i) + ((hash << 5) - hash);
  }
  return PALETTE[Math.abs(hash) % PALETTE.length];
}

function renderTrendChart() {
  const trend = (state.summary && state.summary.daily_trend) || [];
  const container = el.trendChartContainer;

  if (trend.length === 0) {
    el.trendRangeBadge.textContent = "No data";
    container.innerHTML = `<div class="chart-empty">Add expenses to visualize your daily spending trend.</div>`;
    return;
  }

  const visible = trend.slice(-14);
  el.trendRangeBadge.textContent =
    visible.length === 1 ? visible[0].date : `${visible[0].date} — ${visible[visible.length - 1].date}`;

  const width = 560;
  const height = 205;
  const padLeft = 52;
  const padRight = 14;
  const padTop = 14;
  const padBottom = 30;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const maxVal = Math.max(...visible.map((d) => d.total), 1);
  const avgVal = visible.reduce((sum, d) => sum + d.total, 0) / visible.length;
  const avgY = padTop + plotH - (avgVal / maxVal) * plotH;

  let gridSvg = "";
  for (let i = 0; i <= 4; i += 1) {
    const ratio = i / 4;
    const y = padTop + plotH - ratio * plotH;
    const val = maxVal * ratio;
    const label = val >= 1000 ? `${(val / 1000).toFixed(1)}k` : val.toFixed(0);
    gridSvg += `
      <line x1="${padLeft}" y1="${y}" x2="${width - padRight}" y2="${y}" stroke="var(--border)" stroke-dasharray="3 3" />
      <text x="${padLeft - 8}" y="${y + 4}" text-anchor="end" fill="var(--text-muted)" font-size="11">${label}</text>
    `;
  }

  const avgLineSvg =
    visible.length > 1
      ? `<line x1="${padLeft}" y1="${avgY.toFixed(1)}" x2="${width - padRight}" y2="${avgY.toFixed(1)}" stroke="#0ea5e9" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.75" />
         <text x="${width - padRight}" y="${Math.max(padTop + 10, avgY - 5).toFixed(1)}" text-anchor="end" fill="#0284c7" font-size="10.5" font-weight="600">Avg ${escapeHtml(formatMoney(avgVal))}</text>`
      : "";

  const slotW = plotW / visible.length;
  const barW = Math.min(34, Math.max(12, slotW * 0.56));
  let barsSvg = "";

  visible.forEach((point, idx) => {
    const barH = Math.max(4, (point.total / maxVal) * plotH);
    const x = padLeft + idx * slotW + (slotW - barW) / 2;
    const y = padTop + plotH - barH;
    const shortDate = point.date.slice(0, 5);
    const showLabel = visible.length <= 8 || idx % 2 === 0 || idx === visible.length - 1;

    barsSvg += `
      <rect
        class="trend-bar"
        x="${x.toFixed(1)}"
        y="${y.toFixed(1)}"
        width="${barW.toFixed(1)}"
        height="${barH.toFixed(1)}"
        rx="6"
        fill="url(#lightBarGrad)"
        data-date="${escapeHtml(point.date)}"
        data-total="${point.total}"
        data-count="${point.count}"
      />
      ${
        showLabel
          ? `<text x="${(x + barW / 2).toFixed(1)}" y="${height - 8}" text-anchor="middle" fill="var(--text-muted)" font-size="11">${escapeHtml(shortDate)}</text>`
          : ""
      }
    `;
  });

  container.innerHTML = `
    <svg class="trend-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily spending trend bar chart">
      <defs>
        <linearGradient id="lightBarGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#4f46e5" stop-opacity="0.95" />
          <stop offset="100%" stop-color="#0ea5e9" stop-opacity="0.7" />
        </linearGradient>
      </defs>
      ${gridSvg}
      ${barsSvg}
      ${avgLineSvg}
    </svg>
  `;

  container.querySelectorAll(".trend-bar").forEach((bar) => {
    bar.addEventListener("mousemove", (e) => {
      showTooltip(
        e,
        `<strong>${escapeHtml(bar.dataset.date)}</strong><br>${formatMoney(Number(bar.dataset.total))} · ${bar.dataset.count} items`
      );
    });
    bar.addEventListener("mouseleave", hideTooltip);
  });
}

function renderCategoryBreakdown() {
  const breakdown = (state.summary && state.summary.category_breakdown) || [];
  const total = (state.summary && state.summary.total_amount) || 0;
  const container = el.categoryBreakdownContainer;

  if (breakdown.length === 0) {
    container.innerHTML = `<div class="chart-empty" style="width:100%">Category breakdown appears once expenses are added.</div>`;
    return;
  }

  const size = 152;
  const cx = size / 2;
  const cy = size / 2;
  const radius = 58;
  const strokeW = 18;
  const circumference = 2 * Math.PI * radius;

  let offset = 0;
  const segmentsSvg = breakdown
    .map((item) => {
      const color = getCategoryColor(item.category);
      const frac = total > 0 ? item.total / total : 0;
      const dash = frac * circumference;
      const svg = `
        <circle
          cx="${cx}"
          cy="${cy}"
          r="${radius}"
          fill="none"
          stroke="${color}"
          stroke-width="${strokeW}"
          stroke-dasharray="${dash.toFixed(2)} ${circumference.toFixed(2)}"
          stroke-dashoffset="${(-offset).toFixed(2)}"
          transform="rotate(-90 ${cx} ${cy})"
        />
      `;
      offset += dash;
      return svg;
    })
    .join("");

  const legendHtml = breakdown
    .map((item) => {
      const color = getCategoryColor(item.category);
      const isActive = state.filters.category.toLowerCase() === item.category.toLowerCase();
      return `
        <button type="button" class="legend-item ${isActive ? "active" : ""}" data-category="${escapeHtml(item.category)}">
          <div class="legend-top">
            <span class="legend-name-wrap">
              <span class="legend-dot" style="background:${color}"></span>
              <span class="legend-name">${escapeHtml(item.category)}</span>
            </span>
            <span class="legend-amount tabular-nums">${formatMoney(item.total)} (${item.percentage}%)</span>
          </div>
          <div class="legend-bar-bg">
            <div class="legend-bar-fill" style="width:${Math.max(item.percentage, 3)}%; background:${color}"></div>
          </div>
        </button>
      `;
    })
    .join("");

  container.innerHTML = `
    <div class="donut-wrap">
      <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="Category spending donut chart">
        <circle cx="${cx}" cy="${cy}" r="${radius}" fill="none" stroke="var(--surface-hover)" stroke-width="${strokeW}" />
        ${segmentsSvg}
      </svg>
      <div class="donut-center">
        <span class="donut-center-label">Total</span>
        <span class="donut-center-value tabular-nums">${formatMoney(total)}</span>
      </div>
    </div>
    <div class="legend-list">${legendHtml}</div>
  `;

  container.querySelectorAll(".legend-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const clicked = btn.dataset.category;
      state.filters.category =
        state.filters.category.toLowerCase() === clicked.toLowerCase() ? "all" : clicked;
      el.categoryFilter.value = state.filters.category;
      fetchExpenses();
    });
  });
}

function renderTable() {
  const expenses = state.expenses;
  const activeFilters = hasActiveFilters();

  el.tableCountPill.textContent = `${expenses.length} ${expenses.length === 1 ? "item" : "items"}`;
  el.clearFiltersBtn.classList.toggle("hidden", !activeFilters);

  if (expenses.length === 0) {
    el.tableWrap.classList.add("hidden");
    el.emptyState.classList.remove("hidden");

    if (activeFilters) {
      el.emptyTitle.textContent = "No matching expenses found";
      el.emptyDesc.textContent = "Try adjusting your search query, category filter, or date range.";
      el.emptyAddBtn.classList.add("hidden");
      el.seedDemoBtn.classList.add("hidden");
      el.emptyResetBtn.classList.remove("hidden");
    } else {
      el.emptyTitle.textContent = "No expenses recorded yet";
      el.emptyDesc.textContent =
        "Start tracking your spending by adding your first expense, or load sample entries to explore the analytics.";
      el.emptyAddBtn.classList.remove("hidden");
      el.seedDemoBtn.classList.remove("hidden");
      el.emptyResetBtn.classList.add("hidden");
    }
    return;
  }

  el.tableWrap.classList.remove("hidden");
  el.emptyState.classList.add("hidden");

  el.expenseTableBody.innerHTML = expenses
    .map((exp) => {
      const color = getCategoryColor(exp.category);
      return `
        <tr>
          <td class="col-id tabular-nums"><span class="id-chip">#${exp.id}</span></td>
          <td class="col-date tabular-nums">${escapeHtml(exp.date)}</td>
          <td class="col-category">
            <span class="category-badge" style="background:${color}14; color:${color}; border-color:${color}33">
              <span class="category-badge-dot" style="background:${color}"></span>
              ${escapeHtml(exp.category)}
            </span>
          </td>
          <td class="col-description">${escapeHtml(exp.description)}</td>
          <td class="col-amount text-right tabular-nums">${formatMoney(exp.amount)}</td>
          <td class="col-actions text-right">
            <div class="row-actions">
              <button type="button" class="action-btn edit-row-btn" data-id="${exp.id}" title="Edit expense" aria-label="Edit expense #${exp.id}">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M12 20h9" />
                  <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4Z" />
                </svg>
              </button>
              <button type="button" class="action-btn action-btn-delete delete-row-btn" data-id="${exp.id}" title="Delete expense" aria-label="Delete expense #${exp.id}">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                </svg>
              </button>
            </div>
          </td>
        </tr>
      `;
    })
    .join("");

  el.expenseTableBody.querySelectorAll(".edit-row-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = state.expenses.find((e) => e.id === Number(btn.dataset.id));
      if (target) openExpenseModal(target);
    });
  });

  el.expenseTableBody.querySelectorAll(".delete-row-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = state.expenses.find((e) => e.id === Number(btn.dataset.id));
      if (target) openDeleteModal(target);
    });
  });
}

/* Mail Expense Report Modal */
function buildReportDraft() {
  const summary = state.summary || {};
  const count = summary.expense_count || 0;
  const totalText = formatMoney(summary.total_amount || 0);
  const avgText = formatMoney(summary.average_amount || 0);

  const subject = `Expense Summary Report (${count} ${count === 1 ? "item" : "items"} · ${totalText})`;
  const catLines = (summary.category_breakdown || [])
    .slice(0, 6)
    .map((c) => `  - ${c.category}: ${formatMoney(c.total)} (${c.percentage}%)`)
    .join("\n");

  const recentLines = state.expenses
    .slice(0, 12)
    .map((e) => `  - [${e.date}] ${e.category} — ${e.description}: ${formatMoney(e.amount)}`)
    .join("\n");

  const budgetLine =
    state.budget && state.budget.enabled
      ? `Budget Status: ${formatMoney(state.budget.total_spend)} / ${formatMoney(state.budget.budget_limit)} (${state.budget.percent_used}% used)`
      : "";

  const body = [
    "Expense Tracker Summary",
    "=======================",
    `Total Spend: ${totalText}`,
    `Transactions: ${count}`,
    `Average Expense: ${avgText}`,
    budgetLine,
    "",
    "Category Breakdown:",
    catLines || "  - No expenses recorded yet",
    "",
    "Expenses:",
    recentLines || "  - None",
  ]
    .filter((line) => line !== undefined)
    .join("\n");

  return { subject, body };
}

function openMailModal() {
  const { subject, body } = buildReportDraft();
  el.mailFormError.textContent = "";
  el.mailRecipientInput.value = (state.budgetConfig && state.budgetConfig.recipient_email) || "";
  el.mailSubjectInput.value = subject;
  el.mailBodyInput.value = body;
  el.mailModal.classList.remove("hidden");
  setTimeout(() => el.mailRecipientInput.focus(), 40);
}

function closeMailModal() {
  el.mailModal.classList.add("hidden");
}

async function handleCopyMailReport() {
  const text = `Subject: ${el.mailSubjectInput.value.trim()}\n\n${el.mailBodyInput.value}`;
  try {
    await navigator.clipboard.writeText(text);
    showToast("Expense report copied to clipboard.", "success");
  } catch {
    el.mailBodyInput.select();
    document.execCommand("copy");
    showToast("Expense report copied to clipboard.", "success");
  }
}

function handleOpenMailApp() {
  const recipient = el.mailRecipientInput.value.trim();
  const subject = el.mailSubjectInput.value.trim();
  const body = el.mailBodyInput.value;
  const mailtoUrl = `mailto:${encodeURIComponent(recipient)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  window.location.href = mailtoUrl;
  showToast("Opened draft in your default mail client.", "success");
}

async function handleSendSmtpMail(e) {
  e.preventDefault();
  el.mailFormError.textContent = "";

  const recipient = el.mailRecipientInput.value.trim();
  const subject = el.mailSubjectInput.value.trim();
  const body = el.mailBodyInput.value.trim();

  el.sendSmtpMailBtn.disabled = true;
  el.sendSmtpMailBtn.textContent = "Sending...";

  try {
    const res = await fetch("/api/mail/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ recipient, subject, body }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || "Unable to send email.");
    }
    closeMailModal();
    showToast(data.message || "Email sent successfully!", "success");
  } catch (err) {
    el.mailFormError.textContent = err.message;
  } finally {
    el.sendSmtpMailBtn.disabled = false;
    el.sendSmtpMailBtn.textContent = "Send Email";
  }
}

/* Budget & Email Alert Modal */
function openBudgetModal() {
  const cfg = state.budgetConfig || {};
  el.budgetFormError.textContent = "";
  el.budgetLimitInput.value = cfg.budget_limit ? Number(cfg.budget_limit) : "";
  el.alertThresholdInput.value = cfg.alert_threshold_pct || 80;
  el.recipientEmailInput.value = cfg.recipient_email || "";
  el.autoEmailCheckbox.checked = cfg.auto_email_enabled !== false;
  if (el.soundAlertCheckbox) el.soundAlertCheckbox.checked = state.soundEnabled;
  el.smtpHostInput.value = cfg.smtp_host || "";
  el.smtpPortInput.value = cfg.smtp_port || 587;
  el.smtpUserInput.value = cfg.smtp_user || "";
  el.smtpPassInput.value = "";

  if (cfg.smtp_configured) {
    el.smtpStatusBadge.textContent = "Configured";
    el.smtpStatusBadge.classList.add("ready");
  } else {
    el.smtpStatusBadge.textContent = "Not configured";
    el.smtpStatusBadge.classList.remove("ready");
  }

  el.budgetModal.classList.remove("hidden");
  setTimeout(() => el.budgetLimitInput.focus(), 40);
}

function closeBudgetModal() {
  el.budgetModal.classList.add("hidden");
}

async function handleBudgetSubmit(e) {
  e.preventDefault();
  el.budgetFormError.textContent = "";

  const payload = {
    budget_limit: el.budgetLimitInput.value.trim() || 0,
    alert_threshold_pct: el.alertThresholdInput.value.trim() || 80,
    recipient_email: el.recipientEmailInput.value.trim(),
    auto_email_enabled: el.autoEmailCheckbox.checked,
    smtp_host: el.smtpHostInput.value.trim(),
    smtp_port: el.smtpPortInput.value.trim() || 587,
    smtp_user: el.smtpUserInput.value.trim(),
    smtp_password: el.smtpPassInput.value.trim(),
  };

  el.saveBudgetBtn.disabled = true;
  el.saveBudgetBtn.textContent = "Saving...";

  try {
    const res = await fetch("/api/budget", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Unable to save budget settings.");

    state.budget = data.budget;
    state.budgetConfig = data.config;
    if (el.soundAlertCheckbox) {
      applySoundSetting(el.soundAlertCheckbox.checked);
    }
    renderBudgetStrip();
    closeBudgetModal();
    showToast(data.message || "Budget settings saved.", "success");
    if (data.budget && data.budget.enabled && data.budget.status === "exceeded") {
      playLimitAlertSound();
      showToast(
        `Budget limit completed (${data.budget.percent_used}% used)!`,
        "warning"
      );
    }
  } catch (err) {
    el.budgetFormError.textContent = err.message;
  } finally {
    el.saveBudgetBtn.disabled = false;
    el.saveBudgetBtn.textContent = "Save Settings";
  }
}

async function handleSendAlertNow() {
  el.sendTestAlertBtn.disabled = true;
  el.quickSendAlertBtn.disabled = true;

  try {
    const res = await fetch("/api/budget/send-alert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ currency_symbol: getCurrencySymbol() }),
    });
    const data = await res.json();

    if (data.alert_sent) {
      showToast(data.message || "Budget alert email sent!", "success");
    } else if (data.fallback_mailto) {
      window.location.href = data.fallback_mailto;
      showToast(
        data.error || data.message || "Opened budget alert in your mail client.",
        data.error ? "warning" : "success"
      );
    } else {
      throw new Error(data.error || "Could not send budget alert.");
    }
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    el.sendTestAlertBtn.disabled = false;
    el.quickSendAlertBtn.disabled = false;
  }
}

/* Add / Edit Expense Modal */
function openExpenseModal(expense = null) {
  clearAllFieldErrors();
  if (expense) {
    state.editingId = expense.id;
    el.modalTitle.textContent = `Edit Expense #${expense.id}`;
    el.modalSubtitle.textContent = "Update details and save changes";
    el.saveExpenseBtn.textContent = "Update Expense";
    el.expenseIdInput.value = expense.id;
    el.categoryInput.value = expense.category;
    el.amountInput.value = Number(expense.amount).toFixed(2);
    el.dateInput.value = expense.iso_date;
    el.descriptionInput.value = expense.description;
  } else {
    state.editingId = null;
    el.modalTitle.textContent = "Add Expense";
    el.modalSubtitle.textContent = "Record a new transaction";
    el.saveExpenseBtn.textContent = "Save Expense";
    el.expenseForm.reset();
    el.expenseIdInput.value = "";
    el.dateInput.value = getTodayIso();
  }

  syncCategoryChips();
  updateDescriptionCounter();
  el.expenseModal.classList.remove("hidden");
  setTimeout(() => el.categoryInput.focus(), 40);
}

function closeExpenseModal() {
  el.expenseModal.classList.add("hidden");
  state.editingId = null;
}

function syncCategoryChips() {
  const val = el.categoryInput.value.trim().toLowerCase();
  el.categoryChips.querySelectorAll(".chip").forEach((chip) => {
    chip.classList.toggle("active", chip.dataset.category.toLowerCase() === val);
  });
}

function updateDescriptionCounter() {
  el.descCounter.textContent = `${el.descriptionInput.value.length}/160`;
}

function validateFormClient() {
  clearAllFieldErrors();
  let valid = true;

  if (!el.categoryInput.value.trim()) {
    setFieldError("category", "Please select or enter a category.");
    valid = false;
  }

  const parsedAmt = Number(el.amountInput.value.trim());
  if (!el.amountInput.value.trim() || Number.isNaN(parsedAmt) || parsedAmt <= 0) {
    setFieldError("amount", "Enter a valid amount greater than 0.");
    valid = false;
  }

  if (!el.dateInput.value.trim()) {
    setFieldError("date", "Please choose a valid date.");
    valid = false;
  }

  if (!el.descriptionInput.value.trim()) {
    setFieldError("description", "Please provide a brief description.");
    valid = false;
  }

  return valid;
}

function setFieldError(field, message) {
  const map = {
    category: [el.categoryInput, el.categoryError],
    amount: [el.amountInput, el.amountError],
    date: [el.dateInput, el.dateError],
    description: [el.descriptionInput, el.descriptionError],
  };
  const pair = map[field];
  if (!pair) return;
  pair[0].classList.add("is-invalid");
  pair[1].textContent = message;
}

function clearFieldError(field) {
  const map = {
    category: [el.categoryInput, el.categoryError],
    amount: [el.amountInput, el.amountError],
    date: [el.dateInput, el.dateError],
    description: [el.descriptionInput, el.descriptionError],
  };
  const pair = map[field];
  if (!pair) return;
  pair[0].classList.remove("is-invalid");
  pair[1].textContent = "";
}

function clearAllFieldErrors() {
  ["category", "amount", "date", "description"].forEach(clearFieldError);
}

async function handleExpenseSubmit(e) {
  e.preventDefault();
  if (!validateFormClient()) return;

  const payload = {
    category: el.categoryInput.value.trim(),
    amount: el.amountInput.value.trim(),
    date: el.dateInput.value.trim(),
    description: el.descriptionInput.value.trim(),
    currency_symbol: getCurrencySymbol(),
  };

  const isEdit = state.editingId !== null;
  const url = isEdit ? `/api/expenses/${state.editingId}` : "/api/expenses";
  const method = isEdit ? "PUT" : "POST";

  el.saveExpenseBtn.disabled = true;
  const originalLabel = el.saveExpenseBtn.textContent;
  el.saveExpenseBtn.textContent = "Saving...";

  try {
    const res = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) {
      if (data.field_errors) {
        Object.entries(data.field_errors).forEach(([field, msg]) => setFieldError(field, msg));
      }
      throw new Error(data.error || "Unable to save expense.");
    }

    closeExpenseModal();
    await fetchExpenses();
    showToast(data.message || (isEdit ? "Expense updated." : "Expense added."), "success");
    handleAlertFeedback(data.alert);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    el.saveExpenseBtn.disabled = false;
    el.saveExpenseBtn.textContent = originalLabel;
  }
}

function handleAlertFeedback(alertInfo) {
  if (!alertInfo || !alertInfo.budget) return;
  const budget = alertInfo.budget;

  if (budget.enabled && budget.status === "exceeded") {
    playLimitAlertSound();
  }

  if (alertInfo.alert_sent) {
    showToast("Budget threshold reached — alert email sent automatically.", "warning");
  } else if (budget.status === "exceeded") {
    showToast(
      `Budget limit completed (${budget.percent_used}% used)!`,
      "warning",
      alertInfo.mailto_url
    );
  } else if (budget.alert_triggered) {
    showToast(
      `Budget at ${budget.percent_used}% — click "Send Alert Mail" to notify.`,
      "warning",
      alertInfo.mailto_url
    );
  }
}

function applySoundSetting(enabled) {
  state.soundEnabled = Boolean(enabled);
  localStorage.setItem("expense_sound_alert", state.soundEnabled ? "true" : "false");
  if (el.soundToggleBtn) {
    el.soundToggleBtn.setAttribute("aria-pressed", state.soundEnabled ? "true" : "false");
    const onIcon = el.soundToggleBtn.querySelector(".sound-on-icon");
    const offIcon = el.soundToggleBtn.querySelector(".sound-off-icon");
    onIcon?.classList.toggle("hidden", !state.soundEnabled);
    offIcon?.classList.toggle("hidden", state.soundEnabled);
  }
  if (el.soundToggleLabel) {
    el.soundToggleLabel.textContent = state.soundEnabled ? "Sound On" : "Muted";
  }
  if (el.soundAlertCheckbox) {
    el.soundAlertCheckbox.checked = state.soundEnabled;
  }
}

function playLimitAlertSound(forcePlay = false) {
  if (!forcePlay && !state.soundEnabled) return;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;

  try {
    const ctx = new AudioCtx();
    if (ctx.state === "suspended") {
      ctx.resume();
    }

    const notes = [
      { freq: 880, start: 0.0, duration: 0.14 },
      { freq: 880, start: 0.18, duration: 0.14 },
      { freq: 1046.5, start: 0.36, duration: 0.28 },
    ];

    const now = ctx.currentTime;
    notes.forEach(({ freq, start, duration }) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, now + start);

      gain.gain.setValueAtTime(0.0001, now + start);
      gain.gain.exponentialRampToValueAtTime(0.22, now + start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + start + duration);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + start);
      osc.stop(now + start + duration + 0.02);
    });

    setTimeout(() => {
      ctx.close().catch(() => {});
    }, 900);
  } catch {
    // Ignore audio context errors if blocked by browser policy
  }
}

/* Delete Modal */
function openDeleteModal(expense) {
  state.deletingExpense = expense;
  el.deletePreview.innerHTML = `
    <div class="delete-preview-row">
      <span class="delete-preview-label">ID &amp; Date</span>
      <span class="delete-preview-val">#${expense.id} · ${escapeHtml(expense.date)}</span>
    </div>
    <div class="delete-preview-row">
      <span class="delete-preview-label">Category</span>
      <span class="delete-preview-val">${escapeHtml(expense.category)}</span>
    </div>
    <div class="delete-preview-row">
      <span class="delete-preview-label">Description</span>
      <span class="delete-preview-val">${escapeHtml(expense.description)}</span>
    </div>
    <div class="delete-preview-row">
      <span class="delete-preview-label">Amount</span>
      <span class="delete-preview-val tabular-nums">${formatMoney(expense.amount)}</span>
    </div>
  `;
  el.deleteModal.classList.remove("hidden");
}

function closeDeleteModal() {
  el.deleteModal.classList.add("hidden");
  state.deletingExpense = null;
}

async function handleConfirmDelete() {
  if (!state.deletingExpense) return;
  const targetId = state.deletingExpense.id;
  el.confirmDeleteBtn.disabled = true;
  el.confirmDeleteBtn.textContent = "Deleting...";

  try {
    const res = await fetch(`/api/expenses/${targetId}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to delete expense.");

    closeDeleteModal();
    await fetchExpenses();
    showToast(data.message || "Expense deleted.", "success");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    el.confirmDeleteBtn.disabled = false;
    el.confirmDeleteBtn.textContent = "Delete Expense";
  }
}

async function handleSeedDemo() {
  el.seedDemoBtn.disabled = true;
  try {
    const res = await fetch("/api/expenses/seed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ currency_symbol: getCurrencySymbol() }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to load sample data.");
    await fetchExpenses();
    showToast(data.message || "Sample expenses loaded.", "success");
    handleAlertFeedback(data.alert);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    el.seedDemoBtn.disabled = false;
  }
}

/* Utilities */
function showTooltip(event, html) {
  el.chartTooltip.innerHTML = html;
  el.chartTooltip.classList.remove("hidden");
  el.chartTooltip.style.left = `${event.clientX + 14}px`;
  el.chartTooltip.style.top = `${event.clientY - 28}px`;
}

function hideTooltip() {
  el.chartTooltip.classList.add("hidden");
}

function showToast(message, type = "success", actionUrl = null) {
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;

  const textSpan = document.createElement("span");
  textSpan.textContent = message;
  toast.appendChild(textSpan);

  if (actionUrl) {
    const link = document.createElement("a");
    link.href = actionUrl;
    link.className = "btn btn-sm btn-secondary";
    link.textContent = "Mail";
    toast.appendChild(link);
  }

  el.toastContainer.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(8px)";
    toast.style.transition = "all 0.2s ease";
    setTimeout(() => toast.remove(), 220);
  }, 4000);
}

function getTodayIso() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
