/* Theme toggle for every page. It lived in app.js, which only the index loads,
   so the button was dead on book pages (31 Dec). One delegated listener, so it
   works wherever the button exists and does nothing where it does not. */
(function () {
  "use strict";
  document.addEventListener("click", function (e) {
    var b = e.target && e.target.closest ? e.target.closest("#theme-toggle") : null;
    if (!b) return;
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    document.documentElement.setAttribute("data-theme", dark ? "light" : "dark");
    try { localStorage.setItem("qk-theme", dark ? "light" : "dark"); } catch (err) {}
  });
})();
