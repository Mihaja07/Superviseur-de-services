const COLORS = {
    up: '#189873',
    down: '#d64545',
    paused: '#c17d17',
    unknown: '#c7cdd6',
    memory: '#5b9bd5',
    diskRead: '#189873',
    diskWrite: '#5b9bd5',
    grid: '#e1e6ed',
    muted: '#6b7688',
};

const LOCALE = 'fr-FR';

const REFRESH_INTERVAL_MS = 10000;

document.getElementById("offline-message").classList.add("hidden");   //Hide offline message

Chart.defaults.font.family = getComputedStyle(document.documentElement).getPropertyValue('--sans') || 'system-ui';
Chart.defaults.color = COLORS.muted;

/* ---------- date helpers ---------- */

// Timestamps are "YYYY-MM-DD HH:MM:SS" in the machine's local time with no
// offset marker. A date-time string without an offset is parsed as local time.
function parseLocal(str) {
    return new Date(str.replace(' ', 'T'));
}

function toLocalString(date) {
    const p = n => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())} ` +
        `${p(date.getHours())}:${p(date.getMinutes())}:${p(date.getSeconds())}`;
}

function localNowString() {
    const date = new Date();
    const p = n => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())} ` +
        `${p(date.getHours())}:${p(date.getMinutes())}:${p(date.getSeconds())}`;
}

function isSameLocalDay(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}

function formatRangeLabel(granularity, startStr, endStr) {
    const start = parseLocal(startStr);
    // end is exclusive - step back a moment so it reads as "part of this range"
    const inclusiveEnd = new Date(parseLocal(endStr).getTime() - 1000);
    const now = new Date();

    if (granularity === 'live') {
        return start.toLocaleTimeString(LOCALE, { hour: 'numeric', minute: '2-digit' }) + ' – ' +
            inclusiveEnd.toLocaleTimeString(LOCALE, { hour: 'numeric', minute: '2-digit' }) + ' (en direct)';
    }
    if (granularity === 'hour') {
        return start.toLocaleTimeString(LOCALE, { hour: 'numeric', minute: '2-digit' }) + ' – ' +
            inclusiveEnd.toLocaleTimeString(LOCALE, { hour: 'numeric', minute: '2-digit' }) + ', ' +
            start.toLocaleDateString(LOCALE, { month: 'short', day: 'numeric', year: 'numeric' });
    }
    if (granularity === 'day') {
        if (isSameLocalDay(start, now)) {
            return "Aujourd'hui, " + start.toLocaleDateString(LOCALE, { month: 'short', day: 'numeric', year: 'numeric' });
        }
        const yesterday = new Date(now);
        yesterday.setDate(now.getDate() - 1);
        if (isSameLocalDay(start, yesterday)) {
            return 'Hier, ' + start.toLocaleDateString(LOCALE, { month: 'short', day: 'numeric', year: 'numeric' });
        }
        return start.toLocaleDateString(LOCALE, { weekday: 'long', month: 'short', day: 'numeric', year: 'numeric' });
    }
    if (granularity === 'week') {
        return start.toLocaleDateString(LOCALE, { month: 'short', day: 'numeric' }) + ' – ' +
            inclusiveEnd.toLocaleDateString(LOCALE, { month: 'short', day: 'numeric', year: 'numeric' });
    }
    // month
    return start.toLocaleDateString(LOCALE, { month: 'long', year: 'numeric' });
}

/* ---------- byte formatting for disk I/O ---------- */

// Picks one unit (KB/s or MB/s) for the whole chart based on the largest
// value present, so every tick/tooltip on that chart reads consistently.
// disk_read/disk_write are already bytes-per-second (service_utils divides
// by the elapsed sampling time), so the unit is a rate, not a total.
function pickByteUnit(values) {
    const max = Math.max(0, ...values.filter(v => v !== null && v !== undefined));
    if (max >= 1024 * 1024) return { divisor: 1024 * 1024, suffix: ' Mo/s' };
    return { divisor: 1024, suffix: ' Ko/s' };
}

/* ---------- chart rendering ---------- */

