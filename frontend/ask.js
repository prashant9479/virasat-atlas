(() => {
  'use strict';

  const $ = (id) => document.getElementById(`ask-${id}`);
  const form = $('form'), input = $('q'), status = $('status'), result = $('result');
  const clearBtn = $('clear'), counter = $('counter'), copyBtn = $('copy'), againBtn = $('again');

  function syncInputState() {
    const len = input.value.length;
    if (counter) counter.textContent = `${len} / 300`;
    if (clearBtn) clearBtn.hidden = len === 0;
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      input.value = '';
      syncInputState();
      input.focus();
    });
  }
  input.addEventListener('input', syncInputState);

  if (copyBtn) {
    copyBtn.addEventListener('click', async () => {
      const text = $('answer').textContent.trim();
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        copyBtn.textContent = 'Copied';
        setTimeout(() => { copyBtn.textContent = 'Copy answer'; }, 1600);
      } catch (_) {
        copyBtn.textContent = 'Copy failed';
        setTimeout(() => { copyBtn.textContent = 'Copy answer'; }, 1600);
      }
    });
  }

  if (againBtn) {
    againBtn.addEventListener('click', () => {
      input.value = '';
      syncInputState();
      window.scrollTo({ top: 0, behavior: 'smooth' });
      input.focus();
    });
  }

  /* Turn "[2]" in the answer into links to the matching source card. Text is never inserted as HTML. */
  function renderAnswer(text) {
    const box = $('answer');
    box.replaceChildren();
    for (const piece of text.split(/(\[\d{1,2}\])/)) {
      const match = /^\[(\d{1,2})\]$/.exec(piece);
      if (match) {
        const link = document.createElement('a');
        link.href = `#ask-source-${match[1]}`;
        link.textContent = piece;
        link.className = 'citation';
        link.addEventListener('click', (event) => {
          const card = document.getElementById(`ask-source-${match[1]}`);
          if (!card) return;
          event.preventDefault();
          card.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center' });
          card.classList.add('flash');
          setTimeout(() => card.classList.remove('flash'), 1800);
        });
        box.append(link);
      } else box.append(piece);
    }
  }

  function renderSources(citations) {
    const list = $('sources');
    list.replaceChildren();
    $('sources-title').hidden = !citations.length;
    for (const source of citations) {
      const item = document.createElement('li');
      item.id = `ask-source-${source.n}`;
      item.value = source.n;
      item.className = 'source-card';

      const head = document.createElement('div');
      head.className = 'source-card-head';
      const numBadge = document.createElement('span');
      numBadge.className = 'source-num';
      numBadge.textContent = `[${source.n}]`;
      const chip = document.createElement('span');
      chip.className = 'kind-chip';
      chip.textContent = { claim: 'Reviewed claim', site: 'Site record', entry: 'Field entry' }[source.kind] || 'Source';
      head.append(numBadge, chip);

      const title = document.createElement('strong');
      title.className = 'source-title';
      const siteHref = source.site_url || (source.kind === 'claim' ? null : source.url);
      if (siteHref && siteHref !== '/index.html') {
        const name = document.createElement('a');
        name.href = siteHref;
        name.textContent = source.title;
        title.append(name);
      } else {
        title.textContent = source.title;
      }

      const text = document.createElement('blockquote');
      text.textContent = source.text;
      const scriptBtn = window.VirasatScript ? window.VirasatScript.button(text) : null;
      let translated = null;
      if (source.translation) {
        translated = document.createElement('p');
        translated.className = 'translated';
        const label = document.createElement('strong'); label.textContent = 'English translation: ';
        translated.append(label, source.translation);
      }
      const link = document.createElement('a');
      link.href = source.url;
      link.textContent = source.kind === 'claim' ? 'Open evidence record →' : 'Open on map →';
      link.className = 'btn outline small';

      item.append(head, title, text);
      if (scriptBtn) item.append(scriptBtn);
      if (translated) item.append(translated);
      item.append(link);
      list.append(item);
    }
  }

  async function ask(question) {
    status.textContent = 'Searching reviewed records and citations…';
    status.classList.add('busy');
    if ($('submit')) $('submit').disabled = true;
    result.hidden = true;
    try {
      const response = await fetch('/api/v1/ask', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error?.message || 'The question could not be answered.');
      if (data.answer) renderAnswer(data.answer); else $('answer').textContent = '';

      const listen = document.getElementById('ask-listen');
      listen.replaceChildren();
      if (data.answer && window.VirasatListen) listen.append(window.VirasatListen.button(() => $('answer').textContent.replace(/\[[\d,\s]+\]/g, ''), 'en'));

      const none = !data.answer;
      $('none').hidden = !none;
      $('badge').textContent = none ? 'No direct match' : 'Grounded answer';
      $('badge').className = none ? 'tag check' : 'tag ok';
      if (copyBtn) copyBtn.hidden = none;
      $('note').textContent = none ? '' : (data.note || '');
      $('near').hidden = true;
      $('near-list').replaceChildren();
      if (none) showNearest(question);
      renderSources(data.citations || []);
      result.hidden = false;
      status.textContent = '';
      status.classList.remove('busy');
    } catch (error) {
      status.textContent = error.message;
      status.classList.remove('busy');
    } finally {
      if ($('submit')) $('submit').disabled = false;
    }
  }

  /* The places whose records come closest to the question (from the archive's own search). */
  async function showNearest(question) {
    try {
      const found = await (await fetch(`/api/v1/search?q=${encodeURIComponent(question)}&k=8`)).json();
      const seen = new Set();
      const places = (found.results || []).filter((r) => r.kind === 'site' && !seen.has(r.id) && seen.add(r.id)).slice(0, 5);
      if (!places.length) return;
      for (const place of places) {
        const item = document.createElement('li');
        item.className = 'ask-near-item';
        const link = document.createElement('a');
        link.href = `/index.html?site=${encodeURIComponent(place.id)}`;
        link.textContent = place.title;
        const askBtn = document.createElement('button');
        askBtn.type = 'button'; askBtn.className = 'btn outline small';
        askBtn.textContent = `Ask about ${place.title}`;
        askBtn.addEventListener('click', () => {
          input.value = `Tell me about ${place.title}`;
          syncInputState();
          window.scrollTo({ top: 0, behavior: 'smooth' });
          input.form.requestSubmit();
        });
        item.append(link, askBtn);
        $('near-list').append(item);
      }
      $('near').hidden = false;
    } catch { /* the plain message is enough */ }
  }

  form.addEventListener('submit', (event) => { event.preventDefault(); ask(input.value.trim()); });
  for (const button of document.querySelectorAll('#ask-examples button')) {
    button.addEventListener('click', () => {
      input.value = button.textContent;
      syncInputState();
      ask(button.textContent);
    });
  }
  const preset = new URLSearchParams(location.search).get('q');
  if (preset) { input.value = preset; syncInputState(); ask(preset); }
  else syncInputState();
})();
