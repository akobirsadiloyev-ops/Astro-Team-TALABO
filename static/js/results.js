// Decorative count-up for rings and numbers. Final values are already in the HTML.
(function () {
  var els = document.querySelectorAll('[data-count-to]');
  if (!els.length) return;
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var dur = 900;
  els.forEach(function (el) {
    var to = parseFloat(el.getAttribute('data-count-to')) || 0;
    var suffix = el.getAttribute('data-suffix') || '';
    var ring = el.closest('.pring');
    var start = null;
    el.textContent = '0' + suffix;
    if (ring) ring.style.setProperty('--p', 0);
    function step(ts) {
      if (start === null) start = ts;
      var t = Math.min(1, (ts - start) / dur);
      var e = 1 - Math.pow(1 - t, 3);
      var v = Math.round(to * e);
      el.textContent = v + suffix;
      if (ring) ring.style.setProperty('--p', to * e);
      if (t < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });
})();
