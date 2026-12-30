/* Page language for wintrymichi.ch. Every page is written in English; every element with a data-i18n key gets its
   text from i18n/<lang>.json. The language is, in this order: ?lang=xx in the address, the visitor's earlier choice
   in the picker (localStorage), the browser's languages (the system language), English. A key missing from a
   language file stays in English. A page's title and description come from meta.<page>.title / .description, <page>
   being the html element's data-page (meta.title / meta.description on the home page). With ?lang=xx in the address
   the canonical link names that address, as the page's hreflang links list it. Loaded in the head without defer, so the html class is set before the first paint. */
(function () {
  var LANGS = { en: 'English', it: 'Italiano', de: 'Deutsch', fr: 'Français', es: 'Español', pt: 'Português', pl: 'Polski', ru: 'Русский', uk: 'Українська' };
  var VERSION = '3.7-3';
  var KEY = 'mng-lang';
  var root = document.documentElement;
  var fromQuery = false;

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function store(l) {
    try { localStorage.setItem(KEY, l); } catch (e) {}
  }
  function pick() {
    var q = /[?&]lang=([a-z]{2})/i.exec(location.search);
    if (q && LANGS[q[1].toLowerCase()]) { fromQuery = true; store(q[1].toLowerCase()); return q[1].toLowerCase(); }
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
    var page = root.getAttribute('data-page');
    var pre = page && page !== 'home' ? 'meta.' + page + '.' : 'meta.';
    if (dict[pre + 'title']) document.title = dict[pre + 'title'];
    var d = document.querySelector('meta[name="description"]');
    if (d && dict[pre + 'description']) d.setAttribute('content', dict[pre + 'description']);
    var c = document.querySelector('link[rel="canonical"]');
    if (c && fromQuery && document.querySelector('link[hreflang="' + lang + '"]')) c.href = c.href.split('?')[0] + '?lang=' + lang;
    var h = document.querySelector('.hero > img');
    if (h && dict['hero.alt']) h.alt = dict['hero.alt'];
    reveal();
  }
  function picker() {
    var all = document.querySelectorAll('select.lang');
    for (var i = 0; i < all.length; i++) fill(all[i]);
  }
  function fill(sel) {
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

  /* Phones and narrow windows (style.css, up to 900 px): the pages, the language and the social links open from a button in the
     bar. Without this script the pages stay a row that scrolls sideways. */
  var MENU = { de: 'Menü', es: 'Menú', ru: 'Меню', uk: 'Меню' };
  root.classList.add('has-menu');
  function menu() {
    var bar = document.querySelector('.bar'), nav = bar && bar.querySelector('nav.pages'), tools = bar && bar.querySelector('.tools');
    if (!nav || !tools) return;
    var b = document.createElement('button'), foot = document.createElement('div'), sel = tools.querySelector('select.lang');
    b.type = 'button'; b.className = 'menu'; b.setAttribute('aria-label', MENU[lang] || 'Menu');
    nav.id = 'pages'; b.setAttribute('aria-controls', 'pages');
    foot.className = 'menu-foot';
    [].forEach.call(tools.querySelectorAll('a.ig, a.dc'), function (a) { foot.appendChild(a.cloneNode(true)); });
    if (sel) { sel = sel.cloneNode(false); sel.removeAttribute('id'); foot.appendChild(sel); }
    nav.appendChild(foot); tools.appendChild(b);
    function open(on) { root.classList.toggle('menu-open', on); b.setAttribute('aria-expanded', on); }
    open(false);
    b.addEventListener('click', function () { open(!root.classList.contains('menu-open')); });
    nav.addEventListener('click', function (e) { if (e.target.closest('a')) open(false); });
    document.addEventListener('click', function (e) { if (!bar.contains(e.target)) open(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && root.classList.contains('menu-open')) { open(false); b.focus(); } });
  }

  document.addEventListener('DOMContentLoaded', function () { ready = true; menu(); picker(); apply(); });
  if (lang === 'en') return;
  root.classList.add('i18n-wait');
  setTimeout(reveal, 2500);
  fetch('i18n/' + lang + '.json?v=' + VERSION)
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (d) { dict = d; apply(); })
    .catch(reveal);
})();

/* Platform: on a Mac the html element gets the class is-mac (style.css shows .only-mac and hides .not-mac), and the
   download page moves its Mac guide (#mac) to the top. iPads also say "Mac" but have a touch screen: not counted.
   Buttons with data-copy copy the text of the element with that id. */
(function () {
  var root = document.documentElement;
  var p = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '';
  var mac = /mac/i.test(p) && !(navigator.maxTouchPoints > 1);
  if (mac) root.classList.add('is-mac');
  document.addEventListener('DOMContentLoaded', function () {
    var guide = document.getElementById('mac'), top = document.getElementById('platforms');
    if (mac && guide && top) top.parentNode.insertBefore(guide, top.nextSibling);
    var bs = document.querySelectorAll('[data-copy]');
    for (var i = 0; i < bs.length; i++) bs[i].addEventListener('click', function (e) {
      var b = e.currentTarget, t = document.getElementById(b.getAttribute('data-copy'));
      if (!t || !navigator.clipboard) return;
      navigator.clipboard.writeText(t.textContent).then(function () {
        b.classList.add('done');
        setTimeout(function () { b.classList.remove('done'); }, 2000);
      });
    });
  });
})();
