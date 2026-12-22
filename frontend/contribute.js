/* "Help build a 3D model": visitors offer photos of a place. They stay private until a researcher approves them.
   window.VirasatContribute.build(siteId, name, counts) returns the section element. */
(function () {
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }

  function build(siteId, name, counts) {
    var section = el('section', 'contribute');
    section.setAttribute('aria-label', 'Help build a 3D model of ' + name);
    var empty = !counts.approved && !counts.pending;     // nothing collected yet: one quiet line, no empty progress bar
    if (!empty) section.append(el('h3', null, 'Help build a 3D model'));

    var bar = el('progress'); bar.max = counts.goal; bar.value = Math.min(counts.approved, counts.goal);
    bar.setAttribute('aria-label', 'Photos collected for ' + name);
    var line = el('p', 'muted');
    function showCount(c) {
      bar.max = c.goal; bar.value = Math.min(c.approved, c.goal);
      line.textContent = c.approved + ' of ' + c.goal + (c.goal === 1 ? ' photo' : ' photos') + ' collected' + (c.pending ? ' (' + c.pending + ' waiting for review)' : '') + '.';
    }
    showCount(counts);
    var intro = el('p', null, 'Photos of ' + name + ' from many sides can be turned into a real 3D model. About ' + counts.goal + ' good photos are needed.');
    if (!empty) section.append(intro, bar, line);

    var details = el('details', 'contribute-form');
    details.append(el('summary', null, empty ? 'Help build a 3D model of this place, add your photos' : 'Add your photos'));
    if (empty) { section.classList.add('compact'); details.append(intro); }
    var tips = el('p', 'muted', 'Walk around the building and take a photo every few steps, so each photo overlaps the last. Use outside views in daylight, without people in front.');
    var form = el('form');
    var file = el('input'); file.type = 'file'; file.accept = 'image/jpeg,image/png,image/webp'; file.multiple = true; file.required = true;
    var fileLabel = el('label', 'field', 'Photos (JPEG, PNG or WebP, up to 8 MB each)'); fileLabel.append(file);
    var who = el('input'); who.type = 'text'; who.maxLength = 80; who.placeholder = 'Name to credit (optional)';
    var whoLabel = el('label', 'field', 'Your name'); whoLabel.append(who);
    var rights = el('input'); rights.type = 'checkbox'; rights.required = true;
    var rightsLabel = el('label', 'check');
    rightsLabel.append(rights, ' I took these photos and I share them under the CC BY-SA 4.0 licence. They may be used to build a public 3D model, and my name, if given, will be credited. Location data is removed from the photo.');
    var send = el('button', 'btn primary small', 'Send photos'); send.type = 'submit';
    var status = el('p', null); status.setAttribute('role', 'status'); status.setAttribute('aria-live', 'polite');
    form.append(fileLabel, whoLabel, rightsLabel, send, status);
    details.append(tips, form);
    section.append(details);

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var files = Array.prototype.slice.call(file.files);
      if (!files.length) return;
      send.disabled = true;
      var done = 0, failed = [];
      (function next(i) {
        if (i >= files.length) {
          if (empty && done) { line.hidden = false; }
          status.textContent = done + ' of ' + files.length + (files.length === 1 ? ' photo' : ' photos') + ' sent. Thank you! A researcher will check them before use.' +
            (failed.length ? ' Not sent: ' + failed.join(' ') : '');
          send.disabled = false; if (done) { file.value = ''; }
          fetch('/api/v1/sites/' + encodeURIComponent(siteId) + '/contributions/count', { cache: 'no-store' })
            .then(function (r) { return r.json(); }).then(showCount).catch(function () {});
          return;
        }
        status.textContent = 'Sending photo ' + (i + 1) + ' of ' + files.length + '...';
        var data = new FormData();
        data.append('file', files[i]); data.append('rights', rights.checked ? 'true' : 'false'); data.append('name', who.value);
        fetch('/api/v1/sites/' + encodeURIComponent(siteId) + '/contributions', { method: 'POST', body: data })
          .then(function (r) { return r.json().then(function (b) { return { ok: r.ok, body: b }; }); })
          .then(function (res) {
            if (res.ok) done++;
            else failed.push(files[i].name + ': ' + ((res.body.error && res.body.error.message) || res.body.detail || 'could not be sent') + '.');
          })
          .catch(function () { failed.push(files[i].name + ': connection problem.'); })
          .then(function () { next(i + 1); });
      })(0);
    });
    return section;
  }

  window.VirasatContribute = { build: build };
})();
