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

  // --- 行動版抽屜選單 ---
  var navBtn = document.getElementById("navToggle");
  var sidebar = document.getElementById("sidebar");
  var scrim = document.getElementById("scrim");
  function setNav(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("open", open);
    if (scrim) scrim.hidden = !open;
    if (navBtn) navBtn.setAttribute("aria-expanded", String(open));
  }
  if (navBtn && sidebar) {
    navBtn.addEventListener("click", function () { setNav(!sidebar.classList.contains("open")); });
    sidebar.addEventListener("click", function (ev) { if (ev.target.closest("a")) setNav(false); });
  }
  if (scrim) scrim.addEventListener("click", function () { setNav(false); });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") setNav(false); });
  // 把目前頁面捲進選單可視範圍
  var act = sidebar && sidebar.querySelector("a.active");
  if (act && act.scrollIntoView && window.innerWidth > 960) {
    var r = act.getBoundingClientRect(), sr = sidebar.getBoundingClientRect();
    if (r.bottom > sr.bottom) sidebar.scrollTop += r.bottom - sr.bottom + 60;
  }

  // --- 側邊選單：目前章節底下列出本頁小節，並標示正在閱讀的那一節 ---
  var heads2 = document.querySelectorAll("main h2[id]");
  if (act && heads2.length > 1) {
    var sub = document.createElement("div");
    sub.className = "subnav";
    var subLinks = [];
    Array.prototype.forEach.call(heads2, function (h) {
      var a = document.createElement("a");
      a.href = "#" + h.id;
      a.textContent = h.textContent.replace(/#$/, "").trim();
      sub.appendChild(a);
      subLinks.push(a);
    });
    act.parentNode.insertBefore(sub, act.nextSibling);
    var spyTick = false;
    function spy() {
      var cur = -1, line = 120;
      Array.prototype.forEach.call(heads2, function (h, i) { if (h.getBoundingClientRect().top < line) cur = i; });
      subLinks.forEach(function (a, i) { a.classList.toggle("on", i === cur); });
      // 讓標示中的小節留在側邊選單的可視範圍內（只捲選單，不捲頁面）
      var on = subLinks[cur];
      if (on && window.innerWidth > 960) {
        var r = on.getBoundingClientRect(), sr = sidebar.getBoundingClientRect();
        if (r.bottom > sr.bottom - 20) sidebar.scrollTop += r.bottom - sr.bottom + 40;
        else if (r.top < sr.top + 20) sidebar.scrollTop -= sr.top - r.top + 40;
      }
      spyTick = false;
    }
    window.addEventListener("scroll", function () { if (!spyTick) { spyTick = true; requestAnimationFrame(spy); } }, { passive: true });
    spy();
  }

  // --- 寬圖在手機上改為可左右滑動，維持可讀的字級 ---
  Array.prototype.forEach.call(document.querySelectorAll("main figure > svg"), function (svg) {
    var wrap = document.createElement("div");
    wrap.className = "figscroll";
    svg.parentNode.insertBefore(wrap, svg);
    wrap.appendChild(svg);
  });

  // --- 名詞速查：即時篩選 ---
  var glIn = document.getElementById("glFilter");
  if (glIn) {
    var glRows = document.querySelectorAll("table.gl tbody tr"), glCount = document.getElementById("glCount");
    var glFilter = function () {
      var q = glIn.value.trim().toLowerCase(), n = 0;
      Array.prototype.forEach.call(glRows, function (tr) {
        // 也比對所屬段落標題，輸入「偏差」就列出整段
        var box = tr.closest(".tw"), h = box && box.previousElementSibling;
        var sec = h && h.tagName === "H2" ? h.textContent : "";
        var hit = !q || (tr.textContent + " " + sec).toLowerCase().indexOf(q) !== -1;
        tr.hidden = !hit; if (hit) n++;
      });
      Array.prototype.forEach.call(document.querySelectorAll("table.gl"), function (tb) {
        var any = tb.querySelector("tbody tr:not([hidden])");
        var box = tb.closest(".tw"), h = box && box.previousElementSibling;
        if (box) box.hidden = !any;
        if (h && h.tagName === "H2") h.hidden = !any;
      });
      glCount.textContent = q ? n + " 個符合" : glRows.length + " 個名詞";
    };
    glIn.addEventListener("input", glFilter); glFilter();
  }

  // --- 全站搜尋 ---
  var sInput = document.getElementById("searchInput");
  var sBox = document.getElementById("searchResults");
  var sIndex = null, sSel = -1;
  function esc(t) { return t.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function hl(t, terms) {
    var out = esc(t);
    terms.forEach(function (w) {
      var re = new RegExp("(" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "gi");
      out = out.replace(re, "<mark>$1</mark>");
    });
    return out;
  }
  function snippet(t, terms) {
    var low = t.toLowerCase(), at = -1;
    terms.some(function (w) { at = low.indexOf(w); return at >= 0; });
    var start = Math.max(0, at - 30);
    return (start > 0 ? "…" : "") + t.slice(start, start + 110) + (t.length > start + 110 ? "…" : "");
  }
  function search(q) {
    var terms = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) { sBox.hidden = true; return; }
    var hits = [];
    sIndex.forEach(function (e) {
      var head = (e.p + " " + e.h).toLowerCase(), body = e.t.toLowerCase(), score = 0;
      for (var i = 0; i < terms.length; i++) {
        var w = terms[i], inH = head.indexOf(w) >= 0, inB = body.indexOf(w) >= 0;
        if (!inH && !inB) return;
        score += (inH ? 10 : 0) + (inB ? 1 + Math.min(4, body.split(w).length - 2) : 0);
      }
      hits.push({ e: e, s: score });
    });
    hits.sort(function (a, b) { return b.s - a.s; });
    sSel = -1;
    if (!hits.length) { sBox.innerHTML = '<div class="empty">找不到「' + esc(q) + '」</div>'; sBox.hidden = false; return; }
    sBox.innerHTML = hits.slice(0, 12).map(function (h) {
      var e = h.e;
      return '<a href="' + e.u + '" role="option"><div class="sp">' + esc(e.p) + '</div>' +
        '<div class="sh">' + hl(e.h || e.p, terms) + '</div>' +
        '<div class="sx">' + hl(snippet(e.t, terms), terms) + '</div></a>';
    }).join("");
    sBox.hidden = false;
  }
  function loadIndex(cb) {
    if (sIndex) return cb();
    var me = document.querySelector("script[src*=\"site.js\"]");
    fetch(me ? new URL("search.json", me.src).href : "assets/search.json").then(function (r) { return r.json(); })
      .then(function (d) { sIndex = d; cb(); }).catch(function () { sIndex = []; cb(); });
  }
  if (sInput && sBox) {
    sInput.addEventListener("focus", function () { loadIndex(function () {}); });
    sInput.addEventListener("input", function () { loadIndex(function () { search(sInput.value.trim()); }); });
    sInput.addEventListener("keydown", function (ev) {
      var items = sBox.querySelectorAll("a");
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        if (!items.length) return;
        ev.preventDefault();
        sSel = (sSel + (ev.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        items.forEach(function (a, i) { a.classList.toggle("sel", i === sSel); });
        items[sSel].scrollIntoView({ block: "nearest" });
      } else if (ev.key === "Enter" && items.length) {
        ev.preventDefault();
        window.location.href = items[Math.max(0, sSel)].getAttribute("href");
      } else if (ev.key === "Escape") {
        sInput.value = ""; sBox.hidden = true; sInput.blur();
      }
    });
    document.addEventListener("click", function (ev) { if (!ev.target.closest("#search")) sBox.hidden = true; });
    document.addEventListener("keydown", function (ev) {
      var tag = (document.activeElement && document.activeElement.tagName) || "";
      if (ev.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(tag)) { ev.preventDefault(); sInput.focus(); }
    });
  }

  // --- 標題錨點：滑過顯示 #，點一下複製連結 ---
  Array.prototype.forEach.call(document.querySelectorAll("main h2[id], main h3[id]"), function (h) {
    var a = document.createElement("a");
    a.className = "anchor"; a.href = "#" + h.id; a.textContent = "#";
    a.setAttribute("aria-label", "複製這一節的連結");
    a.addEventListener("click", function () {
      var url = location.href.split("#")[0] + "#" + h.id;
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () {
        a.classList.add("copied"); setTimeout(function () { a.classList.remove("copied"); }, 1500);
      }).catch(function () {});
    });
    h.appendChild(a);
  });

  // --- 互動檢查清單：可打勾、記住進度 ---
  Array.prototype.forEach.call(document.querySelectorAll("main ul.check"), function (ul, n) {
    var key = "trinetx-check:" + location.pathname.split("/").pop() + ":" + n;
    var items = ul.querySelectorAll(":scope > li");
    if (!items.length) return;
    var state = [];
    try { state = JSON.parse(localStorage.getItem(key) || "[]"); } catch (e) { state = []; }
    ul.classList.add("live");
    var meta = document.createElement("div");
    meta.className = "check-meta";
    meta.innerHTML = '<span class="bar"><i></i></span><span class="c"></span><button type="button">重設</button>';
    ul.parentNode.insertBefore(meta, ul.nextSibling);
    function save() {
      var done = [];
      items.forEach(function (li, i) { if (li.classList.contains("done")) done.push(i); });
      try { localStorage.setItem(key, JSON.stringify(done)); } catch (e) { /* 忽略 */ }
      meta.querySelector(".c").textContent = "完成 " + done.length + " / " + items.length;
      meta.querySelector("i").style.width = (done.length / items.length * 100) + "%";
    }
    items.forEach(function (li, i) {
      li.setAttribute("role", "checkbox"); li.tabIndex = 0;
      if (state.indexOf(i) >= 0) li.classList.add("done");
      li.setAttribute("aria-checked", String(li.classList.contains("done")));
      function toggle(ev) {
        if (ev.target.closest("a")) return;
        li.classList.toggle("done");
        li.setAttribute("aria-checked", String(li.classList.contains("done")));
        save();
      }
      li.addEventListener("click", toggle);
      li.addEventListener("keydown", function (ev) { if (ev.key === " " || ev.key === "Enter") { ev.preventDefault(); toggle(ev); } });
    });
    meta.querySelector("button").addEventListener("click", function () {
      items.forEach(function (li) { li.classList.remove("done"); li.setAttribute("aria-checked", "false"); });
      save();
    });
    save();
  });

  // --- 網址帶 #小節 時，等字體與版面穩定後再定位一次（避免字體載入造成位移） ---
  function goHash() {
    if (!location.hash) return;
    var el = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (el) el.scrollIntoView({ block: "start", behavior: "auto" });
  }
  if (location.hash) {
    goHash();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { setTimeout(goHash, 30); });
  }
  // 平滑捲動只在頁面載入完成後才開啟，否則會干擾帶 # 網址的初始定位
  window.addEventListener("load", function () {
    setTimeout(function () { root.classList.add("smooth"); }, 300);
  });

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
        a.textContent = h.textContent.replace(/#$/, "").trim();
        li.appendChild(a);
        ol.appendChild(li);
      });
      toc.appendChild(ol);
    } else {
      toc.remove();
    }
  }
})();
