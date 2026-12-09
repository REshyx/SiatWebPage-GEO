(function () {
  "use strict";
  var qs = new URLSearchParams(location.search);
  var project = qs.get("project") || "";
  var kind = qs.get("kind") || "files";
  var page = qs.get("page") || "overview";
  var embed = qs.get("embed") === "1";
  if (embed) document.body.classList.add("embed");
  var model = "";
  var slot = "信息收集";
  var board = null;
  var TITLES = { files: "展示", copy: "文案研判", selection: "选型研判" };
  var SLOTS = ["信息收集", "立项方案", "洞察汇总"];

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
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
    (board && board.plans || []).forEach(function (p) { set[p.model] = 1; });
    return Object.keys(set);
  }
  function dimMeta() { return (board && board.dim_meta) || []; }
  function dimLabel(key) {
    var hit = dimMeta().filter(function (d) { return d.key === key; })[0];
    return hit ? hit.label : String(key || "");
  }
  function scores() { return (board && board.scores) || []; }
  function scoreOf(m, s) {
    return scores().filter(function (r) { return r.model === m && (!s || r.slot === s); })[0] || null;
  }
  function plans() { return (board && board.plans) || []; }
  function planOf(m) {
    return plans().filter(function (r) { return r.model === m; })[0] || plans()[0] || null;
  }
  function repairOf(m, s) {
    return ((board && board.repairs) || []).filter(function (r) { return r.model === m && r.slot === s; })[0] || null;
  }
  // 服务器写的是 UTC 裸时间，补 Z 再格式化，别当本地时间。
  function fmtTime(v) {
    var raw = String(v || "").trim();
    if (!raw) return "";
    var text = raw.replace(" ", "T");
    if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(text)) text += "Z";
    var when = new Date(text);
    if (isNaN(when.getTime())) return raw.replace("T", " ").slice(5, 16);
    function pad(n) { return n < 10 ? "0" + n : String(n); }
    return pad(when.getMonth() + 1) + "-" + pad(when.getDate()) + " " +
      pad(when.getHours()) + ":" + pad(when.getMinutes());
  }
  function money(v) {
    var n = Number(v || 0);
    if (n >= 10000) return (n / 10000).toFixed(1) + "万";
    return String(Math.round(n));
  }
  function one(m, s) {
    return files().filter(function (f) { return f.model === m && f.slot === s; })[0] || null;
  }

  function scoreCard(rec) {
    if (!rec) return "";
    var total = Number(rec.total || 0);
    var cov = Number(rec.coverage || 0);
    var dims = rec.dims || {};
    var points = rec.points || {};
    var html = '<article class="score">';
    html += '<div class="score-top"><div><h3>' + esc(rec.slot || "") + '</h3>';
    html += '<p class="muted small">' + esc(rec.model || "") + ' · ' + esc(fmtTime(rec.at)) + '</p></div>';
    html += '<div class="score-num">' + total.toFixed(1) + '<small>/100</small></div></div>';
    html += '<p class="score-meta">覆盖 ' + Math.round(cov * 100) + '% · 最弱 ' + esc(dimLabel(rec.weakest));
    if (rec.judge && rec.judge !== rec.model) html += ' · 裁判 ' + esc(rec.judge);
    else html += ' · 自评';
    if (rec.stale) html += ' <span class="badge warn">稿子改过，分数过期</span>';
    html += '</p><div class="dims">';
    dimMeta().forEach(function (d) {
      if (!(d.key in dims)) return;
      var p = Number(points[d.key] || 0);
      var w = Number(d.weight || 1);
      var width = Math.max(0, Math.min(100, (p / w) * 100)).toFixed(1);
      html += '<div class="dim" title="' + esc(d.hint || "") + '">';
      html += '<span class="dim-label">' + esc(d.label) + '</span>';
      html += '<span class="bar"><i style="width:' + width + '%"></i></span>';
      html += '<span class="val">' + Number(dims[d.key]).toFixed(1) + '</span></div>';
    });
    html += '</div>';
    if ((rec.notes || []).length) {
      html += '<ul class="notes">' + rec.notes.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") + '</ul>';
    }
    var hard = rec.hard && (rec.hard.checks || []).length ? rec.hard : null;
    if (hard) {
      var off = hard.checks.filter(function (c) { return c.verdict !== "一致"; }).length;
      html += '<details class="hard"' + (off ? " open" : "") + '><summary>硬指标对照 · ' +
        (off ? off + " 项不一致" : "全部一致") + "</summary>";
      hard.checks.forEach(function (c) {
        var width = Math.max(0, Math.min(100, (Number(c.hard) / 10) * 100)).toFixed(1);
        html += '<div class="hard-row"><span class="dim-label">' + esc(dimLabel(c.key)) + "</span>" +
          '<span class="bar hardbar"><i style="width:' + width + '%"></i></span>' +
          '<span class="val">硬 ' + Number(c.hard).toFixed(1) + " / 模 " + Number(c.model).toFixed(1) + "</span>" +
          '<span class="badge' + (c.verdict === "一致" ? "" : " warn") + '">' + esc(c.verdict) + "</span></div>";
      });
      var st = hard.stats || {};
      var abs = (st.absolutes || []).reduce(function (acc, item) { return acc + (item.n || 0); }, 0);
      html += '<p class="muted small">数出来：' + (st.chars || 0) + " 字 · 链接 " + (st.urls || 0) +
        " · [S] " + (st.cites || 0) + " · 数字 " + (st.numbers || 0) + " · 日期 " + (st.dates || 0) +
        " · 出处词 " + (st.sourced || 0) + " · 绝对化 " + abs + "</p></details>";
    }
    if (cov < 0.999) {
      html += '<p class="muted small">还有 ' + Math.round((1 - cov) * 100) + '% 权重的维度没评。</p>';
    }
    var rep = repairOf(rec.model, rec.slot);
    html += '<div class="fix-row">';
    if (rep) {
      if (rep.status === "running") html += '<span class="badge">修补中…</span>';
      else if (rep.status === "failed") html += '<span class="badge warn">上次修补失败：' + esc(rep.error || "") + '</span>';
      else if (rep.status === "rolled_back") {
        html += '<span class="badge warn">' + esc(rep.error || "修补后分数没变好，已退回原稿") + '</span>';
      } else if (rep.status === "done") {
        html += '<span class="badge ok">上次修补 ' + Number(rep.before_total || 0).toFixed(1) +
          " → " + Number(rep.after_total || 0).toFixed(1) + '</span>';
      }
    }
    if (rec.stale) {
      html += '<span class="muted small">稿子改过了，先重新打分再修补</span>';
    } else if (rep && rep.status === "running") {
      html += '<span class="muted small">修补完会自动刷新</span>';
    } else {
      html += '<button type="button" class="fix" data-model="' + esc(rec.model) + '" data-slot="' +
        esc(rec.slot) + '">按最弱项修补</button>';
    }
    html += "</div>";
    return html + "</article>";
  }

  function planCard(rec) {
    if (!rec) return "";
    var budget = Number(rec.budget || 0);
    var spent = Number(rec.spent || 0);
    var used = budget > 0 ? Math.min(100, (spent / budget) * 100) : 0;
    var rows = rec.rows || [];
    var html = '<article class="plan">';
    html += '<div class="score-top"><div><h3>' + esc(rec.model || "") + '</h3>';
    html += '<p class="muted small">' + esc(fmtTime(rec.at)) + ' · ' + rows.length + ' 家</p></div>';
    html += '<div class="score-num">' + money(spent) + '<small>/' + money(budget) + '</small></div></div>';
    html += '<div class="budget-bar' + (rec.over ? " over" : "") + '"><i style="width:' + used.toFixed(1) + '%"></i></div>';
    html += '<p class="score-meta">剩 ' + money(rec.left);
    if (rec.over) html += ' <span class="badge warn">超预算</span>';
    if ((rec.past_days || []).length) html += ' <span class="badge warn">' + rec.past_days.length + ' 个日期早于今天</span>';
    html += ' · 阶段 ' + (rec.phases || []).map(function (p) { return esc(p); }).join(" → ") + '</p>';
    html += '<table class="plan-table"><thead><tr><th>日期</th><th>媒体</th><th>档位</th><th>阶段</th><th>价格</th></tr></thead><tbody>';
    rows.forEach(function (r) {
      html += "<tr><td>" + esc(r.day || "—") + "</td><td>" + esc(r.media) + "</td><td>" + esc(r.tier || "") +
        "</td><td>" + esc(r.phase || "") + "</td><td>" + money(r.price) + "</td></tr>";
    });
    html += "</tbody></table>";
    var reasons = rows.filter(function (r) { return r.reason; });
    if (reasons.length) {
      html += "<details><summary>为什么选这几家</summary><ul class=\"notes\">";
      html += reasons.map(function (r) {
        return "<li><b>" + esc(r.media) + "</b>：" + esc(r.reason) + "</li>";
      }).join("");
      html += "</ul></details>";
    }
    if ((rec.unknown || []).length) {
      html += '<p class="muted small">种子库里没有这些名字，已忽略：' + esc(rec.unknown.join("、")) + '</p>';
    }
    return html + "</article>";
  }

  function tierBars(rec) {
    var tiers = rec.tiers || {};
    var budget = Number(rec.budget || 0) || 1;
    var keys = Object.keys(tiers).sort();
    if (!keys.length) return "";
    return '<div class="dims">' + keys.map(function (k) {
      var val = Number(tiers[k] || 0);
      var width = Math.min(100, (val / budget) * 100).toFixed(1);
      return '<div class="dim"><span class="dim-label">' + esc(k) + '</span><span class="bar"><i style="width:' +
        width + '%"></i></span><span class="val">' + money(val) + "</span></div>";
    }).join("") + "</div>";
  }

  function renderFilters() {
    var box = $("filters");
    if (page === "overview" || page === "cross" || !board) { box.innerHTML = ""; return; }
    var ms = models();
    var html = "";
    if (ms.length) {
      html += '<label>模型 <select id="pick-model">';
      ms.forEach(function (m) { html += '<option' + (m === model ? " selected" : "") + ">" + esc(m) + "</option>"; });
      html += "</select></label>";
    }
    if (page === "one" && kind !== "selection") {
      html += '<label>文稿 <select id="pick-slot">';
      SLOTS.forEach(function (s) { html += '<option' + (s === slot ? " selected" : "") + ">" + esc(s) + "</option>"; });
      html += "</select></label>";
    }
    box.innerHTML = html;
    var pm = $("pick-model");
    if (pm) pm.addEventListener("change", function () { model = pm.value; render(); });
    var ps = $("pick-slot");
    if (ps) ps.addEventListener("change", function () { slot = ps.value; render(); });
  }

  function probeCard() {
    var rec = board && board.probe;
    var html = '<section class="section"><h2>AI 基线（实测）</h2>';
    html += '<p class="hint">用真实模型问买家问题，看 AI 现在怎么回答：品牌有没有被提到、竞品是谁。评分会拿它当对照。</p>';
    if (!rec) {
      html += '<button type="button" class="fix probe-btn">采一次 AI 基线</button></section>';
      return html;
    }
    if (rec.status === "running") {
      html += '<p class="badge">采集中…（' + (rec.models || []).length + " 个模型 × " +
        ((rec.questions || []).length || "?") + ' 个问题，约 1–2 分钟）</p></section>';
      return html;
    }
    if (rec.status === "failed") {
      html += '<p class="badge warn">上次失败：' + esc(rec.error || "") + '</p>' +
        '<button type="button" class="fix probe-btn">重新采</button></section>';
      return html;
    }
    var s = rec.summary || {};
    html += '<div class="card"><p><b>' + esc(rec.brand || "") + "</b> 在 " +
      (s.brand_hits || 0) + "/" + (s.total || 0) + " 个回答里被提到（" +
      Math.round((s.brand_rate || 0) * 100) + "%）</p>";
    html += '<p class="muted small">' + esc(fmtTime(rec.at)) + " · " + (s.models_count || 0) +
      " 个模型 · " + (s.questions || 0) + " 个问题</p>";
    var comps = s.competitors || [];
    if (comps.length) {
      html += '<table class="plan-table"><thead><tr><th>竞品</th><th>被点名</th></tr></thead><tbody>';
      comps.forEach(function (c) {
        html += "<tr><td>" + esc(c.name) + "</td><td>" + c.n + " 次</td></tr>";
      });
      html += "</tbody></table>";
    }
    var qs = [];
    (rec.runs || []).forEach(function (r) {
      var hit = qs.filter(function (x) { return x.q === r.question; })[0];
      if (!hit) { hit = { q: r.question, total: 0, brand: 0 }; qs.push(hit); }
      hit.total += 1;
      if (r.brand) hit.brand += 1;
    });
    if (qs.length) {
      html += '<table class="plan-table"><thead><tr><th>问题</th><th>提到品牌</th></tr></thead><tbody>';
      qs.forEach(function (x) {
        html += "<tr><td>" + esc(x.q) + "</td><td>" + x.brand + "/" + x.total + "</td></tr>";
      });
      html += "</tbody></table>";
    }
    html += '<button type="button" class="fix probe-btn">重新采一次</button></div></section>';
    return html;
  }

  function bindProbe() {
    document.querySelectorAll("button.probe-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        btn.disabled = true;
        btn.textContent = "采集开始…";
        fetch("/geo/api/projects/" + encodeURIComponent(project) + "/probe", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({}),
        }).then(function (res) { return res.json(); }).then(function (data) {
          if (!data.ok) throw new Error(data.error || "没开始");
          pollProbe(0);
        }).catch(function (err) {
          btn.disabled = false;
          btn.textContent = "采一次 AI 基线";
          alert(err.message);
        });
      });
    });
  }

  function pollProbe(n) {
    if (n > 90) { location.reload(); return; }
    setTimeout(function () {
      fetch("/geo/api/projects/" + encodeURIComponent(project) + "/probe")
        .then(function (res) { return res.json(); })
        .then(function (data) {
          var rec = data.probe;
          if (rec && rec.status !== "running") {
            setTimeout(function () { location.reload(); }, 800);
            return;
          }
          pollProbe(n + 1);
        })
        .catch(function () { pollProbe(n + 1); });
    }, 4000);
  }

  function overviewCopy() {
    var html = '<p class="note">分数由「GEO 评分」技能写入；没打分就只有正文。评分卡下方「按最弱项修补」只改短板，旧版留在 viz/versions。</p>';
    html += '<div class="grid">';
    models().forEach(function (m) {
      html += '<article class="card"><h2>' + esc(m) + "</h2>";
      SLOTS.forEach(function (s) {
        var f = one(m, s);
        var sc = scoreOf(m, s);
        var right = f ? f.chars + " 字" : "空";
        if (sc) right += " · " + Number(sc.total).toFixed(1) + " 分";
        html += "<p>" + esc(s) + ' <span class="muted">' + esc(right) + "</span></p>";
      });
      html += "</article>";
    });
    html += "</div>";
    if (!models().length) {
      html = '<p class="muted">还没有文稿。先在对话里让模型写完，这一栏会按模型对照。</p>';
    }
    if (scores().length) {
      html += '<section class="section"><h2>评分</h2><div class="grid scores">';
      scores().forEach(function (rec) { html += scoreCard(rec); });
      html += "</div></section>";
    } else {
      html += '<p class="hint">对话里勾上「GEO 评分」再发一句话，就会给刚落盘的稿子打一次分。</p>';
    }
    html += probeCard();
    return html;
  }

  function overviewSelection() {
    var html = '<p class="note">排期看投哪几家、多少钱、什么时候发。竞品信号没有真实采集，相关说明按「模拟」看。</p>';
    var seed = (board && board.seed) || {};
    html += '<p class="hint">媒体种子库 ' + esc(seed.count || 0) + " 家";
    var tiers = seed.tiers || {};
    var bits = Object.keys(tiers).sort().map(function (k) { return k + " " + tiers[k]; });
    if (bits.length) html += " · " + esc(bits.join(" / "));
    html += "</p>";
    if (!plans().length) {
      html += '<p class="hint">还没有排期。对话里勾上「投放排期」再发一句话，模型会按预算从种子库里选媒体。</p>';
      return html;
    }
    plans().forEach(function (rec) {
      html += planCard(rec);
      html += tierBars(rec);
    });
    return html;
  }

  function intraCopy() {
    if (!model) return '<p class="muted">没有模型</p>';
    var html = "";
    var sc = scoreOf(model, board.focus) || scoreOf(model);
    if (sc) html += '<section class="section"><h2>评分</h2>' + scoreCard(sc) + "</section>";
    SLOTS.forEach(function (s) {
      var f = one(model, s);
      html += '<article class="doc"><h2>' + esc(s) + "</h2>";
      if (!f || !f.excerpt) html += '<p class="muted">空</p>';
      else {
        if (f.headings.length) html += '<p class="muted">' + esc(f.headings.join(" · ")) + "</p>";
        html += md(f.excerpt);
      }
      html += "</article>";
    });
    return html;
  }

  function intraSelection() {
    var rec = planOf(model);
    if (!rec) return '<p class="muted">没有排期</p>';
    var html = planCard(rec) + tierBars(rec);
    var byPhase = {};
    (rec.rows || []).forEach(function (r) {
      var key = r.phase || "未分阶段";
      (byPhase[key] = byPhase[key] || []).push(r);
    });
    Object.keys(byPhase).forEach(function (phase) {
      html += '<article class="doc"><h2>' + esc(phase) + "</h2><ul class=\"notes\">";
      byPhase[phase].forEach(function (r) {
        html += "<li><b>" + esc(r.media) + "</b>（" + esc(r.tier) + "，" + money(r.price) + " 元，" + esc(r.day || "日期待定") + "）<br>" +
          esc(r.reason || "没有写理由") + "</li>";
      });
      html += "</ul></article>";
    });
    return html;
  }

  function crossCopy() {
    var html = '<p class="muted">这里只做对照：跨模型的分数和重复引用。模型之间不合并成一份稿。</p>';
    if (scores().length) {
      html += '<table><thead><tr><th>模型</th><th>文稿</th><th>总分</th><th>覆盖</th><th>最弱</th></tr></thead><tbody>';
      scores().slice().sort(function (a, b) { return Number(b.total) - Number(a.total); }).forEach(function (sc) {
        html += "<tr><td>" + esc(sc.model) + "</td><td>" + esc(sc.slot) + "</td><td>" + Number(sc.total).toFixed(1) +
          "</td><td>" + Math.round(Number(sc.coverage || 0) * 100) + "%</td><td>" + esc(dimLabel(sc.weakest)) + "</td></tr>";
      });
      html += "</tbody></table>";
    } else {
      html += '<p class="hint">还没有评分。</p>';
    }
    var rows = (board && board.shared_urls) || [];
    if (!rows.length) return html + "<p>还没有多个模型写到同一个链接。</p>";
    html += '<table><thead><tr><th>链接</th><th>模型</th></tr></thead><tbody>';
    rows.forEach(function (row) {
      html += '<tr><td><a href="' + esc(row.url) + '" target="_blank" rel="noreferrer">' + esc(row.url) + "</a></td><td>" +
        esc(row.models.join("、")) + "</td></tr>";
    });
    return html + "</tbody></table>";
  }

  function crossSelection() {
    var html = '<p class="muted">按档位看预算去向；同一家媒体的价格口径以种子库为准。</p>';
    if (!plans().length) return html + '<p class="hint">还没有排期。</p>';
    plans().forEach(function (rec) {
      html += '<article class="doc"><h2>' + esc(rec.model) + " · 预算 " + money(rec.budget) + "</h2>" + tierBars(rec) +
        '<p class="muted small">已分配 ' + money(rec.spent) + "，剩 " + money(rec.left) + "</p></article>";
    });
    return html;
  }

  function single() {
    if (kind === "selection") {
      var rec = planOf(model);
      if (!rec) return '<p class="muted">没有排期</p>';
      return '<article class="doc"><h2>' + esc(rec.model) + '</h2>' + planCard(rec) + "</article>";
    }
    var f = one(model, slot);
    if (!f) return '<p class="muted">这份是空的</p>';
    var html = '<article class="doc"><h2>' + esc(model + " · " + slot) + "</h2>" + md(f.body || "") + "</article>";
    var sc = scoreOf(model, slot);
    if (sc) html += scoreCard(sc);
    return html;
  }

  function bindFix() {
    document.querySelectorAll("button.fix").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var m = btn.getAttribute("data-model");
        var s = btn.getAttribute("data-slot");
        btn.disabled = true;
        btn.textContent = "修补中…";
        fetch("/geo/api/projects/" + encodeURIComponent(project) + "/repair", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ model: m, slot: s }),
        }).then(function (res) { return res.json(); }).then(function (data) {
          if (!data.ok) throw new Error(data.error || "修补没开始");
          pollRepair(data.repair.id, 0);
        }).catch(function (err) {
          btn.disabled = false;
          btn.textContent = "按最弱项修补";
          alert(err.message);
        });
      });
    });
  }

  function pollRepair(id, n) {
    if (n > 80) { location.reload(); return; }
    setTimeout(function () {
      fetch("/geo/api/projects/" + encodeURIComponent(project) + "/repairs")
        .then(function (res) { return res.json(); })
        .then(function (data) {
          var list = data.repairs || [];
          var hit = list.filter(function (r) { return r.id === id; })[0];
          if (hit && hit.status !== "running") { location.reload(); return; }
          pollRepair(id, n + 1);
        })
        .catch(function () { pollRepair(id, n + 1); });
    }, 3000);
  }

  function render() {
    if (!board) { $("main").innerHTML = '<p class="muted">读取中…</p>'; return; }
    if (!model) model = models()[0] || "";
    renderFilters();
    var html = "";
    if (page === "intra") html = kind === "selection" ? intraSelection() : intraCopy();
    else if (page === "cross") html = kind === "selection" ? crossSelection() : crossCopy();
    else if (page === "one") html = single();
    else html = kind === "selection" ? overviewSelection() : overviewCopy();
    $("main").innerHTML = html;
    bindFix();
    bindProbe();
  }

  document.querySelectorAll("#nav button").forEach(function (btn) {
    btn.classList.toggle("on", btn.getAttribute("data-page") === page);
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
    $("main").innerHTML = '<p class="muted">左侧页签切换原稿、文案研判和选型研判。文案页和选型页需要先在主页面生成。</p>';
    return;
  }
  $("sub").textContent = project;
  fetch("/geo/api/projects/" + encodeURIComponent(project) + "/board?kind=" + encodeURIComponent(kind))
    .then(function (res) { return res.json(); })
    .then(function (data) {
      if (!data.ok) throw new Error(data.error || "读取失败");
      if (data.ready === false) {
        $("main").innerHTML = '<p class="note">这一页还没有数据。回到主页面，在「分析」里切换视图，或者在工作台勾上评分 / 排期技能跑一轮。</p>';
        return;
      }
      board = data.board;
      var stamp = fmtTime(board.generated);
      $("sub").textContent = project + (stamp ? " · 读取于 " + stamp : "");
      render();
    })
    .catch(function (err) {
      $("main").innerHTML = '<p class="note">' + esc(err.message) + "</p>";
    });
})();
