/* One shared top bar for every page. Plain script, no dependencies. */
(function () {
  var items = [
    ['/index.html', 'Map', ['/', '/index.html']],
    ['/ask.html', 'Ask', ['/ask.html']],
    ['/identify.html', 'Identify', ['/identify.html']],
    ['/tours.html', '360° Tours', ['/tours.html', '/heritage.html']],
    ['/3d.html', '3D', ['/3d.html', '/explore.html', '/model.html', '/reconstruction.html']],
    ['/preserve.html', 'Preserve', ['/preserve.html', '/claim.html', '/accuracy.html']]
  ];
  var path = location.pathname;
  var PALETTE_KEY = 'virasat.palette';
  function savedPalette() {
    try {
      var p = localStorage.getItem(PALETTE_KEY);
      return (p === 'warm' || p === 'classic') ? p : 'classic';
    } catch (_) {
      return 'classic';
    }
  }
  function applyPalette(palette, persist) {
    var next = palette === 'warm' ? 'warm' : 'classic';
    document.documentElement.dataset.palette = next;
    if (persist) {
      try { localStorage.setItem(PALETTE_KEY, next); } catch (_) {}
    }
    var btns = document.querySelectorAll('.palette-switch button[data-palette]');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', btns[i].getAttribute('data-palette') === next ? 'true' : 'false');
    }
  }
  applyPalette(savedPalette(), false);
  window.VirasatPalette = {
    get: function () { return document.documentElement.dataset.palette === 'warm' ? 'warm' : 'classic'; },
    set: function (p) { applyPalette(p, true); }
  };

  function build() {
    if (document.querySelector('.site-nav')) return;
    var activePalette = savedPalette();
    applyPalette(activePalette, false);
    var nav = document.createElement('nav');
    nav.className = 'site-nav';
    nav.setAttribute('aria-label', 'Virasat Atlas');
    var links = '<li class="nav-tour"><button type="button" id="tour-start">Take the tour</button></li>' + items.map(function (it) {
      var current = it[2].indexOf(path) !== -1 ? ' aria-current="page"' : '';
      return '<li class="' + (it[3] || '') + '"><a href="' + it[0] + '"' + current + '>' + it[1] + '</a></li>';
    }).join('') +
      '<li class="nav-help"><a href="/guide.html" aria-label="Demo guide" title="Demo guide"' + (path === '/guide.html' ? ' aria-current="page"' : '') + '>?</a></li>';
    var paletteHtml = '<li class="nav-palette" data-no-i18n>' +
      '<div class="palette-switch" role="group" aria-label="Color palette">' +
        '<button type="button" data-palette="classic" aria-pressed="' + (activePalette === 'classic' ? 'true' : 'false') + '" title="Sandstone daylight palette">Sandstone</button>' +
        '<button type="button" data-palette="warm" aria-pressed="' + (activePalette === 'warm' ? 'true' : 'false') + '" title="Natural Sage &amp; Clay light palette">Sage</button>' +
      '</div></li>';
    nav.innerHTML = '<a class="nav-brand" href="/index.html?intro=1" title="Home">Virasat Atlas <span lang="hi">विरासत</span></a>' +
      '<button class="nav-toggle" type="button" aria-expanded="false" aria-controls="nav-list">Menu</button>' +
      '<ul id="nav-list">' + links + paletteHtml + '<li class="nav-lang" data-no-i18n><select id="lang-select" aria-label="Language"><option value="en">English</option><option value="hi">हिन्दी</option><option value="gu">ગુજરાતી</option></select></li></ul>';
    document.body.insertBefore(nav, document.body.firstChild);
    document.body.classList.add('has-nav');
    // the full-screen map has no footer; every other page ends with a quiet link to the demo guide
    if (path !== '/' && path !== '/index.html' && !document.querySelector('.site-foot') && path !== '/heritage.html' && path !== '/explore.html') {
      var foot = document.createElement('footer');
      foot.className = 'site-foot';
      foot.innerHTML = '<a href="/guide.html">Demo guide</a> · <a href="/index.html">Back to the map</a>';
      document.body.appendChild(foot);
    }
    var i18nScript = document.createElement('script');
    i18nScript.src = '/i18n.js?v=20261113g';
    document.head.appendChild(i18nScript);
    var tourScript = document.createElement('script');
    tourScript.src = '/tour.js';
    document.head.appendChild(tourScript);
    nav.querySelector('#tour-start').addEventListener('click', function () {
      nav.classList.remove('open');
      if (window.VirasatTour) window.VirasatTour.start(false);
    });
    var paletteBtns = nav.querySelectorAll('.palette-switch button[data-palette]');
    for (var p = 0; p < paletteBtns.length; p++) {
      paletteBtns[p].addEventListener('click', function () {
        applyPalette(this.getAttribute('data-palette'), true);
      });
    }
    // Buttons in a page that start the tour (no inline onclick: the Content-Security-Policy blocks those).
    document.addEventListener('click', function (event) {
      var button = event.target.closest && event.target.closest('[data-start-tour]');
      if (button && window.VirasatTour) window.VirasatTour.start(button.dataset.startTour === 'auto');
      var back = event.target.closest && event.target.closest('[data-back]');
      if (back && document.referrer) {
        try {
          var prev = new URL(document.referrer);
          if (prev.origin === location.origin && prev.pathname !== location.pathname && history.length > 1) {
            event.preventDefault();
            history.back();
          }
        } catch (_) {}
      }
    });
    var toggle = nav.querySelector('.nav-toggle');
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('click', function (e) {
      if (nav.classList.contains('open') && !nav.contains(e.target)) {
        nav.classList.remove('open');
        toggle.setAttribute('aria-expanded', 'false');
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('open')) {
        nav.classList.remove('open');
        toggle.setAttribute('aria-expanded', 'false');
        toggle.focus();
      }
    });
  }
  if (document.body) build(); else document.addEventListener('DOMContentLoaded', build);
})();
