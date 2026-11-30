(function () {
  "use strict";
  var state = {
    project: "",
    kind: "files",
    models: [],
    skills: [],
    pickedModels: {},
    pickedSkills: {},
    histories: {},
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

  function loadPrelim() {
    var box = $("prelim");
    if (!state.project) return;
    api("projects/" + encodeURIComponent(state.project) + "/board?kind=files").then(function (data) {
      var files = (data.board && data.board.files) || [];
      var models = [];
      files.forEach(function (f) {
        if (models.indexOf(f.model) < 0) models.push(f.model);
      });
      if (!models.length) {
        box.innerHTML = "<p class=\"proj-empty\">按模型列出三份稿。在对话里写完后会出现在这里。</p>";
        return;
      }
      var slots = ["信息收集", "立项方案", "洞察汇总"];
      box.innerHTML = models.map(function (model) {
        var cells = slots.map(function (slot) {
          var file = null;
          files.forEach(function (f) {
            if (f.model === model && f.slot === slot) file = f;
          });
          var body = file && file.body && file.body.trim() ? file.body : "（空）";
          return "<article><h4>" + esc(slot) + "</h4><pre>" + esc(body) + "</pre></article>";
        }).join("");
        return "<section class=\"pre-model\"><h3>" + esc(model) + "</h3><div class=\"trio\">" + cells + "</div></section>";
      }).join("");
    }).catch(function (err) {
      box.textContent = err.message;
    });
  }

  function showBoards() {
    if (!state.project) return;
    $("viz-show").src = vizUrl("files");
    loadPrelim();
  }

  function renderHistory() {
    var box = $("thread");
    box.innerHTML = "";
    var items = state.histories[state.project] || [];
    items.forEach(function (item) {
      if (item.role === "user") {
        var user = document.createElement("div");
        user.className = "msg user";
        user.textContent = item.content;
        box.appendChild(user);
        return;
      }
      var el = document.createElement("div");
      el.className = "msg";
      var h = document.createElement("h3");
      h.textContent = item.model || "模型";
      var body = document.createElement("div");
      body.textContent = item.content || "";
      el.appendChild(h);
      el.appendChild(body);
      box.appendChild(el);
    });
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
      renderHistory();
      showPanel("chat");
      showBoards();
    });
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
      chipBox("models", state.models.map(function (m) { return { id: m, label: m }; }), state.pickedModels, "label", "id");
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
  }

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

  function consume(res) {
    var reader = res.body.getReader();
    var dec = new TextDecoder();
    var buf = "";
    var cards = {};
    function ensure(model) {
      var key = model || "工作区";
      if (!cards[key]) cards[key] = card(key);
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
      var box = ensure(data.model);
      if (event === "status") box.meta.textContent = data.text || "";
      if (event === "content") box.body.textContent += data.text || "";
      if (event === "tool") box.meta.textContent = (data.name || "工具") + (data.path ? " · " + data.path : "");
      if (event === "commit") {
        var notes = (data.adjustments || []).map(function (a) { return a.slot + "：" + a.what; }).join("\n");
        box.meta.textContent = notes || data.result || "已汇总";
      }
      if (event === "error") {
        box.body.className = "err";
        box.body.textContent += data.text || "出错";
      }
      if (event === "done") showBoards();
      $("thread").scrollTop = $("thread").scrollHeight;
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
    var user = document.createElement("div");
    user.className = "msg user";
    user.textContent = message;
    addMsg(user);
    $("input").value = "";
    var body = {
      message: message,
      models: models,
      skills: selected(state.pickedSkills),
      effort: $("effort").value || "high",
      history: (state.histories[state.project] || []).slice(-8)
    };
    fetch("/geo/api/projects/" + encodeURIComponent(state.project) + "/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }).then(function (res) {
      if (!res.ok) {
        return res.json().then(function (data) { throw new Error(data.error || ("HTTP " + res.status)); });
      }
      return consume(res);
    }).then(function (cards) {
      var log = state.histories[state.project] || (state.histories[state.project] = []);
      log.push({ role: "user", content: message });
      Object.keys(cards || {}).forEach(function (model) {
        if (model === "工作区") return;
        var text = cards[model].body.textContent.trim();
        if (text) log.push({ role: "assistant", model: model, content: text });
      });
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
