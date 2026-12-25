/* Google Analytics and its cookie choice for wintrymichi.ch (statistics only: no ads since 2026-12-25).
   Analytics is on by default (michi, 2026-12-25): gtag.js is loaded unless the visitor rejected it. The page head's
   consent mode keeps its cookies off in the EEA, the UK and Switzerland until "Accept" (cookieless pings before).
   The banner, in the page's language (html lang, set by i18n.js), shows where a choice is needed: European time
   zones. The choice is kept in localStorage; after "Reject" nothing from Google is loaded. "Cookie settings" links
   ([data-cookie-settings]) reopen the banner everywhere. */
(function () {
  var KEY = 'mng-consent-v2';
  var GA_ID = 'G-9TX18W9YN3';
  var loaded = false;
  // text, privacy link, accept, reject
  var TEXTS = {
    en: ['This site counts visits with Google Analytics, which sends data to Google. With your consent it also sets cookies; if you reject, it is switched off. The site works the same without it.', 'Privacy policy', 'Accept', 'Reject'],
    it: ['Questo sito conta le visite con Google Analytics, che invia dati a Google. Con il tuo consenso imposta anche dei cookie; se rifiuti, viene disattivato. Il sito funziona allo stesso modo anche senza.', 'Informativa sulla privacy', 'Accetta', 'Rifiuta'],
    de: ['Diese Website zählt die Besuche mit Google Analytics, das Daten an Google sendet. Mit deiner Einwilligung setzt es auch Cookies; lehnst du ab, wird es abgeschaltet. Die Website funktioniert ohne genauso.', 'Datenschutzerklärung', 'Akzeptieren', 'Ablehnen'],
    fr: ['Ce site compte les visites avec Google Analytics, qui envoie des données à Google. Avec votre accord, il dépose aussi des cookies ; si vous refusez, il est désactivé. Le site fonctionne de la même façon sans cela.', 'Politique de confidentialité', 'Accepter', 'Refuser'],
    es: ['Este sitio cuenta las visitas con Google Analytics, que envía datos a Google. Con tu consentimiento también instala cookies; si lo rechazas, se desactiva. El sitio funciona igual sin ello.', 'Política de privacidad', 'Aceptar', 'Rechazar'],
    pt: ['Este site conta as visitas com o Google Analytics, que envia dados ao Google. Com o seu consentimento, também define cookies; se rejeitar, é desativado. O site funciona da mesma forma sem isso.', 'Política de privacidade', 'Aceitar', 'Rejeitar'],
    pl: ['Ta strona liczy odwiedziny za pomocą Google Analytics, które wysyła dane do Google. Za Twoją zgodą zapisuje też pliki cookie; po odrzuceniu zostaje wyłączone. Bez tego strona działa tak samo.', 'Polityka prywatności', 'Akceptuję', 'Odrzucam'],
    ru: ['Этот сайт считает посещения с помощью Google Analytics, который отправляет данные в Google. С вашего согласия он также сохраняет файлы cookie; если вы откажетесь, он отключается. Без этого сайт работает так же.', 'Политика конфиденциальности', 'Принять', 'Отклонить'],
    uk: ['Цей сайт рахує відвідування за допомогою Google Analytics, який надсилає дані до Google. З вашої згоди він також зберігає файли cookie; якщо ви відмовитеся, він вимикається. Без цього сайт працює так само.', 'Політика конфіденційності', 'Прийняти', 'Відхилити']
  };

  function loadAnalytics() {
    if (loaded) return;
    loaded = true;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA_ID;
    document.head.appendChild(s);
  }

  function allowCookies() { gtag('consent', 'update', {analytics_storage: 'granted'}); }

  function needsChoice() {
    var zone = '';
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
    return !zone || /^(Europe|Atlantic|Arctic)\/|^Asia\/(Nicosia|Famagusta)$|^(UTC|GB|Etc\/.*)$/.test(zone);
  }

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  function clearCookies() {
    var host = location.hostname.replace(/^www\./, '');
    document.cookie.split(';').forEach(function (c) {
      var name = c.split('=')[0].trim();
      if (!/^(_ga|_gid|_gat)/.test(name)) return;
      ['', '; domain=' + location.hostname, '; domain=.' + host].forEach(function (d) {
        document.cookie = name + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
      });
    });
  }

  function save(choice) {
    try { localStorage.setItem(KEY, choice); } catch (e) {}
    if (choice === 'stats') { allowCookies(); loadAnalytics(); return; }
    clearCookies();
    if (loaded) location.reload(); // gtag.js already runs in this page, go on without it
  }

  function banner() {
    var old = document.getElementById('consent');
    if (old) old.remove();
    var t = TEXTS[document.documentElement.lang] || TEXTS.en;
    var box = document.createElement('div');
    box.id = 'consent';
    box.className = 'consent';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', 'Cookies');
    box.innerHTML =
      '<h2>Cookies</h2>' +
      '<p>' + t[0] + ' <a href="privacy.html">' + t[1] + '</a></p>' +
      '<div class="row">' +
      '<button type="button" class="yes" data-c="stats">' + t[2] + '</button>' +
      '<button type="button" data-c="none">' + t[3] + '</button>' +
      '</div>';
    box.addEventListener('click', function (e) {
      var c = e.target.getAttribute('data-c');
      if (!c) return;
      box.remove();
      save(c);
    });
    document.body.appendChild(box);
  }

  var choice = stored();
  if (choice === 'stats') allowCookies();
  if (choice !== 'none') loadAnalytics();
  if (choice !== 'none' && choice !== 'stats' && needsChoice()) banner();

  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('[data-cookie-settings]');
    if (!a) return;
    e.preventDefault();
    banner();
  });
})();
