/* ExpiryGuard dashboard — vanilla JS, no build step. */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const PAGE_SIZE = 100;
const state = { dashboard: null, medicines: [], batches: [], predictions: [], sales: [], health: null, severity: 'all', limits: { batches: PAGE_SIZE, medicines: PAGE_SIZE, predictions: PAGE_SIZE } };
const VIEWS = { overview: 'Overview', inventory: 'Inventory', sales: 'Record sales', predictions: 'Risk predictions' };

const fmt = new Intl.NumberFormat('en-EG', { maximumFractionDigits: 0 });
const qtyFmt = new Intl.NumberFormat('en-EG', { maximumFractionDigits: 2 });
const money = (v) => fmt.format(Number(v || 0));
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const todayISO = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const fmtDate = (iso) => new Date(iso + 'T00:00:00').toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });

/* ---------- Domain rules (mirror backend) ---------- */
const SEVERITY = {
  critical: { label: 'Expired', cls: 'b-critical', color: '#C4291C' },
  high:     { label: 'High',    cls: 'b-high',     color: '#E0661F' },
  medium:   { label: 'Medium',  cls: 'b-medium',   color: '#E0A526' },
  low:      { label: 'Low',     cls: 'b-low',      color: '#3B7DDD' },
  ok:       { label: 'No risk', cls: 'b-ok',       color: '#17A06B' },
};
const RISK_MAP = { expired: 'critical', high: 'high', medium: 'medium', low: 'low', none: 'ok' };
function severity(p) {
  if (p.risk_level && RISK_MAP[p.risk_level]) return RISK_MAP[p.risk_level];
  if (p.days_to_expiry <= 0) return 'critical';
  if (p.predicted_unsold === 0) return 'ok';
  if (p.days_to_expiry <= 30) return 'high';
  if (p.days_to_expiry <= 90) return 'medium';
  return 'low';
}
function batchStatus(b) {
  if (b.quantity <= 0) return 'empty';
  if (b.days_to_expiry <= 0) return 'expired';
  if (b.days_to_expiry <= 90) return 'near';
  return 'ok';
}
const STATUS = {
  expired: { label: 'Expired', cls: 'b-critical', color: '#C4291C' },
  near:    { label: 'Near expiry', cls: 'b-medium', color: '#E0A526' },
  ok:      { label: 'In date', cls: 'b-ok', color: '#17A06B' },
  empty:   { label: 'Out of stock', cls: 'b-muted', color: '#98A2B3' },
};
const badge = (cls, label) => `<span class="badge ${cls}">${esc(label)}</span>`;
function daysText(d) {
  if (d < 0) return `${Math.abs(d)}d ago`;
  if (d === 0) return 'Today';
  return `${d} days`;
}
function meter(days) {
  const pct = days <= 0 ? 100 : Math.max(4, Math.min(100, (days / 365) * 100));
  const color = days <= 0 ? '#C4291C' : days <= 30 ? '#E0661F' : days <= 90 ? '#E0A526' : '#17A06B';
  // Text uses darker shades of the fill colour so it meets WCAG AA contrast (≥ 4.5:1).
  const text = days <= 0 ? 'var(--danger)' : days <= 30 ? 'var(--high)' : days <= 90 ? 'var(--warning)' : 'inherit';
  return `<div class="meter" title="${days <= 0 ? 'Expired' : days + ' days to expiry'}"><div class="meter-track"><div class="meter-fill" style="width:${pct}%;background:${color}"></div></div><span class="meter-text" style="color:${text}">${daysText(days)}</span></div>`;
}

/* ---------- Infrastructure ---------- */
let toastTimer;
function toast(message, error = false) {
  const el = $('#toast');
  el.textContent = message;
  el.classList.toggle('error', error);
  el.classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('visible'), 3600);
}
async function api(url, options = {}) {
  const res = await fetch(url, { ...options, headers: { 'Content-Type': 'application/json', ...(options.headers || {}) } });
  if (res.status === 401) {
    window.location.replace('/login');
    throw new Error('Session expired. Redirecting to sign in…');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join('; ') : data.detail;
    throw new Error(detail || data.message || 'Request failed. Please try again.');
  }
  return data;
}
const errorBox = (msg) => `<div class="empty error-state"><strong>Couldn't load data</strong>${esc(msg)}</div>`;
const emptyBox = (title, text) => `<div class="empty"><strong>${esc(title)}</strong>${esc(text)}</div>`;

