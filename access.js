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
      GeoOverview.user(user.name);
      form.reset();
      $('sign-in').hidden = true;
      $('account-menu').textContent = user.name+(user.admin?' · 管理员':'')+' ▾';
      $('account-menu').onclick = account;
      $('manage-accounts').hidden = !user.admin;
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
  const adminDialog = $('account-admin');
  let accounts = [], sequence = 0;
  function renderAccounts() {
    const q = $('admin-search').value.trim().toLowerCase();
    const rows = accounts.filter(a=>a.name.toLowerCase().includes(q));
    const active = accounts.filter(a=>!a.disabled);
    $('admin-summary').textContent = '共 '+accounts.length+' 人 · 启用 '+active.length+
      ' · 禁用 '+(accounts.length-active.length)+' · 在用管理员 '+active.filter(a=>a.admin).length;
    $('admin-list').innerHTML = rows.map(a=>{
      const me = a.name===user.name;
      const button = (op,label) => '<button type="button" data-account-op="'+op+'">'+label+'</button>';
      const actions = me ? button('mine','修改密码') :
        button('reset','重置密码')+button('role',a.admin?'取消管理员':'设为管理员')+
        (a.disabled?button('enable','启用'):button('disable','禁用'));
      return '<article data-account="'+esc(a.name)+'"><div class="admin-user"><strong>'+esc(a.name)+
        (me?'（我）':'')+'</strong><small>'+(a.admin?'管理员':'普通成员')+' · 负责 '+a.owned+' 个项目</small></div>'+
        '<span class="admin-state'+(a.disabled?' off':'')+'">'+(a.disabled?'已禁用':'已启用')+'</span>'+
        '<div class="admin-actions">'+actions+'</div></article>';
    }).join('') || '<p>没有匹配的账号</p>';
  }
  async function loadAccounts() {
    const id = ++sequence;
    $('admin-refresh').disabled = true;
    try {
      const data = await api('accounts');
      if (id!==sequence) return;
      accounts = data.accounts;
      renderAccounts();
    } catch (e) {
      if (id!==sequence) return;
      accounts = [];
      $('admin-list').replaceChildren();
      $('admin-summary').textContent = e.message;
    } finally { if (sequence===id) $('admin-refresh').disabled = false; }
  }
  function editAccount(op, target) {
    if (op==='mine') return account();
    const create = op==='create', password = create || op==='reset';
    const title = {create:'新增账号',reset:'重置密码',role:target?.admin?'取消管理员身份':'设为管理员',
      disable:'禁用账号',enable:'启用账号'}[op];
    const detail = {
      reset:'保存后，原密码和所有设备上的登录会话立即失效。',
      disable:'该账号将退出所有设备，且无法登录。项目归属和成员关系会保留。',
      enable:'该账号可以重新登录，已有身份、项目归属和成员关系继续生效。',
      role:target?.admin?'该账号将失去管理员权限，项目访问按普通成员规则执行。需要重新登录。':
        '该账号将能管理其他账号、访问全部项目并转移项目归属。需要重新登录。'
    };
    if (target?.disabled && op==='role') detail.role += ' 账号将保持禁用。';
    const name = create ? '<label>账号<input name="name" required maxlength="32" autocomplete="off" autocapitalize="none" placeholder="输入新账号" autofocus></label>'+
      '<label>身份<select name="role"><option value="member">普通成员</option><option value="admin">管理员</option></select></label>' :
      '<strong class="project-id">'+esc(target.name)+' · '+(target.admin?'管理员':'普通成员')+
      ' · 负责 '+target.owned+' 个项目</strong>';
    const fields = password ? '<label>'+(create?'初始密码':'新密码')+
      '<input type="password" name="password" autocomplete="new-password" required minlength="8" maxlength="128" placeholder="至少 8 个字符"></label>'+
      '<label>确认密码<input type="password" name="confirm" autocomplete="new-password" required maxlength="128"></label>' : '';
    modal(title, name+fields+(create?'':'<small>'+detail[op]+'</small>'),create?'创建账号':'确认'+title, async data=>{
      const body = {action:op,name:create?data.get('name').trim():target.name,rev:target?.rev};
      if (password) {
        if (data.get('password')!==data.get('confirm')) throw Error('两次输入的密码不一致');
        body.password = data.get('password');
      }
      if (create) body.admin = data.get('role')==='admin';
      if (op==='role') body.admin = !target.admin;
      await api('accounts',body);
      dialog.close();
      if (create) $('admin-search').value = '';
      await loadAccounts();
      if (accounts.length) $('admin-summary').textContent = body.name+' · '+title+'成功';
      projects(await api('projects'));
    });
  }
  $('manage-accounts').onclick = () => {
    $('admin-search').value = '';
    $('admin-summary').textContent = '正在加载账号…';
    $('admin-list').replaceChildren();
    adminDialog.showModal();
    loadAccounts();
  };
  $('admin-close').onclick = () => adminDialog.close();
  $('admin-create').onclick = () => editAccount('create');
  $('admin-refresh').onclick = loadAccounts;
  $('admin-search').oninput = renderAccounts;
  $('admin-list').onclick = e => {
    const b = e.target.closest('[data-account-op]');
    if (!b) return;
    const target = accounts.find(a=>a.name===b.closest('article').dataset.account);
    if (target) editAccount(b.dataset.accountOp,target);
  };
  dialog.addEventListener('close', () => {
    if (!dialog.open) dialog.replaceChildren();
  });
  function footer(p) {
    const a = p.access;
    const more = user.admin ? '<details class="project-more" name="project-options">'+
      '<summary aria-label="'+esc(p.name)+'的更多操作" title="更多操作">⋯</summary>'+
      '<button type="button" data-delete-project="'+esc(p.id)+'">删除项目</button></details>' : '';
    if (a.shared) {
      const owner = a.owner?'负责人 '+a.owner+(a.ownerDisabled?'（已禁用）':''):'未设负责人';
      return '<div class="project-access"><div><b>'+esc(owner)+'</b>'+(a.group?' · '+esc(a.group):'')+'</div>'+
        (a.manage?'<button type="button" data-manage="'+esc(p.id)+'">'+(user.admin?'项目管理':'设置分组')+'</button>':'')+more+'</div>';
    }
    const count = a.members.length+(a.owner?1:0);
    const pending = a.pending?.length;
    return '<div class="project-access"><div><b>'+esc(a.owner?'负责人 '+a.owner+(a.ownerDisabled?'（已禁用）':''):'待分配')+
      '</b>'+(a.group?' · '+esc(a.group):'')+'</div>'+
      (a.manage?'<button type="button" data-manage="'+esc(p.id)+'">'+
        (pending?'待审批 '+pending:a.owner?'成员管理 · '+count:'分配项目')+'</button>':
        '<small>共 '+count+' 人</small>')+more+'</div>';
  }
  function confirmDelete(p) {
    const stamp = p.created?.replace(' ', 'T');
    const created = stamp && new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(stamp) ? stamp : stamp+'Z');
    const details = [p.access.owner && '负责人 '+p.access.owner,
      created && !isNaN(created) && '创建于 '+created.toLocaleString('zh-CN',{hour12:false})];
    modal('删除项目',
      '<div class="delete-target"><strong>'+esc(p.name)+'</strong><small>项目编号 '+esc(p.id)+'</small>'+
      '<small>'+esc(details.filter(Boolean).join(' · '))+'</small></div>'+
      '<div>所有成员都将失去访问权限。项目资料、对话、研究记录、报告和媒体将永久删除，无法恢复。</div>'+
      '<label>输入完整项目名称以确认删除<input name="confirmName" required autocomplete="off" spellcheck="false" autofocus></label>',
      '永久删除', async data => {
        const confirmName = data.get('confirmName');
        if (confirmName !== p.name) throw Error('项目名称不一致');
        input.readOnly = true;
        form.querySelectorAll('.close-account').forEach(b => b.disabled = true);
        dialog.oncancel = e => e.preventDefault();
        try {
          await api('v6/projects/'+encodeURIComponent(p.id)+'/delete', {confirmName});
        } finally {
          dialog.oncancel = null;
          input.readOnly = false;
          form.querySelectorAll('.close-account').forEach(b => b.disabled = false);
        }
        dialog.close();
        projects({...listing, projects:listing.projects.filter(item => item.id !== p.id)});
        toast('已删除项目「'+p.name+'」');
        try { projects(await api('projects')); }
        catch { toast('项目已删除，列表更新失败，请刷新页面', true); }
      });
    const form = dialog.firstElementChild, input = form.elements.confirmName;
    const button = form.querySelector('[type=submit]');
    button.classList.add('delete-confirm');
    button.disabled = true;
    input.oninput = () => { button.disabled = input.value !== p.name; };
  }
  function labels() {
    return [...new Set(listing.projects.map(p => p.access.group).filter(Boolean))].sort();
  }
  function draw() {
    const filters = [
      ['all','全部',()=>true],
      ['owned','我负责的',a=>a.owner===user.name]
    ];
    if (listing.canApply) filters.push(['joined','我加入的',a=>a.members.includes(user.name)]);
    if (user.admin) filters.push(['unassigned',listing.shared?'未设负责人':'待分配',a=>!a.owner]);
    if (!filters.some(f=>f[0]===tab)) tab = 'all';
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
      listing.shared?'还没有项目，点击「新建项目」开始。':'还没有项目。可以新建项目，或输入完整项目名申请加入。');
    $('join-requests').innerHTML = listing.pending.map(id =>
      '<div>等待审批 · '+esc(id)+' <button type="button" data-cancel="'+esc(id)+'">撤回申请</button></div>').join('');
  }
  function projects(data) {
    listing = data;
    $('join-project').hidden = user.admin || !data.canApply;
    $('project-hint').textContent = data.shared?'项目默认共享。负责人或管理员可在项目管理中改为仅成员可见。':
      '选择一个项目继续研究，或从新的业务问题开始。';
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
    const disabled = new Set(a.disabled || []);
    const choices = (a.ownerDisabled?'<option selected value="'+esc(a.owner)+'">'+esc(a.owner)+'（已禁用）</option>':'')+
      listing.users.map(n => '<option '+(a.owner===n?'selected':'')+'>'+esc(n)+'</option>').join('');
    const owner = user.admin ?
      '<label>项目负责人<select required name="owner"><option value="">选择负责人</option>'+choices+'</select></label>' :
      '<div>项目负责人　<strong>'+esc(a.owner)+'</strong></div>';
    const details = '<strong class="project-id">'+esc(p.id)+'</strong>'+owner+
      '<label>项目分组<input name="group" list="existing-groups" maxlength="32" value="'+esc(a.group)+'" placeholder="选择已有分组或输入新名称"></label>'+
      '<datalist id="existing-groups">'+labels().map(g=>'<option value="'+esc(g)+'"></option>').join('')+'</datalist>';
    const toggle=()=>{if(!listing.shared)return;
      const button=document.createElement('button');
      button.type='button';button.textContent=a.shared?'改为仅限成员':'改为全员共享';
      button.onclick=async()=>{
        if(!confirm(a.shared?'仅管理员、负责人及原指定成员可继续访问。未设负责人时由当前管理员负责。确认限制访问？':'全部已登录成员都将可以访问项目资料、对话与作品。确认共享？'))return;
        try{await change({action:'visibility',project:p.id,rev:a.rev,restricted:a.shared},'项目共享范围已更新');}
        catch(e){toast(e.message,true);}
      };
      dialog.querySelector('footer').prepend(button);
    };
    if (a.shared) {
      modal('项目管理',details+'<small>所有登录成员都可协作。分组仅用于筛选。</small>', '保存',
        data => change({action:'details',project:p.id,rev:a.rev,owner:data.get('owner') || a.owner,
          group:data.get('group').trim()},'项目信息已更新'));
      toggle();return;
    }
    const members = [...listing.users,...disabled].filter(n => !a.pending.includes(n)).map(n =>
      '<label><input type="checkbox" name="members" value="'+esc(n)+'" '+
      (a.members.includes(n)?'checked':'')+'>'+esc(n)+(disabled.has(n)?'（已禁用）':'')+'</label>').join('');
    const review = a.pending.map(n => '<label class="review">'+esc(n)+(disabled.has(n)?'（已禁用）':'')+
      '<select name="review-'+esc(n)+'"><option value="">暂不处理</option>'+
      (disabled.has(n)?'':'<option value="yes">同意加入</option>')+
      '<option value="no">拒绝</option></select></label>').join('');
    modal(a.owner?'管理项目':'分配项目',details+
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
    toggle();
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
  document.addEventListener('click', e => {
    const open = document.querySelector('.project-more[open]');
    if (open && !open.contains(e.target)) open.open = false;
  });
  $('proj-list').addEventListener('keydown', e => {
    const open = e.target.closest('.project-more[open]');
    if (open && e.key === 'Escape') {
      open.open = false;
      open.querySelector('summary').focus();
    }
  });
  $('proj-list').onclick = async e => {
    const target = e.target.closest('[data-delete-project]');
    if (target && user.admin) {
      const menu = target.closest('details');
      menu.open = false;
      menu.querySelector('summary').focus();
      const p = listing.projects.find(item => item.id === target.dataset.deleteProject);
      if (p && !dialog.open) confirmDelete(p);
      return;
    }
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
  async function members(id){
    const data=await api('projects');
    const target=data.projects.find(p=>p.id===id);
    if(!target?.access.manage)return toast(data.shared?'共享工作区，项目由管理员维护':'无成员管理权限',true);
    listing=data;
    manage(target);
  }
  window.GeoAccess = {start,members,ready:()=>!!user,request,check,projects,footer};
})();
