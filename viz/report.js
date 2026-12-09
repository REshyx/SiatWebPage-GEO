(function () {
  "use strict";

  var qs = new URLSearchParams(location.search);
  var project = qs.get("project") || "";
  var autoprint = qs.get("print") === "1";
  var board = null;
  var TARGET = 80;
  var SLOTS = ["信息收集", "立项方案", "洞察汇总"];
  var TIER_COLORS = ["#2c5282", "#4a7ab5", "#7ba3c9", "#a8c4dc", "#cfe0f3"];

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function n(v, d) {
    var x = Number(v || 0);
    return d === undefined ? String(Math.round(x)) : x.toFixed(d);
  }
  function pct(v) { return Math.round(Number(v || 0) * 100); }
  function money(v) {
    var x = Number(v || 0);
    if (x >= 10000) return (x / 10000).toFixed(1) + " 万";
    return String(Math.round(x));
  }
  function when(v) {
    var raw = String(v || "").trim();
    if (!raw) return null;
    var text = raw.replace(" ", "T");
    if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(text)) text += "Z";
    var d = new Date(text);
    return isNaN(d.getTime()) ? null : d;
  }
  function fmtDate(v) {
    var d = when(v);
    if (!d) return String(v || "").replace("T", " ").slice(0, 16) || "—";
    function pad(n) { return n < 10 ? "0" + n : String(n); }
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()) +
      " " + pad(d.getHours()) + ":" + pad(d.getMinutes());
  }
  /* 模型名太长会挤坏表格，只留最后一段 */
  function shortModel(m) {
    var parts = String(m || "").split("/");
    return parts[parts.length - 1] || String(m || "");
  }
  function cnDate(v) {
    var d = when(v);
    if (!d) return "—";
    return d.getFullYear() + " 年 " + (d.getMonth() + 1) + " 月 " + d.getDate() + " 日";
  }

  if (window.marked && marked.setOptions) marked.setOptions({ gfm: true, breaks: false });
  function md(src) {
    var text = String(src || "");
    if (!window.marked) return '<pre class="md">' + esc(text) + "</pre>";
    var d = document.createElement("div");
    d.innerHTML = marked.parse(text);
    d.querySelectorAll("script,iframe,object,style,form").forEach(function (el) { el.remove(); });
    d.querySelectorAll("*").forEach(function (el) {
      Array.prototype.forEach.call(el.attributes, function (a) {
        if (/^on/i.test(a.name)) el.removeAttribute(a.name);
        if ((a.name === "href" || a.name === "src") && /^\s*javascript:/i.test(a.value)) el.removeAttribute(a.name);
      });
    });
    d.querySelectorAll("a").forEach(function (a) { a.removeAttribute("href"); });
    return '<div class="md">' + d.innerHTML + "</div>";
  }

  /* ---------- 数据 ---------- */
  function files() { return (board && board.files) || []; }
  function models() {
    var set = {};
    files().forEach(function (f) { set[f.model] = 1; });
    ((board && board.scores) || []).forEach(function (s) { set[s.model] = 1; });
    return Object.keys(set);
  }
  function dimMeta() { return (board && board.dim_meta) || []; }
  function dimLabel(key) {
    var hit = dimMeta().filter(function (d) { return d.key === key; })[0];
    return hit ? hit.label : String(key || "");
  }
  function dimWeight(key) {
    var hit = dimMeta().filter(function (d) { return d.key === key; })[0];
    return hit ? Number(hit.weight || 0) : 0;
  }
  function scores() { return (board && board.scores) || []; }
  function scoreOf(m, s) {
    return scores().filter(function (r) { return r.model === m && (!s || r.slot === s); })[0] || null;
  }
  function bestScore() {
    var list = scores().slice().sort(function (a, b) { return Number(b.total) - Number(a.total); });
    return list[0] || null;
  }
  function plan() { return ((board && board.plans) || [])[0] || null; }
  function probe() { return (board && board.probe) || null; }
  function one(m, s) {
    return files().filter(function (f) { return f.model === m && f.slot === s; })[0] || null;
  }
  function insightOf(m) {
    var f = one(m, "洞察汇总");
    return f && f.body ? f : null;
  }
  /* 稿子末尾会记「本轮调整」，那是过程记录，不属于报告正文 */
  function stripMeta(text) {
    var lines = String(text || "").split(/\r?\n/);
    var out = [];
    for (var i = 0; i < lines.length; i += 1) {
      if (/^本轮调整[:：]/.test(lines[i].trim())) {
        while (out.length && !out[out.length - 1].trim()) out.pop();
        if (out.length && /^-{3,}$/.test(out[out.length - 1].trim())) out.pop();
        while (out.length && !out[out.length - 1].trim()) out.pop();
        continue;
      }
      out.push(lines[i]);
    }
    return out.join("\n").replace(/\s+$/, "");
  }
  function anyInsight() {
    var list = models();
    for (var i = 0; i < list.length; i += 1) {
      var f = insightOf(list[i]);
      if (f) return f;
    }
    return null;
  }
  function brandName() {
    var p = probe();
    if (p && p.brand) return p.brand;
    var agent = String((board && board.agent) || "");
    var m = agent.match(/品牌[:：]\s*([^\n，,；;]+)/);
    return m ? m[1].trim() : project;
  }
  function categoryName() {
    var p = probe();
    if (p && p.category) return p.category;
    var agent = String((board && board.agent) || "");
    var m = agent.match(/品类[:：]\s*([^\n，,；;]+)/);
    return m ? m[1].trim() : "";
  }

  /* 按权重算「这一项丢了多少分」，用来排修补顺序 */
  function losses(rec) {
    if (!rec) return [];
    var dims = rec.dims || {};
    var out = [];
    Object.keys(dims).forEach(function (k) {
      var w = dimWeight(k);
      if (!w) return;
      out.push({ key: k, label: dimLabel(k), score: Number(dims[k]), weight: w, loss: (10 - Number(dims[k])) / 10 * w });
    });
    out.sort(function (a, b) { return b.loss - a.loss; });
    return out;
  }

  function figCap(no, title, source) {
    return '<p class="cap"><b>图 ' + no + "</b>　" + esc(title) +
      '<span class="muted">　数据来源：' + esc(source) + "</span></p>";
  }
  function plain(text) {
    return '<p class="plain"><b>通俗解释：</b>' + text + "</p>";
  }

  /* ---------- 封面 ---------- */
  function cover() {
    var brand = brandName();
    var cat = categoryName();
    var subs = [cat, "生成式引擎可见性"].filter(Boolean).join(" · ");
    var nFiles = files().filter(function (f) { return f.chars > 0; }).length;
    var nScores = scores().length;
    var p = probe();
    var nProbe = p && p.status === "done" ? ((p.summary || {}).total || 0) : 0;
    var srcBits = ["本项目 " + nFiles + " 份成稿", nScores + " 次 GEO 评分"];
    if (nProbe) srcBits.push(nProbe + " 次 AI 基线问答");
    return '<section class="cover">' +
      '<p class="eyebrow">项目研究报告</p>' +
      "<h1>" + esc(brand) + "</h1>" +
      '<p class="sub">' + esc(subs || "生成式引擎可见性") + "</p>" +
      '<hr class="rule">' +
      '<p class="party">委托方：' + esc(project) + "</p>" +
      '<p class="src">数据来源：基于' + esc(srcBits.join("、")) + "等数据的汇总分析；" +
        "页面上的分数是判断分，不是实测引用率，竞品信号为模拟。</p>" +
      '<p class="src small">呈送：品牌 / 市场 / 内容团队</p>' +
      '<p class="sign">GEO 在线工作区 出品</p>' +
      '<p class="date">' + esc(cnDate((board && board.generated) || "")) + "</p>" +
      "</section>";
  }

  /* ---------- 目录 ---------- */
  function toc() {
    var items = [
      ["第一章", "结论先行：现在什么水平、差在哪、先做什么"],
      ["第二章", "文稿与评分：三份稿的完成度与十维拆解"],
      ["第三章", "缺口与内容优先级：用户会问什么、先补哪一条"],
      ["第四章", "AI 基线：真模型现在怎么回答买家问题"],
      ["第五章", "投放排期：钱花在哪、投给谁、什么时候发"],
      ["第六章", "可信度与口径：这组数字能怎么用、不能怎么用"],
      ["附录 A", "文件清单"]
    ];
    var html = '<section class="toc-page"><h2 class="toc-h">目 录</h2><ol class="toc">';
    items.forEach(function (it) {
      html += '<li><span class="n">' + esc(it[0]) + "</span>　" + esc(it[1]) + "</li>";
    });
    return html + "</ol></section>";
  }

  /* ---------- 第一章 ---------- */
  function ch1() {
    var html = '<section class="chapter"><h2 class="chapter-title">第一章　结论先行：现在什么水平、差在哪、先做什么</h2>';
    var best = bestScore();
    var target = Number((board && board.target) || TARGET);
    var nFiles = files().filter(function (f) { return f.chars > 0; }).length;
    var nScored = scores().length;

    if (!best) {
      html += "<p>本项目已有 " + nFiles + " 份成稿，但还没有跑过 GEO 评分。" +
        "没有评分就没有可比较的结论，这一章暂时只能给到「先把分打出来」这一步：在对话里勾上「GEO 评分」发一句话，" +
        "系统会在稿子落盘后单独评一轮，回来这一页就有数了。</p>";
      html += plain("这一章本来要回答「哪份好、差多少、先补什么」。现在没有分数，只能先回答「还没打过分」。");
      return html + "</section>";
    }

    var gap = target - Number(best.total);
    var lost = losses(best);
    var top = lost[0] || null;
    var weak = lost.filter(function (x) { return x.score <= 6; });

    html += "<p>本报告汇总本项目 <strong>" + nFiles + "</strong> 份成稿，其中 <strong>" + nScored +
      "</strong> 份完成了 GEO 评分。分数最高的是 <strong>" + esc(shortModel(best.model) + " · " + best.slot) +
      "</strong>，<strong>" + n(best.total, 1) + "</strong> 分；目标线 " + target + " 分，" +
      (gap > 0 ? "还差 <strong>" + n(gap, 1) + "</strong> 分。" : "已经越线。") + "</p>";

    if (top) {
      var second = lost[1] || null;
      html += "<p>按权重折算，丢分最多的一项是 <strong>" + esc(top.label) + "</strong>：" +
        "这一项在 100 分里占 " + n(top.weight) + " 分，现在只拿到 " + n(top.score * top.weight / 10, 1) +
        " 分，丢了 " + n(top.loss, 1) + " 分。" +
        (second ? "其次是 <strong>" + esc(second.label) + "</strong>，丢了 " + n(second.loss, 1) + " 分。" : "") +
        "补这两项，比分摊到十项上更划算。</p>";
    }

    html += "<p>下面三件事按顺序做：<strong>其一</strong>，把上面这项短板先补掉，页面上的「按最弱项修补」会自动重评一版，" +
      "分数没涨就退回原稿；<strong>其二</strong>，缺口和内容优先级看第三章，" +
      "那一章回答的是「用户会问什么、我们现在答不上什么」；<strong>其三</strong>，钱怎么花看第五章。</p>";

    /* 关键指标 */
    html += '<h3 class="sec">关键指标一览</h3>';
    html += '<table><thead><tr><th>指标</th><th>数值</th><th>怎么读</th></tr></thead><tbody>';
    html += "<tr><td>最高分</td><td>" + n(best.total, 1) + " / 100</td><td>" + esc(shortModel(best.model) + " · " + best.slot) + "</td></tr>";
    html += "<tr><td>目标线</td><td>" + target + " / 100</td><td>" + (gap > 0 ? "差 " + n(gap, 1) + " 分" : "已达标") + "</td></tr>";
    html += "<tr><td>覆盖面</td><td>" + pct(best.coverage) + "%</td><td>给了分的维度所占权重，没到 100% 说明还有项没评</td></tr>";
    html += "<tr><td>评分裁判</td><td>" + esc(best.judge || best.model) + "</td><td>" +
      (best.self_judged ? "自评，参考价值打折" : "非作者，交叉评分") + "</td></tr>";
    html += "<tr><td>明显短板</td><td>" + weak.length + " 项</td><td>" +
      (weak.length ? esc(weak.slice(0, 3).map(function (x) { return x.label + "（" + n(x.score, 1) + "）"; }).join("、")) : "没有低于 6 分的维度") +
      "</td></tr>";
    html += "</tbody></table>";

    html += plain("现在最好的一份是 <b>" + esc(shortModel(best.model)) + "</b> 写的「" + esc(best.slot) + "」，<b>" +
      n(best.total, 1) + "</b> 分，离目标还差 <b>" + n(Math.max(0, gap), 1) + "</b> 分" +
      (top ? "；最拖后腿的是<b>" + esc(top.label) + "</b>，补它最划算" : "") +
      "。想看「为什么这么判」翻第二章，想看「接下来写什么」翻第三章。");
    return html + "</section>";
  }

  /* ---------- 第二章 ---------- */
  function ch2() {
    var html = '<section class="chapter"><h2 class="chapter-title">第二章　文稿与评分：三份稿的完成度与十维拆解</h2>';
    var target = Number((board && board.target) || TARGET);

    /* 图 1 */
    var list = scores().slice().sort(function (a, b) { return Number(b.total) - Number(a.total); });
    if (list.length) {
      var max = Math.max.apply(null, list.map(function (r) { return Number(r.total); }).concat([100]));
      html += '<div class="figure"><p class="fig-title">各份稿的 GEO 总分</p><div class="bars">';
      list.forEach(function (r) {
        var w = Math.max(1.5, Number(r.total) / max * 100);
        var cls = Number(r.total) >= target ? "" : (Number(r.total) >= target * 0.85 ? " low" : " warn");
        html += '<div class="bar-row"><span class="bar-name">' + esc(shortModel(r.model)) +
          "<br><em>" + esc(r.slot) + "</em></span>" +
          '<span class="bar-track"><i class="bar-fill' + cls + '" style="width:' + w.toFixed(1) + '%"></i>' +
          '<i class="bar-goal" style="left:' + (target / max * 100).toFixed(1) + '%"><span>' + target + "</span></i></span>" +
          '<span class="bar-val">' + n(r.total, 1) + "</span></div>";
      });
      html += "</div>" + figCap(1, "各份稿的 GEO 总分与目标线", "项目内 scores.json，" + list.length + " 次评分") + "</div>";
    }

    /* 完成度表 */
    html += '<h3 class="sec">三份稿的完成度</h3>';
    html += '<table><thead><tr><th>模型</th><th>文稿</th><th class="num">字数</th><th class="num">链接</th>' +
      '<th class="num">总分</th><th class="num">覆盖</th><th>最弱</th></tr></thead><tbody>';
    var rows = 0;
    var empty = 0;
    models().forEach(function (m) {
      SLOTS.forEach(function (s) {
        var f = one(m, s);
        if (!f || !f.chars) { if (f) empty += 1; return; }
        var sc = scoreOf(m, s);
        rows += 1;
        html += "<tr><td>" + esc(shortModel(m)) + "</td><td>" + esc(s) + "</td>" +
          '<td class="num">' + (f.chars || 0) + "</td>" +
          '<td class="num">' + ((f.urls || []).length) + "</td>" +
          '<td class="num">' + (sc ? n(sc.total, 1) : "—") + "</td>" +
          '<td class="num">' + (sc ? pct(sc.coverage) + "%" : "—") + "</td>" +
          "<td>" + (sc ? esc(dimLabel(sc.weakest)) : "—") + "</td></tr>";
      });
    });
    if (!rows) html += '<tr><td colspan="7" class="muted">还没有文稿。</td></tr>';
    html += "</tbody></table>";
    if (empty) {
      html += '<p class="cap">另有 ' + empty + " 个位置还是空的（该模型这一份没写）。</p>";
    }

    /* 十维拆解（取最高分那份） */
    var best = bestScore();
    if (best) {
      html += '<h3 class="sec">十维拆解：' + esc(shortModel(best.model) + " · " + best.slot) + "</h3>";
      html += '<table><colgroup><col style="width:19%"><col style="width:8%"><col style="width:12%">' +
        '<col style="width:10%"><col style="width:8%"><col style="width:43%"></colgroup>' +
        '<thead><tr><th>维度</th><th class="num">权重</th><th class="num">得分</th>' +
        '<th class="num">得分率</th><th class="num">丢分</th><th>怎么看</th></tr></thead><tbody>';
      dimMeta().forEach(function (d) {
        var sc = (best.dims || {})[d.key];
        if (sc === undefined) return;
        var loss = (10 - Number(sc)) / 10 * Number(d.weight);
        var rate = Number(sc) / 10;
        html += "<tr><td class=key>" + esc(d.label) + "</td>" +
          '<td class="num">' + d.weight + "</td>" +
          '<td class="num">' + n(sc, 1) + " / 10</td>" +
          '<td class="num">' + Math.round(rate * 100) + "%</td>" +
          '<td class="num">' + n(loss, 1) + "</td>" +
          "<td>" + esc(d.hint || "") + "</td></tr>";
      });
      html += "</tbody></table>";

      var hard = best.hard && best.hard.stats;
      if (hard) {
        var abs = (hard.absolutes || []).reduce(function (a, b) { return a + (b.n || 0); }, 0);
        html += '<div class="note-box">服务端数得出来的硬指标：' + (hard.chars || 0) + " 字 · 链接 " + (hard.urls || 0) +
          " 条 · [S] 引用 " + (hard.cites || 0) + " 处 · 数字 " + (hard.numbers || 0) + " 个 · 日期 " + (hard.dates || 0) +
          " 处 · 出处词 " + (hard.sourced || 0) + " 次 · 绝对化表述 " + abs + " 处。" +
          "这组数字不参与打分，只用来和模型分对照：差 2 分以上会在第六章标出来。</div>";
      }
    }

    var top = losses(best)[0];
    html += plain("这一章是体检表。上半页看每份稿写了多长、挂了几条链接、打了几分" +
      (best ? "；下半页把 <b>" + esc(shortModel(best.model) + " · " + best.slot) + "</b> 那 <b>" +
        dimMeta().length + "</b> 项拆开看——每项本来只占几个分，分数低不一定最要紧，<b>占分大的项掉下来才最伤总分</b>" +
        (top ? "，所以真正该先补的是<b>" + esc(top.label) + "</b>" : "") + "。"
        : "。还没有评分，所以十项拆解这一页暂时空着。"));
    return html + "</section>";
  }

  /* ---------- 第三章 ---------- */
  function ch3() {
    var html = '<section class="chapter"><h2 class="chapter-title">第三章　缺口与内容优先级：用户会问什么、先补哪一条</h2>';
    var ins = anyInsight();
    if (!ins) {
      html += '<div class="note-box">还没有「洞察汇总」成稿，这一章空着。' +
        "在对话里勾上「洞察 / 汇总」技能写一轮，缺口表和内容优先级会落在这份稿里，报告直接引它的正文。</div>";
      html += plain("这一章本来要说「用户会问什么、我们现在答不上什么、先补哪一条」。稿子还没有，先说不了。");
      return html + "</section>";
    }
    html += "<p>下面引的是 <strong>" + esc(shortModel(ins.model)) + "</strong> 写的「洞察汇总」正文，未作改写。" +
      "规范口径下，缺口按「主题 / 用户会在哪种问法里撞上它 / 现在答不上什么 / 证据够不够」四列记，" +
      "优先级按问法量、证据充分度、内容形态三条排，归不进任何主题的单独标「待核」、不参与排序；" +
      "写成较早的稿子可能还是散文写法，那就按它本来的样子看。</p>";
    html += md(stripMeta(ins.body));
    html += plain("缺口表说的是<b>用户会问什么、我们现在答不上什么</b>；优先级说的是<b>先补哪一条</b>。" +
      "单独标「待核」的那些，是承认还没想清楚——记着不丢人，硬凑一个结论才丢人。");
    return html + "</section>";
  }

  /* ---------- 第四章 ---------- */
  function ch4() {
    var html = '<section class="chapter"><h2 class="chapter-title">第四章　AI 基线：真模型现在怎么回答买家问题</h2>';
    var p = probe();
    if (!p || p.status !== "done") {
      html += '<div class="note-box">还没有采集过 AI 基线。在研判面板点「采一次 AI 基线」，' +
        "系统会用真实模型回答一组买家问题，把品牌有没有被提到、竞品是谁如实记下来。</div>";
      html += plain("这一章要说「现在问 AI，它会不会提到你」。还没问过，所以还答不了。");
      return html + "</section>";
    }
    var s = p.summary || {};
    var rate = Number(s.brand_rate || 0);
    var comps = s.competitors || [];

    html += "<p>本轮基线用 <strong>" + (s.models_count || 0) + "</strong> 个模型问了 <strong>" +
      (s.questions || 0) + "</strong> 个买家问题，共 <strong>" + (s.total || 0) + "</strong> 个回答。" +
      "品牌「<strong>" + esc(p.brand || "") + "</strong>」出现在 <strong>" + (s.brand_hits || 0) + "</strong> 个回答里，" +
      "占 <strong>" + Math.round(rate * 100) + "%</strong>。</p>";

    html += '<div class="figure"><p class="fig-title">品牌在 AI 回答中的出现率</p><div class="donut-wrap">' +
      '<div class="donut" style="background:conic-gradient(#2c5282 0 ' + Math.round(rate * 100) +
      '%, #dfe7f0 ' + Math.round(rate * 100) + '% 100%)"><div class="donut-center"><b>' +
      Math.round(rate * 100) + '%</b><span>被提到</span></div></div>' +
      '<div class="legend"><div><i style="background:#2c5282"></i>提到品牌 <b>' + (s.brand_hits || 0) + "</b> 次</div>" +
      '<div><i style="background:#dfe7f0"></i>没提到 <b>' + Math.max(0, (s.total || 0) - (s.brand_hits || 0)) + "</b> 次</div>" +
      "</div></div>" + figCap(2, "品牌在 AI 回答中的出现率", "项目内 probe.json，" + (s.total || 0) + " 个回答") + "</div>";

    if (comps.length) {
      html += '<h3 class="sec">竞品被点名情况</h3>';
      html += '<table><thead><tr><th>竞品</th><th class="num">被点名</th><th>备注</th></tr></thead><tbody>';
      comps.forEach(function (c) {
        html += "<tr><td>" + esc(c.name) + '</td><td class="num">' + c.n + " 次</td><td class=muted>模拟信号，非实测市场份额</td></tr>";
      });
      html += "</tbody></table>";
    }

    var qs = [];
    (p.runs || []).forEach(function (r) {
      var hit = qs.filter(function (x) { return x.q === r.question; })[0];
      if (!hit) { hit = { q: r.question, total: 0, brand: 0 }; qs.push(hit); }
      hit.total += 1;
      if (r.brand) hit.brand += 1;
    });
    if (qs.length) {
      html += '<h3 class="sec">问题与命中</h3>';
      html += '<table><thead><tr><th>问题</th><th class="num">提到品牌</th></tr></thead><tbody>';
      qs.forEach(function (x) {
        html += "<tr><td>" + esc(x.q) + '</td><td class="num">' + x.brand + " / " + x.total + "</td></tr>";
      });
      html += "</tbody></table>";
    }

    html += '<div class="note-box">口径提醒：<b>回答是真跑出来的，问题不是采集来的</b>。' +
      "这组问题由模型按项目说明推演生成，不是真实用户搜索词。" +
      "所以上面的比例只能横向比较、看趋势，不能当成市场占有率，也不能反过来当作稿子的证据。</div>";

    html += plain("基线就是拿真模型问一遍：问这些问题，它会不会提到你、又会提到谁。" +
      "要注意的是<b>问题本身是模型推的，不是用户真搜的</b>，" +
      "所以这个百分比只能跟自己比、看变化，别拿去当市场份额讲。");
    return html + "</section>";
  }

  /* ---------- 第五章 ---------- */
  function ch5() {
    var html = '<section class="chapter"><h2 class="chapter-title">第五章　投放排期：钱花在哪、投给谁、什么时候发</h2>';
    var rec = plan();
    if (!rec) {
      html += '<div class="note-box">还没有排期。在对话里勾上「投放排期」写一轮，' +
        "系统会按媒体种子库、预算口径和已写的稿子排出一张表。</div>";
      html += plain("这一章要说「钱怎么花」。还没排过，所以还答不了。");
      return html + "</section>";
    }
    var budget = Number(rec.budget || 0);
    var spent = Number(rec.spent || 0);
    var rows = rec.rows || [];

    html += "<p>这一版排期由 <strong>" + esc(rec.model || "") + "</strong> 给出：预算 <strong>" + money(budget) +
      "</strong> 元，已分配 <strong>" + money(spent) + "</strong> 元，剩 <strong>" + money(rec.left || 0) +
      "</strong> 元，共 <strong>" + rows.length + "</strong> 家媒体" +
      ((rec.phases || []).length ? "，分 " + rec.phases.length + " 个阶段推进" : "") + "。</p>";

    /* 图：档位分布 */
    var tiers = rec.tiers || {};
    var keys = Object.keys(tiers).sort();
    if (keys.length && budget > 0) {
      var acc = 0;
      var stops = [];
      var legend = "";
      keys.forEach(function (k, i) {
        var v = Number(tiers[k] || 0);
        var from = acc;
        acc += v / budget * 100;
        var color = TIER_COLORS[i % TIER_COLORS.length];
        stops.push(color + " " + from.toFixed(2) + "% " + Math.min(100, acc).toFixed(2) + "%");
        legend += '<div><i style="background:' + color + '"></i>' + esc(k) + " <b>" + money(v) + "</b> 元（" +
          Math.round(v / budget * 100) + "%）</div>";
      });
      if (acc < 100) stops.push("#eef2f7 " + acc.toFixed(2) + "% 100%");
      html += '<div class="figure"><p class="fig-title">预算在各档位媒体上的分布</p><div class="donut-wrap">' +
        '<div class="donut" style="background:conic-gradient(' + stops.join(",") + ')"><div class="donut-center"><b>' +
        money(spent) + '</b><span>已分配 / ' + money(budget) + "</span></div></div>" +
        '<div class="legend">' + legend + "</div></div>" +
        figCap(3, "预算在各档位媒体上的分布", "项目内 plans.json，" + rows.length + " 家媒体") + "</div>";
    }

    if ((rec.phases || []).length) {
      html += '<p class="no-indent muted small">阶段：' + esc(rec.phases.join(" → ")) + "</p>";
    }

    html += '<h3 class="sec">排期明细</h3>';
    html += '<table><thead><tr><th>日期</th><th>媒体</th><th>档位</th><th>阶段</th><th class="num">价格</th></tr></thead><tbody>';
    rows.forEach(function (r) {
      html += "<tr><td>" + esc(r.day || "待定") + "</td><td>" + esc(r.media) + "</td><td>" + esc(r.tier || "") +
        "</td><td>" + esc(r.phase || "") + '</td><td class="num">' + money(r.price) + "</td></tr>";
    });
    html += "</tbody></table>";

    var reasons = rows.filter(function (r) { return r.reason; });
    if (reasons.length) {
      html += '<h3 class="sec">为什么选这几家</h3><table><thead><tr><th>媒体</th><th>理由</th></tr></thead><tbody>';
      reasons.forEach(function (r) {
        html += "<tr><td>" + esc(r.media) + "</td><td>" + esc(r.reason) + "</td></tr>";
      });
      html += "</tbody></table>";
    }

    if ((rec.unknown || []).length) {
      html += '<div class="note-box">种子库里没有这些名字，已忽略：' + esc(rec.unknown.join("、")) + "</div>";
    }
    if ((rec.past_days || []).length) {
      html += '<div class="note-box">有 ' + rec.past_days.length + " 个日期早于今天，排期需要重排。</div>";
    }

    html += plain("这一页回答<b>钱花在哪、投给谁、什么时候发</b>。媒体名和价格都来自种子库，" +
      "模型只能在这张单子里挑，不能自己编一家出来；预算超了会在这里标红。");
    return html + "</section>";
  }

  /* ---------- 第六章 ---------- */
  function ch6() {
    var html = '<section class="chapter"><h2 class="chapter-title">第六章　可信度与口径：这组数字能怎么用、不能怎么用</h2>';
    var best = bestScore();
    var p = probe();
    var rec = plan();

    html += "<p>这一章不讲结论，只交代这组数字的成色：谁评的、评了几项、哪些地方模型分和数出来的指标对不上。" +
      "把这几项讲清楚，前面几章才拿得出去。</p>";

    html += '<table><thead><tr><th>项目</th><th>情况</th><th>意味着什么</th></tr></thead><tbody>';
    if (best) {
      html += "<tr><td>评分裁判</td><td>" + esc(best.judge || best.model) + "</td><td>" +
        (best.self_judged ? "自己评自己，分数偏松的风险高" : "换了一个模型评，交叉验证") + "</td></tr>";
      html += "<tr><td>覆盖面</td><td>" + pct(best.coverage) + "%</td><td>" +
        (pct(best.coverage) >= 100 ? "十项都评了" : "还有 " + (100 - pct(best.coverage)) + "% 权重的维度没评，总分只是部分结论") +
        "</td></tr>";
      var off = ((best.hard || {}).checks || []).filter(function (c) { return c.verdict !== "一致"; });
      html += "<tr><td>硬指标对照</td><td>" + off.length + " 项不一致</td><td>" +
        (off.length ? esc(off.map(function (c) { return dimLabel(c.key) + "（模型 " + n(c.model, 1) + " / 硬 " + n(c.hard, 1) + "，判为" + c.verdict + "）"; }).join("；")) : "模型分和数出来的指标基本对得上") +
        "</td></tr>";
      if (best.stale) html += "<tr><td>分数时效</td><td>已过期</td><td>稿子在评分之后改过，分数不能直接用</td></tr>";
    } else {
      html += "<tr><td>评分</td><td>还没有</td><td>这一章的空缺要等评分跑完才能补</td></tr>";
    }
    html += "<tr><td>AI 基线</td><td>" + (p && p.status === "done" ? ((p.summary || {}).total || 0) + " 个回答" : "未采集") +
      "</td><td>" + (p && p.status === "done" ? "回答是实测，问题是模型推演，两者口径不同" : "没有基线，评分里就少一组对照") + "</td></tr>";
    html += "<tr><td>竞品信号</td><td>模拟</td><td>没有真实采集竞品数据，排期里的竞品判断不能当调研结论</td></tr>";
    html += "<tr><td>投放排期</td><td>" + (rec ? money(rec.spent) + " / " + money(rec.budget) + " 元" : "未排期") +
      "</td><td>" + (rec ? "媒体与价格来自种子库，可复核" : "没有排期数据") + "</td></tr>";
    html += "</tbody></table>";

    html += '<h3 class="sec">溯源</h3>';
    html += '<table><thead><tr><th>项</th><th>值</th></tr></thead><tbody>';
    html += "<tr><td>项目</td><td>" + esc(project) + "</td></tr>";
    html += "<tr><td>报告生成时间</td><td>" + esc(fmtDate(board.generated)) + "</td></tr>";
    html += "<tr><td>成稿数量</td><td>" + files().filter(function (f) { return f.chars > 0; }).length + " 份</td></tr>";
    html += "<tr><td>评分记录</td><td>" + scores().length + " 条</td></tr>";
    html += "<tr><td>修补记录</td><td>" + ((board.repairs || []).length) + " 条</td></tr>";
    html += "<tr><td>分数性质</td><td>判断分（0–10 分换算百分制），不是实测引用率</td></tr>";
    html += "</tbody></table>";

    html += plain("这一页是给自己挑毛病：谁评的分、评全了没有、哪些地方模型说的和数出来的对不上。" +
      "这些交代清楚了，前面几章才敢拿给客户看；藏起来，迟早被问穿。");
    return html + "</section>";
  }

  /* ---------- 附录 ---------- */
  function appendix() {
    var html = '<section class="appendix"><h2 class="chapter-title">附录 A　文件清单</h2>';
    html += "<p>本项目交付目录里的成稿，按文稿类型和模型排列。字数只统计正文，链接数只数 http(s) 地址。</p>";
    html += '<table><thead><tr><th>文稿</th><th>文件</th><th class="num">字数</th><th class="num">链接</th><th class="num">标题层级</th></tr></thead><tbody>';
    var n0 = 0;
    SLOTS.forEach(function (s) {
      files().filter(function (f) { return f.slot === s; }).forEach(function (f) {
        n0 += 1;
        html += "<tr><td>" + esc(s) + "</td><td>" + esc(f.model) + "</td>" +
          '<td class="num">' + (f.chars || 0) + "</td>" +
          '<td class="num">' + ((f.urls || []).length) + "</td>" +
          '<td class="num">' + ((f.headings || []).length) + "</td></tr>";
      });
    });
    if (!n0) html += '<tr><td colspan="5" class="muted">还没有文件。</td></tr>';
    html += "</tbody></table>";
    html += '<p class="cap">字数为 0 表示该位置还没有内容。打包下载会带走三份文稿、AGENT.md、' +
      "评分与排期的 JSON 原文、历史版本和这份汇总说明。</p>";
    return html + "</section>";
  }

  /* ---------- 组装 ---------- */
  function render() {
    if (!board) return;
    TARGET = Number(board.target || 80);
    var html = cover() + toc() + ch1() + ch2() + ch3() + ch4() + ch5() + ch6() + appendix();
    $("doc").innerHTML = html;
    document.title = brandName() + " · 项目研究报告";
  }

  $("btn-print").addEventListener("click", function () { window.print(); });
  if (project) $("link-back").href = "../index.html";

  if (!project) {
    $("doc").innerHTML = '<p class="loading">地址里没有 project 参数。从工作区的「研判」面板点「生成报告」进来。</p>';
    return;
  }

  /* 报告要的是「此刻」的项目状态，不走研判页那份缓存 */
  fetch("/geo/api/projects/" + encodeURIComponent(project) + "/board?kind=copy&fresh=1")
    .then(function (res) { return res.json(); })
    .then(function (data) {
      if (!data.ok) throw new Error(data.error || "读取失败");
      board = data.board;
      render();
      if (autoprint) setTimeout(function () { window.print(); }, 500);
    })
    .catch(function (err) {
      $("doc").innerHTML = '<p class="loading">' + esc(err.message) + "</p>";
    });
})();