/** Build a responsive table. cols: [{ label, cls? }], rows: [{ cells: [html], cls? }] */
function table(cols, rows, emptyTitle = 'Nothing to show', emptyText = 'No records match the current view.') {
  if (!rows.length) return emptyBox(emptyTitle, emptyText);
  const head = cols.map((c) => `<th scope="col" class="${c.cls || ''}">${esc(c.label)}</th>`).join('');
  const body = rows.map((r) => `<tr class="${r.cls || ''}">${r.cells.map((cell, i) => `<td class="${cols[i].cls || ''}" data-label="${esc(cols[i].label)}"><div class="td-val">${cell}</div></td>`).join('')}</tr>`).join('');
  return `<table class="data-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}
function pagedTable(el, key, cols, rows, emptyTitle, emptyText, rerender) {
  const limit = state.limits[key] || PAGE_SIZE;
  const shown = rows.slice(0, limit);
  el.innerHTML = table(cols, shown, emptyTitle, emptyText);
  if (rows.length > shown.length) {
    const rem = rows.length - shown.length;
    const bar = document.createElement('div');
    bar.className = 'table-more';
    bar.innerHTML = `<span class="hint">Showing ${fmt.format(shown.length)} of ${fmt.format(rows.length)}</span><button type="button" class="btn btn-secondary btn-sm">Show ${fmt.format(Math.min(PAGE_SIZE, rem))} more</button>`;
    bar.querySelector('button').addEventListener('click', () => { state.limits[key] = limit + PAGE_SIZE; rerender(); });
    el.appendChild(bar);
  }
}

/* ---------- Navigation ---------- */
function showView(name, { focus = false } = {}) {
  if (!VIEWS[name]) name = 'overview';
  Object.keys(VIEWS).forEach((v) => $(`#${v}View`).classList.toggle('hidden', v !== name));
  $$('.nav-item').forEach((b) => {
    const active = b.dataset.view === name;
    b.classList.toggle('active', active);
    active ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current');
  });
  $('#pageTitle').textContent = VIEWS[name];
  $('#crumbCurrent').textContent = VIEWS[name];
  document.title = `${VIEWS[name]} · ExpiryGuard`;
  $('#topSaleBtn').classList.toggle('hidden', name === 'sales');
  if (location.hash !== `#${name}`) history.replaceState(null, '', `#${name}`);
  closeSidebar();
  if (focus) $('#main').focus({ preventScroll: true });
  window.scrollTo({ top: 0 });
}
$$('[data-view]').forEach((b) => b.addEventListener('click', () => showView(b.dataset.view, { focus: true })));
document.addEventListener('click', (e) => { const go = e.target.closest('[data-go]'); if (go) showView(go.dataset.go, { focus: true }); });
window.addEventListener('hashchange', () => showView(location.hash.slice(1)));

function openSidebar() { $('#sidebar').classList.add('open'); $('#scrim').hidden = false; $('#menuBtn').setAttribute('aria-expanded', 'true'); $('.nav-item.active').focus(); }
function closeSidebar() { $('#sidebar').classList.remove('open'); $('#scrim').hidden = true; $('#menuBtn').setAttribute('aria-expanded', 'false'); }
$('#menuBtn').addEventListener('click', openSidebar);
$('#scrim').addEventListener('click', closeSidebar);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('#sidebar').classList.contains('open')) { closeSidebar(); $('#menuBtn').focus(); } });

