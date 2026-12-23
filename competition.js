/* Competition is a separate versioned reading of first answers. */
window.GeoCompetition=({stage,read,plan,answer,send,prepare,offline=false})=>{
  let el,v,d,owner,seq=0,version='',page='rank',pick='',qid='',focus='',scope,model='',kind='',sort='count',pending=false;
  const e=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const btn=(action,label,val='',cls='')=>`<button type="button" data-co="${action}" data-val="${e(val)}" class="${cls}">${e(label)}</button>`;
  const opts=(pairs,sel)=>pairs.map(z=>{const [k,t]=Array.isArray(z)?z:[z,z];return `<option value="${e(k)}" ${k===sel?'selected':''}>${e(t)}</option>`}).join('');
  const menu=(k,l,pairs,sel)=>`<label>${e(l)}<select name="${k}">${opts(pairs,sel)}</select></label>`;
  const tag=t=>`<span class="co-tag">${e(t)}</span>`;
  const num=x=>new Set(x.map(r=>r.qid)).size;
  const good=x=>!x.truncated&&v.scopes.slice(0,3).includes(x.scope);
  const pool=()=>v.rows.filter(x=>x.scope===scope&&(!model||x.model===model));
  const narrow=()=>pool().filter(x=>!focus||x.group===focus);
  const legal=()=>!offline&&!v.stale&&!v.busy&&d.id!=='preview';
  const room=()=>stage().callLimit-(stage().cells||[]).filter(j=>!j.local&&(j.attempt||j.state==='queued')).length;
  const detail=(s,b)=>`<details><summary>${e(s)}</summary>${b}</details>`;
  const url=p=>/^https?:\/\//i.test(p.url)?`<a href="${e(p.url)}" target="_blank" rel="noopener noreferrer">${e(p.title||p.host||p.url)} ↗</a>`:'';
  function rank(rows){
    const map=new Map();
    for(const x of rows.filter(x=>good(x)&&x.read))for(const y of x.options){
      if(!y.rank||kind&&kind!==y.kind)continue;
      const n=y.canonical;
      if(!map.has(n))map.set(n,{name:n,count:0,rec:0,lead:0,first:0,absent:0,also:0,pairs:[]});
      const a=map.get(n);
      a.pairs.push({x,y});a.count++;a.lead+=+(y.rank===1);a.rec+=+v.roles.slice(0,2).includes(y.role);
      a.first+=+(y.role==='首推');a.absent+=+(x.valid&&x.targetRole==='未提及');a.also+=+(x.valid&&['候选','明确推荐'].includes(x.targetRole));
    }
    return [...map.values()].sort((a,b)=>b[sort]-a[sort]||b.count-a.count||b.rec-a.rec||b.first-a.first||a.name.localeCompare(b.name,'zh'));
  }
  function config(){
    if(offline)return '';
    const ids=ls=>ls.map(x=>[x.id,x.title+' · '+x.id.slice(-5)]);
    return `<details class="co-setup" ${d.id==='preview'?'open':''}><summary>新建研究与预算 · 剩余 ${room()} 次请求</summary>
      <div class="co-tools">${menu('recall','沿用召回版本',[['','独立选取材料'],...ids(v.recalls)],d.recall)}
      ${menu('demand','提问洞察',[['','按题目归组'],...ids(v.demands)],d.ref)}
      ${menu('web','品牌研究',[['','不引用'],...ids(v.sources)],d.web?.id)}</div>
      <p>选召回版本会沿用其情境、人群和品牌依据。独立研究从原始首答开始。手工版可逐答添加对手，模型版分批判读。新建和修订均保留旧版本。</p>
      <div class="co-tools">${btn('blank','建手工版 · 0 次')+btn('run','估算并确认判读','','co-go')}
      ${legal()&&v.calls?btn('resume','补读未判首答 · '+v.calls+' 次'):''}</div></details>`;
  }
  function intro(){
    const w=d.web,b=w?.summary,keys=[['品牌研究',w?.id],['提问洞察',d.ref],['AI 召回',d.recall]];
    const note=(w?.notes||[]).map(n=>`<p>${e(n.text)} <b>${e(n.next)}</b></p>`).join('');
    const hist=d.history.slice().reverse().map(t=>`<p>${e(t.actor)} · ${e(t.code)}　<b>${e(t.name)} ${e(t.before)} → ${e(t.after)}</b>　${e(t.why)}</p>`).join('');
    return `<div class="co-head"><div><small>竞争研究　 /　 ${e(d.brand)}　 ·　 ${num(v.rows)} 道题　${v.rows.length} 份首答</small>
      <h2>谁进入了推荐清单？</h2></div>${offline?tag('只读快照'):menu('version','研究版本',v.versions.map(x=>[x.id,x.at.slice(0,10)+' · '+x.id.slice(-6)+(x.stale?' · 历史':'')]),d.id)}</div>
      ${config()}
      ${v.stale?'<p class="co-alert">历史版本与当前材料不一致，仅展示存档摘录。请新建研究。</p>':''}
      ${v.busy?'<p>正在判读或读取页面，完成后可复核。</p>':''}
      ${v.jobs.filter(j=>j.error).map(j=>tag(j.error)).join('')}
      ${detail('查看依据与修订记录 · '+keys.map(([t,k])=>t+' '+(k?k.slice(-6):'独立')).join('  /  '),
      (b?`<b>${e(w.title)} · ${e(b.domains)} 个域名，读到 ${e(b.read)} 页</b>`+note:'')+
      '<p>人群来自题意归类，实际购买人群和需求频率仍待核实。目标品牌的角色沿用所选召回或已有判读。竞争修订只在本研究中生效。</p>'+hist)}
      <div class="co-tabs">${[['rank','推荐位置'],['scene','情境与人群'],['proof','优势核验 · '+allChecks().length],['raw','同题复核']].map(([k,t])=>btn('tab',t,k,page===k?'on':'')).join('')}</div>`;
  }
  function filters(){
    const items=v.scopes.slice(0,page==='raw'?5:3).map(k=>[k,k+' · '+v.rows.filter(x=>x.scope===k).length]);
    return `<div class="co-tools">${menu('scope','问题范围',items,scope)}
      ${page==='scene'?'':menu('group','业务与服务群体',[['','全部情境'],...Object.values(d.groups).filter(g=>pool().some(x=>x.group===g.id)).map(g=>[g.id,g.business+' · '+g.audience])],focus)}
      ${menu('model','回答平台',[['','全部平台'],...d.models],model)}
      ${page==='raw'?'':menu('kind','对手类型',[['','全部类型'],...v.kinds],kind)}
      ${page==='rank'?menu('sort','降序排列',[['count','入选'],['rec','明确建议'],['first','其中首推'],['lead','首现']],sort):''}
      ${btn('reset','重置')}</div>`;
  }
  function context(g){
    return g?`<div class="co-band"><b>${e(g.business)} · ${e(g.audience)}</b>　${e(g.condition)}　${tag(g.source||'题意归组')}</div>`:'';
  }
  function scene(){
    return '<p>按各组独立统计。点选情境查看对手、入选原句和目标品牌的表现。数字依次为入选和明确建议。</p><div class="co-scenes">'+Object.values(d.groups).map(g=>{
      const rows=pool().filter(x=>x.group===g.id);
      if(!rows.length)return '';
      const ls=rank(rows);
      return `<button type="button" data-co="scene" data-val="${e(g.id)}"><small>${e(g.id)}　${num(rows)} 题 · ${rows.filter(x=>x.read).length} / ${rows.length} 份已读</small><h3>${e(g.business)}</h3><p>${e(g.audience)}</p>
      ${ls.slice(0,3).map(a=>`<div><i style="width:${100*a.count/rows.length}%"></i><b>${e(a.name)}</b><strong>${a.count} / ${a.rec}</strong></div>`).join('')||'未识别到入选项'}
      <p>${e(g.condition)}</p></button>`;
    }).join('')+'</div>';
  }
  const dimensions=[
    ['价格与门槛',/价|预算|单件|套餐|实惠|便宜|收费|费用|储值|会员/],
    ['履约与便利',/送|物流|快递|到店|时效|网点|就近|下单|小程序|门店|加急|覆盖|小时|便利/],
    ['专业与工艺',/工艺|技术|专业|设备|精洗|湿洗|标准化|面料|真丝|羊绒|特洗|娇贵|高档|贵重/],
    ['服务保障',/售后|保障|赔付|风险|保险|保价|纠纷|兜底/],
    ['水源与成分',/水源|产地|矿物|矿泉|天然水|低钠|含量|产区|纯净|山泉/],
    ['口味与使用',/口感|味道|清淡|顺滑|甘甜|柔和|泡茶|清冽|清甜/],
    ['品牌与场合',/知名|认知|口碑|认可|连锁|体面|上档次|宴|礼|会议|包装|瓶型|瓶身|辨识|背书|东博会/]
  ];
  function signals(cur){
    const links=dimensions.map(([name,re])=>[name,cur.pairs.filter(({y})=>re.test(y.reason))])
      .filter(([,a])=>a.length).sort((a,b)=>b[1].length-a[1].length);
    if(!links.length)return '';
    return '<div class="co-signals"><small>回答理由中的常见条件 · 按摘要关键词匹配，可重叠</small><div>'+
      links.map(([name,a])=>btn('signal',name+' '+a.length,name)).join('')+
      btn('signal','全部')+'</div></div>';
  }
  function board(){
    const rows=narrow(),ls=rank(rows),n=rows.filter(x=>x.read&&good(x)).length;
    const cur=ls.find(a=>a.name===pick)||ls[0];pick=cur?.name||'';
    const m=[['原问',num(rows)],['已判首答',n+' / '+rows.length],['入选对手',ls.length],['含明确建议',new Set(ls.flatMap(a=>a.pairs.filter(({y})=>v.roles.slice(0,2).includes(y.role)).map(({x})=>x.code))).size+' 份']];
    return context(d.groups[focus])+`<div class="co-kpi">${m.map(([t,z])=>`<div>${t}<strong>${z}</strong></div>`).join('')}</div>
      <p>每份首答自动提取至多 4 个重点对手，按归并名去重。首现指入选对手中最先出现，深色为明确建议，含首推。并列首选记为建议。条形长度按已判首答数计算，同答可多选。</p>
      ${!n||!cur?'<p>当前范围没有可排序的对象。可切换条件或前往同题复核补录。</p>':`<div class="co-split"><div>
      <div class="co-line co-label"><span>入选对手</span><span>入选</span><span>首现</span><span>建议</span><span>首推</span></div>
      <div class="co-list">${ls.map(a=>`<button type="button" class="co-line ${cur===a?'active':''}" data-co="peer" data-val="${e(a.name)}"><span>${e(a.name)}<i style="width:${100*a.count/n}%"><em style="width:${100*a.rec/a.count}%"></em></i></span><b>${a.count}</b><span>${a.lead}</span><strong>${a.rec}</strong><span>${a.first}</span></button>`).join('')}</div></div>
      <section class="co-side"><h3>${e(cur.name)} <small>入选 ${cur.count} 份 · ${num(cur.pairs.map(p=>p.x))} 题</small></h3>
      <p>同答中，${e(d.brand)} 有 ${cur.absent} 份未提及，${cur.also} 份也进入候选或获推荐。共现关系无法证明替代原因。</p>
      ${signals(cur)}<div class="co-list">${cur.pairs.sort((a,b)=>v.roles.indexOf(a.y.role)-v.roles.indexOf(b.y.role)).map(({x,y})=>`<article data-reason="${e(y.reason)}">
      ${tag(y.role)} ${e(x.model)} · ${e(d.groups[x.group]?.business)} ${tag(y.kind)}
      <h4>${e(x.question)}</h4><b>${e(y.reason||'未说明')}</b>
      <blockquote>${e(y.quote)}</blockquote>${y.detail?detail('查看另一处原句','<blockquote>'+e(y.detail)+'</blockquote>'):''}
      ${y.check?btn('tab',y.check.verdict,'proof'):''} ${btn('open',x.code+' · 同题复核 →',x.code)}</article>`).join('')}</div></section></div>`}`;
  }
  function allChecks(){
    return v.rows.flatMap(x=>x.options.filter(y=>y.check).map(y=>({x,y,c:y.check,p:d.pages.find(p=>p.id===y.check.page)})));
  }
  function pageText(p){
    return `<p>${tag(p.status)} ${e(p.name)} · ${e(p.code)}　${url(p)}　${e(p.error)} ${e(p.at?.slice(0,10))}</p>`+
      (p.excerpt?`<blockquote>${e(p.excerpt)}\n${e(p.extra)}</blockquote>`:'');
  }
  function proof(){
    return `<p>全部情境 · 核验具体说法。外部补证由复核者另行提供。即使页面提到某个品牌，也须核对产品、地点、时间和比较条件。</p>
    ${allChecks().map(({x,y,c,p})=>`<article class="co-card"><div class="co-tools"><h3>${e(y.canonical)}　${tag(c.verdict)}</h3>${btn('open',x.code+' · 看原答',x.code)}</div>
    <p>${e(x.model)} · ${e(x.question)}</p>
    <div class="co-split"><div><small>回答中的说法</small><blockquote>${e(c.claim)}</blockquote></div>
    <div><small>${e(p.status)} · ${url(p)}</small><blockquote>${e(c.quote)}</blockquote></div></div>
    <b>${e(c.actor)}　</b>${e(c.reason)}</article>`).join('')||'<p>尚未核验。打开同题复核，选一项具体优势，逐句比对来源。</p>'}
    ${detail('页面记录 · '+d.pages.length+' 条，含读取失败 '+d.pages.filter(p=>p.status==='读取失败').length+' 条',d.pages.map(pageText).join('')||'暂无页面记录')}`;
  }
  const box=(k,label,n,value='')=>`<label>${label}<textarea name="${k}" maxlength="${n}" rows="2">${e(value)}</textarea></label>`;
  function form(x,y={},action='mark'){
    const name=y.name||'',pages=d.pages.filter(p=>p.code===x.code&&p.name===name&&p.excerpt);
    let content='',title='';
    if(action==='mark'){
      title=name?'修订角色':'补录对手';
      content=(!name?box('name','回答中的对手原名',45):'')+menu('role','角色',v.roles,y.role||'候选')+menu('kind','类型',v.kinds,y.kind)+box('quote','含原名的连续原句',220,y.quote);
    }else if(action==='alias'){
      title='归并名称';
      content=menu('alias','统一显示为',[...new Set(v.rows.flatMap(x=>x.options.map(y=>y.name)))].sort(),y.canonical)+'<p>影响本版全部同名对象。选回原名可解除该项归并。</p>';
    }else if(action==='check'){
      title='登记核验';
      content=pages.map(pageText).join('')+box('claim','回答中的具体说法，连续摘录',180,y.check?.claim)+
      menu('page','证据来源',[...pages.map(p=>[p.id,p.title||p.url]),['','另附公开来源']],y.check?.page)+
      '<div class="co-extra" '+(pages.length?'hidden':'')+'>'+box('external','补证网址',1400)+box('title','页面标题与日期',160)+'</div>'+
      box('evidence','从选定页面连续摘录至少 5 字',240)+menu('verdict','判断',v.proofs,y.check?.verdict);
    }else if(action==='fetch'){
      if(!x.links.length)return '';
      title='读取引用页 · 1 次';
      content=menu('index','本答来源',x.links.map(p=>[p.index,(p.bound?'回答引用':'关联链接')+' · '+(p.title||p.url)]))+box('keyword','页内关键词，可留空',50);
    }else{
      title='登记研究意见';
      content=menu('target','交给哪项研究参考',[['evidence','信源核验'],['behavior','提问洞察'],['special','专项研究'],['recall','AI 召回'],['brand','品牌研究']]);
    }
    return detail(title,`<div class="co-edit" data-code="${e(x.code)}" data-name="${e(name)}">${content}
      ${action==='fetch'?'':box('why','填写判断依据或待验证的问题',300)}
      ${btn(action,action==='review'?'仅登记意见':action==='fetch'?'确认读取预算':'另存修订','','co-go')}</div>`);
  }
  function raw(){
    const rows=narrow(),qs=[...new Map(rows.map(x=>[x.qid,x.question]))];
    if(!qs.some(([k])=>k===qid))qid=qs[0]?.[0];
    const list=rows.filter(x=>x.qid===qid);
    if(!list.length)return '<p>暂无对应首答。</p>';
    return menu('qid','选择一道原问',qs,qid)+context(d.groups[list[0].group])+`<p>共 ${list.length} 份首答。下列理由是对回答的概括，缺少来源核对时只作线索。</p>`+list.map(x=>{
      const edit=good(x)&&legal();
      return `<article class="co-card" id="co-${e(x.code)}"><h3>${e(x.code)} · ${e(x.model)}　${tag(d.brand+' · '+x.targetRole)}</h3>
      <p>${e(x.quote)} ${tag(x.truncated?'原答截断':!good(x)?'仅作背景':x.read?'已判读':'未判读') + (x.limited?tag('模型只读前 6000 字'):'')}</p>
      ${x.options.map(y=>`<div class="co-entry"><b>${e(y.name)}${y.name!==y.canonical?' → '+e(y.canonical):''}</b> ${tag(y.role)} ${tag(y.kind)}
      ${y.rank?'首现顺序 '+y.rank:''} · ${e(y.source)} ${y.flagged?tag('原判'+y.initial+' · 措辞复核'):''}
      <p>${e(y.reason)}</p><blockquote>${e(y.quote)}</blockquote>${y.detail?detail('查看另一处原句','<blockquote>'+e(y.detail)+'</blockquote>'):''}
      ${y.check?btn('tab',y.check.verdict+' · 看依据','proof'):''}
      ${edit?form(x,y)+form(x,y,'alias')+form(x,y,'fetch')+form(x,y,'check'):''}</div>`).join('')||'暂无竞争判读条目'}
      ${x.hints.length?'<p>召回中的其他线索 · '+e(x.hints.join('、'))+'</p>':''}
      ${edit?form(x)+form(x,{},'review'):''}
      ${x.links.length?detail('关联来源 · '+x.links.length,x.links.map(p=>'<p>'+url(p)+'</p>').join('')):''}
      ${v.stale?'':btn('answer','展开完整原答',x.code)}<pre hidden></pre></article>`;
    }).join('');
  }
  function draw(){
    if(page!=='raw'&&!v.scopes.slice(0,3).includes(scope))scope=v.scopes[0];
    if(focus&&!pool().some(x=>x.group===focus))focus='';
    el.innerHTML=intro()+(page==='proof'?'':filters())+
      ({rank:board,scene,proof,raw}[page])()+
      `<div class="co-foot">基于已采集的首答。未入选可能来自提取上限、别名差异或条件不符。统计不代表市场份额、真实需求量或平台内部决策依据。
      ${legal()&&v.rows.some(x=>x.read)?btn('prepare','带入组合研究 →')+btn('evidence','准备信源研究'):''}</div>`;
    sync();
  }
  function sync(){
    const r=el.querySelector('[name=recall]');
    if(r)for(const k of ['web','demand'])el.querySelector('[name='+k+']').disabled=!!r.value;
  }
  function reset(){scope=v.scopes[0];sort='count';model=focus=kind=pick=qid=''}
  async function act(b){
    const a=b.dataset.co,k=b.dataset.val,root=b.closest('.co-edit')||el;
    const val=n=>root.querySelector('[name='+n+']')?.value.trim()||'';
    if(a==='answer'){
      const p=b.nextElementSibling;p.hidden=!p.hidden;b.textContent=p.hidden?'展开完整原答':'收起原答';
      if(!p.hidden&&!p.textContent)p.textContent=(await answer(k)).text;
      return;
    }
    if(a==='signal'){
      const re=dimensions.find(([n])=>n===k)?.[1];
      el.querySelectorAll('[data-reason]').forEach(z=>z.hidden=!!re&&!re.test(z.dataset.reason));
      el.querySelectorAll('[data-co=signal]').forEach(z=>z.classList.toggle('on',z===b));
      el.querySelector('.co-side .co-list').scrollTop=0;
      return;
    }
    if(a==='reset')reset();
    else if(a==='peer')pick=k;
    else if(a==='tab'){page=k;if(k==='scene')focus=''}
    else if(a==='scene'){focus=k;page='rank';pick=''}
    else if(a==='open'){
      const x=v.rows.find(x=>x.code===k);scope=x.scope;qid=x.qid;page='raw';model='';focus=x.group;kind='';
    }else{
      if(offline||pending)return;
      const code=root.dataset.code,name=root.dataset.name||val('name'),why=val('why'),x=v.rows.find(x=>x.code===code);
      if(a==='prepare'||a==='evidence'){
        const g=page==='proof'?'':focus;
        return prepare(d.id,a==='prepare'?'roles':'evidence','核对'+(d.groups[g]?.business||'各情境')+'下的竞争位置、建议理由和可验证的条件。区分点名与开放选购，标出反例与证据缺口。',v.rows.some(x=>x.read&&x.group===g)?g:'');
      }
      let cmd='competeEdit',body={version:d.id,mode:a,code,name,why};
      if(a==='run'||a==='blank'||a==='resume'){
        const ref={recall:val('recall'),demand:val('demand'),web:val('web')};
        cmd=a==='resume'?'competeResume':'competeStudy';
        const p=a==='resume'?{calls:v.calls}:(await plan(ref)).plan;
        if(p.seen===0)throw Error('请先采集开放选购或比较题。');
        body={...ref,version:d.id,calls:a==='blank'?0:p.calls,confirmed:true};
        if(a==='blank'&&!confirm('建立手工版，覆盖 '+p.seen+' 份首答，包含 '+p.open+' 份开放选购。继续？'))return;
      }else if(a==='fetch'){
        cmd='competeVerify';body={version:d.id,calls:1,confirmed:true,slots:[{code,name,index:Number(val('index')),keyword:val('keyword')}]};
      }else{
        if(!why)throw Error('请先填写依据。');
        if(a==='review'){
          cmd='researchDecision';body={code,reason:why,text:'竞争 '+d.id.slice(-6)+' · '+x.question.slice(0,260),source:'roles',target:val('target'),status:'待核'};
        }
        if(a==='mark')Object.assign(body,{role:val('role'),kind:val('kind'),quote:val('quote')});
        if(a==='alias'){
          body.alias=val('alias');
          if(!confirm('将本版所有“'+name+'”归为“'+body.alias+'”，保留原始写法与旧版本。继续？'))return;
        }
        if(a==='check')Object.assign(body,{claim:val('claim'),page:val('page'),external:val('page')?'':val('external'),title:val('title'),evidence:val('evidence'),verdict:val('verdict')});
      }
      if(body.calls){
        if(body.calls>room())throw Error('需要 '+body.calls+' 次请求，当前余额 '+room()+' 次。可先手工复核。');
        if(!confirm('本次需要 '+body.calls+' 次'+(a==='fetch'?'页面读取':'模型判读')+'，剩余 '+room()+' 次。确认执行？'))return;
      }
      pending=true;
      try{
        const old=version;
        if(cmd!=='researchDecision')version='';
        if(!await send(cmd,body))version=old;
        else if(cmd==='researchDecision')alert('已登记研究意见。');
      }finally{pending=false}
      return;
    }
    const pos=el.querySelector('.co-list')?.scrollTop;
    draw();
    if(a==='peer'){
      if(pos)el.querySelector('.co-list').scrollTop=pos;
      if(el.clientWidth<=720)el.querySelector('.co-side').scrollIntoView({block:'start'});
    }
    if(a==='open')el.querySelector('#co-'+k)?.scrollIntoView({block:'start'});
    if(a==='scene'||a==='tab')el.querySelector('.co-tabs').scrollIntoView({block:'nearest'});
  }
  async function mount(root){
    const id=stage().id,token=++seq;
    el=root;
    if(owner!==id){version='';owner=id;d=null;page='rank'}
    try{
      const res=await read({version});
      if(token!==seq||!root.isConnected||id!==stage()?.id)return;
      v=res.desk;
      if(!d||(d.id!==v.study.id&&d.id!==v.study.parent)){reset();page='rank'}
      d=v.study;
      el.onclick=ev=>{const b=ev.target.closest('[data-co]');if(b){ev.stopPropagation();act(b).catch(err=>alert(err.message))}};
      el.onchange=ev=>{
        const {name:k,value:t}=ev.target;
        if(k==='version'){version=t;d=null;return mount(root)}
        if(k==='recall')return sync();
        if(k==='page'){ev.target.closest('.co-edit').querySelector('.co-extra').hidden=!!t;return}
        if(ev.target.closest('.co-edit'))return;
        if(k==='scope'){scope=t;focus=qid=''}
        else if(k==='model')model=t;
        else if(k==='group')focus=t;
        else if(k==='kind')kind=t;
        else if(k==='sort')sort=t;
        else if(k==='qid')qid=t;
        else return;
        pick='';draw();
      };
      draw();
    }catch(err){if(token===seq)root.textContent='竞争研究加载失败 · '+err.message}
  }
  return {mount};
};
