// Bosh sahifa: demo reytingi bir marta animatsiya qilinadi (faqat bezak).
(function () {
  var rank = document.getElementById('h-rank');
  if (!rank) return;
  var hero = rank.querySelector('[data-name="dilnoza"]');
  var rival = rank.querySelector('[data-name="madina"]');
  var pct = hero.querySelector('.h-row__pct');
  var from = +pct.dataset.from, to = +pct.dataset.to;

  function finish() {
    pct.textContent = to + '%';
    hero.style.setProperty('--pos', 0);
    rival.style.setProperty('--pos', 1);
    hero.querySelector('.h-row__n').textContent = '1';
    rival.querySelector('.h-row__n').textContent = '2';
    rank.classList.add('is-done');
  }

  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { finish(); return; }

  setTimeout(function () {
    var start = null, dur = 900, swapped = false;
    function step(t) {
      if (start === null) start = t;
      var k = Math.min(1, (t - start) / dur);
      var e = 1 - Math.pow(1 - k, 3);
      var v = Math.round(from + (to - from) * e);
      pct.textContent = v + '%';
      if (!swapped && v > 88) {
        swapped = true;
        hero.style.setProperty('--pos', 0);
        rival.style.setProperty('--pos', 1);
        hero.querySelector('.h-row__n').textContent = '1';
        rival.querySelector('.h-row__n').textContent = '2';
      }
      if (k < 1) requestAnimationFrame(step); else finish();
    }
    requestAnimationFrame(step);
  }, 500);
})();
