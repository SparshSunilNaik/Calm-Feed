// Calm Feed: read marks, theme switch, section highlight, sunrise.
(function () {
  "use strict";
  var root = document.documentElement;
  root.classList.add("js");

  // ---- Theme ---------------------------------------------------------------
  var themeBtn = document.querySelector(".theme");
  var themeLabel = document.querySelector(".theme-label");
  function showTheme() {
    var t = root.dataset.theme;
    if (themeLabel) themeLabel.textContent = t === "dusk" ? "Dusk" : "Dawn";
    if (themeBtn) themeBtn.setAttribute("aria-label", "Switch to " + (t === "dusk" ? "light" : "dark") + " theme");
  }
  showTheme();
  if (themeBtn) themeBtn.addEventListener("click", function () {
    var next = root.dataset.theme === "dusk" ? "dawn" : "dusk";
    root.dataset.theme = next;
    localStorage.setItem("cf-theme", next);
    showTheme();
  });

  // ---- Read marks (stored only in this browser) ---------------------------
  var KEY = "cf-read";
  var read;
  try { read = new Set(JSON.parse(localStorage.getItem(KEY) || "[]")); } catch (e) { read = new Set(); }
  var items = Array.prototype.slice.call(document.querySelectorAll(".item[data-id]"));
  var counter = document.querySelector(".progress-n");

  function save() {
    // keep the newest 3000 ids so storage never grows without bound
    var arr = Array.from(read);
    localStorage.setItem(KEY, JSON.stringify(arr.slice(-3000)));
  }
  function paint() {
    var n = 0;
    items.forEach(function (el) {
      var r = read.has(el.dataset.id);
      el.classList.toggle("is-read", r);
      if (r) n++;
    });
    if (counter) counter.textContent = n;
  }
  function markFrom(target) {
    var el = target.closest && target.closest(".item[data-id]");
    if (el && !read.has(el.dataset.id)) { read.add(el.dataset.id); save(); paint(); }
  }
  document.addEventListener("click", function (e) { if (e.target.closest("a")) markFrom(e.target); });
  document.addEventListener("auxclick", function (e) { if (e.button === 1 && e.target.closest("a")) markFrom(e.target); });

  var markAll = document.querySelector(".mark-all");
  if (markAll) markAll.addEventListener("click", function () {
    items.forEach(function (el) { read.add(el.dataset.id); });
    save(); paint();
    markAll.textContent = "All marked as read";
  });
  paint();

  // ---- Section rail highlight ---------------------------------------------
  var links = {};
  document.querySelectorAll(".rail a").forEach(function (a) { links[a.hash.slice(1)] = a; });
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && links[en.target.id]) {
          Object.keys(links).forEach(function (k) { links[k].classList.remove("is-here"); });
          links[en.target.id].classList.add("is-here");
        }
      });
    }, { rootMargin: "-20% 0px -70% 0px" });
    document.querySelectorAll(".section").forEach(function (s) { io.observe(s); });
  }

  // ---- Fold long sections (only visible on phones, via CSS) ----------------
  document.querySelectorAll(".section .more").forEach(function (btn) {
    var sec = btn.closest(".section");
    sec.classList.add("is-folded");
    btn.addEventListener("click", function () {
      sec.classList.remove("is-folded");
      var first = sec.querySelectorAll(".item")[3];
      if (first) { var a = first.querySelector(".item-title a"); if (a) a.focus({ preventScroll: true }); }
    });
  });

  // ---- Countdown to the next edition ---------------------------------------
  var cd = document.querySelector(".countdown[data-next]");
  if (cd) {
    var due = new Date(cd.dataset.next).getTime();
    var tick = function () {
      var m = Math.round((due - Date.now()) / 60000);
      if (m <= 0) { cd.textContent = "A new edition is due. Refresh to see it."; return; }
      var h = Math.floor(m / 60), mm = m % 60;
      cd.textContent = "Next edition in " + (h ? h + "h " : "") + mm + "m";
      setTimeout(tick, 30000);
    };
    tick();
  }

  // ---- Sunrise: the dot travels along the arc to the edition's hour --------
  var mast = document.querySelector(".mast[data-sun]");
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (mast && !reduce) {
    var t = parseFloat(mast.dataset.sun);
    var dots = mast.querySelectorAll(".sun, .sun-glow");
    var glow = mast.querySelector("#sky-glow");
    var start = null, dur = 1600;
    var ease = function (x) { return 1 - Math.pow(1 - x, 3); };
    var place = function (p) {
      var th = Math.PI * (1 - p);
      var x = 300 + 260 * Math.cos(th), y = 118 - 104 * Math.sin(th);
      dots.forEach(function (d) { d.setAttribute("cx", x.toFixed(1)); d.setAttribute("cy", y.toFixed(1)); });
      if (glow) { glow.setAttribute("cx", x.toFixed(1)); glow.setAttribute("cy", y.toFixed(1)); }  // the sky follows the sun
    };
    place(0);
    requestAnimationFrame(function step(ts) {
      if (start === null) start = ts;
      var k = Math.min(1, (ts - start) / dur);
      place(t * ease(k));
      if (k < 1) requestAnimationFrame(step);
    });
  }
})();
