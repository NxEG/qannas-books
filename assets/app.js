/* قناص الكتب وال PDF — client search & filters */
(function () {
  "use strict";
  var state = { q: "", cat: "", lang: "", src: "", rights: "", era: "", sort: "downloads", page: 1 };
  var DATA = [];
  var PER = 24;
  var el = function (id) { return document.getElementById(id); };
  var results = el("results"), found = el("found"), more = el("more");

  function norm(s) {
    return (s || "")
      .toString()
      .toLowerCase()
      .replace(/[\u064B-\u0652\u0670\u0640]/g, "")   // tashkeel + tatweel
      .replace(/[\u0623\u0625\u0622\u0671]/g, "\u0627")
      .replace(/\u0649/g, "\u064A")
      .replace(/\u0629/g, "\u0647")
      .replace(/[\u0624]/g, "\u0648")
      .replace(/[\u0626]/g, "\u064A")
      .replace(/[^\p{L}\p{N}]+/gu, " ")
      .trim();
  }

  function terms(q) { return norm(q).split(" ").filter(Boolean); }

  var SYN = {
    "رياضيات": ["mathematic", "algebra", "geometr", "arithmetic", "حساب"],
    "تاريخ": ["history", "historical", "chronolog"],
    "طب": ["medicine", "medical", "surgery", "anatomy", "physician"],
    "فيزياء": ["physic"], "كيمياء": ["chemis", "chemical"],
    "فلسفة": ["philosoph"], "علم": ["science", "scientif"],
    "أدب": ["literature", "literary", "poetry", "fiction"],
    "شعر": ["poetry", "poems", "poet"], "رواية": ["novel", "fiction", "romance"],
    "دين": ["islam", "religion", "theolog", "quran", "hadith"],
    "لغة": ["language", "grammar", "dictionary", "linguistic"],
    "قاموس": ["dictionary", "lexicon", "vocabular"],
    "أطفال": ["juvenile", "children", "fairy", "nursery"],
    "جغرافيا": ["geograph", "travel", "atlas"],
    "اقتصاد": ["econom"], "برمجة": ["programming", "computer", "software"],
    "هندسة": ["engineer", "geometry"], "قانون": ["law", "legal", "jurisprud"],
    "زراعة": ["agricultur", "farm"], "طبخ": ["cook", "recipe", "culinary"],
    "تربية": ["education", "pedagog", "teaching"], "منهج": ["textbook", "curriculum", "school"],
    "بحث": ["research", "study", "paper"], "مخطوط": ["manuscript", "codex", "lithograph"],
    "موسوعة": ["encyclopedia", "cyclopaedia"], "طبعة": ["edition"]
  };

  var SYNN = {};
  (function () {
    for (var k in SYN) { if (SYN.hasOwnProperty(k)) SYNN[norm(k)] = SYN[k]; }
  })();

  function alts(t) {
    var out = [t];
    var s = SYNN[t];
    if (s) out = out.concat(s);
    return out;
  }

  function score(b, ts) {
    if (!ts.length) return 1;
    var hay = norm(b.title + " " + (b.author || "") + " " + (b.subjects || []).join(" ") + " " +
      (b.publisher || "") + " " + (b.kw || ""));
    var s = 0;
    for (var i = 0; i < ts.length; i++) {
      var variants = alts(ts[i]), hit = false;
      for (var j = 0; j < variants.length; j++) {
        if (hay.indexOf(variants[j]) >= 0) { hit = true; break; }
      }
      if (!hit) return 0;
      s += norm(b.title).indexOf(ts[i]) >= 0 ? 3 : 1;
    }
    return s;
  }

  function cover(b) {
    var hue = 0, h = 0;
    for (var i = 0; i < b.id.length; i++) h = (h * 31 + b.id.charCodeAt(i)) % 360;
    var initials = (b.title || "?").trim().split(/\s+/).slice(0, 3).map(function (w) { return w[0]; }).join("");
    var img = b.cover
      ? '<img loading="lazy" decoding="async" referrerpolicy="no-referrer" src="' + esc(b.cover) + '" alt="' + esc(b.title) + '" onerror="this.style.display=\'none\'">'
      : "";
    return '<div class="cover">' +
      '<div class="fallback" style="--c1:hsl(' + h + ',32%,26%);--c2:hsl(' + ((h + 40) % 360) + ',38%,15%)">' +
      "<b>" + esc(b.title.slice(0, 62)) + "</b><span>" + esc(initials) + "</span></div>" + img +
      '<span class="badge">' + esc(b.format) + "</span>" +
      '<span class="badge lang">' + esc(b.language_label) + "</span></div>";
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function card(b) {
    var url = b.no_detail ? b.source_url : "book/" + b.slug + ".html";
    var ext = b.no_detail ? ' target="_blank" rel="noopener nofollow"' : "";
    var actions = b.no_detail
      ? '<a class="btn sm" href="' + esc(b.source_url) + '" target="_blank" rel="noopener nofollow">صفحة الكتاب</a>'
      : '<a class="btn sm" href="' + esc(b.file_url) + '" target="_blank" rel="noopener nofollow">تحميل ' + esc(b.format) + "</a>" +
        '<a class="btn sm ghost" href="book/' + b.slug + '.html">التفاصيل</a>';
    return '<article class="card"><a href="' + esc(url) + '"' + ext + ' aria-label="' + esc(b.title) + '">' + cover(b) + "</a>" +
      '<div class="body"><a href="' + esc(url) + '"' + ext + "><h3>" + esc(b.title) + "</h3></a>" +
      '<div class="auth">' + esc(b.author || "مؤلف غير محدد") + "</div>" +
      (b.original_title ? '<div class="orig">' + esc(b.original_title) + "</div>" : "") +
      '<div class="meta"><span>' + (b.year ? b.year : "بلا تاريخ") + "</span><span>·</span><span>" + esc(b.cat_label) + "</span>" +
      (b.no_detail ? '<span>·</span><span class="undoc">بلا ترخيص موثّق</span>' : "") +
      (b.downloads ? "<span>·</span><span><b>" + fmt(b.downloads) + "</b> تحميل</span>" : "") + "</div>" +
      '<div class="actions">' + actions + "</div></div></article>";
  }

  function fmt(n) { return n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + " ألف" : String(n); }

  function match(b, ts) {
    if (state.cat && b.category !== state.cat) return false;
    if (state.lang && b.language !== state.lang) return false;
    if (state.src && b.source !== state.src) return false;
    if (state.rights && b.rights.key !== state.rights) return false;
    if (state.era) {
      var y = b.year || 0;
      if (state.era === "pre1900" && !(y && y < 1900)) return false;
      if (state.era === "1900s" && !(y >= 1900 && y < 1929)) return false;
      if (state.era === "modern" && !(y >= 1929)) return false;
      if (state.era === "unknown" && y) return false;
    }
    return true;
  }

  function sortList(list) {
    var s = state.sort;
    return list.sort(function (a, b) {
      if (s === "title") return (a.title || "").localeCompare(b.title || "", "ar");
      if (s === "year") return (b.year || 0) - (a.year || 0);
      if (s === "pages") return (b.pages || 0) - (a.pages || 0);
      return (b.downloads || 0) - (a.downloads || 0) || (a.title || "").localeCompare(b.title || "", "ar");
    });
  }

  function apply(push) {
    var ts = terms(state.q);
    var out = [];
    for (var i = 0; i < DATA.length; i++) {
      var b = DATA[i];
      if (!match(b, ts)) continue;
      var sc = score(b, ts);
      if (!sc) continue;
      if (ts.length) b._s = sc; else b._s = 0;
      out.push(b);
    }
    if (ts.length) out.sort(function (a, b) { return b._s - a._s || (b.downloads || 0) - (a.downloads || 0); });
    else sortList(out);
    state._list = out;
    state.page = 1;
    paint();
    syncURL(push);
  }

  function paint() {
    var list = state._list || [];
    var slice = list.slice(0, state.page * PER);
    results.innerHTML = slice.map(card).join("");
    found.innerHTML = "<b>" + list.length.toLocaleString("ar-EG") + "</b> نتيجة" +
      (state.q ? ' عن «' + esc(state.q) + "»" : "");
    if (more) {
      more.style.display = list.length > slice.length ? "inline-flex" : "none";
      more.textContent = "عرض المزيد (" + (list.length - slice.length) + ")";
    }
    var empty = el("empty");
    if (empty) empty.style.display = list.length ? "none" : "block";
    document.querySelectorAll("[data-chip]").forEach(function (c) {
      c.setAttribute("aria-pressed", c.getAttribute("data-chip") === state.cat ? "true" : "false");
    });
  }

  function syncURL(push) {
    var p = [];
    ["q", "cat", "lang", "src", "rights", "era", "sort"].forEach(function (k) {
      if (state[k] && !(k === "sort" && state[k] === "downloads")) p.push(k + "=" + encodeURIComponent(state[k]));
    });
    var url = location.pathname + (p.length ? "?" + p.join("&") : "");
    history.replaceState(null, "", url);
  }

  function readURL() {
    var p = new URLSearchParams(location.search);
    ["q", "cat", "lang", "src", "rights", "era", "sort"].forEach(function (k) {
      if (p.get(k)) state[k] = p.get(k);
    });
  }

  function buildFacets() {
    var groups = [
      { key: "cat", title: "التصنيف", field: "category", label: "cat_label" },
      { key: "lang", title: "اللغة", field: "language", label: "language_label" },
      { key: "src", title: "المصدر", field: "source", label: "source_label" },
      { key: "rights", title: "الحقوق", field: "rights", label: "rights_label" },
      { key: "era", title: "الحقبة", field: "era", label: "era_label" }
    ];
    var host = el("facets");
    if (!host) return;
    var html = "";
    groups.forEach(function (g) {
      var counts = {};
      DATA.forEach(function (b) {
        var v, l;
        if (g.key === "era") {
          var y = b.year || 0;
          v = !y ? "unknown" : y < 1900 ? "pre1900" : y < 1929 ? "1900s" : "modern";
          l = { pre1900: "قبل 1900", "1900s": "1900–1928", modern: "1929 وما بعدها", unknown: "بلا تاريخ" }[v];
        } else if (g.key === "rights") { v = b.rights.key; l = b.rights.label; }
        else { v = b[g.field]; l = b[g.label] || v; }
        counts[v] = counts[v] || { n: 0, l: l };
        counts[v].n++;
      });
      var opts = Object.keys(counts).sort(function (a, b) { return counts[b].n - counts[a].n; });
      html += '<details class="fgroup"' + (g.key === "cat" ? " open" : "") + "><summary>" + g.title + '</summary><div class="opts">';
      opts.forEach(function (v) {
        html += '<label><input type="checkbox" data-f="' + g.key + '" value="' + esc(v) + '">' +
          esc(counts[v].l) + '<span class="count">' + counts[v].n + "</span></label>";
      });
      html += "</div></details>";
    });
    host.innerHTML = html;
    host.addEventListener("change", function (e) {
      var f = e.target.getAttribute("data-f");
      if (!f) return;
      state[f] = e.target.checked ? e.target.value : "";
      host.querySelectorAll('input[data-f="' + f + '"]').forEach(function (i) {
        if (i !== e.target) i.checked = false;
      });
      apply();
    });
  }

  function boot() {
    readURL();
    if (el("q")) el("q").value = state.q || "";
    if (el("sort")) el("sort").value = state.sort;
    fetch("data/books.json").then(function (r) { return r.json(); }).then(function (data) {
      DATA = data;
      buildFacets();
      apply();
    }).catch(function () {
      if (found) found.textContent = "تعذّر تحميل قاعدة الكتب — أعد تحميل الصفحة.";
    });

    if (el("q")) {
      var t;
      el("q").addEventListener("input", function (e) {
        clearTimeout(t);
        var v = e.target.value;
        t = setTimeout(function () { state.q = v; apply(); }, 160);
      });
      el("search-form").addEventListener("submit", function (e) {
        e.preventDefault();
        state.q = el("q").value;
        apply();
        document.getElementById("workspace").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
    if (el("sort")) el("sort").addEventListener("change", function (e) { state.sort = e.target.value; apply(); });
    if (more) more.addEventListener("click", function () { state.page++; paint(); });
    if (el("clear")) el("clear").addEventListener("click", function () {
      state = { q: "", cat: "", lang: "", src: "", rights: "", era: "", sort: "downloads", page: 1 };
      if (el("q")) el("q").value = "";
      document.querySelectorAll("#facets input").forEach(function (i) { i.checked = false; });
      apply();
    });
    document.querySelectorAll("[data-chip]").forEach(function (c) {
      c.addEventListener("click", function () {
        var v = c.getAttribute("data-chip");
        state.cat = state.cat === v ? "" : v;
        document.querySelectorAll("#facets input[data-f='cat']").forEach(function (i) { i.checked = (i.value === state.cat); });
        apply();
        document.getElementById("workspace").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
    var toggle = el("filters-toggle");
    if (toggle) toggle.addEventListener("click", function () { el("facets").classList.toggle("open"); });
    var theme = el("theme-toggle");
    if (theme) theme.addEventListener("click", function () {
      var dark = document.documentElement.getAttribute("data-theme") === "dark";
      document.documentElement.setAttribute("data-theme", dark ? "light" : "dark");
      try { localStorage.setItem("qk-theme", dark ? "light" : "dark"); } catch (e) {}
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "/" && document.activeElement.tagName !== "INPUT") {
        e.preventDefault();
        if (el("q")) el("q").focus();
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
