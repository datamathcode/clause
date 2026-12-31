/* clause docs — copy buttons and client-side search. No dependencies. */

(function () {
  "use strict";

  /* Copy button on every code block */
  document.querySelectorAll(".docs-article pre").forEach(function (pre) {
    var btn = document.createElement("button");
    btn.className = "copy";
    btn.type = "button";
    btn.textContent = "Copy";
    btn.setAttribute("aria-label", "Copy code");
    btn.addEventListener("click", function () {
      var code = pre.querySelector("code");
      if (!code || !navigator.clipboard) return;
      navigator.clipboard.writeText(code.textContent).then(function () {
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = "Copy"; }, 1400);
      });
    });
    pre.appendChild(btn);
  });

  /* Search: filter the generated index */
  var input = document.getElementById("docs-search");
  var hits = document.getElementById("docs-hits");
  if (!input || !hits) return;

  var index = null;
  var loading = false;

  function load(cb) {
    if (index) return cb();
    if (loading) return;
    loading = true;
    fetch("/docs/search-index.json")
      .then(function (r) { return r.json(); })
      .then(function (data) { index = data.pages || []; loading = false; cb(); })
      .catch(function () { loading = false; });
  }

  function render(query) {
    hits.textContent = "";
    var q = query.trim().toLowerCase();
    if (q.length < 2) {
      hits.hidden = true;
      return;
    }
    var out = [];
    index.forEach(function (page) {
      if (page.title.toLowerCase().indexOf(q) !== -1 ||
          page.description.toLowerCase().indexOf(q) !== -1) {
        out.push({ href: page.url, title: page.title, sub: page.description });
      }
      page.headings.forEach(function (h) {
        if (h.text.toLowerCase().indexOf(q) !== -1) {
          out.push({ href: page.url + "#" + h.id, title: h.text, sub: page.title });
        }
      });
    });
    if (!out.length) {
      hits.hidden = true;
      return;
    }
    out.slice(0, 12).forEach(function (item) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = item.href;
      var main = document.createElement("span");
      main.className = "hit-page";
      main.textContent = item.title;
      var sub = document.createElement("span");
      sub.className = "hit-sub";
      sub.textContent = " · " + item.sub;
      a.appendChild(main);
      a.appendChild(sub);
      li.appendChild(a);
      hits.appendChild(li);
    });
    hits.hidden = false;
  }

  input.addEventListener("input", function () {
    var q = input.value;
    load(function () { render(q); });
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      input.value = "";
      render("");
    }
  });
})();
