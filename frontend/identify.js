(() => {
  'use strict';

  const $ = (id) => document.getElementById(`identify-${id}`);
  let previewUrl = null;
  let chosen = null;

  function link(text, href, primary) {
    const a = document.createElement('a');
    a.textContent = text;
    a.href = href;
    a.className = primary ? 'btn primary' : 'btn outline';
    return a;
  }

  function formatSize(bytes) {
    if (!bytes) return '';
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function refreshGo() {
    $('go').disabled = !(chosen && $('consent').checked);
  }

  function clearPhoto() {
    chosen = null;
    if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = null; }
    $('file').value = '';
    $('image').src = '';
    $('image').hidden = true;
    $('drop-text').hidden = false;
    $('preview-bar').hidden = true;
    $('result').hidden = true;
    refreshGo();
  }

  function choose(file) {
    if (!file) return;
    chosen = file;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    $('image').src = previewUrl;
    $('image').hidden = false;
    $('drop-text').hidden = true;
    $('file-meta').textContent = `${file.name}${file.size ? ` (${formatSize(file.size)})` : ''}`;
    $('preview-bar').hidden = false;
    $('result').hidden = true;
    refreshGo();
  }

  $('choose').addEventListener('click', () => $('file').click());
  $('change').addEventListener('click', () => $('file').click());
  $('remove').addEventListener('click', clearPhoto);
  $('drop').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('file').click(); }
  });
  $('drop').addEventListener('click', (e) => {
    if (e.target === $('drop') || e.target === $('image')) $('file').click();
  });
  $('file').addEventListener('change', () => choose($('file').files[0]));
  $('consent').addEventListener('change', refreshGo);
  ['dragenter', 'dragover'].forEach((t) => $('drop').addEventListener(t, (e) => { e.preventDefault(); $('drop').classList.add('over'); }));
  ['dragleave', 'drop'].forEach((t) => $('drop').addEventListener(t, (e) => { e.preventDefault(); $('drop').classList.remove('over'); }));
  $('drop').addEventListener('drop', (e) => choose(e.dataTransfer.files[0]));

  /* Sample photos: fetch a few iconic Gujarat and Indore monuments so anyone can test without uploading. */
  (async () => {
    try {
      const sites = (await (await fetch('/api/v1/sites?limit=500')).json()).items || [];
      for (const name of ['Rajwada Palace', 'Rani ki Vav', 'Modhera Sun Temple', 'Adalaj Stepwell']) {
        const site = sites.find((s) => s.name === name);
        if (!site) continue;
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'chip-btn';
        b.textContent = name;
        b.addEventListener('click', async () => {
          $('status').textContent = `Loading sample photo of ${name}…`;
          $('status').classList.add('busy');
          try {
            const im = await (await fetch(`/api/v1/sites/${site.id}/image`)).json();
            if (!im.image_url) throw new Error('No image URL');
            const blob = await (await fetch(im.image_url)).blob();
            choose(new File([blob], name.replace(/\s+/g, '-') + '.jpg', { type: blob.type || 'image/jpeg' }));
            $('status').textContent = '';
          } catch (_) {
            $('status').textContent = 'Sample photo could not be loaded. Upload your own photo instead.';
          } finally {
            $('status').classList.remove('busy');
          }
        });
        $('samples').append(b);
      }
      if (!$('samples').children.length) $('samples-row').hidden = true;
    } catch (_) {
      $('samples-row').hidden = true;
    }
  })();

  $('form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const file = chosen;
    if (!file || !$('consent').checked) return;
    $('status').textContent = 'Analyzing architecture and matching archive sites…';
    $('status').classList.add('busy');
    $('go').disabled = true;
    $('result').hidden = true;

    const data = new FormData();
    data.append('photo', file);
    data.append('consent', $('consent').checked ? 'true' : 'false');

    try {
      const response = await fetch('/api/v1/recognize', { method: 'POST', body: data });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error?.message || 'The photo could not be identified.');

      const links = $('links');
      links.replaceChildren();
      const photo = $('match-photo');
      photo.replaceChildren();
      photo.hidden = true;
      $('confidence').hidden = true;

      if (body.site) {
        $('title').textContent = body.site.name;
        const conf = String(body.confidence || '').toLowerCase();
        $('confidence').textContent = `${body.confidence} confidence`;
        $('confidence').className = conf === 'high' ? 'tag ok' : (conf === 'medium' ? 'tag check' : 'tag');
        $('confidence').hidden = false;

        links.append(link('Open on map', body.site.map_url, true));
        if (body.site.view_url) links.append(link('View in 3D', body.site.view_url, false));
        const tryBtn = document.createElement('button');
        tryBtn.type = 'button';
        tryBtn.className = 'btn ghost';
        tryBtn.textContent = 'Try another photo';
        tryBtn.addEventListener('click', () => { clearPhoto(); window.scrollTo({ top: 0, behavior: 'smooth' }); });
        links.append(tryBtn);

        fetch(`/api/v1/sites/${encodeURIComponent(body.site.id)}/image`)
          .then((r) => (r.ok ? r.json() : {}))
          .then((im) => {
            if (!im.image_url) return;
            const img = document.createElement('img');
            img.alt = `Archive photo of ${body.site.name}`;
            img.src = im.image_url;
            img.addEventListener('error', () => { photo.hidden = true; });
            photo.append(img);
            photo.hidden = false;
          })
          .catch(() => {});
      } else {
        $('title').textContent = body.looks_like
          ? `Not in the archive (looks like ${body.looks_like})`
          : 'Not sure which monument this is';
        links.append(link('Browse map', '/index.html', false));
        const tryBtn = document.createElement('button');
        tryBtn.type = 'button';
        tryBtn.className = 'btn outline';
        tryBtn.textContent = 'Try another photo';
        tryBtn.addEventListener('click', () => { clearPhoto(); window.scrollTo({ top: 0, behavior: 'smooth' }); });
        links.append(tryBtn);
      }

      $('reason').textContent = body.reason || '';
      $('result').hidden = false;
      $('status').textContent = '';
    } catch (error) {
      $('status').textContent = error.message;
    } finally {
      $('status').classList.remove('busy');
      refreshGo();
    }
  });
})();