let charts = {};

function baseScales(yFormat) {
    return {
        x: {
            grid: { color: COLORS.grid },
            ticks: { color: COLORS.muted, maxRotation: 0, autoSkip: true, maxTicksLimit: 8 },
        },
        y: {
            beginAtZero: true,
            grid: { color: COLORS.grid },
            ticks: { color: COLORS.muted, callback: yFormat },
        },
    };
}

// Creates the chart on first call; on every later call it just swaps the
// labels/datasets of the existing chart instance and lets Chart.js animate
// the difference, instead of tearing down and rebuilding.
function upsertLineChart(canvasId, labels, series, yFormat) {
    // series: [{ data, color }, ...]
    let chart = charts[canvasId];
    if (chart) {
        chart.data.labels = labels;
        series.forEach((s, i) => {
            chart.data.datasets[i].data = s.data;
        });
        chart.update();
        return;
    }

    const dense = labels.length > 40;
    charts[canvasId] = new Chart(document.getElementById(canvasId), {
        type: 'line',
        data: {
            labels,
            datasets: series.map(s => ({
                data: s.data,
                borderColor: s.color,
                backgroundColor: s.color,
                // Missing points stay as real gaps in the line (a point in
                // time with no data) instead of being spanned/stretched
                // between the two nearest real values.
                spanGaps: false,
                tension: 0.25,
                borderWidth: 2,
                pointRadius: dense ? 0 : 2.5,
                pointHoverRadius: 4,
            })),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: (ctx) => {
                            const raw = ctx.raw;
                            if (raw === null || raw === undefined) return 'Inconnue';
                            const label = ctx.dataset.label ? ctx.dataset.label + ': ' : '';
                            return label + yFormat(raw);
                        },
                    },
                },
            },
            scales: baseScales(yFormat),
        },
    });
}

const STATUS_LABELS = { up: 'Actif', down: 'En panne', unknown: 'Inconnue' };
const STATUS_COLORS = { up: COLORS.up, down: COLORS.down, unknown: COLORS.unknown };

// A flat colored strip, one block per bucket - green/red/gray for up/down/unknown.
function upsertStatusChart(canvasId, buckets) {
    const labels = buckets.map(b => b.label);
    const data = buckets.map(() => 1);
    const colors = buckets.map(b => STATUS_COLORS[b.status] || COLORS.unknown);
    const statuses = buckets.map(b => b.status);

    let chart = charts[canvasId];
    if (chart) {
        chart.data.labels = labels;
        chart.data.datasets[0].data = data;
        chart.data.datasets[0].backgroundColor = colors;
        // The tooltip callback below reads this on every hover rather than
        // closing over the `buckets` array from chart creation time, which
        // would otherwise go stale (and misreport status/gray it out) as
        // soon as the chart is updated with fresh data.
        chart.data.datasets[0].statuses = statuses;
        chart.update();
        return;
    }

    charts[canvasId] = new Chart(document.getElementById(canvasId), {
        type: 'bar',
        data: { labels, datasets: [{ data, backgroundColor: colors, statuses, categoryPercentage: 1, barPercentage: 1 }] },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: (ctx) => STATUS_LABELS[ctx.dataset.statuses[ctx.dataIndex]] || 'Inconnue',
                    },
                },
            },
            scales: {
                x: { display: false, grid: { display: false } },
                y: { display: false, max: 1, grid: { display: false } },
            },
        },
    });
}

/* ---------- HTTP status code chart ---------- */

// One stacked bar per bucket, split by status class. Each bucket's raw
// {code: count} map comes from the API (`status_codes`); a failed check is
// stored with code 0, which is shown as "no response". 1xx codes are never a
// final response (requests follows them), so they aren't tracked.
const STATUS_CODE_CLASSES = [
    { key: '2xx', label: '2xx · Succès', color: COLORS.up, match: c => c >= 200 && c < 300 },
    { key: '3xx', label: '3xx · Redirection', color: COLORS.memory, match: c => c >= 300 && c < 400 },
    { key: '4xx', label: '4xx · Erreur client', color: COLORS.paused, match: c => c >= 400 && c < 500 },
    { key: '5xx', label: '5xx · Erreur serveur', color: COLORS.down, match: c => c >= 500 && c < 600 },
    { key: 'none', label: 'Sans réponse', color: COLORS.unknown, match: c => c === 0 },
];

