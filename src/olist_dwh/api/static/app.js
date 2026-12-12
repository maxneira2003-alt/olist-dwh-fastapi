/* Olist Commerce BI — Cliente interactivo conectado en vivo a FastAPI */

const state = {
  startDate: "",
  endDate: "",
  minDate: "",
  maxDate: "",
  ordersLimit: 15,
  ordersOffset: 0,
  ordersTotal: 0,
  ordersStatus: "",
  ordersIsLate: "",
};

const PAYMENT_LABELS = {
  credit_card: "Tarjeta de crédito",
  boleto: "Boleto bancario",
  voucher: "Voucher",
  debit_card: "Tarjeta de débito",
  desconocido: "Otros",
};

const STATUS_LABELS = {
  delivered: ["Entregada", "badge-delivered"],
  canceled: ["Cancelada", "badge-canceled"],
  shipped: ["Enviada", "badge-shipped"],
  processing: ["Procesando", "badge-other"],
  invoiced: ["Facturada", "badge-other"],
};

function fmtCurrency(val) {
  return "R$ " + Number(val || 0).toLocaleString("es-CL", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function fmtInt(val) {
  return Number(val || 0).toLocaleString("es-CL");
}

function fmtCategory(raw) {
  return String(raw || "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function showError(msg) {
  const banner = document.getElementById("error-banner");
  if (!msg) {
    banner.classList.add("hidden");
    banner.textContent = "";
    return;
  }
  banner.textContent = msg;
  banner.classList.remove("hidden");
}

async function fetchJson(path) {
  const res = await fetch(path);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Error HTTP ${res.status} al consultar ${path}`);
  }
  return data;
}

function buildDateParams() {
  const params = new URLSearchParams();
  if (state.startDate) params.set("start_date", state.startDate);
  if (state.endDate) params.set("end_date", state.endDate);
  return params;
}

async function loadHealth() {
  const pill = document.getElementById("health-pill");
  try {
    const h = await fetchJson("/health");
    pill.textContent = `API OK · ${fmtInt(h.total_orders)} órdenes en DuckDB`;
    pill.className = "pill pill-ok";
  } catch (err) {
    pill.textContent = "API sin conexión a DuckDB";
    pill.className = "pill pill-err";
    throw err;
  }
}

async function loadSalesDashboard() {
  const params = buildDateParams();
  const qs = params.toString() ? `?${params.toString()}` : "";

  const dailyParams = buildDateParams();
  dailyParams.set("limit", "180");

  const [summary, daily, payments, categories, states] = await Promise.all([
    fetchJson(`/kpis/resumen${qs}`),
    fetchJson(`/kpis/diario?${dailyParams.toString()}`),
    fetchJson(`/pagos/resumen${qs}`),
    fetchJson("/categorias/top?limit=10"),
    fetchJson(`/geografia/estados${qs}`),
  ]);

  // Guardar rango global detectado en la primera carga
  if (!state.maxDate && daily.items.length > 0) {
    const sortedDates = daily.items.map((d) => d.order_date).sort();
    state.minDate = sortedDates[0];
    state.maxDate = sortedDates[sortedDates.length - 1];
    document.getElementById("input-start-date").value = state.minDate;
    document.getElementById("input-end-date").value = state.maxDate;
  }

  renderKpis(summary);
  renderDailyChart(daily.items);
  renderPaymentsChart(payments.items);
  renderCategoriesChart(categories.items);
  renderBrazilMap(states.items);
}

function renderKpis(summary) {
  document.getElementById("kpi-revenue").textContent = fmtCurrency(summary.total_revenue);
  const rangeLabel = summary.start_date || summary.end_date
    ? `Filtro: ${summary.start_date || "inicio"} → ${summary.end_date || "fin"}`
    : "Acumulado histórico completo (Oro)";
  document.getElementById("kpi-revenue-sub").textContent = rangeLabel;

  document.getElementById("kpi-orders").textContent = fmtInt(summary.total_orders);
  document.getElementById("kpi-orders-sub").textContent =
    `${fmtInt(summary.delivered_orders)} entregadas · ${fmtInt(summary.canceled_orders)} canceladas`;

  document.getElementById("kpi-ticket").textContent = fmtCurrency(summary.avg_ticket);

  const lateEl = document.getElementById("kpi-late");
  lateEl.textContent = `${Number(summary.late_delivery_pct || 0).toFixed(2)}%`;
  lateEl.style.color = summary.late_delivery_pct > 15 ? "#ea580c" : "#0f766e";

  const ratingVal = summary.avg_review_score != null
    ? `${Number(summary.avg_review_score).toFixed(2)} ★`
    : "N/D";
  document.getElementById("kpi-rating").textContent = ratingVal;
}

function renderDailyChart(items) {
  const ordered = [...items].sort((a, b) => a.order_date.localeCompare(b.order_date));
  const dates = ordered.map((d) => d.order_date);
  const revenues = ordered.map((d) => d.total_revenue);
  const orders = ordered.map((d) => d.total_orders);

  const traces = [
    {
      x: dates,
      y: revenues,
      type: "bar",
      name: "Ingresos diarios (R$)",
      marker: { color: "rgba(15, 118, 110, 0.78)", line: { width: 0 } },
      hovertemplate: "<b>%{x}</b><br>Ingresos: R$ %{y:,.2f}<extra></extra>",
    },
    {
      x: dates,
      y: orders,
      type: "scatter",
      mode: "lines+markers",
      name: "Órdenes",
      yaxis: "y2",
      line: { color: "#ea580c", width: 2.4 },
      marker: { size: 5, color: "#ea580c" },
      hovertemplate: "<b>%{x}</b><br>Órdenes: %{y}<extra></extra>",
    },
  ];

  const layout = {
    margin: { l: 55, r: 50, t: 16, b: 42 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "#ffffff",
    font: { family: "Inter, sans-serif", color: "#1c1917", size: 12 },
    legend: { orientation: "h", y: 1.12, x: 0 },
    xaxis: { gridcolor: "#f1ede6" },
    yaxis: { title: "Ingresos (R$)", gridcolor: "#f1ede6", zeroline: false },
    yaxis2: {
      title: "Órdenes",
      overlaying: "y",
      side: "right",
      showgrid: false,
      rangemode: "tozero",
    },
  };

  Plotly.newPlot("chart-daily", traces, layout, { responsive: true, displayModeBar: false });
}

function renderPaymentsChart(items) {
  const labels = items.map((i) => PAYMENT_LABELS[i.payment_type] || i.payment_type);
  const values = items.map((i) => i.total_revenue);
  const custom = items.map((i) => `${i.total_orders} órdenes · ${i.avg_installments} cuotas prom.`);

  const trace = {
    type: "pie",
    labels,
    values,
    customdata: custom,
    hole: 0.56,
    marker: { colors: ["#0f766e", "#ea580c", "#d97706", "#0284c7", "#78716c"] },
    textinfo: "percent",
    hovertemplate: "<b>%{label}</b><br>R$ %{value:,.2f} (%{percent})<br>%{customdata}<extra></extra>",
  };

  const layout = {
    margin: { l: 10, r: 10, t: 10, b: 36 },
    paper_bgcolor: "rgba(0,0,0,0)",
    font: { family: "Inter, sans-serif", color: "#1c1917", size: 12 },
    legend: { orientation: "h", y: -0.1, x: 0.5, xanchor: "center" },
  };

  Plotly.newPlot("chart-payments", [trace], layout, { responsive: true, displayModeBar: false });
}

function renderCategoriesChart(items) {
  const reversed = [...items].reverse();
  const labels = reversed.map((c) => fmtCategory(c.category_name));
  const revenues = reversed.map((c) => c.total_revenue);
  const maxRev = Math.max(...revenues, 1);
  const scores = reversed.map((c) => c.avg_review_score ?? 3.5);
  const texts = reversed.map((c) => `R$ ${Math.round(c.total_revenue).toLocaleString("es-CL")} (${c.items_sold} u.)`);

  const trace = {
    type: "bar",
    orientation: "h",
    y: labels,
    x: revenues,
    text: texts,
    textposition: "outside",
    cliponaxis: false,
    marker: {
      color: scores,
      colorscale: [
        [0, "#ea580c"],
        [0.5, "#f59e0b"],
        [1, "#0f766e"],
      ],
      cmin: 2.5,
      cmax: 4.8,
      colorbar: { title: "Rating ★", thickness: 12, x: 1.03 },
    },
    customdata: reversed.map((c) => [c.items_sold, c.avg_review_score ?? 0]),
    hovertemplate:
      "<b>%{y}</b><br>Ingresos: R$ %{x:,.2f}<br>Ítems vendidos: %{customdata[0]}<br>Rating medio: %{customdata[1]:.2f} ★<extra></extra>",
  };

  const layout = {
    margin: { l: 155, r: 75, t: 10, b: 40 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "#ffffff",
    font: { family: "Inter, sans-serif", color: "#1c1917", size: 11.5 },
    xaxis: {
      title: "Ingresos totales (R$)",
      gridcolor: "#f1ede6",
      range: [0, maxRev * 1.48],
    },
    yaxis: { automargin: true },
  };

  Plotly.newPlot("chart-categories", [trace], layout, { responsive: true, displayModeBar: false });
}

function renderBrazilMap(items) {
  const maxRev = Math.max(...items.map((s) => s.total_revenue), 1);
  const trace = {
    type: "scattermap",
    lat: items.map((s) => s.latitude),
    lon: items.map((s) => s.longitude),
    mode: "markers+text",
    text: items.map((s) => s.state),
    textposition: "top center",
    textfont: { size: 11, color: "#1c1917" },
    marker: {
      size: items.map((s) => 12 + (s.total_revenue / maxRev) * 24),
      color: items.map((s) => s.late_delivery_pct),
      colorscale: [
        [0, "#0f766e"],
        [0.5, "#f59e0b"],
        [1, "#dc2626"],
      ],
      cmin: 0,
      cmax: 35,
      opacity: 0.88,
      colorbar: { title: "% Atraso", thickness: 12 },
    },
    customdata: items.map((s) => [
      s.state_name,
      s.total_orders,
      s.total_revenue,
      s.late_delivery_pct,
      s.avg_delivery_days ?? 0,
      s.avg_review_score ?? 0,
    ]),
    hovertemplate:
      "<b>%{customdata[0]} (%{text})</b><br>" +
      "Órdenes: %{customdata[1]}<br>" +
      "Ingresos: R$ %{customdata[2]:,.2f}<br>" +
      "Atrasos: %{customdata[3]:.1f}%<br>" +
      "Entrega media: %{customdata[4]:.1f} días<br>" +
      "Rating: %{customdata[5]:.2f} ★<extra></extra>",
  };

  const layout = {
    map: {
      style: "open-street-map",
      center: { lat: -15.5, lon: -50.0 },
      zoom: 2.9,
    },
    margin: { l: 0, r: 0, t: 0, b: 0 },
    paper_bgcolor: "rgba(0,0,0,0)",
  };

  Plotly.newPlot("chart-map", [trace], layout, { responsive: true, displayModeBar: false });
}

async function loadWarehouseArchitecture() {
  const arch = await fetchJson("/warehouse/arquitectura");
  document.getElementById("db-path-chip").textContent = arch.database_path.split(/[\\/]/).slice(-3).join("/");

  const fillList = (elId, tables) => {
    const ul = document.getElementById(elId);
    ul.innerHTML = tables
      .map(
        (t) =>
          `<li><span><code>${t.table_name}</code> <small class="muted">${t.table_type === "VIEW" ? "vista" : "tabla"}</small></span><span class="row-count">${fmtInt(t.row_count)} filas</span></li>`
      )
      .join("");
  };

  fillList("list-bronze", arch.bronze);
  fillList("list-silver", arch.silver);
  fillList("list-gold", arch.gold);
}

async function loadOrdersTable() {
  const params = buildDateParams();
  if (state.ordersStatus) params.set("status", state.ordersStatus);
  if (state.ordersIsLate !== "") params.set("is_late", state.ordersIsLate);
  params.set("limit", String(state.ordersLimit));
  params.set("offset", String(state.ordersOffset));

  const url = `/ordenes?${params.toString()}`;
  document.getElementById("orders-endpoint-preview").textContent = `GET ${url}`;

  const data = await fetchJson(url);
  state.ordersTotal = data.total_matching;

  const tbody = document.getElementById("orders-tbody");
  if (data.items.length === 0) {
    tbody.innerHTML = '<tr><td colspan="10" class="empty-cell">No se encontraron órdenes con los filtros seleccionados.</td></tr>';
  } else {
    tbody.innerHTML = data.items
      .map((o) => {
        const [stLabel, stClass] = STATUS_LABELS[o.order_status] || [o.order_status, "badge-other"];
        const lateBadge = o.is_late_delivery
          ? '<span class="badge badge-late">Atrasada</span>'
          : '<span class="badge badge-ontime">A tiempo</span>';
        const city = o.customer_city ? fmtCategory(o.customer_city) : "—";
        const pay = PAYMENT_LABELS[o.primary_payment_type] || o.primary_payment_type;
        const deliv = o.delivery_days != null ? `${o.delivery_days.toFixed(1)} d` : "—";
        const score = o.review_score != null ? `${o.review_score.toFixed(1)} ★` : "—";
        return `
          <tr>
            <td><code>${o.order_id}</code></td>
            <td>${o.order_date}</td>
            <td>${city}, <strong>${o.customer_state || ""}</strong></td>
            <td><span class="badge ${stClass}">${stLabel}</span></td>
            <td>${lateBadge}</td>
            <td class="num">${o.items_count}</td>
            <td class="num"><strong>${fmtCurrency(o.total_amount)}</strong></td>
            <td>${pay}</td>
            <td class="num">${deliv}</td>
            <td class="num">${score}</td>
          </tr>
        `;
      })
      .join("");
  }

  const startIdx = state.ordersTotal === 0 ? 0 : state.ordersOffset + 1;
  const endIdx = Math.min(state.ordersOffset + data.items.length, state.ordersTotal);
  document.getElementById("orders-counter").textContent =
    `Mostrando ${fmtInt(startIdx)}–${fmtInt(endIdx)} de ${fmtInt(state.ordersTotal)} órdenes`;

  document.getElementById("btn-prev-page").disabled = state.ordersOffset === 0;
  document.getElementById("btn-next-page").disabled = state.ordersOffset + state.ordersLimit >= state.ordersTotal;
}

async function refreshAll() {
  showError("");
  try {
    await loadHealth();
    await Promise.all([
      loadSalesDashboard(),
      loadWarehouseArchitecture(),
      loadOrdersTable(),
    ]);
  } catch (err) {
    showError(err.message || "Error inesperado cargando datos de la API.");
  }
}

function shiftDate(isoDate, daysBack) {
  const dt = new Date(`${isoDate}T00:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() - daysBack);
  return dt.toISOString().slice(0, 10);
}

function bindEvents() {
  // Pestanas
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      document.getElementById(btn.dataset.tab).classList.add("active");
      // Forzar resize de graficos Plotly si se vuelve a Pestana 1
      if (btn.dataset.tab === "panel-ventas") {
        ["chart-daily", "chart-payments", "chart-categories", "chart-map"].forEach((id) => {
          const el = document.getElementById(id);
          if (el && el.data) Plotly.Plots.resize(el);
        });
      }
    });
  });

  // Chips rapidos de rango
  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      const mode = chip.dataset.range;
      if (mode === "all") {
        state.startDate = "";
        state.endDate = "";
        if (state.minDate) document.getElementById("input-start-date").value = state.minDate;
        if (state.maxDate) document.getElementById("input-end-date").value = state.maxDate;
      } else if (state.maxDate) {
        const days = Number(mode);
        state.endDate = state.maxDate;
        state.startDate = shiftDate(state.maxDate, days);
        document.getElementById("input-start-date").value = state.startDate;
        document.getElementById("input-end-date").value = state.endDate;
      }
      state.ordersOffset = 0;
      refreshAll();
    });
  });

  document.getElementById("btn-apply-dates").addEventListener("click", () => {
    document.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
    state.startDate = document.getElementById("input-start-date").value;
    state.endDate = document.getElementById("input-end-date").value;
    state.ordersOffset = 0;
    refreshAll();
  });

  document.getElementById("btn-refresh").addEventListener("click", () => refreshAll());

  document.getElementById("btn-filter-orders").addEventListener("click", () => {
    state.ordersStatus = document.getElementById("filter-status").value;
    state.ordersIsLate = document.getElementById("filter-late").value;
    state.ordersOffset = 0;
    loadOrdersTable().catch((err) => showError(err.message));
  });

  document.getElementById("btn-prev-page").addEventListener("click", () => {
    state.ordersOffset = Math.max(0, state.ordersOffset - state.ordersLimit);
    loadOrdersTable().catch((err) => showError(err.message));
  });

  document.getElementById("btn-next-page").addEventListener("click", () => {
    state.ordersOffset += state.ordersLimit;
    loadOrdersTable().catch((err) => showError(err.message));
  });
}

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  refreshAll();
});
