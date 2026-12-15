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

// AI suhbat namunasi: savol chiqadi, javob o'zi yoziladi, «AI tahlil qilyapti…», keyin baho.
// Hammasi oldindan yozilgan «Namuna»: na server, na AI chaqiriladi. Ko'rinishga kirganda bir marta o'ynaydi.
(function () {
  var box = document.getElementById('ai-sample');
  if (!box) return;
  var AI = window.TalaboAI;
  var chat = box.querySelector('[data-chat]');
  var q = box.querySelector('[data-step="q"]');
  var a = box.querySelector('[data-step="a"]');
  var score = box.querySelector('[data-step="score"]');
  var think = document.getElementById('ai-sample-think');
  var typed = a.querySelector('[data-typed]');
  var ghost = a.querySelector('[data-ghost]');
  var replay = box.querySelector('[data-replay]');
  var full = typed.textContent;
  var steps = [q, a, score];
  var timers = [];

  function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
  function stopAll() { timers.forEach(clearTimeout); timers = []; }
  function setThinking(on) { if (AI) AI.thinking(think, on); else think.hidden = !on; }
  // Yozilmagan qism ko'rinmas «ghost» bo'lib joy tutadi, pufakcha kattalashib sakramaydi.
  function setTyped(n) { typed.textContent = full.slice(0, n); ghost.textContent = full.slice(n); }

  function arm() {
    stopAll();
    chat.classList.add('is-armed');
    steps.forEach(function (el) { el.classList.remove('is-on'); });
    a.classList.remove('is-typing');
    setTyped(0);
    setThinking(false);
  }

  function type(i) {
    setTyped(i);
    if (i >= full.length) {
      a.classList.remove('is-typing');
      later(function () { setThinking(true); }, 450);
      later(function () { setThinking(false); score.classList.add('is-on'); }, 2400);
      return;
    }
    var pause = /[.,:)]/.test(full.charAt(i)) ? 170 : 0;
    later(function () { type(i + 1); }, 22 + Math.random() * 34 + pause);
  }

  function play() {
    arm();
    later(function () { q.classList.add('is-on'); }, 250);
    later(function () { a.classList.add('is-on', 'is-typing'); type(0); }, 1700);
  }

  // 🔊 Tinglash: AI savolini brauzer ovozda o'qiydi (speechSynthesis, tarmoqsiz).
  var listenBtn = box.querySelector('[data-listen]');
  if (listenBtn && AI && AI.voice.canSpeak) {
    var label = listenBtn.querySelector('[data-listen-label]');
    var text = q.querySelector('[data-question-text]').textContent.trim();
    var seq = 0;
    var setSpeaking = function (on) {
      listenBtn.classList.toggle('is-speaking', on);
      listenBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
      label.textContent = on ? "To'xtatish" : 'Tinglash';
    };
    listenBtn.hidden = false;
    listenBtn.addEventListener('click', function () {
      if (listenBtn.classList.contains('is-speaking')) { seq++; AI.voice.cancel(); setSpeaking(false); return; }
      var mine = ++seq;
      setSpeaking(true);
      AI.voice.speak(text, { onEnd: function () { if (mine === seq) setSpeaking(false); } });
    });
  }

  // Harakat kamaytirilgan bo'lsa: tayyor holat (HTML'dagi kabi) turadi, animatsiya yo'q.
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  arm();
  replay.hidden = false;
  replay.addEventListener('click', play);
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { io.disconnect(); play(); }
      });
    }, { threshold: 0.35 });
    io.observe(chat);
  } else {
    play();
  }
})();

// Jonli mikrofon: brauzer nutqni taniydi va matn maydoniga yozadi. Serverga ham, AI ga ham hech narsa ketmaydi.
(function () {
  var btn = document.getElementById('home-mic');
  var card = document.getElementById('ai-voice');
  if (!btn || !card) return;
  if (!window.TalaboAI) {
    var fb = card.querySelector('[data-mic-fallback]');
    if (fb) fb.hidden = false;
    return;
  }
  window.TalaboAI.mic(btn, {
    onStart: function () { card.classList.add('is-listening'); },
    onStop: function () { card.classList.remove('is-listening'); },
  });
})();
