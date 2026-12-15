/* «Taklif» formalari: TalaboAI.postJSON bilan yuboriladi, javobdagi HTML kartani almashtiradi.
 * JS yo'q yoki tarmoq xatosi bo'lsa forma oddiy POST bo'lib ketadi.
 */
(function () {
  "use strict";
  if (window.__talaboOffers) return;
  window.__talaboOffers = true;

  function setBusy(box, busy) {
    if (!box) return;
    box.querySelectorAll("button, textarea").forEach(function (el) { el.disabled = busy; });
    box.setAttribute("aria-busy", busy ? "true" : "false");
  }

  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form.matches || !form.matches("form[data-offer-form]")) return;
    if (!window.TalaboAI || !window.fetch || !window.FormData) return; // oddiy POST
    e.preventDefault();
    var ask = form.getAttribute("data-confirm");
    if (ask && !window.confirm(ask)) return;

    var box = form.closest("[data-offer]");
    var err = box && box.querySelector("[data-offer-error]");
    var data = { format: "json" };
    new FormData(form).forEach(function (v, k) { data[k] = v; });
    if (err) err.textContent = "";
    setBusy(box, true);

    window.TalaboAI.postJSON(form.action, data).then(function (res) {
      if (res && res.ok && res.html && box) {
        var tpl = document.createElement("template");
        tpl.innerHTML = res.html.trim();
        var fresh = tpl.content.firstElementChild;
        if (fresh) {
          box.replaceWith(fresh);
          var status = fresh.querySelector("[role=status]");
          if (status) { status.setAttribute("tabindex", "-1"); status.focus(); }
          return;
        }
      }
      setBusy(box, false);
      if (err) err.textContent = (res && res.message) || "Yuborib bo'lmadi. Qayta urinib ko'ring.";
    }).catch(function () {
      setBusy(box, false);
      HTMLFormElement.prototype.submit.call(form);
    });
  });
})();
