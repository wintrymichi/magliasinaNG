/* The time trial leaderboards (leaderboards.html). The server's address is in board-api.json, which the site's
   deploy (pages.yml) writes from beamng/classifiche/deployed.json; without it the page says the boards open soon.
   Texts come from the hidden #lb-texts spans, which i18n.js translates like the rest of the page. */
(function () {
  var CLASSES = ['D', 'C', 'B', 'A', 'S', 'X'];
  var api = null, routes = [];
  var $ = function (id) { return document.getElementById(id); };

  function tx(k) {
    var e = document.querySelector('#lb-texts [data-k="' + k + '"]');
    return e ? e.textContent.trim() : k;
  }
  function time(ms) {
    var m = Math.floor(ms / 60000), s = Math.floor(ms / 1000) % 60, r = ms % 1000;
    var t = s + '.' + ('00' + r).slice(-3);
    return m > 0 ? m + ':' + ('0' + t).slice(-6) : t;
  }
  function note(t) { $('lb-note').textContent = t || ''; }
  function cell(tr, text, cls) {
    var td = document.createElement('td');
    td.textContent = text;
    if (cls) td.className = cls;
    tr.appendChild(td);
    return td;
  }

  function fillSelects() {
    var rs = $('lb-route'), cs = $('lb-class');
    var keepR = rs.value, keepC = cs.value;
    rs.textContent = '';
    routes.forEach(function (r) {
      var o = document.createElement('option');
      o.value = r.route + '|' + r.dir;
      o.textContent = r.name + ' · ' + tx(r.dir) + (r.drivers ? ' · ' + r.drivers + ' ' + tx('drivers') : '');
      rs.appendChild(o);
    });
    if (keepR) rs.value = keepR;
    cs.textContent = '';
    [''].concat(CLASSES).forEach(function (c) {
      var o = document.createElement('option');
      o.value = c;
      o.textContent = c ? c + ' · ' + tx(c) : tx('all');
      cs.appendChild(o);
    });
    cs.value = keepC || '';
  }

  function load() {
    var v = $('lb-route').value;
    if (!v) return;
    var p = v.split('|'), c = $('lb-class').value;
    note(tx('loading'));
    fetch(api + '/api/board?limit=100&route=' + encodeURIComponent(p[0]) + '&dir=' + p[1] + (c ? '&class=' + c : ''))
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        var tb = $('lb-rows');
        tb.textContent = '';
        d.rows.forEach(function (x) {
          var tr = document.createElement('tr');
          if (x.rank <= 3) tr.className = 'top' + x.rank;
          cell(tr, x.rank, 'rank');
          cell(tr, x.nickname, 'nick');
          cell(tr, time(x.time_ms), 'time');
          cell(tr, x.vehicle_name + (x.recoveries ? ' (' + x.recoveries + ' ' + tx('rec') + ')' : ''), 'car');
          var b = cell(tr, '', 'cls');
          var span = document.createElement('span');
          span.className = 'lb-cls lb-' + x.class;
          span.textContent = x.class;
          b.appendChild(span);
          cell(tr, x.driven_at ? new Date(x.driven_at).toLocaleDateString(document.documentElement.lang || 'en') : '', 'date');
          tb.appendChild(tr);
        });
        note(d.rows.length ? '' : tx('empty'));
      })
      .catch(function () { note(tx('offline')); });
  }

  function start() {
    fetch('board-api.json', {cache: 'no-cache'})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        if (!d.url) throw new Error('no url');
        api = d.url.replace(/\/$/, '');
        return fetch(api + '/api/routes').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
          .then(function (d) { routes = d.routes; fillSelects(); load(); }, function () { note(tx('offline')); });
      }, function () { fillSelects(); note(tx('closed')); });
    $('lb-route').addEventListener('change', load);
    $('lb-class').addEventListener('change', load);
    // i18n.js fills the texts after the page is shown: the option labels follow it
    new MutationObserver(function () { fillSelects(); if (!api) note(tx('closed')); })
      .observe($('lb-texts'), {subtree: true, characterData: true, childList: true});
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