// Read by the tooltip on every hover (see upsertStatusChart for why the
// callback can't just close over the array from chart creation time).
let statusCodeBuckets = [];

// -> one array per STATUS_CODE_CLASSES entry, each a list of [code, count]
function groupStatusCodes(bucket) {
    const groups = STATUS_CODE_CLASSES.map(() => []);
    Object.entries(bucket.status_codes || {}).forEach(([code, count]) => {
        const n = Number(code);
        const idx = STATUS_CODE_CLASSES.findIndex(cls => cls.match(n));
        if (idx !== -1) groups[idx].push([n, count]);
    });
    groups.forEach(g => g.sort((a, b) => a[0] - b[0]));
    return groups;
}

function renderStatusCodeLegend() {
    const el = document.getElementById('status-code-legend');
    if (el.childElementCount) return;
    el.innerHTML = STATUS_CODE_CLASSES
        .map(cls => `<span><span class="swatch" style="background:${cls.color}"></span>${cls.label}</span>`)
        .join('');
}

function upsertStatusCodeChart(canvasId, buckets) {
    statusCodeBuckets = buckets;
    const labels = buckets.map(b => b.label);
    const grouped = buckets.map(groupStatusCodes);
    const series = STATUS_CODE_CLASSES.map((cls, i) =>
        grouped.map(g => g[i].reduce((sum, [, count]) => sum + count, 0)));

    let chart = charts[canvasId];
    if (chart) {
        chart.data.labels = labels;
        series.forEach((data, i) => { chart.data.datasets[i].data = data; });
        chart.update();
        return;
    }

    const scales = baseScales(v => v);
    scales.x.stacked = true;
    scales.y.stacked = true;
    scales.y.ticks.precision = 0;
    scales.y.title = { display: true, text: 'Vérifications', color: COLORS.muted, font: { size: 11 } };

    charts[canvasId] = new Chart(document.getElementById(canvasId), {
        type: 'bar',
        data: {
            labels,
            datasets: STATUS_CODE_CLASSES.map((cls, i) => ({
                label: cls.label,
                data: series[i],
                backgroundColor: cls.color,
                categoryPercentage: 0.9,
                barPercentage: 0.9,
                maxBarThickness: 48,
            })),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    // skip classes with nothing in this bucket
                    filter: (item) => item.raw > 0,
                    callbacks: {
                        label: (ctx) => {
                            const cls = STATUS_CODE_CLASSES[ctx.datasetIndex];
                            const codes = groupStatusCodes(statusCodeBuckets[ctx.dataIndex])[ctx.datasetIndex];
                            if (cls.key === 'none') {
                                return ctx.raw > 1 ? `${cls.label} (×${ctx.raw})` : cls.label;
                            }
                            return cls.key + ' : ' +
                                codes.map(([code, n]) => n > 1 ? `${code} (×${n})` : code).join(', ');
                        },
                    },
                },
            },
            scales,
        },
    });
}

/* ---------- service info bar ---------- */

