// web/static/js/app.js
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);

  const form        = $('form-urls');
  const ta          = $('textarea-urls');
  const btnStart    = $('btn-start');
  const btnCancel   = $('btn-cancel');

  const panelEstado = $('panel-estado');
  const badgeEstado = $('badge-estado');
  const currentUrlEl= $('current-url');

  const progressBar   = $('progress-bar');
  const progressCount = $('progress-count');
  const progressTime  = $('progress-time');

  const tbody       = $('tbody-results');
  const emptyHint   = $('empty-hint');
  const resumeBadge = $('resume-badge');

  const switchTruncate     = $('switch-truncate');
  const switchGroup        = $('switch-group');
  const btnGroupNow        = $('btn-group-now');
  const switchGroupClient  = $('switch-group-client');
  const btnGroupClientNow  = $('btn-group-client-now');

  const GROUP_ORDER = ['green', 'yellow', 'default'];

  let es = null;
  let total = 0;
  let done  = 0;
  let startTs = 0;

  function setProgress(nDone, nTotal) {
    const pct = nTotal > 0 ? Math.round((nDone * 100) / nTotal) : 0;
    progressBar.style.width = pct + '%';
    progressBar.textContent = pct + '%';
    progressBar.setAttribute('aria-valuenow', String(pct));
    progressCount.textContent = `${nDone} / ${nTotal}`;
  }

  function setState(text, cls) {
    badgeEstado.className = 'badge ' + (cls || 'text-bg-secondary');
    badgeEstado.textContent = text;
  }

  function applyTruncateToAll() {
    const longs = tbody.querySelectorAll('td[data-long="1"]');
    const on = !switchTruncate || switchTruncate.checked;
    longs.forEach(td => td.classList.toggle('truncate', on));
  }

  function mkCell(text, { mono=false, truncate=false, extra='' } = {}) {
    const td = document.createElement('td');
    td.className = (mono ? 'mono ' : '') + (extra || '');
    td.textContent = (text ?? '');
    if (truncate) {
      td.dataset.long = '1';
      if (!switchTruncate || switchTruncate.checked) td.classList.add('truncate');
      td.title = String(text ?? '');
      td.style.cursor = 'pointer';
      td.addEventListener('click', () => td.classList.toggle('truncate'));
    }
    return td;
  }

  function groupRowsByColor(order = ['green','yellow','default']) {
    const rows = Array.from(tbody.querySelectorAll('tr'));
    rows.sort((a, b) => {
      const ca = a.dataset.color || 'default';
      const cb = b.dataset.color || 'default';
      return order.indexOf(ca) - order.indexOf(cb);
    });
    const frag = document.createDocumentFragment();
    rows.forEach((row, i) => {
      const firstCell = row.querySelector('td');
      if (firstCell) firstCell.textContent = String(i + 1);
      frag.appendChild(row);
    });
    tbody.appendChild(frag);
  }

  function groupRowsByClient() {
    const rows = Array.from(tbody.querySelectorAll('tr'));
    rows.sort((a, b) => {
      const ca = (a.dataset.client || '').localeCompare(b.dataset.client || '');
      if (ca !== 0) return ca;
      const oa = Number(a.dataset.order || 0);
      const ob = Number(b.dataset.order || 0);
      return oa - ob;
    });
    const frag = document.createDocumentFragment();
    rows.forEach((row, i) => {
      const firstCell = row.querySelector('td');
      if (firstCell) firstCell.textContent = String(i + 1);
      frag.appendChild(row);
    });
    tbody.appendChild(frag);
  }

  function restoreOriginalOrder() {
    const rows = Array.from(tbody.querySelectorAll('tr'));
    rows.sort((a, b) => (Number(a.dataset.order||0) - Number(b.dataset.order||0)));
    const frag = document.createDocumentFragment();
    rows.forEach((row, i) => {
      const firstCell = row.querySelector('td');
      if (firstCell) firstCell.textContent = String(i + 1);
      frag.appendChild(row);
    });
    tbody.appendChild(frag);
  }

  // Parse: cliente_id, url, tipo[, ip]
  function parseInput(raw) {
    const rows = [];
    const lines = (raw || '').split(/\r?\n/);
    for (const line of lines) {
      const s = line.trim();
      if (!s) continue;
      const parts = s.split(/[,\t;|]+/).map(v => v.trim()).filter(Boolean);
      if (parts.length !== 3 && parts.length !== 4) continue;
      const [client_id, url, attack_type, ipOpt] = parts;
      rows.push({ client_id, url, attack_type, ip: ipOpt || '' });
    }
    return rows;
  }

  function addRow(idx, r) {
    const tr = document.createElement('tr');

    const httpText = r.inactive
      ? 'Inactivo'
      : (r.http_redirected ? (r.norm_http ? 'No' : 'Sí') : (r.http_checked ? 'No' : 'Error'));
    const brText = r.inactive
      ? 'Inactivo'
      : (r.browser_redirected ? (r.norm_browser ? 'No' : 'Sí') : (r.browser_checked ? 'No' : 'Error'));

    if (r.effective_redirected === true) {
      tr.classList.add('table-success');  tr.dataset.color = 'green';
    } else if (r.inactive || r.kind === 'Sitio inicial inactivo') {
      tr.classList.add('table-warning');  tr.dataset.color = 'yellow';
    } else {
      tr.dataset.color = 'default';
    }
    tr.dataset.order   = String(idx);
    tr.dataset.client  = (r.client_name || r.client_id || '').toLowerCase();
    tr.dataset.region  = (r.client_region || 'unknown').toLowerCase();

    const httpClasses = (httpText === 'Sí') ? 'text-success fw-semibold' : '';
    const brClasses   = (brText   === 'Sí') ? 'text-success fw-semibold' : '';

    // #
    tr.appendChild(mkCell(String(idx)));
    // Cliente
    tr.appendChild(mkCell(r.client_name || r.client_id || ''));
    // IP
    tr.appendChild(mkCell(r.ip || '', { mono:true }));
    // IP activa
    let ipActiveTxt = '—';
    if (r.ip !== undefined && r.ip !== null && String(r.ip).trim() !== '') {
      ipActiveTxt = (r.ip_active === true) ? 'Sí' : (r.ip_active === false) ? 'No' : '—';
    }
    tr.appendChild(mkCell(ipActiveTxt));
    // URL original
    tr.appendChild(mkCell(r.url,                 { mono:true,  truncate:true }));
    // HTTP 3xx
    tr.appendChild(mkCell(httpText,              {               extra:httpClasses }));
    // Destino HTTP
    tr.appendChild(mkCell(r.http_final || '',    { mono:true,  truncate:true }));
    // Navegador redir.
    tr.appendChild(mkCell(brText,                {               extra:brClasses }));
    // Destino navegador
    tr.appendChild(mkCell(r.browser_final || '', { mono:true,  truncate:true }));
    // Destino en listado
    const inListText = (r.dest_in_list ? `Sí${r.dest_match_count ? ` (${r.dest_match_count})` : ''}` : 'No');
    const tdInList = mkCell(inListText);
    if (r.safe_dest) {
      tdInList.classList.add('bg-info-subtle', 'text-info-emphasis');
      tdInList.title = (tdInList.title ? tdInList.title + ' | ' : '') + `Destino seguro: ${r.safe_domain || ''}`;
    }
    tr.appendChild(tdInList);
    // Tipo
    tr.appendChild(mkCell(r.kind || ''));
    // Notas
    tr.appendChild(mkCell(r.note || '',          { truncate:true }));

    tbody.appendChild(tr);
    applyTruncateToAll();
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    form.classList.add('was-validated');

    const allRows = parseInput(ta.value);
    if (!allRows.length) return;

    tbody.innerHTML = '';
    emptyHint.classList.add('d-none');
    resumeBadge.textContent = 'Procesando…';
    panelEstado.classList.remove('d-none');
    setState('Preparando…', 'text-bg-info');
    currentUrlEl.textContent = '';
    done = 0; startTs = Date.now();
    setProgress(0, 0);
    progressTime.textContent = '';

    btnStart.disabled = true;
    btnCancel.disabled = false;

    let jobId = null;
    try {
      const res = await fetch('/start', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ rows: allRows })
      });
      if (!res.ok) throw new Error('No se pudo iniciar el análisis');
      const data = await res.json();
      jobId = data.job_id;
    } catch (err) {
      setState('Error al iniciar', 'text-bg-danger');
      btnStart.disabled = false;
      btnCancel.disabled = true;
      console.error(err);
      return;
    }

    if (es) { try { es.close(); } catch(_){} }
    es = new EventSource(`/events/${jobId}`);
    setState('Procesando…', 'text-bg-primary');

    es.addEventListener('progress', (evt) => {
      try {
        const payload = JSON.parse(evt.data);
        const r = payload.result;
        done = payload.done;
        total = payload.total;

        currentUrlEl.textContent = payload.current_url || '';
        addRow(done, r);
        setProgress(done, total);
        const secs = (Date.now() - startTs) / 1000;
        progressTime.textContent = secs.toFixed(1) + ' s';
      } catch (err) {
        console.error('Error parseando progress:', err);
      }
    });

    es.addEventListener('done', () => {
      if (switchGroup && switchGroup.checked) {
        groupRowsByColor();
      } else if (switchGroupClient && switchGroupClient.checked) {
        groupRowsByClient();
      }
      setState('Completado', 'text-bg-success');
      resumeBadge.textContent = `${total} URL(s)`;
      btnStart.disabled = false;
      btnCancel.disabled = true;
      try { es.close(); } catch(_) {}
    });

    es.onerror = () => {
      setState('Error de conexión', 'text-bg-danger');
      btnStart.disabled = false;
      btnCancel.disabled = true;
      try { es.close(); } catch(_) {}
    };
  });

  btnCancel.addEventListener('click', () => {
    if (es) { try { es.close(); } catch(_) {} }
    setState('Cancelado (vista)', 'text-bg-warning');
    btnStart.disabled = false;
    btnCancel.disabled = true;
  });

  if (switchTruncate) switchTruncate.addEventListener('change', applyTruncateToAll);

  if (switchGroup) {
    switchGroup.addEventListener('change', () => {
      const hasRows = tbody.querySelector('tr') !== null;
      if (!hasRows) return;
      if (switchGroup.checked) groupRowsByColor();
      else if (switchGroupClient && switchGroupClient.checked) groupRowsByClient();
      else restoreOriginalOrder();
    });
  }

  if (btnGroupNow) {
    btnGroupNow.addEventListener('click', () => {
      const hasRows = tbody.querySelector('tr') !== null;
      if (!hasRows) return;
      groupRowsByColor();
    });
  }

  if (switchGroupClient) {
    switchGroupClient.addEventListener('change', () => {
      const hasRows = tbody.querySelector('tr') !== null;
      if (!hasRows) return;
      if (switchGroupClient.checked) groupRowsByClient();
      else if (switchGroup && switchGroup.checked) groupRowsByColor();
      else restoreOriginalOrder();
    });
  }

  if (btnGroupClientNow) {
    btnGroupClientNow.addEventListener('click', () => {
      const hasRows = tbody.querySelector('tr') !== null;
      if (!hasRows) return;
      groupRowsByClient();
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    resumeBadge.textContent = '—';
  });
})();
