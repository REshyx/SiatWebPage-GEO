(function () {
  "use strict";
  var qs = new URLSearchParams(location.search);
  var project = qs.get("project") || "";
  var kind = qs.get("kind") || "files";
  var page = "overview";
  var model = "";
  var slot = "信息收集";
  var board = null;
  var TITLES = { files: "展示", copy: "文案研判", selection: "选型研判" };

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c];
    });
  }
  if (window.marked && marked.setOptions) marked.setOptions({ gfm: true, breaks: true });
  function md(src) {
    var text = String(src || "");
    if (!window.marked) return "<pre>" + esc(text) + "</pre>";
    var d = document.createElement("div");
    d.innerHTML = marked.parse(text);
    d.querySelectorAll("script,iframe,object,style,form").forEach(function (el) { el.remove(); });
    d.querySelectorAll("*").forEach(function (el) {
      Array.from(el.attributes).forEach(function (a) {
        if (/^on/i.test(a.name)) el.removeAttribute(a.name);
        if ((a.name === "href" || a.name === "src") && /^\s*javascript:/i.test(a.value)) el.removeAttribute(a.name);
      });
    });
    d.querySelectorAll("a").forEach(function (a) {
      a.target = "_blank";
      a.rel = "noreferrer";
    });
    return '<div class="md">' + d.innerHTML + "</div>";
  }
  function files() { return (board && board.files) || []; }
  function models() {
    var set = {};
    files().forEach(function (f) { set[f.model] = 1; });
    return Object.keys(set);
  }

  function renderFilters() {
    var box = $("filters");
    if (page === "overview" || page === "cross" || !board) { box.innerHTML = ""; return; }
    var ms = models();
    var slots = ["信息收集", "立项方案", "洞察汇总"];
    var html = '<label>模型 <select id="pick-model">';
    ms.forEach(function (m) { html += '<option' + (m === model ? " selected" : "") + '>' + esc(m) + '</option>'; });
    html += '</select></label>';
    if (page === "one") {
      html += '<label>文稿 <select id="pick-slot">';
      slots.forEach(function (s) { html += '<option' + (s === slot ? " selected" : "") + '>' + esc(s) + '</option>'; });
      html += '</select></label>';
    }
    box.innerHTML = html;
    var pm = $("pick-model");
    if (pm) pm.addEventListener("change", function () { model = pm.value; render(); });
    var ps = $("pick-slot");
    if (ps) ps.addEventListener("change", function () { slot = ps.value; render(); });
  }

  function one(m, s) {
    return files().filter(function (f) { return f.model === m && f.slot === s; })[0] || null;
  }

  function overview() {
    var focus = board.focus;
    var html = "";
    if (kind === "copy") html += '<p class="note">文案页看各模型的洞察汇总，并列出信息收集里的链接。页由当前 md 生成，不改那三份稿。</p>';
    if (kind === "selection") html += '<p class="note">选型页看各模型的立项方案。竞品、预算和媒体若没写进稿里，这里就不会出现数字。</p>';
    html += '<div class="grid">';
    models().forEach(function (m) {
      html += '<article class="card"><h2>' + esc(m) + '</h2>';
      ["信息收集", "立项方案", "洞察汇总"].forEach(function (s) {
        var f = one(m, s);
        var mark = focus && focus === s ? " · 本页重点" : "";
        html += '<p>' + esc(s + mark) + '<br><span class="muted">' + (f ? f.chars + " 字 · " + f.urls.length + " 条链接" : "空") + '</span></p>';
      });
      html += '</article>';
    });
    html += '</div>';
    if (!models().length) html = '<p class="muted">还没有文稿。先在对话栏让模型写完，这一栏会按模型对照。</p>';
    return html;
  }

  function intra() {
    if (!model) return '<p class="muted">没有模型</p>';
    var html = '';
    ["信息收集", "立项方案", "洞察汇总"].forEach(function (s) {
      var f = one(model, s);
      html += '<article class="doc"><h2>' + esc(s) + '</h2>';
      if (!f || !f.excerpt) html += '<p class="muted">空</p>';
      else {
        if (f.headings.length) html += '<p class="muted">' + esc(f.headings.join(" · ")) + '</p>';
        html += md(f.excerpt);
      }
      html += '</article>';
    });
    return html;
  }

  function cross() {
    var rows = board.shared_urls || [];
    var html = '<p class="muted">多个模型写到同一个 URL 时列在这里，用来看交叉验证，不合并成一份稿。</p>';
    if (!rows.length) return html + '<p>还没有重复出现的链接。</p>';
    html += '<table><thead><tr><th>链接</th><th>模型</th></tr></thead><tbody>';
    rows.forEach(function (row) {
      html += '<tr><td><a href="' + esc(row.url) + '" target="_blank" rel="noreferrer">' + esc(row.url) + '</a></td><td>' + esc(row.models.join("、")) + '</td></tr>';
    });
    html += '</tbody></table>';
    return html;
  }

  function single() {
    var f = one(model, slot);
    if (!f) return '<p class="muted">这份是空的</p>';
    return '<article class="doc"><h2>' + esc(model + " · " + slot) + '</h2>' + md(f.body || "") + '</article>';
  }

  function render() {
    if (!models().length && page !== "overview") {
      $("main").innerHTML = '<p class="muted">没有可看的文稿</p>';
      renderFilters();
      return;
    }
    if (!model) model = models()[0] || "";
    renderFilters();
    var html = page === "intra" ? intra() : page === "cross" ? cross() : page === "one" ? single() : overview();
    $("main").innerHTML = html;
  }

  document.querySelectorAll("#nav button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll("#nav button").forEach(function (b) { b.classList.remove("on"); });
      btn.classList.add("on");
      page = btn.getAttribute("data-page");
      render();
    });
  });

  $("title").textContent = TITLES[kind] || "项目文稿";
  if (!project) {
    $("sub").textContent = "选择一个客户项目";
    $("main").innerHTML = '<p class="muted">左侧页签切换原稿、文案研判和选型研判。文案页和选型页需要先在右侧生成。</p>';
    return;
  }
  $("sub").textContent = project;
  fetch("/geo/api/projects/" + encodeURIComponent(project) + "/board?kind=" + encodeURIComponent(kind))
    .then(function (res) { return res.json(); })
    .then(function (data) {
      if (!data.ok) throw new Error(data.error || "读取失败");
      if (data.ready === false) {
        $("main").innerHTML = '<p class="note">还没有生成这一页。回到右侧点「生成文案页」或「生成选型页」。生成只读当前 md，不改三份文稿。</p>';
        return;
      }
      board = data.board;
      var stamp = String(board.generated || "").replace("T", " ").slice(0, 16);
      $("sub").textContent = project + (stamp ? " · " + stamp : "");
      render();
    })
    .catch(function (err) {
      $("main").innerHTML = '<p class="note">' + esc(err.message) + '</p>';
    });
})();
