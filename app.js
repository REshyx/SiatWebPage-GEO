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
    research: { loaded: false, data: null, timer: 0, picked: {}, pickedInit: false, open: "", detail: {}, mode: "cite",
      tab: "ask", draft: "", origin: "collected", channel: "", perModel: 20 },
    analysis: { view: "analysis", board: null, loading: false, data: null, run: null, openId: "", timer: 0, reports: null, decision: null, rpTimer: 0, objKind: "report", objResult: null, wb: null, wbRun: null, wbDraft: "", wbTools: null, wbPoll: 0, wbModal: null, wbHistory: null, wbTab: "work", wbArtifactFilter: "all", wbMetricResult: null, wbSlotsDetail: false, wbExportUrl: "" },
    media: { items: [], models: [], loaded: false, sig: "", gloaded: false, gsig: "", timer: 0 },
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

  function hydrateMd(root) {
    if (!root) return;
    root.querySelectorAll("[data-md]").forEach(function (el) {
      renderMd(el, el.getAttribute("data-md") || "");
      el.removeAttribute("data-md");
    });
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
    Study.references(box.body,parsed.text);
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
      if (state.panel === "collect") renderDump();
    }).catch(function (err) {
      if (!box) return;
      box.innerHTML = "";
      box.appendChild(emptyState({ icon: "inbox", title: "读取失败", text: err.message }));
    });
  }

  var DUMP_ORIGIN = { collected: "真实采集", assumed: "模型推演", user: "用户提供" };

  function loadResearch(quiet) {
    if (!state.project) return Promise.resolve();
    var box = $("dump");
    if (box && !state.research.loaded && !quiet) box.innerHTML = '<p class="proj-empty">读取中…</p>';
    var pid = state.project;
    var base = "projects/" + encodeURIComponent(pid);
    return Promise.all([
      api(base + "/research"),
      api(base + "/research/overview").catch(function () { return null; })
    ]).then(function (out) {
      if (state.project !== pid) return;
      var data = out[0];
      state.research.data = data.research || null;
      state.research.overview = (out[1] && out[1].overview) || null;
      state.research.loaded = true;
      updateRail();
      var rows = (state.research.data && state.research.data.queries) || [];
      var badge = $("dump-count");
      if (badge) badge.textContent = rows.length ? String(rows.length) : "";
      if (state.panel === "collect") renderDump();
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
      var data = state.research.data || {};
      var defaults = data.defaults || [];
      var picked = {};
      defaults.forEach(function (id) {
        if (models.indexOf(id) >= 0) picked[id] = 1;
      });
      if (!Object.keys(picked).length) picked[models[0]] = 1;
      state.research.picked = picked;
      state.research.pickedInit = true;
    }
    return state.research.picked || {};
  }

  var DUMP_TAB_KEYS = { ask: 1, run: 1, look: 1 };

  function dumpTab() {
    return DUMP_TAB_KEYS[state.research.tab] ? state.research.tab : "ask";
  }

  // 切分区会重绘整页，没提交的输入先收回 state，回来时还接得上。
  function captureDumpInputs() {
    var input = $("dump-input");
    if (input) state.research.draft = input.value;
    var origin = $("dump-origin");
    if (origin) state.research.origin = origin.value;
    var channel = $("dump-channel");
    if (channel) state.research.channel = channel.value;
    var per = $("dump-per");
    if (per && Number(per.value) >= 5) state.research.perModel = Math.min(40, Math.floor(Number(per.value)));
    var mode = $("dump-mode");
    if (mode) state.research.mode = mode.value;
  }

  function syncDumpToolbar(tab, queries, runs, note, batch) {
    document.querySelectorAll("#dump-tabs [data-dump-tab]").forEach(function (btn) {
      var on = btn.getAttribute("data-dump-tab") === tab;
      btn.classList.toggle("on", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
    var ask = $("dump-count-ask");
    if (ask) ask.textContent = queries.length ? String(queries.length) : "";
    var run = $("dump-count-run");
    if (run) run.textContent = runs.length ? String(runs.length) : "";
    var noteBox = $("dump-tab-note");
    if (noteBox) {
      noteBox.textContent = note || "";
      noteBox.classList.toggle("is-run", !!batch);
    }
  }

  function researchScope() {
    var data = state.research.data || {};
    return data.scope || { tools: [], engines: [] };
  }

  function researchSearchMeta() {
    var data = state.research.data || {};
    return data.search || { chain: [], ready: [] };
  }

  function researchCatalog() {
    var data = state.research.data || {};
    return data.catalog || [];
  }

  function platformSlug(id) {
    return String(id || "").replace(/[^A-Za-z0-9._+-]+/g, "_").replace(/^[._]+|[._]+$/g, "").slice(0, 64);
  }

  function scopeCardHtml() {
    var scope = researchScope();
    var meta = researchSearchMeta();
    var catalog = researchCatalog();
    var tools = scope.tools || [];
    var on = function (key) { return tools.indexOf(key) >= 0; };
    var engines = scope.engines || [];
    var nativeOn = !!scope.native;
    var chips = (meta.chain || []).map(function (name) {
      var ready = (meta.ready || []).indexOf(name) >= 0;
      var picked = ready && engines.indexOf(name) >= 0;
      return '<button type="button" class="chip' + (picked ? " on" : "") + (ready ? "" : " is-off") +
        '" data-scope-engine="' + esc(name) + '"' + (ready ? "" : ' disabled title="未配置密钥"') + ">" +
        esc(name) + (ready ? "" : " · 未配置") + "</button>";
    }).join("");
    var nativeList = catalog.map(function (row) {
      return esc(row.label) + (row.native ? " ✓" : " —");
    }).join(" · ");
    var html = '<section class="dump-card scope-card"><header><h3>采集范围</h3>' +
      '<p class="hint">内建联网优先交给模型官方链路；开了之后不支持的模型自动退回工具。不勾就是纯模型回答，和以前的数据可比。' +
      "范围按项目保存，生成问句和采集共用。</p></header>" +
      '<div class="dump-row scope-row">' +
      '<button type="button" class="chip' + (nativeOn ? " on" : "") + '" data-scope-native="1">优先用模型内建联网</button>' +
      '<span class="hint">内建联网：' + (nativeList || "无") + "</span></div>" +
      '<div class="dump-row scope-row">' +
      '<span class="hint">工具检索（内建不可用时）</span>' +
      '<button type="button" class="chip' + (on("search") ? " on" : "") + '" data-scope-tool="search">联网检索</button>' +
      '<button type="button" class="chip' + (on("fetch") ? " on" : "") + '" data-scope-tool="fetch">抓网页</button>' +
      '<button type="button" class="chip' + (on("sources") ? " on" : "") + '" data-scope-tool="sources">读上传资料</button>' +
      '</div>';
    if (on("search")) {
      html += '<div class="dump-row scope-row"><span class="hint">检索引擎</span><div class="chips">' +
        (chips || '<span class="hint">没有可用引擎</span>') + "</div></div>";
    }
    html += "</section>";
    return html;
  }

  function saveScope(patch) {
    var next = JSON.parse(JSON.stringify(researchScope()));
    next.tools = next.tools || [];
    next.engines = next.engines || [];
    if (patch.native !== undefined) next.native = !!patch.native;
    if (patch.tool) {
      var i = next.tools.indexOf(patch.tool);
      if (i >= 0) next.tools.splice(i, 1); else next.tools.push(patch.tool);
    }
    if (patch.engine) {
      var j = next.engines.indexOf(patch.engine);
      if (j >= 0) next.engines.splice(j, 1); else next.engines.push(patch.engine);
    }
    api("projects/" + encodeURIComponent(state.project) + "/research/scope", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(next)
    }).then(function () {
      return loadResearch(true);
    }).catch(function (err) {
      toast(err.message, true);
    });
  }

  function researchProbeScope() {
    var data = state.research.data || {};
    return data.probeScope || { web: true, sources: false };
  }

  function probeScopeRowHtml() {
    var scope = researchProbeScope();
    return '<div class="dump-row scope-row"><span class="label">调研范围</span>' +
      '<button type="button" class="chip' + (scope.web ? " on" : "") + '" data-probe-scope="web">联网（原生）</button>' +
      '<button type="button" class="chip' + (scope.sources ? " on" : "") + '" data-probe-scope="sources">读资料</button>' +
      '<span class="hint">' + (scope.web ? "先检索再出问句" : "纯推演") +
      (scope.sources ? " · 会读资料夹" : "") + "</span></div>";
  }

  function saveProbeScope(field) {
    var scope = researchProbeScope();
    var next = { web: !!scope.web, sources: !!scope.sources };
    next[field] = !next[field];
    api("projects/" + encodeURIComponent(state.project) + "/research/probe-scope", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(next)
    }).then(function () {
      return loadResearch(true);
    }).catch(function (err) {
      toast(err.message, true);
    });
  }

  function dumpAsk(queries, runs, probe) {
    var origin = state.research.origin === "collected" ? "collected" : "user";
    var html = '<section class="dump-card">' +
      '<header><h3>加入提问</h3><p class="hint">手动加入的都算「用户提供」；一行一条，也可以从文件导入。</p></header>' +
      '<textarea id="dump-input" rows="5" placeholder="郑州比较好的快洗店是什么">' +
      esc(state.research.draft || "") + "</textarea>" +
      '<div class="dump-row">' +
      '<label>来源 <select id="dump-origin">' +
      '<option value="user"' + (origin === "user" ? " selected" : "") + ">用户提供</option>" +
      '<option value="collected"' + (origin === "collected" ? " selected" : "") + ">真实采集</option>" +
      "</select></label>" +
      '<button type="button" class="mini" id="btn-dump-file">从文件导入</button>' +
      '<input type="file" id="dump-file" accept=".txt,.md,.csv,.tsv" hidden>' +
      '<button type="button" id="btn-dump-add">加入提问单</button>' +
      "</div></section>";

    var perModel = state.research.perModel || 20;
    html += '<section class="dump-card"><header><h3>先问模型：用户会怎么搜</h3>' +
      '<p class="hint">用「采集」里选中的平台各自生成问句，生成结果标为「模型推演」；' +
      "模型模仿真实用户搜索，不预设类目，意图 / 主题在分析阶段归纳。</p></header>" +
      probeScopeRowHtml() +
      '<div class="dump-row"><label>每个模型 <input id="dump-per" type="number" min="5" max="40" value="' +
      perModel + '"></label>' +
      '<button type="button" data-probe-run="1"' + (probe && probe.status === "running" ? " disabled" : "") + ">" +
      (probe && probe.status === "running" ? "生成中…" : "生成问句") + "</button>" +
      '<span class="hint">' + (probe
        ? "上次：" + (probe.done || 0) + "/" + (probe.total || 0) + " 个模型，新增 " + (probe.added || 0) + " 条"
        : "还没有跑过；建议先跑一次，再补真实搜索词") + "</span></div></section>";

    html += '<section class="dump-card"><header><h3>提问单（' + queries.length + '）</h3>' +
      '<p class="hint">按来源分板块：模型生成的按模型分，手动加入的按「用户提供 / 真实采集」分。</p></header>';
    if (!queries.length) {
      html += '<p class="proj-empty">还没有提问。</p></section>';
      return html;
    }
    var catalog = researchCatalog();
    var labelByChannel = {};
    var chanOrder = {};
    catalog.forEach(function (row, idx) {
      var slug = platformSlug(row.id);
      labelByChannel[slug] = row.label || row.id;
      chanOrder[slug] = idx;
    });
    var byGroup = {};
    var order = [];
    var groupLabel = {};
    queries.forEach(function (row) {
      var channel = row.channel || "";
      var key;
      if (channel && labelByChannel[channel]) {
        key = channel;
        groupLabel[key] = labelByChannel[channel];
      } else {
        key = "origin:" + (row.origin || "user");
        groupLabel[key] = DUMP_ORIGIN[row.origin] || "用户提供";
      }
      if (!byGroup[key]) {
        byGroup[key] = [];
        order.push(key);
      }
      byGroup[key].push(row);
    });
    var originOrder = { "origin:user": 900, "origin:collected": 901, "origin:assumed": 902 };
    order.sort(function (a, b) {
      var ia = chanOrder[a] != null ? chanOrder[a] : (originOrder[a] != null ? originOrder[a] : 999);
      var ib = chanOrder[b] != null ? chanOrder[b] : (originOrder[b] != null ? originOrder[b] : 999);
      return ia - ib;
    });
    var activeQuery = state.research.queryTab;
    if (order.indexOf(activeQuery) < 0) activeQuery = order[0] || "";
    state.research.queryTab = activeQuery;

    html += '<div class="dump-row"><div class="chips" id="dump-query-tabs">';
    order.forEach(function (key) {
      html += '<button type="button" class="chip' + (key === activeQuery ? " on" : "") +
        '" data-query-tab="' + esc(key) + '">' + esc(groupLabel[key] || key) + "（" + byGroup[key].length + "）</button>";
    });
    html += "</div></div>";

    var runCount = {};
    runs.forEach(function (row) { runCount[row.queryId] = (runCount[row.queryId] || 0) + 1; });
    html += '<table class="dump-table dump-queries"><thead><tr><th>#</th><th>提问</th><th>来源</th><th>采集</th><th></th></tr></thead><tbody>';
    (byGroup[activeQuery] || []).forEach(function (row) {
      html += "<tr>" +
        '<td class="dim">' + esc(row.id) + "</td>" +
        "<td>" + esc(row.text) + "</td>" +
        '<td class="dim">' + esc(DUMP_ORIGIN[row.origin] || row.origin || "") + "</td>" +
        '<td class="dim">' + (runCount[row.id] || 0) + "</td>" +
        '<td><button type="button" class="mini" data-del-query="' + esc(row.id) + '">删</button></td>' +
        "</tr>";
    });
    html += "</tbody></table></section>";
    return html;
  }

  function dumpRunView(queries, runs, batch) {
    var models = researchModels();
    var picked = researchPicked();
    var chosen = models.filter(function (name) { return picked[name]; });
    var calls = queries.length * chosen.length;
    var planned = Math.min(calls, 40);
    var catalog = researchCatalog();
    var metaById = {};
    catalog.forEach(function (row) { metaById[row.id] = row; });
    var chips = models.map(function (name) {
      var row = metaById[name] || {};
      var text = row.label || shortModel(name);
      if (row.tier === "light") text += " · 轻量";
      else if (row.tier === "balanced") text += " · 均衡";
      else if (row.tier === "flagship") text += " · 旗舰";
      var title = (row.provider ? row.provider + " · " : "") + (row.note || name);
      return '<button type="button" class="chip' + (picked[name] ? " on" : "") + '" data-plat="' + esc(name) +
        '" title="' + esc(title) + '">' + esc(text) + "</button>";
    }).join("");
    var mode = state.research.mode || "cite";
    var progress = batch
      ? "进度 " + (batch.done || 0) + "/" + (batch.total || 0)
      : (!queries.length ? "提问单还是空的，先去「提问」加问句"
        : "已选 " + chosen.length + " 个平台 · " + queries.length + " 条提问 · 预计 " + planned + " 次调用" +
          (calls > 40 ? "（上限 40，按未采优先截断）" : ""));

    var scopeNote = (researchScope().tools || []).length ? " · 带工具" : " · 纯模型";
    var html = scopeCardHtml() + '<section class="dump-card">' +
      '<header><h3>采集</h3><p class="hint">每条提问 × 每个平台各问一次；回答原样存，引用按域名归类，推荐只记提及与位次。' +
      "也可以在工作台勾「采集」技能，让模型补问句后直接发起。信源偏好 / 洞察 / 立项结论在「立项」页。</p></header>" +
      '<div class="dump-row"><div class="chips" id="dump-platforms">' + chips + "</div>" +
      '<label>模式 <select id="dump-mode">' +
      '<option value="cite"' + (mode === "cite" ? " selected" : "") + ">带来源追问</option>" +
      '<option value="native"' + (mode === "native" ? " selected" : "") + ">原生提问</option>" +
      "</select></label>" +
      '<button type="button" id="btn-dump-run"' + (batch || !queries.length ? " disabled" : "") + ">" +
      (batch ? "采集中…" : "跑采集") + "</button>" +
      '<span class="hint" id="dump-progress">' + esc(progress + scopeNote) + "</span></div></section>";

    var byModel = {};
    var groupOrder = [];
    runs.forEach(function (row) {
      var key = row.model || row.platform || "";
      if (!byModel[key]) {
        byModel[key] = [];
        groupOrder.push(key);
      }
      byModel[key].push(row);
    });
    var catOrder = {};
    catalog.forEach(function (row, idx) { catOrder[row.id] = idx; });
    groupOrder.sort(function (a, b) {
      var ia = catOrder[a] == null ? 999 : catOrder[a];
      var ib = catOrder[b] == null ? 999 : catOrder[b];
      return ia - ib;
    });
    var active = state.research.runTab;
    if (groupOrder.indexOf(active) < 0) active = groupOrder[0] || "";
    state.research.runTab = active;

    html += '<section class="dump-card"><header><h3>最近采集（' + runs.length + '）</h3>' +
      '<p class="hint">按模型分板块，点上面的模型切换；点一行看原始回答。引用数和推荐数是这一条回答里数出来的，不是估的。</p></header>';
    if (!runs.length) {
      html += '<p class="proj-empty">还没有采集记录。</p></section>';
      return html;
    }
    html += '<div class="dump-row"><div class="chips" id="dump-run-tabs">';
    groupOrder.forEach(function (key) {
      var meta = metaById[key] || {};
      html += '<button type="button" class="chip' + (key === active ? " on" : "") +
        '" data-run-tab="' + esc(key) + '">' + esc(meta.label || shortModel(key)) +
        "（" + byModel[key].length + "）</button>";
    });
    html += "</div></div>";

    var rows = byModel[active] || [];
    var meta = metaById[active] || {};
    var tierText = meta.tier === "light" ? "轻量" : meta.tier === "balanced" ? "均衡" : meta.tier === "flagship" ? "旗舰" : "";
    var modes = {};
    rows.forEach(function (row) {
      var mode = row.searchMode || "none";
      modes[mode] = (modes[mode] || 0) + 1;
    });
    var modeParts = [];
    if (modes.native) modeParts.push("内建 " + modes.native);
    if (modes.tools) modeParts.push("工具 " + modes.tools);
    if (modes.none) modeParts.push("纯模型 " + modes.none);
    var sub = (meta.provider ? meta.provider + " · " : "") + (tierText ? tierText + " · " : "") +
      "检索方式：" + (modeParts.join(" / ") || "—");
    html += '<p class="dump-scope">' + esc(sub) + "</p>" +
      '<table class="dump-table dump-runs" data-cols="6"><thead><tr><th>提问</th><th>引用</th><th>推荐</th><th>工具</th><th>品牌</th><th>时间</th></tr></thead><tbody>';
    rows.forEach(function (row) {
      var toolCell = row.searchMode === "native" ? "内建"
        : ((row.tools || row.searches || row.fetches)
          ? "搜" + (row.searches || 0) + " 抓" + (row.fetches || 0)
          : "—");
      html += '<tr class="dump-run" data-platform="' + esc(row.platform) + '" data-run="' + esc(row.id) + '">' +
        "<td>" + esc(String(row.query || "").slice(0, 34)) + "</td>" +
        '<td class="dim">' + (row.citations || 0) + "</td>" +
        '<td class="dim">' + (row.recCount || 0) + "</td>" +
        '<td class="dim">' + esc(toolCell) + "</td>" +
        '<td class="dim">' + (row.brandMentioned ? "✓" : "—") + "</td>" +
        '<td class="dim">' + esc(shortStamp(row.at) || "") + "</td></tr>";
      html += '<tr class="dump-detail" data-detail="' + esc(row.id) + '" hidden></tr>';
    });
    html += "</tbody></table></section>";
    return html;
  }

  function lookTab() {
    return state.research.lookTab === "runs" ? "runs" : "ask";
  }

  function chartRows(rows, total) {
    var max = 1;
    rows.forEach(function (row) { if (Number(row.count) > max) max = Number(row.count); });
    return rows.map(function (row) {
      var width = Math.round(Number(row.count) * 100 / max);
      var pctText = total ? " · " + (Math.round(Number(row.count) * 1000 / total) / 10) + "%" : "";
      return '<div class="chart-row"><span class="chart-label" title="' + esc(row.name) + '">' +
        esc(row.name) + '</span><span class="chart-track"><i style="width:' + width +
        '%"></i></span><span class="chart-val">' + row.count + esc(pctText) + "</span></div>";
    }).join("");
  }

  function chartCard(title, rows, total, note) {
    var html = '<section class="dump-card"><header><h3>' + title + "</h3>" +
      (note ? '<p class="hint">' + esc(note) + "</p>" : "") + "</header>";
    if (!rows || !rows.length) html += '<p class="proj-empty">还没有数据。</p>';
    else html += '<div class="chart">' + chartRows(rows, total) + "</div>";
    return html + "</section>";
  }

  function dumpLook(src, recs, ov) {
    ov = ov || {};
    var total = ov.total || 0;
    var labeled = ov.labeled || 0;
    var tab = lookTab();
    var html = '<div class="dump-row"><div class="chips" id="dump-look-tabs">' +
      '<button type="button" class="chip' + (tab === "ask" ? " on" : "") +
      '" data-look-tab="ask">提问分析</button>' +
      '<button type="button" class="chip' + (tab === "runs" ? " on" : "") +
      '" data-look-tab="runs">采集分析</button></div><span class="hint">' +
      (tab === "ask" ? "提问单的形状：归纳、意图、主题、阶段、覆盖"
        : "采集结果的质量：模型差异、来源、推荐") + "</span></div>";

    if (tab === "ask") {
      html += '<section class="dump-card"><header><h3>语料标注</h3>' +
        '<p class="hint">意图 / 主题 / 决策阶段由模型从本批问句归纳；归纳之后下面的分布才有类目。</p></header>' +
        '<div class="dump-row"><button type="button" data-induce="1">' +
        (total && labeled >= total ? "重新归纳" : "归纳主题 / 意图") + "</button>" +
        '<span class="hint">已标 ' + labeled + " / " + total + " 条" +
        (total && labeled >= total ? "" : "；还没归纳") + "</span></div>";
      if ((ov.intents || []).length) {
        html += '<div class="dump-row scope-row"><span class="label">意图</span>' +
          ov.intents.map(function (x) {
            return '<span class="chip on">' + esc(x.name) + "（" + x.count + "）</span>";
          }).join("") + "</div>";
      }
      if ((ov.topics || []).length) {
        html += '<div class="dump-row scope-row"><span class="label">主题</span>' +
          ov.topics.map(function (x) {
            return '<span class="chip on">' + esc(x.name) + "（" + x.count + "）</span>";
          }).join("") + "</div>";
      }
      html += "</section>";

      html += '<div class="dump-grid">' +
        chartCard("意图分布", ov.intents, total, "分母是提问单全部 " + total + " 条") +
        chartCard("主题分布", ov.topics, total, "主题由模型归纳，不是预设类目") +
        chartCard("决策阶段", ov.funnels, total, "发现 → 认知 → 考虑 → 决策") +
        "</div>";

      html += '<section class="dump-card"><header><h3>覆盖率（按主题）</h3>' +
        '<p class="hint">这一主题下有多少提问已经被采集过。</p></header>';
      if (!(ov.coverage || []).length) html += '<p class="proj-empty">还没有数据。</p>';
      else {
        html += '<div class="chart">';
        ov.coverage.forEach(function (row) {
          html += '<div class="chart-row"><span class="chart-label" title="' + esc(row.topic) + '">' +
            esc(row.topic) + '</span><span class="chart-track"><i style="width:' + row.rate +
            '%"></i></span><span class="chart-val">' + row.collected + "/" + row.queries +
            " · " + row.rate + "%</span></div>";
        });
        html += "</div>";
      }
      html += "</section>";
      return html;
    }

    html += '<section class="dump-card"><header><h3>模型差异</h3>' +
      '<p class="hint">平均引用、品牌提及率与零引用次数；数字来自采集记录，可回查。</p></header>';
    if (!(ov.models || []).length) html += '<p class="proj-empty">还没有采集。</p>';
    else {
      html += '<table class="dump-table"><thead><tr><th>平台</th><th>采集</th><th>平均引用</th><th>品牌提及</th><th>平均推荐</th><th>零引用</th></tr></thead><tbody>';
      ov.models.forEach(function (row) {
        html += "<tr><td>" + esc(shortModel(row.platform)) + '</td><td class="dim">' + row.ok + "/" + row.runs +
          '</td><td class="dim">' + row.citeAvg + '</td>' +
          '<td class="dim"><span class="chart-inline"><i style="width:' + Math.min(100, row.brandRate) +
          '%"></i></span>' + row.brandRate + "%</td>" +
          '<td class="dim">' + row.recAvg + '</td><td class="dim">' + row.zero + "</td></tr>";
      });
      html += "</tbody></table>";
    }
    html += "</section>";

    html += '<div class="dump-grid">';
    html += chartCard("来源类型", ov.sourceTypes, ov.sources || 0, "只算答案里真正引用的来源");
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
    return html;
  }

  function renderDump() {
    var box = $("dump");
    if (!box) return;
    var data = state.research.data;
    if (!data) {
      syncDumpToolbar(dumpTab(), [], [], "", null);
      box.innerHTML = "";
      box.appendChild(emptyState({
        icon: "inbox",
        title: "还没有调研数据",
        text: "先把提问加进来，选平台跑一次采集。",
        suggests: []
      }));
      return;
    }
    captureDumpInputs();
    var st = data.stats || {};
    var by = st.byOrigin || {};
    var queries = data.queries || [];
    var runs = data.runs || [];
    var batch = runningBatch();
    var tab = dumpTab();
    var src = data.sourcesTop || [];
    var recs = data.recsTop || [];

    var note;
    if (tab === "ask") {
      note = "真实 " + (by.collected || 0) + " · 推演 " + (by.assumed || 0) + " · 用户 " + (by.user || 0);
    } else if (tab === "run") {
      note = batch
        ? "采集中 " + (batch.done || 0) + "/" + (batch.total || 0)
        : "成功 " + (st.ok || 0) + " / " + (st.runs || 0) + " 次";
    } else {
      var ov = state.research.overview || {};
      note = lookTab() === "runs"
        ? "采集 " + (st.runs || 0) + " 次 · 引用 " + (st.sources || 0) + " 条 · 推荐 " + (st.recs || 0) + " 条"
        : "提问 " + queries.length + " 条 · 已标 " + (ov.labeled || 0);
    }
    if (batch && tab !== "run") {
      note = "采集中 " + (batch.done || 0) + "/" + (batch.total || 0) + " · " + note;
    }

    syncDumpToolbar(tab, queries, runs, note, batch);

    var html = "";

    if (tab === "ask") html += dumpAsk(queries, runs, (data.probes || [])[0]);
    else if (tab === "run") html += dumpRunView(queries, runs, batch);
    else html += dumpLook(src, recs, state.research.overview);

    box.innerHTML = html;
  }

  function dumpImport() {
    var input = $("dump-input");
    var text = input ? input.value : "";
    if (!text.trim()) {
      toast("先把提问粘进来", true);
      return;
    }
    var origin = ($("dump-origin") && $("dump-origin").value) || "user";
    api("projects/" + encodeURIComponent(state.project) + "/research/queries", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text, origin: origin, channel: "" })
    }).then(function (data) {
      if (input) input.value = "";
      state.research.draft = "";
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
      body: JSON.stringify({ platforms: picked, mode: mode, scope: researchScope() })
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
      body: JSON.stringify({ models: picked, perModel: per, scope: researchScope(), probeScope: researchProbeScope() })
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
        if (state.panel === "collect") {
          toast(probe ? ("问句生成完成 · 新增 " + (probe.added || 0) + " 条") : "问句生成结束");
          renderDump();
        }
      });
    }, 3000);
  }

  function toggleRun(id, tr) {
    var pid = state.project, platform = tr.dataset.platform, key = JSON.stringify([pid, platform, id]);
    var next = tr.nextElementSibling;
    if (!next || next.getAttribute("data-detail") !== id) return;
    if (!next.hidden) {
      next.hidden = true;
      return;
    }
    var table = tr.closest ? tr.closest("table") : null;
    var cols = table && table.getAttribute("data-cols") ? Number(table.getAttribute("data-cols")) : 7;
    if (!cols || cols < 1) cols = 7;
    var paint = function (detail) {
      var scope = detail.scope || {};
      var modeLabel = detail.searchMode === "native" ? "内建联网"
        : detail.searchMode === "tools" ? "工具检索" : "纯模型";
      var scopeLabel = (scope.tools || []).map(function (key) {
        return key === "search" ? "联网检索" : key === "fetch" ? "抓网页" : "读资料";
      }).join(" + ") || "未开工具";
      if (scope.engines && scope.engines.length) scopeLabel += "（" + scope.engines.join("、") + "）";
      if (detail.nativeError) scopeLabel += " · 已回退：" + detail.nativeError;
      var trace = (detail.toolTrace || []).map(function (item) {
        var args = item.args || {};
        var arg = args.query || args.url || args.name || "";
        return "· " + item.name + " " + String(arg).slice(0, 60) + " → " + (item.ok ? "ok" : "fail") +
          " " + (item.ms || 0) + "ms";
      }).join("\n");
      var rows = (detail.citationRows || []).map(function (row) {
        return "[" + row.n + "] " + row.type + " · " + (row.via || "text") + "/" + (row.depth || "cited") +
          " · " + row.url;
      }).join("\n");
      next.innerHTML = '<td colspan="' + cols + '"><div class="dump-answer">' +
        '<p class="dump-scope">范围：' + esc(modeLabel + " · " + scopeLabel) + "</p>" +
        '<div class="md" data-md="' + esc(detail.answer || "（空）") + '"></div>' +
        (trace ? '<pre class="dump-cites">' + esc(trace) + "</pre>" : "") +
        (rows ? '<pre class="dump-cites">' + esc(rows) + "</pre>" : "") + "</div></td>";
      hydrateMd(next);
      next.hidden = false;
    };
    if (state.research.detail[key]) {
      paint(state.research.detail[key]);
      return;
    }
    next.innerHTML = '<td colspan="' + cols + '"><p class="proj-empty">读取中…</p></td>';
    next.hidden = false;
    api("projects/" + encodeURIComponent(state.project) + "/research/runs/" + encodeURIComponent(id) + "?platform=" + encodeURIComponent(platform))
      .then(function (data) {
        if (state.project !== pid || !next.isConnected || next.hidden) return;
        state.research.detail[key] = data.run;
        paint(data.run);
      })
      .catch(function (err) {
        next.innerHTML = '<td colspan="' + cols + '"><p class="proj-empty">' + esc(err.message) + "</p></td>";
      });
  }

  function outputTitle(file) {
    return String(file.model || file.slot || "").replace(/\.md$/, "");
  }

  function outputSource(slot) {
    if (slot === "信息收集") return "来自采集";
    if (slot === "洞察汇总") return "来自分析";
    if (slot === "立项方案") return "来自决策";
    return "生成视图";
  }

  function onDumpTabClick(ev) {
    var target = ev.target;
    if (!target || !target.closest) return;
    var btn = target.closest("[data-dump-tab]");
    if (!btn) return;
    var tab = btn.getAttribute("data-dump-tab");
    if (tab === dumpTab()) return;
    state.research.tab = tab;
    renderDump();
    var box = $("dump");
    if (box) box.scrollTop = 0;
  }

  function onDumpClick(ev) {
    var target = ev.target;
    if (!target || !target.closest) return;
    var induce = target.closest("[data-induce]");
    if (induce) {
      if (induce.disabled) return;
      induce.disabled = true;
      toast("正在归纳主题 / 意图…");
      api("projects/" + encodeURIComponent(state.project) + "/research/induce", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}"
      }).then(function (data) {
        toast("已归纳 " + (data.labeled || 0) + " / " + (data.total || 0) + " 条");
        return loadResearch(true);
      }).catch(function (err) {
        toast(err.message, true);
        induce.disabled = false;
      });
      return;
    }
    if (target.closest("[data-go-analysis]")) {
      showPanel("analysis");
      return;
    }
    var del = target.closest("[data-del-query]");
    if (del) {
      dumpDelete(del.getAttribute("data-del-query"));
      return;
    }
    var scopeTool = target.closest("[data-scope-tool]");
    if (scopeTool) {
      saveScope({ tool: scopeTool.getAttribute("data-scope-tool") });
      return;
    }
    var scopeNative = target.closest("[data-scope-native]");
    if (scopeNative) {
      saveScope({ native: !researchScope().native });
      return;
    }
    var probeScopeBtn = target.closest("[data-probe-scope]");
    if (probeScopeBtn) {
      saveProbeScope(probeScopeBtn.getAttribute("data-probe-scope"));
      return;
    }
    var scopeEngine = target.closest("[data-scope-engine]");
    if (scopeEngine) {
      saveScope({ engine: scopeEngine.getAttribute("data-scope-engine") });
      return;
    }
    var lookBtn = target.closest("[data-look-tab]");
    if (lookBtn) {
      state.research.lookTab = lookBtn.getAttribute("data-look-tab");
      renderDump();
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
    var out = target.closest("[data-out]");
    if (out) {
      openOutput(Number(out.getAttribute("data-out")));
      return;
    }
    var runTab = target.closest("[data-run-tab]");
    if (runTab) {
      state.research.runTab = runTab.getAttribute("data-run-tab");
      renderDump();
      return;
    }
    var queryTab = target.closest("[data-query-tab]");
    if (queryTab) {
      state.research.queryTab = queryTab.getAttribute("data-query-tab");
      renderDump();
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

  function projectCard() {
    var card = document.createElement("section");
    card.className = "agent-card";
    var h = document.createElement("h3");
    h.textContent = "项目操作";
    var hint = document.createElement("p");
    hint.className = "hint";
    hint.textContent = "导出本项目的交付包，或回到项目列表换一个项目。";
    card.appendChild(h);
    card.appendChild(hint);
    var row = document.createElement("div");
    row.className = "row";
    var back = document.createElement("button");
    back.type = "button";
    back.textContent = "返回项目列表";
    back.addEventListener("click", function () {
      if (state.busy) return;
      location.hash = "";
    });
    var pack = document.createElement("button");
    pack.type = "button";
    pack.textContent = "导出交付包";
    pack.addEventListener("click", packProject);
    row.appendChild(back);
    row.appendChild(pack);
    card.appendChild(row);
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
      hint.textContent = "AGENT.md 是所有模型共享的项目底稿；标杆配方会注入到下一轮的提示里。";
      head.appendChild(h2);
      head.appendChild(hint);
      box.appendChild(head);
      box.appendChild(projectCard());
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
    var collect = $("nav-collect");
    if (collect) {
      var stats = (state.research.data && state.research.data.stats) || {};
      collect.textContent = stats.queries ? String(stats.queries) : "";
    }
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

  function paintAnalysisMeta() {
    var el = $("analysis-meta");
    if (!el) return;
    var rows = (state.analysis.data && state.analysis.data.runs) || [];
    el.textContent = rows.length
      ? "已出 " + rows.length + " 份分析 · 数字由服务端算，解读由模型写"
      : "还没有分析结果";
  }

  function openAnalysis() {
    if (!state.project) return;
    loadWorkbench();
  }

  // ---------- 立项工作台：工作台 / 产物 / 指标 / 交付 ----------

  var WB_DEFAULT_TOOLS = [
    "analysis.compute", "analysis.save", "report.data", "report.save", "report.review",
    "decision.data", "decision.save", "review.object", "metric.run"
  ];
  var WB_GROUPS = [
    { id: "analysis", label: "分析", tools: ["analysis.compute", "analysis.save"] },
    { id: "report", label: "报告", tools: ["report.data", "report.save", "report.review"] },
    { id: "decision", label: "结论", tools: ["decision.data", "decision.save"] },
    { id: "metric", label: "指标", tools: ["metric.run"] },
    { id: "review", label: "审读", tools: ["review.object"] }
  ];
  var WB_GROUP_TOOLS = {};
  WB_GROUPS.forEach(function (group) {
    group.tools.forEach(function (tid) { WB_GROUP_TOOLS[tid] = group.id; });
  });
  var WB_PRESET_TOOLS = {
    metrics: ["analysis.compute", "analysis.save", "metric.run"],
    report: ["report.data", "report.save"],
    decision: ["decision.data", "decision.save"],
    review: ["report.review", "review.object"]
  };

  function wbToolList() {
    return (state.analysis.wb && state.analysis.wb.tools) || [];
  }

  function wbTool(id) {
    return wbToolList().filter(function (row) { return row.id === id; })[0] || null;
  }

  function defaultWbTools(wb) {
    var available = {};
    ((wb && wb.tools) || []).forEach(function (row) {
      if (row.agent) available[row.id] = true;
    });
    var picked = WB_DEFAULT_TOOLS.filter(function (id) { return available[id]; });
    if (!picked.length) {
      picked = ((wb && wb.tools) || []).filter(function (row) { return row.agent; })
        .map(function (row) { return row.id; });
    }
    return picked;
  }

  function wbSetRunBtn(running) {
    var btn = $("wb-run");
    if (!btn) return;
    btn.disabled = !!running;
    btn.textContent = running ? "运行中…" : "运行";
  }

  function loadWorkbench(keep) {
    if (!state.project) return Promise.resolve();
    var pid = state.project;
    return api("projects/" + encodeURIComponent(pid) + "/workbench").then(function (data) {
      if (state.project !== pid) return;
      var wb = data.workbench || {};
      state.analysis.wb = wb;
      if (!state.analysis.wbTools) state.analysis.wbTools = defaultWbTools(wb);
      var runs = wb.runs || [];
      var selected = state.analysis.wbRun;
      if (!selected && runs.length) selected = runs[0];
      else if (selected) {
        var hit = runs.filter(function (row) { return row.id === selected.id; })[0];
        if (hit && (hit.steps || []).length) selected = hit;
      }
      state.analysis.wbRun = selected || null;
      renderWorkbench();
      wbSetRunBtn(!!wb.running);
      if (wb.running) startWbPoll(wb.running, pid);
    }).catch(function (err) { toast(err.message, true); });
  }

  function startWbPoll(id, pid, attempt) {
    attempt = attempt || 0;
    if (state.analysis.wbPoll) clearTimeout(state.analysis.wbPoll);
    state.analysis.wbPoll = setTimeout(function () {
      state.analysis.wbPoll = 0;
      api("projects/" + encodeURIComponent(pid) + "/workbench/runs/" + encodeURIComponent(id))
        .then(function (data) {
          if (state.project !== pid) return;
          state.analysis.wbRun = data.run;
          renderWbTrace();
          if (data.run.status === "running") {
            startWbPoll(id, pid, 0);
          } else {
            wbSetRunBtn(false);
            loadWorkbench(true);
            toast(data.run.status === "done" ? "这一轮跑完了" : "这一轮失败了", data.run.status !== "done");
          }
        }).catch(function (err) {
          if (attempt < 3) {
            startWbPoll(id, pid, attempt + 1);
          } else {
            toast("读取运行轨迹失败：" + err.message, true);
          }
        });
    }, 1800);
  }

  function renderWorkbench() {
    renderWbTabs();
    renderWbMeta();
    renderWbPresets();
    renderWbModels();
    renderWbSlots();
    renderWbDirect();
    renderWbArtifacts();
    renderWbMetrics();
    renderWbDeliver();
    renderWbTrace();
    var prompt = $("wb-prompt");
    if (prompt) prompt.value = state.analysis.wbDraft || "";
  }

  function renderWbTabs() {
    var tab = state.analysis.wbTab || "work";
    document.querySelectorAll("#wb-tabs [data-wb-tab]").forEach(function (btn) {
      var on = btn.getAttribute("data-wb-tab") === tab;
      btn.classList.toggle("on", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
    ["work", "artifacts", "metrics", "deliver"].forEach(function (name) {
      var view = $("wb-view-" + name);
      if (view) view.hidden = name !== tab;
    });
  }

  function wbArtifactItems() {
    var a = (state.analysis.wb && state.analysis.wb.artifacts) || {};
    return a;
  }

  function renderWbMeta() {
    var el = $("wb-meta");
    if (!el) return;
    var wb = state.analysis.wb || {};
    var dump = wb.dump || {};
    var parts = [
      "提问 " + (dump.queries || 0),
      "采集 " + (dump.runs || 0),
      "引用 " + (dump.sources || 0),
      "推荐 " + (dump.recs || 0)
    ];
    if (wb.running) parts.push("运行中");
    el.textContent = parts.join(" · ");
  }

  function renderWbPresets() {
    var box = $("wb-presets");
    if (!box) return;
    var wb = state.analysis.wb || {};
    var presets = wb.presets || [];
    var custom = wb.customPresets || [];
    var html = presets.map(function (row) {
      return '<button type="button" data-wb-preset="' + esc(row.id) + '">' + esc(row.label) + "</button>";
    }).join("");
    html += custom.map(function (row) {
      return '<span class="wb-preset-custom">' +
        '<button type="button" data-wb-custom-preset="' + esc(row.id) + '" title="' + esc(row.prompt || "") + '">' +
        esc(row.name) + "</button>" +
        '<button type="button" class="wb-preset-del" data-wb-preset-del="' + esc(row.id) +
        '" aria-label="删除预设">×</button></span>';
    }).join("");
    box.innerHTML = html;
  }

  function renderWbModels() {
    var sel = $("wb-model");
    if (!sel) return;
    var models = (state.analysis.wb && state.analysis.wb.models) || state.models || [];
    var current = sel.value;
    sel.innerHTML = models.map(function (m) {
      return '<option value="' + esc(m) + '">' + esc(m) + "</option>";
    }).join("");
    if (current && models.indexOf(current) >= 0) sel.value = current;
  }

  function renderWbSlots() {
    var box = $("wb-slots");
    if (!box) return;
    var picked = (state.analysis.wbTools || []).filter(function (tid) { return WB_GROUP_TOOLS[tid]; });
    var html = WB_GROUPS.map(function (group) {
      var tools = group.tools.filter(function (tid) { return wbTool(tid); });
      if (!tools.length) return "";
      var on = tools.every(function (tid) { return picked.indexOf(tid) >= 0; });
      var some = tools.some(function (tid) { return picked.indexOf(tid) >= 0; });
      var cls = on ? "on" : some ? "partial" : "";
      return '<button type="button" class="wb-group-chip ' + cls + '" data-wb-group="' + esc(group.id) +
        '" aria-pressed="' + (on ? "true" : "false") + '">' + esc(group.label) +
        "<em>" + tools.length + "</em></button>";
    }).join("");
    box.innerHTML = html || '<span class="hint">工具还没加载。</span>';

    var detail = $("wb-slots-detail");
    if (detail) {
      var detailHtml = "";
      WB_GROUPS.forEach(function (group) {
        var tools = group.tools.filter(function (tid) { return wbTool(tid); });
        if (!tools.length) return;
        detailHtml += '<span class="wb-slot-group">' + esc(group.label) + "</span>" +
          tools.map(function (tid) {
            var tool = wbTool(tid);
            var on = picked.indexOf(tid) >= 0;
            return '<button type="button" class="wb-slot' + (on ? " on" : "") + '" data-wb-slot="' +
              esc(tid) + '" aria-pressed="' + (on ? "true" : "false") + '" title="' +
              esc(tool.desc || "") + '">' + esc(tool.label || tid) + "</button>";
          }).join("");
      });
      detail.innerHTML = detailHtml;
      detail.hidden = !state.analysis.wbSlotsDetail;
    }
    var detailBtn = $("wb-slots-detail-btn");
    if (detailBtn) {
      detailBtn.setAttribute("aria-expanded", state.analysis.wbSlotsDetail ? "true" : "false");
      detailBtn.textContent = state.analysis.wbSlotsDetail ? "收起" : "细节";
    }
  }

  function renderWbDirect() {
    var box = $("wb-direct");
    if (!box) return;
    var direct = ["analysis.compute", "analysis.interpret", "report.data", "decision.data", "review.object"];
    box.innerHTML = direct.map(function (tid) {
      var tool = wbTool(tid);
      if (!tool || !tool.direct) return "";
      return '<button type="button" data-wb-tool="' + esc(tid) + '">' + esc(tool.label) + "</button>";
    }).join("") || '<span class="hint">没有可直算的工具。</span>';
  }

  function renderWbArtifacts() {
    var box = $("wb-artifacts");
    if (!box) return;
    var a = wbArtifactItems();
    var filter = state.analysis.wbArtifactFilter || "all";
    var groups = [
      { key: "analyses", kind: "analysis", label: "分析", row: function (row) {
        return { kind: "analysis", id: row.id, label: row.recipe || row.id,
          meta: [row.status, shortStamp(row.at), (row.tables || 0) + " 表"].join(" · ") };
      } },
      { key: "reports", kind: "report", label: "报告", row: function (row) {
        return { kind: "report", id: row.id, label: row.title || row.id,
          meta: [row.status, shortStamp(row.at), (row.chapters || 0) + " 章"].join(" · ") };
      } },
      { key: "decisions", kind: "decision", label: "结论", row: function (row) {
        return { kind: "decision", id: row.id, label: row.verdict || row.id,
          meta: [shortStamp(row.at), "立项结论"].join(" · ") };
      } },
      { key: "deliverables", kind: "deliverable", label: "交付物", row: function (row) {
        return { kind: "deliverable", id: row.id, label: row.title || row.id,
          meta: [(row.chars || 0) + " 字"].join(" · ") };
      } }
    ];
    var html = "";
    groups.forEach(function (group) {
      if (filter !== "all" && filter !== group.kind) return;
      var rows = a[group.key] || [];
      if (!rows.length) return;
      html += '<div class="wb-art-section"><h4>' + group.label + "（" + rows.length + "）</h4>" +
        rows.map(function (row) {
          var item = group.row(row);
          return '<div class="wb-art-row"><div class="grow"><b>' + esc(item.label) +
            "</b><span>" + esc(item.meta || "") + "</span></div>" +
            '<button type="button" class="mini" data-wb-artifact-kind="' + item.kind +
            '" data-wb-artifact-id="' + esc(item.id) + '">查看</button></div>';
        }).join("") + "</div>";
    });
    box.innerHTML = html || '<p class="wb-art-empty">还没有产物。跑一轮分析或报告就会出现在这里。</p>';
    document.querySelectorAll("#wb-artifact-filters [data-wb-art-filter]").forEach(function (btn) {
      var on = btn.getAttribute("data-wb-art-filter") === filter;
      btn.classList.toggle("on", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
  }

  function renderWbMetrics() {
    var formBox = $("wb-metric-form");
    if (formBox && !formBox.getAttribute("data-ready")) {
      formBox.innerHTML = wbMetricForm();
      formBox.setAttribute("data-ready", "1");
      wbSyncMetricFields();
    }
    var resultBox = $("wb-metric-result");
    if (resultBox) {
      var res = state.analysis.wbMetricResult;
      resultBox.innerHTML = res ? '<h4>' + esc(res.title || res.id) + "</h4>" +
        wbTable({ columns: res.columns, rows: res.rows, note: (res.notes || []).join("；") }) +
        '<div class="wb-run-actions"><button type="button" class="mini" data-wb-artifact-kind="metric" data-wb-artifact-id="' +
        esc(res.id) + '">查看 / 晋级</button></div>' : "";
    }
    var m = (state.analysis.wb && state.analysis.wb.metrics) || {};
    var registry = m.registry || [];
    var adhoc = m.adhoc || [];
    var regBox = $("wb-metric-registry");
    if (regBox) {
      regBox.innerHTML = registry.length ? registry.map(function (row) {
        return '<div class="wb-art-row"><div class="grow"><b>' + esc(row.name || row.id) +
          "</b><span>" + esc(row.source || "") + " · v" + (row.version || 1) + "</span></div>" +
          '<button type="button" class="mini" data-wb-artifact-kind="metric" data-wb-artifact-id="' +
          esc(row.id) + '">查看</button></div>';
      }).join("") : '<p class="wb-art-empty">还没有正式指标。</p>';
    }
    var adhocBox = $("wb-metric-adhoc");
    if (adhocBox) {
      adhocBox.innerHTML = adhoc.length ? adhoc.map(function (row) {
        return '<div class="wb-art-row"><div class="grow"><b>' + esc(row.title || row.id) +
          "</b><span>" + esc(row.sourceLabel || row.source || "") + " · " +
          (row.promotedTo ? "已晋级" : "ad-hoc") + "</span></div>" +
          '<button type="button" class="mini" data-wb-artifact-kind="metric" data-wb-artifact-id="' +
          esc(row.id) + '">查看</button></div>';
      }).join("") : '<p class="wb-art-empty">还没有临时指标。</p>';
    }
  }

  function wbPdfUrl(file) {
    var fname = String(file.model || "");
    if (fname.slice(-3) !== ".md") fname += ".md";
    return "/geo/api/projects/" + encodeURIComponent(state.project) +
      "/outputs/html?slot=" + encodeURIComponent(file.slot || "") +
      "&name=" + encodeURIComponent(fname);
  }

  function renderWbDeliver() {
    var box = $("wb-deliverables");
    if (!box) return;
    var rows = (wbArtifactItems().deliverables || []);
    box.innerHTML = rows.length ? rows.map(function (row) {
      return '<div class="wb-deliverable"><b>' + esc(row.slot || "") + "</b><span>" +
        esc(row.model || "") + " · " + (row.chars || 0) + " 字</span>" +
        '<div class="wb-run-actions"><button type="button" class="mini" data-wb-artifact-kind="deliverable" data-wb-artifact-id="' +
        esc(row.id) + '">查看</button><a class="mini" href="' + wbPdfUrl(row) +
        '" target="_blank" rel="noopener">PDF</a></div></div>';
    }).join("") : '<p class="wb-art-empty">还没有交付物。跑一次分析或结论后会自动生成。</p>';
    var link = $("wb-deliver-link");
    if (link) {
      link.innerHTML = state.analysis.wbExportUrl
        ? '<a class="mini" href="' + esc(state.analysis.wbExportUrl) + '" download>下载交付包 zip</a>'
        : "";
    }
  }

  function wbTable(table) {
    if (!table) return "";
    var cols = table.columns || [];
    var rows = table.rows || [];
    return '<table class="wb-result-table"><thead><tr>' +
      cols.map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") +
      "</tr></thead><tbody>" +
      rows.slice(0, 10).map(function (row) {
        return "<tr>" + row.map(function (cell) { return "<td>" + esc(cell) + "</td>"; }).join("") + "</tr>";
      }).join("") + "</tbody></table>" +
      (rows.length > 10 ? '<p class="hint">只显示前 10 行，共 ' + rows.length + " 行。</p>" : "") +
      (table.note ? '<p class="hint">' + esc(table.note) + "</p>" : "");
  }

  function wbFacts(facts) {
    if (!facts || !facts.length) return "";
    return '<ul class="wb-facts">' + facts.slice(0, 12).map(function (x) {
      return "<li>" + esc(x) + "</li>";
    }).join("") + "</ul>";
  }

  function wbArtifactButton(kind, id, label) {
    return '<button type="button" class="mini" data-wb-artifact-kind="' + esc(kind) +
      '" data-wb-artifact-id="' + esc(id) + '">' + esc(label || (kind + " " + id)) + "</button>";
  }

  function wbResultHtml(result, compact) {
    if (!result) return "";
    if (result.error && !result.facts && !result.tables && !result.metric) {
      return '<p class="an-error">' + esc(result.error) + "</p>";
    }
    var html = "";
    if (result.facts) html += wbFacts(result.facts);
    if (result.review) {
      html += '<div class="wb-review">' + wbFacts(result.review.facts) +
        ((result.review.tables || []).length
          ? (compact
            ? '<details class="wb-tables"><summary>审读表格（' + result.review.tables.length + '）</summary>' +
              result.review.tables.map(wbTable).join("") + "</details>"
            : result.review.tables.map(wbTable).join(""))
          : "") + "</div>";
    }
    if (result.metric) {
      html += '<div class="wb-metric-result"><b>' + esc(result.metric.title || result.metric.id) + "</b>" +
        wbTable({ columns: result.metric.columns, rows: result.metric.rows, note: result.metric.notes && result.metric.notes[0] }) +
        '<p class="hint">' + esc(result.metric.notes ? result.metric.notes.join("；") : "") + "</p></div>";
    }
    if (result.tables && result.tables.length) {
      if (compact) {
        html += '<details class="wb-tables"><summary>表格（' + result.tables.length + "）</summary>" +
          result.tables.map(wbTable).join("") + "</details>";
      } else {
        html += result.tables.map(wbTable).join("");
      }
    }
    if (result.text) html += '<pre class="wb-step-text">' + esc(result.text) + "</pre>";
    if (result.body) html += '<pre class="wb-step-text">' + esc(result.body) + "</pre>";
    if (result.url) {
      html += '<p><a class="mini" href="' + esc(result.url) + '" target="_blank" rel="noopener">打开下载</a></p>';
    }
    if (result.runId) html += wbArtifactButton("analysis", result.runId, "查看分析 " + result.runId);
    if (result.reportId) html += wbArtifactButton("report", result.reportId, "查看报告 " + result.reportId);
    if (result.decisionId) html += wbArtifactButton("decision", result.decisionId, "查看结论 " + result.decisionId);
    if (result.errors && result.errors.length) {
      html += '<p class="an-error">' + result.errors.map(esc).join("；") + "</p>";
    }
    return html;
  }

  function wbStepHtml(step) {
    if (step.type === "assistant") {
      return '<div class="wb-step"><div class="wb-step-text">' + esc(step.text || "") + "</div></div>";
    }
    var ok = step.ok !== false;
    return '<div class="wb-step">' +
      '<div class="wb-step-head"><b>' + esc(step.label || step.name || "工具") + "</b>" +
      '<span class="' + (ok ? "ok" : "bad") + '">' + (ok ? "成功" : "失败") + "</span>" +
      (step.ms ? '<span class="hint">' + step.ms + "ms</span>" : "") +
      "</div>" +
      (step.error ? '<p class="an-error">' + esc(step.error) + "</p>" : "") +
      wbResultHtml(step.result || {}, true) +
      '<details><summary>参数 / 原始结果</summary><pre class="wb-step-text">' +
      esc(JSON.stringify({ args: step.args || {}, result: step.result || {} }, null, 2).slice(0, 12000)) +
      "</pre></details></div>";
  }

  function wbRunCard(run, compact) {
    if (!run) return "";
    var status = run.status || "done";
    var statusLabel = status === "running" ? "运行中" : status === "failed" ? "失败" : "完成";
    var kind = run.kind === "agent" ? "Agent" : "直接工具";
    var html = '<div class="wb-run-card ' + esc(status) + '">' +
      '<div class="wb-run-head"><b>' + esc(kind) + "</b>" +
      '<span class="wb-run-status ' + esc(status) + '">' + statusLabel + "</span>" +
      (run.model ? '<span class="hint">' + esc(run.model) + "</span>" : "") +
      '<span class="hint">' + esc(shortStamp(run.at)) + "</span></div>";
    if (run.prompt) html += '<p class="wb-run-prompt">' + esc(run.prompt) + "</p>";
    if (!compact) {
      (run.steps || []).forEach(function (step) { html += wbStepHtml(step); });
      if (run.text && !(run.steps || []).some(function (s) { return s.type === "assistant" && s.text === run.text; })) {
        html += '<div class="wb-run-text">' + esc(run.text) + "</div>";
      }
      if (status === "running") html += '<p class="hint">还在跑，页面会自动刷新…</p>';
      if (run.error) html += '<p class="an-error">' + esc(run.error) + "</p>";
    }
    if (run.artifacts && run.artifacts.length) {
      html += '<div class="wb-run-actions">' + run.artifacts.map(function (a) {
        return wbArtifactButton(a.kind, a.id, "打开 " + (a.kind === "analysis" ? "分析" : a.kind === "report" ? "报告" : a.kind === "decision" ? "结论" : a.kind));
      }).join("") + "</div>";
    }
    if (run.kind === "agent" && run.prompt) {
      html += '<div class="wb-run-actions"><button type="button" class="mini" data-wb-fill="' +
        esc(run.id) + '">填入指令</button>' +
        '<button type="button" class="mini" data-wb-replay="' + esc(run.id) + '">重放</button></div>';
    } else if (run.kind === "tool") {
      html += '<div class="wb-run-actions"><button type="button" class="mini" data-wb-replay="' +
        esc(run.id) + '">重跑这个工具</button></div>';
    }
    return html + "</div>";
  }

  function renderWbTrace() {
    var box = $("wb-trace");
    if (!box) return;
    var run = state.analysis.wbRun;
    var runs = (state.analysis.wb && state.analysis.wb.runs) || [];
    var html = "";
    if (!run) {
      html += '<div class="wb-card"><p class="proj-empty">还没有运行。写一句指令，或从「直接算」拿一个结果。</p></div>';
    } else {
      html += wbRunCard(run, false);
    }
    var history = runs.filter(function (row) { return !run || row.id !== run.id; }).slice(0, 5);
    if (history.length) {
      html += '<div class="wb-card"><header class="wb-card-head"><h3>最近运行</h3><span class="hint">点一条看轨迹</span></header>' +
        '<div class="wb-history">' + history.map(function (row) {
          return '<button type="button" data-wb-run="' + esc(row.id) + '"><span>' +
            esc(row.prompt || (row.tools && row.tools[0]) || row.id) + "</span><em>" +
            esc(shortStamp(row.at)) + " · " + esc(row.status) + "</em></button>";
        }).join("") + "</div></div>";
    }
    box.innerHTML = html;
  }


  function wbFieldOptions(key) {
    var wb = state.analysis.wb || {};
    if (key === "recipes") return (wb.recipes || []).map(function (r) { return { value: r.id, label: r.title }; });
    if (key === "templates") return (wb.templates || []).map(function (r) { return { value: r.id, label: r.title }; });
    if (key === "reports") return ((wb.reviewTargets || {}).reports || []).map(function (r) {
      return { value: r.id, label: r.title || r.id };
    });
    if (key === "sources") return ((wb.reviewTargets || {}).sources || []).map(function (r) {
      return { value: r.id, label: r.label || r.id };
    });
    if (key === "media") return ((wb.reviewTargets || {}).media || []).map(function (r) {
      return { value: r.id, label: r.label || r.id };
    });
    if (Array.isArray(key)) return key.map(function (x) { return { value: x, label: x }; });
    return [];
  }

  function wbSelect(name, options, value, extra) {
    return '<select name="' + esc(name) + '"' + (extra || "") + ">" + options.map(function (opt) {
      var v = typeof opt === "string" ? opt : opt.value;
      var label = typeof opt === "string" ? opt : opt.label;
      return '<option value="' + esc(v) + '"' + (String(v) === String(value) ? " selected" : "") + ">" +
        esc(label) + "</option>";
    }).join("") + "</select>";
  }

  function wbField(field) {
    var name = field.id;
    var label = '<span>' + esc(field.label) + (field.required ? " *" : "") + "</span>";
    if (field.type === "select") {
      return "<label>" + label + wbSelect(name, wbFieldOptions(field.options), "") + "</label>";
    }
    if (field.type === "textarea") {
      return "<label>" + label + '<textarea name="' + esc(name) + '" rows="3"></textarea></label>';
    }
    if (field.type === "json") {
      return "<label>" + label + '<textarea name="' + esc(name) + '" rows="5" placeholder="JSON，例如 []"></textarea></label>';
    }
    return "<label>" + label + '<input name="' + esc(name) + '" type="text"></label>';
  }

  function wbToolForm(tool) {
    var fields = (tool.fields || []).map(wbField).join("");
    return '<form class="wb-form" data-wb-form="' + esc(tool.id) + '">' +
      '<p class="hint">' + esc(tool.desc) + "</p>" + fields +
      '<div class="wb-form-actions"><button type="button" class="mini" data-wb-modal-cancel="1">取消</button>' +
      '<button type="submit" class="wb-run-btn">运行</button></div></form>';
  }

  function wbMetricForm() {
    var m = (state.analysis.wb && state.analysis.wb.metrics) || {};
    var sources = m.sources || [];
    var kinds = m.kinds || [];
    var first = sources[0] || { fields: [] };
    var groupOptions = [{ value: "", label: "不分组" }].concat(first.fields.map(function (f) {
      return { value: f.id, label: f.label };
    }));
    return '<form class="wb-form" data-wb-form="metric.run">' +
      '<p class="hint">只读 DSL：选数据源、指标、分组和过滤；不会执行任意代码。结果标 ad-hoc，可人工晋级。</p>' +
      '<div class="wb-row">' +
      '<label><span>数据源</span>' + wbSelect("source", sources.map(function (s) {
        return { value: s.id, label: s.label };
      }), first.id || "", ' id="wb-metric-source"') + "</label>" +
      '<label><span>指标</span>' + wbSelect("metric", kinds.map(function (k) {
        return { value: k.id, label: k.label };
      }), "count", ' id="wb-metric-kind"') + "</label>" +
      "</div>" +
      '<div class="wb-row">' +
      '<label><span>分组字段</span><select name="group_by" id="wb-metric-group">' +
      groupOptions.map(function (o) {
        return '<option value="' + esc(o.value) + '">' + esc(o.label) + "</option>";
      }).join("") + "</select></label>" +
      '<label><span>计算字段（distinct/sum/avg 用）</span><select name="field" id="wb-metric-field"></select></label>' +
      "</div>" +
      '<div class="wb-row">' +
      '<label><span>过滤字段（可选）</span><select name="filter_field" id="wb-metric-filter-field"></select></label>' +
      '<label><span>操作</span>' + wbSelect("filter_op", (m.filters || ["="]).map(function (x) {
        return { value: x, label: x };
      }), "=", ' id="wb-metric-filter-op"') + "</label>" +
      '<label><span>值</span><input name="filter_value" id="wb-metric-filter-value" type="text"></label>' +
      "</div>" +
      '<div class="wb-row">' +
      '<label><span>排序</span>' + wbSelect("order", [{ value: "desc", label: "从大到小" }, { value: "asc", label: "从小到大" }], "desc") + "</label>" +
      '<label><span>最多行数</span><input name="limit" type="number" min="1" max="50" value="20"></label>' +
      '<label><span>标题</span><input name="title" type="text" placeholder="可选"></label>' +
      "</div>" +
      '<div class="wb-form-actions"><button type="submit" class="wb-run-btn">跑这个指标</button></div></form>';
  }

  function wbReviewForm(tool) {
    var kind = "report";
    var targets = wbFieldOptions("reports");
    return '<form class="wb-form" data-wb-form="' + esc(tool.id) + '">' +
      '<p class="hint">' + esc(tool.desc) + "</p>" +
      '<div class="wb-row"><label><span>对象类型</span>' +
      wbSelect("kind", [{ value: "report", label: "报告" }, { value: "source", label: "资料" }, { value: "media", label: "媒体" }],
        kind, ' id="wb-review-kind"') + "</label>" +
      '<label><span>对象</span><select name="target" id="wb-review-target">' +
      targets.map(function (o) {
        return '<option value="' + esc(o.value) + '">' + esc(o.label) + "</option>";
      }).join("") + "</select></label></div>" +
      '<div class="wb-form-actions"><button type="button" class="mini" data-wb-modal-cancel="1">取消</button>' +
      '<button type="submit" class="wb-run-btn">审读</button></div></form>';
  }

  function openWbModal(title, html) {
    var modal = $("wb-modal");
    if (!modal) return;
    $("wb-modal-title").textContent = title;
    $("wb-modal-body").innerHTML = html;
    modal.hidden = false;
  }

  function closeWbModal() {
    var modal = $("wb-modal");
    if (modal) modal.hidden = true;
    if ($("wb-modal-body")) $("wb-modal-body").innerHTML = "";
  }

  function openWbTool(toolId) {
    var tool = wbTool(toolId);
    if (!tool) return;
    if (toolId === "metric.run") {
      openWbModal(tool.label, wbMetricForm());
      wbSyncMetricFields();
      return;
    }
    if (toolId === "review.object") {
      openWbModal(tool.label, wbReviewForm(tool));
      return;
    }
    openWbModal(tool.label, wbToolForm(tool));
  }

  function wbSyncMetricFields() {
    var m = (state.analysis.wb && state.analysis.wb.metrics) || {};
    var sourceId = ($("wb-metric-source") && $("wb-metric-source").value) || "";
    var source = (m.sources || []).filter(function (s) { return s.id === sourceId; })[0] ||
      (m.sources || [])[0] || { fields: [] };
    var fields = source.fields || [];
    var group = $("wb-metric-group");
    if (group) {
      group.innerHTML = '<option value="">不分组</option>' + fields.map(function (f) {
        return '<option value="' + esc(f.id) + '">' + esc(f.label) + "</option>";
      }).join("");
    }
    var field = $("wb-metric-field");
    if (field) {
      field.innerHTML = '<option value="">（不需要）</option>' + fields.map(function (f) {
        return '<option value="' + esc(f.id) + '">' + esc(f.label) + " · " + f.type + "</option>";
      }).join("");
    }
    var filterField = $("wb-metric-filter-field");
    if (filterField) {
      filterField.innerHTML = '<option value="">不过滤</option>' + fields.map(function (f) {
        return '<option value="' + esc(f.id) + '">' + esc(f.label) + "</option>";
      }).join("");
    }
  }

  function wbMetricSpecFromForm(form) {
    var read = function (name) {
      var el = form.querySelector('[name="' + name + '"]');
      return el ? el.value : "";
    };
    var spec = {
      source: read("source"),
      metric: read("metric"),
      group_by: read("group_by"),
      field: read("field"),
      order: read("order"),
      limit: Number(read("limit") || 20),
      title: read("title")
    };
    var filterField = read("filter_field");
    if (filterField) {
      spec.filters = [{ field: filterField, op: read("filter_op") || "=", value: read("filter_value") }];
    }
    return spec;
  }

  function wbRunDirect(toolId, args) {
    if (!state.project) return;
    var pid = state.project;
    var tool = wbTool(toolId);
    toast((tool ? tool.label : toolId) + " 运行中…");
    api("projects/" + encodeURIComponent(pid) + "/workbench/tool", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tool: toolId, args: args || {} })
    }).then(function (data) {
      if (state.project !== pid) return;
      state.analysis.wbRun = data.run;
      renderWbTrace();
      closeWbModal();
      var step = (data.run.steps || [])[0] || {};
      var result = step.result || {};
      if (toolId === "deliver.export" && result.url) {
        state.analysis.wbExportUrl = result.url;
        renderWbDeliver();
        window.open(result.url, "_blank");
      }
      loadWorkbench(true);
      toast(result.error ? result.error : "完成", !!result.error);
    }).catch(function (err) { toast(err.message, true); });
  }

  function runWorkbench() {
    if (!state.project) return;
    var prompt = $("wb-prompt") ? $("wb-prompt").value.trim() : "";
    state.analysis.wbDraft = prompt;
    if (prompt.length < 4) {
      toast("先写一句要做什么", true);
      return;
    }
    var tools = state.analysis.wbTools || [];
    if (!tools.filter(function (tid) { return WB_GROUP_TOOLS[tid]; }).length) {
      toast("至少开一个能力组", true);
      return;
    }
    var pid = state.project;
    var model = $("wb-model") ? $("wb-model").value : "";
    var effort = $("wb-effort") ? $("wb-effort").value : "high";
    wbSetRunBtn(true);
    api("projects/" + encodeURIComponent(pid) + "/workbench/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: prompt, tools: tools, model: model, effort: effort })
    }).then(function (data) {
      if (state.project !== pid) return;
      state.analysis.wbRun = data.run;
      renderWbTrace();
      startWbPoll(data.run.id, pid);
      toast("已交给 agent，页面会自动刷新");
    }).catch(function (err) {
      toast(err.message, true);
      wbSetRunBtn(false);
    });
  }

  function wbOpenArtifact(kind, id) {
    if (!state.project) return;
    var pid = state.project;
    api("projects/" + encodeURIComponent(pid) + "/workbench/artifact", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: kind, id: id })
    }).then(function (data) {
      if (state.project !== pid) return;
      var artifact = data.artifact || {};
      var html = wbArtifactHtml(kind, artifact);
      if (kind === "metric" && id && String(id).indexOf("m-") === 0 && !artifact.promotedTo) {
        html += '<div class="wb-promote"><h4>晋级为正式指标</h4>' +
          '<p class="hint">正式指标会进注册表；报告/结论仍只引用已算出的数字。</p>' +
          '<div class="wb-row"><input id="wb-promote-name" placeholder="指标名（≥2 字）">' +
          '<input id="wb-promote-desc" placeholder="说明（可选）">' +
          '<button type="button" class="mini" data-wb-promote="' + esc(id) + '">晋级</button></div></div>';
      }
      openWbModal(kind === "analysis" ? "分析结果" : kind === "report" ? "报告" :
        kind === "decision" ? "立项结论" : kind === "deliverable" ? "交付物" : "指标", html);
      var md = document.querySelectorAll("#wb-modal-body [data-wb-md]");
      md.forEach(function (el) { renderMd(el, el.getAttribute("data-wb-md") || ""); });
    }).catch(function (err) { toast(err.message, true); });
  }

  function wbArtifactHtml(kind, a) {
    if (kind === "analysis") {
      var ins = a.insights || {};
      var html = "<p class=\"hint\">" + esc(a.recipe || "") + " · " + esc(a.status || "") + " · " +
        esc(shortStamp(a.at)) + "</p>" + wbFacts((a.result || {}).facts || []);
      html += ((a.result || {}).tables || []).map(wbTable).join("");
      if (ins.summary) html += '<h4>解读</h4><div class="wb-md" data-wb-md="' + esc(ins.summary) + '"></div>';
      if ((ins.findings || []).length) {
        html += '<h4>发现</h4>' + ins.findings.map(function (f) {
          return '<p><b>' + esc(f.title) + "</b><br>" + esc(f.body) + "</p>";
        }).join("");
      }
      if ((ins.gaps || []).length) html += '<h4>缺口</h4>' + wbFacts(ins.gaps);
      if ((ins.actions || []).length) html += '<h4>下一步</h4>' + wbFacts(ins.actions);
      return html;
    }
    if (kind === "report") {
      var repHtml = "<p class=\"hint\">" + esc(a.title || "") + " · " + esc(a.status || "") + " · " +
        esc(shortStamp(a.at)) + "</p>";
      if (a.review) repHtml += "<h4>审读</h4>" + wbFacts(a.review.facts) +
        (a.review.tables || []).map(wbTable).join("");
      var tpl = ((state.analysis.wb && state.analysis.wb.templates) || [])
        .filter(function (t) { return t.id === a.template; })[0];
      var titles = {};
      if (tpl && Array.isArray(tpl.chapters)) {
        tpl.chapters.forEach(function (ch) { titles[ch.id] = ch.title; });
      }
      var bodies = a.bodies || {};
      Object.keys(bodies).forEach(function (cid) {
        repHtml += '<h4>' + esc(titles[cid] || cid) + '</h4><div class="wb-md" data-wb-md="' + esc(bodies[cid]) + '"></div>';
      });
      if (!Object.keys(bodies).length) repHtml += '<p class="hint">报告还没有正文。</p>';
      return repHtml;
    }
    if (kind === "decision") {
      var d = '<p class="hint">' + esc(a.status || "") + " · " + esc(shortStamp(a.at)) + "</p>" +
        '<h4>' + esc(a.verdict || "") + "</h4><p>" + esc(a.reason || "") + "</p>";
      d += "<h4>先补什么</h4>" + ((a.focus || []).map(function (x) {
        return "<p><b>" + esc(x.area) + "</b> —— " + esc(x.why) + "</p>";
      }).join("") || '<p class="hint">没有。</p>');
      d += "<h4>平台优先级</h4>" + ((a.platforms || []).map(function (x) {
        return "<p><b>" + esc(x.platform) + "</b>：" + esc(x.action) + "（" + esc(x.why) + "）</p>";
      }).join("") || '<p class="hint">没有。</p>');
      if (a.budget) d += "<h4>预算口径</h4><p>" + esc(a.budget) + "</p>";
      if ((a.risks || []).length) d += "<h4>风险与前提</h4>" + wbFacts(a.risks);
      return d;
    }
    if (kind === "deliverable") {
      return '<div class="wb-md" data-wb-md="' + esc(a.body || "") + '"></div>';
    }
    if (kind === "metric") {
      return "<p class=\"hint\">" + esc(a.title || a.name || a.id) + " · " + esc(a.source || "") +
        (a.promotedTo ? " · 已晋级" : "") + "</p>" +
        wbTable({ columns: a.columns, rows: a.rows, note: (a.notes || []).join("；") });
    }
    return "<pre>" + esc(JSON.stringify(a, null, 2)) + "</pre>";
  }

  function wbPromote(id) {
    var name = ($("wb-promote-name") && $("wb-promote-name").value.trim()) || "";
    var desc = ($("wb-promote-desc") && $("wb-promote-desc").value.trim()) || "";
    if (name.length < 2) { toast("指标名至少 2 个字", true); return; }
    api("projects/" + encodeURIComponent(state.project) + "/metrics/promote", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, name: name, desc: desc })
    }).then(function () {
      toast("已晋级为正式指标");
      closeWbModal();
      loadWorkbench(true);
    }).catch(function (err) { toast(err.message, true); });
  }

  function onWbTabsClick(ev) {
    var btn = ev.target.closest("[data-wb-tab]");
    if (!btn) return;
    state.analysis.wbTab = btn.getAttribute("data-wb-tab") || "work";
    renderWbTabs();
    if (state.analysis.wbTab === "metrics") renderWbMetrics();
    var view = $("wb-view-" + state.analysis.wbTab);
    if (view) view.scrollTop = 0;
  }

  function onWbArtifactFilterClick(ev) {
    var btn = ev.target.closest("[data-wb-art-filter]");
    if (!btn) return;
    state.analysis.wbArtifactFilter = btn.getAttribute("data-wb-art-filter") || "all";
    renderWbArtifacts();
  }

  function onWbDirectClick(ev) {
    var btn = ev.target.closest("[data-wb-tool]");
    if (!btn) return;
    openWbTool(btn.getAttribute("data-wb-tool"));
  }

  function onWbMetricsChange(ev) {
    if (ev.target.id === "wb-metric-source" || ev.target.id === "wb-metric-kind") {
      wbSyncMetricFields();
    }
  }

  function runWbMetricInline(ev) {
    if (ev) ev.preventDefault();
    if (!state.project) return;
    var form = document.querySelector('#wb-metric-form form[data-wb-form="metric.run"]');
    if (!form) return;
    var spec = wbMetricSpecFromForm(form);
    var pid = state.project;
    api("projects/" + encodeURIComponent(pid) + "/metrics/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ spec: spec })
    }).then(function (data) {
      if (state.project !== pid) return;
      state.analysis.wbMetricResult = data.metric;
      renderWbMetrics();
      loadWorkbench(true);
      toast("指标已算出");
    }).catch(function (err) { toast(err.message, true); });
  }

  function onWbDeliverClick(ev) {
    var art = ev.target.closest("[data-wb-artifact-kind]");
    if (art) {
      wbOpenArtifact(art.getAttribute("data-wb-artifact-kind"), art.getAttribute("data-wb-artifact-id"));
    }
  }

  function loadWbRun(id) {
    if (!state.project || !id) return;
    var pid = state.project;
    api("projects/" + encodeURIComponent(pid) + "/workbench/runs/" + encodeURIComponent(id))
      .then(function (data) {
        if (state.project !== pid) return;
        state.analysis.wbRun = data.run;
        renderWbTrace();
        var trace = $("wb-trace");
        if (trace) trace.scrollIntoView({ block: "start", behavior: "smooth" });
      }).catch(function (err) { toast(err.message, true); });
  }

  function replayRunById(id) {
    if (!state.project || !id) return;
    var pid = state.project;
    api("projects/" + encodeURIComponent(pid) + "/workbench/runs/" + encodeURIComponent(id))
      .then(function (data) {
        if (state.project !== pid) return;
        replayRun(data.run);
      }).catch(function (err) { toast(err.message, true); });
  }

  function replayRun(run) {
    if (!run) return;
    if (run.kind === "tool") {
      var step = (run.steps || [])[0];
      if (!step) { toast("这条运行没有可重跑的参数", true); return; }
      closeWbModal();
      wbRunDirect(step.name, step.args || {});
      return;
    }
    if (!run.prompt) { toast("这条运行没有指令", true); return; }
    if (!window.confirm("重放会用同样的指令、工具和模型再跑一轮，可能产生模型费用。继续？")) return;
    if ($("wb-prompt")) $("wb-prompt").value = run.prompt;
    state.analysis.wbDraft = run.prompt;
    if (run.tools && run.tools.length) {
      state.analysis.wbTools = run.tools.filter(function (tid) { return WB_GROUP_TOOLS[tid] && wbTool(tid); });
      renderWbSlots();
    }
    var model = $("wb-model");
    if (model && run.model) {
      var has = Array.prototype.some.call(model.options, function (opt) { return opt.value === run.model; });
      if (has) model.value = run.model;
    }
    if (run.effort && $("wb-effort")) $("wb-effort").value = run.effort;
    closeWbModal();
    runWorkbench();
    var trace = $("wb-trace");
    if (trace) trace.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  function openWbHistory() {
    state.analysis.wbHistory = { runs: [], total: 0, offset: 0, q: "", status: "", kind: "" };
    var statusOptions = ["", "running", "done", "failed"].map(function (value) {
      return '<option value="' + value + '">' + (value === "running" ? "运行中" : value === "done" ? "完成" : value === "failed" ? "失败" : "全部状态") + "</option>";
    }).join("");
    var kindOptions = ["", "agent", "tool"].map(function (value) {
      return '<option value="' + value + '">' + (value === "agent" ? "Agent" : value === "tool" ? "直接工具" : "全部类型") + "</option>";
    }).join("");
    openWbModal("运行记录", '<div class="wb-history-tools">' +
      '<input id="wb-history-q" placeholder="搜指令 / 工具 / 结果">' +
      '<button type="button" class="mini" id="wb-history-search">搜</button>' +
      '<select id="wb-history-status">' + statusOptions + "</select>" +
      '<select id="wb-history-kind">' + kindOptions + "</select></div>" +
      '<div id="wb-history-list"></div>' +
      '<div style="text-align:center;margin-top:8px"><button type="button" class="mini" id="wb-history-more">加载更多</button></div>');
    wbLoadHistory(true);
  }

  function wbLoadHistory(reset) {
    var h = state.analysis.wbHistory;
    if (!state.project || !h) return;
    if (reset) { h.runs = []; h.offset = 0; }
    if ($("wb-history-q")) h.q = $("wb-history-q").value.trim();
    if ($("wb-history-status")) h.status = $("wb-history-status").value;
    if ($("wb-history-kind")) h.kind = $("wb-history-kind").value;
    var url = "projects/" + encodeURIComponent(state.project) + "/workbench/runs?limit=50&offset=" +
      h.offset + "&q=" + encodeURIComponent(h.q) + "&status=" + encodeURIComponent(h.status) +
      "&kind=" + encodeURIComponent(h.kind);
    api(url).then(function (data) {
      var rows = data.runs || [];
      h.runs = h.runs.concat(rows);
      h.total = data.total || 0;
      h.offset = h.runs.length;
      renderWbHistory();
    }).catch(function (err) { toast(err.message, true); });
  }

  function renderWbHistory() {
    var list = $("wb-history-list");
    if (!list) return;
    var h = state.analysis.wbHistory || { runs: [], total: 0 };
    if (!h.runs.length) {
      list.innerHTML = '<p class="wb-history-empty">没有符合条件的运行。</p>';
    } else {
      list.innerHTML = h.runs.map(function (row) {
        var firstTool = wbTool((row.tools || [])[0]);
        var title = row.prompt || (firstTool ? firstTool.label : (row.tools || [])[0]) || row.id;
        var kind = row.kind === "agent" ? "Agent" : "工具";
        var meta = shortStamp(row.at) + " · " + kind + " · " + row.status +
          " · " + (row.stepCount || 0) + " 步" +
          (row.artifactCount ? " · " + row.artifactCount + " 产物" : "") +
          (row.model ? " · " + row.model : "");
        return '<div class="wb-history-row"><div class="grow"><b>' + esc(title) + "</b><span>" +
          esc(meta) + "</span></div>" +
          '<button type="button" class="mini" data-wb-history-open="' + esc(row.id) + '">轨迹</button>' +
          '<button type="button" class="mini" data-wb-history-replay="' + esc(row.id) + '">重放</button></div>';
      }).join("");
    }
    var more = $("wb-history-more");
    if (more) more.hidden = h.runs.length >= h.total;
    var title = $("wb-modal-title");
    if (title) title.textContent = "运行记录（" + (h.total || 0) + "）";
  }

  function openWbHistoryRun(id) {
    if (!state.project) return;
    var pid = state.project;
    api("projects/" + encodeURIComponent(pid) + "/workbench/runs/" + encodeURIComponent(id))
      .then(function (data) {
        if (state.project !== pid) return;
        state.analysis.wbRun = data.run;
        renderWbTrace();
        closeWbModal();
        var trace = $("wb-trace");
        if (trace) trace.scrollIntoView({ block: "start", behavior: "smooth" });
      }).catch(function (err) { toast(err.message, true); });
  }

  function openWbSavePreset() {
    var prompt = $("wb-prompt") ? $("wb-prompt").value.trim() : "";
    if (prompt.length < 4) { toast("先写一句指令", true); return; }
    var tools = state.analysis.wbTools || [];
    var name = prompt.replace(/\s+/g, " ").slice(0, 14);
    openWbModal("存为预设", '<form class="wb-form" data-wb-form="preset.save">' +
      '<label><span>预设名</span><input name="name" type="text" value="' + esc(name) + '"></label>' +
      '<label><span>指令</span><textarea name="prompt" rows="4">' + esc(prompt) + "</textarea></label>" +
      '<p class="hint">会保存当前开启的 ' + tools.length + " 个工具；同名会覆盖。</p>" +
      '<div class="wb-form-actions"><button type="button" class="mini" data-wb-modal-cancel="1">取消</button>' +
      '<button type="submit" class="wb-run-btn">保存</button></div></form>');
  }

  function wbSavePreset(name, prompt) {
    api("projects/" + encodeURIComponent(state.project) + "/workbench/prompts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "save", name: name, prompt: prompt,
        tools: (state.analysis.wbTools || []).filter(function (tid) { return WB_GROUP_TOOLS[tid]; }) })
    }).then(function (data) {
      if (state.analysis.wb) state.analysis.wb.customPresets = data.prompts || [];
      renderWbPresets();
      closeWbModal();
      toast("预设已保存");
    }).catch(function (err) { toast(err.message, true); });
  }


  function onWbPresetsClick(ev) {
    var del = ev.target.closest("[data-wb-preset-del]");
    if (del) {
      ev.stopPropagation();
      var did = del.getAttribute("data-wb-preset-del");
      if (!window.confirm("删除这个自定义预设？")) return;
      api("projects/" + encodeURIComponent(state.project) + "/workbench/prompts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "delete", id: did })
      }).then(function (data) {
        if (state.analysis.wb) state.analysis.wb.customPresets = data.prompts || [];
        renderWbPresets();
        toast("预设已删除");
      }).catch(function (err) { toast(err.message, true); });
      return;
    }
    var custom = ev.target.closest("[data-wb-custom-preset]");
    if (custom) {
      var cid = custom.getAttribute("data-wb-custom-preset");
      var cp = ((state.analysis.wb && state.analysis.wb.customPresets) || [])
        .filter(function (row) { return row.id === cid; })[0];
      if (!cp) return;
      if ($("wb-prompt")) $("wb-prompt").value = cp.prompt || "";
      state.analysis.wbDraft = cp.prompt || "";
      if (cp.tools && cp.tools.length) {
        state.analysis.wbTools = cp.tools.filter(function (tid) { return WB_GROUP_TOOLS[tid] && wbTool(tid); });
        renderWbSlots();
      }
      if ($("wb-prompt")) $("wb-prompt").focus();
      return;
    }
    var btn = ev.target.closest("[data-wb-preset]");
    if (!btn) return;
    var id = btn.getAttribute("data-wb-preset");
    var preset = ((state.analysis.wb && state.analysis.wb.presets) || [])
      .filter(function (row) { return row.id === id; })[0];
    if (!preset) return;
    if ($("wb-prompt")) $("wb-prompt").value = preset.prompt;
    state.analysis.wbDraft = preset.prompt;
    if (WB_PRESET_TOOLS[id]) {
      state.analysis.wbTools = WB_PRESET_TOOLS[id].filter(function (tid) { return wbTool(tid); });
      renderWbSlots();
    }
    if ($("wb-prompt")) $("wb-prompt").focus();
  }

  function onWbSlotsClick(ev) {
    var groupBtn = ev.target.closest("[data-wb-group]");
    if (groupBtn) {
      var gid = groupBtn.getAttribute("data-wb-group");
      var group = WB_GROUPS.filter(function (row) { return row.id === gid; })[0];
      if (!group) return;
      var tools = group.tools.filter(function (tid) { return wbTool(tid); });
      var picked = (state.analysis.wbTools || []).filter(function (tid) { return WB_GROUP_TOOLS[tid]; });
      var allOn = tools.length && tools.every(function (tid) { return picked.indexOf(tid) >= 0; });
      if (allOn) {
        picked = picked.filter(function (tid) { return tools.indexOf(tid) < 0; });
      } else {
        tools.forEach(function (tid) { if (picked.indexOf(tid) < 0) picked.push(tid); });
      }
      state.analysis.wbTools = picked;
      renderWbSlots();
      return;
    }
    var btn = ev.target.closest("[data-wb-slot]");
    if (!btn) return;
    var id = btn.getAttribute("data-wb-slot");
    var picked = (state.analysis.wbTools || []).filter(function (tid) { return WB_GROUP_TOOLS[tid]; });
    var at = picked.indexOf(id);
    if (at >= 0) picked.splice(at, 1);
    else picked.push(id);
    state.analysis.wbTools = picked;
    renderWbSlots();
  }

  function onWbTraceClick(ev) {
    var fill = ev.target.closest("[data-wb-fill]");
    if (fill) {
      var fid = fill.getAttribute("data-wb-fill");
      var fruns = (state.analysis.wb && state.analysis.wb.runs) || [];
      var frun = (state.analysis.wbRun && state.analysis.wbRun.id === fid ? state.analysis.wbRun : null) ||
        fruns.filter(function (row) { return row.id === fid; })[0];
      if (frun && frun.prompt) {
        if ($("wb-prompt")) $("wb-prompt").value = frun.prompt;
        state.analysis.wbDraft = frun.prompt;
        if (frun.tools && frun.tools.length) {
          state.analysis.wbTools = frun.tools.slice();
          renderWbSlots();
        }
        if ($("wb-prompt")) $("wb-prompt").focus();
        toast("已填回指令和能力组");
      }
      return;
    }
    var replay = ev.target.closest("[data-wb-replay]");
    if (replay) {
      replayRunById(replay.getAttribute("data-wb-replay"));
      return;
    }
    var art = ev.target.closest("[data-wb-artifact-kind]");
    if (art) {
      wbOpenArtifact(art.getAttribute("data-wb-artifact-kind"), art.getAttribute("data-wb-artifact-id"));
      return;
    }
    var runBtn = ev.target.closest("[data-wb-run]");
    if (runBtn) loadWbRun(runBtn.getAttribute("data-wb-run"));
  }

  function onWbSideClick(ev) {
    var tool = ev.target.closest("[data-wb-tool]");
    if (tool) {
      openWbTool(tool.getAttribute("data-wb-tool"));
      return;
    }
    var art = ev.target.closest("[data-wb-artifact-kind]");
    if (art) {
      wbOpenArtifact(art.getAttribute("data-wb-artifact-kind"), art.getAttribute("data-wb-artifact-id"));
    }
  }

  function onWbModalSubmit(ev) {
    var form = ev.target.closest("[data-wb-form]");
    if (!form) return;
    ev.preventDefault();
    var toolId = form.getAttribute("data-wb-form");
    if (toolId === "preset.save") {
      var pname = form.querySelector('[name="name"]') ? form.querySelector('[name="name"]').value.trim() : "";
      var ptext = form.querySelector('[name="prompt"]') ? form.querySelector('[name="prompt"]').value : "";
      wbSavePreset(pname, ptext);
      return;
    }
    var args;
    if (toolId === "metric.run") {
      args = { spec: wbMetricSpecFromForm(form) };
    } else {
      args = {};
      form.querySelectorAll("[name]").forEach(function (el) {
        var name = el.getAttribute("name");
        var value = el.value;
        var field = (wbTool(toolId) || {}).fields || [];
        var meta = field.filter(function (f) { return f.id === name; })[0];
        if (meta && meta.type === "json") {
          try { value = value.trim() ? JSON.parse(value) : []; }
          catch (err) { toast(name + " 不是合法 JSON", true); throw err; }
        } else if (name === "limit") {
          value = Number(value || 20);
        }
        args[name] = value;
      });
    }
    wbRunDirect(toolId, args);
  }

  function wbReviewTargetsFor(kind) {
    var targets = (state.analysis.wb && state.analysis.wb.reviewTargets) || {};
    if (kind === "source") return targets.sources || [];
    if (kind === "media") return targets.media || [];
    return targets.reports || [];
  }

  function onWbModalChange(ev) {
    if (ev.target.id === "wb-metric-source") {
      wbSyncMetricFields();
    }
    if (ev.target.id === "wb-history-status" || ev.target.id === "wb-history-kind") {
      wbLoadHistory(true);
    }
    if (ev.target.id === "wb-review-kind") {
      var sel = $("wb-review-target");
      if (sel) {
        var rows = wbReviewTargetsFor(ev.target.value);
        sel.innerHTML = rows.map(function (row) {
          return '<option value="' + esc(row.id) + '">' + esc(row.label || row.id) + "</option>";
        }).join("");
      }
    }
  }

  function onWbModalClick(ev) {
    if (ev.target.id === "wb-modal" || ev.target.closest("[data-wb-modal-cancel]")) {
      closeWbModal();
      return;
    }
    if (ev.target.id === "wb-history-search") {
      wbLoadHistory(true);
      return;
    }
    if (ev.target.id === "wb-history-more") {
      wbLoadHistory(false);
      return;
    }
    var histOpen = ev.target.closest("[data-wb-history-open]");
    if (histOpen) {
      openWbHistoryRun(histOpen.getAttribute("data-wb-history-open"));
      return;
    }
    var histReplay = ev.target.closest("[data-wb-history-replay]");
    if (histReplay) {
      replayRunById(histReplay.getAttribute("data-wb-history-replay"));
      return;
    }
    var promote = ev.target.closest("[data-wb-promote]");
    if (promote) {
      wbPromote(promote.getAttribute("data-wb-promote"));
      return;
    }
    var art = ev.target.closest("[data-wb-artifact-kind]");
    if (art) {
      wbOpenArtifact(art.getAttribute("data-wb-artifact-kind"), art.getAttribute("data-wb-artifact-id"));
    }
  }

  function onWbModalKeydown(ev) {
    if (ev.key === "Enter" && ev.target && ev.target.id === "wb-history-q") {
      ev.preventDefault();
      wbLoadHistory(true);
    }
  }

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
      html += '<div class="an-summary md" data-md="' + esc(ins.summary) + '"></div>';
      (ins.findings || []).forEach(function (finding) {
        html += '<div class="an-finding"><h4>' + esc(finding.title) + '</h4><div class="md" data-md="' +
          esc(finding.body) + '"></div>';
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
        '<p>先去「采集」页加提问、跑一次采集，再回来分析。</p>' +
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
        '<button type="button" data-an-run="' + esc(recipe.id) + '" data-interpret="1" ' +
        'title="先由服务端算表与事实，再调一次模型写总结与建议；约 30–60 秒，消耗 token">指标 + 解读</button>' +
        '<button type="button" class="mini" data-an-run="' + esc(recipe.id) + '" data-interpret="0" ' +
        'title="只算表与事实，不调模型，几秒出；适合反复调数据时用">仅指标</button>' +
        "</div></section>";
    });
    html += "</div>";
    html += '<p class="hint">「指标」由服务端计算、可复算；「解读」额外调一次模型，只允许引用事实清单，不改数字。</p>';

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
    html += renderOutputsBlock();
    html += renderReportBlock();
    html += renderDecisionBlock();
    html += renderObjectReviewBlock();
    box.innerHTML = html;
    hydrateMd(box);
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
      html += '<div class="an-summary"><b>' + esc(latest.verdict) + '</b><div class="md" data-md="' +
        esc(latest.reason) + '"></div></div>';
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
      if (latest.budget) html += '<div class="an-notes">预算口径：<div class="md" data-md="' +
        esc(latest.budget) + '"></div></div>';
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

  function openOutput(index) {
    var gens = (state.docs.files || []).filter(function (f) { return f.generated; });
    var file = gens[index];
    var view = $("out-view");
    if (!file || !view) return;
    view.hidden = false;
    view.innerHTML = "";
    var tip = document.createElement("p");
    tip.className = "hint";
    tip.textContent = outputTitle(file) + " · " + outputSource(file.slot) + " · " + (file.chars || 0) + " 字";
    view.appendChild(tip);
    var body = document.createElement("div");
    body.className = "out-body";
    renderMd(body, file.body || "");
    view.appendChild(body);
    view.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  function renderOutputsBlock() {
    var gens = (state.docs.files || []).filter(function (f) { return f.generated; });
    var html = '<section class="an-reports"><h3>交付物（md → PDF）</h3>' +
      '<p class="hint">信源偏好来自 dump、分析洞察来自分析、立项结论来自决策；先落 md，点「PDF」在打印页另存为 PDF。</p>';
    if (!gens.length) {
      html += '<p class="proj-empty">还没有产出。跑一次分析或决策会自动生成。</p>';
    } else {
      html += '<div class="out-list">' + gens.map(function (file, i) {
        var fname = String(file.model || "");
        if (fname.slice(-3) !== ".md") fname += ".md";
        var href = "/geo/api/projects/" + encodeURIComponent(state.project) +
          "/outputs/html?slot=" + encodeURIComponent(file.slot) + "&name=" + encodeURIComponent(fname);
        return '<span class="out-item">' +
          '<button type="button" class="out-open" data-out="' + i + '">' +
          "<b>" + esc(outputTitle(file)) + "</b><span>" + esc(outputSource(file.slot)) + " · " +
          (file.chars || 0) + " 字</span></button>" +
          '<a class="out-pdf" href="' + href + '" target="_blank" rel="noopener">PDF</a></span>';
      }).join("") + "</div>";
    }
    html += '<div id="out-view" class="out-view" hidden></div></section>';
    return html;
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
    var out = target.closest("[data-out]");
    if (out) {
      openOutput(Number(out.getAttribute("data-out")));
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
      showPanel("collect");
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
    row.stageId=chat.stageId||"";
    row.parent = chat.parent || "";
    return row;
  }

  function applyChat(chat, keepScroll) {
    if((chat.stageId||'')!==Study.stageId())return;
    state.chatId = chat.id;
    state.chatParent = chat.parent || "";
    state.messages = chat.messages || [];
    noteChat(chat);
    renderHistory(keepScroll ? $("thread").scrollTop : null);
    renderChatList();
    var tbTitle = $("chat-toolbar-title");
    if (tbTitle) tbTitle.textContent = chat.title || "对话";
  }

  function appendUser(text) {
    var empty = $("thread").querySelector(":scope > .proj-empty, :scope > .empty-state, :scope > .g-start");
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
      var start=document.createElement('div');
      start.className='g-start';
      start.innerHTML=Study.home();
      box.appendChild(start);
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
    if (window.Study) Study.openProject("");
    state.project = "";
    $("lobby").hidden = false;
    $("desk").hidden = true;
    document.title = "GEO 项目";
    ["nav-collect", "nav-sources", "nav-media"].forEach(function (id) {
      var el = $(id);
      if (el) { el.textContent = ""; el.removeAttribute("data-count"); }
    });
    return api("projects").then(function (data) {
      var box = $("proj-list");
      box.innerHTML = "";
      var projects = data.projects || [];
      var feature=$("g-feature");
      feature.innerHTML="";
      projects.filter(p=>p.research).forEach(p=>{
        const a=document.createElement("a");
        a.href="#/"+encodeURIComponent(p.id);
        a.innerHTML="<small>继续研究　/　"+esc(p.name)+"</small><b>"+esc(p.research.brand)+"　→</b><span>"+esc(p.research.goal)+"</span><small>"+p.research.answers+" 条回答（含追问）　·　"+p.research.reports+" 个报告版本</small>";
        feature.append(a);
      });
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
      if(hashId()!==id)return;
      state.project = data.project.id;
      var studyLoaded=Study.openProject(state.project);
      $("thread").innerHTML="";$("input").value="";$("chat-toolbar-title").textContent="研究助手";
      $("lobby").hidden = true;
      $("desk").hidden = false;
      var name = data.project.name || data.project.id;
      $("proj-title").textContent = name;
      var avatar = $("rail-avatar");
      if (avatar) avatar.textContent = String(name).trim().slice(0, 1) || "G";
      var sub = $("rail-sub");
      if (sub) sub.textContent = "建立于 " + (shortStamp(data.project.created) || "—");
      document.title = name + " · GEO";
      state.analysis.run = null;
      state.chatId = "";
      state.chatParent = "";
      state.messages = [];
      state.chats = [];
      state.docs = { files: [], scores: [], agent: "", profiles: [], models: [], slot: "信息收集", model: "", loaded: false };
            state.research = { loaded: false, data: null, timer: 0, picked: {}, pickedInit: false, open: "",
        detail: {}, mode: "cite", tab: "ask", lookTab: "ask", draft: "", origin: "user", channel: "", perModel: 20 };
      state.analysis = { board: null, loading: false, data: null, run: null, openId: "",
        timer: 0, reports: null, decision: null, rpTimer: 0, objKind: "report", objResult: null,
        wb: null, wbRun: null, wbDraft: "", wbTools: null, wbPoll: 0, wbModal: null, wbHistory: null,
        wbTab: "work", wbArtifactFilter: "all", wbMetricResult: null, wbSlotsDetail: false, wbExportUrl: "" };
      if (state.analysis.wbPoll) {
        clearTimeout(state.analysis.wbPoll);
        state.analysis.wbPoll = 0;
      }
      if ($("wb-metric-form")) {
        $("wb-metric-form").removeAttribute("data-ready");
        $("wb-metric-form").innerHTML = "";
      }
      state.media.items = [];
      state.media.loaded = false;
      state.media.sig = "";
      state.media.gloaded = false;
      state.media.gsig = "";
      if (state.media.timer) {
        clearTimeout(state.media.timer);
        state.media.timer = 0;
      }
      showPanel("chat");
      loadGold();
      loadDocs();
      loadMedia(true);
      loadResearch(true);
      loadWorkbench();
      return Promise.all([studyLoaded,loadChats()]).then(function () {
        if(state.project!==id)return;
        if(!Study.stageId()&&stageChats().length)return openChat(stageChats()[0].id);
        renderHistory();
        renderChatList();
      });
    });
  }

  function stageChats(){return state.chats.filter(x=>(x.stageId||'')===Study.stageId());}
  function goHome(){
    if(state.busy)return;
    state.chatId=state.chatParent="";state.messages=[];
    $("chat-toolbar-title").textContent="研究助手";
    renderChatList();renderHistory();
  }
  document.addEventListener("geo-context",function(){
    if(!state.busy){$("input").value="";goHome();}
  });
  $("g-home").addEventListener("click",goHome);
  function renderChatList() {
    var box = $("chat-list");
    box.innerHTML = "";
    var rows = stageChats();
    const legacy=Study.stageId()?state.chats.filter(x=>!x.stageId):[];
    if(legacy.length){
      const archive=document.createElement("details");
      archive.className="g-older";
      const title=document.createElement("summary");
      title.textContent="未绑定委托的旧会话 · "+legacy.length;
      archive.append(title);
      legacy.forEach(x=>{
        const view=document.createElement("button");view.textContent=x.title;
        view.onclick=async()=>{
          const pid=state.project,sid=Study.stageId();
          try{
            const data=await api("projects/"+encodeURIComponent(pid)+"/chats/"+encodeURIComponent(x.id));
            if(data.chat.stageId||pid!==state.project||sid!==Study.stageId())return;
            const d=document.createElement("dialog");
            d.className="study g-archive";
            d.innerHTML='<header><strong>旧会话 · 仅读</strong><button>关闭</button></header><div class="team-scroll"></div>';
            d.querySelector("button").onclick=()=>d.close();
            d.onclose=()=>d.remove();
            d.querySelector("div").textContent=data.chat.messages.map(v=>(v.role==="user"?"顾问":v.model||"研究助手")+"\n"+v.content).join("\n\n");
            document.body.appendChild(d);d.showModal();
          }catch(e){toast(e.message,true);}
        };
        archive.append(view);
      });
      box.append(archive);
    }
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
        setChatDrawer(false);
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
    var chatProject=state.project;
    return api("projects/" + encodeURIComponent(chatProject) + "/chats").then(function (data) {
      if(state.project!==chatProject)return;
      state.chats = data.chats || [];
      renderChatList();
    });
  }

  function chatSideOpen() {
    var body = document.querySelector("#desk .chat-body");
    if (!body) return false;
    if (window.innerWidth <= 820) return body.classList.contains("drawer-open");
    return !body.classList.contains("rail-hidden");
  }

  function syncChatToggle() {
    var btn = $("btn-chat-menu");
    if (btn) btn.setAttribute("aria-expanded", chatSideOpen() ? "true" : "false");
  }

  function setChatDrawer(open) {
    var body = document.querySelector("#desk .chat-body");
    if (!body) return;
    body.classList.toggle("drawer-open", !!open);
    syncChatToggle();
  }

  function toggleChatSide() {
    var body = document.querySelector("#desk .chat-body");
    if (!body) return;
    if (window.innerWidth <= 820) {
      setChatDrawer(!body.classList.contains("drawer-open"));
      return;
    }
    body.classList.toggle("rail-hidden");
    syncChatToggle();
  }

  function openChat(id) {
    if (!state.project || !id || state.busy) return Promise.resolve();
    setChatDrawer(false);
    var pid = state.project;
    return api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(id)).then(function (data) {
      if (state.project !== pid || (data.chat.stageId||"")!==Study.stageId()) return;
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
    setChatDrawer(false);
    api("projects/" + encodeURIComponent(state.project) + "/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({stageId:Study.stageId()})
    }).then(function (data) {
      if((data.chat.stageId||"")===Study.stageId())applyChat(data.chat);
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
      if (stageChats().length) {
        renderChatList();
        return openChat(stageChats()[0].id);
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

  var WRITE_SKILLS = [];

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

  function installClearButtons() {
    var panels = document.querySelectorAll(".col[data-panel]");
    Array.prototype.forEach.call(panels, function (col) {
      if (col.querySelector(".clear-project")) return;
      var bar = col.querySelector(".section-toolbar");
      if (!bar) {
        bar = document.createElement("div");
        bar.className = "section-toolbar clear-toolbar";
        col.insertBefore(bar, col.firstChild);
      }
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mini clear-project";
      btn.textContent = "清空数据";
      btn.title = "清空这个项目的全部运行数据（保留 AGENT.md）";
      btn.addEventListener("click", clearProject);
      bar.appendChild(btn);
    });
  }

  function clearProject() {
    if (!state.project) return;
    var ok = window.confirm(
      "清空「" + state.project + "」的所有项目数据？\n\n" +
      "会删除：对话、资料、采集、媒体、分析、报告、决策、运行记录。\n" +
      "保留：项目本身和 AGENT.md。\n\n不可恢复。"
    );
    if (!ok) return;
    api("projects/" + encodeURIComponent(state.project) + "/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function (data) {
      toast("已清空 " + ((data.removed || []).length) + " 项");
      return enterProject(state.project);
    }).then(function () {
      showPanel("collect");
      loadResearch(true);
    }).catch(function (err) {
      toast(err.message, true);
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
      if (state.media.loaded) renderMediaList();
    }).catch(function () {
      state.media.models = [];
    });
    route();
  }

  var dumpTabs = $("dump-tabs");
  if (dumpTabs) dumpTabs.addEventListener("click", onDumpTabClick);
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

  if ($("wb-run")) $("wb-run").addEventListener("click", runWorkbench);
  if ($("wb-history")) $("wb-history").addEventListener("click", openWbHistory);
  if ($("wb-save-preset")) $("wb-save-preset").addEventListener("click", openWbSavePreset);
  if ($("wb-refresh")) {
    $("wb-refresh").addEventListener("click", function () {
      loadWorkbench(true);
      toast("已刷新");
    });
  }
  if ($("wb-presets")) $("wb-presets").addEventListener("click", onWbPresetsClick);
  if ($("wb-slots")) $("wb-slots").addEventListener("click", onWbSlotsClick);
  if ($("wb-slots-all")) {
    $("wb-slots-all").addEventListener("click", function () {
      state.analysis.wbTools = WB_GROUPS.reduce(function (out, group) {
        group.tools.forEach(function (tid) { if (wbTool(tid) && out.indexOf(tid) < 0) out.push(tid); });
        return out;
      }, []);
      renderWbSlots();
    });
  }
  if ($("wb-slots-none")) {
    $("wb-slots-none").addEventListener("click", function () {
      state.analysis.wbTools = [];
      renderWbSlots();
    });
  }
  if ($("wb-slots-detail-btn")) {
    $("wb-slots-detail-btn").addEventListener("click", function () {
      state.analysis.wbSlotsDetail = !state.analysis.wbSlotsDetail;
      renderWbSlots();
    });
  }
  if ($("wb-tabs")) $("wb-tabs").addEventListener("click", onWbTabsClick);
  if ($("wb-artifact-filters")) $("wb-artifact-filters").addEventListener("click", onWbArtifactFilterClick);
  if ($("wb-direct")) $("wb-direct").addEventListener("click", onWbDirectClick);
  if ($("wb-artifacts")) $("wb-artifacts").addEventListener("click", onWbSideClick);
  if ($("wb-artifacts-refresh")) {
    $("wb-artifacts-refresh").addEventListener("click", function () {
      loadWorkbench(true);
      toast("已刷新");
    });
  }
  if ($("wb-metric-form")) {
    $("wb-metric-form").addEventListener("submit", runWbMetricInline);
    $("wb-metric-form").addEventListener("change", onWbMetricsChange);
  }
  if ($("wb-metric-registry")) $("wb-metric-registry").addEventListener("click", onWbSideClick);
  if ($("wb-metric-adhoc")) $("wb-metric-adhoc").addEventListener("click", onWbSideClick);
  if ($("wb-deliver-refresh")) {
    $("wb-deliver-refresh").addEventListener("click", function () {
      wbRunDirect("deliver.materialize", {});
    });
  }
  if ($("wb-deliver-pack")) {
    $("wb-deliver-pack").addEventListener("click", function () {
      wbRunDirect("deliver.export", {});
    });
  }
  if ($("wb-deliverables")) $("wb-deliverables").addEventListener("click", onWbDeliverClick);
  if ($("wb-prompt")) {
    $("wb-prompt").addEventListener("input", function () {
      state.analysis.wbDraft = this.value;
    });
  }
  if ($("wb-trace")) $("wb-trace").addEventListener("click", onWbTraceClick);
  if ($("wb-modal-close")) $("wb-modal-close").addEventListener("click", closeWbModal);
  if ($("wb-modal")) $("wb-modal").addEventListener("click", onWbModalClick);
  if ($("wb-modal-body")) {
    $("wb-modal-body").addEventListener("submit", onWbModalSubmit);
    $("wb-modal-body").addEventListener("change", onWbModalChange);
    $("wb-modal-body").addEventListener("keydown", onWbModalKeydown);
  }
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") closeWbModal();
  });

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

  if ($("btn-chat-menu")) {
    $("btn-chat-menu").addEventListener("click", toggleChatSide);
  }
  if ($("chat-scrim")) {
    $("chat-scrim").addEventListener("click", function () { setChatDrawer(false); });
  }
  if ($("btn-chat-new")) {
    $("btn-chat-new").addEventListener("click", startChat);
  }
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") setChatDrawer(false);
  });
  window.addEventListener("resize", function () {
    if (window.innerWidth > 820) setChatDrawer(false);
    syncChatToggle();
  });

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

  window.addEventListener("hashchange", function () {
    if (state.busy && hashId() !== state.project) {
      location.hash = "#/" + encodeURIComponent(state.project);
      return;
    }
    route();
  });

  var PANEL_META = {
    chat: { kicker: "工作台", head: "对话" },
    collect: { kicker: "采集", head: "提问、采集与分析" },
    sources: { kicker: "资料", head: "用户资料" },
    media: { kicker: "媒体", head: "生成与成品" },
    analysis: { kicker: "立项", head: "分析与交付" },
    settings: { kicker: "项目设定", head: "AGENT.md、规则与标杆" }
  };

  function showPanel(name) {
    if (!PANEL_META[name]) name = "chat";
    state.panel = name;
    setChatDrawer(false);
    closeWbModal();
    document.querySelectorAll("#desk .col").forEach(function (col) {
      var on = col.getAttribute("data-panel") === name;
      col.classList.toggle("on", on);
      col.hidden = !on;
    });
    document.querySelectorAll("#desk .rail-nav button[data-panel]").forEach(function (btn) {
      btn.classList.toggle("on", btn.getAttribute("data-panel") === name);
    });
    if (name === "collect") {
      if ($("dump")) $("dump").hidden = false;
      loadResearch();
      loadDocs();
    }
    if (name === "sources") loadSources();
    if (name === "media") loadMedia();
    if (name === "analysis") openAnalysis();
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
      body.className = "src-preview md";
      renderMd(body, row.preview);
      det.appendChild(body);
      det.addEventListener("toggle", function () {
        if (!det.open || det.getAttribute("data-full") === "1") return;
        if ((row.chars || 0) <= (row.preview || "").length + 40) return;
        det.setAttribute("data-full", "1");
        api("projects/" + encodeURIComponent(state.project) + "/sources/text?name=" +
            encodeURIComponent(row.name)).then(function (data) {
          renderMd(body, data.text || row.preview || "");
        }).catch(function () {
          det.removeAttribute("data-full");
        });
      });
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
      updateRail();
    }).catch(function (err) {
      if (!quiet) toast(err.message, true);
    });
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
        text: "点下面的「新建图片」或「新建视频」开始，成品会存进本项目的「媒体」文件夹。"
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

  document.querySelectorAll("#desk .rail-nav button[data-panel]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      showPanel(btn.getAttribute("data-panel"));
    });
  });

  function openReport() {
    if (!state.project) { toast("先进入一个项目", true); return; }
    runReport("user-search");
  }

  function packProject() {
    if (!state.project) { toast("先进入一个项目", true); return; }
    location.href = "/geo/api/projects/" + encodeURIComponent(state.project) + "/export";
    toast("正在打包：采集产出、AGENT.md、标杆配方、立项分析与报告");
  }

  if ($("btn-report")) $("btn-report").addEventListener("click", openReport);
  if ($("btn-pack")) $("btn-pack").addEventListener("click", packProject);
  if ($("btn-analysis-refresh")) {
    $("btn-analysis-refresh").addEventListener("click", function () {
      state.analysis.board = null;
      state.docs.loaded = false;
      state.media.loaded = false;
      openAnalysis();
      loadDocs();
      toast("已重新读取");
    });
  }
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
            state.chats.unshift({ stageId:Study.stageId(), id: data.id, title: data.title, updated: "", created: "" });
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
        if (state.panel === "analysis") openAnalysis();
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
      stageId: window.Study ? Study.stageId() : "",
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

  installClearButtons();
  boot();
})();
