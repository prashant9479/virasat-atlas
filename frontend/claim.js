(() => {
  'use strict';

  const $ = (id) => document.getElementById(`claim-${id}`);
  const status = $('status');
  const id = new URLSearchParams(location.search).get('id');
  if (!id) {
    status.textContent = 'Choose an approved result from the atlas search.';
    return;
  }
  const labels = { page: 'Page', image: 'Image', slide: 'Slide', section: 'Document section' };

  /* Proof trail: the original page with the exact line or lines the fact was quoted from, highlighted. */
  function loadProof(claim) {
    fetch(`/api/v1/claims/${encodeURIComponent(claim.id)}/proof`, { cache: 'no-store' })
      .then((response) => (response.ok ? response.json() : null))
      .then((proof) => {
        if (!proof) return;
        // a short record: which document, which page, how it was read, its licence and when a person approved it
        const rows = [];
        if (proof.document) rows.push(['Document', proof.document + (proof.source ? ` (${proof.source})` : '')]);
        rows.push([labels[proof.unit_kind] || 'Page', String(proof.unit_number)]);
        if (proof.read_by === 'pdf_text') rows.push(['How it was read', 'From the text printed in the PDF, exactly as written']);
        else if (proof.read_by === 'ocr') rows.push(['How it was read', proof.line_confidence != null ? `Text recognition (OCR), this line read with ${proof.line_confidence}% confidence` : 'Text recognition (OCR)']);
        if (proof.rights) rows.push(['Licence', proof.rights]);
        if (proof.approved_at) rows.push(['Approved', `By a researcher on ${new Date(proof.approved_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })}`]);
        $('proof-facts').replaceChildren(...rows.flatMap(([k, v]) => [
          Object.assign(document.createElement('dt'), { textContent: k }), Object.assign(document.createElement('dd'), { textContent: v })]));
        if (proof.quote) {
          $('quote').textContent = proof.quote; $('quote').hidden = false;
          const sw = window.VirasatScript && window.VirasatScript.button($('quote'));
          if (sw) $('quote').after(sw);
        }
        if (proof.needs_translation) {
          // arrives after the page is already on screen
          fetch(`/api/v1/claims/${encodeURIComponent(claim.id)}/translation`, { cache: 'no-store' })
            .then((r) => (r.ok ? r.json() : {}))
            .then((t) => {
              if (!t.translation) return;
              $('translation').replaceChildren(Object.assign(document.createElement('strong'), { textContent: 'Translated: ' }), t.translation);
              $('translation').hidden = false;
            }).catch(() => {});
        }
        if (!proof.public_original) {
          $('page-frame').hidden = true;
          $('proof-note').textContent = 'The original of this source is private, so only the approved wording is shown.';
          $('proof').hidden = false;
          return;
        }
        if (!proof.page_url) {
          $('page-frame').hidden = true;
          $('proof-note').textContent = 'This kind of source has no page image. Download the original to read it.';
          $('proof').hidden = false;
          return;
        }
        const box = $('page-box'), img = $('page');
        img.alt = `${labels[proof.unit_kind] || 'Page'} ${proof.unit_number} of the original source`;
        // Crop the view to the written part of the page (plus a margin), so a short page is not mostly blank paper.
        const crop = $('page-crop'), sheet = $('page-box'), fullBtn = $('page-full');
        const marks = proof.highlight.flatMap(([, top, , height]) => [top, top + height]);
        const area = proof.text_area || (marks.length ? [Math.min(...marks), Math.max(...marks)] : null);
        let full = !area;
        const view = area ? [Math.max(0, area[0] - 0.04), Math.min(1, area[1] + 0.05)] : [0, 1];
        function fit() {
          const height = img.clientHeight;
          if (!height) return;
          if (full) { crop.style.height = ''; sheet.style.marginTop = ''; return; }
          crop.style.height = `${(view[1] - view[0]) * height}px`;
          sheet.style.marginTop = `${-view[0] * height}px`;
        }
        if (area && view[1] - view[0] < 0.9) {
          fullBtn.hidden = false;
          fullBtn.addEventListener('click', () => {
            full = !full;
            fullBtn.textContent = full ? 'Show only the written part' : 'Show the full page';
            fit();
          });
        } else full = true;
        window.addEventListener('resize', fit);
        img.addEventListener('load', fit);
        img.addEventListener('load', () => {
          // the boxes are fractions of the page, so they sit in the right place at any size
          // a little room around the printed words, so the mark frames the line instead of cutting through it
          const padX = 0.008, padY = 0.006;
          for (const [left, top, width, height] of proof.highlight) {
            const mark = document.createElement('span');
            mark.className = 'proof-mark';
            mark.style.left = `${Math.max(0, left - padX) * 100}%`; mark.style.top = `${Math.max(0, top - padY) * 100}%`;
            mark.style.width = `${(width + 2 * padX) * 100}%`; mark.style.height = `${(height + 2 * padY) * 100}%`;
            box.append(mark);
          }
          const first = box.querySelector('.proof-mark');
          if (first) first.scrollIntoView({ block: 'center', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
        }, { once: true });
        img.addEventListener('error', () => { $('page-frame').hidden = true; $('proof-note').textContent = 'The page image could not be loaded.'; }, { once: true });
        img.src = proof.page_url;
        $('proof-note').textContent = proof.highlight.length
          ? 'The highlighted line is where the quoted words appear on the original page.'
          : 'The quoted words could not be located on this page with confidence, so nothing is highlighted. Read the page to check them.';
        $('proof').hidden = false;
      })
      .catch(() => { /* the claim still shows without its page */ });
  }
  fetch(`/api/v1/claims/${encodeURIComponent(id)}`, { cache: 'no-store' })
    .then((response) => {
      if (!response.ok) throw new Error('This approved record is unavailable.');
      return response.json();
    })
    .then((claim) => {
      const siteLink = document.createElement('a');
      siteLink.href = `/index.html?site=${encodeURIComponent(claim.site_id)}`;
      siteLink.textContent = claim.site_name;
      $('site').replaceChildren(siteLink);
      $('text').textContent = claim.statement;
      const classifications = { source_fact: 'Stated in the source', interpretation: 'Interpretation', uncertain: 'Uncertain / needs verification' };
      $('classification').textContent = `${claim.field_kind} · ${classifications[claim.classification] || 'Uncertain'}`;
      $('source').textContent = [
        `${labels[claim.unit_kind]} ${claim.unit_number}`, claim.source, claim.rights,
      ].filter(Boolean).join(' · ');
      $('excerpt').hidden = !claim.excerpt;
      $('excerpt').textContent = claim.excerpt || '';
      $('original').hidden = !claim.original_url;
      if (claim.original_url) $('original').href = claim.original_url;
      const params = new URLSearchParams({ site: claim.site_id });
      $('map').href = `/index.html?${params}`;
      if (claim.feature) {
        params.set('feature', claim.feature);
        $('explore').href = `/explore.html?${params}`;
        $('explore').hidden = false;
      }
      $('record').hidden = false;
      status.textContent = '';
      loadProof(claim);
    })
    .catch((error) => { status.textContent = error.message; });
})();
