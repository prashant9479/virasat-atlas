(() => {
  'use strict';

  const $ = (id) => document.getElementById(`graph-${id}`);
  const colours = { site: '#2f7d6d', era: '#c9962b', type: '#7a5aa6', state: '#3b6ea8', theme: '#8a8a8a', claim: '#b5452f' };
  let cy = null;
  let lastCounts = null;
  /* "1 state", "2 states": the right form in every language (VirasatI18n.count), with a plain English fallback. */
  function countText(n, key, plural) {
    if (window.VirasatI18n && window.VirasatI18n.count) return window.VirasatI18n.count(n, key);
    return `${n} ${n === 1 ? key : plural}`;
  }
  function drawCounts() {
    if (!lastCounts) return;
    const c = lastCounts;
    $('counts').textContent = [countText(c.site, 'site', 'sites'), countText(c.era, 'period', 'periods'), countText(c.type, 'type', 'types'),
      countText(c.state, 'state', 'states'), countText(c.theme, 'theme', 'themes'), countText(c.claim, 'claim', 'reviewed claims'),
      countText(c.connection, 'connection', 'connections')].join(' · ');
  }
  document.addEventListener('virasat:lang', drawCounts);
  const params = new URLSearchParams(location.search);
  let focusSite = params.get('site');      // ?site=<id> starts focused on one monument and the things it connects to

  function text(tag, value, parent) {
    const node = document.createElement(tag);
    node.textContent = value;
    parent?.append(node);
    return node;
  }

  function showDetails(node) {
    const box = $('details');
    box.replaceChildren();
    const data = node.data();
    text('h2', data.label, box);
    text('p', { site: 'Site', era: 'Period', type: 'Type of site', state: 'State', theme: 'Theme', claim: 'Reviewed claim' }[data.kind], box).className = 'muted';
    if (data.text) text('blockquote', data.text, box);
    if (data.url) {
      const link = text('a', data.kind === 'claim' ? 'Open the evidence record' : 'Open on the map', box);
      link.href = data.url;
      link.className = 'btn outline small';
    }
    const list = text('ul', '', box);
    for (const edge of node.connectedEdges().slice(0, 14)) {
      const other = edge.source().id() === node.id() ? edge.target() : edge.source();
      text('li', `${edge.data('relation')} ${other.data('label')} · ${edge.data('evidence')}`, list);
    }
    if (node.connectedEdges().length > 14) text('li', `…and ${node.connectedEdges().length - 14} more`, list);
  }

  /* Show one monument and its direct neighbours only; "Expand all" brings the rest back. */
  function focusOnSite(id) {
    const node = cy.getElementById(`site:${id}`);
    if (!node.length) { focusSite = null; return false; }
    const keep = node.closedNeighborhood();
    cy.batch(() => { cy.elements().not(keep).addClass('dim'); });
    cy.layout({ name: 'cose', animate: false, nodeRepulsion: 40000, idealEdgeLength: 110, randomize: true, fit: false }).run();
    node.select();
    cy.fit(keep, 60);
    showDetails(node);
    $('expand').hidden = false;
    $('status').textContent = `Showing ${node.data('label')} and what it connects to.`;
    return true;
  }
  function expandAll() {
    focusSite = null;
    cy.elements().removeClass('dim');
    cy.fit(undefined, 30);
    $('expand').hidden = true;
    $('status').textContent = '';
    history.replaceState(null, '', location.pathname + (($('state').value) ? `?state=${encodeURIComponent($('state').value)}` : ''));
  }

  function visible() {
    if (!cy) return;
    const near = $('near').checked, claims = $('claims').checked, themes = $('themes').checked;
    cy.batch(() => {
      cy.nodes().forEach((n) => n.style('display', (n.data('kind') === 'claim' && !claims) || (n.data('kind') === 'theme' && !themes) ? 'none' : 'element'));
      cy.edges().forEach((e) => e.style('display', e.data('evidence') === 'computed from coordinates' && !near ? 'none' : 'element'));
    });
  }

  async function load(state) {
    $('status').textContent = 'Loading the graph…';
    try {
      const response = await fetch(`/api/v1/graph${state ? `?state=${encodeURIComponent(state)}` : ''}`);
      if (!response.ok) throw new Error('The graph could not be loaded.');
      const graph = await response.json();
      const elements = [
        ...graph.nodes.map((n) => ({ data: { ...n } })),
        ...graph.edges.map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target, relation: e.relation, evidence: e.evidence } })),
      ];
      cy?.destroy();
      cy = cytoscape({
        container: $('canvas'), elements, wheelSensitivity: 0.25,
        style: [
          // labels only for the node under the pointer, the selected one, and everything once zoomed in; bigger dots for better connected nodes
          { selector: 'node', style: { 'background-color': (n) => colours[n.data('kind')], label: '', 'font-size': 10, 'text-wrap': 'ellipsis', 'text-max-width': 110, color: '#2b2418', 'text-background-color': '#fbf6ea', 'text-background-opacity': 0.85, 'text-background-padding': 2, width: (n) => Math.min(34, 9 + 3.2 * Math.sqrt(n.degree())), height: (n) => Math.min(34, 9 + 3.2 * Math.sqrt(n.degree())) } },
          { selector: 'node.labelled, node.hover, node:selected', style: { label: 'data(label)' } },
          { selector: '.dim', style: { display: 'none' } },
          { selector: 'node[kind = "site"][?unesco]', style: { 'border-width': 3, 'border-color': '#c9962b' } },
          { selector: 'edge', style: { width: 1, 'line-color': '#a99872', opacity: 0.7, 'curve-style': 'haystack' } },
          { selector: 'edge[evidence = "approved claim"]', style: { width: 3.5, 'line-color': '#b5452f', opacity: 0.9 } },
          { selector: 'edge[evidence = "computed from coordinates"]', style: { 'line-style': 'dashed', 'line-color': '#7a9a8e' } },
          { selector: ':selected', style: { 'overlay-color': '#2b2418', 'overlay-opacity': 0.18 } },
        ],
        layout: { name: 'cose', animate: false, nodeRepulsion: 40000, idealEdgeLength: 90, nodeOverlap: 20, gravity: 0.6, randomize: true },
      });
      cy.on('tap', 'node', (event) => showDetails(event.target));
      cy.on('mouseover', 'node', (event) => event.target.addClass('hover'));
      cy.on('mouseout', 'node', (event) => event.target.removeClass('hover'));
      cy.on('zoom', () => cy.nodes().toggleClass('labelled', cy.zoom() > 1.7));
      visible();
      $('expand').hidden = true;
      if (focusSite) focusOnSite(focusSite);
      const c = graph.counts;
      lastCounts = { ...c, connection: graph.edge_count };
      drawCounts();
      $('status').textContent = '';
    } catch (error) {
      $('status').textContent = error.message;
    }
  }

  async function start() {
    try {
      const meta = await (await fetch('/api/v1/meta')).json();
      for (const item of meta.states || []) $('state').add(new Option(`${item.value} (${item.count})`, item.slug));
    } catch { /* the region list is optional */ }
    // Start on Gujarat like the rest of the app (or the state in the link, or the state of the monument in the link).
    let region = (params.get('state') || '').toLowerCase();
    if (!region && focusSite) {
      try { const s = await (await fetch(`/api/v1/sites/${encodeURIComponent(focusSite)}`)).json(); region = String(s.state || '').toLowerCase().split(/\s+/).join('-'); } catch { /* stay with the default */ }
    }
    if (!region) region = 'gujarat';
    if ([...$('state').options].some((o) => o.value === region)) $('state').value = region; else region = '';
    $('state').addEventListener('change', () => { focusSite = null; load($('state').value); });
    $('expand').addEventListener('click', expandAll);
    for (const id of ['near', 'claims', 'themes']) $(id).addEventListener('change', visible);
    if (!window.cytoscape) { $('status').textContent = 'The graph library could not load. Check your connection.'; return; }
    load(region);
  }

  window.addEventListener('DOMContentLoaded', () => { if (window.cytoscape) start(); else window.addEventListener('load', start); });
})();
