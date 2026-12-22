(() => {
  'use strict';

  const byId = (name) => document.getElementById(`preserve-${name}`);
  const loginWrap = byId('login-wrap');
  const login = byId('login');
  const workspace = byId('workspace');
  const uploadDlg = byId('upload-dlg');
  const upload = byId('upload');
  const process = byId('process');
  const claimForm = byId('claim-form');
  const pageSize = 50;
  const statusLabels = {
    queued: 'Queued',
    processing: 'Processing',
    needs_review: 'Ready for review',
    failed: 'Extraction failed',
  };

  let token = '';
  let userEmail = '';
  let documents = [];
  let selected = null;
  let offset = 0;
  let busy = false;
  let claimRecords = [];
  let sites = [];
  let editing = null;
  let sourceNumber = null;
  let previewUrl = null;
  let libFilter = 'all';
  let libQuery = '';
  let claimFilter = 'all';
  let contribStatus = 'pending';
  let subStatus = 'pending';
  let modMode = 'entries';
  let modQuery = '';
  let entriesList = [];
  const draftForm = byId('draft-form');
  const modelUpload = byId('model-upload');
  const realForm = byId('real-form');
  const siteFeatures = {
    'Jama Masjid, Ahmedabad': [['courtyard', 'Courtyard'], ['entrance', 'Hall entrance'], ['prayer-hall', 'Prayer hall']],
    'Bhadra Fort': [['citadel-gate', 'Citadel gate']],
    'Sidi Saiyyed Mosque': [['lattice-window', 'Lattice window']],
  };

  async function request(path, options = {}) {
    const headers = new Headers(options.headers);
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(`/api/v1${path}`, { ...options, headers, cache: 'no-store' });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const error = new Error(body.error?.message || `Request failed (${response.status}).`);
      error.status = response.status;
      throw error;
    }
    return response;
  }

  async function json(path, options) {
    return (await request(path, options)).json();
  }

  let successTimer = null;
  function flashSuccess(msg) {
    const box = byId('success');
    if (!box || !msg) return;
    box.textContent = msg;
    box.hidden = false;
    clearTimeout(successTimer);
    successTimer = setTimeout(() => { box.hidden = true; }, 4500);
  }

  function switchWorkspaceTab(key) {
    document.querySelectorAll('[data-ws-tab]').forEach((btn) => {
      btn.setAttribute('aria-selected', String(btn.dataset.wsTab === key));
    });
    document.querySelectorAll('[data-ws-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.wsPanel !== key;
    });
  }
  document.querySelectorAll('[data-ws-tab]').forEach((btn) => {
    btn.addEventListener('click', () => switchWorkspaceTab(btn.dataset.wsTab));
  });

  function switchSourceTab(key) {
    document.querySelectorAll('[data-src-tab]').forEach((btn) => {
      btn.setAttribute('aria-selected', String(btn.dataset.srcTab === key));
    });
    document.querySelectorAll('[data-src-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.srcPanel !== key;
    });
  }
  document.querySelectorAll('[data-src-tab]').forEach((btn) => {
    btn.addEventListener('click', () => switchSourceTab(btn.dataset.srcTab));
  });

  function signOut() {
    clearPreview();
    byId('job-list').replaceChildren();
    byId('batch').replaceChildren();
    byId('success').hidden = true;
    if (uploadDlg?.open) uploadDlg.close();
    token = '';
    userEmail = '';
    byId('user-badge').hidden = true;
    documents = [];
    selected = null;
    sites = [];
    claimRecords = [];
    resetClaimForm();
    offset = 0;
    renderLibrary();
    renderDetail();
    login.reset();
    upload.reset();
    workspace.hidden = true;
    loginWrap.hidden = false;
  }

  async function run(message, action, successMessage = '') {
    if (busy) return;
    busy = true;
    const formButtons = [...document.querySelectorAll('.preserve button, .preserve select')];
    formButtons.forEach((control) => { control.disabled = true; });
    byId('error').hidden = true;
    const statusEl = byId('status');
    statusEl.textContent = message;
    statusEl.classList.add('busy');
    try {
      await action();
      if (successMessage) flashSuccess(successMessage);
    } catch (error) {
      if (error.status === 401 || error.status === 403) signOut();
      byId('error').textContent = error.message;
      byId('error').hidden = false;
    } finally {
      formButtons.forEach((control) => { control.disabled = false; });
      statusEl.classList.remove('busy');
      statusEl.textContent = '';
      busy = false;
    }
  }

  function statusTagClass(status) {
    if (status === 'needs_review' || status === 'approved') return 'tag ok';
    if (status === 'failed' || status === 'rejected') return 'tag check';
    return 'tag';
  }

  function renderLibrary() {
    const listEl = byId('lib-list');
    if (!listEl) return;
    const q = libQuery.trim().toLowerCase();
    const filtered = documents.filter((doc) => {
      if (libFilter !== 'all' && doc.status !== libFilter) return false;
      if (!q) return true;
      return `${doc.filename} ${doc.source || ''} ${doc.rights || ''}`.toLowerCase().includes(q);
    });
    if (byId('lib-count')) {
      byId('lib-count').textContent = `${filtered.length} of ${documents.length}`;
    }
    listEl.replaceChildren();
    if (!filtered.length) {
      const empty = document.createElement('li');
      empty.className = 'muted';
      empty.textContent = documents.length ? 'No sources match this filter.' : 'No sources saved yet. Click "+ Upload source" above.';
      listEl.append(empty);
      return;
    }
    for (const doc of filtered) {
      const li = document.createElement('li');
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `lib-item${selected && selected.document.id === doc.id ? ' on' : ''}`;
      const top = document.createElement('div');
      top.className = 'lib-item-top';
      const name = document.createElement('span');
      name.className = 'lib-item-name';
      name.textContent = doc.filename;
      const badge = document.createElement('span');
      badge.className = statusTagClass(doc.status);
      badge.textContent = statusLabels[doc.status] || doc.status;
      top.append(name, badge);
      const meta = document.createElement('span');
      meta.className = 'lib-item-meta';
      meta.textContent = [doc.source || 'No source note', `${Math.max(1, Math.round(doc.size_bytes / 1024))} KB`].join(' · ');
      btn.append(top, meta);
      btn.addEventListener('click', () => {
        if (selected && selected.document.id === doc.id) return;
        run('Opening source…', async () => show(await json(`/archive/${doc.id}`)));
      });
      li.append(btn);
      listEl.append(li);
    }
  }

  async function loadLibrary(reset = true) {
    const nextOffset = reset ? 0 : offset;
    const page = await json(`/archive?limit=${pageSize}&offset=${nextOffset}`);
    documents = reset ? page : documents.concat(page.filter(
      (doc) => !documents.some((existing) => existing.id === doc.id),
    ));
    offset = nextOffset + page.length;
    byId('more').hidden = page.length < pageSize;
    renderLibrary();
  }

  function updateReread() {
    const doc = selected?.document;
    const eligible = doc && ['needs_review', 'failed'].includes(doc.status)
      && (doc.media_type === 'application/pdf' || doc.media_type.startsWith('image/'))
      && !String(doc.ocr_engine || '').startsWith('gemini') && claimRecords.length === 0;
    byId('reread-box').hidden = !eligible;
  }

  function renderDetail() {
    byId('reread-box').hidden = true;
    byId('detail').hidden = !selected;
    if (byId('empty-detail')) byId('empty-detail').hidden = !!selected;
    byId('units').replaceChildren();
    byId('claims').hidden = !selected?.units.some((unit) => unit.text);
    byId('drafts').hidden = !selected?.units.some((unit) => unit.text);
    if (!selected) {
      byId('filename').textContent = '';
      byId('metadata').textContent = '';
      byId('file-status').textContent = '';
      byId('file-status').className = 'tag';
      return;
    }
    const doc = selected.document;
    byId('filename').textContent = doc.filename;
    const engines = { tesseract: 'Standard reading', gemini: 'AI reading', 'gemini+tesseract': 'AI + standard reading' };
    byId('metadata').textContent = [doc.source, doc.rights, `${Math.max(1, Math.round(doc.size_bytes / 1024))} KB`, engines[doc.ocr_engine] || doc.ocr_engine]
      .filter(Boolean).join(' · ');
    const active = doc.status === 'processing' && doc.retry_after * 1000 > Date.now();
    const message = active ? 'Refresh to check progress.' : doc.error;
    const fileStatus = byId('file-status');
    fileStatus.className = statusTagClass(doc.status);
    fileStatus.textContent = [statusLabels[doc.status] || doc.status, message].filter(Boolean).join(' · ');
    process.hidden = doc.status === 'needs_review' || active;
    process.textContent = doc.status === 'queued' ? 'Extract text' : 'Retry extraction';

    for (const unit of selected.units) {
      const block = document.createElement('details');
      block.className = 'unit-card';
      block.id = `preserve-unit-${unit.number}`;
      const heading = document.createElement('summary');
      const text = document.createElement('pre');
      heading.textContent = sourceLabel(unit);
      text.textContent = unit.text || 'No selectable text on this page.';
      block.open = unit.number === 1;
      block.append(heading);
      if (unit.text && ['image/png', 'image/jpeg', 'application/pdf'].includes(doc.media_type)) block.append(readerToggle(doc, unit));
      if (unit.confidence?.length) {
        const average = Math.round(unit.confidence.reduce((total, line) => total + line.conf, 0) / unit.confidence.length);
        heading.textContent = `${sourceLabel(unit)} · ${average}% reading confidence`;
        const hint = document.createElement('p');
        hint.className = 'muted';
        hint.hidden = average >= 70;
        hint.textContent = 'Low confidence. Check the text carefully, correct it below, or use "Re-read with AI".';
        const lines = document.createElement('div');
        for (const line of unit.confidence) {
          const row = document.createElement('p');
          row.className = 'ocr-line';
          row.style.borderLeft = `5px solid ${line.conf >= 90 ? '#2f7d6d' : line.conf >= 70 ? '#c9962b' : '#b5452f'}`;
          row.textContent = line.text;
          const badge = document.createElement('small');
          badge.textContent = `${line.conf}%`;
          row.append(badge);
          lines.append(row);
        }
        const plain = document.createElement('details');
        const plainTitle = document.createElement('summary');
        plainTitle.textContent = 'Plain extracted text';
        plain.append(plainTitle, text);
        block.append(hint, lines, plain);
      } else block.append(text);

      const actionBar = document.createElement('div');
      actionBar.className = 'unit-actions';
      const scriptBtn = unit.text && window.VirasatScript ? window.VirasatScript.button(text) : null;
      if (scriptBtn) actionBar.append(scriptBtn);

      if (unit.original_text != null) {
        const note = document.createElement('p'), original = document.createElement('details');
        note.className = 'muted';
        note.textContent = 'Corrected by a researcher. The first extraction is kept.';
        const originalTitle = document.createElement('summary'), originalText = document.createElement('pre');
        originalTitle.textContent = 'Original extracted text';
        originalText.textContent = unit.original_text;
        original.append(originalTitle, originalText);
        block.append(note, original);
      }

      let editor = null;
      if (doc.status === 'needs_review' && unit.text) {
        const fix = document.createElement('button');
        fix.type = 'button'; fix.className = 'btn outline small'; fix.textContent = 'Correct text';
        editor = document.createElement('form');
        editor.hidden = true; editor.className = 'stack';
        const area = document.createElement('textarea');
        area.value = unit.text; area.rows = Math.min(14, unit.text.split('\n').length + 2); area.maxLength = 200000;
        area.setAttribute('aria-label', `Corrected text for ${sourceLabel(unit)}`);
        const why = document.createElement('input');
        why.placeholder = 'What did you fix? (optional)'; why.maxLength = 500;
        const editBtns = document.createElement('div');
        editBtns.className = 'preserve-toolbar';
        const save = document.createElement('button'), cancel = document.createElement('button');
        save.type = 'submit'; save.className = 'btn primary small'; save.textContent = 'Save correction';
        cancel.type = 'button'; cancel.className = 'btn outline small'; cancel.textContent = 'Cancel';
        editBtns.append(save, cancel);
        cancel.addEventListener('click', () => { editor.hidden = true; area.value = unit.text; });
        fix.addEventListener('click', () => { editor.hidden = false; area.focus(); });
        editor.addEventListener('submit', (event) => {
          event.preventDefault();
          run('Saving the correction…', async () => {
            await json(`/archive/${doc.id}/units/${unit.number}`, {
              method: 'PATCH', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ text: area.value, note: why.value || null }),
            });
            await show(await json(`/archive/${doc.id}`));
          }, 'Correction saved (original extraction preserved).');
        });
        editor.append(area, why, editBtns);
        actionBar.append(fix);
      }

      if (doc.media_type === 'application/pdf' || doc.media_type.startsWith('image/')) {
        const preview = document.createElement('button'); preview.type = 'button'; preview.className = 'btn outline small';
        preview.textContent = `Preview ${sourceLabel(unit).toLowerCase()}`;
        preview.addEventListener('click', () => run('Loading private page preview…', () => previewUnit(unit.number)));
        actionBar.append(preview);
      }

      let translated = null;
      if (unit.text) {
        const translate = document.createElement('button');
        translate.type = 'button'; translate.className = 'btn outline small'; translate.textContent = 'Translate to English';
        translated = document.createElement('p'); translated.className = 'translation'; translated.hidden = true;
        const translateWith = (query) => () => run('Translating…', async () => {
          const result = await json(`/archive/${doc.id}/units/${unit.number}/translation${query}`);
          translated.textContent = result.translation
            ? `English (${result.provider}; check against original): ${result.translation}${result.note ? ` (${result.note})` : ''}`
            : result.note;
          translated.hidden = false;
        });
        translate.addEventListener('click', translateWith(''));
        const better = document.createElement('button');
        better.type = 'button'; better.className = 'btn outline small';
        better.textContent = 'Translate with AI';
        better.title = 'Sends this unit text to Google Gemini; better on place names and heritage terms.';
        better.addEventListener('click', translateWith('?engine=gemini&consent=true'));
        const draft = document.createElement('button');
        draft.type = 'button';
        draft.className = 'btn terracotta small';
        draft.textContent = '+ Draft claim';
        draft.addEventListener('click', () => {
          switchSourceTab('claims');
          openClaimForm(unit);
          claimForm.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
        });
        actionBar.append(translate, better, draft);
      }

      if (actionBar.childNodes.length) block.append(actionBar);
      if (editor) block.append(editor);
      if (translated) block.append(translated);
      byId('units').append(block);
    }
  }

  function sourceLabel(unit) {
    const labels = { page: 'Page', image: 'Image', slide: 'Slide', section: 'Document section' };
    return `${labels[unit.kind]} ${unit.number}`;
  }

  function updateExcerptCheck() {
    const hint = byId('excerpt-match');
    if (!hint) return;
    const preview = byId('claim-preview').textContent || '';
    const excerpt = claimForm.elements.excerpt.value.trim();
    if (!excerpt) {
      hint.textContent = '';
      hint.className = 'hint';
      return;
    }
    const norm = (s) => s.replace(/\s+/g, ' ').trim();
    if (norm(preview).includes(norm(excerpt))) {
      hint.textContent = 'Exact match found in the extracted source text.';
      hint.className = 'hint ok';
    } else {
      hint.textContent = 'Excerpt differs from the extracted text above — check the quote so the proof highlight matches.';
      hint.className = 'hint warn';
    }
  }

  function resetClaimForm() {
    editing = null;
    sourceNumber = null;
    claimForm.reset();
    claimForm.hidden = true;
    byId('history').replaceChildren();
    if (byId('excerpt-match')) byId('excerpt-match').textContent = '';
  }

  function openClaimForm(unit, claim = null) {
    resetClaimForm();
    editing = claim;
    sourceNumber = unit.number;
    const excerpt = unit.text.trim().match(/^[\s\S]{1,450}?[.!?।](?=\s|$)/u)?.[0] || unit.text.trim().slice(0, 450);
    claimForm.elements.site_id.replaceChildren(new Option('Choose a site', ''));
    for (const site of sites) claimForm.elements.site_id.add(new Option(site.name, site.id));
    claimForm.elements.site_id.value = claim?.site_id || '';
    setFeatures(claim?.feature);
    claimForm.elements.statement.value = claim?.statement || excerpt;
    claimForm.elements.excerpt.value = claim?.excerpt || excerpt;
    claimForm.elements.status.value = claim?.status || 'draft';
    claimForm.elements.public_original.checked = !!claim?.public_original;
    claimForm.elements.classification.value = claim?.classification || 'uncertain';
    claimForm.elements.field_kind.value = claim?.field_kind || 'evidence';
    byId('claim-unit').textContent = `${sourceLabel(unit)} · ${selected.document.filename}`;
    byId('claim-preview').textContent = unit.text;
    byId('decision').hidden = !claim;
    claimForm.hidden = false;
    updateExcerptCheck();
    claimForm.elements.statement.focus();
  }

  claimForm.elements.excerpt.addEventListener('input', updateExcerptCheck);
  byId('claim-cancel')?.addEventListener('click', resetClaimForm);
  byId('use-selection')?.addEventListener('click', () => {
    const sel = window.getSelection()?.toString().trim();
    const previewEl = byId('claim-preview');
    if (!sel) {
      flashSuccess('Highlight a passage in the extracted source text above first.');
      return;
    }
    const anchor = window.getSelection()?.anchorNode;
    if (anchor && previewEl && !previewEl.contains(anchor)) {
      flashSuccess('Select text from inside the extracted source text box.');
      return;
    }
    claimForm.elements.excerpt.value = sel.slice(0, 1200);
    if (!claimForm.elements.statement.value.trim()) claimForm.elements.statement.value = sel.slice(0, 1200);
    updateExcerptCheck();
  });

  function setFeatures(selectedFeature = '') {
    const site = sites.find((item) => item.id === claimForm.elements.site_id.value);
    const select = claimForm.elements.feature;
    select.replaceChildren(new Option('General site claim', ''));
    for (const [value, label] of siteFeatures[site?.name] || []) select.add(new Option(label, value));
    select.value = selectedFeature || '';
  }

  claimForm.elements.site_id.addEventListener('change', () => setFeatures());

  function renderClaimsList() {
    const listEl = byId('claim-list');
    listEl.replaceChildren();
    const badge = byId('claims-badge');
    if (badge) {
      badge.hidden = !claimRecords.length;
      badge.textContent = String(claimRecords.length);
    }
    const items = claimRecords.filter((c) => claimFilter === 'all' || c.status === claimFilter);
    if (!items.length) {
      const empty = document.createElement('li');
      empty.className = 'muted';
      empty.textContent = claimRecords.length
        ? 'No claims match this status filter.'
        : 'No claims drafted for this source yet. Switch to "Read & Translate" and click "+ Draft claim" on any unit.';
      listEl.append(empty);
      return;
    }
    const siteById = new Map(sites.map((s) => [s.id, s.name]));
    for (const claim of items) {
      const li = document.createElement('li');
      li.className = 'claim-item';

      const body = document.createElement('div');
      body.className = 'claim-item-body';
      const badges = document.createElement('div');
      badges.className = 'claim-item-badges';
      const statusBadge = document.createElement('span');
      statusBadge.className = statusTagClass(claim.status);
      statusBadge.textContent = claim.status;
      const siteBadge = document.createElement('span');
      siteBadge.className = 'kind-chip';
      siteBadge.textContent = siteById.get(claim.site_id) || 'Site';
      const kindBadge = document.createElement('span');
      kindBadge.className = 'muted';
      kindBadge.textContent = `Unit ${claim.unit_number} · ${claim.field_kind}`;
      badges.append(statusBadge, siteBadge, kindBadge);

      const text = document.createElement('p');
      text.textContent = claim.statement;
      body.append(badges, text);

      const actions = document.createElement('div');
      actions.className = 'claim-item-actions';
      const reviewBtn = document.createElement('button');
      reviewBtn.type = 'button';
      reviewBtn.className = 'btn outline small';
      reviewBtn.textContent = 'Review / Edit';
      reviewBtn.addEventListener('click', () => run('Opening review…', async () => {
        const unit = selected.units.find((item) => item.number === claim.unit_number);
        const history = await json(`/archive/claims/${claim.id}/history`);
        openClaimForm(unit, claim);
        for (const item of history) {
          const line = document.createElement('li');
          line.textContent = [`Revision ${item.revision} · ${item.status}`, new Date(item.created_at).toLocaleString(), item.note].filter(Boolean).join(' · ');
          byId('history').append(line);
        }
        claimForm.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }));
      actions.append(reviewBtn);

      if (claim.status === 'approved') {
        const proofLink = document.createElement('a');
        proofLink.className = 'btn outline small';
        proofLink.href = `/claim.html?id=${encodeURIComponent(claim.id)}`;
        proofLink.textContent = 'View public proof →';
        actions.append(proofLink);
      }

      li.append(body, actions);
      listEl.append(li);
    }
  }

  async function refreshClaims() {
    claimRecords = selected?.units.length ? await json(`/archive/${selected.document.id}/claims`) : [];
    renderClaimsList();
    updateReread();
  }

  document.querySelectorAll('[data-claim-filter]').forEach((btn) => {
    btn.addEventListener('click', () => {
      claimFilter = btn.dataset.claimFilter;
      document.querySelectorAll('[data-claim-filter]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
      renderClaimsList();
    });
  });

  document.querySelectorAll('[data-lib-status]').forEach((btn) => {
    btn.addEventListener('click', () => {
      libFilter = btn.dataset.libStatus;
      document.querySelectorAll('[data-lib-status]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
      renderLibrary();
    });
  });
  byId('lib-search')?.addEventListener('input', (e) => {
    libQuery = e.target.value;
    renderLibrary();
  });

  /* Dates found in the selected source, each linked to its page. */
  async function loadDates(doc, units) {
    const section = byId('dates'), list = byId('date-list');
    list.replaceChildren();
    section.hidden = true;
    if (!units.some((unit) => unit.text)) return;
    let result;
    try { result = await json(`/archive/${doc.id}/timeline`); } catch { return; }
    if (!selected || selected.document.id !== doc.id || !result.events.length) return;
    for (const e of result.events) {
      const item = document.createElement('li');
      const when = document.createElement('span'); when.className = 'date-when';
      when.textContent = (e.approximate && !/^about /.test(e.common_era) ? 'about ' : '') + e.common_era;
      item.append(when);
      if (e.calendar !== 'CE' && e.calendar !== 'BCE' || /[^\x00-\x7F]/.test(e.written)) {
        const cal = document.createElement('span'); cal.className = 'date-cal';
        cal.textContent = `${e.calendar === 'CE' || e.calendar === 'BCE' ? 'as written' : e.calendar}: ${e.written}`;
        item.append(cal);
      }
      const quote = document.createElement('p'); quote.className = 'date-quote';
      const at = e.quote.indexOf(e.written);
      if (at >= 0) {
        const mark = document.createElement('mark'); mark.textContent = e.written;
        quote.append(e.quote.slice(0, at), mark, e.quote.slice(at + e.written.length));
      } else quote.textContent = e.quote;
      const go = document.createElement('button');
      go.type = 'button'; go.className = 'link date-src';
      go.textContent = `${e.unit_kind === 'slide' ? 'Slide' : 'Page'} ${e.unit_number}`;
      go.addEventListener('click', () => {
        switchSourceTab('read');
        const block = document.getElementById(`preserve-unit-${e.unit_number}`);
        if (!block) return;
        block.open = true;
        block.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
      });
      item.append(quote, go);
      list.append(item);
    }
    section.hidden = false;
  }

  async function show(detail) {
    if (detail && detail.document) loadDates(detail.document, detail.units || []).catch(() => {});
    clearPreview();
    selected = detail;
    resetClaimForm();
    const doc = detail.document;
    const index = documents.findIndex((item) => item.id === doc.id);
    if (index === -1) documents.unshift(doc);
    else documents[index] = doc;
    renderLibrary();
    renderDetail();
    await refreshClaims();
    await refreshJobs();
    await refreshOverview();
  }

  async function extract(doc) {
    byId('status').textContent = 'Extracting text from the saved original…';
    byId('file-status').textContent = 'Processing…';
    await show(await json(`/archive/${doc.id}/process`, { method: 'POST' }));
  }

  /* Email + password researcher login only */
  login.addEventListener('submit', (event) => {
    event.preventDefault();
    const credentials = Object.fromEntries(new FormData(login));
    run('Signing in…', async () => {
      const result = await json('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(credentials),
      });
      await enterWorkspace(result, credentials.email);
    });
  });

  async function enterWorkspace(result, email = '') {
    switchWorkspaceTab('sources');
    switchSourceTab('read');
    token = result.access_token;
    userEmail = email;
    const badge = byId('user-badge');
    if (badge && userEmail) {
      badge.textContent = userEmail;
      badge.hidden = false;
    }
    await loadLibrary();
    sites = (await json('/sites')).items;
    const pilot = await fetch('/assets/landmarks.json').then(response => response.ok ? response.json() : null).catch(() => null);
    if (pilot) for (const site of pilot.landmarks) siteFeatures[site.name] = site.features.map(feature => [feature.key, feature.label]);
    modelUpload.elements.site_id.replaceChildren(new Option('Choose a site', ''));
    for (const site of sites) modelUpload.elements.site_id.add(new Option(site.name, site.id));
    realForm.elements.site_id.replaceChildren(new Option('Choose a site', ''));
    for (const site of sites) realForm.elements.site_id.add(new Option(site.name, site.id));
    await refreshOverview();
    await loadContributions().catch(() => {});
    await loadSubmissions().catch(() => {});
    await loadEntriesMod().catch(() => {});
    login.reset();
    loginWrap.hidden = true;
    workspace.hidden = false;
    if (documents.length && !selected) {
      try { await show(await json(`/archive/${documents[0].id}`)); } catch (_) { renderDetail(); }
    } else {
      renderDetail();
    }
  }

  /* Focused Upload Source modal */
  byId('open-upload')?.addEventListener('click', () => {
    byId('batch').replaceChildren();
    byId('chosen').textContent = '';
    uploadDlg?.showModal();
  });
  byId('upload-close')?.addEventListener('click', () => uploadDlg?.close());
  byId('upload-cancel')?.addEventListener('click', () => uploadDlg?.close());

  const fileInput = upload.elements.file;
  const drop = byId('drop');
  function showChosen() {
    const n = fileInput.files.length;
    byId('chosen').textContent = n ? `${n} file${n === 1 ? '' : 's'} chosen: ${[...fileInput.files].map((f) => f.name).slice(0, 3).join(', ')}${n > 3 ? '…' : ''}` : '';
  }
  byId('choose').addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', showChosen);
  drop.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); } });
  ['dragenter', 'dragover'].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', (e) => { if (e.dataTransfer.files.length) { fileInput.files = e.dataTransfer.files; showChosen(); } });

  upload.addEventListener('submit', (event) => {
    event.preventDefault();
    const files = [...upload.elements.file.files];
    if (!files.length) { byId('error').textContent = 'Choose at least one file first.'; byId('error').hidden = false; return; }
    const shared = new FormData(upload); shared.delete('file');
    if (shared.get('ocr_engine') !== 'gemini') shared.delete('ai_consent');
    run('Saving originals…', async () => {
      byId('batch').replaceChildren();
      for (const file of files) {
        const line = document.createElement('li');
        line.textContent = `${file.name} · Uploading…`; byId('batch').append(line);
        try {
          const data = new FormData(); for (const [key, value] of shared) data.append(key, value);
          data.append('file', file);
          const response = await request('/archive', { method: 'POST', body: data });
          const duplicate = response.status === 200, doc = await response.json();
          line.textContent = `${file.name} · ${duplicate ? 'Existing source found' : 'Saved'} · Extracting…`;
          if (doc.status === 'queued' || doc.status === 'failed') {
            await extract(doc);
          } else await show(await json(`/archive/${doc.id}`));
          line.textContent = `${file.name} · ${duplicate ? 'Duplicate reused · ' : ''}${statusLabels[selected.document.status] || selected.document.status}${selected.document.error ? ' · ' + selected.document.error : ''}`;
        } catch (error) {
          line.textContent = `${file.name} · ${error.message}`;
          if (error.status === 401 || error.status === 403) throw error;
        }
      }
      upload.reset();
      byId('chosen').textContent = '';
      byId('ai-consent').hidden = true;
      await loadLibrary();
      await refreshOverview();
      switchWorkspaceTab('sources');
      switchSourceTab('read');
      if (uploadDlg?.open) uploadDlg.close();
    }, 'Source uploaded and extracted.');
  });

  upload.elements.ocr_engine.addEventListener('change', () => {
    byId('ai-consent').hidden = upload.elements.ocr_engine.value !== 'gemini';
  });
  byId('reread').addEventListener('click', () => run('Reading the pages with AI…', async () => {
    if (!byId('reread-consent').checked) throw new Error('Tick the permission box first.');
    const data = new FormData(); data.append('ai_consent', 'true');
    byId('reread-consent').checked = false;
    await show(await json(`/archive/${selected.document.id}/reread`, { method: 'POST', body: data }));
  }, 'Pages re-read with AI.'));

  process.addEventListener('click', () => run('Preparing extraction…', () => extract(selected.document)));
  byId('more').addEventListener('click', () => run('Loading sources…', () => loadLibrary(false)));
  byId('refresh').addEventListener('click', () => run('Refreshing library…', async () => {
    await loadLibrary();
    if (selected) await show(await json(`/archive/${selected.document.id}`));
    await refreshOverview();
    await loadContributions().catch(() => {});
    await loadSubmissions().catch(() => {});
    await loadEntriesMod().catch(() => {});
  }, 'Archive refreshed.'));
  byId('signout').addEventListener('click', () => {
    signOut();
    byId('error').hidden = true;
    login.elements.email.focus();
  });

  claimForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(claimForm));
    const { site_id, statement, excerpt, status, note, feature, classification, field_kind } = fields;
    const data = { site_id, statement, excerpt, feature: feature || null, classification, field_kind };
    const path = editing ? `/archive/claims/${editing.id}` : `/archive/${selected.document.id}/claims`;
    if (editing) Object.assign(data, {
      status, note, revision: editing.revision,
      public_original: status === 'approved' && !!fields.public_original,
    });
    else data.unit_number = sourceNumber;
    const wasEdit = !!editing;
    run('Saving claim…', async () => {
      await json(path, {
        method: editing ? 'PATCH' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      resetClaimForm();
      await refreshClaims();
      await refreshOverview();
    }, wasEdit ? 'Claim review saved.' : 'Draft claim saved.');
  });

  byId('download').addEventListener('click', () => run('Downloading original…', async () => {
    const doc = selected.document;
    const response = await request(`/archive/${doc.id}/original`);
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a');
    link.href = url;
    link.download = doc.filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }));

  /* Side-by-side reader */
  function readerToggle(doc, unit) {
    const holder = document.createElement('div');
    const open = document.createElement('button');
    open.type = 'button'; open.className = 'btn outline small'; open.textContent = 'Side-by-side reader';
    open.setAttribute('aria-expanded', 'false');
    let reader = null, imageUrl = null;
    const close = () => {
      if (reader) reader.remove();
      reader = null;
      if (imageUrl) URL.revokeObjectURL(imageUrl);
      imageUrl = null;
      open.textContent = 'Side-by-side reader'; open.setAttribute('aria-expanded', 'false');
    };
    open.addEventListener('click', () => {
      if (reader) { close(); return; }
      open.textContent = 'Close reader'; open.setAttribute('aria-expanded', 'true');
      reader = document.createElement('div'); reader.className = 'reader';
      const left = document.createElement('div'); left.className = 'reader-page';
      const stage = document.createElement('div'); stage.className = 'reader-stage';
      const image = document.createElement('img'); image.alt = `Scanned page: ${doc.filename}, unit ${unit.number}`;
      stage.append(image); left.append(stage);
      const right = document.createElement('div'); right.className = 'reader-text';
      const lines = unit.confidence?.length ? unit.confidence : unit.text.split(/\n+/).filter((t) => t.trim()).map((t) => ({ text: t }));
      const rows = [], boxes = [];
      const mark = (index, on) => { rows[index].classList.toggle('on', on); if (boxes[index]) boxes[index].classList.toggle('on', on); };
      lines.forEach((line, index) => {
        const row = document.createElement('p'); row.className = 'reader-line'; row.tabIndex = 0;
        row.textContent = line.text;
        if (line.conf != null) {
          const badge = document.createElement('small'); badge.textContent = `${line.conf}%`; row.append(badge);
          row.style.borderLeft = `5px solid ${line.conf >= 90 ? '#2f7d6d' : line.conf >= 70 ? '#c9962b' : '#b5452f'}`;
        }
        rows.push(row);
        row.addEventListener('mouseenter', () => mark(index, true)); row.addEventListener('mouseleave', () => mark(index, false));
        row.addEventListener('focus', () => mark(index, true)); row.addEventListener('blur', () => mark(index, false));
        if (line.box) {
          const [x, y, w, h] = line.box;
          const box = document.createElement('button'); box.type = 'button'; box.className = 'reader-box';
          box.setAttribute('aria-label', `Show the text of line ${index + 1}`);
          Object.assign(box.style, { left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` });
          box.addEventListener('mouseenter', () => mark(index, true)); box.addEventListener('mouseleave', () => mark(index, false));
          box.addEventListener('click', () => { row.scrollIntoView({ block: 'center', behavior: 'smooth' }); row.focus({ preventScroll: true }); });
          boxes[index] = box; stage.append(box);
        }
        right.append(row);
      });
      const note = document.createElement('p'); note.className = 'muted';
      note.textContent = boxes.some(Boolean)
        ? 'Hover a line to outline it on the scan, or click an outline on the scan to jump to its text.'
        : 'Page scan and extracted text side by side.';
      reader.append(left, right, note);
      holder.append(reader);
      request(`/archive/${doc.id}/preview?unit=${unit.number}`).then((response) => response.blob()).then((blob) => {
        if (!reader) return;
        imageUrl = URL.createObjectURL(blob); image.src = imageUrl;
      }).catch((error) => { note.textContent = error.message; });
    });
    holder.append(open);
    return holder;
  }

  function clearPreview() {
    byId('original-preview').replaceChildren();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
  }

  async function previewUnit(number = 1) {
    clearPreview();
    const doc = selected.document;
    if (!['image/png', 'image/jpeg', 'application/pdf'].includes(doc.media_type)) {
      byId('original-preview').textContent = 'For Word and slide files, review the extracted units below and download the original to inspect its layout.';
      return;
    }
    const response = await request(`/archive/${doc.id}/preview?unit=${number}`);
    previewUrl = URL.createObjectURL(await response.blob());
    const image = document.createElement('img'); image.src = previewUrl; image.alt = `${doc.filename} · Unit ${number}`;
    const caption = document.createElement('p'); caption.textContent = `Original visual · ${doc.filename} · Unit ${number}`;
    byId('original-preview').append(caption, image);
  }
  byId('preview').addEventListener('click', () => run('Loading private preview…', () => previewUnit()));

  /* Visitor monument submissions awaiting researcher verification before publishing. */
  async function loadSubmissions() {
    const list = byId('sub-list');
    if (!list) return;
    const data = await json(`/site-submissions?status=${encodeURIComponent(subStatus)}`);
    if (subStatus === 'pending') {
      const badge = byId('sub-badge');
      if (badge) {
        badge.hidden = !data.items.length;
        badge.textContent = String(data.items.length);
      }
    }
    list.replaceChildren();
    if (!data.items.length) {
      const none = document.createElement('p');
      none.className = 'muted';
      none.textContent = subStatus === 'pending' ? 'No visitor monument submissions waiting for verification.' : `No ${subStatus} monument submissions.`;
      list.append(none);
      return;
    }
    const types = ['temple', 'palace', 'fort', 'stepwell', 'mausoleum', 'mosque', 'memorial', 'harappan-site', 'craft'];
    for (const item of data.items) {
      const card = document.createElement('article');
      card.className = 'sub-card';
      if (item.has_photo) {
        const img = document.createElement('img');
        img.className = 'sub-photo';
        img.alt = `Submitted photo of ${item.name}`;
        request(`/site-submissions/${item.id}/photo`).then((r) => r.blob()).then((b) => { img.src = URL.createObjectURL(b); }).catch(() => {});
        card.append(img);
      }
      const body = document.createElement('div');
      body.className = 'sub-body';

      const head = document.createElement('div');
      head.className = 'claim-item-badges';
      const stBadge = document.createElement('span');
      stBadge.className = statusTagClass(item.status);
      stBadge.textContent = item.status;
      const typeBadge = document.createElement('span');
      typeBadge.className = 'kind-chip';
      typeBadge.textContent = item.site_type;
      const coords = document.createElement('span');
      coords.className = 'muted';
      coords.textContent = [item.district, item.state, `${item.lat.toFixed(5)}, ${item.lng.toFixed(5)}`].filter(Boolean).join(' · ');
      head.append(stBadge, typeBadge, coords);
      body.append(head);

      if (item.nearby_existing) {
        const warn = document.createElement('p');
        warn.className = 'hint warn';
        warn.textContent = `Nearby existing monument: ${item.nearby_existing.name} (${item.nearby_existing.distance_m} m away) — check before approving to avoid duplicates.`;
        body.append(warn);
      }

      const metaLine = document.createElement('p');
      metaLine.className = 'muted';
      metaLine.textContent = [
        item.contributor_name ? `Shared by ${item.contributor_name}` : 'Shared anonymously',
        item.source_note ? `Source: ${item.source_note}` : null,
        new Date(item.created_at).toLocaleString(),
      ].filter(Boolean).join(' · ');
      body.append(metaLine);

      if (item.status === 'pending') {
        const form = document.createElement('div');
        form.className = 'sub-edit-grid';
        const mkInput = (label, val, max = 200) => {
          const wrap = document.createElement('label'); wrap.className = 'field'; wrap.textContent = label;
          const inp = document.createElement('input'); inp.value = val || ''; inp.maxLength = max;
          wrap.append(inp);
          return { wrap, inp };
        };
        const nameF = mkInput('Monument name', item.name, 200);
        const eraF = mkInput('Era / dynasty', item.era, 50);
        const distF = mkInput('District / City', item.district, 100);
        const stateF = mkInput('State', item.state, 60);
        const typeWrap = document.createElement('label'); typeWrap.className = 'field'; typeWrap.textContent = 'Type';
        const typeSel = document.createElement('select');
        types.forEach((t) => typeSel.add(new Option(t, t)));
        typeSel.value = item.site_type;
        typeWrap.append(typeSel);

        const descWrap = document.createElement('label'); descWrap.className = 'field sub-span'; descWrap.textContent = 'Description';
        const descArea = document.createElement('textarea'); descArea.rows = 3; descArea.value = item.description;
        descWrap.append(descArea);

        const noteWrap = document.createElement('label'); noteWrap.className = 'field sub-span'; noteWrap.textContent = 'Reviewer note (optional)';
        const noteArea = document.createElement('input'); noteArea.maxLength = 1200; noteArea.placeholder = 'Verification note or reason for rejection';
        noteWrap.append(noteArea);

        form.append(nameF.wrap, typeWrap, eraF.wrap, distF.wrap, stateF.wrap, descWrap, noteWrap);
        body.append(form);

        const actions = document.createElement('div');
        actions.className = 'contrib-actions';
        const approve = document.createElement('button');
        approve.type = 'button'; approve.className = 'btn primary small'; approve.textContent = 'Verify & publish to map';
        const reject = document.createElement('button');
        reject.type = 'button'; reject.className = 'btn outline small'; reject.textContent = 'Reject';
        const decide = (decision) => run(decision === 'approved' ? 'Publishing monument…' : 'Rejecting submission…', async () => {
          const res = await json(`/site-submissions/${item.id}/review`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              status: decision,
              reviewer_note: noteArea.value || null,
              name: nameF.inp.value.trim() || item.name,
              site_type: typeSel.value,
              era: eraF.inp.value.trim() || null,
              district: distF.inp.value.trim() || null,
              state: stateF.inp.value.trim() || null,
              description: descArea.value.trim() || item.description,
            }),
          });
          await loadSubmissions();
          if (res.site_id) {
            sites = (await json('/sites?limit=500')).items;
            await loadEntriesMod().catch(() => {});
          }
        }, decision === 'approved' ? 'Monument verified and published to the public map!' : 'Submission rejected.');
        const delPending = document.createElement('button');
        delPending.type = 'button'; delPending.className = 'btn danger small'; delPending.textContent = 'Delete';
        delPending.addEventListener('click', () => {
          if (!window.confirm(`Delete submission "${item.name}"?`)) return;
          run('Deleting submission…', async () => {
            await request(`/site-submissions/${item.id}`, { method: 'DELETE' });
            await loadSubmissions();
          }, 'Submission deleted.');
        });
        approve.addEventListener('click', () => decide('approved'));
        reject.addEventListener('click', () => decide('rejected'));
        actions.append(approve, reject, delPending);
        body.append(actions);
      } else {
        const title = document.createElement('strong'); title.textContent = item.name;
        const desc = document.createElement('p'); desc.textContent = item.description;
        body.append(title, desc);
        if (item.reviewer_note) {
          const rn = document.createElement('p'); rn.className = 'muted'; rn.textContent = `Reviewer note: ${item.reviewer_note}`;
          body.append(rn);
        }

        const editBox = document.createElement('div');
        editBox.className = 'sub-edit-grid';
        editBox.hidden = true;
        const mkF = (lbl, val, max = 200) => {
          const wrap = document.createElement('label'); wrap.className = 'field'; wrap.textContent = lbl;
          const inp = document.createElement('input'); inp.value = val || ''; inp.maxLength = max;
          wrap.append(inp);
          return { wrap, inp };
        };
        const eName = mkF('Monument name', item.name, 200);
        const eEra = mkF('Era / dynasty', item.era, 50);
        const eDist = mkF('District / City', item.district, 100);
        const eState = mkF('State', item.state, 60);
        const eTypeW = document.createElement('label'); eTypeW.className = 'field'; eTypeW.textContent = 'Type';
        const eType = document.createElement('select');
        types.forEach((t) => eType.add(new Option(t, t)));
        eType.value = item.site_type;
        eTypeW.append(eType);
        const eDescW = document.createElement('label'); eDescW.className = 'field sub-span'; eDescW.textContent = 'Description';
        const eDesc = document.createElement('textarea'); eDesc.rows = 3; eDesc.value = item.description;
        eDescW.append(eDesc);
        const eSave = document.createElement('button'); eSave.type = 'button'; eSave.className = 'btn primary small'; eSave.textContent = 'Save changes';
        const eCancel = document.createElement('button'); eCancel.type = 'button'; eCancel.className = 'btn outline small'; eCancel.textContent = 'Cancel';
        const eBtns = document.createElement('div'); eBtns.className = 'contrib-actions sub-span'; eBtns.append(eSave, eCancel);
        editBox.append(eName.wrap, eTypeW, eEra.wrap, eDist.wrap, eState.wrap, eDescW, eBtns);
        body.append(editBox);

        const actions = document.createElement('div');
        actions.className = 'contrib-actions';
        const editBtn = document.createElement('button'); editBtn.type = 'button'; editBtn.className = 'btn outline small'; editBtn.textContent = 'Edit';
        editBtn.addEventListener('click', () => { editBox.hidden = !editBox.hidden; });
        eCancel.addEventListener('click', () => { editBox.hidden = true; });
        eSave.addEventListener('click', () => run('Saving changes…', async () => {
          await json(`/site-submissions/${item.id}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              name: eName.inp.value.trim() || item.name,
              site_type: eType.value,
              era: eEra.inp.value.trim(),
              district: eDist.inp.value.trim(),
              state: eState.inp.value.trim(),
              description: eDesc.value.trim() || item.description,
            }),
          });
          await loadSubmissions();
          sites = (await json('/sites?limit=500')).items;
          await loadEntriesMod().catch(() => {});
        }, item.status === 'approved' ? 'Published monument updated.' : 'Submission updated.'));
        actions.append(editBtn);

        if (item.created_site_id) {
          const link = document.createElement('a');
          link.className = 'btn outline small';
          link.href = `/index.html?site=${encodeURIComponent(item.created_site_id)}`;
          link.textContent = 'Open on map →';
          actions.append(link);
        }

        const delBtn = document.createElement('button');
        delBtn.type = 'button';
        delBtn.className = 'btn danger small';
        delBtn.textContent = item.status === 'approved' ? 'Unpublish & delete' : 'Delete';
        delBtn.addEventListener('click', () => {
          const msg = item.status === 'approved'
            ? `Unpublish "${item.name}" from the public map and delete this submission?`
            : `Delete "${item.name}"?`;
          if (!window.confirm(msg)) return;
          run('Removing…', async () => {
            await request(`/site-submissions/${item.id}`, { method: 'DELETE' });
            await loadSubmissions();
            sites = (await json('/sites?limit=500')).items;
            await loadEntriesMod().catch(() => {});
          }, item.status === 'approved' ? 'Monument unpublished and deleted.' : 'Submission deleted.');
        });
        actions.append(delBtn);
        body.append(actions);
      }
      card.append(body);
      list.append(card);
    }
  }
  byId('sub-refresh')?.addEventListener('click', () => run('Loading submissions…', loadSubmissions));
  document.querySelectorAll('[data-sub-status]').forEach((btn) => {
    btn.addEventListener('click', () => {
      subStatus = btn.dataset.subStatus;
      document.querySelectorAll('[data-sub-status]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
      run('Loading submissions…', loadSubmissions);
    });
  });

  /* Researcher moderation for user-uploaded Field Entries & Published Sites */
  async function loadEntriesMod() {
    const [entRes, siteRes] = await Promise.all([
      json('/entries'),
      json('/sites?limit=500'),
    ]);
    entriesList = entRes.items || [];
    sites = siteRes.items || [];
    renderModerationList();
  }

  function renderModerationList() {
    const list = byId('mod-list');
    if (!list) return;
    list.replaceChildren();
    const q = modQuery.trim().toLowerCase();
    const siteMap = new Map(sites.map((s) => [s.id, s.name]));

    if (modMode === 'entries') {
      const items = entriesList.filter((e) => !q || `${e.title} ${e.body} ${e.author || ''} ${e.state || ''} ${siteMap.get(e.site_id) || ''}`.toLowerCase().includes(q));
      if (!items.length) {
        const p = document.createElement('p'); p.className = 'muted'; p.textContent = 'No field entries match.';
        list.append(p);
        return;
      }
      for (const e of items) {
        const card = document.createElement('article'); card.className = 'sub-card';
        if (e.image_url) {
          const img = document.createElement('img'); img.className = 'sub-photo'; img.src = e.image_url; img.alt = e.title;
          card.append(img);
        }
        const body = document.createElement('div'); body.className = 'sub-body';
        const head = document.createElement('div'); head.className = 'claim-item-badges';
        const kind = document.createElement('span'); kind.className = 'kind-chip'; kind.textContent = e.kind;
        const siteLabel = document.createElement('span'); siteLabel.className = 'tag';
        siteLabel.textContent = e.site_id ? (siteMap.get(e.site_id) || 'Linked monument') : 'Standalone map pin';
        const meta = document.createElement('span'); meta.className = 'muted';
        meta.textContent = [e.author || 'Anonymous', e.state, new Date(e.created_at).toLocaleDateString()].filter(Boolean).join(' · ');
        head.append(kind, siteLabel, meta);

        const title = document.createElement('strong'); title.textContent = e.title;
        const text = document.createElement('p'); text.textContent = e.body;

        const editBox = document.createElement('div'); editBox.className = 'sub-edit-grid'; editBox.hidden = true;
        const mkF = (lbl, val, max = 300) => {
          const wrap = document.createElement('label'); wrap.className = 'field'; wrap.textContent = lbl;
          const inp = document.createElement('input'); inp.value = val || ''; inp.maxLength = max;
          wrap.append(inp);
          return { wrap, inp };
        };
        const tF = mkF('Title', e.title, 300); tF.wrap.classList.add('sub-span');
        const aF = mkF('Author', e.author, 100);
        const sF = mkF('State', e.state, 60);
        const kWrap = document.createElement('label'); kWrap.className = 'field'; kWrap.textContent = 'Kind';
        const kSel = document.createElement('select');
        ['journal', 'photo', 'document', 'folklore', 'ocr'].forEach((k) => kSel.add(new Option(k, k)));
        kSel.value = e.kind;
        kWrap.append(kSel);
        const bWrap = document.createElement('label'); bWrap.className = 'field sub-span'; bWrap.textContent = 'Notes';
        const bArea = document.createElement('textarea'); bArea.rows = 3; bArea.value = e.body;
        bWrap.append(bArea);
        const saveB = document.createElement('button'); saveB.type = 'button'; saveB.className = 'btn primary small'; saveB.textContent = 'Save entry';
        const cancelB = document.createElement('button'); cancelB.type = 'button'; cancelB.className = 'btn outline small'; cancelB.textContent = 'Cancel';
        const bRow = document.createElement('div'); bRow.className = 'contrib-actions sub-span'; bRow.append(saveB, cancelB);
        editBox.append(tF.wrap, kWrap, aF.wrap, sF.wrap, bWrap, bRow);

        const actions = document.createElement('div'); actions.className = 'contrib-actions';
        const editBtn = document.createElement('button'); editBtn.type = 'button'; editBtn.className = 'btn outline small'; editBtn.textContent = 'Edit';
        const delBtn = document.createElement('button'); delBtn.type = 'button'; delBtn.className = 'btn danger small'; delBtn.textContent = 'Delete';
        editBtn.addEventListener('click', () => { editBox.hidden = !editBox.hidden; });
        cancelB.addEventListener('click', () => { editBox.hidden = true; });
        saveB.addEventListener('click', () => run('Saving field entry…', async () => {
          await json(`/entries/${e.id}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              title: tF.inp.value.trim() || e.title,
              kind: kSel.value,
              author: aF.inp.value.trim(),
              state: sF.inp.value.trim(),
              body: bArea.value.trim(),
            }),
          });
          await loadEntriesMod();
        }, 'Field entry updated.'));
        delBtn.addEventListener('click', () => {
          if (!window.confirm(`Delete field entry "${e.title}" from the map?`)) return;
          run('Deleting field entry…', async () => {
            await request(`/entries/${e.id}`, { method: 'DELETE' });
            await loadEntriesMod();
          }, 'Field entry deleted.');
        });
        actions.append(editBtn, delBtn);
        body.append(head, title, text, editBox, actions);
        card.append(body);
        list.append(card);
      }
    } else {
      const types = ['temple', 'palace', 'fort', 'stepwell', 'mausoleum', 'mosque', 'memorial', 'harappan-site', 'craft'];
      const items = sites.filter((s) => !q || `${s.name} ${s.district || ''} ${s.state || ''} ${s.era || ''}`.toLowerCase().includes(q));
      if (!items.length) {
        const p = document.createElement('p'); p.className = 'muted'; p.textContent = 'No monuments match.';
        list.append(p);
        return;
      }
      for (const s of items) {
        const card = document.createElement('article'); card.className = 'sub-card';
        const body = document.createElement('div'); body.className = 'sub-body';
        const head = document.createElement('div'); head.className = 'claim-item-badges';
        const typeB = document.createElement('span'); typeB.className = 'kind-chip'; typeB.textContent = s.site_type;
        const loc = document.createElement('span'); loc.className = 'muted';
        loc.textContent = [s.district, s.state, s.era].filter(Boolean).join(' · ');
        head.append(typeB, loc);

        const title = document.createElement('strong'); title.textContent = s.name;
        const desc = document.createElement('p'); desc.textContent = s.description;

        const editBox = document.createElement('div'); editBox.className = 'sub-edit-grid'; editBox.hidden = true;
        const mkF = (lbl, val, max = 200) => {
          const wrap = document.createElement('label'); wrap.className = 'field'; wrap.textContent = lbl;
          const inp = document.createElement('input'); inp.value = val || ''; inp.maxLength = max;
          wrap.append(inp);
          return { wrap, inp };
        };
        const nF = mkF('Monument name', s.name, 200);
        const eraF = mkF('Era', s.era, 50);
        const dF = mkF('District', s.district, 100);
        const stF = mkF('State', s.state, 60);
        const tpW = document.createElement('label'); tpW.className = 'field'; tpW.textContent = 'Type';
        const tpS = document.createElement('select');
        types.forEach((t) => tpS.add(new Option(t, t)));
        tpS.value = s.site_type;
        tpW.append(tpS);
        const dsW = document.createElement('label'); dsW.className = 'field sub-span'; dsW.textContent = 'Description';
        const dsA = document.createElement('textarea'); dsA.rows = 3; dsA.value = s.description;
        dsW.append(dsA);
        const saveB = document.createElement('button'); saveB.type = 'button'; saveB.className = 'btn primary small'; saveB.textContent = 'Save monument';
        const cancelB = document.createElement('button'); cancelB.type = 'button'; cancelB.className = 'btn outline small'; cancelB.textContent = 'Cancel';
        const bRow = document.createElement('div'); bRow.className = 'contrib-actions sub-span'; bRow.append(saveB, cancelB);
        editBox.append(nF.wrap, tpW, eraF.wrap, dF.wrap, stF.wrap, dsW, bRow);

        const actions = document.createElement('div'); actions.className = 'contrib-actions';
        const editBtn = document.createElement('button'); editBtn.type = 'button'; editBtn.className = 'btn outline small'; editBtn.textContent = 'Edit';
        const openLink = document.createElement('a'); openLink.className = 'btn outline small'; openLink.href = `/index.html?site=${encodeURIComponent(s.id)}`; openLink.textContent = 'Open on map →';
        const delBtn = document.createElement('button'); delBtn.type = 'button'; delBtn.className = 'btn danger small'; delBtn.textContent = 'Delete monument';
        editBtn.addEventListener('click', () => { editBox.hidden = !editBox.hidden; });
        cancelB.addEventListener('click', () => { editBox.hidden = true; });
        saveB.addEventListener('click', () => run('Saving monument…', async () => {
          await json(`/sites/${s.id}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              name: nF.inp.value.trim() || s.name,
              site_type: tpS.value,
              era: eraF.inp.value.trim(),
              district: dF.inp.value.trim(),
              state: stF.inp.value.trim(),
              description: dsA.value.trim(),
            }),
          });
          await loadEntriesMod();
        }, 'Monument updated.'));
        delBtn.addEventListener('click', () => {
          if (!window.confirm(`Delete "${s.name}" and its linked entries/claims from the public map?`)) return;
          run('Deleting monument…', async () => {
            await request(`/sites/${s.id}`, { method: 'DELETE' });
            await loadEntriesMod();
            await loadSubmissions().catch(() => {});
          }, 'Monument deleted.');
        });
        actions.append(editBtn, openLink, delBtn);
        body.append(head, title, desc, editBox, actions);
        card.append(body);
        list.append(card);
      }
    }
  }
  byId('entries-refresh')?.addEventListener('click', () => run('Refreshing entries and monuments…', loadEntriesMod));
  byId('mod-search')?.addEventListener('input', (e) => { modQuery = e.target.value; renderModerationList(); });
  document.querySelectorAll('[data-mod-mode]').forEach((btn) => {
    btn.addEventListener('click', () => {
      modMode = btn.dataset.modMode;
      document.querySelectorAll('[data-mod-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
      renderModerationList();
    });
  });

  /* Visitor photo contributions with status tabs (pending / approved / rejected). */
  async function loadContributions() {
    const list = byId('contrib-list');
    const data = await json(`/contributions?status=${encodeURIComponent(contribStatus)}`);
    if (contribStatus === 'pending') {
      const badge = byId('contrib-badge');
      if (badge) {
        badge.hidden = !data.items.length;
        badge.textContent = String(data.items.length);
      }
    }
    list.replaceChildren();
    if (!data.items.length) {
      const none = document.createElement('p');
      none.className = 'muted';
      none.textContent = contribStatus === 'pending' ? 'No photos are waiting for review.' : `No ${contribStatus} photos yet.`;
      list.append(none);
      return;
    }
    for (const item of data.items) {
      const card = document.createElement('div'); card.className = 'contrib-card';
      const image = document.createElement('img'); image.alt = `Photo of ${item.site_name} from ${item.contributor || 'an anonymous visitor'}`;
      request(`/contributions/${item.id}/image`).then((response) => response.blob()).then((blob) => { image.src = URL.createObjectURL(blob); }).catch(() => {});
      const info = document.createElement('div');
      const titleLink = document.createElement('a');
      titleLink.href = `/index.html?site=${encodeURIComponent(item.site_id)}`;
      titleLink.textContent = item.site_name;
      const title = document.createElement('strong'); title.append(titleLink);
      const meta = document.createElement('p'); meta.className = 'muted';
      meta.textContent = `${item.contributor || 'Anonymous'} · ${item.width} × ${item.height} px · ${new Date(item.created_at).toLocaleString()}`;
      info.append(title, meta);
      if (contribStatus === 'pending') {
        const actions = document.createElement('div'); actions.className = 'contrib-actions';
        for (const [status, label] of [['approved', 'Approve'], ['rejected', 'Reject']]) {
          const button = document.createElement('button'); button.type = 'button';
          button.className = status === 'approved' ? 'btn primary small' : 'btn outline small'; button.textContent = label;
          button.addEventListener('click', () => run(`${label}…`, async () => {
            await json(`/contributions/${item.id}/review`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status }) });
            await loadContributions();
          }, `Photo ${status}.`));
          actions.append(button);
        }
        info.append(actions);
      }
      card.append(image, info); list.append(card);
    }
  }
  byId('contrib-refresh').addEventListener('click', () => run('Loading photos…', loadContributions));
  document.querySelectorAll('[data-contrib-status]').forEach((btn) => {
    btn.addEventListener('click', () => {
      contribStatus = btn.dataset.contribStatus;
      document.querySelectorAll('[data-contrib-status]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
      run('Loading photos…', loadContributions);
    });
  });

  function metricPill(label, value) {
    const box = document.createElement('span');
    box.className = 'ws-metric';
    const number = document.createElement('strong'); number.textContent = String(value);
    box.append(number, ` ${label}`);
    return box;
  }
  async function refreshOverview() {
    const state = await json('/pipeline');
    const failed = state.documents.failed || 0;
    byId('overview').replaceChildren(
      metricPill('sources', Object.values(state.documents).reduce((a, b) => a + b, 0)),
      metricPill('ready', state.documents.needs_review || 0),
      metricPill('approved claims', state.claims.approved || 0),
      metricPill('drafts', state.claims.draft || 0),
      ...(failed ? [metricPill('failed', failed)] : []));
    const p = state.providers;
    byId('provider-status').textContent = p.adaption_ready
      ? `Local drafts ready. Adaption ready ($${state.reserved_usd.toFixed(4)} / $${p.total_budget_usd.toFixed(2)}).`
      : `Local drafts ready.`;
    draftForm.elements.provider.options[1].disabled = !p.adaption_ready;
    if (!p.adaption_ready) { draftForm.elements.provider.value = 'local'; byId('paid-options').hidden = true; }
  }

  async function refreshJobs() {
    byId('job-list').replaceChildren();
    if (!selected) return;
    const jobs = await json(`/pipeline/documents/${selected.document.id}/jobs`);
    for (const job of jobs) {
      const block = document.createElement('section'); block.className = 'draft-job';
      const summary = document.createElement('p');
      summary.textContent = `${job.provider} · ${job.status} · ${job.candidates.length} candidates · ${new Date(job.created_at).toLocaleString()}`;
      block.append(summary);
      if (job.error) { const p = document.createElement('p'); p.textContent = job.error; block.append(p); }
      for (const candidate of job.candidates) {
        const card = document.createElement('article'); card.className = 'draft-candidate';
        const title = document.createElement('strong'); title.textContent = `${candidate.field} · ${candidate.classification.replaceAll('_', ' ')} · Unit ${candidate.unit_number}`;
        const value = document.createElement('p'); value.textContent = candidate.value;
        const excerpt = document.createElement('blockquote'); excerpt.textContent = candidate.excerpt;
        const button = document.createElement('button'); button.type = 'button'; button.className = 'btn outline small'; button.textContent = 'Review as a claim';
        button.addEventListener('click', () => {
          const unit = selected.units.find(u => u.number === candidate.unit_number);
          if (!unit) return;
          switchSourceTab('claims');
          openClaimForm(unit);
          claimForm.elements.statement.value = candidate.value;
          claimForm.elements.excerpt.value = candidate.excerpt;
          claimForm.elements.classification.value = candidate.classification;
          claimForm.elements.field_kind.value = candidate.field;
          updateExcerptCheck();
          claimForm.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
        card.append(title, value, excerpt, button); block.append(card);
      }
      byId('job-list').append(block);
    }
  }

  draftForm.elements.provider.addEventListener('change', () => { byId('paid-options').hidden = draftForm.elements.provider.value !== 'adaption'; });
  draftForm.addEventListener('submit', event => {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(draftForm));
    run('Generating review candidates…', async () => {
      await json(`/pipeline/documents/${selected.document.id}/drafts`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: fields.provider, consent: !!fields.consent, max_cost_usd: Number(fields.max_cost_usd) || 0 }) });
      await refreshJobs(); await refreshOverview();
    }, 'Draft candidates generated.');
  });
  byId('model-search').addEventListener('submit', event => {
    event.preventDefault();
    run('Searching downloadable models…', async () => {
      byId('model-results').replaceChildren();
      const q = new FormData(event.target).get('query');
      const result = await json(`/landmarks/search?q=${encodeURIComponent(q)}`);
      if (!result.items.length) byId('model-results').textContent = 'No matching downloadable model found. You can import your own GLB below.';
      for (const item of result.items) {
        const p = document.createElement('p'), a = document.createElement('a');
        a.href = item.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = `${item.name} · ${item.creator} · ${item.license}`;
        const use = document.createElement('button'); use.type = 'button'; use.className = 'btn outline small'; use.textContent = 'Use these credits';
        use.addEventListener('click', () => { modelUpload.elements.credit.value = item.creator; modelUpload.elements.license.value = item.license; modelUpload.elements.source_url.value = item.url; });
        p.append(a, document.createElement('br'), use); byId('model-results').append(p);
      }
    });
  });
  realForm.addEventListener('submit', event => {
    event.preventDefault();
    const siteId = realForm.elements.site_id.value, box = byId('real-result');
    box.replaceChildren();
    run('Looking up a real 3D model…', async () => {
      let match;
      try { match = await json(`/landmarks/${siteId}/real`); } catch (error) {
        if (error.status === 401 || error.status === 403) throw error;
        box.textContent = 'No real model matches this site (or a researcher already rejected it).';
        return;
      }
      const frame = document.createElement('iframe');
      frame.src = match.embed_url; frame.title = match.title; frame.referrerPolicy = 'no-referrer';
      frame.allow = 'autoplay; fullscreen; xr-spatial-tracking'; frame.style.cssText = 'width:100%;height:340px;border:0;background:#111';
      const caption = document.createElement('p'), link = document.createElement('a');
      link.href = match.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = match.title;
      caption.append(link, ` by ${match.author} (${match.license}) · ${match.reviewed ? 'already reviewed' : 'not yet reviewed'}`);
      const decide = (status) => run('Saving decision…', async () => {
        await json(`/landmarks/${siteId}/real/review`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ uid: match.uid, status }) });
        box.textContent = status === 'approved' ? 'Approved. Visitors will see this model.' : 'Rejected. It will not be shown for this site.';
      }, `3D model ${status}.`);
      const approve = document.createElement('button'), reject = document.createElement('button');
      approve.type = reject.type = 'button'; approve.className = 'btn primary'; reject.className = 'btn outline';
      approve.textContent = 'This is the right building'; reject.textContent = 'Wrong model, hide it';
      approve.addEventListener('click', () => decide('approved')); reject.addEventListener('click', () => decide('rejected'));
      box.append(frame, caption, approve, reject);
    });
  });
  modelUpload.addEventListener('submit', event => {
    event.preventDefault(); const data = new FormData(modelUpload), id = data.get('site_id'); data.delete('site_id');
    run('Saving the reviewed model…', async () => {
      const result = await json(`/landmarks/${id}/model`, { method: 'POST', body: data });
      const a = document.createElement('a'); a.href = result.view_url; a.textContent = 'Saved. Open the 3D model →';
      byId('model-saved').replaceChildren(a);
    }, 'Miniature 3D model saved.');
  });
})();