/* ---------- Data loading ---------- */
async function loadAll() {
  await Promise.allSettled([loadDashboard(), loadReference(), loadSales(), loadHealth()]);
}
async function loadDashboard(recalculate = false) {
  try {
    const predictions = recalculate ? await api('/api/predictions?recalculate=true') : null;
    const [stats, preds] = await Promise.all([
      api('/api/dashboard'),
      predictions ? Promise.resolve(predictions) : api('/api/predictions'),
    ]);
    state.dashboard = stats; state.predictions = preds;
    renderOverview(); renderPredictions();
  } catch (e) {
    ['#overviewTable', '#predictionTable'].forEach((s) => ($(s).innerHTML = errorBox(e.message)));
    $('#chartWindows').innerHTML = errorBox(e.message);
  }
}
async function loadReference() {
  try {
    const [meds, batches] = await Promise.all([api('/api/medicines'), api('/api/batches')]);
    state.medicines = meds; state.batches = batches;
    renderInventory(); renderSelects(); renderHealthChart(); renderSales();
  } catch (e) {
    ['#batchTable', '#medicineTable'].forEach((s) => ($(s).innerHTML = errorBox(e.message)));
    $('#chartHealth').innerHTML = errorBox(e.message);
  }
}
async function loadSales() {
  try { state.sales = await api('/api/sales'); renderSales(); }
  catch (e) { $('#salesTable').innerHTML = errorBox(e.message); }
}
async function loadHealth() {
  try { state.health = await api('/api/health'); } catch { state.health = null; }
  renderHealth();
}

/* ---------- Overview ---------- */
function renderOverview() {
  const s = state.dashboard, preds = state.predictions;
  $('#kpiMedicines').textContent = fmt.format(s.medicine_count);
  $('#kpiBatches').textContent = fmt.format(s.active_batches);
  $('#kpiUnits').textContent = fmt.format(s.units_in_stock ?? 0);
  $('#kpiRisk').textContent = fmt.format(s.at_risk_batches);
  $('#kpiSoon').textContent = fmt.format(s.expiring_90_days);
  $('#kpiValue').textContent = money(s.egp_at_risk);
  if (s.as_of_date) {
    const isPast = s.as_of_date < todayISO();
    $('#todayChip span').textContent = (isPast ? 'As of ' : '') + fmtDate(s.as_of_date);
    if (!$('#saleDate').dataset.edited) $('#saleDate').value = s.as_of_date;
  }

  const badgeEl = $('#navRiskCount');
  badgeEl.textContent = s.at_risk_batches;
  badgeEl.classList.toggle('hidden', !s.at_risk_batches);

  const expired = preds.filter((p) => p.days_to_expiry <= 0);
  $('#expiredAlert').classList.toggle('hidden', !expired.length);
  if (expired.length) {
    const units = expired.reduce((a, p) => a + p.quantity, 0);
    $('#expiredAlertTitle').textContent = `${expired.length} expired batch${expired.length > 1 ? 'es' : ''} still in stock (${fmt.format(units)} units).`;
  }

  // Bar chart: value at risk by expiry window
  const buckets = [
    { label: 'Expired', test: (d) => d <= 0, color: SEVERITY.critical.color },
    { label: '1–30 days', test: (d) => d > 0 && d <= 30, color: SEVERITY.high.color },
    { label: '31–90 days', test: (d) => d > 30 && d <= 90, color: SEVERITY.medium.color },
    { label: '91–180 days', test: (d) => d > 90 && d <= 180, color: SEVERITY.low.color },
    { label: '180+ days', test: (d) => d > 180, color: '#7C93B5' },
  ].map((b) => ({ ...b, value: preds.filter((p) => b.test(p.days_to_expiry)).reduce((a, p) => a + p.egp_at_risk, 0) }));
  const max = Math.max(...buckets.map((b) => b.value), 1);
  const total = buckets.reduce((a, b) => a + b.value, 0);
  $('#chartWindows').innerHTML = `<div role="list" class="bar-chart">${buckets.map((b) => `
      <div class="bar-row${b.value ? '' : ' is-zero'}" role="listitem" aria-label="${b.label}: ${money(b.value)} EGP">
        <span class="bar-label">${b.label}</span>
        <div class="bar-track" aria-hidden="true"><div class="bar-fill" style="width:${(b.value / max) * 100}%;background:${b.color}"></div></div>
        <span class="bar-value">${money(b.value)} EGP</span>
      </div>`).join('')}</div>
    <div class="chart-foot"><span>Total exposure</span><strong>${money(total)} EGP</strong></div>`;

  // Priority table — expired stock first (quarantine is the most urgent action), then by value.
  const rank = { critical: 0, high: 1, medium: 2, low: 3, ok: 4 };
  const top = preds.filter((p) => p.predicted_unsold > 0)
    .sort((a, b) => rank[severity(a)] - rank[severity(b)] || b.egp_at_risk - a.egp_at_risk).slice(0, 5);
  $('#overviewTable').innerHTML = table(
    [{ label: 'Medicine / batch' }, { label: 'Risk' }, { label: 'Expiry' }, { label: 'Predicted unsold', cls: 'num' }, { label: 'At risk', cls: 'num' }, { label: 'Suggested action' }],
    top.map((p) => { const sv = severity(p); return { cls: sv === 'critical' ? 'row-critical' : '', cells: [
      `<span class="cell-main">${esc(p.medicine)}</span><span class="cell-sub mono">${esc(p.batch_code)}</span>`,
      badge(SEVERITY[sv].cls, SEVERITY[sv].label), meter(p.days_to_expiry),
      `${fmt.format(p.predicted_unsold)} <span class="cell-sub" style="display:inline">/ ${fmt.format(p.quantity)}</span>`,
      `<strong style="color:var(--text)">${money(p.egp_at_risk)} EGP</strong>`, esc(p.suggested_action)] }; }),
    'No predicted risk', 'No batches are currently predicted to remain unsold. 🎉'
  );
}

