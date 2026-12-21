(function () {
  "use strict";
  var state = {
    project: "",
    busy:false,
    models: [],
    catalog: [],
    chatId: "",
    chatParent: "",
    chats: [],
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
    return GeoAccess.request("/geo/api/" + path, opt).then(function (res) {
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

  function creationCard(box,item) {
    const b=document.createElement('button');
    b.type='button';b.className='cs-link';b.dataset.studyOpen='creation:'+item.id;
    const name={image:'图片',video:'视频',script:'分镜',copy:'图文'}[item.kind];
    b.textContent=name+'草稿 · '+item.title+(['image','video'].includes(item.kind)?' · 预估 ¥'+Number(item.cost).toFixed(2):'')+'  →';
    box.pane.append(b);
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
    renderMd(box.body,box.raw);
    Study.references(box.body,box.raw);
  }
  function shortModel(name) {
    const row=state.catalog.find(r=>r.id===name);
    if(!row)return String(name||"").split("/").pop();
    return row.provider==="deepseek"?"DeepSeek":(row.provider==="qwen"?"千问":"豆包")+(row.tier==="light"?"轻量":"旗舰");
  }

  function showChapters(box,ids){
    if(!box.pane||!ids?.length)return;
    if(!box.manual){
      box.manual=document.createElement("div");
      box.manual.className="guide-refs";
      box.pane.append(box.manual);
    }
    box.manual.replaceChildren("参考手册");
    for(const n of ids){
      if(!window.Handbook[n])continue;
      const b=document.createElement("button");
      b.type="button";b.textContent=window.Handbook[n].title;
      b.onclick=()=>Guide.read(n);
      box.manual.appendChild(b);
    }
  }

  function reviewLog(box,entry) {
    if(!box.pane||!entry?.model)return;
    if(!box.notes){
      box.notes=new Map();
      box.record=document.createElement("details");
      box.record.className="consult-log";
      box.pane.insertBefore(box.record,box.body);
    }
    box.notes.set(entry.model,entry);
    const el=box.record,summary=document.createElement("summary");
    const items=Array.from(box.notes.values());
    const ongoing=items.find(x=>x.status==="running");
    const bad=items.filter(x=>x.status==="failed").length;
    summary.textContent=ongoing?"正在请"+shortModel(ongoing.model)+"协作…":
      "协作记录　"+items.map(x=>shortModel(x.model)).join("、")+(bad?"　"+bad+" 次未完成":"");
    el.replaceChildren(summary);
    for(const item of items){
      const line=document.createElement("p"),label=document.createElement("b");
      label.textContent=shortModel(item.model)+"　"+item.role+(item.tokens?"　"+item.tokens+" tokens":"");
      label.title=item.model;
      line.append(label,document.createTextNode(item.opinion||(item.status==="failed"?"协作未完成，未采用该模型意见。":"核对中…")));
      el.append(line);
    }
    const note=document.createElement("small");
    note.textContent="仅供本轮研判，未计入正式回答样本。";
    el.append(note);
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
        stageId:chat.stageId||"", id: chat.id, title: chat.title || "新对话", created: chat.created || "",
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
    if(!keepScroll&&state.chatId!==chat.id)Study.leave();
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
      Study.mission.draw();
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
        showChapters(pane,row.chapters);
        (row.creations||[]).forEach(x=>creationCard(pane,x));
        (row.consultations||[]).forEach(x=>reviewLog(pane,x));
        paintReply(pane, row.content || "");
      });
    }
    Study.mission.draw();
    if (keep) {
      // 等 Markdown 画完再回到原来的位置，不然会被短页面夹到顶部。
      requestAnimationFrame(function () { box.scrollTop = restoreTop; });
    } else {
      follow = true;
      // Markdown 是在下一帧里画的，滚到底也要等那一帧。
      requestAnimationFrame(function () { box.scrollTop = box.scrollHeight; });
    }
  }


  function showLobby(){
    beginChatAction();
    Study.openProject('');
    state.project='';
    $("lobby").hidden=false;$("desk").hidden=true;
    $("create-form").hidden=true;
    $("proj-list").replaceChildren();
    document.title="GEO 研究工作台";
    return api("projects").then(data=>GeoAccess.projects(data)).catch(e=>toast(e.message,true));
  }
  function enterProject(id){
    return api("projects/"+encodeURIComponent(id)).then(async data=>{
      if(hashId()!==id)return;
      beginChatAction();
      state.project=id;state.chatId=state.chatParent="";state.messages=[];state.chats=[];
      $("lobby").hidden=true;$("desk").hidden=false;
      $('thread').innerHTML='';$('input').value='';$('chat-list').replaceChildren();
      $('chat-toolbar-title').textContent='';
      $('src-text').value=$('src-name').value='';
      $('sources').replaceChildren();state.sources=[];renderQueue();
      const name=data.project.name||id;
      $("proj-title").textContent=name;
      $("proj-title").title=name;
      document.title=name+" · GEO 研究工作台";
      const opening=Study.openProject(id);
      GeoOverview.start(id);
      GeoHome.overview();
      await Promise.all([opening,loadChats(),loadSources()]);
      if(state.project!==id)return;
      renderHistory();renderChatList();
      if(Study.stageId())$('thread').scrollTop=0;
    });
  }
  function setChatDrawer(on){GeoHome.drawer(on);}
  function stageChats(){return state.chats.filter(x=>(x.stageId||'')===Study.stageId());}
  function goHome(){
    Study.leave();
    if(state.busy)return;
    beginChatAction();
    state.chatId=state.chatParent="";state.messages=[];
    $("chat-toolbar-title").textContent="";
    renderChatList();renderHistory();
  }
  document.addEventListener("geo-context",function(){
    if(!state.busy){beginChatAction();$("chat-toolbar-title").textContent="";$("input").value="";state.chatId=state.chatParent="";state.messages=[];renderHistory();renderChatList();}
  });
  $("g-home").addEventListener("click",goHome);
  function renderChatList() {
    var box = $("chat-list");
    box.innerHTML = "";
    var rows = stageChats();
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
        Study.leave();
        if (row.id !== state.chatId) openChat(row.id);
        else if(state.opening)beginChatAction();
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

  function openChat(id) {
    if (!state.project || !id || state.busy) return Promise.resolve();
    setChatDrawer(false);
    const epoch=beginChatAction();
    state.opening=id;
    var pid = state.project;
    return api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(id)).then(function (data) {
      if (epoch!==chatEpoch || state.project!==pid || data.chat.id!==id || (data.chat.stageId||"")!==Study.stageId()) return;
      applyChat(data.chat);
    }).catch(function (err) { if(epoch===chatEpoch)toast(err.message, true); })
      .finally(()=>{if(epoch===chatEpoch)state.opening='';});
  }

  function syncChat() {
    if (!state.project || !state.chatId) return Promise.resolve();
    const epoch=chatEpoch;
    var pid = state.project;
    var cid = state.chatId;
    return api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(cid)).then(function (data) {
      if (epoch!==chatEpoch || state.project !== pid || state.chatId !== cid) return;
      // 用户正往上翻着看时，别在收尾这一步把人拽回底部。
      applyChat(data.chat, !follow);
    }).catch(function () {});
  }

  function startChat() {
    Study.leave();
    if (!state.project || state.busy) return;
    const epoch=beginChatAction();
    if (state.chatId && !(state.messages || []).length) return;
    state.opening='new';
    setChatDrawer(false);
    api("projects/" + encodeURIComponent(state.project) + "/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({stageId:Study.stageId()})
    }).then(function (data) {
      if(epoch!==chatEpoch)return;
      applyChat(data.chat);
      $("input").focus();
    }).catch(function (err) { if(epoch===chatEpoch)toast(err.message, true); })
      .finally(()=>{if(epoch===chatEpoch)state.opening='';});
  }

  function branchAt(at) {
    if (!ensureIdle() || !state.chatId) return;
    var source = (state.messages || [])[at];
    var prefill = source && source.role === "user" ? (source.content || "") : "";
    var pid = state.project;
    var cid = state.chatId;
    const epoch=beginChatAction();
    api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(cid) + "/branch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ at: at })
    }).then(function (data) {
      if (epoch!==chatEpoch || state.project !== pid || (data.chat.stageId||"")!==Study.stageId()) return;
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
    var note = "回退到这里会删掉从这条提问起的 " + drop + " 条消息，并把这条提问放回输入框。\n\n研究记录和资料不受影响。要保留当前会话，可以使用「分支」。";
    if (!confirm(note)) return;
    var pid = state.project;
    var cid = state.chatId;
    const epoch=beginChatAction();
    api("projects/" + encodeURIComponent(pid) + "/chats/" + encodeURIComponent(cid) + "/rewind", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ at: at })
    }).then(function (data) {
      if (epoch!==chatEpoch || state.project !== pid || (data.chat.stageId||"")!==Study.stageId()) return;
      applyChat(data.chat);
      if (source && source.role === "user") {
        $("input").value = source.content || "";
        $("input").focus();
      }
    }).catch(function (err) { toast(err.message, true); });
  }

  function deleteChat(row) {
    if (!ensureIdle()) return;
    if (!confirm("删除对话「" + (row.title || "新对话") + "」？删掉就找不回来了，研究结果不受影响。")) return;
    var pid = state.project;
    if(state.opening===row.id)beginChatAction();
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
      if (!state.opening && stageChats().length) {
        renderChatList();
        return openChat(stageChats()[0].id);
      }
      renderHistory();
      renderChatList();
    }).catch(function (err) { toast(err.message, true); });
  }

  function route() {
    if (!GeoAccess.ready()) return;
    var id = hashId();
    if (!id) return showLobby();
    if (state.project === id && !$("desk").hidden) return Promise.resolve();
    return enterProject(id).catch(function (err) {
      toast(err.message,true);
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

  const lead=$("lead-model"),mode=$("consult-mode");
  function updateComposerSum(){
    const name=shortModel(lead.value)||"主模型";
    const label=mode.value==="off"?"单独回答":mode.value==="all"?"含旗舰":"按需协作";
    $("composer-sum").textContent=name+" · "+label;
    $("btn-composer-more").title="对话主模型和协作范围";
    $("lead-hint").textContent=mode.value==="off"?"仅由主模型回答。正式研究各环节仍按各自的清单执行。":
      "仅由主模型回复。可将子任务和必要摘要交给其他模型，每轮最多 2 次，另计用量。"+(mode.value==="all"?"旗舰授权仅本轮有效。":"");
  }
  lead.onchange=()=>{
    try{localStorage.setItem("geo.lead",lead.value);}catch{}
    updateComposerSum();
  };
  mode.onchange=()=>{
    if(mode.value!=="all")try{localStorage.setItem("geo.consult",mode.value);}catch{}
    updateComposerSum();
  };
  function defaultMode(){
    try{return localStorage.getItem("geo.consult")==="off"?"off":"light";}catch{return "light";}
  }
  function boot() {
    api("models").then(function (data) {
      state.models=data.models||[];
      state.catalog=data.catalog||[];
      let saved="";
      try{saved=localStorage.getItem("geo.lead");}catch{}
      const chosen=state.models.includes(saved)?saved:data.default_model||state.models[0];
      lead.replaceChildren(...state.models.map(m=>new Option(state.catalog.find(x=>x.id===m)?.label||m,m,false,chosen===m)));
      mode.value=defaultMode();
      if (data.default_effort) $("effort").value = data.default_effort;
      updateComposerSum();
    }).catch(function (err) {
      toast(err.message, true);

    });
    route();
  }
  $('start-project').onclick=()=>{$('create-form').hidden=false;$('proj-name').focus();};
  $('cancel-project').onclick=()=>{$('create-form').hidden=true;};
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

  $("btn-back").addEventListener("click", function () {
    if (state.busy) return;
    location.hash = "";
  });

  window.addEventListener("hashchange", function () {
    if (hashId() !== state.project && (state.busy || (state.project && !Study.canLeave()))) {
      location.hash = "#/" + encodeURIComponent(state.project);
      return;
    }
    route();
  });
  var SRC_MAX_BYTES = 20 * 1024 * 1024;
  var SRC_ACCEPT = {
    ".pdf": 1, ".docx": 1, ".doc": 1, ".xlsx": 1, ".xls": 1, ".pptx": 1, ".ppt": 1,
    ".csv": 1, ".tsv": 1, ".txt": 1, ".md": 1, ".markdown": 1, ".json": 1,
    ".html": 1, ".htm": 1, ".rtf": 1, ".xml": 1, ".yaml": 1, ".yml": 1,
    ".srt": 1, ".vtt": 1, ".log": 1, ".odt": 1, ".ods": 1, ".odp": 1,
    ".mp4": 1, ".webm": 1, ".mov": 1, ".png": 1, ".jpg": 1, ".jpeg": 1, ".webp": 1, ".gif": 1, ".bmp": 1, ".tif": 1, ".tiff": 1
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
    if(row.kind==="video")return {text:"已保存",tone:"ok"};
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
      empty.textContent = "可上传调研表、产品资料或粘贴文字，再勾选本次研究使用的文件。";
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

    if(row.kind==="video"){
      const video=document.createElement("video");
      video.controls=true;video.preload="metadata";video.playsInline=true;video.src=srcFileUrl(row.name);
      video.style.cssText="max-width:100%;max-height:260px";
      card.appendChild(video);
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
    return api("projects/" + encodeURIComponent(pid) + "/sources").then(function (data) {
      if (state.project !== pid) return;
      var rows = data.sources || [];
      state.sources = rows;
      renderSources(rows);
      $("files-count").textContent=rows.length+" 份文件";
      Study.files(rows);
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
    const visible=srcQueue.filter(entry=>entry.project===state.project);
    box.hidden = !visible.length;
    box.innerHTML = "";
    visible.forEach(function (entry) {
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

  window.addEventListener('beforeunload',function(e){
    if(srcQueue.some(x=>x.state==='wait'||x.state==='up')){
      e.preventDefault();
      e.returnValue='';
    }
  });

  function queueSources(files, mediaOnly=false) {
    var list = Array.prototype.slice.call(files || []);
    if (!list.length || !state.project) return;
    const tasks=list.map(function (file) {
      var ext = srcExt(file.name);
      var entry = { project:state.project, name: file.name, size: file.size, pct: 0, state: "wait", msg: "排队中" };
      if (!SRC_ACCEPT[ext]) {
        entry.state = "bad";
        entry.msg = "不支持 " + (ext || "这种文件");
      } else if (file.size > SRC_MAX_BYTES) {
        entry.state = "bad";
        entry.msg = "超过 20MB";
      } else {
        entry.file = file;
      }
      entry.mediaOnly=mediaOnly;
      srcQueue.push(entry);
      if(mediaOnly)return entry.state==='bad'?entry.msg:new Promise(resolve=>{entry.finish=resolve;});
    });
    renderQueue();
    pumpQueue();
    if(mediaOnly)return Promise.all(tasks);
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
      if(entry.project===state.project)loadSources();
      if(entry.finish)entry.finish('');
      delete entry.file;
      setTimeout(function () { dropQueueEntry(entry); }, 5000);
      setTimeout(pumpQueue, 80);
    }).catch(function (err) {
      srcBusy = false;
      entry.state = "bad";
      entry.msg = err.message || "上传失败";
      if(entry.finish)entry.finish(entry.msg);
      delete entry.file;
      renderQueue();
      setTimeout(pumpQueue, 80);
    });
  }

  function uploadSource(entry) {
    var pid = entry.project;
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
          GeoAccess.check(xhr);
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
        xhr.send(JSON.stringify({ action: "upload", name: entry.name, mime: entry.file.type || "", mediaOnly:!!entry.mediaOnly, data: b64 }));
      };
      reader.readAsDataURL(entry.file);
    });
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
    const pid=state.project;
    api("projects/" + encodeURIComponent(pid) + "/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name, text: $("src-text").value })
    }).then(function () {
      if(pid!==state.project)return;
      $("src-name").value = "";
      $("src-text").value = "";
      $("src-file").value = "";
      toast("已放入资料");
      loadSources();
    }).catch(function (err) { toast(err.message, true); });
  });


  $('file-refresh').onclick=()=>loadSources();
  window.ProjectFiles={load:loadSources,url:srcFileUrl,async upload(files){
    const errors=(await queueSources(files,true)||[]).filter(Boolean);
    if(errors.length)throw Error(errors.length+' 个文件上传失败，'+errors[0]);
  }};
  function consume(res, live) {
    var reader = res.body.getReader();
    var dec = new TextDecoder();
    var buf = "";
    var cards = {};
    let completed=false, serverError='';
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
      if (event === "error") serverError=data.text||"本轮对话未能完成";
      if (event === "done") {
        completed=true;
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
      }
      if (!data.model) {
        if (event === "status" && live) live.note(data.text || "");
        return;
      }
      var box = ensure(data.model);
      if(event==="creation"){creationCard(box,data.item);stickThread();return;}
      if(event==="mission"){live.planStage=data.stage;return;}
      if(event==="manual"){showChapters(box,data.chapters);return;}
      if(event==="consult"){reviewLog(box,data.item);stickThread();return;}
      if(event==="tool_turn"){paintReply(box,"");return;}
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
      if (event === "tool") box.meta.textContent = (data.name==="content_draft"?"保存创作草稿":data.name==="plan_insight"?"拟定提问洞察计划":data.name==="research_status"?"核对委托与成果":data.name==="consult_model"?"协调其他研究模型":data.name==="read_manual"?"查阅使用手册":data.name || "工具") + (data.path ? " · " + data.path : "");
      if (event === "search") {
        var bits = ["检索 " + (data.query || "")];
        if (data.engine) bits.push(data.engine);
        if (typeof data.hits === "number") bits.push(data.hits + " 条");
        if (data.cached) bits.push("缓存命中");
        if (data.exhausted) bits.push("次数已用完");
        if (data.error) bits.push("失败");
        box.meta.textContent = bits.join(" · ");
      }
      if (event === "error") {
        box.body.classList.add("err");
        box.body.classList.remove("md");
        box.raw = data.text || "出错";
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
        if (step.done) {
          if (completed) return cards;
          if (serverError) throw Object.assign(new Error(serverError),{serverError:true});
          throw new Error("回答未接收完整");
        }
        buf += dec.decode(step.value, { stream: true });
        buf = buf.replace(/\r\n/g,"\n");
        var idx;
        while ((idx = buf.indexOf("\n\n")) >= 0) {
          var raw = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          if (raw.trim()) handle(raw);
        }
        return completed ? cards : pump();
      });
    }
    return pump();
  }

  function setBusy(flag) {
    state.busy = !!flag;
    lead.disabled=mode.disabled=flag;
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
  var chatEpoch = 0;
  var recoverTimer = 0;

  function beginChatAction() {
    state.opening='';
    chatEpoch += 1;
    if (recoverTimer) {
      clearTimeout(recoverTimer);
      recoverTimer = 0;
    }
    return chatEpoch;
  }

  function recoverRound(project, turnId, cardBox) {
    const epoch=chatEpoch, sentChat=state.chatId;
    const current=()=>epoch===chatEpoch&&state.project===project;
    const base="projects/"+encodeURIComponent(project)+"/chats";
    let tries=0;
    async function tick(){
      if(!current())return;
      tries++;
      try{
        // If even the initial chat event was lost, identify this turn in the list.
        let id=sentChat;
        if(!id){
          const data=await api(base);
          if(!current())return;
          id=data.chats.find(row=>row.lastTurnId===turnId)?.id;
        }
        if(id){
          const {chat}=await api(base+"/"+encodeURIComponent(id));
          if(!current())return;
          const reply=chat.messages.find(m=>m.role==='assistant'&&m.turnId===turnId);
          if(reply&&chat.id===id){
            if((chat.stageId||'')!==Study.stageId()){
              cardBox.body.textContent='本轮已写入另一委托，请切换委托查看。';
              return;
            }
            applyChat(chat);
            toast(reply.failed?'本轮未完成，请查看对话中的提示':'已取回服务端结果',!!reply.failed);
            return;
          }
        }
      }catch(err){
        if(!current())return;
      }
      if(tries<60)recoverTimer=setTimeout(tick,6000);
      else cardBox.body.textContent='连接中断，尚未取回本轮回答，请稍后刷新对话。';
    }
    recoverTimer=setTimeout(tick,4000);
  }

  $("composer").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (state.busy || !state.project) return;
    if(state.opening){toast('正在切换对话，请稍后发送');return;}
    var message = $("input").value.trim();
    const primary=lead.value;
    if (!message) return;
    if (!primary) { toast("请先选择对话主模型", true); return; }
    beginChatAction();
    var pid = state.project;
    const turnId=crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
    setBusy(true);
    appendUser(message);
    $("input").value = "";
    var live = mountSwitch([primary]);
    var body = {
      message: message,
      turnId: turnId,
      model:primary,
      consult:mode.value,
      creative:Study.takeCreative(),
      effort: $("effort").value || "high",
      stageId: window.Study ? Study.stageId() : "",
      chat: state.chatId || ""
    };
    if(mode.value==="all"){mode.value=defaultMode();updateComposerSum();}
    if(!composerMore.hidden)composerToggle.click();
    var failed = null;
    GeoAccess.request("/geo/api/projects/" + encodeURIComponent(state.project) + "/chat", {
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
      if (err.serverError || (err.status && err.status >= 400 && err.status < 500)) {
        var bad = card("发送失败");
        bad.body.textContent = err.message;
        return;
      }
      var c = card("连接中断");
      c.body.textContent = (err.message || "连接中断") + "。服务端可能还在生成，正在尝试取回结果…";
      recoverRound(pid, turnId, c);
    }).then(function () {
      if(live.planStage&&pid===state.project)return Study.refresh(false);
    }).finally(function(){
      setBusy(false);
    }).then(function(){
      if(failed||pid!==state.project)return;
      return syncChat().then(()=>{if(live.planStage)requestAnimationFrame(Study.mission.locate);});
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

  GeoAccess.start(boot,toast);
})();
