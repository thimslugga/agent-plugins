/*!
 * waypoint.js v0.3.0 | MIT License
 * Behaviour for waypoint.css. No dependencies.
 *
 * Load it in <head> without defer so the saved theme applies before first paint:
 *   <script src="waypoint.js"></script>
 *
 * Everything is wired through markup:
 *   [data-wp-theme-toggle]     button that switches light / dark
 *   [data-wp-sidebar-open]     button that opens the .sidebar drawer
 *   [data-wp-sidebar-close]    button that closes it
 *   [data-wp-nav-auto]         container whose .nav-link for this URL gets aria-current
 *   [data-wp-search]           button that opens search (also Ctrl/Cmd+K and /)
 *   [data-wp-toc]              element filled with an "On this page" list
 *   .toc-link                  highlighted as you scroll
 *   .progress-bar              reading progress
 *   pre                        gets a Copy button (opt out: data-wp-no-copy)
 *
 * Add data-wp-manual to <html> to stop auto-init and call Waypoint.init() yourself.
 */
(function (root, factory) {
  'use strict';
  var api = factory(root);
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  } else {
    root.Waypoint = api;
  }
})(typeof window !== 'undefined' ? window : globalThis, function (win) {
  'use strict';

  const VERSION = '0.3.0';
  const STORE_KEY = 'wp-theme';
  const SPY_OFFSET = 100; // px from the top where a heading counts as "current"
  const doc = win.document;

  /* ---------------------------------------------------------------- *
   * Pure helpers (no DOM). Exposed as Waypoint.util and unit tested.
   * ---------------------------------------------------------------- */

  /** Turn heading text into an id. Pass a Set to keep ids unique. */
  function slugify(text, used) {
    const base =
      String(text)
        .toLowerCase()
        .normalize('NFKD')
        .replace(/[̀-ͯ]/g, '')
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '') || 'section';
    if (!used) return base;
    let slug = base;
    let n = 2;
    while (used.has(slug)) slug = base + '-' + n++;
    used.add(slug);
    return slug;
  }

  /** 'light' | 'dark' | anything else (treated as auto) -> 'light' | 'dark'. */
  function resolveTheme(pref, osDark) {
    if (pref === 'light' || pref === 'dark') return pref;
    return osDark ? 'dark' : 'light';
  }

  /** Fraction of the page read, clamped to 0..1. */
  function readingProgress(scrollTop, scrollHeight, clientHeight) {
    const max = scrollHeight - clientHeight;
    if (max <= 0) return 0;
    return Math.min(1, Math.max(0, scrollTop / max));
  }

  /**
   * Filter and rank [{title, url, group?, text?}] for a query.
   * Every word must match somewhere; title matches rank highest.
   */
  function searchIndex(index, query, limit) {
    const terms = String(query).toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    const scored = [];
    index.forEach(function (item, i) {
      const title = String(item.title || '').toLowerCase();
      const hay = title + ' ' + String(item.group || '').toLowerCase() + ' ' + String(item.text || '').toLowerCase();
      let score = 0;
      for (const t of terms) {
        if (!hay.includes(t)) return;
        score += title.startsWith(t) ? 3 : title.includes(t) ? 2 : 1;
      }
      scored.push({ item: item, score: score, i: i });
    });
    scored.sort(function (a, b) { return b.score - a.score || a.i - b.i; });
    return scored.slice(0, limit || 8).map(function (s) { return s.item; });
  }

  /** Index of the last heading whose top is at or above the offset, else -1. */
  function activeHeading(tops, offset) {
    let idx = -1;
    for (let i = 0; i < tops.length; i++) {
      if (tops[i] <= offset) idx = i;
      else break;
    }
    return idx;
  }

  /* ---------------------------------------------------------------- *
   * DOM helpers
   * ---------------------------------------------------------------- */

  const $ = function (sel, ctx) { return (ctx || doc).querySelector(sel); };
  const $$ = function (sel, ctx) { return Array.from((ctx || doc).querySelectorAll(sel)); };

  function el(tag, attrs, text) {
    const node = doc.createElement(tag);
    for (const k in attrs || {}) node.setAttribute(k, attrs[k]);
    if (text != null) node.textContent = text;
    return node;
  }

  function isTyping(target) {
    return !!target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
  }

  /* ---------------------------------------------------------------- *
   * Theme
   * ---------------------------------------------------------------- */

  const store = {
    get: function () {
      try { return win.localStorage.getItem(STORE_KEY); } catch (e) { return null; }
    },
    set: function (value) {
      try {
        if (value == null) win.localStorage.removeItem(STORE_KEY);
        else win.localStorage.setItem(STORE_KEY, value);
      } catch (e) { /* private mode or storage blocked: theme lasts for this page only */ }
    },
  };

  let themePref = 'auto';

  function osDark() {
    return !!win.matchMedia && win.matchMedia('(prefers-color-scheme: dark)').matches;
  }

  function currentTheme() {
    return resolveTheme(themePref, osDark());
  }

  function applyTheme() {
    if (!doc) return;
    const theme = currentTheme();
    doc.documentElement.dataset.theme = theme;
    $$('[data-wp-theme-toggle]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', String(theme === 'dark'));
    });
    doc.dispatchEvent(new win.CustomEvent('wp:theme', { detail: { theme: theme, pref: themePref } }));
  }

  /** pref: 'light' | 'dark' | 'auto'. 'auto' forgets the saved choice. */
  function setTheme(pref) {
    themePref = pref === 'light' || pref === 'dark' ? pref : 'auto';
    store.set(themePref === 'auto' ? null : themePref);
    applyTheme();
  }

  function toggleTheme() {
    setTheme(currentTheme() === 'dark' ? 'light' : 'dark');
  }

  function initTheme() {
    $$('[data-wp-theme-toggle]').forEach(function (btn) {
      btn.addEventListener('click', toggleTheme);
    });
    if (win.matchMedia) {
      win.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {
        if (themePref === 'auto') applyTheme();
      });
    }
    applyTheme();
  }

  /* ---------------------------------------------------------------- *
   * Sidebar drawer
   * ---------------------------------------------------------------- */

  let sidebarEl = null;
  let sidebarReturnFocus = null;

  function setSidebar(open) {
    if (!sidebarEl || sidebarEl.classList.contains('is-open') === open) return;
    sidebarEl.classList.toggle('is-open', open);
    $$('[data-wp-sidebar-open]').forEach(function (btn) {
      btn.setAttribute('aria-expanded', String(open));
    });
    if (open) {
      sidebarReturnFocus = doc.activeElement;
      const first = $('a, button, summary', sidebarEl);
      if (first) first.focus();
    } else if (sidebarReturnFocus && sidebarReturnFocus.focus) {
      sidebarReturnFocus.focus();
    }
  }

  function initSidebar() {
    sidebarEl = $('[data-wp-sidebar]') || $('.sidebar');
    if (!sidebarEl) return;
    $$('[data-wp-sidebar-open]').forEach(function (btn) {
      btn.setAttribute('aria-expanded', 'false');
      btn.addEventListener('click', function () { setSidebar(true); });
    });
    $$('[data-wp-sidebar-close], .sidebar-backdrop').forEach(function (node) {
      node.addEventListener('click', function () { setSidebar(false); });
    });
    sidebarEl.addEventListener('click', function (e) {
      if (e.target.closest('.nav-link')) setSidebar(false);
    });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') setSidebar(false);
    });
  }

  /** Mark the .nav-link that points at this page and open its group. */
  function initNavAuto() {
    $$('[data-wp-nav-auto] .nav-link').forEach(function (link) {
      const href = link.getAttribute('href') || '';
      if (!href || href.charAt(0) === '#') return;
      let path;
      try { path = new win.URL(link.href).pathname; } catch (e) { return; }
      if (path !== win.location.pathname) return;
      link.setAttribute('aria-current', 'page');
      const group = link.closest('details');
      if (group) group.open = true;
    });
  }

  /* ---------------------------------------------------------------- *
   * Search
   * ---------------------------------------------------------------- */

  const search = { dialog: null, input: null, list: null, empty: null, index: null, hits: [], active: 0, source: '' };

  function navIndex() {
    return $$('.sidebar .nav-link').map(function (link) {
      const group = link.closest('details');
      const summary = group && $('summary', group);
      const groupName = summary
        ? Array.from(summary.childNodes)
            .filter(function (n) { return n.nodeType === 3; })
            .map(function (n) { return n.textContent; })
            .join('')
            .trim()
        : '';
      return { title: link.textContent.trim(), url: link.getAttribute('href') || '#', group: groupName };
    });
  }

  function buildSearch() {
    const dialog = el('dialog', { class: 'modal search', 'aria-label': 'Search' });
    const input = el('input', {
      class: 'search-input',
      type: 'search',
      placeholder: 'Search…',
      autocomplete: 'off',
      spellcheck: 'false',
      'aria-label': 'Search',
      'aria-controls': 'wp-search-results',
    });
    const list = el('ul', { class: 'search-results', id: 'wp-search-results', role: 'listbox' });
    const empty = el('p', { class: 'search-empty' });
    const foot = el('div', { class: 'search-foot' });
    [['↑↓', ' move'], ['↵', ' open'], ['esc', ' close']].forEach(function (pair) {
      const span = el('span');
      span.append(el('kbd', null, pair[0]), pair[1]);
      foot.append(span);
    });
    dialog.append(input, list, empty, foot);
    doc.body.append(dialog);

    input.addEventListener('input', renderSearch);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        moveSearch(e.key === 'ArrowDown' ? 1 : -1);
      } else if (e.key === 'Enter') {
        const link = search.list.children[search.active];
        if (link) link.firstChild.click();
      }
    });
    // A click on the backdrop lands on the <dialog> itself.
    dialog.addEventListener('click', function (e) { if (e.target === dialog) dialog.close(); });
    list.addEventListener('click', function (e) { if (e.target.closest('a')) dialog.close(); });

    search.dialog = dialog;
    search.input = input;
    search.list = list;
    search.empty = empty;
  }

  function moveSearch(step) {
    const items = search.list.children;
    if (!items.length) return;
    search.active = (search.active + step + items.length) % items.length;
    Array.from(items).forEach(function (li, i) {
      const on = i === search.active;
      li.firstChild.setAttribute('aria-selected', String(on));
      if (on) li.firstChild.scrollIntoView({ block: 'nearest' });
    });
  }

  function renderSearch() {
    const query = search.input.value.trim();
    const index = search.index || [];
    search.hits = searchIndex(index, query, 8);
    search.active = 0;
    search.list.replaceChildren();
    search.hits.forEach(function (hit, i) {
      const li = el('li', { role: 'presentation' });
      const a = el('a', { class: 'search-hit', href: hit.url, role: 'option', 'aria-selected': String(i === 0) });
      if (hit.group) a.append(el('span', { class: 'search-hit-group' }, hit.group));
      a.append(el('span', { class: 'search-hit-title' }, hit.title));
      if (hit.text) a.append(el('span', { class: 'search-hit-text' }, hit.text));
      li.append(a);
      search.list.append(li);
    });
    search.empty.hidden = search.hits.length > 0;
    search.empty.textContent = query
      ? 'Nothing matches “' + query + '”.'
      : 'Type to search ' + index.length + ' pages.';
  }

  function loadSearchIndex() {
    if (search.index) return Promise.resolve();
    if (!search.source || !win.fetch) {
      search.index = navIndex();
      return Promise.resolve();
    }
    return win
      .fetch(search.source)
      .then(function (res) { return res.ok ? res.json() : Promise.reject(new Error(String(res.status))); })
      .then(function (data) { search.index = Array.isArray(data) ? data : navIndex(); })
      .catch(function () { search.index = navIndex(); });
  }

  function openSearch() {
    if (!doc) return;
    if (!search.dialog) buildSearch();
    if (search.dialog.open) return;
    search.input.value = '';
    search.dialog.showModal();
    search.input.focus();
    loadSearchIndex().then(renderSearch);
  }

  function closeSearch() {
    if (search.dialog && search.dialog.open) search.dialog.close();
  }

  function initSearch() {
    const triggers = $$('[data-wp-search]');
    const withSource = triggers.find(function (t) { return t.getAttribute('data-wp-search'); });
    if (withSource) search.source = withSource.getAttribute('data-wp-search');
    triggers.forEach(function (t) { t.addEventListener('click', openSearch); });
    if (!triggers.length) return;
    doc.addEventListener('keydown', function (e) {
      const combo = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k';
      const slash = e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !isTyping(e.target);
      if (combo || slash) {
        e.preventDefault();
        openSearch();
      }
    });
  }

  /* ---------------------------------------------------------------- *
   * Table of contents, scroll spy, reading progress
   * ---------------------------------------------------------------- */

  function initToc() {
    $$('[data-wp-toc]').forEach(function (box) {
      const source = $(box.getAttribute('data-wp-toc') || '.prose');
      const headings = source ? $$('h2, h3', source) : [];
      if (headings.length < 2) {
        box.hidden = true;
        return;
      }
      const used = new Set($$('[id]').map(function (n) { return n.id; }));
      box.append(el('p', { class: 'eyebrow faint toc-title' }, box.getAttribute('data-wp-toc-title') || 'On this page'));
      const nav = el('nav', { 'aria-label': 'On this page' });
      headings.forEach(function (h) {
        if (!h.id) h.id = slugify(h.textContent, used);
        nav.append(el('a', { class: h.tagName === 'H3' ? 'toc-link sub' : 'toc-link', href: '#' + h.id }, h.textContent.trim()));
      });
      box.append(nav);
    });
  }

  function initScroll() {
    const bars = $$('.progress-bar');
    const pairs = $$('.toc-link[href^="#"]')
      .map(function (link) {
        return { link: link, target: doc.getElementById(decodeURIComponent(link.getAttribute('href').slice(1))) };
      })
      .filter(function (p) { return p.target; });
    if (!bars.length && !pairs.length) return;

    let queued = false;
    function update() {
      queued = false;
      const root = doc.documentElement;
      const p = readingProgress(win.scrollY, root.scrollHeight, win.innerHeight);
      bars.forEach(function (bar) { bar.style.setProperty('--wp-progress', p.toFixed(4)); });
      if (!pairs.length) return;
      let idx = activeHeading(pairs.map(function (x) { return x.target.getBoundingClientRect().top; }), SPY_OFFSET);
      if (p >= 0.999) idx = pairs.length - 1; // bottom of page: last section wins
      pairs.forEach(function (x, i) {
        if (i === idx) x.link.setAttribute('aria-current', 'true');
        else x.link.removeAttribute('aria-current');
      });
    }
    function onScroll() {
      if (queued) return;
      queued = true;
      win.requestAnimationFrame(update);
    }
    win.addEventListener('scroll', onScroll, { passive: true });
    win.addEventListener('resize', onScroll, { passive: true });
    update();
  }

  /* ---------------------------------------------------------------- *
   * Copy buttons on code blocks
   * ---------------------------------------------------------------- */

  function initCopy() {
    $$('pre:not([data-wp-no-copy])').forEach(function (pre) {
      if (pre.parentElement.classList.contains('code-block')) return;
      const wrap = el('div', { class: 'code-block' });
      pre.replaceWith(wrap);
      const btn = el('button', { class: 'copy-btn', type: 'button', 'aria-label': 'Copy code' }, 'Copy');
      wrap.append(pre, btn);
      btn.addEventListener('click', function () {
        const done = function (label) {
          btn.textContent = label;
          btn.classList.add('is-done');
          win.setTimeout(function () {
            btn.textContent = 'Copy';
            btn.classList.remove('is-done');
          }, 1600);
        };
        const fallback = function () {
          // No clipboard permission (for example file://): select the code instead.
          const range = doc.createRange();
          range.selectNodeContents(pre);
          const sel = win.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
          done('Press Ctrl+C');
        };
        if (win.navigator.clipboard && win.navigator.clipboard.writeText) {
          win.navigator.clipboard.writeText(pre.innerText).then(function () { done('Copied'); }, fallback);
        } else {
          fallback();
        }
      });
    });
  }

  /* ---------------------------------------------------------------- *
   * Boot
   * ---------------------------------------------------------------- */

  let started = false;

  function init() {
    if (!doc || started) return;
    started = true;
    initTheme();
    initSidebar();
    initNavAuto();
    initSearch();
    initToc();
    initScroll();
    initCopy();
  }

  if (doc) {
    // Apply the saved theme right away so there is no flash of the wrong one.
    const saved = store.get();
    themePref = saved === 'light' || saved === 'dark' ? saved : 'auto';
    doc.documentElement.dataset.theme = currentTheme();

    if (!doc.documentElement.hasAttribute('data-wp-manual')) {
      if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', init);
      else init();
    }
  }

  return {
    version: VERSION,
    init: init,
    theme: {
      get: function () { return { theme: currentTheme(), pref: themePref }; },
      set: setTheme,
      toggle: toggleTheme,
    },
    sidebar: {
      open: function () { setSidebar(true); },
      close: function () { setSidebar(false); },
    },
    search: {
      open: openSearch,
      close: closeSearch,
      /** Replace the index: [{ title, url, group?, text? }] */
      setIndex: function (items) { search.index = Array.isArray(items) ? items : null; },
    },
    util: {
      slugify: slugify,
      resolveTheme: resolveTheme,
      readingProgress: readingProgress,
      searchIndex: searchIndex,
      activeHeading: activeHeading,
    },
  };
});
