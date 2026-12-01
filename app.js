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
    chats: [],
    messages: [],
    prelimModel: "",
    agentEditing: false,
    busy: false
  };

  function $(id) { return document.getElementById(id); }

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

  function paintReply(box, src) {
    box.raw = src;
    if (box.body.classList.contains("err")) box.body.textContent = src;
    else renderMd(box.body, src);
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
    var title = document.createElement("h3");
    title.textContent = "AGENT.md";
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
    renderMd(view, text);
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
      }).catch(function (err) { alert(err.message); });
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
        var empty = document.createElement("p");
        empty.className = "proj-empty";
        empty.textContent = "按模型列出三份稿。在对话里写完后会出现在这里。";
        box.appendChild(empty);
        return;
      }
      if (models.indexOf(state.prelimModel) < 0) state.prelimModel = models[0];
      var slots = ["信息收集", "立项方案", "洞察汇总"];
      if (models.length > 1) {
        var tabs = document.createElement("div");
        tabs.className = "pre-tabs";
        models.forEach(function (model) {
          var btn = document.createElement("button");
          btn.type = "button";
          btn.title = model;
          btn.textContent = shortModel(model);
          btn.className = model === state.prelimModel ? "on" : "";
          btn.addEventListener("click", function () {
            state.prelimModel = model;
            loadPrelim();
          });
          tabs.appendChild(btn);
        });
        box.appendChild(tabs);
      }
      var model = state.prelimModel;
      var section = document.createElement("section");
      section.className = "pre-model";
      var heading = document.createElement("h3");
      heading.textContent = model;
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
        if (body) renderMd(doc, body);
        else doc.textContent = "（空）";
        article.appendChild(h4);
        article.appendChild(doc);
        trio.appendChild(article);
      });
      section.appendChild(heading);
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

  function appendUser(text) {
    var empty = $("thread").querySelector(":scope > .proj-empty");
    if (empty) empty.remove();
    var user = document.createElement("div");
    user.className = "msg user";
    user.textContent = text;
    return addMsg(user);
  }

  function mountSwitch(models) {
    var names = models.slice();
    var wrap = document.createElement("div");
    wrap.className = "msg switcher";
    var tabs = document.createElement("div");
    tabs.className = "switch-tabs";
    var panes = {};
    var active = names[0] || "";
    function show(name) {
      active = name;
      names.forEach(function (model) {
        var on = model === name;
        panes[model].tab.classList.toggle("on", on);
        panes[model].pane.classList.toggle("on", on);
      });
    }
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
    var note = document.createElement("div");
    note.className = "meta";
    if (names.length > 1) wrap.insertBefore(tabs, wrap.firstChild);
    else if (names.length === 1) {
      var title = document.createElement("h3");
      title.textContent = names[0];
      wrap.insertBefore(title, wrap.firstChild);
    }
    wrap.insertBefore(note, wrap.firstChild);
    if (active) show(active);
    addMsg(wrap);
    return {
      pane: function (model) { return panes[model]; },
      note: function (text) { note.textContent = text || ""; },
      mark: function (model, bad) {
        if (panes[model]) panes[model].tab.classList.toggle("bad", !!bad);
      },
      active: function () { return active; }
    };
  }

  function renderHistory() {
    var box = $("thread");
    box.innerHTML = "";
    var items = state.messages || [];
    if (!items.length) {
      var empty = document.createElement("p");
      empty.className = "proj-empty";
      empty.textContent = "从下面直接说。这场对话会留在左侧。";
      box.appendChild(empty);
      return;
    }
    var i = 0;
    while (i < items.length) {
      var item = items[i];
      if (item.role === "user") {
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
      var view = mountSwitch(models);
      group.forEach(function (row) {
        var pane = view.pane(row.model || "模型");
        if (!pane) return;
        if (row.think) {
          pane.think.hidden = false;
          pane.thinkBody.textContent = row.think;
        }
        paintReply(pane, row.content || "");
      });
    }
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
        var empty = document.createElement("p");
        empty.className = "proj-empty";
        empty.textContent = "还没有客户项目。";
        box.appendChild(empty);
        return;
      }
      projects.forEach(function (p) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "proj-card";
        var name = document.createElement("strong");
        name.textContent = p.name;
        var when = document.createElement("span");
        when.textContent = p.created ? p.created.replace("T", " ") : "进入";
        btn.appendChild(name);
        btn.appendChild(when);
        btn.addEventListener("click", function () {
          location.hash = "#/" + encodeURIComponent(p.id);
        });
        box.appendChild(btn);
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
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chat-item" + (row.id === state.chatId ? " on" : "");
      var title = document.createElement("strong");
      title.textContent = row.title || "新对话";
      var when = document.createElement("span");
      when.textContent = (row.updated || row.created || "").replace("T", " ").slice(0, 16);
      btn.appendChild(title);
      btn.appendChild(when);
      btn.addEventListener("click", function () {
        if (row.id !== state.chatId) openChat(row.id);
      });
      box.appendChild(btn);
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
    return api("projects/" + encodeURIComponent(state.project) + "/chats/" + encodeURIComponent(id)).then(function (data) {
      state.chatId = data.chat.id;
      state.messages = data.chat.messages || [];
      renderHistory();
      renderChatList();
    }).catch(function (err) { alert(err.message); });
  }

  function startChat() {
    if (!state.project || state.busy) return;
    if (state.chatId && !(state.messages || []).length) return;
    api("projects/" + encodeURIComponent(state.project) + "/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function (data) {
      state.chats.unshift(data.chat);
      state.chatId = data.chat.id;
      state.messages = [];
      renderHistory();
      renderChatList();
      $("input").focus();
    }).catch(function (err) { alert(err.message); });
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
    $("thread").appendChild(node);
    $("thread").scrollTop = $("thread").scrollHeight;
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
      alert(err.message);
    });
    api("skills").then(function (data) {
      state.skills = data.skills || [];
      chipBox("skills", state.skills, state.pickedSkills, "label", "id");
    });
    route();
  }

  $("create-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var name = $("proj-name").value.trim();
    if (!name) return;
    api("projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name })
    }).then(function (data) {
      $("proj-name").value = "";
      location.hash = "#/" + encodeURIComponent(data.project.id);
    }).catch(function (err) { alert(err.message); });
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
        var del = document.createElement("button");
        del.type = "button";
        del.textContent = "删除";
        del.addEventListener("click", function () {
          api("projects/" + encodeURIComponent(state.project) + "/sources", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ action: "delete", name: row.name })
          }).then(loadSources).catch(function (err) { alert(err.message); });
        });
        var doc = document.createElement("div");
        if (row.body && row.body.trim()) renderMd(doc, row.body);
        else doc.textContent = "（空）";
        head.appendChild(title);
        head.appendChild(del);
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
      alert("只接收 .md 和 .txt");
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
    if (!name) { alert("写一个文件名"); return; }
    api("projects/" + encodeURIComponent(state.project) + "/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name, text: $("src-text").value })
    }).then(function () {
      $("src-name").value = "";
      $("src-text").value = "";
      $("src-file").value = "";
      loadSources();
    }).catch(function (err) { alert(err.message); });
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
    }).catch(function (err) { alert(err.message); });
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
        $("thread").scrollTop = $("thread").scrollHeight;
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

  $("composer").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (state.busy || !state.project) return;
    var message = $("input").value.trim();
    var models = selected(state.pickedModels);
    if (!message) return;
    if (!models.length) { alert("至少选一个模型"); return; }
    state.busy = true;
    $("btn-send").disabled = true;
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
    fetch("/geo/api/projects/" + encodeURIComponent(state.project) + "/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }).then(function (res) {
      if (!res.ok) {
        return res.json().then(function (data) { throw new Error(data.error || ("HTTP " + res.status)); });
      }
      return consume(res, live);
    }).then(function (cards) {
      state.messages.push({ role: "user", content: message });
      Object.keys(cards || {}).forEach(function (model) {
        if (model === "工作区") return;
        var box = cards[model];
        var text = (box.raw || box.body.textContent || "").trim();
        var think = box.thinkBody ? box.thinkBody.textContent : "";
        if (text || think) {
          var row = { role: "assistant", model: model, content: text };
          if (think) row.think = think;
          state.messages.push(row);
        }
      });
      return loadChats().catch(function () {});
    }).catch(function (err) {
      var c = card("发送失败");
      c.body.textContent = err.message;
    }).then(function () {
      state.busy = false;
      $("btn-send").disabled = false;
    });
  });

  $("input").addEventListener("keydown", function (ev) {
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      $("composer").requestSubmit();
    }
  });

  boot();
})();