function renderServiceInfo(service) {
    const el = document.getElementById('service-info');
    el.innerHTML = `
    <span class="info-item"><span class="info-label">Nom:</span><span class="info-value">${escapeHtml(service.name)}</span></span>
    <span class="info-item"><span class="info-label">Protocole:</span><span class="info-value">${escapeHtml(service.protocol.toUpperCase())}</span></span>
    <span class="info-item"><span class="info-label">Hôte:</span><span class="info-value">${escapeHtml(service.host)}</span></span>
    <span class="info-item"><span class="info-label">Port:</span><span class="info-value">${service.port}</span></span>
  `;
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

/* ---------- summary stat tiles ---------- */

function computePeriodStats(buckets) {
    let totalChecks = 0;
    let cpuSum = 0, cpuN = 0, memSum = 0, memN = 0, latSum = 0, latN = 0;

    buckets.forEach(b => {
        totalChecks += b.checks;
        if (b.avg_cpu !== null && b.avg_cpu !== undefined) { cpuSum += b.avg_cpu; cpuN++; }
        if (b.avg_memory !== null && b.avg_memory !== undefined) { memSum += b.avg_memory; memN++; }
        if (b.avg_latency !== null && b.avg_latency !== undefined) { latSum += b.avg_latency; latN++; }
    });

    return {
        avgCpu: cpuN ? Math.round((cpuSum / cpuN) * 100) / 100 : null,
        avgMemory: memN ? Math.round((memSum / memN) * 10) / 10 : null,
        avgLatency: latN ? Math.round((latSum / latN) * 1000) / 1000 : null,
        totalChecks,
    };
}

function renderStats(payload) {
    const statsRow = document.getElementById('stats-row');
    const service = payload.service;
    const current = payload.current;
    const period = computePeriodStats(payload.buckets);
    const isHttp = service.protocol === 'http';

    let statusLabel = 'aucune donnée', statusClass = '';
    if (!service.enabled) {
        statusLabel = 'en pause'; statusClass = 'paused';
    } else if (current) {
        if (current.history.data.up) { statusLabel = 'actif'; statusClass = 'up'; }
        else { statusLabel = 'en panne'; statusClass = 'down'; }
    }

    document.getElementById('latency-title').textContent = isHttp ? 'Temps de réponse' : 'Temps de connexion';
    const latencyLabel = isHttp ? 'Temps de réponse moyen' : 'Temps de connexion moyen';
    const latencyUnit = ' ms';
    const avgLatencyDisplay = period.avgLatency !== null ? period.avgLatency + latencyUnit : '—';

    statsRow.innerHTML = `
    <div class="stat-tile">
      <div class="stat-label">Statut actuel</div>
      <div class="stat-value ${statusClass}">${statusLabel}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">CPU moyen</div>
      <div class="stat-value">${period.avgCpu !== null ? period.avgCpu + '%' : '—'}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">Mémoire moyenne</div>
      <div class="stat-value">${period.avgMemory !== null ? period.avgMemory + ' Mo' : '—'}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">${latencyLabel}</div>
      <div class="stat-value">${avgLatencyDisplay}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">Vérifications enregistrées</div>
      <div class="stat-value">${period.totalChecks}</div>
    </div>
  `;
}

/* ---------- orchestration ---------- */

function renderAll(payload) {
    renderServiceInfo(payload.service);
    renderStats(payload);

    const hasAnyChecks = payload.buckets.some(b => b.checks > 0);
    document.getElementById('no-data-msg').style.display = hasAnyChecks ? 'none' : 'block';

    const labels = payload.buckets.map(b => b.label);
    const isHttp = payload.service.protocol === 'http';

    upsertStatusChart('chart-status', payload.buckets);

    upsertLineChart('chart-latency', labels,
        [{ data: payload.buckets.map(b => b.avg_latency), color: COLORS.paused }], (v => Math.round(v) + ' ms'));

    upsertLineChart('chart-cpu', labels,
        [{ data: payload.buckets.map(b => b.avg_cpu), color: COLORS.up }],
        v => Math.round(v) + '%');

    upsertLineChart('chart-memory', labels,
        [{ data: payload.buckets.map(b => b.avg_memory), color: COLORS.memory }],
        v => Math.round(v) + ' Mo');

    const readRaw = payload.buckets.map(b => b.avg_disk_read);
    const writeRaw = payload.buckets.map(b => b.avg_disk_write);
    const unit = pickByteUnit([...readRaw, ...writeRaw]);
    upsertLineChart('chart-disk', labels,
        [
            { data: readRaw.map(v => v === null ? null : Math.round((v / unit.divisor) * 100) / 100), color: COLORS.diskRead },
            { data: writeRaw.map(v => v === null ? null : Math.round((v / unit.divisor) * 100) / 100), color: COLORS.diskWrite },
        ],
        v => v + unit.suffix);

    // Status codes only exist for HTTP services; TCP keeps the original set of charts.
    const statusCodePanel = document.getElementById('status-code-panel');
    if (isHttp) {
        statusCodePanel.style.display = '';
        renderStatusCodeLegend();
        upsertStatusCodeChart('chart-status-code', payload.buckets);
    } else {
        statusCodePanel.style.display = 'none';
        // Drop the instance so a later HTTP service gets a fresh chart
        // created while its panel is visible (Chart.js sizes to its container).
        if (charts['chart-status-code']) {
            charts['chart-status-code'].destroy();
            delete charts['chart-status-code'];
        }
    }

    document.getElementById('range-text').textContent =
        formatRangeLabel(payload.granularity, payload.range.start, payload.range.end);
    document.getElementById('prev-btn').disabled = !payload.has_previous;
    document.getElementById('next-btn').disabled = !payload.has_next;

    // Only the "live" view polls, sliding its window forward each tick so
    // the chart appears to scroll left as old minutes drop off. Every other
    // granularity (including "hour") is a fixed, browsable period that stays
    // static once loaded.
    state.live = payload.granularity === 'live';
    const dot = document.getElementById('live-dot');
    dot.classList.toggle('on', state.live);
    dot.title = state.live ? 'En direct - mise à jour automatique' : 'Période historique';

    state.currentStart = payload.range.start;
    state.currentEnd = payload.range.end;
}

/* ---------- state + navigation ---------- */

const serviceSelect = document.getElementById('service-select');
const granularitySelect = document.getElementById('granularity-select');
const prevBtn = document.getElementById('prev-btn');
const nextBtn = document.getElementById('next-btn');

const state = {
    serviceId: serviceSelect.value,
    granularity: granularitySelect.value,
    anchor: localNowString(),
    currentStart: null,
    currentEnd: null,
    live: false,
};

async function loadHistory() {
    try {
        const url = `/api/services/${state.serviceId}/history` +
            `?granularity=${encodeURIComponent(state.granularity)}` +
            `&anchor=${encodeURIComponent(state.anchor)}`;
        const res = await fetch(url);
        if (!res.ok) throw new Error('bad response');
        const payload = await res.json();
        state.anchor = payload.range.start; // normalize to the bucket the backend actually resolved
        renderAll(payload);
        document.getElementById("offline-message").classList.add("hidden");
    } catch (err) {
        console.error("Échec du chargement de l'historique :", err);
        document.getElementById("offline-message").classList.remove("hidden");
    }
}

serviceSelect.addEventListener('change', () => {
    state.serviceId = serviceSelect.value;
    state.anchor = localNowString();
    loadHistory();
});

granularitySelect.addEventListener('change', () => {
    state.granularity = granularitySelect.value;
    state.anchor = localNowString();
    loadHistory();
});

prevBtn.addEventListener('click', () => {
    // one second before the current range's start lands the anchor inside
    // the previous bucket once the backend floors it to the granularity
    const before = parseLocal(state.currentStart);
    before.setSeconds(before.getSeconds() - 1);
    state.anchor = toLocalString(before);
    loadHistory();
});

nextBtn.addEventListener('click', () => {
    // the current range's end is the exact start of the next one
    state.anchor = state.currentEnd;
    loadHistory();
});


// Render from the server-embedded initial payload first, avoiding a
// redundant fetch for the data the page was just rendered with.
const initialDataEl = document.getElementById('initial-data');
if (initialDataEl) {
    const initial = JSON.parse(initialDataEl.textContent);
    if (initial) {
        serviceSelect.value = initial.service.id;
        granularitySelect.value = initial.granularity;
        state.serviceId = initial.service.id;
        state.granularity = initial.granularity;
        state.anchor = initial.range.start;
        renderAll(initial);
    }
}

async function liveUpdate() {
    let start = Date.now();

    if (state.live) {   //Only update when state is live
        state.anchor = localNowString();
        await loadHistory();
    }

    let end = Date.now();
    let elapsed = end - start;
    setTimeout(liveUpdate, Math.max(REFRESH_INTERVAL_MS - elapsed, 0));
}

liveUpdate();