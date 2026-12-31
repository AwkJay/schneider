/* Online demo: answers the app's /api calls from files computed in advance by the same Python model. */
(function () {
  var DEF = __DEFAULTS__, HAVE = __KEYS__, CONST = __CONST__;
  var real = window.fetch.bind(window);
  function reply(body, status) {
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status: status || 200, headers: { 'Content-Type': 'application/json' } });
  }
  function keyOf(q) {
    var diff = [];
    new URLSearchParams(q).forEach(function (v, k) { if (!(k in DEF) || String(DEF[k]) !== String(v)) diff.push(k + '=' + v); });
    return diff.sort().join('&') || 'default';
  }
  window.fetch = function (input, init) {
    var u = typeof input === 'string' ? input : input.url;
    var i = u.indexOf('/api/');
    if (i < 0) return real(input, init);
    var p = u.slice(i + 5), q = '', j = p.indexOf('?');
    if (j >= 0) { q = p.slice(j + 1); p = p.slice(0, j); }
    if (p === 'feeder') {
      var f = HAVE[keyOf(q)];
      if (!f) return Promise.resolve(reply('This mix of settings is not in the online demo. Change one or two settings back, or run the full app from the repository.', 404));
      return real('./data/' + f);
    }
    if (p.indexOf('household/') === 0) return real('./data/households.json').then(function (r) { return r.json(); }).then(function (a) { return reply(a[+p.slice(10)] || a[5]); });
    if (CONST[p]) return real('./data/' + CONST[p]);
    return Promise.resolve(reply('Not part of the online demo; run the full app from the repository.', 404));
  };
  /* The earlier one-transformer version needs the live Python server, so its tabs stay out of the online demo. */
  function tidy() {
    document.querySelectorAll('nav.tabs button').forEach(function (b) { if (/^Earlier/.test(b.textContent)) b.style.display = 'none'; });
    var h = document.querySelector('header.top');
    if (h && !document.getElementById('od')) {
      var s = document.createElement('span'); s.id = 'od'; s.className = 'tag';
      s.textContent = 'Online demo: simulated results, computed in advance by the same model'; h.appendChild(s);
    }
  }
  new MutationObserver(tidy).observe(document.documentElement, { childList: true, subtree: true });
})();
