// Reyting sahifasi: «AI xulosasi» kartasi. Matn serverdan keladi, AI matni faqat textContent bilan qo'yiladi.
// Tartib va foiz sahifada kod hisoblagan qiymat; bu skript ularga tegmaydi.
(function () {
  "use strict";
  var card = document.getElementById("ai-summary");
  if (!card || !card.dataset.url || !window.TalaboAI) return;

  var loading = card.querySelector("[data-ai-loading]");
  var result = card.querySelector("[data-ai-result]");
  var error = card.querySelector("[data-ai-error]");
  var errorText = card.querySelector("[data-ai-error-text]");
  var retry = card.querySelector("[data-ai-retry]");
  var thinking = document.getElementById("ai-summary-thinking");
  var busy = false;

  var LINES = [
    ["strengths", "Kuchli", "is-ok", "✓"],
    ["risks", "Xavf", "is-risk", "!"],
    ["ask", "So'rang", "is-ask", "?"],
  ];

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function show(state) {
    card.dataset.state = state;
    loading.hidden = state !== "loading";
    result.hidden = state !== "ok";
    error.hidden = state !== "failed" && state !== "off" && state !== "empty";
    TalaboAI.thinking(thinking, state === "loading");
  }

  function render(data) {
    card.querySelector("[data-ai-text]").textContent = data.summary;
    var list = card.querySelector("[data-ai-top]");
    list.textContent = "";
    (data.top || []).forEach(function (item) {
      var li = el("li", "ai-summary__item");
      var who = el("p", "ai-summary__who");
      who.appendChild(el("span", "ai-summary__rank", String(item.rank)));
      who.appendChild(el("span", "ai-summary__name", item.name));
      who.appendChild(el("span", "ai-summary__pct", item.percent + "%"));
      li.appendChild(who);
      LINES.forEach(function (line) {
        var p = el("p", "ai-summary__line " + line[2]);
        var label = el("b", null);
        label.appendChild(el("span", "ai-summary__ico", line[3])).setAttribute("aria-hidden", "true");
        label.appendChild(document.createTextNode(line[1] + ":"));
        p.appendChild(label);
        p.appendChild(el("span", null, item[line[0]]));
        li.appendChild(p);
      });
      list.appendChild(li);
    });
    var foot = "AI ga faqat raqamlar yuborildi: ism, OTM va viloyat yuborilmagan.";
    if (data.count > data.sent) foot += " Reytingdagi dastlabki " + data.sent + " nomzod tahlil qilindi.";
    if (data.cached) foot += " Saqlangan xulosa, 1 soat ichida qayta so'ralmaydi.";
    card.querySelector("[data-ai-foot]").textContent = foot;
  }

  function fail(message, canRetry) {
    errorText.textContent = message || "AI hozir javob bermadi.";
    retry.hidden = !canRetry;
    show("failed");
  }

  function load() {
    if (busy) return;
    busy = true;
    show("loading");
    TalaboAI.postJSON(card.dataset.url, card.dataset.otm ? { otm: "1" } : {})
      .then(function (data) {
        if (data && data.ok) { render(data); show("ok"); }
        else if (data && (data.state === "off" || data.state === "empty")) { fail(data.message, false); card.dataset.state = data.state; }
        else fail(data && data.message, true);
      })
      .catch(function () { fail("AI hozir javob bermadi. Internetni tekshirib, qayta urinib ko'ring.", true); })
      .then(function () { busy = false; });
  }

  retry.addEventListener("click", load);
  load();
})();
