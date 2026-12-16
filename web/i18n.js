/* Page language for wintrymichi.ch. index.html is written in English; every element with a data-i18n key gets its
   text from i18n/<lang>.json. The language is, in this order: ?lang=xx in the address, the visitor's earlier choice
   in the picker (localStorage), the browser's languages (the system language), English. A key missing from a
   language file stays in English. Loaded in the head without defer, so the html class is set before the first paint. */
(function () {
  var LANGS = { en: 'English', it: 'Italiano', de: 'Deutsch', fr: 'Français', es: 'Español', pt: 'Português', pl: 'Polski', ru: 'Русский', uk: 'Українська' };
  var VERSION = '3.1.2-6';
  var KEY = 'mng-lang';
  var root = document.documentElement;

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function store(l) {
    try { localStorage.setItem(KEY, l); } catch (e) {}
  }
  function pick() {
    var q = /[?&]lang=([a-z]{2})/i.exec(location.search);
    if (q && LANGS[q[1].toLowerCase()]) { store(q[1].toLowerCase()); return q[1].toLowerCase(); }
    var s = stored();
    if (s && LANGS[s]) return s;
    var list = navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || 'en'];
    for (var i = 0; i < list.length; i++) {
      var c = String(list[i] || '').toLowerCase().slice(0, 2);
      if (LANGS[c]) return c;
    }
    return 'en';
  }

  var lang = pick();
  root.lang = lang;
  var dict = null, ready = false, applied = false;

  function reveal() { root.classList.remove('i18n-wait'); }
  function apply() {
    if (applied || !dict || !ready) return;
    applied = true;
    var els = document.querySelectorAll('[data-i18n]');
    for (var i = 0; i < els.length; i++) {
      var v = dict[els[i].getAttribute('data-i18n')];
      if (v != null) els[i].innerHTML = v;
    }
    if (dict['meta.title']) document.title = dict['meta.title'];
    var d = document.querySelector('meta[name="description"]');
    if (d && dict['meta.description']) d.setAttribute('content', dict['meta.description']);
    var h = document.querySelector('.hero > img');
    if (h && dict['hero.alt']) h.alt = dict['hero.alt'];
    reveal();
  }
  function picker() {
    var sel = document.getElementById('lang');
    if (!sel) return;
    for (var l in LANGS) {
      var o = document.createElement('option');
      o.value = l; o.textContent = LANGS[l]; o.selected = l === lang;
      sel.appendChild(o);
    }
    sel.addEventListener('change', function () {
      store(sel.value);
      var u = location.href.replace(/([?&])lang=[a-z]{2}&?/i, '$1').replace(/[?&]$/, '');
      if (u === location.href) location.reload(); else location.href = u;
    });
  }

  document.addEventListener('DOMContentLoaded', function () { ready = true; picker(); apply(); });
  if (lang === 'en') return;
  root.classList.add('i18n-wait');
  setTimeout(reveal, 2500);
  fetch('i18n/' + lang + '.json?v=' + VERSION)
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (d) { dict = d; apply(); })
    .catch(reveal);
})();