function renderHealthChart() {
  const stocked = state.batches.filter((b) => b.quantity > 0);
  const groups = ['expired', 'near', 'ok'].map((k) => ({ k, ...STATUS[k], n: stocked.filter((b) => batchStatus(b) === k).length }));
  const total = stocked.length;
  const r = 15.915; // circumference = 100
  let offset = 0;
  const arcs = total ? groups.filter((g) => g.n).map((g) => {
    const len = (g.n / total) * 100;
    const arc = `<circle cx="21" cy="21" r="${r}" fill="none" stroke="${g.color}" stroke-width="5" stroke-dasharray="${Math.max(len - 0.8, 0.1)} ${100 - len + 0.8}" stroke-dashoffset="${-offset}"></circle>`;
    offset += len; return arc;
  }).join('') : '';
  $('#chartHealth').innerHTML = `
    <div class="donut" role="img" aria-label="${groups.map((g) => `${g.n} ${g.label}`).join(', ')}">
      <svg viewBox="0 0 42 42"><circle cx="21" cy="21" r="${r}" fill="none" stroke="#EEF1F5" stroke-width="5"></circle>${arcs}</svg>
      <div class="donut-center"><strong>${total}</strong><span>batches</span></div>
    </div>
    <ul class="legend">${groups.map((g) => `<li><span class="swatch" style="background:${g.color}"></span>${g.label}<strong>${g.n}</strong></li>`).join('')}</ul>`;
}

