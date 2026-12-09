// TriNetX 教學網站 — 介面小工具（深色模式切換、行動版選單）
(function () {
  "use strict";

  var root = document.documentElement;

  // --- 深色／淺色模式 ---
  try {
    var saved = localStorage.getItem("trinetx-theme");
    if (saved === "dark" || saved === "light") root.setAttribute("data-theme", saved);
  } catch (e) { /* 私密視窗或封鎖網站資料時忽略 */ }

  var themeBtn = document.getElementById("themeToggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var isDark = root.getAttribute("data-theme") === "dark" ||
        (!root.hasAttribute("data-theme") &&
          window.matchMedia("(prefers-color-scheme: dark)").matches);
      var next = isDark ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("trinetx-theme", next); } catch (e) { /* 忽略 */ }
    });
  }

  // --- 行動版目錄開關 ---
  var navBtn = document.getElementById("navToggle");
  var sidebar = document.getElementById("sidebar");
  if (navBtn && sidebar) {
    navBtn.addEventListener("click", function () {
      sidebar.classList.toggle("open");
    });
    sidebar.addEventListener("click", function (ev) {
      if (ev.target.tagName === "A") sidebar.classList.remove("open");
    });
  }

  // --- 閱讀進度條與回到頁首 ---
  var bar = document.getElementById("progress");
  var totop = document.getElementById("totop");
  var ticking = false;
  function onScroll() {
    var h = document.documentElement;
    var max = h.scrollHeight - h.clientHeight;
    if (bar) bar.style.width = (max > 0 ? Math.min(100, h.scrollTop / max * 100) : 0) + "%";
    if (totop) totop.classList.toggle("show", h.scrollTop > 600);
    ticking = false;
  }
  window.addEventListener("scroll", function () {
    if (!ticking) { ticking = true; window.requestAnimationFrame(onScroll); }
  }, { passive: true });
  if (totop) totop.addEventListener("click", function () { window.scrollTo({ top: 0, behavior: "smooth" }); });
  onScroll();

  // --- 自動產生頁內目錄（給有 <div class="toc" data-auto> 的頁面）---
  var toc = document.querySelector(".toc[data-auto]");
  if (toc) {
    var heads = document.querySelectorAll("main h2[id]");
    if (heads.length > 1) {
      var ol = document.createElement("ol");
      Array.prototype.forEach.call(heads, function (h) {
        var li = document.createElement("li");
        var a = document.createElement("a");
        a.href = "#" + h.id;
        a.textContent = h.textContent;
        li.appendChild(a);
        ol.appendChild(li);
      });
      toc.appendChild(ol);
    } else {
      toc.remove();
    }
  }
})();
