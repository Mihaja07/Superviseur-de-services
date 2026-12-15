const board = document.getElementById('services-board');
const addForm = document.getElementById('add-form');
const addError = document.getElementById('add-error');

function clearEmptyState() {
  const empty = document.getElementById('empty-state');
  if (empty) empty.remove();
}

function showEmptyStateIfNeeded() {
  if (!board.querySelector('.svc-row')) {
    const div = document.createElement('div');
    div.className = 'empty';
    div.id = 'empty-state';
    div.textContent = "Aucun service pour l'instant. Ajoutez-en un ci-dessus pour commencer.";
    board.appendChild(div);
  }
}

function buildRow(service) {
  const row = document.createElement('div');
  row.className = 'row svc-row';
  row.id = 'svc-row-' + service.id;
  row.dataset.id = service.id;
  row.dataset.protocol = service.protocol;
  row.dataset.enabled = service.enabled ? 'true' : 'false';
  row.innerHTML = `
    <span class="dot ${service.enabled ? 'up' : 'paused'}" title="${service.enabled ? 'surveillance activée' : 'surveillance en pause'}"></span>
    <span class="field" data-field="name">${escapeHtml(service.name)}</span>
    <span class="field-protocol" data-field="protocol">${escapeHtml(service.protocol.toUpperCase())}</span>
    <span class="field" data-field="host">Hôte: ${escapeHtml(service.host)}</span>
    <span class="field" data-field="port">Port: ${service.port}</span>
    <span class="actions">
      <button type="button" class="btn btn-ghost btn-sm btn-toggle">${service.enabled ? 'Pause' : 'Reprendre'}</button>
      <button type="button" class="btn btn-ghost btn-sm btn-edit">Modifier</button>
      <button type="button" class="btn btn-ghost btn-sm btn-danger btn-delete">Supprimer</button>
    </span>
  `;
  return row;
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

/* ---------- add ---------- */

addForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  addError.textContent = '';

  const formData = new FormData(addForm);
  const payload = {
    name: formData.get('name').trim(),
    protocol: formData.get('protocol'),
    host: formData.get('host').trim(),
    port: formData.get('port'),
  };

  const submitBtn = addForm.querySelector('button[type="submit"]');
  submitBtn.disabled = true;

  try {
    const res = await fetch('/api/services', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();

    if (!res.ok) {
      addError.textContent = body.error || "Impossible d'ajouter le service.";
      return;
    }

    clearEmptyState();
    board.appendChild(buildRow(body));
    addForm.reset();
  } catch (err) {
    addError.textContent = 'Impossible de contacter le serveur.';
    console.error(err);
  } finally {
    submitBtn.disabled = false;
  }
});

/* ---------- edit / delete (event delegation) ---------- */

board.addEventListener('click', async (e) => {
  const row = e.target.closest('.svc-row');
  if (!row) return;

  if (e.target.classList.contains('btn-edit')) {
    enterEditMode(row);
  } else if (e.target.classList.contains('btn-save')) {
    await saveRow(row);
  } else if (e.target.classList.contains('btn-cancel')) {
    exitEditMode(row);
  } else if (e.target.classList.contains('btn-delete')) {
    await deleteRow(row);
  } else if (e.target.classList.contains('btn-toggle')) {
    await toggleRow(row, e.target);
  }
});

function enterEditMode(row) {
  let name = row.querySelector('[data-field="name"]').textContent;
  let host = row.querySelector('[data-field="host"]').textContent;
  let port = row.querySelector('[data-field="port"]').textContent;
  let protocol = row.dataset.protocol;

  row.dataset.originalName = name;
  row.dataset.originalHost = host;
  row.dataset.originalPort = port;

  port = port.slice(6, port.length);
  host = host.slice(6, host.length);

  row.querySelector('[data-field="name"]').outerHTML =
    `<input type="text" name="name" data-field="name" value="${escapeHtml(name)}" maxlength="80" required>`;
  row.querySelector('[data-field="host"]').outerHTML =
    `<input type="text" name="host" data-field="host" value="${escapeHtml(host)}" maxlength="200" required>`;
  row.querySelector('[data-field="port"]').outerHTML =
    `<input type="number" name="port" data-field="port" value="${port}" min="1" max="65535" required>`;
  // protocol can't be changed after a service is created
  row.querySelector('[data-field="protocol"]').classList.add("hidden");

  row.querySelector('.actions').innerHTML = `
    <button type="button" class="btn btn-primary btn-sm btn-save">Enregistrer</button>
    <button type="button" class="btn btn-ghost btn-sm btn-cancel">Annuler</button>
  `;
}

