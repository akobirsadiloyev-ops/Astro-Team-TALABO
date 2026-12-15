/* TALABO umumiy ovoz va AI UI moduli: window.TalaboAI
 *
 * Hamma sahifalar shu moduldan foydalanadi, o'zining alohida SpeechRecognition kodini yozmaydi.
 *
 *   TalaboAI.voice.canListen          brauzer nutqni taniy oladimi (Web Speech API)
 *   TalaboAI.voice.canSpeak           brauzer matnni ovozda o'qiy oladimi (speechSynthesis)
 *   TalaboAI.voice.listen(opts)       → { stop() }; opts: lang, onInterim(text), onFinal(text), onStart, onEnd, onError(code)
 *   TalaboAI.voice.speak(text, opts)  ovozda o'qiydi; opts: onEnd. Qo'llamasa darhol onEnd chaqiriladi.
 *   TalaboAI.voice.cancel()           o'qishni to'xtatadi
 *   TalaboAI.mic(button, opts)        [data-mic] tugmasini ulaydi (pastga qarang)
 *   TalaboAI.thinking(el, on, text)   «AI tahlil qilyapti» holatini yoqadi/o'chiradi
 *   TalaboAI.postJSON(url, data)      CSRF bilan POST, JSON qaytaradi (Promise)
 *   TalaboAI.flash(el)                AI to'ldirgan maydonni qisqa yoritadi
 *
 * Ovoz qo'llanmasa (Firefox, eski Safari) mikrofon tugmasi yashirin qoladi,
 * [data-mic-fallback] ko'rsatiladi va foydalanuvchi matn bilan davom etadi.
 */
