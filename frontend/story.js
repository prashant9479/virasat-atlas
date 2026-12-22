/* Watch the story: a short narrated film of a monument, made from its records, user-uploaded photos & notes,
   and multilingual natural narration (English, Hindi, Gujarati). */
(function () {
  'use strict';

  const $ = (id) => document.getElementById(`st-${id}`);
  const params = new URLSearchParams(location.search);
  const ref = params.get('site');
  const synth = window.speechSynthesis;
  let scenes = [], photos = [], at = 0, playing = false, muted = false, timer = null, photoSide = 0, site = null, detail = null;
  let recordedVoice = null, allRecorded = false, uploadedPhotoCount = 0;
  let currentLang = resolveInitialLang();
  const narration = new Audio();
  narration.preload = 'auto';

  const NEURAL_CHOICE = '__neural__';
  const VOICE_KEY_PREFIX = 'virasat.storyVoice.';
  const UI_STRINGS = {
    en: {
      watch: '▶ Watch the story',
      replay: '↺ Watch again',
      endTitle: 'Now explore it yourself',
      backMonument: '← Back to monument',
      play: 'Play',
      pause: 'Pause',
      soundOn: 'Sound on',
      soundOff: 'Sound off',
      loadingLang: 'Translating story…',
      narratedLabel: 'narrated',
      scenesLabel: 'scenes',
      minLabel: 'min',
      aiNaturalName: 'AI Natural Voice (Hindi & Multilingual)',
    },
    hi: {
      watch: '▶ कहानी देखें',
      replay: '↺ फिर से देखें',
      endTitle: 'अब स्वयं अन्वेषण करें',
      backMonument: '← स्मारक पर वापस जाएं',
      play: 'चलाएं',
      pause: 'रोकें',
      soundOn: 'आवाज़ चालू',
      soundOff: 'आवाज़ बंद',
      loadingLang: 'कहानी हिन्दी में तैयार की जा रही है…',
      narratedLabel: 'सहज आवाज़ में',
      scenesLabel: 'दृश्य',
      minLabel: 'मिनट',
      aiNaturalName: 'AI प्राकृतिक आवाज़ (हिन्दी / बहुभाषी)',
    },
    gu: {
      watch: '▶ વાર્તા જુઓ',
      replay: '↺ ફરીથી જુઓ',
      endTitle: 'હવે જાતે અન્વેષણ કરો',
      backMonument: '← સ્મારક પર પાછા જાઓ',
      play: 'ચલાવો',
      pause: 'થોભાવો',
      soundOn: 'અવાજ ચાલુ',
      soundOff: 'અવાજ બંધ',
      loadingLang: 'વાર્તા ગુજરાતીમાં તૈયાર થઈ રહી છે…',
      narratedLabel: 'કુદરતી અવાજ',
      scenesLabel: 'દ્રશ્યો',
      minLabel: 'મિનિટ',
      aiNaturalName: 'AI કુદરતી અવાજ (ગુજરાતી / બહુભાષી)',
    },
  };

  function resolveInitialLang() {
    const q = (params.get('lang') || '').toLowerCase();
    if (q === 'hi' || q === 'gu' || q === 'en') return q;
    if (window.VirasatI18n && typeof window.VirasatI18n.get === 'function') return window.VirasatI18n.get();
    try {
      const saved = localStorage.getItem('virasat.lang');
      if (saved === 'hi' || saved === 'gu' || saved === 'en') return saved;
    } catch (_) { /* ignore */ }
    return 'en';
  }

  function ui() { return UI_STRINGS[currentLang] || UI_STRINGS.en; }

  async function get(path) {
    const response = await fetch(`/api/v1${path}`);
    if (!response.ok) throw new Error(response.status === 404 ? 'This monument could not be found.' : 'The story could not be loaded.');
    return response.json();
  }

  function sentences(text) {
    return (String(text || '').replace(/\s+/g, ' ').match(/[^.!?।॥]+[.!?।॥]+["')\]]*|[^.!?।॥]+$/g) || [])
      .map((s) => s.trim()).filter((s) => s.length > 2);
  }
  const ordinal = (n) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' })[n % 10] || 'th'}`;
  function era(s) {
    const parts = [];
    if (s.century != null) parts.push(s.century < 0 ? `${ordinal(-s.century)} century BCE` : `${ordinal(s.century)} century`);
    if (s.era) parts.push(s.era);
    return parts.join(' · ');
  }

  /* Fallback client script builder when server /story fails. */
  function buildScenes(s, timeline, facts) {
    const place = [s.district, s.state].filter(Boolean).join(', ');
    const list = [{ kind: 'title', chapter: 'Virasat Atlas presents', name: s.name, sub: [place, era(s)].filter(Boolean).join('  ·  '),
      say: `${s.name}${place ? `, in ${place}` : ''}.` }];
    const description = sentences((s.description || '').replace(/\s*Imported from Wikidata[\s\S]*$/i, ''));
    description.slice(0, 5).forEach((line) => list.push({ kind: 'line', chapter: 'The place', text: line, say: line,
      source: s.description_source ? `Source: ${s.description_source.split(' (')[0].split('. ')[0]}` : null }));
    const said = new Set(description.map((line) => line.toLowerCase()));
    timeline.filter((e) => !said.has(String(e.quote).toLowerCase())).slice(0, 4).forEach((e) => {
      const when = (e.approximate && !/^about /.test(e.common_era) ? 'about ' : '') + e.common_era.replace(/ CE$/, '');
      list.push({ kind: 'line', chapter: 'Through time', when, text: e.quote, say: e.quote });
    });
    facts.filter((f) => !said.has(String(f.statement).toLowerCase())).slice(0, 4).forEach((f) => {
      const page = `${({ page: 'page', image: 'scan', slide: 'slide' })[f.unit_kind] || 'page'} ${f.unit_number}`;
      list.push({ kind: 'line', chapter: 'From the archive', text: f.statement, say: f.statement,
        source: `Approved fact · ${page} of the source`, link: `/claim.html?id=${encodeURIComponent(f.id)}` });
    });
    return list;
  }

  let chosen = NEURAL_CHOICE;
  const LANG_PREFIX = { en: /^en([-_]|$)/i, hi: /^hi([-_]|$)/i, gu: /^gu([-_]|$)/i };

  function voicesForLang(lang) {
    if (!synth) return [];
    const rx = LANG_PREFIX[lang] || LANG_PREFIX.en;
    return synth.getVoices().filter((v) => rx.test(v.lang));
  }

  function scoreVoice(v, lang) {
    const name = v.name.toLowerCase(), vlang = v.lang.toLowerCase().replace('_', '-');
    let s = 0;
    if (/natural/.test(name)) s += 120;
    else if (/neural|online|wavenet|premium|enhanced/.test(name)) s += 70;
    else if (/google/.test(name)) s += 35;
    if (/swara|madhur|dhwani|niranjan|neerja|prabhat|aarav|ananya|kavya/.test(name)) s += 25;
    if (lang === 'hi' && vlang.startsWith('hi-in')) s += 25;
    else if (lang === 'gu' && vlang.startsWith('gu-in')) s += 25;
    else if (vlang === 'en-in') s += 20;
    else if (vlang === 'en-gb') s += 10;
    return s;
  }

  function hasNaturalBrowserVoice(lang) {
    return voicesForLang(lang).some((v) => /natural|neural/i.test(v.name));
  }

  function voice() {
    if (chosen === NEURAL_CHOICE) return null;
    const all = voicesForLang(currentLang);
    if (!all.length) return null;
    if (chosen && typeof chosen === 'object' && all.includes(chosen)) return chosen;
    return all.slice().sort((a, b) => scoreVoice(b, currentLang) - scoreVoice(a, currentLang))[0];
  }

  function fillVoiceMenu() {
    const menu = $('voice');
    if (!menu) return;
    if (allRecorded) {
      menu.hidden = true;
      $('voice-label').hidden = true;
      return;
    }
    const sorted = voicesForLang(currentLang).slice().sort((a, b) => scoreVoice(b, currentLang) - scoreVoice(a, currentLang));
    let saved = null;
    try { saved = localStorage.getItem(VOICE_KEY_PREFIX + currentLang); } catch (_) { /* ignore */ }

    const opts = [new Option(ui().aiNaturalName, NEURAL_CHOICE)];
    sorted.forEach((v) => {
      opts.push(new Option(`${v.name.replace(/^Microsoft /, '').replace(/ - .*$/, '')} (${v.lang})`, v.name));
    });
    menu.replaceChildren(...opts);

    if (saved === NEURAL_CHOICE) {
      chosen = NEURAL_CHOICE;
      menu.value = NEURAL_CHOICE;
    } else if (saved && sorted.some((v) => v.name === saved)) {
      chosen = sorted.find((v) => v.name === saved);
      menu.value = chosen.name;
    } else if (hasNaturalBrowserVoice(currentLang)) {
      chosen = sorted[0];
      menu.value = chosen.name;
    } else {
      // Chrome / mobile often lacks native Hindi/Indian Neural SAPI voices: default to AI Natural Voice.
      chosen = NEURAL_CHOICE;
      menu.value = NEURAL_CHOICE;
    }

    menu.hidden = false;
    $('voice-label').hidden = false;
    if ($('voice-tip')) $('voice-tip').hidden = currentLang !== 'en' || hasNaturalBrowserVoice('en') || chosen === NEURAL_CHOICE;
  }

  const readingTime = (text) => Math.max(4200, Math.min(15000, String(text).split(/\s+/).length * 460 + 1800));

  function showPhoto(index) {
    if (!photos.length) return;
    const p = photos[index % photos.length];
    const next = photoSide ? $('photo-a') : $('photo-b'), prev = photoSide ? $('photo-b') : $('photo-a');
    photoSide = 1 - photoSide;
    next.style.backgroundImage = `url("${p.image_url}")`;
    next.className = `st-photo on move-${'abc'[index % 3]}`;
    prev.classList.remove('on');
    $('credit').replaceChildren(`Photo: ${p.credit || 'Wikimedia Commons'}, ${p.license || 'free licence'} · `,
      Object.assign(document.createElement('a'), { href: p.page_url || '#', target: p.page_url && p.page_url.startsWith('http') ? '_blank' : '_self', rel: 'noopener noreferrer', textContent: 'source' }));
    const after = photos[(index + 1) % photos.length];
    if (after) new Image().src = after.image_url;
  }

  function render(i) {
    const s = scenes[i];
    if (!s) return;
    showPhoto(i);
    $('chapter').textContent = s.chapter;
    $('title').hidden = s.kind !== 'title';
    if (s.kind === 'title') {
      $('name').textContent = s.name;
      $('sub').textContent = s.sub;
      $('caption').replaceChildren();
    } else {
      const parts = [];
      if (s.when) parts.push(Object.assign(document.createElement('span'), { className: 'st-when', textContent: s.when }));
      parts.push(s.text);
      if (s.source) {
        const src = Object.assign(document.createElement('span'), { className: 'st-source' });
        if (s.link) src.append(s.source, ' · ', Object.assign(document.createElement('a'), { href: s.link, target: '_blank', rel: 'noopener', textContent: 'see the page' }));
        else src.textContent = s.source;
        parts.push(src);
      }
      $('caption').replaceChildren(...parts);
    }
    [...$('dots').children].forEach((dot, k) => { dot.className = k < i ? 'done' : k === i ? 'now' : ''; });
  }

  function ttsUrlFor(scene) {
    if (!scene || !scene.say) return null;
    if (scene.audio) return scene.audio;
    if (chosen === NEURAL_CHOICE) {
      return `/api/v1/story/tts?lang=${encodeURIComponent(currentLang)}&text=${encodeURIComponent(scene.say.slice(0, 580))}`;
    }
    return null;
  }

  function stopVoice() {
    if (synth) synth.cancel();
    narration.onended = null;
    narration.onerror = null;
    narration.pause();
  }

  function speakBrowserFallback(i, s, ms) {
    const v = voice() || voicesForLang(currentLang)[0] || null;
    if (!muted && synth && v) {
      const u = new SpeechSynthesisUtterance(s.say);
      u.voice = v;
      u.lang = v.lang;
      u.rate = /natural/i.test(v.name) ? 1 : 0.95;
      u.pitch = 1;
      u.onend = () => { clearTimeout(timer); timer = setTimeout(() => { if (playing && at === i) play(i + 1); }, 650); };
      synth.speak(u);
      timer = setTimeout(() => { if (playing && at === i) play(i + 1); }, ms + 7000);
    } else {
      timer = setTimeout(() => { if (playing && at === i) play(i + 1); }, ms);
    }
  }

  function play(i) {
    clearTimeout(timer);
    stopVoice();
    if (i >= scenes.length) { finish(); return; }
    at = i;
    $('end').hidden = true;
    render(i);
    const s = scenes[i], ms = readingTime(s.say);
    const dot = $('dots').children[i];
    if (dot) { dot.style.setProperty('--d', `${ms}ms`); dot.classList.toggle('paused', !playing); }
    if (!playing) return;
    const next = () => { clearTimeout(timer); timer = setTimeout(() => { if (playing && at === i) play(i + 1); }, 650); };

    const audioUrl = !muted ? ttsUrlFor(s) : null;
    if (audioUrl) {
      narration.src = audioUrl;
      narration.onended = next;
      narration.onerror = () => {
        if (s.audio) s.audio = null;
        if (playing && at === i) speakBrowserFallback(i, s, ms);
      };
      narration.play().catch(() => {
        if (s.audio) s.audio = null;
        if (playing && at === i) speakBrowserFallback(i, s, ms);
      });
      const following = scenes[i + 1];
      const nextUrl = following ? ttsUrlFor(following) : null;
      if (nextUrl) fetch(nextUrl).catch(() => {});
      timer = setTimeout(() => { if (playing && at === i) play(i + 1); }, 60000);
      return;
    }
    speakBrowserFallback(i, s, ms);
  }

  function setPlaying(on) {
    playing = on;
    $('play').textContent = on ? ui().pause : ui().play;
    $('play').setAttribute('aria-label', on ? ui().pause : ui().play);
    if (!on) { clearTimeout(timer); stopVoice(); const dot = $('dots').children[at]; if (dot) dot.classList.add('paused'); }
  }

  function finish() {
    setPlaying(false);
    [...$('dots').children].forEach((dot) => { dot.className = 'done'; });
    $('end').hidden = false;
    $('end-links').querySelector('a')?.focus({ preventScroll: true });
  }

  function applyUiStrings() {
    const u = ui();
    $('begin').textContent = u.watch;
    $('replay').textContent = u.replay;
    $('end-title').textContent = u.endTitle;
    $('back').textContent = u.backMonument;
    $('end-back').textContent = u.backMonument;
    $('mute').textContent = muted ? u.soundOff : u.soundOn;
    $('play').textContent = playing ? u.pause : u.play;
    const seconds = scenes.reduce((sum, s) => sum + readingTime(s.say), 0) / 1000;
    $('length').textContent = `${scenes.length} ${u.scenesLabel} · ~${Math.max(1, Math.round(seconds / 60))} ${u.minLabel} · ${u.narratedLabel}`;
  }

  function endLinks(s, views, reconstruction) {
    const slug = encodeURIComponent(s.slug);
    const links = [];
    if (views) links.push(['Look around in 360°', `/heritage.html?site=${slug}#360`, true]);
    links.push(['Fly over it', `/heritage.html?site=${slug}#aerial`, !views]);
    if (reconstruction) links.push([`See it in 3D (${reconstruction.photos_used} photos)`, reconstruction.view_url, false]);
    links.push(['Fly in Google Earth', `https://earth.google.com/web/@${s.lat},${s.lng},30a,450d,35y,0h,65t,0r`, false]);
    links.push(['Ask a question about it', `/index.html?site=${slug}&ask=1`, false]);
    $('end-links').replaceChildren(...links.map(([label, href, gold]) => {
      const a = Object.assign(document.createElement('a'), { href, textContent: label });
      if (gold) a.className = 'gold';
      if (href.startsWith('https://')) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
      return a;
    }));
  }

  function monumentUrl() {
    if (!site) return '/index.html';
    const stateSlug = encodeURIComponent(String(site.state || '').toLowerCase().split(/\s+/).join('-'));
    return stateSlug
      ? `/index.html#state=${stateSlug}&site=${encodeURIComponent(site.slug)}`
      : `/index.html?site=${encodeURIComponent(site.slug)}`;
  }

  function goBack(event) {
    clearTimeout(timer);
    stopVoice();
    if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
    try {
      if (document.referrer) {
        const prev = new URL(document.referrer);
        if (prev.origin === location.origin && prev.pathname !== location.pathname && history.length > 1) {
          event.preventDefault();
          history.back();
          return;
        }
      }
    } catch (_) { /* fall back to direct link */ }
  }

  [$('back'), $('stage-back'), $('end-back'), $('status-back')].forEach((el) => {
    if (el) el.addEventListener('click', goBack);
  });

  function buildDotsAndNote() {
    $('dots').replaceChildren(...scenes.map((s, k) => {
      const dot = document.createElement('i');
      dot.title = s.chapter;
      dot.addEventListener('click', () => { $('start').hidden = true; setPlaying(true); play(k); });
      return dot;
    }));
    applyUiStrings();
    const uploadNote = uploadedPhotoCount ? ` Includes ${uploadedPhotoCount} uploaded user photo${uploadedPhotoCount === 1 ? '' : 's'}.` : '';
    const langNote = currentLang === 'hi'
      ? 'यह कहानी स्मारक के विवरण, अपलोड की गई तस्वीरों और अभिलेख के तथ्यों से हिन्दी में तैयार की गई है। '
      : currentLang === 'gu'
        ? 'આ વાર્તા સ્મારકની વિગતો, અપલોડ કરેલા ફોટા અને આર્કાઇવની હકીકતો પરથી ગુજરાતીમાં તૈયાર કરવામાં આવી છે. '
        : 'Every sentence comes from the monument\'s records; approved facts link to the page they were quoted from.';
    $('note').textContent = (recordedVoice ? `Narration: ${recordedVoice}. ` : '')
      + langNote
      + uploadNote
      + (photos.length ? '' : ' No photo of this monument was found yet, so the scenes play without pictures.');
  }

  async function loadLanguage(nextLang) {
    if (!detail) return;
    const wasPlaying = playing;
    setPlaying(false);
    currentLang = nextLang;
    if ($('lang') && $('lang').value !== nextLang) $('lang').value = nextLang;
    try { localStorage.setItem('virasat.lang', nextLang); } catch (_) { /* ignore */ }

    if ($('caption')) $('caption').textContent = ui().loadingLang;
    const story = await get(`/story/${encodeURIComponent(detail.id)}?lang=${encodeURIComponent(currentLang)}`).catch(() => null);
    if (story && story.scenes && story.scenes.length) {
      scenes = story.scenes;
      recordedVoice = story.voice || (currentLang !== 'en' ? ui().aiNaturalName : null);
      allRecorded = currentLang === 'en' && Boolean(story.voice) && scenes.every((s) => s.audio);
      if (typeof story.uploaded_photos === 'number') uploadedPhotoCount = story.uploaded_photos;
    }
    fillVoiceMenu();
    buildDotsAndNote();
    at = 0;
    render(0);
    // Warm up the opening scene audio right away when using natural neural TTS
    const firstUrl = ttsUrlFor(scenes[0]);
    if (firstUrl) fetch(firstUrl).catch(() => {});
    if (wasPlaying || $('start').hidden) {
      $('start').hidden = true;
      setPlaying(true);
      play(0);
    }
  }

  async function start() {
    if (!ref) {
      $('status').textContent = 'Open a monument on the map and choose Watch the story.';
      $('status-back').hidden = false;
      return;
    }
    if ($('lang')) $('lang').value = currentLang;
    try {
      detail = await get(/^[0-9a-f-]{36}$/i.test(ref) ? `/sites/${ref}` : `/sites/slug/${encodeURIComponent(ref)}`);
      site = { ...detail, slug: String(detail.name).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') };
      const backHref = monumentUrl();
      [$('back'), $('stage-back'), $('end-back')].forEach((el) => { if (el) el.href = backHref; });
      if ($('open-map')) { $('open-map').href = backHref; $('open-map').hidden = false; }
      if ($('site-label')) $('site-label').textContent = [detail.name, detail.state].filter(Boolean).join(' · ');

      const [gallery, timeline, facts, landmark, views, story] = await Promise.all([
        get(`/sites/${detail.id}/images`).catch(() => ({ photos: [] })),
        get(`/sites/${detail.id}/timeline`).catch(() => ({ events: [] })),
        fetch(`/api/v1/claims?site_id=${detail.id}`).then((r) => (r.ok ? r.json() : [])).catch(() => []),
        get(`/landmarks/${detail.id}`).catch(() => ({})),
        fetch('/assets/heritage_views.json').then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
        get(`/story/${encodeURIComponent(detail.id)}?lang=${encodeURIComponent(currentLang)}`).catch(() => null),
      ]);

      photos = (gallery.photos || []).filter((p) => p.image_url);
      if (!photos.length) {
        const hero = await get(`/sites/${detail.id}/image`).catch(() => ({}));
        if (hero.image_url) photos = [{ image_url: hero.image_url, page_url: hero.page_url || backHref, credit: hero.source || 'Wikimedia', license: 'licence on source page' }];
      }

      scenes = story && story.scenes && story.scenes.length ? story.scenes : buildScenes(detail, timeline.events || [], facts);
      uploadedPhotoCount = story && typeof story.uploaded_photos === 'number' ? story.uploaded_photos : 0;
      recordedVoice = story && story.voice ? story.voice : (currentLang !== 'en' ? ui().aiNaturalName : null);
      allRecorded = currentLang === 'en' && Boolean(story && story.voice) && scenes.every((s) => s.audio);

      fillVoiceMenu();
      document.title = `${detail.name}: the story | Virasat Atlas`;
      endLinks(site, (views[detail.name] || {}).has_360, landmark.reconstruction);
      buildDotsAndNote();
      render(0);
      $('stage').hidden = false;
      $('status-box').hidden = true;
      $('begin').focus({ preventScroll: true });

      const firstUrl = ttsUrlFor(scenes[0]);
      if (firstUrl) fetch(firstUrl).catch(() => {});
    } catch (error) {
      $('status').textContent = error.message;
      $('status-back').hidden = false;
    }
  }

  $('begin').addEventListener('click', () => { $('start').hidden = true; setPlaying(true); play(0); });
  $('play').addEventListener('click', () => { if (playing) setPlaying(false); else { setPlaying(true); play(at); } });
  $('next').addEventListener('click', () => { setPlaying(true); play(at + 1); });
  $('prev').addEventListener('click', () => { setPlaying(true); play(Math.max(0, at - 1)); });
  $('replay').addEventListener('click', () => { $('start').hidden = true; setPlaying(true); play(0); });
  $('mute').addEventListener('click', () => {
    muted = !muted;
    $('mute').textContent = muted ? ui().soundOff : ui().soundOn;
    $('mute').setAttribute('aria-pressed', String(muted));
    if (playing) play(at);
  });
  $('full').addEventListener('click', () => {
    const stage = $('stage');
    if (document.fullscreenElement) document.exitFullscreen(); else if (stage.requestFullscreen) stage.requestFullscreen();
  });
  if ($('lang')) {
    $('lang').addEventListener('change', (e) => {
      const next = e.target.value;
      if (window.VirasatI18n && typeof window.VirasatI18n.set === 'function') window.VirasatI18n.set(next);
      loadLanguage(next);
    });
  }
  document.addEventListener('virasat:lang', (e) => {
    const next = e.detail;
    if (next && next !== currentLang && (next === 'en' || next === 'hi' || next === 'gu')) loadLanguage(next);
  });
  document.addEventListener('keydown', (e) => {
    if ($('stage').hidden) return;
    if (e.key === 'Escape') {
      if (document.fullscreenElement && document.exitFullscreen) { document.exitFullscreen().catch(() => {}); return; }
      if (playing) { setPlaying(false); return; }
      $('stage-back')?.focus();
      return;
    }
    if (!$('start').hidden && e.key !== 'Enter') return;
    if (e.target && /^(SELECT|INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
    if (e.key === ' ' || e.key === 'k') { e.preventDefault(); $('play').click(); }
    if (e.key === 'ArrowRight') $('next').click();
    if (e.key === 'ArrowLeft') $('prev').click();
  });
  window.addEventListener('pagehide', stopVoice);
  if (synth) {
    fillVoiceMenu();
    if (synth.onvoiceschanged !== undefined) synth.onvoiceschanged = fillVoiceMenu;
    setTimeout(fillVoiceMenu, 1200);
  }
  $('voice').addEventListener('change', (e) => {
    const val = e.target.value;
    chosen = val === NEURAL_CHOICE ? NEURAL_CHOICE : (voicesForLang(currentLang).find((v) => v.name === val) || NEURAL_CHOICE);
    try { localStorage.setItem(VOICE_KEY_PREFIX + currentLang, val); } catch (_) { /* not remembered */ }
    if (playing) play(at);
  });
  start();
})();
