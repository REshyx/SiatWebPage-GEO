(function () {
  "use strict";
  var state = {
    project: "",
    kind: "files",
    models: [],
    skills: [],
    pickedModels: {},
    pickedSkills: {},
    chatId: "",
    chatParent: "",
    chats: [],
    messages: [],
    prelimModel: "",
    agentEditing: false,
    busy: false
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

  function relTime(value) {
    var raw = String(value || "").replace(" ", "T");
    if (!raw) return "";
    var when = new Date(raw);
    if (isNaN(when.getTime())) return String(value).replace("T", " ").slice(0, 16);
    var diff = Date.now() - when.getTime();
    if (diff < 60 * 1000) return "刚刚";
    if (diff < 60 * 60 * 1000) return Math.floor(diff / 60000) + " 分钟前";
    if (diff < 24 * 60 * 60 * 1000) return Math.floor(diff / 3600000) + " 小时前";
    if (diff < 7 * 24 * 60 * 60 * 1000) return Math.floor(diff / 86400000) + " 天前";
    return (when.getMonth() + 1) + " 月 " + when.getDate() + " 日";
  }

  function shortTime(value) {
    var raw = String(value || "").replace("T", " ");
    return raw ? raw.slice(0, 16) : "";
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

  function vizUrl(kind) {
    return "viz/index.html?project=" + encodeURIComponent(state.project) + "&kind=" + kind + "&t=" + Date.now();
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
      renderMd(box.body, box.raw == null ? "" : box.raw);
    });
  }

  function shortModel(name) {
    var text = String(name || "");
    var cut = text.lastIndexOf("/");
    return cut >= 0 ? text.slice(cut + 1) : text;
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
        loadPrelim();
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

  function loadPrelim() {
    var box = $("prelim");
    if (!state.project || state.agentEditing) return;
    api("projects/" + encodeURIComponent(state.project) + "/board?kind=files").then(function (data) {
      if (state.agentEditing) return;
      var files = (data.board && data.board.files) || [];
      var models = [];
      files.forEach(function (f) {
        if (models.indexOf(f.model) < 0) models.push(f.model);
      });
      box.innerHTML = "";
      box.appendChild(agentCard((data.board && data.board.agent) || ""));
      if (!models.length) {
        box.appendChild(emptyState({
          icon: "inbox",
          title: "还没有三份稿",
          text: "在「对话」里让模型写完，文件会按模型和槽位出现在这里。"
        }));
        return;
      }
      if (models.indexOf(state.prelimModel) < 0) state.prelimModel = models[0];
      var slots = ["信息收集", "立项方案", "洞察汇总"];
      var model = state.prelimModel;

      var section = document.createElement("section");
      section.className = "pre-model";

      var headRow = document.createElement("div");
      headRow.className = "pre-model-head";
      if (models.length > 1) {
        var tabs = document.createElement("div");
        tabs.className = "pre-tabs";
        models.forEach(function (name) {
          var btn = document.createElement("button");
          btn.type = "button";
          btn.title = name;
          btn.textContent = shortModel(name);
          btn.className = name === state.prelimModel ? "on" : "";
          btn.addEventListener("click", function () {
            state.prelimModel = name;
            loadPrelim();
          });
          tabs.appendChild(btn);
        });
        headRow.appendChild(tabs);
      } else {
        var heading = document.createElement("h3");
        heading.textContent = shortModel(model);
        heading.title = model;
        headRow.appendChild(heading);
      }
      section.appendChild(headRow);

      var trio = document.createElement("div");
      trio.className = "trio";
      slots.forEach(function (slot) {
        var file = null;
        files.forEach(function (f) {
          if (f.model === model && f.slot === slot) file = f;
        });
        var article = document.createElement("article");
        var h4 = document.createElement("h4");
        h4.textContent = slot;
        var doc = document.createElement("div");
        var body = file && file.body && file.body.trim() ? file.body : "";
        if (body) renderMd(doc, stripHeading(body, [slot]));
        else doc.textContent = "（空）";
        article.appendChild(h4);
        article.appendChild(doc);
        trio.appendChild(article);
      });
      section.appendChild(trio);
      box.appendChild(section);
    }).catch(function (err) {
      box.textContent = err.message;
    });
  }

  function showBoards() {
    if (!state.project) return;
    $("viz-show").src = vizUrl("files");
    loadPrelim();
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
      $("proj-title").textContent = data.project.name || data.project.id;
      document.title = $("proj-title").textContent + " · GEO";
      $("judge-empty").hidden = false;
      $("viz-judge").hidden = true;
      state.chatId = "";
      state.chatParent = "";
      state.messages = [];
      state.chats = [];
      showPanel("chat");
      showBoards();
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
    return { meta: meta, body: body };
  }

  function chipBox(id, items, picked, labelKey, valueKey) {
    var box = $(id);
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
      });
      box.appendChild(btn);
    });
  }

  function selected(map) {
    return Object.keys(map).filter(function (k) { return map[k]; });
  }

  function boot() {
    api("models").then(function (data) {
      state.models = data.models || [];
      state.models.forEach(function (m) { state.pickedModels[m] = true; });
      chipBox("models", state.models.map(function (m) { return { id: m, label: shortModel(m) }; }), state.pickedModels, "label", "id");
      if (data.default_effort) $("effort").value = data.default_effort;
    }).catch(function (err) {
      toast(err.message, true);
    });
    api("skills").then(function (data) {
      state.skills = data.skills || [];
      chipBox("skills", state.skills, state.pickedSkills, "label", "id");
    });
    route();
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

  function showPanel(name) {
    document.querySelectorAll("#desk .col").forEach(function (col) {
      var on = col.getAttribute("data-panel") === name;
      col.classList.toggle("on", on);
      col.hidden = !on;
    });
    document.querySelectorAll("#panel-nav button").forEach(function (btn) {
      btn.classList.toggle("on", btn.getAttribute("data-panel") === name);
    });
    if (name === "pre" || name === "show") showBoards();
    if (name === "sources") loadSources();
  }

  function loadSources() {
    var box = $("sources");
    if (!state.project) return;
    api("projects/" + encodeURIComponent(state.project) + "/board?kind=files").then(function (data) {
      var rows = (data.board && data.board.sources) || [];
      box.innerHTML = "";
      if (!rows.length) {
        box.innerHTML = "<p class=\"proj-empty\">还没有用户提供的资料。</p>";
        return;
      }
      rows.forEach(function (row) {
        var card = document.createElement("article");
        card.className = "src-card";
        var head = document.createElement("div");
        head.className = "row";
        var title = document.createElement("h3");
        title.textContent = row.name;
        var marks = document.createElement("div");
        marks.className = "row";
        var badge = document.createElement("span");
        badge.className = "badge";
        badge.textContent = (row.chars || 0) + " 字";
        var del = document.createElement("button");
        del.type = "button";
        del.className = "src-del";
        del.textContent = "删除";
        del.addEventListener("click", function () {
          api("projects/" + encodeURIComponent(state.project) + "/sources", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ action: "delete", name: row.name })
          }).then(loadSources).catch(function (err) { toast(err.message, true); });
        });
        var doc = document.createElement("div");
        if (row.body && row.body.trim()) renderMd(doc, stripHeading(row.body, [row.name]));
        else doc.textContent = "（空）";
        marks.appendChild(badge);
        marks.appendChild(del);
        head.appendChild(title);
        head.appendChild(marks);
        card.appendChild(head);
        card.appendChild(doc);
        box.appendChild(card);
      });
    }).catch(function (err) {
      box.textContent = err.message;
    });
  }

  $("src-file").addEventListener("change", function () {
    var file = this.files && this.files[0];
    if (!file) return;
    if (!/\.(md|txt|markdown)$/i.test(file.name)) {
      toast("只接收 .md 和 .txt", true);
      this.value = "";
      return;
    }
    var reader = new FileReader();
    reader.onload = function () {
      $("src-text").value = String(reader.result || "");
      if (!$("src-name").value.trim()) $("src-name").value = file.name.replace(/\.markdown$/i, ".md");
    };
    reader.readAsText(file);
  });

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
      loadSources();
    }).catch(function (err) { toast(err.message, true); });
  });

  document.querySelectorAll("#panel-nav button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      showPanel(btn.getAttribute("data-panel"));
    });
  });

  function makeReport(kind) {
    if (!state.project) return;
    api("projects/" + encodeURIComponent(state.project) + "/reports/" + kind, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function () {
      $("judge-empty").hidden = true;
      $("viz-judge").hidden = false;
      $("viz-judge").src = vizUrl(kind);
    }).catch(function (err) { toast(err.message, true); });
  }
  $("btn-copy").addEventListener("click", function () { makeReport("copy"); });
  $("btn-sel").addEventListener("click", function () { makeReport("selection"); });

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
        showBoards();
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

  $("composer").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (state.busy || !state.project) return;
    var message = $("input").value.trim();
    var models = selected(state.pickedModels);
    if (!message) return;
    if (!models.length) { toast("至少选一个模型", true); return; }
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
        return res.json().then(function (data) { throw new Error(data.error || ("HTTP " + res.status)); });
      }
      return consume(res, live);
    }).then(function () {
      return loadChats().catch(function () {});
    }).catch(function (err) {
      failed = err;
      var c = card("发送失败");
      c.body.textContent = err.message;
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
