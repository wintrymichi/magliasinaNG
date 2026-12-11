/* Cookie consent for wintrymichi.ch.
   Nothing from Google is loaded until the visitor chooses. The page head sets Google consent mode to
   "denied" for everything; this script shows the banner, keeps the choice in localStorage and only then
   loads gtag.js (Google Analytics 4) and, with "Accept all", the AdSense script.
   Choices: "all" (statistics + ads), "stats" (statistics only), "none". */
(function () {
  var KEY = 'mng-consent-v1';
  var GA_ID = 'G-9TX18W9YN3';
  var AD_CLIENT = 'ca-pub-6167680812534151';
  var loaded = {};

  function load(src, cross) {
    if (loaded[src]) return;
    loaded[src] = true;
    var s = document.createElement('script');
    s.async = true;
    s.src = src;
    if (cross) s.crossOrigin = 'anonymous';
    document.head.appendChild(s);
  }

  function apply(choice) {
    var stats = choice === 'all' || choice === 'stats';
    var ads = choice === 'all';
    if (typeof gtag === 'function') {
      gtag('consent', 'update', {
        analytics_storage: stats ? 'granted' : 'denied',
        ad_storage: ads ? 'granted' : 'denied',
        ad_user_data: ads ? 'granted' : 'denied',
        ad_personalization: ads ? 'granted' : 'denied'
      });
    }
    if (stats) load('https://www.googletagmanager.com/gtag/js?id=' + GA_ID);
    if (ads) load('https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + AD_CLIENT, true);
  }

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  function save(choice) {
    var before = stored();
    try { localStorage.setItem(KEY, choice); } catch (e) {}
    // Withdrawing a consent given earlier: Google's scripts are already running in this page,
    // so clear their cookies and reload without them.
    if ((before === 'all' && choice !== 'all') || (before === 'stats' && choice === 'none')) {
      document.cookie.split(';').forEach(function (c) {
        var name = c.split('=')[0].trim();
        if (/^(_ga|_gid|_gat|__gads|__gpi|__eoi)/.test(name)) {
          ['', '; domain=' + location.hostname, '; domain=.' + location.hostname.replace(/^www\./, '')].forEach(function (d) {
            document.cookie = name + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
          });
        }
      });
      location.reload();
      return;
    }
    apply(choice);
  }

  function banner() {
    var old = document.getElementById('consent');
    if (old) old.remove();
    var box = document.createElement('div');
    box.id = 'consent';
    box.className = 'consent';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', 'Cookie settings');
    box.innerHTML =
      '<h2>Cookies</h2>' +
      '<p>With your consent this site uses Google Analytics to count visits and Google AdSense to show ads, ' +
      'which help pay for the project. Both set cookies and send data to Google. ' +
      'The site works the same without them. <a href="privacy.html">Privacy policy</a></p>' +
      '<div class="row">' +
      '<button type="button" class="yes" data-c="all">Accept all</button>' +
      '<button type="button" data-c="stats">Statistics only</button>' +
      '<button type="button" data-c="none">Reject all</button>' +
      '</div>';
    box.addEventListener('click', function (e) {
      var c = e.target.getAttribute && e.target.getAttribute('data-c');
      if (!c) return;
      box.remove();
      save(c);
    });
    document.body.appendChild(box);
  }

  var choice = stored();
  if (choice === 'all' || choice === 'stats' || choice === 'none') apply(choice);
  else banner();

  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('[data-cookie-settings]');
    if (!a) return;
    e.preventDefault();
    banner();
  });
})();
