/* Cookie consent for wintrymichi.ch (statistics only: the site shows no ads).
   Nothing from Google is loaded until the visitor chooses. The page head sets Google consent mode to "denied";
   this script shows the banner, keeps the choice in localStorage and only after "Accept" loads gtag.js
   (Google Analytics 4). "Cookie settings" links ([data-cookie-settings]) reopen the banner. */
(function () {
  var KEY = 'mng-consent-v2';
  var GA_ID = 'G-9TX18W9YN3';
  var loaded = false;

  function apply(choice) {
    if (choice !== 'stats') return;
    if (typeof gtag === 'function') gtag('consent', 'update', {analytics_storage: 'granted'});
    if (loaded) return;
    loaded = true;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA_ID;
    document.head.appendChild(s);
  }

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  function save(choice) {
    var before = stored();
    try { localStorage.setItem(KEY, choice); } catch (e) {}
    if (before === 'stats' && choice !== 'stats') {
      // Withdrawn: gtag.js already runs in this page, so clear its cookies and reload without it.
      document.cookie.split(';').forEach(function (c) {
        var name = c.split('=')[0].trim();
        if (/^(_ga|_gid|_gat)/.test(name)) {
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
      '<p>With your consent this site uses Google Analytics to count visits. It sets cookies and sends data to Google. ' +
      'There are no ads, and the site works the same without it. <a href="privacy.html">Privacy policy</a></p>' +
      '<div class="row">' +
      '<button type="button" class="yes" data-c="stats">Accept</button>' +
      '<button type="button" data-c="none">Reject</button>' +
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
  if (choice === 'stats' || choice === 'none') apply(choice);
  else banner();

  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('[data-cookie-settings]');
    if (!a) return;
    e.preventDefault();
    banner();
  });
})();
