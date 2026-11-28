// Refresh interval, in milliseconds. Change this one value to test different polling rates.
const REFRESH_INTERVAL_MS = 10000;
const LOCALE = 'fr-FR';

function applyStatus(row, serviceId, entry) {
  const dot = document.getElementById('dot-' + serviceId);
  const status = document.getElementById('status-' + serviceId);
  const cpu = document.getElementById('cpu-' + serviceId);
  const memory = document.getElementById('memory-' + serviceId);
  if (!dot || !status) return; // service no longer in the DOM

  if (!entry) {
    dot.className = 'dot';
    status.className = 'status-text';
    status.textContent = 'aucune donnée';
    if (cpu) cpu.textContent = '—';
    if (memory) memory.textContent = '—';
    return;
  }

  const data = entry.history.data;
  const isUp = !!data.up;
  const paused = entry.enabled === false;

  let state = 'down';
  let label = 'en panne';
  if (paused) {
    state = 'paused';
    label = 'en pause';
  } else if (isUp) {
    state = 'up';
    label = 'actif';
  }

  dot.className = 'dot ' + state;
  status.className = 'status-text ' + state;
  status.textContent = label;

  if (cpu) cpu.innerHTML = (isUp ? data.cpu.toFixed(1) : '0.0') + '<span class="unit">%</span>';
  if (memory) memory.innerHTML = (isUp ? data.memory.toFixed(0) : '0') + '<span class="unit">Mo</span>';
}

function updateSummary(rows, data) {
  const summaryRow = document.getElementById('summary-row');
  if (!summaryRow) return;

  let up = 0, down = 0, paused = 0;
  rows.forEach(row => {
    const serviceId = row.id.replace('row-', '');
    const entry = data[serviceId];
    if (!entry) return; // pas encore de données
    if (entry.enabled === false) { paused++; }
    else if (entry.history.data.up) { up++; }
    else { down++; }
  });

  summaryRow.innerHTML = `
    <div class="stat-tile">
      <div class="stat-label">Services surveillés</div>
      <div class="stat-value">${rows.length}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">Actifs</div>
      <div class="stat-value up">${up}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">En panne</div>
      <div class="stat-value down">${down}</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">En pause</div>
      <div class="stat-value paused">${paused}</div>
    </div>
  `;
}

async function refresh() {
  let start = Date.now();
  try {
    const res = await fetch('/api/services/status');
    if (!res.ok) throw new Error('bad response');
    const data = await res.json();

    const rows = Array.from(document.querySelectorAll('.row:not(.head)'));
    rows.forEach(row => {
      const serviceId = row.id.replace('row-', '');
      applyStatus(row, serviceId, data[serviceId]);
    });
    updateSummary(rows, data);

    document.getElementById('last-refresh').textContent =
      'mis à jour ' + new Date().toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  } catch (err) {
    document.getElementById('last-refresh').textContent = "échec de l'actualisation";
    console.error('Échec de l\'actualisation du statut des services :', err);
  }
  let end = Date.now();
  let elapsed = end - start;
  console.log("time elapsed: ", elapsed, "\nSleep time: ", Math.max(REFRESH_INTERVAL_MS - elapsed, 0));
  setTimeout(refresh, Math.max(REFRESH_INTERVAL_MS - elapsed, 0));
}

refresh();