/* ---------- Inventory ---------- */
function renderInventory() {
  const q = $('#batchSearch').value.trim().toLowerCase();
  const f = $('#batchFilter').value;
  const rows = state.batches
    .filter((b) => !q || `${b.medicine_name} ${b.medicine_name_ar || ''} ${b.batch_code}`.toLowerCase().includes(q))
    .filter((b) => f === 'all' || batchStatus(b) === f);
  pagedTable(
    $('#batchTable'), 'batches',
    [{ label: 'Medicine / batch' }, { label: 'Status' }, { label: 'Expiry date' }, { label: 'Time left' }, { label: 'On hand', cls: 'num' }, { label: 'Cost / unit', cls: 'num' }, { label: 'Price / unit', cls: 'num' }],
    rows.map((b) => { const st = batchStatus(b); return { cls: st === 'expired' ? 'row-critical' : '', cells: [
      `<span class="cell-main">${esc(b.medicine_name)}</span><span class="cell-sub mono">${esc(b.batch_code)}</span>`,
      badge(STATUS[st].cls, STATUS[st].label), esc(fmtDate(b.expiry_date)), meter(b.days_to_expiry),
      fmt.format(b.quantity), `${money(b.purchase_price)} EGP`, `${money(b.unit_price)} EGP`] }; }),
    state.batches.length ? 'No matching batches' : 'No batches yet',
    state.batches.length ? 'Try a different search or status filter.' : 'Add your first batch to start tracking expiry.',
    renderInventory
  );

  const stockByMed = {};
  state.batches.forEach((b) => { stockByMed[b.medicine_id] = (stockByMed[b.medicine_id] || 0) + b.quantity; });
  pagedTable(
    $('#medicineTable'), 'medicines',
    [{ label: 'Medicine' }, { label: 'Active ingredient' }, { label: 'Manufacturer' }, { label: 'Units on hand', cls: 'num' }, { label: 'Selling price', cls: 'num' }],
    state.medicines.map((m) => ({ cells: [
      `<span class="cell-main">${esc(m.name_en)}</span>${m.name_ar ? `<span class="cell-sub cell-ar" dir="rtl" lang="ar">${esc(m.name_ar)}</span>` : ''}`,
      esc(m.active_ingredient || '—'), esc(m.manufacturer || '—'), fmt.format(stockByMed[m.id] || 0), `${money(m.unit_price)} EGP`] })),
    'No medicines yet', 'Add a medicine to build your catalogue.',
    renderInventory
  );
}
$('#batchSearch').addEventListener('input', () => { state.limits.batches = PAGE_SIZE; renderInventory(); });
$('#batchFilter').addEventListener('change', () => { state.limits.batches = PAGE_SIZE; renderInventory(); });

function renderSelects() {
  const opts = state.medicines.map((m) => `<option value="${m.id}">${esc(m.name_en)}${m.name_ar ? ` — ${esc(m.name_ar)}` : ''}</option>`).join('');
  const placeholder = state.medicines.length ? '<option value="" disabled selected>Select a medicine…</option>' : '<option value="" disabled selected>Add a medicine first</option>';
  const keep = $('#saleMedicine').value;
  $('#batchMedicine').innerHTML = placeholder + opts;
  $('#saleMedicine').innerHTML = placeholder + opts;
  if (keep && state.medicines.some((m) => String(m.id) === keep)) $('#saleMedicine').value = keep;
  renderSaleBatches();
}

/* ---------- Sales ---------- */
function renderSaleBatches() {
  const med = Number($('#saleMedicine').value);
  const sellable = state.batches.filter((b) => b.medicine_id === med && b.quantity > 0 && b.days_to_expiry > 0).sort((a, b) => a.days_to_expiry - b.days_to_expiry);
  const expired = state.batches.filter((b) => b.medicine_id === med && b.quantity > 0 && b.days_to_expiry <= 0).length;
  $('#saleBatch').innerHTML = '<option value="">Do not link to a batch</option>' + sellable.map((b, i) =>
    `<option value="${b.id}">${esc(b.batch_code)} · ${b.quantity} available · exp. ${esc(fmtDate(b.expiry_date))}${i === 0 ? ' (FEFO)' : ''}</option>`).join('');
  if (sellable.length) $('#saleBatch').value = String(sellable[0].id);
  const hint = $('#saleBatchHint');
  if (!med) { hint.textContent = 'Select a medicine to see its batches, ordered first-expiry, first-out.'; hint.classList.remove('warn'); }
  else if (expired) { hint.textContent = `${expired} expired batch${expired > 1 ? 'es are' : ' is'} hidden — expired stock can't be sold.`; hint.classList.add('warn'); }
  else { hint.textContent = sellable.length ? 'The earliest-expiring batch is pre-selected (FEFO).' : 'No sellable batches for this medicine.'; hint.classList.remove('warn'); }
  updateQtyLimit();
}
function updateQtyLimit() {
  const b = state.batches.find((x) => String(x.id) === $('#saleBatch').value);
  const qty = $('#saleQty');
  b ? qty.setAttribute('max', b.quantity) : qty.removeAttribute('max');
}
$('#saleMedicine').addEventListener('change', renderSaleBatches);
$('#saleBatch').addEventListener('change', updateQtyLimit);

