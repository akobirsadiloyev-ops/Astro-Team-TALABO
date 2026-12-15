/* O'quv reja va dars: AI kutilayotganda «AI tahlil qilyapti» holati (TalaboAI.thinking, TalaboAI.postJSON).
 * JS ishlamasa formalar oddiy POST bilan ishlaydi. */
(function () {
  "use strict";
  var AI = window.TalaboAI;
  if (!AI) return;

  function say(el, text) {
    if (!el) return;
    el.textContent = text || "";
    el.hidden = !text;
  }

  // Reja tuzish: AI 15 soniyagacha o'ylaydi, keyin reja sahifasiga o'tiladi.
  document.querySelectorAll("form[data-plan-form]").forEach(function (form) {
    var thinking = form.querySelector(".ai-thinking");
    var msg = form.querySelector("[data-ai-msg]");
    var button = form.querySelector("button[type=submit]");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      button.disabled = true;
      say(msg, "");
      AI.thinking(thinking, true);
      var data = { format: "json" };
      new FormData(form).forEach(function (v, k) { if (k !== "csrfmiddlewaretoken") data[k] = v; });
      AI.postJSON(form.action, data).then(function (r) {
        if (r.ok && r.url) { window.location.href = r.url; return; }
        AI.thinking(thinking, false);
        button.disabled = false;
        say(msg, r.message || "Reja tuzilmadi. Qayta urinib ko'ring.");
      }).catch(function () {
        AI.thinking(thinking, false);
        button.disabled = false;
        say(msg, "Internet aloqasini tekshirib, qayta urinib ko'ring.");
      });
    });
  });

  // AI dars: sahifa ochilganda bir marta yaratiladi, keyin sahifa yangilanadi.
  var box = document.querySelector("[data-lesson-generate]");
  if (box) {
    var thinking = box.querySelector(".ai-thinking");
    var msg = box.querySelector("[data-ai-msg]");
    var retry = box.querySelector("[data-retry]");
    var run = function () {
      say(msg, "");
      if (retry) retry.hidden = true;
      AI.thinking(thinking, true);
      AI.postJSON(box.dataset.lessonGenerate, { format: "json" }).then(function (r) {
        if (r.ok) { window.location.reload(); return; }
        AI.thinking(thinking, false);
        say(msg, r.message || "Dars hali tayyor emas.");
        if (retry) retry.hidden = false;
      }).catch(function () {
        AI.thinking(thinking, false);
        say(msg, "Internet aloqasini tekshirib, qayta urinib ko'ring.");
        if (retry) retry.hidden = false;
      });
    };
    if (retry) retry.addEventListener("click", run);
    run();
  }

  document.querySelectorAll("[data-print]").forEach(function (b) {
    b.addEventListener("click", function () { window.print(); });
  });
})();
