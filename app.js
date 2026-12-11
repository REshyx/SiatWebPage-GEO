(function () {
  "use strict";
  var state = {
    project: "",
    panel: "chat",
    models: [],
    skills: [],
    pickedModels: {},
    pickedSkills: {},
    chatId: "",
    chatParent: "",
    chats: [],
    messages: [],
    agentEditing: false,
    busy: false,
    docs: { files: [], scores: [], agent: "", profiles: [], models: [], slot: "信息收集", model: "", loaded: false },
    docTab: "slots",
    research: { loaded: false, data: null, timer: 0, picked: {}, pickedInit: false, open: "", detail: {}, mode: "cite" },
    analysis: { view: "analysis", board: null, loading: false, data: null, run: null, openId: "", timer: 0, reports: null, decision: null, rpTimer: 0, objKind: "report", objResult: null },
    media: { items: [], models: [], ready: true, loaded: false, sig: "", gloaded: false, gsig: "", timer: 0 },
    sources: []
  };

  function $(id) { return document.getElementById(id); }

  var ICON = {
    chat: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">' +
      '<path d="M6 4h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-4.5 3.5V16H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" ' +
      'stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>',
    copy: '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<rect x="5.75" y="5.75" width="7.5" height="7.5" rx="1.4" stroke="currentColor" stroke-width="1.3"/>' +
      '<path d="M10.5 3.75V3.4a1.15 1.15 0 0 0-1.15-1.15h-6.2A1.15 1.15 0 0 0 2 3.4v6.2' +
      'A1.15 1.15 0 0 0 3.15 10.6h.35" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>',
    inbox: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">' +
      '<path d="M4 13.5V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v7.5M4 13.5h4l1.5 2.5h5l1.5-2.5h4M4 13.5' +
      'V18a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4.5" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>'
  };

  function toast(message, bad) {
    var box = $("toasts");
    if (!box || !message) return;
    while (box.children.length >= 3) box.removeChild(box.firstChild);
    var item = document.createElement("div");
    item.className = "toast" + (bad ? " bad" : "");
    item.textContent = message;
    box.appendChild(item);
    setTimeout(function () { if (item.parentNode) item.remove(); }, bad ? 5600 : 3600);
  }

  // 服务器是 UTC，落盘的是裸时间字符串。带头时区的原样解析，不带的按 UTC 补 Z，
  // 否则浏览器会当成本地时间，整体早 8 小时。
  function parseStamp(value) {
    var raw = String(value || "").trim();
    if (!raw) return null;
    var text = raw.replace(" ", "T");
    if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(text)) text += "Z";
    var when = new Date(text);
    return isNaN(when.getTime()) ? null : when;
  }

  function pad2(n) { return n < 10 ? "0" + n : String(n); }

  function relTime(value) {
    var when = parseStamp(value);
    if (!when) return "";
    var diff = Date.now() - when.getTime();
    if (diff < 60 * 1000) return "刚刚";
    if (diff < 60 * 60 * 1000) return Math.floor(diff / 60000) + " 分钟前";
    if (diff < 24 * 60 * 60 * 1000) return Math.floor(diff / 3600000) + " 小时前";
    if (diff < 7 * 24 * 60 * 60 * 1000) return Math.floor(diff / 86400000) + " 天前";
    return (when.getMonth() + 1) + " 月 " + when.getDate() + " 日";
  }

  function shortTime(value) {
    var when = parseStamp(value);
    if (!when) return "";
    return when.getFullYear() + "-" + pad2(when.getMonth() + 1) + "-" + pad2(when.getDate()) +
      " " + pad2(when.getHours()) + ":" + pad2(when.getMinutes());
  }

  function shortStamp(value) {
    var when = parseStamp(value);
    if (!when) return "";
    return pad2(when.getMonth() + 1) + "-" + pad2(when.getDate()) + " " +
      pad2(when.getHours()) + ":" + pad2(when.getMinutes());
  }

  function clockTime(value) {
    var when = parseStamp(value);
    if (!when) return "";
    return pad2(when.getHours()) + ":" + pad2(when.getMinutes());
  }

  var follow = true;

  function nearBottom(box, pad) {
    return box.scrollHeight - box.scrollTop - box.clientHeight < (pad || 96);
  }

  // 只有本来就贴着底的人才跟着新内容滚；往上翻着看的时候别把人拽回去。
  function stickThread(force) {
    if (force) follow = true;
    if (!follow) return;
    var box = $("thread");
    box.scrollTop = box.scrollHeight;
  }

  function syncFollow() {
    var box = $("thread");
    if (box) follow = nearBottom(box);
  }

  function emptyState(opts) {
    var wrap = document.createElement("div");
    wrap.className = "empty-state";
    if (opts.icon) {
      var ico = document.createElement("div");
      ico.className = "empty-icon";
      ico.innerHTML = ICON[opts.icon] || "";
      wrap.appendChild(ico);
    }
    var title = document.createElement("h3");
    title.textContent = opts.title || "";
    wrap.appendChild(title);
    if (opts.text) {
      var p = document.createElement("p");
      p.textContent = opts.text;
      wrap.appendChild(p);
    }
    if (opts.suggests && opts.suggests.length) {
      var list = document.createElement("div");
      list.className = "suggests";
      opts.suggests.forEach(function (line) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "suggest";
        btn.textContent = line;
        btn.addEventListener("click", function () {
          var input = $("input");
          input.value = line;
          input.focus();
          try { input.setSelectionRange(line.length, line.length); } catch (err) { /* noop */ }
        });
        list.appendChild(btn);
      });
      wrap.appendChild(list);
    }
    return wrap;
  }

  function api(path, opt) {
    return fetch("/geo/api/" + path, opt).then(function (res) {
      return res.json().then(function (data) {
        if (!res.ok || data.ok === false) throw new Error(data.error || ("HTTP " + res.status));
        return data;
      });
    });
  }

  function hashId() {
    var raw = (location.hash || "").replace(/^#\/?/, "");
    if (!raw) return "";
    try { return decodeURIComponent(raw); } catch (err) { return ""; }
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c];
    });
  }

  if (window.marked && marked.setOptions) marked.setOptions({ gfm: true, breaks: true });

  function sanitize(html) {
    var d = document.createElement("div");
    d.innerHTML = html;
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
    return d.innerHTML;
  }

  function renderMd(el, src) {
    var text = String(src || "");
    el.classList.add("md");
    el.innerHTML = window.marked ? sanitize(marked.parse(text)) : esc(text).replace(/\n/g, "<br>");
  }

  // 文稿自己带的一级标题常常和界面上的名字重复，去掉一行省点纵向空间。
  function stripHeading(text, names) {
    var lines = String(text || "").split("\n");
    var match = (lines[0] || "").trim().match(/^#{1,3}\s+(.+)$/);
    if (!match) return text;
    var title = match[1].trim();
    var hit = (names || []).some(function (name) {
      if (!name) return false;
      var want = String(name).replace(/\.[a-z]+$/i, "").trim();
      return title === name || title === want;
    });
    if (!hit) return text;
    lines.shift();
    while (lines.length && !lines[0].trim()) lines.shift();
    return lines.join("\n");
  }

  function paintReply(box, src) {
    box.raw = src;
    if (box.body.classList.contains("err")) {
      box.body.textContent = src;
      return;
    }
    // 流式输出时每一小段都重新解析 Markdown 会把主线程压满，按帧合并一次。
    if (box.raf) return;
    box.raf = requestAnimationFrame(function () {
      box.raf = 0;
      renderReply(box);
    });
  }

  function renderReply(box) {
    var parsed = extractMedia(box.raw);
    renderMd(box.body, parsed.text);
    if (parsed.items.length) box.body.appendChild(mediaSuggest(parsed.items));
  }

  var MEDIA_KIND = { image: "图片", video: "视频" };

  function mediaItemsOf(parsed) {
    if (!parsed || typeof parsed !== "object" || !Array.isArray(parsed.media)) return [];
    return parsed.media.filter(function (it) {
      return it && typeof it === "object" && String(it.prompt || "").trim();
    });
  }

  // 模型把提示词放在 json 代码块里；摘出来换成卡片，正文里就不重复那一坨了。
  function extractMedia(raw) {
    var text = String(raw == null ? "" : raw);
    var out = { text: text, items: [] };
    var re = /```(?:json|media|提示词)\s*\r?\n([\s\S]*?)```/g;
    var cuts = [];
    var match;
    while ((match = re.exec(text))) {
      var parsed = null;
      try { parsed = JSON.parse(match[1].trim()); } catch (err) { parsed = null; }
      var items = mediaItemsOf(parsed);
      if (!items.length) continue;
      items.forEach(function (it) {
        if (out.items.length < 4) out.items.push(it);
      });
      cuts.push([match.index, match.index + match[0].length]);
    }
    if (!cuts.length) return out;
    var kept = "";
    var at = 0;
    cuts.forEach(function (cut) {
      kept += text.slice(at, cut[0]);
      at = cut[1];
    });
    kept += text.slice(at);
    out.text = kept.replace(/\n{3,}/g, "\n\n").trim();
    return out;
  }

  function mediaSuggest(items) {
    var box = document.createElement("div");
    box.className = "media-suggest";
    var head = document.createElement("h4");
    head.textContent = "可生成 " + items.length + " 条";
    box.appendChild(head);
    var list = document.createElement("ul");
    items.forEach(function (it) {
      var kind = it.kind === "video" || it.type === "video" ? "video" : "image";
      var li = document.createElement("li");
      var name = document.createElement("b");
      name.textContent = MEDIA_KIND[kind] + " · " + (String(it.title || "").trim() || "未命名");
      var preview = document.createElement("span");
      var prompt = String(it.prompt || "").trim();
      preview.textContent = " " + (prompt.length > 56 ? prompt.slice(0, 56) + "…" : prompt);
      li.appendChild(name);
      li.appendChild(preview);
      list.appendChild(li);
    });
    box.appendChild(list);
    var row = document.createElement("div");
    row.className = "row";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "加入媒体";
    btn.title = "放进「媒体」面板，改完就能生成";
    btn.addEventListener("click", function () {
      btn.disabled = true;
      addMedia(items, function (ok) {
        if (ok) {
          btn.textContent = "已加入";
          btn.disabled = true;
        } else {
          btn.disabled = false;
        }
      });
    });
    row.appendChild(btn);
    box.appendChild(row);
    return box;
  }

  function merge(base, extra) {
    Object.keys(extra || {}).forEach(function (key) {
      if (extra[key] !== undefined && extra[key] !== null) base[key] = extra[key];
    });
    return base;
  }

  function mediaPost(path, body) {
    return api("projects/" + encodeURIComponent(state.project) + "/media" + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {})
    });
  }

  function mediaSave(id, fields, quiet) {
    var body = merge({ action: "update" }, fields);
    return mediaPost("/" + encodeURIComponent(id), body).then(function (data) {
      var item = data.item;
      (state.media.items || []).forEach(function (row) {
        if (row.id === item.id) {
          Object.keys(item).forEach(function (key) { row[key] = item[key]; });
        }
      });
      return item;
    }).catch(function (err) {
      if (!quiet) toast(err.message, true);
      throw err;
    });
  }

  function addMedia(items, done) {
    if (!state.project) return;
    var chain = Promise.resolve();
    var ok = true;
    items.slice(0, 4).forEach(function (it) {
      chain = chain.then(function () {
        return mediaPost("", {
          kind: it.kind === "video" || it.type === "video" ? "video" : "image",
          title: it.title || "",
          prompt: it.prompt || "",
          negative: it.negative || "",
          size: it.size || "",
          duration: it.duration || "",
          resolution: it.resolution || "",
          ratio: it.ratio || "",
          ref: it.ref || ""
        });
      }).catch(function (err) {
        ok = false;
        toast(err.message, true);
      });
    });
    chain.then(function () {
      if (ok) toast("已加入媒体，改完就能生成");
      if (done) done(ok);
      loadMedia();
    });
  }

  function shortModel(name) {
    var text = String(name || "");
    var cut = text.lastIndexOf("/");
    return cut >= 0 ? text.slice(cut + 1) : text;
  }

  function fillJudge(models) {
    var sel = $("judge-select");
    if (!sel) return;
    var keep = sel.value;
    sel.innerHTML = '<option value="">自动（换一个模型）</option>';
    (models || []).forEach(function (m) {
      var opt = document.createElement("option");
      opt.value = m;
      opt.textContent = shortModel(m);
      sel.appendChild(opt);
    });
    sel.value = keep;
  }

  function goldStatus(data) {
    var report = data.report || {};
    var count = (data.cases || []).length;
    if (report.status === "running") return "校准中…（" + (report.count || count) + " 篇）";
    if (report.status === "failed") return "上次失败：" + (report.error || "");
    if (report.stale || (report.status === "done" && Number(report.count) !== count)) {
      return "样本已变（" + count + " 篇），重新校准";
    }
    if (report.status === "done" && report.mae != null) {
      var bias = Number(report.bias || 0);
      var dir = bias > 0 ? "偏松" : bias < 0 ? "偏紧" : "不偏";
      return "MAE " + report.mae + " · " + dir + " · " + report.count + " 篇";
    }
    return "样本 " + count + " 篇，还没跑过校准";
  }

  function loadGold() {
    api("goldenset").then(function (data) {
      var el = $("cal-status");
      if (!el) return;
      el.textContent = goldStatus(data);
      var report = data.report || {};
      el.title = report.judge ? "裁判 " + report.judge + " · 样本 " + (data.cases || []).length + " 篇" : "";
    }).catch(function () {
      var el = $("cal-status");
      if (el) el.textContent = "读取校准状态失败";
    });
  }

  function pollGold(n) {
    if (n > 120) return;
    setTimeout(function () {
      api("goldenset").then(function (data) {
        $("cal-status").textContent = goldStatus(data);
        if ((data.report || {}).status === "running") pollGold(n + 1);
      }).catch(function () { pollGold(n + 1); });
    }, 4000);
  }

  function agentCard(text) {
    var card = document.createElement("section");
    card.className = "agent-card";
    var head = document.createElement("div");
    head.className = "row";
    var title = document.createElement("div");
    title.className = "row";
    var h3 = document.createElement("h3");
    h3.textContent = "AGENT.md";
    var badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = "所有模型共享";
    title.appendChild(h3);
    title.appendChild(badge);
    var actions = document.createElement("div");
    actions.className = "row";
    var edit = document.createElement("button");
    edit.type = "button";
    edit.textContent = "编辑";
    var cancel = document.createElement("button");
    cancel.type = "button";
    cancel.textContent = "取消";
    cancel.hidden = true;
    var view = document.createElement("div");
    renderMd(view, stripHeading(text, ["AGENT.md"]));
    var area = document.createElement("textarea");
    area.value = text;
    area.hidden = true;
    function closeEdit() {
      state.agentEditing = false;
      area.hidden = true;
      view.hidden = false;
      cancel.hidden = true;
      edit.textContent = "编辑";
    }
    edit.addEventListener("click", function () {
      if (area.hidden) {
        state.agentEditing = true;
        area.hidden = false;
        view.hidden = true;
        cancel.hidden = false;
        edit.textContent = "保存";
        return;
      }
      api("projects/" + encodeURIComponent(state.project) + "/agent", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: area.value })
      }).then(function () {
        closeEdit();
        loadDocs().then(function () { loadSettings(); });
      }).catch(function (err) { toast(err.message, true); });
    });
    cancel.addEventListener("click", function () {
      area.value = text;
      closeEdit();
    });
    actions.appendChild(cancel);
    actions.appendChild(edit);
    head.appendChild(title);
    head.appendChild(actions);
    card.appendChild(head);
    card.appendChild(view);
    card.appendChild(area);
    return card;
  }

  function benchmarkCard(profiles) {
    var card = document.createElement("section");
    card.className = "pre-model bm-card";
    var head = document.createElement("div");
    head.className = "pre-model-head";
    var h3 = document.createElement("h3");
    h3.textContent = "标杆配方";
    var badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = profiles.length + " 份";
    head.appendChild(h3);
    head.appendChild(badge);
    card.appendChild(head);
    profiles.forEach(function (row) { card.appendChild(benchmarkItem(row)); });
    return card;
  }

  function benchmarkItem(profile) {
    var item = document.createElement("article");
    item.className = "bm-item";

    var top = document.createElement("div");
    top.className = "bm-top";
    var name = document.createElement("strong");
    name.textContent = profile.name || "未命名标杆";
    var meta = document.createElement("span");
    meta.className = "hint";
    var beats = profile.beats || [];
    var bits = [beats.length + " 段节拍"];
    if ((profile.hooks || []).length) bits.push((profile.hooks || []).length + " 条钩子");
    if (profile.created) bits.push(relTime(profile.created));
    meta.textContent = bits.join(" · ");
    var del = document.createElement("button");
    del.type = "button";
    del.textContent = "删除";
    del.addEventListener("click", function () {
      if (!window.confirm("删除「" + name.textContent + "」这份标杆配方？")) return;
      api("projects/" + encodeURIComponent(state.project) + "/benchmark/" + encodeURIComponent(profile.id), {
        method: "DELETE"
      }).then(function () {
        loadDocs().then(function () { loadSettings(); });
      })
        .catch(function (err) { toast(err.message, true); });
    });
    top.appendChild(name);
    top.appendChild(meta);
    top.appendChild(del);
    item.appendChild(top);

    if (beats.length) {
      var chain = document.createElement("p");
      chain.className = "bm-beats";
      chain.textContent = beats.map(function (b) { return b.beat; }).join(" → ");
      item.appendChild(chain);
    }
    if (profile.theme) {
      var theme = document.createElement("p");
      theme.className = "bm-line";
      theme.textContent = "主题：" + profile.theme;
      item.appendChild(theme);
    }
    if ((profile.hooks || []).length) {
      var hook = document.createElement("p");
      hook.className = "bm-line";
      hook.textContent = "钩子：" + profile.hooks[0];
      item.appendChild(hook);
    }
    return item;
  }

  var SLOT_LIST = ["信息收集", "立项方案", "洞察汇总"];

  function docFilesOf(slot) {
    return (state.docs.files || []).filter(function (f) {
      return f.slot === slot && (f.chars || 0) > 0;
    });
  }

  function docScoreOf(slot, model) {
    var hit = null;
    (state.docs.scores || []).forEach(function (rec) {
      if (rec.slot !== slot) return;
      if (model && rec.model !== model) return;
      if (!hit || Number(rec.total) > Number(hit.total)) hit = rec;
    });
    return hit;
  }

  function loadDocs() {
    var box = $("docs");
    if (!state.project) return Promise.resolve();
    if (box && !state.docs.loaded) box.innerHTML = '<p class="proj-empty">读取中…</p>';
    return Promise.all([
      api("projects/" + encodeURIComponent(state.project) + "/board?kind=files"),
      api("projects/" + encodeURIComponent(state.project) + "/benchmark").catch(function () {
        return { profiles: [] };
      })
    ]).then(function (res) {
      var board = (res[0] && res[0].board) || {};
      state.docs.files = board.files || [];
      state.docs.sources = board.sources || [];
      state.docs.scores = board.scores || [];
      state.docs.agent = board.agent || "";
      state.docs.dims = board.dim_meta || [];
      state.docs.profiles = ((res[1] || {}).profiles) || [];
      state.docs.loaded = true;
      var srcRows = board.sources || [];
      var navSrc = $("nav-sources");
      if (navSrc) {
        navSrc.setAttribute("data-count", String(srcRows.length));
        navSrc.textContent = srcRows.length ? String(srcRows.length) : "";
      }
      updateRail();
      renderDocs();
      renderStatus();
      renderChatSide();
    }).catch(function (err) {
      if (!box) return;
      box.innerHTML = "";
      box.appendChild(emptyState({ icon: "inbox", title: "读取失败", text: err.message }));
    });
  }

  function renderDocs() {
    if (state.docTab === "dump") {
      if ($("docs")) $("docs").hidden = true;
      if ($("dump")) $("dump").hidden = false;
      renderDump();
      return;
    }
    if ($("docs")) $("docs").hidden = false;
    if ($("dump")) $("dump").hidden = true;
    var box = $("docs");
    if (!box) return;
    box.innerHTML = "";

    var summary = document.createElement("div");
    summary.className = "doc-cards";
    var filled = 0;
    SLOT_LIST.forEach(function (slot) {
      var rows = docFilesOf(slot);
      if (rows.length) filled += 1;
      var best = docScoreOf(slot);
      var card = document.createElement("button");
      card.type = "button";
      card.className = "doc-card" + (state.docs.slot === slot ? " on" : "");
      card.setAttribute("role", "tab");

      var head = document.createElement("div");
      head.className = "doc-card-head";
      var name = document.createElement("strong");
      name.textContent = slot;
      head.appendChild(name);
      if (best) {
        var score = document.createElement("span");
        score.className = "doc-score";
        score.textContent = Number(best.total).toFixed(1);
        head.appendChild(score);
      }
      card.appendChild(head);

      var meta = document.createElement("p");
      meta.className = "doc-card-meta";
      if (rows.length) {
        var chars = rows.reduce(function (acc, r) { return acc + (r.chars || 0); }, 0);
        var models = {};
        var gens = 0;
        rows.forEach(function (r) { models[r.model] = 1; if (r.generated) gens += 1; });
        meta.textContent = (gens ? "dump/分析生成 · " : "") +
          Object.keys(models).length + " 个模型 · " + chars + " 字";
      } else {
        meta.textContent = "还没有内容";
      }
      card.appendChild(meta);

      var note = document.createElement("p");
      note.className = "doc-card-note";
      if (rows.length) {
        var latest = rows[rows.length - 1];
        note.textContent = shortModel(latest.model);
      } else {
        var sc = docScoreOf(slot);
        note.textContent = sc ? "只有评分，没有正文" : "在工作台让它写完这一份";
      }
      card.appendChild(note);

      card.addEventListener("click", function () {
        state.docs.slot = slot;
        state.docs.model = "";
        renderDocs();
      });
      summary.appendChild(card);
    });
    box.appendChild(summary);

    var slotNow = state.docs.slot;
    if (SLOT_LIST.indexOf(slotNow) < 0) slotNow = SLOT_LIST[0];
    var rows = docFilesOf(slotNow);

    if (!rows.length) {
      box.appendChild(emptyState({
        icon: "inbox",
        title: "这一份还是空的",
        text: "回工作台说一句要做什么，模型会把「" + slotNow + "」写到这个项目里。",
        suggests: ["把三份稿的信源核一遍，标出只有厂商口径的", "补 2025 年之后的分省招投标数据"]
      }));
      return;
    }

    var models = [];
    rows.forEach(function (r) { if (models.indexOf(r.model) < 0) models.push(r.model); });
    if (models.indexOf(state.docs.model) < 0) {
      var bestRec = docScoreOf(slotNow);
      state.docs.model = bestRec && models.indexOf(bestRec.model) >= 0 ? bestRec.model : models[models.length - 1];
    }
    var current = null;
    rows.forEach(function (r) { if (r.model === state.docs.model) current = r; });
    if (!current) current = rows[0];

    var reader = document.createElement("section");
    reader.className = "doc-reader";

    var head = document.createElement("header");
    head.className = "doc-reader-head";
    var title = document.createElement("div");
    title.className = "doc-reader-title";
    var h2 = document.createElement("h2");
    h2.textContent = slotNow;
    var chars = document.createElement("span");
    chars.className = "hint";
    chars.textContent = (current.chars || 0) + " 字 · " + shortModel(current.model);
    title.appendChild(h2);
    title.appendChild(chars);
    head.appendChild(title);

    if (models.length > 1) {
      var tabs = document.createElement("div");
      tabs.className = "pre-tabs";
      models.forEach(function (name) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.title = name;
        btn.textContent = shortModel(name);
        btn.className = name === state.docs.model ? "on" : "";
        btn.addEventListener("click", function () {
          state.docs.model = name;
          renderDocs();
        });
        tabs.appendChild(btn);
      });
      head.appendChild(tabs);
    }

    var rec = docScoreOf(slotNow, current.model);
    if (current.generated) {
      var gpill = document.createElement("span");
      gpill.className = "doc-reader-score";
      gpill.textContent = "由 dump / 分析生成";
      gpill.title = "不是模型写稿，内容来自调研 dump 或分析/决策结果";
      head.appendChild(gpill);
    }
    if (rec) {
      var pill = document.createElement("span");
      pill.className = "doc-reader-score";
      pill.textContent = "评分 " + Number(rec.total).toFixed(1);
      pill.title = "最弱：" + String(rec.weakest || "—") + " · 目标 " + (state.analysis.board && state.analysis.board.target || 80);
      head.appendChild(pill);
    }
    reader.appendChild(head);

    var body = document.createElement("div");
    body.className = "doc-reader-body";
    renderMd(body, stripHeading(current.body || "", [slotNow]));
    reader.appendChild(body);
    box.appendChild(reader);
  }

  // ---------- 调研 dump：提问单 → 采集 → 引用 / 推荐 ----------

  var DUMP_ORIGIN = { collected: "真实采集", assumed: "模型推演", user: "用户给的" };

  function dumpStat(label, value, note) {
    return '<div class="dump-stat"><b>' + esc(value) + "</b><span>" + esc(label) + "</span><em>" + esc(note) + "</em></div>";
  }

  function loadResearch(quiet) {
    if (!state.project) return Promise.resolve();
    var box = $("dump");
    if (box && !state.research.loaded && !quiet) box.innerHTML = '<p class="proj-empty">读取中…</p>';
    return api("projects/" + encodeURIComponent(state.project) + "/research").then(function (data) {
      state.research.data = data.research || null;
      state.research.loaded = true;
      var rows = (state.research.data && state.research.data.queries) || [];
      var badge = $("dump-count");
      if (badge) badge.textContent = rows.length ? String(rows.length) : "";
      if (state.docTab === "dump") renderDump();
      scheduleResearchPoll();
      return data;
    }).catch(function (err) {
      state.research.loaded = false;
      if (box) {
        box.innerHTML = "";
        box.appendChild(emptyState({ icon: "inbox", title: "读取失败", text: err.message }));
      }
    });
  }

  function runningBatch() {
    var list = (state.research.data && state.research.data.batches) || [];
    return list.filter(function (row) { return row.status === "running"; })[0] || null;
  }

  function scheduleResearchPoll() {
    if (state.research.timer) return;
    var batch = runningBatch();
    if (!batch) return;
    var at = Date.parse(String(batch.at || ""));
    if (!at || Date.now() - at > 30 * 60 * 1000) return;  // 卡住的批次不再轮询
    state.research.timer = setTimeout(function () {
      state.research.timer = 0;
      var keep = runningBatch();
      loadResearch(true).then(function () {
        if (keep && !runningBatch()) {
          toast("采集完成 · 引用和推荐已经落表");
          loadDocs();
        }
      });
    }, 2500);
  }

  function researchModels() {
    var data = state.research.data;
    return (data && data.models) || [];
  }

  function researchPicked() {
    var models = researchModels();
    if (!state.research.pickedInit && models.length) {
      state.research.picked = {};
      state.research.picked[models[0]] = 1;
      state.research.pickedInit = true;
    }
    return state.research.picked || {};
  }

  function renderDump() {
    var box = $("dump");
    if (!box) return;
    var data = state.research.data;
    if (!data) {
      box.innerHTML = "";
      box.appendChild(emptyState({
        icon: "inbox",
        title: "还没有调研数据",
        text: "先把提问加进来，选平台跑一次采集。",
        suggests: []
      }));
      return;
    }
    var st = data.stats || {};
    var by = st.byOrigin || {};
    var queries = data.queries || [];
    var runs = data.runs || [];
    var batch = runningBatch();
    var picked = researchPicked();
    var models = researchModels();

    var html = "";
    html += '<div class="dump-stats">' +
      dumpStat("提问", st.queries || 0, "真实 " + (by.collected || 0) + " · 推演 " + (by.assumed || 0) + " · 用户 " + (by.user || 0)) +
      dumpStat("采集", st.runs || 0, "成功 " + (st.ok || 0)) +
      dumpStat("引用", st.sources || 0, "去重域名 " + ((data.sourcesTop || []).length)) +
      dumpStat("推荐", st.recs || 0, "实体 " + ((data.recsTop || []).length)) +
      "</div>";

    html += '<section class="dump-card">' +
      '<header><h3>提问单</h3><p class="hint">一行一条；可写 <code>query | 意图 | 主题 | 漏斗 | 渠道</code>。' +
      "真实采集和模型推演分开标，报告里不混算。</p></header>" +
      '<textarea id="dump-input" rows="5" placeholder="示例泉水矿泉水是正规品牌吗 | 信息型 | 品牌鉴别 | 考虑期 | baidu_paa"></textarea>' +
      '<div class="dump-row">' +
      '<label>来源 <select id="dump-origin">' +
      '<option value="collected">真实采集</option><option value="assumed">模型推演</option><option value="user">用户给的</option>' +
      "</select></label>" +
      '<input id="dump-channel" placeholder="渠道，如 baidu_paa" aria-label="渠道">' +
      '<button type="button" class="mini" id="btn-dump-file">从文件导入</button>' +
      '<input type="file" id="dump-file" accept=".txt,.md,.csv,.tsv" hidden>' +
      '<button type="button" id="btn-dump-add">加入提问单</button>' +
      "</div></section>";

    var chips = models.map(function (name) {
      return '<button type="button" class="chip' + (picked[name] ? " on" : "") + '" data-plat="' + esc(name) + '" title="' + esc(name) + '">' + esc(shortModel(name)) + "</button>";
    }).join("");
    html += '<section class="dump-card">' +
      '<header><h3>采集</h3><p class="hint">每条提问 × 每个平台各问一次；回答原样存，引用按域名归类，推荐只记提及与位次。</p></header>' +
      '<div class="dump-row"><div class="chips" id="dump-platforms">' + chips + "</div>" +
      '<label>模式 <select id="dump-mode">' +
      '<option value="cite">带来源追问</option><option value="native">原生提问</option>' +
      "</select></label>" +
      '<button type="button" id="btn-dump-run"' + (batch ? " disabled" : "") + ">" +
      (batch ? "采集中…" : "跑采集") + "</button>" +
      '<span class="hint" id="dump-progress">' +
      (batch ? "进度 " + (batch.done || 0) + "/" + (batch.total || 0) : "一次最多 " + 40 + " 次调用") +
      "</span></div></section>";

    var probe = (data.probes || [])[0];
    var perModel = state.research.perModel || 20;
    html += '<section class="dump-card"><header><h3>先问模型：用户会怎么搜</h3>' +
      '<p class="hint">用上面选中的平台，各自推演用户会输入的问句；生成结果标为「模型推演」，' +
      "和真实采集的占比分开算，报告里不混。</p></header>" +
      '<div class="dump-row"><label>每个模型 <input id="dump-per" type="number" min="5" max="40" value="' +
      perModel + '"></label>' +
      '<button type="button" data-probe-run="1"' + (probe && probe.status === "running" ? " disabled" : "") + ">" +
      (probe && probe.status === "running" ? "生成中…" : "生成问句") + "</button>" +
      '<span class="hint">' + (probe
        ? "上次：" + (probe.done || 0) + "/" + (probe.total || 0) + " 个模型，新增 " + (probe.added || 0) + " 条"
        : "还没有跑过；建议先跑一次，再补真实搜索词") + "</span></div></section>";

    html += '<section class="dump-card"><header><h3>提问单（' + queries.length + '）</h3></header>';
    if (!queries.length) {
      html += '<p class="proj-empty">还没有提问。</p>';
    } else {
      html += '<table class="dump-table"><thead><tr><th>#</th><th>提问</th><th>意图 / 主题</th><th>来源</th><th>采集</th><th></th></tr></thead><tbody>';
      var runCount = {};
      runs.forEach(function (row) { runCount[row.queryId] = (runCount[row.queryId] || 0) + 1; });
      queries.forEach(function (row) {
        var tags = [row.intent, row.topic].filter(Boolean).join(" · ");
        html += "<tr>" +
          '<td class="dim">' + esc(row.id) + "</td>" +
          "<td>" + esc(row.text) + "</td>" +
          '<td class="dim">' + esc(tags || "—") + "</td>" +
          '<td class="dim">' + esc(DUMP_ORIGIN[row.origin] || row.origin || "") + (row.channel ? " · " + esc(row.channel) : "") + "</td>" +
          '<td class="dim">' + (runCount[row.id] || 0) + "</td>" +
          '<td><button type="button" class="mini" data-del-query="' + esc(row.id) + '">删</button></td>' +
          "</tr>";
      });
      html += "</tbody></table>";
    }
    html += "</section>";

    html += '<section class="dump-card"><header><h3>最近采集（' + runs.length + '）</h3>' +
      '<p class="hint">点一行看原始回答。引用数和推荐数是这一条回答里数出来的，不是估的。</p></header>';
    if (!runs.length) {
      html += '<p class="proj-empty">还没有采集记录。</p>';
    } else {
      html += '<table class="dump-table"><thead><tr><th>平台</th><th>提问</th><th>引用</th><th>推荐</th><th>品牌</th><th>时间</th></tr></thead><tbody>';
      runs.forEach(function (row) {
        html += '<tr class="dump-run" data-run="' + esc(row.id) + '">' +
          '<td class="dim">' + esc(shortModel(row.model || row.platform || "")) + "</td>" +
          "<td>" + esc(String(row.query || "").slice(0, 34)) + "</td>" +
          '<td class="dim">' + (row.citations || 0) + "</td>" +
          '<td class="dim">' + (row.recCount || 0) + "</td>" +
          '<td class="dim">' + (row.brandMentioned ? "✓" : "—") + "</td>" +
          '<td class="dim">' + esc(shortStamp(row.at) || "") + "</td></tr>";
        html += '<tr class="dump-detail" data-detail="' + esc(row.id) + '" hidden></tr>';
      });
      html += "</tbody></table>";
    }
    html += "</section>";

    var src = data.sourcesTop || [];
    var recs = data.recsTop || [];
    html += '<div class="dump-grid">';
    html += '<section class="dump-card"><header><h3>引用来源 Top</h3></header>';
    if (!src.length) html += '<p class="proj-empty">还没有引用。</p>';
    else {
      html += '<table class="dump-table"><thead><tr><th>域名</th><th>类型</th><th>次数</th></tr></thead><tbody>';
      src.forEach(function (row) {
        html += '<tr><td>' + esc(row.domain) + '</td><td class="dim">' + esc(row.type || "") + '</td><td class="dim">' + row.n + "</td></tr>";
      });
      html += "</tbody></table>";
    }
    html += "</section>";
    html += '<section class="dump-card"><header><h3>推荐实体 Top</h3></header>';
    if (!recs.length) html += '<p class="proj-empty">还没有推荐记录。</p>';
    else {
      html += '<table class="dump-table"><thead><tr><th>实体</th><th>类型</th><th>次数</th></tr></thead><tbody>';
      recs.forEach(function (row) {
        html += '<tr><td>' + esc(row.entity) + '</td><td class="dim">' +
          (row.entityType === "brand" ? "品牌" : "竞品") + '</td><td class="dim">' + row.n + "</td></tr>";
      });
      html += "</tbody></table>";
    }
    html += "</section></div>";

    box.innerHTML = html;
    var mode = $("dump-mode");
    if (mode) mode.value = state.research.mode || "cite";
  }

  function dumpImport() {
    var input = $("dump-input");
    var text = input ? input.value : "";
    if (!text.trim()) {
      toast("先把提问粘进来", true);
      return;
    }
    var origin = ($("dump-origin") && $("dump-origin").value) || "user";
    var channel = ($("dump-channel") && $("dump-channel").value.trim()) || "";
    api("projects/" + encodeURIComponent(state.project) + "/research/queries", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text, origin: origin, channel: channel })
    }).then(function (data) {
      if (input) input.value = "";
      toast("加入 " + data.added + " 条" + (data.skipped ? "，跳过重复 " + data.skipped + " 条" : ""));
      return loadResearch();
    }).catch(function (err) {
      toast(err.message, true);
    });
  }

  function dumpDelete(id) {
    api("projects/" + encodeURIComponent(state.project) + "/research/queries", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "delete", id: id })
    }).then(function () {
      return loadResearch();
    }).catch(function (err) {
      toast(err.message, true);
    });
  }

  function dumpRun() {
    var picked = Object.keys(researchPicked()).filter(function (name) { return researchPicked()[name]; });
    if (!picked.length) {
      toast("先选一个平台", true);
      return;
    }
    var mode = ($("dump-mode") && $("dump-mode").value) || "cite";
    state.research.mode = mode;
    api("projects/" + encodeURIComponent(state.project) + "/research/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platforms: picked, mode: mode })
    }).then(function (data) {
      var note = data.batch.trimmed ? "（超预算，少采 " + data.batch.trimmed + " 条）" : "";
      toast("已开始采集 · 共 " + (data.batch.total || 0) + " 次调用" + note);
      return loadResearch(true);
    }).catch(function (err) {
      toast(err.message, true);
    });
  }

  function runQueryProbe() {
    var picked = Object.keys(researchPicked()).filter(function (name) { return researchPicked()[name]; });
    if (!picked.length) {
      toast("先选一个平台", true);
      return;
    }
    var per = parseInt(($("dump-per") && $("dump-per").value) || "20", 10);
    if (!per || per < 5) per = 20;
    state.research.perModel = per;
    api("projects/" + encodeURIComponent(state.project) + "/research/probe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ models: picked, perModel: per })
    }).then(function () {
      toast("正在让 " + picked.length + " 个模型推演问句，约 30 秒");
      pollProbe(0);
    }).catch(function (err) { toast(err.message, true); });
  }

  function pollProbe(n) {
    if (n > 40) return;
    setTimeout(function () {
      loadResearch(true).then(function () {
        var probe = (((state.research.data || {}).probes) || [])[0];
        if (probe && probe.status === "running") {
          pollProbe(n + 1);
          return;
        }
        if (state.docTab === "dump") {
          toast(probe ? ("问句生成完成 · 新增 " + (probe.added || 0) + " 条") : "问句生成结束");
          renderDump();
        }
      });
    }, 3000);
  }

  function toggleRun(id, tr) {
    var next = tr.nextElementSibling;
    if (!next || next.getAttribute("data-detail") !== id) return;
    if (!next.hidden) {
      next.hidden = true;
      return;
    }
    var paint = function (detail) {
      var rows = (detail.citationRows || []).map(function (row) {
        return "[" + row.n + "] " + row.type + " · " + row.url;
      }).join("\n");
      next.innerHTML = '<td colspan="6"><div class="dump-answer"><pre>' + esc(detail.answer || "（空）") +
        "</pre>" + (rows ? '<pre class="dump-cites">' + esc(rows) + "</pre>" : "") + "</div></td>";
      next.hidden = false;
    };
    if (state.research.detail[id]) {
      paint(state.research.detail[id]);
      return;
    }
    next.innerHTML = '<td colspan="6"><p class="proj-empty">读取中…</p></td>';
    next.hidden = false;
    api("projects/" + encodeURIComponent(state.project) + "/research/runs/" + encodeURIComponent(id))
      .then(function (data) {
        state.research.detail[id] = data.run;
        paint(data.run);
      })
      .catch(function (err) {
        next.innerHTML = '<td colspan="6"><p class="proj-empty">' + esc(err.message) + "</p></td>";
      });
  }

  function onDumpClick(ev) {
    var target = ev.target;
    if (!target || !target.closest) return;
    var del = target.closest("[data-del-query]");
    if (del) {
      dumpDelete(del.getAttribute("data-del-query"));
      return;
    }
    var plat = target.closest("[data-plat]");
    if (plat) {
      var name = plat.getAttribute("data-plat");
      var picked = researchPicked();
      picked[name] = picked[name] ? 0 : 1;
      plat.classList.toggle("on", !!picked[name]);
      return;
    }
    if (target.closest("#btn-dump-add")) {
      dumpImport();
      return;
    }
    if (target.closest("#btn-dump-file")) {
      var file = $("dump-file");
      if (file) file.click();
      return;
    }
    if (target.closest("#btn-dump-run")) {
      dumpRun();
      return;
    }
    if (target.closest("[data-probe-run]")) {
      runQueryProbe();
      return;
    }
    var run = target.closest("[data-run]");
    if (run) {
      toggleRun(run.getAttribute("data-run"), run);
    }
  }

  function onDumpChange(ev) {
    var target = ev.target;
    if (!target || target.id !== "dump-file") return;
    var file = target.files && target.files[0];
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      var input = $("dump-input");
      if (input) input.value = String(reader.result || "").slice(0, 200000);
      toast("已读入 " + file.name + "，确认后点「加入提问单」");
    };
    reader.readAsText(file, "utf-8");
  }

  function modelSlug(name) {
    return String(name || "").replace(/[^A-Za-z0-9._+-]+/g, "_").replace(/^[._]+|[._]+$/g, "").slice(0, 64);
  }

  function rulesCard() {
    var card = document.createElement("section");
    card.className = "agent-card";
    var h = document.createElement("h3");
    h.textContent = "各模型产出规则";
    var hint = document.createElement("p");
    hint.className = "hint";
    hint.textContent = "每个模型一份，只影响它自己的产出；旧版会存进 agents/history，可回滚。";
    card.appendChild(h);
    card.appendChild(hint);

    var pick = document.createElement("select");
    pick.className = "rules-pick";
    (state.models || []).forEach(function (m) {
      var opt = document.createElement("option");
      opt.value = modelSlug(m);
      opt.textContent = shortModel(m);
      pick.appendChild(opt);
    });
    var area = document.createElement("textarea");
    area.className = "rules-area";
    area.rows = 6;
    area.placeholder = "# 产出规则\n\n- 结论必须带数字，数字只能来自 dump\n- 不确定的写「需要补充采集」";
    var row = document.createElement("div");
    row.className = "row";
    var note = document.createElement("span");
    note.className = "hint";
    note.textContent = "只写「这个模型该怎么产出」，不要写项目事实。";
    var save = document.createElement("button");
    save.type = "button";
    save.textContent = "保存规则";
    var evolve = document.createElement("button");
    evolve.type = "button";
    evolve.className = "mini";
    evolve.textContent = "生成进化建议";
    evolve.title = "读最近的分析与报告，重写这个模型的规则；确认后才保存";
    row.appendChild(note);
    row.appendChild(evolve);
    row.appendChild(save);

    function load(slug) {
      api("projects/" + encodeURIComponent(state.project) + "/rules/" + encodeURIComponent(slug))
        .then(function (data) { area.value = data.text || ""; })
        .catch(function () { area.value = ""; });
    }
    pick.addEventListener("change", function () { load(pick.value); });
    save.addEventListener("click", function () {
      api("projects/" + encodeURIComponent(state.project) + "/rules", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slug: pick.value, text: area.value })
      }).then(function () { toast("规则已保存"); })
        .catch(function (err) { toast(err.message, true); });
    });
    evolve.addEventListener("click", function () {
      evolve.disabled = true;
      evolve.textContent = "生成中…";
      api("projects/" + encodeURIComponent(state.project) + "/rules/" +
          encodeURIComponent(pick.value) + "/evolve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}"
      }).then(function (data) {
        var ev = data.evolve || {};
        area.value = ev.rules || area.value;
        note.textContent = (ev.changes || []).length
          ? "建议：" + ev.changes.join("；") + "（确认后点保存规则）"
          : "已生成新版本，确认后点保存规则";
        toast("进化建议已生成，确认后保存");
      }).catch(function (err) {
        toast(err.message, true);
      }).then(function () {
        evolve.disabled = false;
        evolve.textContent = "生成进化建议";
      });
    });
    card.appendChild(pick);
    card.appendChild(area);
    card.appendChild(row);
    if (pick.value) load(pick.value);
    return card;
  }

  function loadSettings() {
    var box = $("settings");
    if (!box) return;
    var paint = function () {
      box.innerHTML = "";
      var head = document.createElement("header");
      head.className = "settings-head";
      var h2 = document.createElement("h2");
      h2.textContent = "项目设定";
      var hint = document.createElement("p");
      hint.className = "hint";
      hint.textContent = "AGENT.md 是所有模型共享的项目底稿；标杆配方会在下一轮写稿时注入节拍、钩子和语气。";
      head.appendChild(h2);
      head.appendChild(hint);
      box.appendChild(head);
      box.appendChild(agentCard(state.docs.agent || ""));
      box.appendChild(rulesCard());
      var profiles = state.docs.profiles || [];
      if (profiles.length) {
        box.appendChild(benchmarkCard(profiles));
      } else {
        var empty = document.createElement("section");
        empty.className = "agent-card";
        var t = document.createElement("h3");
        t.textContent = "标杆配方";
        var p = document.createElement("p");
        p.className = "hint";
        p.textContent = "还没有。回工作台勾上「标杆拆解」，贴一段别人的口播文案，模型会拆成节拍配方。";
        empty.appendChild(t);
        empty.appendChild(p);
        box.appendChild(empty);
      }
    };
    if (state.docs.loaded) paint();
    else loadDocs().then(paint);
  }

  function updateRail() {
    var filled = 0;
    SLOT_LIST.forEach(function (slot) { if (docFilesOf(slot).length) filled += 1; });
    var docs = $("nav-docs");
    if (docs) docs.textContent = filled + "/3";
    var media = $("nav-media");
    if (media) {
      var count = (state.media.items || []).filter(function (it) { return it.file; }).length;
      media.textContent = count ? String(count) : "";
    }
    var src = $("nav-sources");
    if (src) {
      var n = Number(src.getAttribute("data-count") || 0);
      src.textContent = n ? String(n) : "";
    }
  }

  function dimLabel(key) {
    var hit = null;
    (state.docs.dims || []).forEach(function (d) { if (d.key === key) hit = d; });
    return hit ? hit.label : String(key || "");
  }

  function money(v) {
    var n = Number(v || 0);
    if (n >= 10000) return (n / 10000).toFixed(1) + " 万";
    return String(Math.round(n));
  }

  function statusCell(label, value, tone) {
    var cell = document.createElement("span");
    cell.className = "tb-cell" + (tone ? " " + tone : "");
    var k = document.createElement("em");
    k.textContent = label;
    var v = document.createElement("b");
    v.textContent = value;
    cell.appendChild(k);
    cell.appendChild(v);
    return cell;
  }

  function renderStatus() {
    var box = $("tb-status");
    if (!box) return;
    box.innerHTML = "";
    var filled = SLOT_LIST.filter(function (s) { return docFilesOf(s).length; }).length;
    box.appendChild(statusCell("三份稿", filled + "/3", filled === 3 ? "ok" : filled ? "warn" : ""));
    var rec = docScoreOf("洞察汇总") || docScoreOf("立项方案") || docScoreOf("信息收集");
    if (rec) {
      var total = Number(rec.total) || 0;
      box.appendChild(statusCell("最近评分", total.toFixed(1) + " · " + rec.slot, total >= 80 ? "ok" : "warn"));
      if (rec.weakest) box.appendChild(statusCell("最弱", dimLabel(rec.weakest), "warn"));
    } else {
      box.appendChild(statusCell("评分", "还没跑"));
    }
    var empty = SLOT_LIST.filter(function (s) { return !docFilesOf(s).length; });
    if (empty.length) {
      box.appendChild(statusCell("待补", empty.length === 3 ? "三份都没写" : empty.join(" / ")));
    }
  }

  function renderChatSide() {
    var box = $("chat-side");
    if (!box) return;
    box.innerHTML = "";

    var group = document.createElement("div");
    group.className = "side-group";
    var h = document.createElement("h4");
    h.textContent = "三份稿";
    group.appendChild(h);
    SLOT_LIST.forEach(function (slot) {
      var rows = docFilesOf(slot);
      var row = document.createElement("button");
      row.type = "button";
      row.className = "side-doc" + (rows.length ? "" : " off");
      var dot = document.createElement("i");
      var name = document.createElement("span");
      name.textContent = slot;
      var meta = document.createElement("em");
      if (rows.length) {
        var chars = rows.reduce(function (a, r) { return a + (r.chars || 0); }, 0);
        meta.textContent = chars + " 字";
      } else {
        meta.textContent = "空";
      }
      row.appendChild(dot);
      row.appendChild(name);
      row.appendChild(meta);
      row.addEventListener("click", function () { showPanel("docs"); });
      group.appendChild(row);
    });
    box.appendChild(group);

    var score = docScoreOf("洞察汇总") || docScoreOf("立项方案") || docScoreOf("信息收集");
    var g2 = document.createElement("div");
    g2.className = "side-group";
    var h2 = document.createElement("h4");
    h2.textContent = "最近评分";
    g2.appendChild(h2);
    if (score) {
      var big = document.createElement("div");
      big.className = "side-score";
      var b = document.createElement("b");
      b.textContent = Number(score.total).toFixed(1);
      var s = document.createElement("span");
      s.textContent = "/100 · " + score.slot;
      big.appendChild(b);
      big.appendChild(s);
      g2.appendChild(big);
      var weak = document.createElement("p");
      weak.className = "side-note";
      weak.textContent = "最弱：" + dimLabel(score.weakest);
      g2.appendChild(weak);
    } else {
      var p = document.createElement("p");
      p.className = "side-note";
      p.textContent = "还没有评分。在工作台勾上「GEO 评分」跑一轮。";
      g2.appendChild(p);
    }
    var open = document.createElement("button");
    open.type = "button";
    open.className = "side-link";
    open.textContent = "去分析 →";
    open.addEventListener("click", function () { showPanel("analysis"); });
    g2.appendChild(open);
    box.appendChild(g2);

    var g3 = document.createElement("div");
    g3.className = "side-group";
    var h3 = document.createElement("h4");
    h3.textContent = "项目";
    g3.appendChild(h3);
    var navSrc = $("nav-sources");
    var srcCount = navSrc ? Number(navSrc.getAttribute("data-count") || 0) : 0;
    var mediaCount = (state.media.items || []).filter(function (it) { return it.file; }).length;
    var line = document.createElement("p");
    line.className = "side-note";
    line.textContent = "资料 " + srcCount + " 份 · 媒体成品 " + mediaCount + " 个";
    g3.appendChild(line);
    box.appendChild(g3);
  }

  function analysisUrl(view) {
    return "viz/index.html?project=" + encodeURIComponent(state.project) +
      "&kind=" + encodeURIComponent(view) + "&embed=1&t=" + Date.now();
  }

  function renderAnalysisKpis() {
    var box = $("analysis-kpis");
    if (!box) return;
    box.innerHTML = "";
    var board = state.analysis.board || {};
    if (state.analysis.view === "analysis") {
      var dump = (state.analysis.data && state.analysis.data.dump) || {};
      box.appendChild(kpi("提问单", dump.queries || 0, " 条", "真实 / 推演 / 用户分开统计", ""));
      box.appendChild(kpi("采集", dump.runs || 0, " 次", "回答原样存，可展开", ""));
      box.appendChild(kpi("引用", dump.sources || 0, " 条", "按域名确定性归类", ""));
      box.appendChild(kpi("推荐", dump.recs || 0, " 条", "只记提及与位次", ""));
      return;
    }
    var target = Number(board.target) || 80;
    var best = null;
    (board.scores || []).forEach(function (r) {
      if (!best || Number(r.total) > Number(best.total)) best = r;
    });

    function kpi(label, value, unit, desc, tone) {
      var card = document.createElement("div");
      card.className = "kpi" + (tone ? " " + tone : "");
      var k = document.createElement("span");
      k.className = "kpi-k";
      k.textContent = label;
      var v = document.createElement("div");
      v.className = "kpi-v";
      v.textContent = value;
      if (unit) {
        var u = document.createElement("small");
        u.textContent = unit;
        v.appendChild(u);
      }
      card.appendChild(k);
      card.appendChild(v);
      var d = document.createElement("div");
      d.className = "kpi-d";
      d.textContent = desc || "";
      card.appendChild(d);
      return card;
    }

    if (best) {
      box.appendChild(kpi("综合评分", Number(best.total).toFixed(1), " / 100",
        "目标 " + target + " · 覆盖 " + Math.round(Number(best.coverage || 0) * 100) + "%",
        Number(best.total) < target ? "warn" : "ok"));
      box.appendChild(kpi("最弱维度", dimLabel(best.weakest) || "—", "",
        best.slot + " · " + shortModel(best.model), "warn"));
    } else {
      box.appendChild(kpi("综合评分", "—", "", "还没有评分", ""));
      box.appendChild(kpi("最弱维度", "—", "", "跑一轮 GEO 评分后才有", ""));
    }
    var plan = (board.plans || [])[0];
    if (plan) {
      var left = Math.max(0, Number(plan.budget || 0) - Number(plan.spent || 0));
      box.appendChild(kpi("投放排期", money(plan.spent), " / " + money(plan.budget),
        (plan.rows || []).length + " 家 · 剩 " + money(left), ""));
    } else {
      box.appendChild(kpi("投放排期", "—", "", "还没排期", ""));
    }
    var filled = SLOT_LIST.filter(function (s) { return docFilesOf(s).length; }).length;
    box.appendChild(kpi("文档", filled + " / 3", "", filled === 3 ? "三份齐" : "还在补",
      filled === 3 ? "ok" : "warn"));
  }

  function paintAnalysisMeta() {
    var el = $("analysis-meta");
    if (!el) return;
    if (state.analysis.view === "analysis") {
      var rows = (state.analysis.data && state.analysis.data.runs) || [];
      el.textContent = rows.length ? ("已出 " + rows.length + " 份分析 · 数字由服务端算，解读由模型写") : "还没有分析结果";
      return;
    }
    var board = state.analysis.board || {};
    var bits = [];
    var best = null;
    (board.scores || []).forEach(function (r) {
      if (!best || Number(r.total) > Number(best.total)) best = r;
    });
    if (best) {
      var who = best.judge ? "裁判 " + shortModel(best.judge) : "自评";
      bits.push(who + " · 判于 " + (shortStamp(best.at) || "—"));
    }
    if (board.generated) bits.push("读取于 " + clockTime(board.generated));
    el.textContent = bits.join(" · ");
  }

  function openAnalysis(view) {
    if (!state.project) return;
    var name = ["analysis", "copy", "selection"].indexOf(view) >= 0 ? view : "analysis";
    if (!state.docs.loaded) {
      loadDocs().then(function () { openAnalysis(name); });
      return;
    }
    state.analysis.view = name;
    document.querySelectorAll("#view-tabs button").forEach(function (btn) {
      var on = btn.getAttribute("data-view") === name;
      btn.classList.toggle("on", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });

    var frame = $("viz-judge");
    var empty = $("judge-empty");
    var v2 = $("analysis-v2");
    if (name === "analysis") {
      if (frame) frame.hidden = true;
      if (empty) empty.hidden = true;
      if (v2) v2.hidden = false;
      loadAnalysis();
      loadMedia(true);
      renderAnalysisKpis();
      paintAnalysisMeta();
      return;
    }
    if (v2) v2.hidden = true;

    var filled = SLOT_LIST.filter(function (s) { return docFilesOf(s).length; }).length;
    if (!filled) {
      if (empty) empty.hidden = false;
      if (frame) frame.hidden = true;
    } else {
      if (empty) empty.hidden = true;
      if (frame) {
        if (frame.getAttribute("data-view") !== name) {
          frame.setAttribute("data-view", name);
          frame.src = analysisUrl(name);
        }
        frame.hidden = false;
      }
    }

    // 顺手把当前稿子发布成 viz 快照，导出包里就是最新的。
    api("projects/" + encodeURIComponent(state.project) + "/reports/" + name, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).catch(function () { /* 发布失败不影响看图 */ });

    if (!state.analysis.board) {
      api("projects/" + encodeURIComponent(state.project) + "/board?kind=files")
        .then(function (data) {
          state.analysis.board = data.board || {};
          renderAnalysisKpis();
          paintAnalysisMeta();
        })
        .catch(function (err) { toast(err.message, true); });
    } else {
      renderAnalysisKpis();
      paintAnalysisMeta();
    }
  }

  // ---------- 分析方案：指标由服务端算，模型只写解读 ----------

  function anRecipeTitle(id) {
    var rows = (state.analysis.data && state.analysis.data.recipes) || [];
    var hit = rows.filter(function (r) { return r.id === id; })[0];
    return hit ? hit.title : String(id || "");
  }

  function loadAnalysis() {
    if (!state.project) return Promise.resolve();
    var base = "projects/" + encodeURIComponent(state.project);
    return Promise.all([
      api(base + "/analysis"),
      api(base + "/reports").catch(function () { return { reports: { templates: [], reports: [] } }; }),
      api(base + "/decision").catch(function () { return { decision: { runs: [], latest: null } }; })
    ]).then(function (res) {
      state.analysis.data = (res[0] && res[0].analysis) || null;
      state.analysis.reports = (res[1] && res[1].reports) || null;
      state.analysis.decision = (res[2] && res[2].decision) || null;
      renderAnalysisKpis();
      paintAnalysisMeta();
      var runs = (state.analysis.data && state.analysis.data.runs) || [];
      var target = null;
      if (state.analysis.openId) {
        target = runs.filter(function (r) { return r.id === state.analysis.openId; })[0] || null;
      }
      if (!target && runs.length) target = runs[0];
      var running = runs.filter(function (r) { return r.status === "running"; })[0];
      if (running && !state.analysis.timer) {
        state.analysis.timer = setTimeout(function () {
          state.analysis.timer = 0;
          loadAnalysis();
        }, 2500);
      }
      var rpRunning = ((state.analysis.reports || {}).reports || []).filter(function (r) {
        return r.status === "running";
      })[0];
      if (rpRunning && !state.analysis.rpTimer) {
        state.analysis.rpTimer = setTimeout(function () {
          state.analysis.rpTimer = 0;
          loadAnalysis();
        }, 4000);
      }
      var dcLatest = (state.analysis.decision || {}).latest;
      if (dcLatest && dcLatest.status === "running" && !state.analysis.rpTimer) {
        state.analysis.rpTimer = setTimeout(function () {
          state.analysis.rpTimer = 0;
          loadAnalysis();
        }, 4000);
      }
      if (!target) {
        state.analysis.run = null;
        renderAnalysisV2();
        return res[0];
      }
      state.analysis.openId = target.id;
      return loadAnalysisRun(target.id);
    }).catch(function (err) {
      toast(err.message, true);
    });
  }

  function loadAnalysisRun(id) {
    return api("projects/" + encodeURIComponent(state.project) + "/analysis/" + encodeURIComponent(id))
      .then(function (data) {
        state.analysis.run = data.run || null;
        renderAnalysisV2();
      })
      .catch(function (err) { toast(err.message, true); });
  }

  function anTable(table) {
    var head = (table.columns || []).map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("");
    var body = (table.rows || []).map(function (row) {
      return "<tr>" + row.map(function (cell) { return "<td>" + esc(cell) + "</td>"; }).join("") + "</tr>";
    }).join("");
    return '<section class="an-table"><h4>' + esc(table.title) + "</h4>" +
      '<table><thead><tr>' + head + "</tr></thead><tbody>" + body + "</tbody></table>" +
      (table.note ? '<p class="hint">' + esc(table.note) + "</p>" : "") + "</section>";
  }

  function renderAnalysisRun(run) {
    if (!run) return "";
    var html = '<article class="an-run">';
    html += '<header class="an-run-head"><h3>' + esc(anRecipeTitle(run.recipe)) + "</h3>" +
      '<span class="hint">' + esc(shortStamp(run.at) || "") + " · " +
      esc({ done: "完成", running: "进行中", failed: "失败" }[run.status] || run.status) +
      (run.interpret ? " · 带解读" : " · 只跑指标") + "</span></header>";
    if (run.status === "running" && !run.result) return html + '<p class="an-running">分析中…</p></article>';
    if (run.status === "running") html += '<p class="an-running">解读中…（指标已出，模型正在写解读）</p>';
    if (run.status === "failed") return html + '<p class="an-error">' + esc(run.error || "跑失败了") + "</p></article>";
    if (run.error) html += '<p class="an-error">' + esc(run.error) + "</p>";
    var ins = run.insights;
    if (ins) {
      html += '<p class="an-summary">' + esc(ins.summary) + "</p>";
      (ins.findings || []).forEach(function (finding) {
        html += '<div class="an-finding"><h4>' + esc(finding.title) + "</h4><p>" + esc(finding.body) + "</p>";
        if ((finding.evidence || []).length) {
          html += '<ul class="an-evidence">' + finding.evidence.map(function (ev) {
            return "<li>" + esc(ev) + "</li>";
          }).join("") + "</ul>";
        }
        html += "</div>";
      });
      if ((ins.gaps || []).length) {
        html += '<div class="an-lists"><h4>这份数据还答不了</h4><ul>' +
          ins.gaps.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>";
      }
      if ((ins.actions || []).length) {
        html += '<div class="an-lists"><h4>下一步</h4><ul>' +
          ins.actions.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>";
      }
      html += '<p class="hint">解读模型：' + esc(shortModel(ins.model)) + " · 数字全部来自下方事实与表格</p>";
    }
    var result = run.result || {};
    if ((result.facts || []).length) {
      html += '<div class="an-facts"><h4>事实清单</h4><ul>' +
        result.facts.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>";
    }
    (result.tables || []).forEach(function (table) { html += anTable(table); });
    if ((result.notes || []).length) {
      html += '<p class="an-notes">口径：' + result.notes.map(esc).join("；") + "</p>";
    }
    return html + "</article>";
  }

  function renderAnalysisV2() {
    var box = $("analysis-v2");
    if (!box) return;
    var data = state.analysis.data;
    if (!data) {
      box.innerHTML = "";
      box.appendChild(emptyState({
        icon: "inbox", title: "读取中…", text: "分析方案会在这里列出。", suggests: []
      }));
      return;
    }
    var dump = data.dump || {};
    if (!dump.queries) {
      box.innerHTML = '<div class="an-empty"><h3>还没有调研数据</h3>' +
        '<p>先去「文档 → 调研 dump」加提问、跑一次采集，再回来分析。</p>' +
        '<button type="button" class="mini" data-an-godump="1">去 dump</button></div>';
      return;
    }
    var html = '<div class="an-recipes">';
    (data.recipes || []).forEach(function (recipe) {
      var latest = (data.latest || {})[recipe.id];
      html += '<section class="an-card"><h3>' + esc(recipe.title) + "</h3>" +
        '<p class="hint">' + esc(recipe.desc) + "</p>" +
        '<p class="an-needs">需要：' + esc(recipe.needs) +
        (latest ? " · 最近 " + esc(shortStamp(latest.at) || "") : "") + "</p>" +
        '<div class="an-actions">' +
        '<button type="button" data-an-run="' + esc(recipe.id) + '" data-interpret="1">跑分析 + 解读</button>' +
        '<button type="button" class="mini" data-an-run="' + esc(recipe.id) + '" data-interpret="0">只跑指标</button>' +
        "</div></section>";
    });
    html += "</div>";

    var runs = data.runs || [];
    if (runs.length) {
      html += '<div class="an-runs">' + runs.map(function (row) {
        var on = row.id === state.analysis.openId ? " on" : "";
        return '<button type="button" class="an-run-chip' + on + '" data-an-open="' + esc(row.id) + '">' +
          esc(anRecipeTitle(row.recipe)) + " · " + esc(shortStamp(row.at) || "") +
          (row.status === "running" ? " · 进行中" : row.status === "failed" ? " · 失败" : "") + "</button>";
      }).join("") + "</div>";
    }
    html += renderAnalysisRun(state.analysis.run);
    html += renderReportBlock();
    html += renderDecisionBlock();
    html += renderObjectReviewBlock();
    box.innerHTML = html;
  }

  function renderDecisionBlock() {
    var data = state.analysis.decision;
    if (!data) return "";
    var latest = data.latest;
    var running = latest && latest.status === "running";
    var html = '<section class="an-reports"><h3>立项与投放结论</h3>' +
      '<p class="hint">由三个分析方案的指标推导：先回答做不做，再排平台优先级与预算口径。平台只从指标里出现过的那几个里选。</p>' +
      '<div class="an-actions"><button type="button" data-dc-run="1"' + (running ? " disabled" : "") + ">" +
      (running ? "生成中…" : "生成结论") + "</button></div>";
    if (latest && latest.status === "done") {
      html += '<p class="an-summary"><b>' + esc(latest.verdict) + "</b> · " + esc(latest.reason) + "</p>";
      if ((latest.focus || []).length) {
        html += '<div class="an-facts"><h4>先补什么</h4><ul>' + latest.focus.map(function (item, i) {
          return "<li><b>" + esc(item.area) + "</b> —— " + esc(item.why) + "</li>";
        }).join("") + "</ul></div>";
      }
      if ((latest.platforms || []).length) {
        html += '<table class="an-rp-table"><thead><tr><th>平台</th><th>做什么</th><th>依据</th></tr></thead><tbody>' +
          latest.platforms.map(function (item) {
            return "<tr><td>" + esc(item.platform) + "</td><td>" + esc(item.action) + "</td>" +
              '<td class="dim">' + esc(item.why) + "</td></tr>";
          }).join("") + "</tbody></table>";
      }
      if (latest.budget) html += '<p class="an-notes">预算口径：' + esc(latest.budget) + "</p>";
      if ((latest.risks || []).length) {
        html += '<div class="an-facts"><h4>风险与前提</h4><ul>' +
          latest.risks.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>";
      }
    } else if (latest && latest.status === "failed") {
      html += '<p class="an-error">' + esc(latest.error || "生成失败") + "</p>";
    } else if (!latest) {
      html += '<p class="hint">还没有结论。</p>';
    }
    return html + "</section>";
  }

  function runDecision() {
    api("projects/" + encodeURIComponent(state.project) + "/decision/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function () {
      toast("生成结论中，约 30 秒");
      if (state.analysis.rpTimer) {
        clearTimeout(state.analysis.rpTimer);
        state.analysis.rpTimer = 0;
      }
      loadAnalysis();
    }).catch(function (err) { toast(err.message, true); });
  }


  function objectOptions(kind) {
    if (kind === "report") {
      var reps = ((state.analysis.reports || {}).reports || []).filter(function (r) {
        return r.status === "done";
      });
      return reps.map(function (r) {
        return { id: r.id, label: (r.title || r.id) + " · " + (shortStamp(r.at) || "") };
      });
    }
    if (kind === "source") {
      return (state.docs.sources || []).map(function (row) {
        return { id: row.name, label: row.name };
      });
    }
    if (kind === "media") {
      return (state.media.items || []).filter(function (it) { return it.id; }).map(function (it) {
        return {
          id: it.id,
          label: String(it.title || it.prompt || it.id).slice(0, 28) + (it.file ? "" : "（草稿）")
        };
      });
    }
    return [];
  }

  function renderObjectReviewBlock() {
    var kind = state.analysis.objKind || "report";
    var opts = objectOptions(kind);
    var kinds = [["report", "报告"], ["source", "资料"], ["media", "媒体"]];
    var html = '<section class="an-reports"><h3>对象审读</h3>' +
      '<p class="hint">报告、上传资料、媒体走同一套确定性检查：有没有链接、数字、出处，有没有绝对化词。</p>' +
      '<div class="dump-row"><label>对象 <select id="obj-kind">' +
      kinds.map(function (pair) {
        return '<option value="' + pair[0] + '"' + (pair[0] === kind ? " selected" : "") + ">" + pair[1] + "</option>";
      }).join("") + "</select></label>" +
      '<label>选 <select id="obj-target">' +
      (opts.length ? opts.map(function (opt) {
        return '<option value="' + esc(opt.id) + '">' + esc(opt.label) + "</option>";
      }).join("") : '<option value="">（没有可审的对象）</option>') +
      "</select></label>" +
      '<button type="button" data-obj-run="1">审读</button></div>';
    var rv = state.analysis.objResult;
    if (rv) {
      (rv.facts || []).forEach(function (line) {
        html += '<p class="an-summary" style="margin-top:8px">' + esc(line) + "</p>";
      });
      (rv.tables || []).forEach(function (table) { html += anTable(table); });
      if ((rv.notes || []).length) {
        html += '<p class="an-notes">' + rv.notes.map(esc).join("；") + "</p>";
      }
    }
    return html + "</section>";
  }

  function reviewObject() {
    var kind = state.analysis.objKind || "report";
    var sel = $("obj-target");
    var target = sel ? sel.value : "";
    if (!target) {
      toast("先选一个对象", true);
      return;
    }
    api("projects/" + encodeURIComponent(state.project) + "/review-object", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: kind, target: target })
    }).then(function (data) {
      state.analysis.objResult = data.review || null;
      renderAnalysisV2();
    }).catch(function (err) { toast(err.message, true); });
  }

  function renderReportBlock() {
    var data = state.analysis.reports;
    if (!data) return "";
    var html = '<section class="an-reports"><h3>研究报告</h3>' +
      '<p class="hint">模板决定章节，指标来自分析结果，正文由模型写；生成后在新窗口打开可直接打印成 PDF。</p>' +
      '<div class="an-recipes">';
    (data.templates || []).forEach(function (t) {
      html += '<section class="an-card"><h3>' + esc(t.title) + "</h3>" +
        '<p class="hint">' + esc(t.subtitle) + " · " + t.chapters + " 章</p>" +
        '<p class="an-needs">数据：' + esc((t.recipes || []).join(" / ")) + "</p>" +
        '<div class="an-actions"><button type="button" data-rp-run="' + esc(t.id) + '">生成报告</button></div></section>';
    });
    html += "</div>";
    var list = data.reports || [];
    if (list.length) {
      html += '<table class="an-rp-table"><thead><tr><th>报告</th><th>时间</th><th>状态</th><th>章 / 表</th><th></th></tr></thead><tbody>';
      list.forEach(function (row) {
        var label = { done: "完成", running: "生成中", failed: "失败" }[row.status] || row.status;
        html += "<tr><td>" + esc(row.title) + "</td>" +
          '<td class="dim">' + esc(shortStamp(row.at) || "") + "</td>" +
          '<td class="dim">' + esc(label) + "</td>" +
          '<td class="dim">' + (row.chapters || 0) + " / " + (row.tables || 0) + "</td>" +
          "<td>" + (row.status === "done"
            ? '<button type="button" class="mini" data-rp-open="' + esc(row.id) + '">打开</button> ' +
              '<button type="button" class="mini" data-rp-review="' + esc(row.id) + '">审读</button>'
            : "") + "</td></tr>";
      });
      html += "</tbody></table>";
    } else {
      html += '<p class="hint">还没有报告。</p>';
    }
    html += '<div id="rp-review" class="rp-review" hidden></div></section>';
    return html;
  }

  function runReport(template) {
    api("projects/" + encodeURIComponent(state.project) + "/reports/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ template: template })
    }).then(function () {
      toast("报告生成中，约 1 分钟");
      if (state.analysis.rpTimer) {
        clearTimeout(state.analysis.rpTimer);
        state.analysis.rpTimer = 0;
      }
      loadAnalysis();
    }).catch(function (err) { toast(err.message, true); });
  }

  function openReportHtml(id) {
    window.open("/geo/api/projects/" + encodeURIComponent(state.project) +
      "/reports/" + encodeURIComponent(id) + "/html", "_blank");
  }

  function reviewReport(id) {
    var box = $("rp-review");
    if (!box) return;
    box.hidden = false;
    box.innerHTML = '<p class="hint">审读中…</p>';
    api("projects/" + encodeURIComponent(state.project) + "/reports/" + encodeURIComponent(id) + "/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function (data) {
      var rv = data.review || {};
      var html = "<h4>审读这份报告</h4>";
      (rv.facts || []).forEach(function (line) { html += "<p>" + esc(line) + "</p>"; });
      (rv.tables || []).forEach(function (table) {
        html += '<section class="an-table"><h4>' + esc(table.title) + "</h4><table><thead><tr>" +
          (table.columns || []).map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") +
          "</tr></thead><tbody>" +
          (table.rows || []).map(function (row) {
            return "<tr>" + row.map(function (cell) { return "<td>" + esc(cell) + "</td>"; }).join("") + "</tr>";
          }).join("") + "</tbody></table></section>";
      });
      if ((rv.notes || []).length) html += '<p class="an-notes">' + rv.notes.map(esc).join("；") + "</p>";
      box.innerHTML = html;
    }).catch(function (err) {
      box.innerHTML = '<p class="an-error">' + esc(err.message) + "</p>";
    });
  }

  function runAnalysis(recipe, interpret) {
    if (!recipe) return;
    api("projects/" + encodeURIComponent(state.project) + "/analysis/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ recipe: recipe, interpret: !!interpret })
    }).then(function (data) {
      toast((interpret ? "分析 + 解读" : "指标") + "已开始");
      state.analysis.openId = data.run.id;
      state.analysis.run = data.run;
      renderAnalysisV2();
      if (state.analysis.timer) {
        clearTimeout(state.analysis.timer);
        state.analysis.timer = 0;
      }
      loadAnalysis();
    }).catch(function (err) { toast(err.message, true); });
  }

  function onAnalysisClick(ev) {
    var target = ev.target;
    if (!target || !target.closest) return;
    var rpRun = target.closest("[data-rp-run]");
    if (rpRun) {
      runReport(rpRun.getAttribute("data-rp-run"));
      return;
    }
    var rpOpen = target.closest("[data-rp-open]");
    if (rpOpen) {
      openReportHtml(rpOpen.getAttribute("data-rp-open"));
      return;
    }
    var rpReview = target.closest("[data-rp-review]");
    if (rpReview) {
      reviewReport(rpReview.getAttribute("data-rp-review"));
      return;
    }
    if (target.closest("[data-dc-run]")) {
      runDecision();
      return;
    }
    if (target.closest("[data-obj-run]")) {
      reviewObject();
      return;
    }
    var run = target.closest("[data-an-run]");
    if (run) {
      runAnalysis(run.getAttribute("data-an-run"), run.getAttribute("data-interpret") === "1");
      return;
    }
    var open = target.closest("[data-an-open]");
    if (open) {
      state.analysis.openId = open.getAttribute("data-an-open");
      loadAnalysisRun(state.analysis.openId);
      return;
    }
    if (target.closest("[data-an-godump]")) {
      state.docTab = "dump";
      showPanel("docs");
      if ($("docs")) $("docs").hidden = true;
      if ($("dump")) $("dump").hidden = false;
      var tabs = $("docs-tabs");
      if (tabs) {
        tabs.querySelectorAll("button").forEach(function (btn) {
          var on = btn.getAttribute("data-dtab") === "dump";
          btn.classList.toggle("on", on);
          btn.setAttribute("aria-selected", on ? "true" : "false");
        });
      }
      loadResearch();
    }
  }

  function actionBtn(label, tip, fn) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "act-btn";
    btn.textContent = label;
    if (tip) btn.title = tip;
    btn.addEventListener("click", fn);
    return btn;
  }

  function ensureIdle() {
    if (!state.project) return false;
    if (state.busy) {
      toast("这一轮还在跑，等它结束再操作。", true);
      return false;
    }
    return true;
  }

  function noteChat(chat) {
    var row = state.chats.filter(function (item) { return item.id === chat.id; })[0];
    if (!row) {
      row = {
        id: chat.id, title: chat.title || "新对话", created: chat.created || "",
        updated: chat.updated || "", count: 0, parent: chat.parent || ""
      };
      state.chats.unshift(row);
    }
    if (chat.title) row.title = chat.title;
    if (chat.updated) row.updated = chat.updated;
    if (typeof chat.count === "number") row.count = chat.count;
    row.parent = chat.parent || "";
    return row;
  }

  function applyChat(chat, keepScroll) {
    state.chatId = chat.id;
    state.chatParent = chat.parent || "";
    state.messages = chat.messages || [];
    noteChat(chat);
    renderHistory(keepScroll ? $("thread").scrollTop : null);
    renderChatList();
  }

  function appendUser(text) {
    var empty = $("thread").querySelector(":scope > .proj-empty, :scope > .empty-state");
    if (empty) empty.remove();
    var turn = document.createElement("div");
    turn.className = "turn";
    var user = document.createElement("div");
    user.className = "msg user";
    user.textContent = text;
    turn.appendChild(user);
    return addMsg(turn);
  }

  function mountSwitch(models, opts) {
    var names = models.slice();
    var after = opts && typeof opts.after === "number" ? opts.after : -1;
    var rewindTo = opts && typeof opts.rewind === "number" ? opts.rewind : after;
    var isLast = !!(opts && opts.last);
    var wrap = document.createElement("div");
    wrap.className = "msg switcher";

    var head = document.createElement("div");
    head.className = "msg-head";
    var chip = document.createElement("span");
    chip.className = "model-chip";
    // 有多个模型时由下面的选项卡说明是谁，chip 就不再重复一遍。
    if (names.length === 1) head.appendChild(chip);
    var tools = document.createElement("div");
    tools.className = "msg-acts";
    head.appendChild(tools);

    var tabs = document.createElement("div");
    tabs.className = "switch-tabs";
    var note = document.createElement("div");
    note.className = "meta";
    var panes = {};
    var active = names[0] || "";
    if (names.length > 1) head.insertBefore(tabs, tools);

    function copyText(text) {
      if (!text) return;
      function ok() { toast("已复制这条回复"); }
      function fail() { toast("复制失败，手动选中也行", true); }
      function legacy() {
        var area = document.createElement("textarea");
        area.value = text;
        area.style.position = "fixed";
        area.style.top = "-1000px";
        document.body.appendChild(area);
        area.select();
        var done = false;
        try { done = document.execCommand("copy"); } catch (err) { done = false; }
        area.remove();
        return done;
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(ok, function () {
          if (legacy()) ok(); else fail();
        });
        return;
      }
      if (legacy()) ok(); else fail();
    }

    function show(name) {
      active = name;
      names.forEach(function (model) {
        var on = model === name;
        panes[model].tab.classList.toggle("on", on);
        panes[model].pane.classList.toggle("on", on);
      });
      chip.textContent = shortModel(name);
      chip.title = name;
    }

    tools.appendChild(actionBtn("复制", "复制当前这条回复的原文", function () {
      var pane = panes[active];
      copyText(pane ? pane.raw : "");
    }));

    names.forEach(function (model) {
      var tab = document.createElement("button");
      tab.type = "button";
      tab.title = model;
      tab.textContent = shortModel(model);
      tab.addEventListener("click", function () { show(model); });
      var pane = document.createElement("div");
      pane.className = "switch-pane";
      var meta = document.createElement("div");
      meta.className = "meta";
      var think = document.createElement("div");
      think.className = "think";
      think.hidden = true;
      var thinkBtn = document.createElement("button");
      thinkBtn.type = "button";
      thinkBtn.className = "think-toggle";
      thinkBtn.textContent = "思考过程";
      var thinkBody = document.createElement("pre");
      thinkBtn.addEventListener("click", function () { think.classList.toggle("open"); });
      think.appendChild(thinkBtn);
      think.appendChild(thinkBody);
      var body = document.createElement("div");
      body.className = "reply";
      pane.appendChild(think);
      pane.appendChild(meta);
      pane.appendChild(body);
      tabs.appendChild(tab);
      wrap.appendChild(pane);
      panes[model] = { tab: tab, pane: pane, meta: meta, body: body, think: think, thinkBody: thinkBody };
    });

    // 分支和回退只留一组，放在回答的下方；复制仍然贴着模型条。
    if (after >= 0) {
      var foot = document.createElement("div");
      foot.className = "msg-foot";
      var footActs = document.createElement("div");
      footActs.className = "msg-acts";
      footActs.appendChild(actionBtn("分支", "把到这条回复为止的记录复制成新对话，可以换个追问", function () { branchAt(after); }));
      if (rewindTo >= 0) {
        footActs.appendChild(actionBtn("回退", isLast
          ? "撤回这一轮回答，把提问放回输入框"
          : "回退到这条回答之后，把下一句提问放回输入框",
          function () { rewindAt(rewindTo); }));
      }
      foot.appendChild(footActs);
      wrap.appendChild(foot);
    }

    wrap.insertBefore(head, wrap.firstChild);
    wrap.insertBefore(note, head.nextSibling);
    if (active) show(active);
    addMsg(wrap);
    return {
      pane: function (model) { return panes[model]; },
      note: function (text) { note.textContent = text || ""; },
      mark: function (model, bad) {
        if (panes[model]) panes[model].tab.classList.toggle("bad", !!bad);
        if (names.length === 1) chip.classList.toggle("bad", !!bad);
      },
      active: function () { return active; }
    };
  }

  function branchBar() {
    var bar = document.createElement("div");
    bar.className = "branch-bar";
    var parent = state.chats.filter(function (row) { return row.id === state.chatParent; })[0];
    var label = document.createElement("span");
    label.textContent = parent
      ? "这场对话分支自「" + (parent.title || "原对话") + "」，原对话还在。"
      : "这场对话分支自一场已删除的对话。";
    bar.appendChild(label);
    if (parent) {
      var back = document.createElement("button");
      back.type = "button";
      back.textContent = "打开原对话";
      back.addEventListener("click", function () {
        if (state.chatParent && state.chatParent !== state.chatId) openChat(state.chatParent);
      });
      bar.appendChild(back);
    }
    return bar;
  }

  function renderHistory(restoreTop) {
    var box = $("thread");
    var keep = typeof restoreTop === "number";
    box.innerHTML = "";
    var items = state.messages || [];
    if (state.chatParent) box.appendChild(branchBar());
    if (!items.length) {
      if (state.chatId) {
        box.appendChild(emptyState({
          icon: "chat",
          title: "这场对话还空着",
          text: "直接说要做的事。选好模型和技能后按 Enter，三份稿会跟着这一轮一起写。",
          suggests: [
            "把这三份稿的信源核一遍，标出只有厂商口径的",
            "补 2025 年之后的分省招投标数据",
            "把洞察汇总压成一页，给不看技术的人看"
          ]
        }));
      } else {
        box.appendChild(emptyState({
          icon: "inbox",
          title: "还没有打开对话",
          text: "左边列着这个项目的所有对话，也可以点「新对话」从零开始。"
        }));
      }
      follow = true;
      return;
    }
    var i = 0;
    var userAt = -1;
    while (i < items.length) {
      var item = items[i];
      if (item.role === "user") {
        userAt = i;
        appendUser(item.content);
        i += 1;
        continue;
      }
      var group = [];
      while (i < items.length && items[i].role !== "user") {
        group.push(items[i]);
        i += 1;
      }
      var models = group.map(function (row) { return row.model || "模型"; });
      var atEnd = i >= items.length;
      var view = mountSwitch(models, {
        after: i,
        last: atEnd,
        // 末尾这条回答后面没有下一句，回退就撤掉这一轮，回到它的提问
        rewind: atEnd ? userAt : i
      });
      group.forEach(function (row) {
        var pane = view.pane(row.model || "模型");
        if (!pane) return;
        if (row.think) {
          pane.think.hidden = false;
          pane.thinkBody.textContent = row.think;
        }
        paintReply(pane, row.content || "");
      });
    }    if (keep) {
      // 等 Markdown 画完再回到原来的位置，不然会被短页面夹到顶部。
      requestAnimationFrame(function () { box.scrollTop = restoreTop; });
    } else {
      follow = true;
      // Markdown 是在下一帧里画的，滚到底也要等那一帧。
      requestAnimationFrame(function () { box.scrollTop = box.scrollHeight; });
    }
  }

  function deleteProject(p) {
    var note = "删除项目「" + p.name + "」？\n\n它的对话、三个文稿文件夹、资料和 AGENT.md 会一起删掉，不能恢复。";
    if (!confirm(note)) return;
    api("projects/" + encodeURIComponent(p.id), { method: "DELETE" }).then(function () {
      showLobby();
    }).catch(function (err) { toast(err.message, true); });
  }

  function showLobby() {
    state.project = "";
    $("lobby").hidden = false;
    $("desk").hidden = true;
    document.title = "GEO 项目";
    ["nav-docs", "nav-sources", "nav-media"].forEach(function (id) {
      var el = $(id);
      if (el) { el.textContent = ""; el.removeAttribute("data-count"); }
    });
    var statusBox = $("tb-status");
    if (statusBox) statusBox.innerHTML = "";
    var side = $("chat-side");
    if (side) side.innerHTML = "";
    return api("projects").then(function (data) {
      var box = $("proj-list");
      box.innerHTML = "";
      var projects = data.projects || [];
      if (!projects.length) {
        box.appendChild(emptyState({
          icon: "inbox",
          title: "还没有客户项目",
          text: "在上面填一个名字，建好之后工作区就只绑定这一户。"
        }));
        return;
      }
      projects.forEach(function (p) {
        var card = document.createElement("div");
        card.className = "proj-card";

        var open = document.createElement("button");
        open.type = "button";
        open.className = "proj-open";
        open.title = "进入「" + p.name + "」";

        var avatar = document.createElement("span");
        avatar.className = "proj-avatar";
        avatar.textContent = String(p.name || "?").trim().slice(0, 1) || "?";

        var text = document.createElement("div");
        text.className = "proj-text";
        var name = document.createElement("strong");
        name.textContent = p.name;
        var when = document.createElement("span");
        var stamp = shortTime(p.created);
        when.textContent = stamp ? relTime(p.created) + " · " + stamp : "还没有记录";
        when.title = stamp;
        text.appendChild(name);
        text.appendChild(when);

        var arrow = document.createElement("span");
        arrow.className = "proj-arrow";
        arrow.innerHTML = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
          '<path d="M6 3.5 10.5 8 6 12.5" stroke="currentColor" stroke-width="1.6" ' +
          'stroke-linecap="round" stroke-linejoin="round"/></svg>';

        open.appendChild(avatar);
        open.appendChild(text);
        open.appendChild(arrow);
        open.addEventListener("click", function () {
          location.hash = "#/" + encodeURIComponent(p.id);
        });

        var del = document.createElement("button");
        del.type = "button";
        del.className = "proj-del";
        del.textContent = "×";
        del.title = "删除这个项目，以及它的对话、文稿和资料";
        del.setAttribute("aria-label", "删除项目「" + p.name + "」");
        del.addEventListener("click", function (ev) {
          ev.stopPropagation();
          deleteProject(p);
        });

        card.appendChild(open);
        card.appendChild(del);
        box.appendChild(card);
      });
    });
  }

  function enterProject(id) {
    return api("projects/" + encodeURIComponent(id)).then(function (data) {
      state.project = data.project.id;
      $("lobby").hidden = true;
      $("desk").hidden = false;
      var name = data.project.name || data.project.id;
      $("proj-title").textContent = name;
      var avatar = $("rail-avatar");
      if (avatar) avatar.textContent = String(name).trim().slice(0, 1) || "G";
      var sub = $("rail-sub");
      if (sub) sub.textContent = "建立于 " + (shortStamp(data.project.created) || "—");
      document.title = name + " · GEO";
      if ($("judge-select")) $("judge-select").value = data.project.judge || "";
      $("judge-empty").hidden = false;
      $("viz-judge").hidden = true;
      state.chatId = "";
      state.chatParent = "";
      state.messages = [];
      state.chats = [];
      state.docs = { files: [], scores: [], agent: "", profiles: [], models: [], slot: "信息收集", model: "", loaded: false };
      state.docTab = "slots";
      state.research = { loaded: false, data: null, timer: 0, picked: {}, pickedInit: false, open: "", detail: {}, mode: "cite" };
      state.analysis = { view: "analysis", board: null, loading: false, data: null, run: null, openId: "", timer: 0 };
      state.media.items = [];
      state.media.loaded = false;
      state.media.sig = "";
      state.media.gloaded = false;
      state.media.gsig = "";
      if (state.media.timer) {
        clearTimeout(state.media.timer);
        state.media.timer = 0;
      }
      renderChatSide();
      showPanel("chat");
      loadGold();
      loadDocs();
      loadMedia(true);
      return loadChats().then(function () {
        if (state.chats.length) return openChat(state.chats[0].id);
        renderHistory();
        renderChatList();
      });
    });
  }

  function renderChatList() {
    var box = $("chat-list");
    box.innerHTML = "";
    var rows = state.chats || [];
    if (!rows.length) {
      var empty = document.createElement("p");
      empty.className = "proj-empty";
      empty.textContent = "还没有对话。";
      box.appendChild(empty);
      return;
    }
    rows.forEach(function (row) {
      var item = document.createElement("div");
      item.className = "chat-item" + (row.id === state.chatId ? " on" : "");
      var open = document.createElement("button");
      open.type = "button";
      open.className = "chat-open";
      var title = document.createElement("strong");
      title.textContent = row.title || "新对话";
      var when = document.createElement("span");
      var stamp = shortTime(row.updated || row.created);
      when.textContent = (stamp ? stamp.slice(5) : "刚建的") + (row.parent ? " · 分支" : "");
      when.title = stamp;
      if (row.parent) open.title = "分支自另一场对话";
      open.appendChild(title);
      open.appendChild(when);
      open.addEventListener("click", function () {
        if (row.id !== state.chatId) openChat(row.id);
      });
      var del = document.createElement("button");
      del.type = "button";
      del.className = "chat-del";
      del.textContent = "×";
      del.title = "删除这场对话";
      del.setAttribute("aria-label", "删除对话");
      del.addEventListener("click", function (ev) {
        ev.stopPropagation();
        deleteChat(row);
      });
      item.appendChild(open);
      item.appendChild(del);
      box.appendChild(item);
    });
  }

  function loadChats() {
    if (!state.project) return Promise.resolve();
    return api("projects/" + encodeURIComponent(state.project) + "/chats").then(function (data) {
      state.chats = data.chats || [];
      renderChatList();
    });
  }

  function openChat(id) {
    if (!state.project || !id || state.busy) return Promise.resolve();
    var pid = state.project;
    return api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(id)).then(function (data) {
      if (state.project !== pid) return;
      applyChat(data.chat);
    }).catch(function (err) { toast(err.message, true); });
  }

  function syncChat() {
    if (!state.project || !state.chatId) return Promise.resolve();
    var pid = state.project;
    var cid = state.chatId;
    return api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(cid)).then(function (data) {
      if (state.project !== pid || state.chatId !== cid) return;
      // 用户正往上翻着看时，别在收尾这一步把人拽回底部。
      applyChat(data.chat, !follow);
    }).catch(function () {});
  }

  function startChat() {
    if (!state.project || state.busy) return;
    if (state.chatId && !(state.messages || []).length) return;
    api("projects/" + encodeURIComponent(state.project) + "/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function (data) {
      applyChat(data.chat);
      $("input").focus();
    }).catch(function (err) { toast(err.message, true); });
  }

  function branchAt(at) {
    if (!ensureIdle() || !state.chatId) return;
    var source = (state.messages || [])[at];
    var prefill = source && source.role === "user" ? (source.content || "") : "";
    var pid = state.project;
    var cid = state.chatId;
    api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(cid) + "/branch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ at: at })
    }).then(function (data) {
      if (state.project !== pid) return;
      applyChat(data.chat);
      $("input").value = prefill;
      $("input").focus();
    }).catch(function (err) { toast(err.message, true); });
  }

  function rewindAt(at) {
    if (!ensureIdle() || !state.chatId) return;
    var items = state.messages || [];
    var drop = items.length - at;
    if (drop < 1) return;
    var source = items[at];
    var note = "回退到这里会删掉从这条提问起的 " + drop + " 条消息，并把这条提问放回输入框。\n\n三个文稿文件夹、资料和 AGENT.md 不受影响；想保住旧记录，请改用「分支」。";
    if (!confirm(note)) return;
    var pid = state.project;
    var cid = state.chatId;
    api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(cid) + "/rewind", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ at: at })
    }).then(function (data) {
      if (state.project !== pid) return;
      applyChat(data.chat);
      if (source && source.role === "user") {
        $("input").value = source.content || "";
        $("input").focus();
      }
    }).catch(function (err) { toast(err.message, true); });
  }

  function deleteChat(row) {
    if (!ensureIdle()) return;
    if (!confirm("删除对话「" + (row.title || "新对话") + "」？删掉就找不回来了，三个文稿不受影响。")) return;
    var pid = state.project;
    api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(row.id), { method: "DELETE" }).then(function () {
      if (state.project !== pid) return;
      state.chats = state.chats.filter(function (item) { return item.id !== row.id; });
      if (state.chatId !== row.id) {
        if (state.chatParent === row.id) renderHistory();
        renderChatList();
        return;
      }
      state.chatId = "";
      state.chatParent = "";
      state.messages = [];
      if (state.chats.length) {
        renderChatList();
        return openChat(state.chats[0].id);
      }
      renderHistory();
      renderChatList();
    }).catch(function (err) { toast(err.message, true); });
  }

  function route() {
    var id = hashId();
    if (!id) return showLobby();
    if (state.project === id && !$("desk").hidden) return Promise.resolve();
    return enterProject(id).catch(function () {
      location.hash = "";
    });
  }

  function addMsg(node) {
    var box = $("thread");
    box.appendChild(node);
    stickThread();
    return node;
  }

  function card(title) {
    var el = document.createElement("div");
    el.className = "msg";
    var h = document.createElement("h3");
    h.textContent = title;
    var meta = document.createElement("div");
    meta.className = "meta";
    var body = document.createElement("div");
    el.appendChild(h);
    el.appendChild(meta);
    el.appendChild(body);
    addMsg(el);
    return { el: el, meta: meta, body: body };
  }

  function chipBox(id, items, picked, labelKey, valueKey, onChange) {
    var box = $(id);
    if (!box) return;
    box.innerHTML = "";
    items.forEach(function (item) {
      var value = item[valueKey];
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip" + (picked[value] ? " on" : "");
      btn.textContent = item[labelKey];
      btn.title = value;
      btn.addEventListener("click", function () {
        picked[value] = !picked[value];
        btn.classList.toggle("on", !!picked[value]);
        if (onChange) onChange();
      });
      box.appendChild(btn);
    });
  }

  function selected(map) {
    return Object.keys(map).filter(function (k) { return map[k]; });
  }

  var WRITE_SKILLS = ["brief"];

  function skillLabel(id) {
    var hit = null;
    (state.skills || []).forEach(function (s) { if (s.id === id) hit = s; });
    return hit ? hit.label : id;
  }

  function savePicks() {
    try {
      localStorage.setItem("geo.pickedModels", JSON.stringify(state.pickedModels));
      localStorage.setItem("geo.pickedSkills", JSON.stringify(state.pickedSkills));
    } catch (err) { /* 隐私模式下忽略 */ }
  }

  function loadPicks(key) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null") || {};
    } catch (err) {
      return {};
    }
  }

  function updateComposerSum() {
    var models = selected(state.pickedModels);
    var skills = selected(state.pickedSkills);
    var m = !models.length ? "未选模型"
      : models.length === 1 ? shortModel(models[0])
        : models.length + " 个模型";
    var s = !skills.length ? "不勾技能"
      : skills.length <= 2 ? skills.map(skillLabel).join(" + ")
        : skills.length + " 个技能";
    var el = $("composer-sum");
    if (el) el.textContent = "模型 " + m + " · 技能 " + s;
  }

  function renderModelChips() {
    chipBox("models", (state.models || []).map(function (m) {
      return { id: m, label: shortModel(m) };
    }), state.pickedModels, "label", "id", function () {
      savePicks();
      updateComposerSum();
    });
  }

  function renderSkillChips() {
    var write = (state.skills || []).filter(function (s) { return WRITE_SKILLS.indexOf(s.id) >= 0; });
    var tool = (state.skills || []).filter(function (s) { return WRITE_SKILLS.indexOf(s.id) < 0; });
    chipBox("skills-write", write, state.pickedSkills, "label", "id", function () {
      savePicks();
      updateComposerSum();
    });
    chipBox("skills-tool", tool, state.pickedSkills, "label", "id", function () {
      savePicks();
      updateComposerSum();
    });
  }

  function boot() {
    api("models").then(function (data) {
      state.models = data.models || [];
      var saved = loadPicks("geo.pickedModels");
      state.models.forEach(function (m) {
        if (typeof saved[m] === "boolean") state.pickedModels[m] = saved[m];
      });
      var any = state.models.some(function (m) { return state.pickedModels[m]; });
      if (!any && state.models[0]) state.pickedModels[state.models[0]] = true;
      renderModelChips();
      fillJudge(state.models);
      if (data.default_effort) $("effort").value = data.default_effort;
      updateComposerSum();
    }).catch(function (err) {
      toast(err.message, true);
    });
    api("skills").then(function (data) {
      state.skills = data.skills || [];
      var saved = loadPicks("geo.pickedSkills");
      Object.keys(saved).forEach(function (k) {
        if (saved[k]) state.pickedSkills[k] = true;
      });
      renderSkillChips();
      updateComposerSum();
    });
    api("media/models").then(function (data) {
      state.media.models = data.models || [];
      state.media.ready = data.ready !== false;
      if (state.media.loaded) renderMediaList();
    }).catch(function () {
      state.media.models = [];
    });
    route();
  }

  var docsTabs = $("docs-tabs");
  if (docsTabs) {
    docsTabs.addEventListener("click", function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest("[data-dtab]") : null;
      if (!btn) return;
      state.docTab = btn.getAttribute("data-dtab") === "dump" ? "dump" : "slots";
      docsTabs.querySelectorAll("button").forEach(function (b) {
        var on = b === btn;
        b.classList.toggle("on", on);
        b.setAttribute("aria-selected", on ? "true" : "false");
      });
      if (state.docTab === "dump") {
        if ($("docs")) $("docs").hidden = true;
        if ($("dump")) $("dump").hidden = false;
        loadResearch();
      } else {
        if ($("dump")) $("dump").hidden = true;
        if ($("docs")) $("docs").hidden = false;
        renderDocs();
      }
    });
  }

  var dumpBox = $("dump");
  if (dumpBox) {
    dumpBox.addEventListener("click", onDumpClick);
    dumpBox.addEventListener("change", onDumpChange);
  }

  var analysisV2 = $("analysis-v2");
  if (analysisV2) {
    analysisV2.addEventListener("click", onAnalysisClick);
    analysisV2.addEventListener("change", function (ev) {
      if (ev.target && ev.target.id === "obj-kind") {
        state.analysis.objKind = ev.target.value;
        state.analysis.objResult = null;
        renderAnalysisV2();
      }
    });
  }

  var composingName = false;
  $("proj-name").addEventListener("compositionstart", function () { composingName = true; });
  $("proj-name").addEventListener("compositionend", function () { composingName = false; });

  $("create-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (composingName) return;
    var name = $("proj-name").value.trim();
    if (!name) return;
    api("projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name })
    }).then(function (data) {
      $("proj-name").value = "";
      location.hash = "#/" + encodeURIComponent(data.project.id);
    }).catch(function (err) { toast(err.message, true); });
  });

  $("btn-new-chat").addEventListener("click", startChat);

  var composerMore = $("composer-more");
  var composerToggle = $("btn-composer-more");
  if (composerMore && composerToggle) {
    composerToggle.addEventListener("click", function () {
      var open = composerMore.hidden;
      composerMore.hidden = !open;
      composerToggle.setAttribute("aria-expanded", open ? "true" : "false");
      composerToggle.classList.toggle("open", open);
      // 输入区变高会挤掉对话区高度，贴着底看的人要跟着回到最新一条。
      requestAnimationFrame(function () {
        var thread = $("thread");
        if (thread && nearBottom(thread, 260)) stickThread(true);
      });
    });
  }

  var modelAll = $("btn-model-all");
  if (modelAll) {
    modelAll.addEventListener("click", function () {
      var chosen = selected(state.pickedModels);
      var total = (state.models || []).length;
      var keepAll = chosen.length < total;
      (state.models || []).forEach(function (m, i) {
        state.pickedModels[m] = keepAll ? true : i === 0;
      });
      renderModelChips();
      savePicks();
      updateComposerSum();
    });
  }

  $("btn-back").addEventListener("click", function () {
    if (state.busy) return;
    location.hash = "";
  });

  if ($("btn-back-sm")) {
    $("btn-back-sm").addEventListener("click", function () {
      if (state.busy) return;
      location.hash = "";
    });
  }

  window.addEventListener("hashchange", function () {
    if (state.busy && hashId() !== state.project) {
      location.hash = "#/" + encodeURIComponent(state.project);
      return;
    }
    route();
  });

  var PANEL_META = {
    chat: { kicker: "工作台", head: "对话" },
    docs: { kicker: "文档", head: "三份稿" },
    sources: { kicker: "资料", head: "用户资料" },
    media: { kicker: "媒体", head: "生成与成品" },
    analysis: { kicker: "分析", head: "调研分析" },
    settings: { kicker: "项目设定", head: "AGENT.md、规则与标杆" }
  };

  function showPanel(name) {
    if (!PANEL_META[name]) name = "chat";
    state.panel = name;
    document.querySelectorAll("#desk .col").forEach(function (col) {
      var on = col.getAttribute("data-panel") === name;
      col.classList.toggle("on", on);
      col.hidden = !on;
    });
    document.querySelectorAll("#desk .rail-nav button").forEach(function (btn) {
      btn.classList.toggle("on", btn.getAttribute("data-panel") === name);
    });
    var meta = PANEL_META[name];
    var kicker = $("tb-kicker");
    if (kicker) kicker.textContent = meta.kicker;
    var head = $("tb-head");
    if (head) head.textContent = meta.head;
    if (name === "chat") renderChatSide();
    if (name === "docs") {
      loadDocs();
      if (state.docTab === "dump") loadResearch();
    }
    if (name === "sources") loadSources();
    if (name === "media") loadMedia();
    if (name === "analysis") openAnalysis(state.analysis.view);
    if (name === "settings") loadSettings();
  }

  // ---------- 资料：任意常见文件 ----------

  var SRC_MAX_BYTES = 20 * 1024 * 1024;
  var SRC_ACCEPT = {
    ".pdf": 1, ".docx": 1, ".doc": 1, ".xlsx": 1, ".xls": 1, ".pptx": 1, ".ppt": 1,
    ".csv": 1, ".tsv": 1, ".txt": 1, ".md": 1, ".markdown": 1, ".json": 1,
    ".html": 1, ".htm": 1, ".rtf": 1, ".xml": 1, ".yaml": 1, ".yml": 1,
    ".srt": 1, ".vtt": 1, ".log": 1, ".odt": 1, ".ods": 1, ".odp": 1,
    ".png": 1, ".jpg": 1, ".jpeg": 1, ".webp": 1, ".gif": 1, ".bmp": 1, ".tif": 1, ".tiff": 1
  };
  var srcPoll = 0;
  var srcQueue = [];
  var srcBusy = false;

  function srcExt(name) {
    var m = /\.([A-Za-z0-9]+)$/.exec(String(name || ""));
    return m ? "." + m[1].toLowerCase() : "";
  }

  function srcFileUrl(name, download) {
    return "/geo/api/projects/" + encodeURIComponent(state.project) +
      "/sources/file?name=" + encodeURIComponent(name) + (download ? "&dl=1" : "");
  }

  function humanSize(bytes) {
    var n = Number(bytes) || 0;
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(n < 10240 ? 1 : 0) + " KB";
    return (n / 1024 / 1024).toFixed(1) + " MB";
  }

  function srcStatus(row) {
    if (row.status === "pending") return { text: "识别中…", tone: "wait" };
    if (row.status === "unsupported") return { text: "读不出文字", tone: "bad" };
    if (row.status === "empty") {
      return { text: row.kind === "image" ? "待补充说明" : "没解析出文字", tone: "warn" };
    }
    if (row.status === "partial") return { text: "部分解析", tone: "warn" };
    return { text: row.kind === "image" ? "已识别" : "已解析", tone: "ok" };
  }

  function renderSources(rows) {
    var box = $("sources");
    if (!box) return;
    box.innerHTML = "";
    if (!rows.length) {
      var empty = document.createElement("p");
      empty.className = "proj-empty";
      empty.textContent = "还没有资料。把 PDF、Word、表格或照片拖到上面，下一轮对话模型就能读到。";
      box.appendChild(empty);
      return;
    }
    rows.forEach(function (row) { box.appendChild(sourceCard(row)); });
  }

  function sourceCard(row) {
    var card = document.createElement("article");
    card.className = "src-card src-card-" + row.kind;
    card.setAttribute("data-name", row.name);

    var top = document.createElement("div");
    top.className = "src-top";

    var badge = document.createElement("span");
    badge.className = "src-kind kind-" + row.kind;
    badge.textContent = row.kind_label || "文件";

    var title = document.createElement("h3");
    title.textContent = row.name;

    var marks = document.createElement("div");
    marks.className = "src-mark";
    var size = document.createElement("span");
    size.className = "badge";
    size.textContent = humanSize(row.size);
    marks.appendChild(size);
    if (row.kind === "image" && row.width && row.height) {
      var dims = document.createElement("span");
      dims.className = "badge";
      dims.textContent = row.width + "×" + row.height;
      marks.appendChild(dims);
    } else if (row.chars) {
      var chars = document.createElement("span");
      chars.className = "badge";
      chars.textContent = row.chars + " 字";
      marks.appendChild(chars);
    }
    if (row.pages > 0) {
      var pages = document.createElement("span");
      pages.className = "badge";
      pages.textContent = row.pages + " 页";
      marks.appendChild(pages);
    }
    var st = srcStatus(row);
    var chip = document.createElement("span");
    chip.className = "src-chip " + st.tone;
    chip.textContent = st.text;
    marks.appendChild(chip);

    top.appendChild(badge);
    top.appendChild(title);
    top.appendChild(marks);
    card.appendChild(top);

    if (row.kind === "image") {
      var thumb = document.createElement("a");
      thumb.className = "src-thumb";
      thumb.href = srcFileUrl(row.name);
      thumb.target = "_blank";
      thumb.rel = "noopener";
      var img = document.createElement("img");
      img.loading = "lazy";
      img.alt = row.name;
      img.src = srcFileUrl(row.name);
      thumb.appendChild(img);
      card.appendChild(thumb);
    }

    if (row.note) {
      var note = document.createElement("p");
      note.className = "src-note";
      note.textContent = row.note;
      card.appendChild(note);
    }

    var noteRow = document.createElement("div");
    noteRow.className = "src-note-row";
    var input = document.createElement("input");
    input.className = "src-note-input";
    input.maxLength = 500;
    input.value = row.user_note || "";
    input.placeholder = row.kind === "image"
      ? "补一句：这张图是什么、里面有什么（会和识别结果一起给模型）"
      : "补一句说明，会跟正文一起给模型";
    var save = document.createElement("button");
    save.type = "button";
    save.className = "src-note-save";
    save.textContent = "保存说明";
    save.addEventListener("click", function () { saveSourceNote(row, input.value, save); });
    input.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); saveSourceNote(row, input.value, save); }
    });
    noteRow.appendChild(input);
    noteRow.appendChild(save);
    card.appendChild(noteRow);

    if (row.preview) {
      var det = document.createElement("details");
      det.className = "src-detail";
      var sum = document.createElement("summary");
      sum.textContent = row.kind === "image"
        ? "识别结果"
        : "解析预览 · " + (row.chars || 0) + " 字";
      det.appendChild(sum);
      var body = document.createElement("div");
      if (row.kind === "text" || row.kind === "html" || row.kind === "json") {
        body.className = "src-preview md";
        renderMd(body, row.preview);
      } else {
        body.className = "src-preview";
        body.textContent = row.preview;
      }
      det.appendChild(body);
      card.appendChild(det);
    }

    var foot = document.createElement("div");
    foot.className = "src-foot";
    var open = document.createElement("a");
    open.href = srcFileUrl(row.name);
    open.target = "_blank";
    open.rel = "noopener";
    open.textContent = "打开原件";
    var dl = document.createElement("a");
    dl.href = srcFileUrl(row.name, true);
    dl.textContent = "下载";
    var del = document.createElement("button");
    del.type = "button";
    del.className = "src-del";
    del.textContent = "删除";
    del.addEventListener("click", function () { removeSource(row); });
    foot.appendChild(open);
    foot.appendChild(dl);
    foot.appendChild(del);
    card.appendChild(foot);
    return card;
  }

  function saveSourceNote(row, value, btn) {
    if (!state.project) return;
    btn.disabled = true;
    api("projects/" + encodeURIComponent(state.project) + "/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "note", name: row.name, note: value })
    }).then(function () {
      btn.disabled = false;
      row.user_note = value;
      toast("说明已保存");
    }).catch(function (err) {
      btn.disabled = false;
      toast(err.message, true);
    });
  }

  function removeSource(row) {
    if (!state.project) return;
    if (!confirm("删掉「" + row.name + "」？原件和解析出的文字都会删。")) return;
    api("projects/" + encodeURIComponent(state.project) + "/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "delete", name: row.name })
    }).then(loadSources).catch(function (err) { toast(err.message, true); });
  }

  function loadSources() {
    var box = $("sources");
    if (!state.project) return Promise.resolve();
    var pid = state.project;
    return api("projects/" + encodeURIComponent(pid) + "/board?kind=files").then(function (data) {
      if (state.project !== pid) return;
      var rows = (data.board && data.board.sources) || [];
      state.sources = rows;
      var nav = $("nav-sources");
      if (nav) {
        nav.setAttribute("data-count", String(rows.length));
        nav.textContent = rows.length ? String(rows.length) : "";
      }
      renderSources(rows);
      clearTimeout(srcPoll);
      if (rows.some(function (row) { return row.status === "pending"; })) {
        srcPoll = setTimeout(function () { loadSources(); }, 2500);
      }
    }).catch(function (err) {
      if (state.project !== pid || !box) return;
      box.innerHTML = "";
      var p = document.createElement("p");
      p.className = "proj-empty";
      p.textContent = err.message;
      box.appendChild(p);
    });
  }

  function dropQueueEntry(entry) {
    srcQueue = srcQueue.filter(function (item) { return item !== entry; });
    renderQueue();
  }

  function renderQueue() {
    var box = $("src-queue");
    if (!box) return;
    box.hidden = !srcQueue.length;
    box.innerHTML = "";
    srcQueue.forEach(function (entry) {
      var row = document.createElement("div");
      row.className = "src-q is-" + entry.state;
      var name = document.createElement("span");
      name.className = "src-q-name";
      name.textContent = entry.name;
      var meta = document.createElement("span");
      meta.className = "src-q-meta";
      meta.textContent = entry.state === "up" ? (entry.pct ? "上传中 " + entry.pct + "%" : "上传中…") : entry.msg;
      var bar = document.createElement("span");
      bar.className = "src-q-bar";
      bar.style.width = (entry.state === "ok" ? 100 : entry.pct) + "%";
      row.appendChild(name);
      row.appendChild(meta);
      if (entry.state !== "bad") row.appendChild(bar);
      if (entry.state === "bad") {
        var close = document.createElement("button");
        close.type = "button";
        close.className = "src-q-x";
        close.textContent = "×";
        close.addEventListener("click", function () { dropQueueEntry(entry); });
        row.appendChild(close);
      }
      box.appendChild(row);
    });
  }

  function queueSources(files) {
    var list = Array.prototype.slice.call(files || []);
    if (!list.length || !state.project) return;
    list.forEach(function (file) {
      var ext = srcExt(file.name);
      var entry = { name: file.name, size: file.size, pct: 0, state: "wait", msg: "排队中" };
      if (!SRC_ACCEPT[ext]) {
        entry.state = "bad";
        entry.msg = "不支持 " + (ext || "这种文件");
      } else if (file.size > SRC_MAX_BYTES) {
        entry.state = "bad";
        entry.msg = "超过 20MB";
      } else {
        entry.file = file;
      }
      srcQueue.push(entry);
    });
    renderQueue();
    pumpQueue();
  }

  function pumpQueue() {
    if (srcBusy) return;
    var entry = null;
    for (var i = 0; i < srcQueue.length; i += 1) {
      if (srcQueue[i].state === "wait") { entry = srcQueue[i]; break; }
    }
    if (!entry) return;
    srcBusy = true;
    entry.state = "up";
    entry.msg = "上传中…";
    renderQueue();
    uploadSource(entry).then(function (item) {
      srcBusy = false;
      entry.state = "ok";
      entry.pct = 100;
      var renamed = item && item.name && item.name !== entry.name
        ? "，同名已存为「" + item.name + "」" : "";
      entry.msg = (item && item.chars ? "已加入 · " + item.chars + " 字" : "已加入") + renamed;
      renderQueue();
      loadSources();
      setTimeout(function () { dropQueueEntry(entry); }, 5000);
      setTimeout(pumpQueue, 80);
    }).catch(function (err) {
      srcBusy = false;
      entry.state = "bad";
      entry.msg = err.message || "上传失败";
      renderQueue();
      setTimeout(pumpQueue, 80);
    });
  }

  function uploadSource(entry) {
    var pid = state.project;
    return new Promise(function (resolve, reject) {
      var reader = new FileReader();
      reader.onerror = function () { reject(new Error("读不出这个文件")); };
      reader.onload = function () {
        var raw = String(reader.result || "");
        var comma = raw.indexOf(",");
        var b64 = comma >= 0 ? raw.slice(comma + 1) : raw;
        var xhr = new XMLHttpRequest();
        xhr.open("POST", "/geo/api/projects/" + encodeURIComponent(pid) + "/sources");
        xhr.setRequestHeader("Content-Type", "application/json");
        xhr.upload.onprogress = function (ev) {
          if (ev.lengthComputable && ev.total) {
            entry.pct = Math.min(99, Math.round(ev.loaded / ev.total * 100));
            renderQueue();
          }
        };
        xhr.onerror = function () { reject(new Error("上传失败，检查网络")); };
        xhr.onload = function () {
          var data = null;
          try { data = JSON.parse(xhr.responseText); } catch (err) { data = null; }
          if (xhr.status >= 200 && xhr.status < 300 && data && data.ok !== false) {
            resolve(data.item || null);
            return;
          }
          var why = (data && data.error) || ("HTTP " + xhr.status);
          if (xhr.status === 413) why = "文件太大，单个最大 20MB";
          reject(new Error(why));
        };
        xhr.send(JSON.stringify({ action: "upload", name: entry.name, mime: entry.file.type || "", data: b64 }));
      };
      reader.readAsDataURL(entry.file);
    });
  }

  // ---------- 媒体面板 ----------

  function mediaFileUrl(file) {
    return "/geo/api/projects/" + encodeURIComponent(state.project) + "/media/file?f=" + encodeURIComponent(file);
  }

  function mediaSignature() {
    return (state.media.items || []).map(function (it) { return it.id; }).join(",");
  }

  function gallerySignature() {
    return (state.media.items || []).filter(function (it) { return it.file; })
      .map(function (it) { return it.id + ":" + (it.updated || "") + ":" + it.file; }).join(",");
  }

  function loadMedia(quiet) {
    if (!state.project) return Promise.resolve();
    var pid = state.project;
    return api("projects/" + encodeURIComponent(pid) + "/media").then(function (data) {
      if (state.project !== pid) return;
      state.media.items = (data.media && data.media.items) || [];
      state.media.ready = data.ready !== false;
      var sig = mediaSignature();
      if (!state.media.loaded || sig !== state.media.sig) {
        state.media.loaded = true;
        state.media.sig = sig;
        renderMediaList();
      }
      var gsig = gallerySignature();
      if (!state.media.gloaded || gsig !== state.media.gsig) {
        state.media.gloaded = true;
        state.media.gsig = gsig;
        renderMediaGallery();
      }
      renderMediaStates();
      scheduleMediaPoll();
      updateMediaHint();
      updateRail();
    }).catch(function (err) {
      if (!quiet) toast(err.message, true);
    });
  }

  function updateMediaHint() {
    var hint = $("media-hint");
    if (!hint) return;
    hint.textContent = state.media.ready
      ? "对话里勾上「媒体提示词」让它按项目和资料补齐；图片几秒出，视频 1–3 分钟，成品存在这个项目的「媒体」文件夹里。"
      : "媒体接口还没配好，可以先攒提示词。";
  }

  function scheduleMediaPoll() {
    if (state.media.timer) {
      clearTimeout(state.media.timer);
      state.media.timer = 0;
    }
    var busy = (state.media.items || []).some(function (it) {
      return it.status === "queued" || it.status === "running";
    });
    if (!busy || !state.project) return;
    state.media.timer = setTimeout(function () {
      state.media.timer = 0;
      loadMedia(true);
    }, 3000);
  }

  function renderMediaList() {
    var box = $("media-list");
    if (!box) return;
    box.innerHTML = "";
    var items = state.media.items || [];
    var wrap = box.parentNode;
    if (wrap) wrap.classList.toggle("is-empty", !items.length);
    if (!items.length) return;
    items.forEach(function (item) { box.appendChild(mediaCard(item)); });
  }

  function mediaPicker(values, current, fmt, onChange) {
    var sel = document.createElement("select");
    (values || []).forEach(function (value) {
      var opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = fmt ? fmt(value) : String(value);
      if (String(value) === String(current)) opt.selected = true;
      sel.appendChild(opt);
    });
    sel.addEventListener("change", function () { onChange(sel.value); });
    return sel;
  }

  function mediaImageItems(excludeId) {
    return (state.media.items || []).filter(function (it) {
      return it.kind === "image" && it.file && it.id !== excludeId;
    });
  }

  function mediaItemById(id) {
    var hit = null;
    (state.media.items || []).forEach(function (it) {
      if (it.id === id) hit = it;
    });
    return hit;
  }

  function openMediaPicker(currentId, onPick) {
    var images = mediaImageItems("");
    if (!images.length) {
      toast("这个项目还没有出过图，先生成一张", true);
      return;
    }
    var layer = document.createElement("div");
    layer.className = "media-picker";
    var box = document.createElement("div");
    box.className = "media-picker-box";

    var head = document.createElement("div");
    head.className = "media-picker-head";
    var title = document.createElement("h3");
    title.textContent = "选一张参考图";
    var close = document.createElement("button");
    close.type = "button";
    close.textContent = "取消";
    close.addEventListener("click", function () { layer.remove(); });
    head.appendChild(title);
    head.appendChild(close);

    var grid = document.createElement("div");
    grid.className = "media-picker-grid";
    images.forEach(function (it) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "media-picker-item" + (it.id === currentId ? " on" : "");
      var img = document.createElement("img");
      img.src = mediaFileUrl(it.file);
      img.loading = "lazy";
      img.alt = "";
      var name = document.createElement("span");
      name.textContent = it.title || it.id;
      btn.appendChild(img);
      btn.appendChild(name);
      btn.addEventListener("click", function () {
        layer.remove();
        onPick(it);
      });
      grid.appendChild(btn);
    });

    box.appendChild(head);
    box.appendChild(grid);
    layer.appendChild(box);
    layer.addEventListener("click", function (ev) {
      if (ev.target === layer) layer.remove();
    });
    document.body.appendChild(layer);
  }

  function mediaCard(item) {
    var kind = item.kind === "video" ? "video" : "image";
    var draft = {
      title: item.title || "",
      prompt: item.prompt || "",
      negative: item.negative || "",
      model: item.model || "",
      size: item.size || "",
      duration: item.duration || 5,
      resolution: item.resolution || "768p",
      ratio: item.ratio || "16:9",
      ref: item.ref || "",
      refTitle: item.ref_title || ""
    };

    var card = document.createElement("article");
    card.className = "media-card";
    card.setAttribute("data-id", item.id);

    function modelsFor() {
      return (state.media.models || []).filter(function (m) {
        if (m.kind !== kind) return false;
        if (draft.ref) return !!m.input;
        return m.input !== "required";
      });
    }

    function specOf() {
      var found = null;
      modelsFor().forEach(function (m) { if (m.id === draft.model) found = m; });
      return found || {};
    }

    // ---- 头
    var head = document.createElement("div");
    head.className = "media-head";
    var tag = document.createElement("span");
    tag.className = "media-tag " + kind;
    tag.textContent = MEDIA_KIND[kind];
    var title = document.createElement("input");
    title.className = "media-title";
    title.value = draft.title;
    title.placeholder = "起个名字";
    title.maxLength = 40;
    title.addEventListener("input", function () { draft.title = title.value; });
    title.addEventListener("blur", function () {
      if (draft.title === (item.title || "")) return;
      mediaSave(item.id, { title: draft.title }, true).catch(function () {});
    });
    var del = document.createElement("button");
    del.type = "button";
    del.className = "media-del";
    del.textContent = "×";
    del.title = "删掉这条和它的成品";
    del.setAttribute("aria-label", "删除这条提示词");
    del.addEventListener("click", function () { removeMedia(item); });
    head.appendChild(tag);
    head.appendChild(title);
    head.appendChild(del);

    // ---- 提示词 + @ 菜单
    var prompt = document.createElement("textarea");
    prompt.className = "media-prompt";
    prompt.value = draft.prompt;
    prompt.placeholder = "主体、场景、光线、风格；输入 @ 引用已生成的图";
    prompt.addEventListener("input", function () {
      draft.prompt = prompt.value;
      updateAtMenu();
    });
    prompt.addEventListener("click", updateAtMenu);
    prompt.addEventListener("blur", function () {
      setTimeout(function () { atMenu.hidden = true; }, 150);
      if (draft.prompt === (item.prompt || "")) return;
      mediaSave(item.id, { prompt: draft.prompt }, true).catch(function () {});
    });

    var atMenu = document.createElement("div");
    atMenu.className = "media-at";
    atMenu.hidden = true;

    function updateAtMenu() {
      var pos = prompt.selectionStart || 0;
      var match = /@([^\s@]{0,20})$/.exec(prompt.value.slice(0, pos));
      if (!match) { atMenu.hidden = true; return; }
      var word = match[1];
      var hits = mediaImageItems(item.id).filter(function (it) {
        return !word || String(it.title || "").indexOf(word) >= 0;
      }).slice(0, 6);
      if (!hits.length) { atMenu.hidden = true; return; }
      atMenu.innerHTML = "";
      hits.forEach(function (it) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "media-at-item";
        var img = document.createElement("img");
        img.src = mediaFileUrl(it.file);
        img.alt = "";
        var name = document.createElement("span");
        name.textContent = it.title || it.id;
        btn.appendChild(img);
        btn.appendChild(name);
        // mousedown 早于 blur，点得中
        btn.addEventListener("mousedown", function (ev) {
          ev.preventDefault();
          insertMention(it, match[0]);
        });
        atMenu.appendChild(btn);
      });
      atMenu.hidden = false;
    }

    function insertMention(image, token) {
      var pos = prompt.selectionStart || 0;
      var before = prompt.value.slice(0, pos - token.length);
      var after = prompt.value.slice(pos);
      var name = image.title || image.id;
      var piece = "@" + name + " ";
      prompt.value = before + piece + after;
      draft.prompt = prompt.value;
      draft.ref = image.id;
      draft.refTitle = name;
      atMenu.hidden = true;
      renderRef();
      syncModels();
      saveQuiet();
      prompt.focus();
      var caret = (before + piece).length;
      try { prompt.setSelectionRange(caret, caret); } catch (err) { /* noop */ }
    }

    // ---- 参考图
    var refRow = document.createElement("div");
    refRow.className = "media-ref";

    function renderRef() {
      refRow.innerHTML = "";
      var label = document.createElement("span");
      label.className = "media-ref-label";
      label.textContent = "参考图";
      refRow.appendChild(label);
      if (!draft.ref) {
        var pick = document.createElement("button");
        pick.type = "button";
        pick.className = "media-ref-pick";
        pick.textContent = "选一张";
        pick.title = "拿项目里已经生成的图改，或者做图生视频";
        pick.addEventListener("click", function () {
          openMediaPicker("", function (it) {
            draft.ref = it.id;
            draft.refTitle = it.title || it.id;
            renderRef();
            syncModels();
            saveQuiet();
          });
        });
        refRow.appendChild(pick);
        return;
      }
      var source = mediaItemById(draft.ref);
      if (source && source.file) {
        var thumb = document.createElement("img");
        thumb.className = "media-ref-thumb";
        thumb.src = mediaFileUrl(source.file);
        thumb.alt = "";
        refRow.appendChild(thumb);
      }
      var name = document.createElement("span");
      name.className = "media-ref-name";
      name.textContent = draft.refTitle || draft.ref;
      name.title = name.textContent;
      refRow.appendChild(name);
      var swap = document.createElement("button");
      swap.type = "button";
      swap.className = "media-ref-btn";
      swap.textContent = "换";
      swap.addEventListener("click", function () {
        openMediaPicker(draft.ref, function (it) {
          draft.ref = it.id;
          draft.refTitle = it.title || it.id;
          renderRef();
          syncModels();
          saveQuiet();
        });
      });
      var clear = document.createElement("button");
      clear.type = "button";
      clear.className = "media-ref-btn";
      clear.textContent = "取消";
      clear.addEventListener("click", function () {
        draft.ref = "";
        draft.refTitle = "";
        renderRef();
        syncModels();
        saveQuiet();
      });
      refRow.appendChild(swap);
      refRow.appendChild(clear);
    }

    // ---- 负向词
    var more = document.createElement("details");
    more.className = "media-more";
    var summary = document.createElement("summary");
    summary.textContent = "负向词 / 备注" + (item.note ? "：" + item.note : "");
    var negative = document.createElement("textarea");
    negative.value = draft.negative;
    negative.placeholder = "不想出现的元素，可留空";
    negative.addEventListener("input", function () { draft.negative = negative.value; });
    negative.addEventListener("blur", function () {
      if (draft.negative === (item.negative || "")) return;
      mediaSave(item.id, { negative: draft.negative }, true).catch(function () {});
    });
    more.appendChild(summary);
    more.appendChild(negative);

    // ---- 模型与参数
    var model = document.createElement("select");
    model.className = "media-model";
    var cost = document.createElement("span");
    cost.className = "media-cost";
    var run = document.createElement("button");
    run.type = "button";
    run.className = "media-run";
    run.textContent = "生成";

    var params = document.createElement("div");
    params.className = "media-controls";

    function refreshParams() {
      params.innerHTML = "";
      var spec = specOf();
      if (!spec.id) return;
      if (model.value !== draft.model) model.value = draft.model;
      if (kind === "image") {
        var sizes = spec.sizes || ["1024x1024"];
        if (sizes.indexOf(draft.size) < 0) draft.size = sizes[0];
        params.appendChild(mediaPicker(sizes, draft.size, null, function (value) {
          draft.size = value;
          saveQuiet();
        }));
      } else {
        var durations = spec.durations || [5];
        if (durations.indexOf(draft.duration) < 0) draft.duration = durations[0];
        params.appendChild(mediaPicker(durations, draft.duration, function (v) { return v + " 秒"; }, function (value) {
          draft.duration = Number(value);
          updateCost();
          saveQuiet();
        }));
        params.appendChild(mediaPicker(spec.resolutions || ["768p"], draft.resolution, null, function (value) {
          draft.resolution = value;
          saveQuiet();
        }));
        var ratioPick = mediaPicker(spec.ratios || ["16:9"], draft.ratio, null, function (value) {
          draft.ratio = value;
          saveQuiet();
        });
        // 图生视频时画幅跟随首帧参考图，比例选项不生效，别让用户以为选了有用。
        if (draft.ref) {
          ratioPick.title = "有参考图时，画幅跟随参考图，这个比例不生效";
          ratioPick.style.opacity = "0.55";
          ratioPick.disabled = true;
        }
        params.appendChild(ratioPick);
      }
    }

    function updateCost() {
      var spec = specOf();
      var price = Number(spec.price || 0);
      var total = kind === "video" ? price * Number(draft.duration || 5) : price;
      cost.textContent = total ? "≈¥" + total.toFixed(2) : "免费";
    }

    function saveQuiet() {
      mediaSave(item.id, {
        model: draft.model, size: draft.size, duration: draft.duration,
        resolution: draft.resolution, ratio: draft.ratio, ref: draft.ref
      }, true).catch(function () {});
    }

    function syncModels() {
      var list = modelsFor();
      model.innerHTML = "";
      list.forEach(function (m) {
        var opt = document.createElement("option");
        opt.value = m.id;
        opt.title = m.note || "";
        opt.textContent = m.label + (m.kind === "video" ? " ¥" + m.price + "/秒" : (m.price ? " ¥" + m.price : " 免费"));
        model.appendChild(opt);
      });
      if (!list.length) {
        var none = document.createElement("option");
        none.value = "";
        none.textContent = "没有可用的模型";
        model.appendChild(none);
      }
      var known = false;
      list.forEach(function (m) { if (m.id === draft.model) known = true; });
      if (!known && list.length) draft.model = list[0].id;
      model.value = draft.model;
      refreshParams();
      updateCost();
    }

    model.addEventListener("change", function () {
      draft.model = model.value;
      refreshParams();
      updateCost();
      saveQuiet();
    });

    run.addEventListener("click", function () {
      if (String(draft.prompt || "").trim().length < 4) {
        toast("提示词还太短，先在对话里让它补齐", true);
        prompt.focus();
        return;
      }
      run.disabled = true;
      mediaPost("/" + encodeURIComponent(item.id), {
        action: "run",
        title: draft.title,
        prompt: draft.prompt,
        negative: draft.negative,
        model: draft.model,
        size: draft.size,
        duration: draft.duration,
        resolution: draft.resolution,
        ratio: draft.ratio,
        ref: draft.ref
      }).then(function (data) {
        ["status", "model", "size", "duration", "resolution", "ratio", "cost", "error", "ref", "ref_title"].forEach(function (key) {
          if (data.item[key] !== undefined) item[key] = data.item[key];
        });
        renderMediaStates();
        scheduleMediaPoll();
        toast("已提交，出来会出现在右边");
      }).catch(function (err) {
        run.disabled = false;
        toast(err.message, true);
      });
    });

    var row1 = document.createElement("div");
    row1.className = "media-controls";
    row1.appendChild(model);
    row1.appendChild(cost);

    var row2 = document.createElement("div");
    row2.className = "media-controls";
    row2.appendChild(params);
    row2.appendChild(run);

    var line = document.createElement("p");
    line.className = "media-state";

    card.appendChild(head);
    card.appendChild(prompt);
    card.appendChild(atMenu);
    card.appendChild(refRow);
    card.appendChild(more);
    card.appendChild(row1);
    card.appendChild(row2);
    card.appendChild(line);

    renderRef();
    syncModels();
    return card;
  }

  function renderMediaStates() {
    (state.media.items || []).forEach(function (item) {
      var card = document.querySelector('.media-card[data-id="' + item.id + '"]');
      if (!card) return;
      var busy = item.status === "queued" || item.status === "running";
      card.classList.toggle("running", busy);
      card.classList.toggle("failed", item.status === "failed");
      var line = card.querySelector(".media-state");
      var run = card.querySelector(".media-run");
      var text = "还没生成";
      var cls = "";
      if (item.status === "queued") { text = "排队中…"; cls = "busy"; }
      else if (item.status === "running") { text = "生成中…"; cls = "busy"; }
      else if (item.status === "done") {
        text = "已生成" + (item.ms ? " · " + Math.round(item.ms / 1000) + " 秒" : "");
        cls = "good";
      } else if (item.status === "failed") {
        text = item.error || "生成失败";
        cls = "bad";
      } else if (item.file) {
        text = "生成过一版，改完可以再生成";
      }
      if (line) {
        line.textContent = text;
        line.className = "media-state " + cls;
      }
      if (run) {
        run.disabled = busy;
        run.textContent = busy ? "生成中" : (item.file ? "再生成" : "生成");
      }
    });
  }

  function renderMediaGallery() {
    var box = $("media-gallery");
    if (!box) return;
    var done = (state.media.items || []).filter(function (it) { return it.file; });
    box.innerHTML = "";
    if (!done.length) {
      var empty = emptyState({
        icon: "inbox",
        title: "还没有媒体成品",
        text: "对话里勾上「媒体提示词」让它按项目和资料补齐，或者直接在这里新建一条。图片几秒出，视频 1–3 分钟，成品存在本项目的「媒体」文件夹。"
      });
      var actions = document.createElement("div");
      actions.className = "empty-actions";
      var imgBtn = document.createElement("button");
      imgBtn.type = "button";
      imgBtn.textContent = "新建图片";
      imgBtn.addEventListener("click", function () { newMediaDraft("image"); });
      var vidBtn = document.createElement("button");
      vidBtn.type = "button";
      vidBtn.textContent = "新建视频";
      vidBtn.addEventListener("click", function () { newMediaDraft("video"); });
      actions.appendChild(imgBtn);
      actions.appendChild(vidBtn);
      empty.appendChild(actions);
      box.appendChild(empty);
      return;
    }
    var grid = document.createElement("div");
    grid.className = "media-grid";
    done.forEach(function (item) { grid.appendChild(mediaFigure(item)); });
    box.appendChild(grid);
  }

  function mediaFigure(item) {
    var fig = document.createElement("figure");
    fig.className = "media-item";
    var url = mediaFileUrl(item.file) + "&v=" + encodeURIComponent(item.updated || item.created || "");
    if (item.kind === "video") {
      var video = document.createElement("video");
      video.src = url;
      video.controls = true;
      video.preload = "metadata";
      video.playsInline = true;
      fig.appendChild(video);
    } else {
      var img = document.createElement("img");
      img.src = url;
      img.alt = item.title || item.prompt || "生成的图片";
      img.loading = "lazy";
      fig.appendChild(img);
    }
    var cap = document.createElement("figcaption");
    cap.className = "media-cap";
    var name = document.createElement("span");
    name.className = "name";
    name.textContent = item.title || item.prompt || "未命名";
    name.title = name.textContent;
    var cost = document.createElement("span");
    cost.className = "cost";
    cost.textContent = item.cost ? "¥" + Number(item.cost).toFixed(2) : "";
    var use = null;
    if (item.kind !== "video") {
      use = document.createElement("button");
      use.type = "button";
      use.textContent = "引用";
      use.title = "用这张图再生成一条：改图或图生视频";
      use.addEventListener("click", function () { quoteMedia(item); });
    }
    var dl = document.createElement("a");
    dl.href = url;
    dl.download = (item.title || item.id) + (item.kind === "video" ? ".mp4" : ".png");
    dl.textContent = "下载";
    var del = document.createElement("button");
    del.type = "button";
    del.className = "del";
    del.textContent = "删除";
    del.addEventListener("click", function () { removeMedia(item); });
    cap.appendChild(name);
    cap.appendChild(cost);
    if (use) cap.appendChild(use);
    cap.appendChild(dl);
    cap.appendChild(del);
    fig.appendChild(cap);
    return fig;
  }

  function quoteMedia(item) {
    if (!state.project) return;
    mediaPost("", {
      kind: "image",
      model: "",
      title: "",
      prompt: "参考 @" + (item.title || item.id) + "，",
      ref: item.id
    }).then(function (data) {
      state.media.items.unshift(data.item);
      state.media.sig = mediaSignature();
      renderMediaList();
      var card = document.querySelector('.media-card[data-id="' + data.item.id + '"]');
      if (card) {
        var area = card.querySelector(".media-prompt");
        if (area) {
          area.focus();
          try { area.setSelectionRange(area.value.length, area.value.length); } catch (err) { /* noop */ }
        }
        if (card.scrollIntoView) card.scrollIntoView({ block: "nearest" });
      }
      toast("已新建一条，改完点生成");
    }).catch(function (err) { toast(err.message, true); });
  }

  function removeMedia(item) {
    if (!state.project) return;
    if (!confirm("删掉「" + (item.title || "这条") + "」和它的成品？")) return;
    api("projects/" + encodeURIComponent(state.project) + "/media/" + encodeURIComponent(item.id), { method: "DELETE" })
      .then(function () {
        state.media.items = (state.media.items || []).filter(function (it) { return it.id !== item.id; });
        state.media.sig = mediaSignature();
        renderMediaList();
        renderMediaStates();
        renderMediaGallery();
        state.media.gsig = gallerySignature();
      })
      .catch(function (err) { toast(err.message, true); });
  }

  function newMediaDraft(kind) {
    if (!state.project) return;
    mediaPost("", { kind: kind, title: "", prompt: "" }).then(function (data) {
      state.media.items.unshift(data.item);
      state.media.sig = mediaSignature();
      renderMediaList();
      var card = document.querySelector('.media-card[data-id="' + data.item.id + '"]');
      if (card) {
        var area = card.querySelector(".media-prompt");
        if (area) area.focus();
        if (card.scrollIntoView) card.scrollIntoView({ block: "nearest" });
      }
      updateMediaHint();
    }).catch(function (err) { toast(err.message, true); });
  }

  (function bindSourceDrop() {
    var drop = $("src-drop");
    var input = $("src-file");
    if (!drop || !input) return;
    drop.addEventListener("click", function (ev) {
      if (ev.target === input) return;
      input.click();
    });
    drop.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); input.click(); }
    });
    input.addEventListener("change", function () {
      queueSources(this.files);
      this.value = "";
    });
    ["dragenter", "dragover"].forEach(function (kind) {
      drop.addEventListener(kind, function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        drop.classList.add("is-over");
      });
    });
    ["dragleave", "dragend"].forEach(function (kind) {
      drop.addEventListener(kind, function (ev) {
        ev.preventDefault();
        if (kind === "dragleave" && drop.contains(ev.relatedTarget)) return;
        drop.classList.remove("is-over");
      });
    });
    drop.addEventListener("drop", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      drop.classList.remove("is-over");
      if (ev.dataTransfer && ev.dataTransfer.files) queueSources(ev.dataTransfer.files);
    });
    // 拖到面板别处时不要让浏览器直接打开文件
    document.addEventListener("dragover", function (ev) { ev.preventDefault(); });
    document.addEventListener("drop", function (ev) { ev.preventDefault(); });
  })();

  $("src-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (!state.project) return;
    var name = $("src-name").value.trim();
    if (name && !/\.(md|txt)$/i.test(name)) name += ".md";
    if (!name) { toast("写一个文件名", true); return; }
    api("projects/" + encodeURIComponent(state.project) + "/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name, text: $("src-text").value })
    }).then(function () {
      $("src-name").value = "";
      $("src-text").value = "";
      $("src-file").value = "";
      toast("已放入资料");
      loadSources();
    }).catch(function (err) { toast(err.message, true); });
  });

  document.querySelectorAll("#desk .rail-nav button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      showPanel(btn.getAttribute("data-panel"));
    });
  });

  document.querySelectorAll("#view-tabs button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      openAnalysis(btn.getAttribute("data-view"));
    });
  });

  function openReport() {
    if (!state.project) { toast("先进入一个项目", true); return; }
    var win = window.open(
      "viz/report.html?project=" + encodeURIComponent(state.project) + "&t=" + Date.now(),
      "_blank"
    );
    if (!win) toast("浏览器拦了新窗口，允许弹窗后再点一次", true);
    else toast("报告在新窗口打开，点「打印 / 另存为 PDF」");
  }

  function packProject() {
    if (!state.project) { toast("先进入一个项目", true); return; }
    location.href = "/geo/api/projects/" + encodeURIComponent(state.project) + "/export";
    toast("正在打包：三个文件夹、AGENT.md、标杆配方、评分与排期");
  }

  if ($("btn-report")) $("btn-report").addEventListener("click", openReport);
  if ($("btn-pack")) $("btn-pack").addEventListener("click", packProject);
  if ($("btn-pack-top")) $("btn-pack-top").addEventListener("click", packProject);
  if ($("btn-analysis-refresh")) {
    $("btn-analysis-refresh").addEventListener("click", function () {
      state.analysis.board = null;
      state.docs.loaded = false;
      state.media.loaded = false;
      openAnalysis(state.analysis.view);
      loadDocs();
      toast("已重新读取");
    });
  }
  $("btn-cal").addEventListener("click", function () {
    api("goldenset/calibrate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    }).then(function () {
      $("cal-status").textContent = "校准中…";
      toast("校准开始：每篇一次评分，跑完状态会更新");
      pollGold(0);
    }).catch(function (err) { toast(err.message, true); });
  });
  $("btn-cal-add").addEventListener("click", function () {
    var text = $("cal-text").value.trim();
    if (!text) { toast("先粘贴一篇稿子", true); return; }
    api("goldenset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: $("cal-title").value,
        text: text,
        expect: Number($("cal-expect").value)
      })
    }).then(function () {
      toast("已加入黄金集");
      $("cal-title").value = "";
      $("cal-text").value = "";
      $("cal-expect").value = "";
      loadGold();
    }).catch(function (err) { toast(err.message, true); });
  });
  $("judge-select").addEventListener("change", function () {
    if (!state.project) return;
    var sel = $("judge-select");
    api("projects/" + encodeURIComponent(state.project) + "/judge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model: sel.value })
    }).then(function (data) {
      toast(data.judge ? "评分裁判：换一个模型会自动挑一个非作者的" : "评分裁判：自动");
    }).catch(function (err) {
      toast(err.message, true);
    });
  });

  $("btn-media-refresh").addEventListener("click", function () { loadMedia(); });
  $("btn-media-image").addEventListener("click", function () { newMediaDraft("image"); });
  $("btn-media-video").addEventListener("click", function () { newMediaDraft("video"); });

  function consume(res, live) {
    var reader = res.body.getReader();
    var dec = new TextDecoder();
    var buf = "";
    var cards = {};
    function ensure(model) {
      var key = model || "工作区";
      if (!cards[key]) {
        var found = live && live.pane(key);
        cards[key] = found || card(key);
      }
      return cards[key];
    }
    function handle(raw) {
      var event = "message";
      var dataLine = "";
      raw.split("\n").forEach(function (line) {
        if (line.indexOf("event:") === 0) event = line.slice(6).trim();
        if (line.indexOf("data:") === 0) dataLine += line.slice(5).trim();
      });
      if (!dataLine) return;
      var data = JSON.parse(dataLine);
      if (event === "chat") {
        if (data.id) state.chatId = data.id;
        if (data.title) {
          var known = false;
          state.chats.forEach(function (row) {
            if (row.id === data.id) {
              row.title = data.title;
              known = true;
            }
          });
          if (!known && data.id) {
            state.chats.unshift({ id: data.id, title: data.title, updated: "", created: "" });
          }
          renderChatList();
        }
        return;
      }
      if (event === "done") {
        document.querySelectorAll(".switch-pane.streaming").forEach(function (pane) {
          pane.classList.remove("streaming");
        });
        if (data.chat) state.chatId = data.chat;
        if (data.title) {
          state.chats.forEach(function (row) {
            if (row.id === state.chatId) row.title = data.title;
          });
          renderChatList();
        }
        // 一轮结束：稿子可能变了，把文档状态和分析数据一起刷新。
        loadDocs();
        state.analysis.board = null;
        if (state.panel === "analysis") openAnalysis(state.analysis.view);
        return;
      }
      if (!data.model) {
        if (event === "status" && live) live.note(data.text || "");
        return;
      }
      var box = ensure(data.model);
      if (event === "status") box.meta.textContent = data.text || "";
      if (event === "think" && box.thinkBody) {
        box.think.hidden = false;
        box.think.classList.add("open");
        if (box.pane) box.pane.classList.add("streaming");
        box.thinkBody.textContent += data.text || "";
      }
      if (event === "content") {
        if (box.pane) box.pane.classList.add("streaming");
        paintReply(box, (box.raw || "") + (data.text || ""));
      }
      if (event === "tool") box.meta.textContent = (data.name || "工具") + (data.path ? " · " + data.path : "");
      if (event === "search") {
        var bits = ["检索 " + (data.query || "")];
        if (data.engine) bits.push(data.engine);
        if (typeof data.hits === "number") bits.push(data.hits + " 条");
        if (data.cached) bits.push("缓存命中");
        if (data.exhausted) bits.push("次数已用完");
        if (data.error) bits.push("失败");
        box.meta.textContent = bits.join(" · ");
      }
      if (event === "commit") {
        var notes = (data.adjustments || []).map(function (a) { return a.slot + "：" + a.what; }).join("\n");
        box.meta.textContent = notes || data.result || "已汇总";
      }
      if (event === "score") {
        box.meta.textContent = data.ok
          ? "评分 " + (typeof data.total === "number" ? data.total : "") + " · " + (data.text || "")
          : "未评分 · " + (data.text || "");
      }
      if (event === "plan") {
        box.meta.textContent = data.ok
          ? "排期 " + (data.count || 0) + " 家 · " + (data.text || "")
          : "未排期 · " + (data.text || "");
      }
      if (event === "error") {
        box.body.classList.add("err");
        box.body.classList.remove("md");
        box.raw = (box.raw || "") + (data.text || "出错");
        box.body.textContent = box.raw;
        if (live) live.mark(data.model, true);
      }
      if (!live || live.active() === data.model) {
        // 先让 paintReply 排的帧把内容写进去，再跟着滚。
        requestAnimationFrame(function () { stickThread(); });
      }
    }
    function pump() {
      return reader.read().then(function (step) {
        if (step.done) return cards;
        buf += dec.decode(step.value, { stream: true });
        var idx;
        while ((idx = buf.indexOf("\n\n")) >= 0) {
          var raw = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          if (raw.trim()) handle(raw);
        }
        return pump();
      });
    }
    return pump();
  }

  function setBusy(flag) {
    state.busy = !!flag;
    var btn = $("btn-send");
    btn.disabled = !!flag;
    btn.classList.toggle("busy", !!flag);
    btn.setAttribute("aria-busy", flag ? "true" : "false");
    var label = btn.querySelector(".send-label");
    if (label) label.textContent = flag ? "生成中…" : "发送";
    $("composer").classList.toggle("running", !!flag);
  }

  // 上游边缘代理会缓冲 SSE、甚至在一个回合超过 5 分钟时直接掐断连接。
  // 服务端仍会把这一轮跑完；这里轮询对话文件，把结果取回来，避免页面只剩一句「发送失败」。
  var recoverToken = 0;
  var recoverTimer = 0;

  function cancelRecover() {
    recoverToken += 1;
    if (recoverTimer) {
      clearTimeout(recoverTimer);
      recoverTimer = 0;
    }
  }

  function recoverRound(project, chatsBefore, cardBox) {
    var token = ++recoverToken;
    var tries = 0;
    var sentChat = state.chatId;
    function finishBad(text) {
      if (token !== recoverToken) return;
      if (!cardBox || !cardBox.body) return;
      cardBox.body.textContent = text;
    }
    function tick() {
      if (token !== recoverToken || state.project !== project) return;
      tries += 1;
      loadChats().then(function () {
        var candidate = sentChat && state.chats.some(function (r) { return r.id === sentChat; }) ? sentChat : "";
        if (!candidate) {
          var fresh = state.chats.filter(function (r) { return chatsBefore.indexOf(r.id) < 0; });
          if (fresh.length) candidate = fresh[0].id;
        }
        if (!candidate) {
          if (tries < 60) recoverTimer = setTimeout(tick, 6000);
          else finishBad("连接中断，服务端没有返回结果。刷新对话看看，或重新发送。");
          return;
        }
        return api("projects/" + encodeURIComponent(project) + "/chats/" + encodeURIComponent(candidate)).then(function (data) {
          var msgs = (data.chat && data.chat.messages) || [];
          if (msgs.some(function (m) { return m.role === "assistant"; })) {
            applyChat(data.chat);
            if (cardBox && cardBox.el && cardBox.el.parentNode) cardBox.el.parentNode.removeChild(cardBox.el);
            toast("已取回服务端结果");
            return;
          }
          if (tries < 60) recoverTimer = setTimeout(tick, 6000);
          else finishBad("连接中断，服务端还没有写回结果。稍后刷新对话看看，或重新发送。");
        });
      }).catch(function () {
        if (tries < 60) recoverTimer = setTimeout(tick, 6000);
        else finishBad("连接中断，也没能重新读到对话。刷新页面再试。");
      });
    }
    recoverTimer = setTimeout(tick, 4000);
  }

  $("composer").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (state.busy || !state.project) return;
    var message = $("input").value.trim();
    var models = selected(state.pickedModels);
    if (!message) return;
    if (!models.length) { toast("至少选一个模型", true); return; }
    cancelRecover();
    var pid = state.project;
    var chatsBefore = (state.chats || []).map(function (row) { return row.id; });
    setBusy(true);
    appendUser(message);
    $("input").value = "";
    var live = mountSwitch(models);
    var body = {
      message: message,
      models: models,
      skills: selected(state.pickedSkills),
      effort: $("effort").value || "high",
      chat: state.chatId || ""
    };
    var failed = null;
    fetch("/geo/api/projects/" + encodeURIComponent(state.project) + "/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }).then(function (res) {
      if (!res.ok) {
        return res.json().then(function (data) {
          var err = new Error(data.error || ("HTTP " + res.status));
          err.status = res.status;
          throw err;
        });
      }
      return consume(res, live);
    }).then(function () {
      return loadChats().catch(function () {});
    }).catch(function (err) {
      failed = err;
      if (err.status && err.status >= 400 && err.status < 500) {
        var bad = card("发送失败");
        bad.body.textContent = err.message;
        return;
      }
      var c = card("连接中断");
      c.body.textContent = (err.message || "连接中断") + "。服务端可能还在生成，正在尝试取回结果…";
      recoverRound(pid, chatsBefore, c);
    }).then(function () {
      setBusy(false);
      if (failed) return;
      return syncChat();
    });
  });

  $("thread").addEventListener("scroll", syncFollow, { passive: true });

  $("input").addEventListener("keydown", function (ev) {
    // 输入法选词时按回车是确认候选词，不能当成发送。
    if (ev.isComposing || ev.keyCode === 229) return;
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      $("composer").requestSubmit();
    }
  });

  boot();
})();