function exitEditMode(row, values) {
  const name = values ? values.name : row.dataset.originalName;
  const host = values ? "Hôte: " + values.host : row.dataset.originalHost;
  const port = values ? "Port: " + values.port : row.dataset.originalPort;
  const enabled = row.dataset.enabled === 'true';

  row.querySelector('[data-field="name"]').outerHTML = `<span class="field" data-field="name">${escapeHtml(name)}</span>`;
  row.querySelector('[data-field="host"]').outerHTML = `<span class="field" data-field="host">${escapeHtml(host)}</span>`;
  row.querySelector('[data-field="port"]').outerHTML = `<span class="field" data-field="port">${port}</span>`;
  row.querySelector('[data-field="protocol"]').classList.remove("hidden");

  row.querySelector('.actions').innerHTML = `
    <button type="button" class="btn btn-ghost btn-sm btn-toggle">${enabled ? 'Pause' : 'Reprendre'}</button>
    <button type="button" class="btn btn-ghost btn-sm btn-edit">Modifier</button>
    <button type="button" class="btn btn-ghost btn-sm btn-danger btn-delete">Supprimer</button>
  `;
}

async function saveRow(row) {
  const id = row.dataset.id;
  const name = row.querySelector('[data-field="name"]').value.trim();
  const host = row.querySelector('[data-field="host"]').value.trim();
  const port = row.querySelector('[data-field="port"]').value;

  const saveBtn = row.querySelector('.btn-save');
  saveBtn.disabled = true;

  try {
    const res = await fetch('/api/services/' + id, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, host, port }),
    });
    const body = await res.json();

    if (!res.ok) {
      alert(body.error || 'Impossible d\'enregistrer les modifications.');
      return;
    }

    exitEditMode(row, { name: body.name, host: body.host, port: body.port });
  } catch (err) {
    alert('Impossible de contacter le serveur.');
    console.error(err);
  } finally {
    saveBtn.disabled = false;
  }
}

async function toggleRow(row, btn) {
  const id = row.dataset.id;
  const currentlyEnabled = row.dataset.enabled === 'true';
  const endpoint = currentlyEnabled ? 'pause' : 'resume';

  btn.disabled = true;
  try {
    const res = await fetch(`/api/services/${id}/${endpoint}`, { method: 'POST' });
    const body = await res.json().catch(() => ({}));

    if (!res.ok) {
      alert(body.error || 'Impossible de mettre à jour le statut de surveillance.');
      return;
    }

    const nowEnabled = body.enabled;
    row.dataset.enabled = nowEnabled ? 'true' : 'false';
    btn.textContent = nowEnabled ? 'Pause' : 'Reprendre';

    const dot = row.querySelector('.dot');
    dot.className = 'dot ' + (nowEnabled ? 'up' : 'paused');
    dot.title = nowEnabled ? 'surveillance activée' : 'surveillance en pause';
  } catch (err) {
    alert('Impossible de contacter le serveur.');
    console.error(err);
  } finally {
    btn.disabled = false;
  }
}

async function deleteRow(row) {
  const name = row.dataset.originalName || row.querySelector('[data-field="name"]').textContent;
  if (!confirm(`Supprimer « ${name} » ? Cela supprimera aussi son historique de surveillance.`)) return;

  const id = row.dataset.id;
  try {
    const res = await fetch('/api/services/' + id, { method: 'DELETE' });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      alert(body.error || 'Impossible de supprimer le service.');
      return;
    }
    row.remove();
    showEmptyStateIfNeeded();
  } catch (err) {
    alert('Impossible de contacter le serveur.');
    console.error(err);
  }
}