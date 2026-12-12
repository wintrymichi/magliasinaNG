/* "Cookie settings" links for wintrymichi.ch. Consent itself is asked by Google's certified banner (AdSense
   Privacy & messaging), loaded by the AdSense script in the page head. A [data-cookie-settings] link reopens it
   so the visitor can change or withdraw the choice. Outside the EEA, the UK and Switzerland Google shows no banner. */
(function () {
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('[data-cookie-settings]');
    if (!a) return;
    e.preventDefault();
    window.googlefc = window.googlefc || {};
    window.googlefc.callbackQueue = window.googlefc.callbackQueue || [];
    window.googlefc.callbackQueue.push(function () {
      if (window.googlefc.showRevocationMessage) window.googlefc.showRevocationMessage();
    });
  });
})();