(function () {
  "use strict";

  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var synth = window.speechSynthesis || null;
  var LANG = "uz-UZ";

  function csrf() {
    var input = document.querySelector("input[name=csrfmiddlewaretoken]");
    if (input) return input.value;
    var m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }

  function postJSON(url, data) {
    var body = new FormData();
    Object.keys(data || {}).forEach(function (k) {
      var v = data[k];
      if (Array.isArray(v)) v.forEach(function (x) { body.append(k, x); });
      else if (v !== undefined && v !== null) body.append(k, v);
    });
    return fetch(url, { method: "POST", body: body, headers: { "X-CSRFToken": csrf() }, credentials: "same-origin" })
      .then(function (r) {
        return r.json().catch(function () { return { ok: false, message: "Server javobini o'qib bo'lmadi." }; });
      });
  }

  /* ---------- Nutqni tanish ---------- */
  function listen(opts) {
    opts = opts || {};
    if (!SR) { if (opts.onError) opts.onError("unsupported"); return { stop: function () {} }; }
    var rec = new SR();
    var finalText = "";
    var stopped = false;
    rec.lang = opts.lang || LANG;
    rec.continuous = true;
    rec.interimResults = true;
    rec.onstart = function () { if (opts.onStart) opts.onStart(); };
    rec.onresult = function (e) {
      var interim = "";
      for (var i = e.resultIndex; i < e.results.length; i++) {
        var t = e.results[i][0].transcript;
        if (e.results[i].isFinal) {
          finalText = (finalText ? finalText + " " : "") + t.trim();
          if (opts.onFinal) opts.onFinal(finalText, t.trim());
        } else {
          interim += t;
        }
      }
      if (opts.onInterim) opts.onInterim(finalText, interim.trim());
    };
    rec.onerror = function (e) { if (opts.onError) opts.onError(e.error || "error"); };
    rec.onend = function () { stopped = true; if (opts.onEnd) opts.onEnd(finalText); };
    try { rec.start(); } catch (err) { if (opts.onError) opts.onError("start"); }
    return { stop: function () { if (!stopped) { try { rec.stop(); } catch (err) { /* allaqachon to'xtagan */ } } } };
  }

  /* ---------- Ovozda o'qish ---------- */
  var chosenVoice = null;
  function pickVoice() {
    if (!synth) return null;
    var voices = synth.getVoices() || [];
    var by = function (prefix) { return voices.find(function (v) { return (v.lang || "").toLowerCase().indexOf(prefix) === 0; }); };
    // O'zbekcha ovoz kam brauzerda bor; yo'q bo'lsa turkcha lotin matnni eng yaqin o'qiydi.
    return by("uz") || by("tr") || null;
  }
  if (synth) {
    chosenVoice = pickVoice();
    if (typeof synth.addEventListener === "function") synth.addEventListener("voiceschanged", function () { chosenVoice = pickVoice(); });
  }

  function speak(text, opts) {
    opts = opts || {};
    if (!synth || !text) { if (opts.onEnd) opts.onEnd(); return; }
    synth.cancel();
    var u = new SpeechSynthesisUtterance(text);
    u.lang = chosenVoice ? chosenVoice.lang : LANG;
    if (chosenVoice) u.voice = chosenVoice;
    u.rate = 0.95;
    var done = false;
    var finish = function () { if (!done) { done = true; if (opts.onEnd) opts.onEnd(); } };
    u.onend = finish;
    u.onerror = finish;
    if (opts.onStart) u.onstart = opts.onStart;
    synth.speak(u);
  }

  /* ---------- Mikrofon to'lqini: haqiqiy ovoz balandligi ---------- */
  function startLevels(button) {
    var bars = button.querySelectorAll(".ai-wave i");
    if (!bars.length || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.AudioContext && !window.webkitAudioContext) {
      return function () {};
    }
    var stopped = false, stream = null, ctx = null, raf = 0;
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (s) {
      if (stopped) { s.getTracks().forEach(function (t) { t.stop(); }); return; }
      stream = s;
      ctx = new (window.AudioContext || window.webkitAudioContext)();
      var analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      ctx.createMediaStreamSource(s).connect(analyser);
      var data = new Uint8Array(analyser.frequencyBinCount);
      button.classList.add("is-live-levels");
      var tick = function () {
        analyser.getByteFrequencyData(data);
        for (var i = 0; i < bars.length; i++) {
          var v = data[2 + i * 3] / 255;
          bars[i].style.setProperty("--lvl", (0.2 + v * 0.8).toFixed(2));
        }
        raf = requestAnimationFrame(tick);
      };
      tick();
    }).catch(function () { /* ruxsat yo'q: CSS animatsiya ishlaydi */ });
    return function () {
      stopped = true;
      cancelAnimationFrame(raf);
      button.classList.remove("is-live-levels");
      if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
      if (ctx) ctx.close();
    };
  }

  /* ---------- [data-mic] tugmasi ----------
   * opts.target   matn yoziladigan input/textarea (yoki data-target="#id")
   * opts.append   true bo'lsa mavjud matn ustiga qo'shadi (standart: true)
   * opts.onFinal(fullText, chunk), opts.onStart(), opts.onStop(fullText)
   */
  function mic(button, opts) {
    opts = opts || {};
    if (!button) return null;
    var scope = button.closest("[data-mic-scope]") || button.parentElement;
    var fallback = scope ? scope.querySelector("[data-mic-fallback]") : null;
    if (!SR) {
      button.hidden = true;
      if (fallback) fallback.hidden = false;
      return null;
    }
    button.hidden = false;
    if (fallback) fallback.hidden = true;
    var target = opts.target || (button.dataset.target ? document.querySelector(button.dataset.target) : null);
    var label = button.querySelector(".ai-mic-label");
    var idleLabel = label ? label.textContent : "";
    var session = null, stopLevels = null, base = "";

    function setState(on) {
      button.classList.toggle("is-listening", on);
      button.setAttribute("aria-pressed", on ? "true" : "false");
      if (label) label.textContent = on ? (button.dataset.labelOn || "Tinglayapman… to'xtatish") : idleLabel;
    }
    function write(finalText, interim) {
      if (!target) return;
      var spoken = [finalText, interim].filter(Boolean).join(" ");
      target.value = (base ? base + (spoken ? " " : "") : "") + spoken;
      target.dispatchEvent(new Event("input", { bubbles: true }));
    }
    function stop() { if (session) session.stop(); }

    button.addEventListener("click", function () {
      if (session) { stop(); return; }
      if (synth) synth.cancel();
      base = target && opts.append !== false ? target.value.trim() : "";
      setState(true);
      stopLevels = startLevels(button);
      session = listen({
        onInterim: function (f, i) { write(f, i); },
        onFinal: function (f, chunk) { write(f, ""); if (opts.onFinal) opts.onFinal(target ? target.value : f, chunk); },
        onError: function (code) {
          if (code === "not-allowed" || code === "service-not-allowed") {
            if (fallback) { fallback.hidden = false; fallback.textContent = "Mikrofonga ruxsat berilmadi. Matn bilan yozing."; }
          } else if (code === "no-speech" && opts.onNoSpeech) {
            opts.onNoSpeech();
          }
        },
        onEnd: function (f) {
          session = null;
          if (stopLevels) stopLevels();
          setState(false);
          if (opts.onStop) opts.onStop(target ? target.value : f);
        },
      });
      if (opts.onStart) opts.onStart();
    });
    return { stop: stop, isListening: function () { return !!session; } };
  }

  /* ---------- «AI tahlil qilyapti» ---------- */
  function thinking(el, on, text) {
    if (!el) return;
    el.hidden = !on;
    el.classList.toggle("is-on", !!on);
    var t = el.querySelector(".ai-thinking-text");
    if (t && text) t.textContent = text;
  }

  function flash(el) {
    if (!el) return;
    el.classList.remove("ai-filled");
    void el.offsetWidth; // animatsiyani qayta boshlash
    el.classList.add("ai-filled");
  }

  window.TalaboAI = {
    voice: { canListen: !!SR, canSpeak: !!synth, listen: listen, speak: speak, cancel: function () { if (synth) synth.cancel(); } },
    mic: mic,
    thinking: thinking,
    postJSON: postJSON,
    csrf: csrf,
    flash: flash,
  };

  // data-mic-auto bo'lgan tugmalar o'zi ulanadi (faqat matnni maydonga yozish kerak bo'lsa).
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-mic][data-mic-auto]").forEach(function (b) { mic(b); });
  });
})();