function renderSales() {
  const codes = Object.fromEntries(state.batches.map((b) => [b.id, b.batch_code]));
  $('#salesTable').innerHTML = table(
    [{ label: 'Medicine' }, { label: 'Batch' }, { label: 'Quantity', cls: 'num' }, { label: 'Sale date' }],
    state.sales.map((s) => ({ cells: [
      `<span class="cell-main">${esc(s.medicine_name)}</span>`,
      s.batch_id ? `<span class="mono">${esc(s.batch_code || codes[s.batch_id] || '#' + s.batch_id)}</span>` : '<span class="cell-sub" style="display:inline">Not linked</span>',
      qtyFmt.format(s.quantity), esc(fmtDate(s.sale_date))] })),
    'No sales yet', 'Recorded sales will appear here.'
  );
}
$('#refreshSales').addEventListener('click', async () => { $('#salesTable').innerHTML = '<div class="loading">Refreshing…</div>'; await loadSales(); });

/* ---------- Predictions ---------- */
function renderHealth() {
  const h = state.health;
  const trained = h && h.model === 'trained_model';
  $('#engineName').textContent = !h ? 'Unavailable' : trained ? 'Trained ML model' : 'Historical average';
  $('#engineCard').classList.toggle('is-fallback', !trained);
  $('#modelStatus').innerHTML = !h ? 'Prediction engine status unavailable.'
    : trained ? `Forecasts from the trained LightGBM demand model${h.model_version ? ` (v${esc(h.model_version)})` : ''}.`
    : `Using historical-average fallback — connect the trained model artifact to enable ML forecasts.${h.model_error ? ` (${esc(h.model_error)})` : ''}`;
}
function renderPredictions() {
  const preds = state.predictions;
  const counts = { all: preds.length };
  Object.keys(SEVERITY).forEach((k) => (counts[k] = preds.filter((p) => severity(p) === k).length));
  const chips = [['all', 'All'], ...Object.entries(SEVERITY).map(([k, v]) => [k, v.label])];
  $('#severityFilters').innerHTML = chips.map(([k, label]) =>
    `<button type="button" class="chip" data-sev="${k}" aria-pressed="${state.severity === k}">${k !== 'all' ? `<span class="swatch" style="width:8px;height:8px;border-radius:50%;background:${SEVERITY[k].color}"></span>` : ''}${label} <span class="count">${counts[k]}</span></button>`).join('');
  const order = { critical: 0, high: 1, medium: 2, low: 3, ok: 4 };
  const rows = preds.filter((p) => state.severity === 'all' || severity(p) === state.severity)
    .sort((a, b) => order[severity(a)] - order[severity(b)] || b.egp_at_risk - a.egp_at_risk);
  pagedTable(
    $('#predictionTable'), 'predictions',
    [{ label: 'Medicine / batch' }, { label: 'Risk' }, { label: 'Time left' }, { label: 'Stock', cls: 'num' }, { label: 'Daily demand', cls: 'num' }, { label: 'Predicted unsold', cls: 'num' }, { label: 'At risk', cls: 'num' }, { label: 'Suggested action' }],
    rows.map((p) => { const sv = severity(p); return { cls: sv === 'critical' ? 'row-critical' : '', cells: [
      `<span class="cell-main">${esc(p.medicine)}</span><span class="cell-sub mono">${esc(p.batch_code)}</span>`,
      badge(SEVERITY[sv].cls, SEVERITY[sv].label), meter(p.days_to_expiry), fmt.format(p.quantity),
      p.days_to_expiry <= 0 ? '—' : Number(p.predicted_daily_demand ?? 0).toFixed(2),
      fmt.format(p.predicted_unsold), `<strong style="color:${p.egp_at_risk ? 'var(--text)' : 'var(--muted)'}">${money(p.egp_at_risk)} EGP</strong>`, esc(p.suggested_action)] }; }),
    'No batches to assess', 'Add stock batches to generate expiry-risk predictions.',
    renderPredictions
  );
}
$('#severityFilters').addEventListener('click', (e) => { const c = e.target.closest('[data-sev]'); if (!c) return; state.severity = c.dataset.sev; state.limits.predictions = PAGE_SIZE; renderPredictions(); $(`[data-sev="${state.severity}"]`).focus(); });
$('#refreshPredictions').addEventListener('click', async (e) => { e.currentTarget.disabled = true; $('#predictionTable').innerHTML = '<div class="loading">Recalculating…</div>'; await loadDashboard(true); e.currentTarget.disabled = false; toast('Predictions recalculated.'); });

