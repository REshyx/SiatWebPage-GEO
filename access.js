(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  }[c]));
  const dialog = $('account-dialog');
  const channel = window.BroadcastChannel ? new BroadcastChannel('geo-account') : null;
  let user, listing, toast, tab = 'all', group = '';
  function reset() {
    document.body.hidden = true;
    location.reload();
  }
  function check(res) {
    if (res.status === 401 && user) reset();
    if (res.status === 403 && user && !$('desk').hidden &&
        !res.url?.includes('/office') && !res.responseURL?.includes('/office')) {
      history.replaceState(null,"",location.pathname);
      reset();
    }
    return res;
  }
  async function request(url, options) {
    return check(await fetch(url, options));
  }
  async function api(path, body) {
    const res = await fetch('/geo/api/'+path, body ? {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
    } : {cache:'no-store'});
    if (!path.startsWith('auth/')) check(res);
    if (res.status===401 && path==='auth/password' && !(await api('auth/me')).user) reset();
    const data = await res.json();
    if (!res.ok || !data.ok) throw Error(data.error || '请求失败，请重试');
    return data;
  }
  async function submit(form, action) {
    const error = form.querySelector('[role=alert]');
    error.textContent = '';
    const button = form.querySelector('[type=submit]');
    button.disabled = true;
    try { await action(new FormData(form)); }
    catch (e) { error.textContent = e.message; }
    finally { button.disabled = false; }
  }
  function modal(title, content, label, action) {
    dialog.innerHTML = '<form class="account-form"><header><h2 id="account-title">'+esc(title)+'</h2>'+
      '<button type="button" class="close-account" aria-label="关闭">×</button></header>'+
      content+'<p role="alert"></p><footer><button type="button" class="close-account">取消</button>'+
      '<button type="submit" class="solid">'+label+'</button></footer></form>';
    const form = dialog.firstElementChild;
    dialog.querySelectorAll('.close-account').forEach(b => b.onclick = () => dialog.close());
    form.onsubmit = e => { e.preventDefault(); submit(form, action); };
    dialog.showModal();
  }
  function account() {
    modal(user.name+' · '+(user.admin?'管理员':'成员'),
      '<div class="account-tools"><strong>修改密码</strong><button type="button" id="logout">退出登录</button></div>'+
      '<input type="hidden" name="username" autocomplete="username" value="'+esc(user.name)+'">'+
      '<label>当前密码<input name="password" type="password" autocomplete="current-password" required></label>'+
      '<label>新密码<input name="newPassword" type="password" autocomplete="new-password" required minlength="8" maxlength="128" placeholder="至少 8 个字符"></label>'+
      '<label>确认新密码<input name="confirm" type="password" autocomplete="new-password" required></label>'+
      '<small>修改后，其他设备需要重新登录。</small>', '保存密码', async data => {
        if (data.get('confirm') !== data.get('newPassword')) throw Error('两次输入的新密码不一致');
        await api('auth/password', {password:data.get('password'),newPassword:data.get('newPassword')});
        dialog.close();
        toast('密码已修改');
      });
    $('logout').onclick = async () => {
      try {
        await api('auth/logout',{});
        channel?.postMessage('changed');
        history.replaceState(null,'',location.pathname);
        reset();
      } catch (e) { dialog.querySelector('[role=alert]').textContent = e.message; }
    };
  }
  async function start(boot, notify) {
    toast = notify;
    const form = $('login-form');
    function enter(identity) {
      user = identity;
      form.reset();
      $('sign-in').hidden = true;
      $('account-menu').textContent = user.name+(user.admin?' · 管理员':'')+' ▾';
      $('account-menu').onclick = account;
      $('join-project').hidden = user.admin;
      boot();
      window.dispatchEvent(new Event('geo-login'));
    }
    form.onsubmit = e => {
      e.preventDefault();
      submit(form, async data => {
        const result = await api('auth/login',{name:data.get('username').trim(),password:data.get('password')});
        channel?.postMessage('changed');
        enter(result.user);
      });
    };
    if (channel) channel.onmessage = reset;
    window.addEventListener('pageshow', e => { if (e.persisted) reset(); });
    window.addEventListener('focus', async () => {
      if (!user || dialog.open || $('lobby').hidden) return;
      try {
        const fresh = await api('projects');
        if (!dialog.open && !$('lobby').hidden) projects(fresh);
      } catch (e) { toast(e.message,true); }
    });
    try {
      const result = await api('auth/me');
      if (result.user) return enter(result.user);
    } catch (e) { form.querySelector('[role=alert]').textContent = '无法连接工作台，请稍后重试'; }
    form.hidden = false;
    form.elements.username.focus();
  }
  function footer(p) {
    const a = p.access;
    const count = a.members.length+(a.owner?1:0);
    const pending = a.pending?.length;
    return '<div class="project-access"><div><b>'+esc(a.owner?'负责人 '+a.owner:'待分配')+
      '</b>'+(a.group?' · '+esc(a.group):'')+'</div>'+
      (a.manage?'<button type="button" data-manage="'+esc(p.id)+'">'+
        (pending?'待审批 '+pending:a.owner?'成员管理 · '+count:'分配项目')+'</button>':
        '<small>共 '+count+' 人</small>')+'</div>';
  }
  function labels() {
    return [...new Set(listing.projects.map(p => p.access.group).filter(Boolean))].sort();
  }
  function draw() {
    const filters = [
      ['all','全部',()=>true],
      ['owned','我负责的',a=>a.owner===user.name],
      ['joined','我加入的',a=>a.members.includes(user.name)]
    ];
    if (user.admin) filters.push(['unassigned','待分配',a=>!a.owner]);
    const select = $('project-group');
    const groups = labels();
    if (!groups.includes(group)) group = '';
    select.replaceChildren(new Option('全部分组',''), ...groups.map(g=>new Option(g,g)));
    select.value = group;
    select.hidden = !groups.length;
    const rows = listing.projects.filter(p => !group || p.access.group===group);
    $('project-tabs').innerHTML = filters.map(([id,title,test]) =>
      '<button type="button" data-tab="'+id+'" aria-pressed="'+(tab===id)+'">'+title+
      ' <small>'+rows.filter(p=>test(p.access)).length+'</small></button>').join('');
    const test = filters.find(f => f[0]===tab)[2];
    GeoHome.projects(rows.filter(p=>test(p.access)),listing.projects.length?'此分类下暂无项目。':
      '还没有项目。可以新建项目，或输入完整项目名申请加入。');
    $('join-requests').innerHTML = listing.pending.map(id =>
      '<div>等待审批 · '+esc(id)+' <button type="button" data-cancel="'+esc(id)+'">撤回申请</button></div>').join('');
  }
  function projects(data) {
    listing = data;
    draw();
  }
  async function change(body, message) {
    try { await api('membership',body); }
    catch (e) {
      projects(await api('projects'));
      throw e;
    }
    dialog.close();
    toast(message);
    projects(await api('projects'));
  }
  function manage(p) {
    const a = p.access;
    const choices = listing.users.map(n => '<option '+(a.owner===n?'selected':'')+'>'+esc(n)+'</option>').join('');
    const owner = user.admin ?
      '<label>项目负责人<select required name="owner"><option value="">选择负责人</option>'+choices+'</select></label>' :
      '<div>项目负责人　<strong>'+esc(a.owner)+'</strong></div>';
    const members = listing.users.filter(n => !a.pending.includes(n)).map(n =>
      '<label><input type="checkbox" name="members" value="'+esc(n)+'" '+
      (a.members.includes(n)?'checked':'')+'>'+esc(n)+'</label>').join('');
    const review = a.pending.map(n => '<label class="review">'+esc(n)+
      '<select name="review-'+esc(n)+'"><option value="">暂不处理</option><option value="yes">同意加入</option>'+
      '<option value="no">拒绝</option></select></label>').join('');
    modal(a.owner?'管理项目':'分配项目',
      '<strong class="project-id">'+esc(p.id)+'</strong>'+owner+
      '<label>项目分组<input name="group" list="existing-groups" maxlength="32" value="'+esc(a.group)+'" placeholder="选择已有分组或输入新名称"></label>'+
      '<datalist id="existing-groups">'+labels().map(g=>'<option value="'+esc(g)+'"></option>').join('')+'</datalist>'+
      (review?'<fieldset><legend>加入申请</legend>'+review+'</fieldset>':'')+
      '<fieldset><legend>协作成员</legend><div class="member-options">'+members+'</div></fieldset>'+
      '<small>勾选即可加入项目，取消勾选会移除成员。管理员始终可访问全部项目。</small>'+
      '<small id="transfer-note" hidden></small>', '保存', async data => {
        const owner = data.get('owner') || a.owner;
        const members = data.getAll('members'), reject = [];
        a.pending.forEach(n => {
          const value = data.get('review-'+n);
          if (value==='yes') members.push(n);
          if (value==='no') reject.push(n);
        });
        await change({action:'save',project:p.id,rev:a.rev,owner,group:data.get('group').trim(),members,reject},'项目权限已更新');
      });
    function sync() {
      const next = dialog.querySelector('[name=owner]')?.value ?? a.owner;
      dialog.querySelectorAll('.member-options input,.review select').forEach(el => {
        el.disabled = el.type==='checkbox' ? el.value===next : el.name==='review-'+next;
        el.parentElement.hidden = el.disabled;
      });
      const info = $('transfer-note');
      info.hidden = !a.owner || a.owner===next;
      info.textContent = '归属将转给 '+next+'。如需原负责人 '+a.owner+' 继续协作，请在上方勾选该账号。';
    }
    dialog.querySelector('[name=owner]')?.addEventListener('change', sync);
    sync();
  }
  $('project-tabs').onclick = e => {
    const b = e.target.closest('[data-tab]');
    if (b) { tab = b.dataset.tab; draw(); }
  };
  $('project-group').onchange = e => { group = e.target.value; draw(); };
  $('proj-list').onclick = async e => {
    const id = e.target.closest('[data-manage]')?.dataset.manage;
    if (!id) return;
    try {
      projects(await api('projects'));
      const p = listing.projects.find(p=>p.id===id);
      if (!p?.access.manage) return toast('项目权限已变化',true);
      if (!$('lobby').hidden && !dialog.open) manage(p);
    } catch (err) { toast(err.message,true); }
  };
  $('join-project').onclick = () => modal('申请加入项目',
    '<label>项目名称<input required maxlength="48" name="project" placeholder="输入完整项目名" autofocus></label>'+
    '<small>项目负责人或管理员同意后，你就可以查看资料并参与研究。</small>',
    '提交申请', data => change({action:'join',project:data.get('project').trim()},'申请已提交'));
  $('join-requests').onclick = e => {
    const id = e.target.dataset.cancel;
    if (id) change({action:'cancel',project:id},'申请已撤回').catch(e=>toast(e.message,true));
  };
  window.GeoAccess = {start,ready:()=>!!user,request,check,projects,footer};
})();