/* ---------- Forms & dialogs ---------- */
$('#openMedicine').addEventListener('click', () => { $('#medicineDialog').showModal(); $('#mName').focus(); });
$('#openBatch').addEventListener('click', () => { $('#batchDialog').showModal(); $('#batchMedicine').focus(); });
$$('dialog [data-close]').forEach((b) => b.addEventListener('click', () => b.closest('dialog').close()));
$$('dialog').forEach((d) => {
  d.addEventListener('click', (e) => { if (e.target === d) d.close(); }); // backdrop click
  d.addEventListener('close', () => { const f = $('form', d); f.reset(); $$('[aria-invalid]', f).forEach((i) => i.removeAttribute('aria-invalid')); });
});

function validate(form) {
  let first = null;
  $$('input, select', form).forEach((el) => {
    const ok = el.checkValidity();
    ok ? el.removeAttribute('aria-invalid') : el.setAttribute('aria-invalid', 'true');
    if (!ok && !first) first = el;
  });
  if (first) { first.focus(); toast(first.validationMessage || 'Please complete the required fields.', true); return false; }
  return true;
}
async function submit(form, fn) {
  if (!validate(form)) return;
  const btn = $('button[type="submit"]', form);
  btn.disabled = true;
  try { await fn(Object.fromEntries(new FormData(form).entries())); }
  catch (err) { toast(err.message, true); }
  finally { btn.disabled = false; }
}

$('#medicineForm').addEventListener('submit', (e) => { e.preventDefault(); submit(e.currentTarget, async (p) => {
  p.unit_price = Number(p.unit_price);
  for (const k of Object.keys(p)) if (p[k] === '') p[k] = null;
  await api('/api/medicines', { method: 'POST', body: JSON.stringify(p) });
  $('#medicineDialog').close(); toast(`${p.name_en} added to the catalogue.`);
  await Promise.all([loadReference(), loadDashboard()]);
}); });

$('#batchForm').addEventListener('submit', (e) => { e.preventDefault(); submit(e.currentTarget, async (p) => {
  p.medicine_id = Number(p.medicine_id); p.quantity = Number(p.quantity); p.purchase_price = Number(p.purchase_price);
  await api('/api/batches', { method: 'POST', body: JSON.stringify(p) });
  $('#batchDialog').close(); toast(`Batch ${p.batch_code} added.`);
  await Promise.all([loadReference(), loadDashboard()]);
}); });

$('#saleForm').addEventListener('submit', (e) => { e.preventDefault(); const form = e.currentTarget; submit(form, async (p) => {
  p.medicine_id = Number(p.medicine_id); p.quantity = Number(p.quantity); p.batch_id = p.batch_id ? Number(p.batch_id) : null;
  await api('/api/sales', { method: 'POST', body: JSON.stringify(p) });
  $('#saleQty').value = ''; $('#saleDate').value = state.dashboard?.as_of_date || todayISO(); delete $('#saleDate').dataset.edited;
  toast(p.batch_id ? 'Sale recorded — batch stock updated.' : 'Sale recorded.');
  await Promise.all([loadSales(), loadReference(), loadDashboard()]);
}); });

/* ---------- Init ---------- */
const logoutBtn = $('#logoutBtn');
if (logoutBtn) {
  logoutBtn.addEventListener('click', async () => {
    logoutBtn.disabled = true;
    try { await fetch('/api/auth/logout', { method: 'POST' }); } catch {}
    window.location.replace('/login');
  });
}
$('#saleDate').addEventListener('change', () => { $('#saleDate').dataset.edited = '1'; });
$('#saleDate').value = todayISO();
$('#saleDate').max = todayISO();
$('#todayChip span').textContent = new Date().toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
showView(location.hash.slice(1) || 'overview');
loadAll();
