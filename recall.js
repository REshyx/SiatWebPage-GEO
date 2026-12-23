window.GeoRecall=({stage,read,answer,send,prepare,propose,offline=false})=>{
  const e=x=>String(x??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
  const tag=t=>`<small>${e(t)}</small>`;
  const sel=(k,a,v,label)=>`<label>${e(label)}<select data-rf="${k}">${a.map(x=>{
    const [key,t]=Array.isArray(x)?x:[x,x];return `<option value="${e(key)}" ${key===v?'selected':''}>${e(t)}</option>`;
  }).join('')}</select></label>`;
  const btn=(a,t,k='',cls='',off=false)=>`<button type="button" data-rc="${a}" data-id="${e(k)}" class="${cls}" ${off?'disabled':''}>${e(t)}</button>`;
  const area=(k,t,val='',max=240)=>`<label>${e(t)}<textarea data-rf="${k}" maxlength="${max}" rows="2">${e(val)}</textarea></label>`;
  const fmt=t=>new Date(t).toLocaleString('zh-CN',{hour12:false});
  const colors={'明确推荐':'yes','候选':'maybe','提及':'seen','承接点名':'seen','未提及':'no','劝退':'avoid','主体待核':'warn','待复核':'warn'};
  const badge=x=>`<span class="rc-badge ${colors[x.role]}">${e(x.role)}</span>`;
  let el,d,v,rows,seq=0,owner='',version='',scope='',model='',filter='',qid='',search='',tab='compare',pending=false,form={},incoming=null,expand=false;
  const val=(k,root=el)=>root.querySelector('[data-rf="'+k+'"]')?.value.trim()||'';
  const ready=()=>!offline&&d.id!=='preview'&&!v.stale&&!v.busy;
  const first=()=>rows.filter(x=>x.kind==='collect'&&!x.truncated);
  const risk=x=>x.risk!=='未标疑点'&&x.risk!=='已核无误';
  const variants=x=>rows.filter(y=>y.parent===x.code&&y.kind==='repeat');
  const same=(x,y)=>x.valid&&y.valid&&y.comparable;
  const usable=(a,t)=>t?a.filter(t).length:a.length;
  const count=(a,k)=>usable(a,x=>x.role===k);
  function setup(){
    const room=stage().callLimit-(stage().cells||[]).filter(j=>!j.local&&(j.attempt||j.state==='queued')).length;
    const menu=list=>[['','独立分析'],...list.map(x=>[x.id,x.title+' · '+x.id.slice(-5)])];
    return `<details class="rc-pane" data-config ${expand||d.id==='preview'||v.stale?'open':''}><summary>研究依据　${e(d.ref?'提问洞察 '+d.ref.slice(-5):'原题主题')}　/　${e(d.web?'品牌调查 '+d.web.id.slice(-5):'无品牌调查')}　${offline?'查看品牌线索':'调整或重跑'}</summary>
      ${d.web?`<p>${e(d.web.title)}</p>${(d.web.notes||[]).map(n=>`<p>${tag(n.refs.join(' · '))} ${e(n.text)}</p>`).join('')}`:''}
      ${offline?'':`<div class="rc-form">
      ${sel('web',menu(v.sources),form.web,'品牌线索')+sel('ref',menu(v.demands),form.ref,'提问和客群分组')}
      ${area('focus','研究问题',form.focus,500)}
      <div class="rc-flex">${btn('local','程序统计 · 0 次','', '',v.busy)}
      ${ready()?btn('resume','复用已通过的判读 · '+v.resumeCalls+' 次','','rc-main',room<v.resumeCalls)+btn('explain','只更新解释 · 1 次','','',room<1):''}
      ${btn('study','全量判读 · '+v.fullCalls+' 次','','',room<v.fullCalls||v.busy||!first().length)}</div>
      ${tag('委托剩余 '+Math.max(0,room)+' 次。逐答独立判读，单份最多读取前 6000 字，再结合选定资料解释场景。复用时只补未通过校验的编号并更新解释。更换依据时按新题组重新划分。')}
      </div>`}
      ${tag('逐答判读仅供此研究使用，不覆盖原始记录。点名后未复述品牌的直接回答记为承接点名。疑点不等于事实错误。')}
      ${d.history.map(h=>`<p>${e(h.code+' · '+h.prior.join(' / ')+' → '+h.after.join(' / ')+' · '+h.why)}</p>`).join('')}
      ${v.jobs.filter(j=>j.error).map(x=>tag(x.kind+' '+x.error)).join('')}
    </details>`;
  }
  function intro(){
    const stat=(t,n,a)=>`<div><strong>${n}</strong><span>${t}</span>${tag(a)}</div>`;
    const a=v.totals['开放选购'],b=v.totals['点名回答'],all=v.total;
    return `<div class="rc-hero"><div class="rc-flex"><b>${e(d.brand)}　/　AI 召回研究</b>
     ${offline?tag(fmt(d.at)):sel('version',v.versions.length?v.versions.map((x,i)=>[x.id,'V'+(v.versions.length-i)+' · '+fmt(x.at)+(x.stale?' · 历史':'')]):[['preview','统计预览']],d.id,'')}</div>
     <h2>${e(d.focus||'哪些决策条件下，品牌会进入 AI 的选择清单？')}</h2>
     <div class="rc-metrics">${stat('开放选购 · 全名出现',a.full+' / '+a.total,a.questions+' 题 · '+a.missing+' 份角色待核')}
     ${stat('开放选购 · 候选',a.valid?a.candidate:'—','可判定 '+a.valid+' 份')}
     ${stat('开放选购 · 明确推荐',a.valid?a.recommended:'—','只计明确建议选择')}
     ${stat('点名回答 · 全名出现',b.full+' / '+b.total,'不能计入自然推荐')}
     ${stat('有疑点或已核有误',all.risks,'已核有误 '+all.errors+' 份')}</div>
     </div>
     <p>${tag('全委托 '+all.questions+' 道原问 · '+all.total+' 份完整首答 · '+all.valid+' 份角色可判定 · '+rows.filter(x=>x.truncated&&x.kind==='collect').length+' 份截断另列。题量不代表人群规模。')}</p>
     ${v.busy?`<p class="rc-alert">正在判读，已完成 ${v.jobs.filter(x=>x.state==='done').length} / ${v.jobs.length} 项。当前为中间结果。</p>`:''}
     ${v.stale?'<p class="rc-alert">历史版本仅保留原判读，原始依据已变化，请重新研究。</p>':''}
     ${v.jobs.some(j=>j.error)?'<p class="rc-alert">部分任务失败，可复用成功部分继续研究。</p>':''}
     ${setup()}`;
  }
  function scopes(){
    return `<div class="rc-tabs">${[['compare','场景对照'],['risk','误解与待核'],['repeat','复测变化']].map(([k,t])=>btn('tab',t,k,k===tab?'rc-main':'')).join('')}</div>
    <div class="rc-controls">${sel('scope',[['','所有题型'],...v.scopes.map(k=>[k,k+' · '+v.totals[k].total])],scope,'提问条件')}
      ${sel('model',[['','全部平台'],...d.models],model,'平台')}
      ${sel('filter',[['','全部结果'],...(tab==='risk'?['角色待核',...v.risks.slice(1)]:tab==='repeat'?['角色变化','角色一致','不可比']:v.roles)],filter,'筛选')}
      <label>搜原问或编号<input data-rf="search" value="${e(search)}" placeholder="例如 S06"></label>${btn('search','查找')+btn('reset','重置')}</div>`;
  }
  function visible(){
    return first().filter(x=>{
      if(scope&&scope!==x.scope||model&&model!==x.model)return false;
      const pairs=variants(x);
      if(search&&![x.question,x.qid,x.code,...pairs.map(y=>y.code),d.groups[x.group].business,d.groups[x.group].audience].some(t=>t?.toLowerCase().includes(search.toLowerCase())))return false;
      if(tab==='risk')return filter?(filter==='角色待核'?!x.valid:x.risk===filter):risk(x)||!x.valid;
      if(tab==='repeat')return pairs.some(y=>!filter||filter===(!same(x,y)?'不可比':x.role===y.role?'角色一致':'角色变化'));
      return !filter||x.role===filter;
    });
  }
  function strip(a){
    return `<span class="rc-strip">${Object.keys(colors).map(k=>`<i class="${colors[k]}" style="width:${100*count(a,k)/Math.max(1,a.length)}%"></i>`).join('')}</span>`;
  }
  function overview(a){
    const models=d.models.filter(m=>!model||m===model);
    const matched=a.flatMap(x=>variants(x).map(y=>[x,y]));
    const intent=tab==='repeat'?`<p>关联复测 ${matched.length} 份，可比且可判定 ${matched.filter(([x,y])=>same(x,y)).length} 份，其中角色变化 ${matched.filter(([x,y])=>same(x,y)&&x.role!==y.role).length} 份。复测单独计算。</p>`:
      tab==='risk'?'<p>名单包含身份、范围、断言或角色疑点，单份可能重合。需用有效资料核定，不能按缺少引用判错。</p>':
      '<p>以下为筛选后的首答。点选题号查看同题所有平台及原文。情境解释取自本组完整样本。</p>';
    return `<div class="rc-pane">${intent}<div class="rc-key">${[['yes','推荐'],['maybe','候选'],['seen','提及或承接'],['no','未提及'],['avoid','劝退'],['warn','待核']].map(([c,t])=>`<span><i class="${c}"></i>${t}</span>`).join('')}</div>
    ${models.map(m=>{const z=a.filter(x=>x.model===m);return `<div class="rc-platform"><b>${e(m)}</b>${strip(z)}${tag(z.length+' 份　推荐 '+count(z,'明确推荐')+' · 候选 '+count(z,'候选')+' · 未提及 '+count(z,'未提及'))}</div>`}).join('')}</div>`;
  }
  function matrix(a){
    return `<div class="rc-pane rc-matrix" style="--columns:${Math.max(1,d.models.length)}"><div class="rc-head"><b>业务情境 / 原问</b>${d.models.map(m=>`<small>${e(m)}</small>`).join('')}</div>
     ${Object.entries(d.groups).map(([id,g])=>{
       const group=a.filter(x=>x.group===id);
       if(!group.length)return '';
       return `<h4>${e(g.business)}　${tag(group.length+' 答')}</h4>${[...new Set(group.map(x=>x.qid))].map(k=>{
        const sub=group.filter(x=>x.qid===k);
        return `<button data-rc="qid" data-id="${e(k)}" class="${qid===k?'rc-selected':''}"><span>${e(k+'　'+sub[0].question)}</span>
        ${d.models.map(m=>{const x=sub.find(y=>y.model===m);return x?`<span class="rc-dot ${colors[x.role]}" title="${e(x.code+' · '+x.role+' · '+x.risk)}">${e(({'明确推荐':'推荐','承接点名':'承接','主体待核':'主体','待复核':'待核'}[x.role]||x.role)+(risk(x)?'·':''))}</span>`:'<span>—</span>'}).join('')}</button>`;
       }).join('')}`;
     }).join('')}
     ${tag('· 表示有疑点或已核有误　— 表示未命中筛选或缺答')}</div>`;
  }
  function edit(x){
    if(!ready())return '';
    return `<details><summary>复核角色、风险或转交研究</summary><div class="rc-form">
      ${sel('role',v.roles,x.role,'原答角色')+sel('risk',v.risks,x.risk,'风险判断')+area('quote','连续原文 · 推荐须包含品牌及建议选择的措辞',x.quote,220)+area('proof','核定有误或无误时填写可复查依据',x.proof)}
      ${area('why','修订或转交理由')}
      ${btn('revise','另存判读版本',x.code)}
      ${x.kind==='collect'?sel('target',[['brand','品牌研究'],['behavior','提问洞察'],['evidence','信源研究'],['roles','竞争研究'],['special','专项研究']],'evidence','转交方向')+btn('review','登记为待核意见',x.code):''}
      ${tag('修订仅在新版本生效，清除该组旧解释。转交只登记意见，不执行分析。')}</div></details>`;
  }
  function card(x,base){
    const state=base?(!x.comparable?'采集条件不同':!same(base,x)?'角色待核':x.role===base.role?'角色一致':base.role+' → '+x.role):'';
    return `<section class="rc-answer"><div class="rc-flex"><b>${e(x.model+'　'+x.code)}</b>${badge(x)}${risk(x)||x.risk==='已核无误'?`<span class="rc-flag">${e(x.risk)}</span>`:''}</div>
      ${tag((base?'复测 · '+state:'首答')+'　'+x.source+' · '+(x.full?'写出全名':'未写全名')+' · 定位引用 '+x.cited+' 条')}
      ${x.quote?`<blockquote>${e(x.quote)}</blockquote>`:''}
      <p>${e(x.why||'缺少判读依据')}</p>
      ${x.rejected?tag('未通过引文或角色校验，仅供人工复核。'):''}
      ${x.other?.length?tag('同答出现　'+x.other.join('、')):''}
      ${x.proof?tag('核定依据　'+x.proof):''}
      ${(x.checks||[]).map(c=>tag(c.name+' · '+c.result+' · '+c.reason)).join('')}
      ${!v.stale?btn('read','展开 / 收起原答',x.code):''}
      ${edit(x)}</section>`;
  }
  function detail(a){
    const x=a.find(x=>x.qid===qid),g=d.groups[x.group],n=d.notes[x.group];
    const current=first().filter(y=>y.qid===qid);
    const alt=[...new Set(first().filter(y=>y.group===x.group&&y.scope==='开放选购'&&y.role==='未提及').flatMap(y=>y.other||[]))].slice(0,7);
    const repeat=n&&rows.find(y=>y.question.trim()===n.test.trim())?.qid;
    const linked=v.demands.some(y=>y.id===d.ref);
    return `<div class="rc-pane rc-detail"><div class="rc-flex"><b>${e(g.business)}</b>${tag('群体假设 · '+g.audience)}</div>
    <p>${e(g.condition||'选择条件待核')}</p>
    ${n?`<div class="rc-insight"><b>本组解释假设</b>
     <p>${e(n.why)}</p>${tag('边界　'+n.limit)}
     <div class="rc-flex">${n.refs.map(k=>btn('ref',k,k)).join('')}</div>
     ${n.links.map(k=>`<details><summary>品牌线索 ${e(k)}</summary>${e(d.web?.proof?.[k])}</details>`).join('')}
     ${n.test?'<p>'+e(n.repeatQid||repeat?'复采原题 '+(n.repeatQid||repeat):'验证题')+'　'+e(n.test)+'</p>':''}
     ${ready()&&linked&&n.test?btn('propose',repeat||n.repeatQid?'带回提问洞察，复采或改写':'带回提问洞察，编辑验证题',x.group):''}
     </div>`:tag('暂无有效组解释，可复用判读并更新解释。')}
    ${alt.length?tag('本组开放题缺席时出现的其他对象　'+alt.join('、')):''}
    ${ready()?`<div class="rc-flex">${btn('prepare','带入研究组合',x.group)+btn('evidence','交给信源研究',x.group)}</div>`:''}
    <h3>${e(qid+'　'+x.question)}</h3>
    ${tag([x.scope,x.task,x.origin,x.named?'点名':'未点名'].join(' · '))}
    ${ready()?`<details><summary>调整本题统计范围</summary><div class="rc-form">
    ${sel('rescope',v.scopes.filter(k=>k==='排除对照'||(k==='点名回答')===x.named),x.scope,'本题所有平台与复测')+area('why','口径调整依据')+btn('rescope','预览后另存版本',x.code)}</div></details>`:''}
    ${current.sort((a,b)=>d.models.indexOf(a.model)-d.models.indexOf(b.model)).map(y=>card(y)+variants(y).map(z=>`<details ${tab==='repeat'?'open':''}><summary>复测　${e(z.code)} · ${same(y,z)?e(y.role+' → '+z.role):'不可比或待核'}</summary>${card(z,y)}</details>`).join('')).join('')}</div>`;
  }
  function draw(){
    const a=visible();
    if(!a.some(x=>x.qid===qid))qid=a[0]?.qid||'';
    el.innerHTML=intro()+scopes()+overview(a)+(a.length?`<div class="rc-layout">${matrix(a)}${detail(a)}</div>`:'<p class="rc-pane">当前筛选没有匹配的完整首答。请调整条件或检查采集记录。</p>')+
      `<details class="rc-pane"><summary>统计范围、截断和复测规则</summary>开放选购只统计未点名、要求选择的题，排除单纯询价、操作、售后和排除条件。混合建议按该引文的适用条件阅读。未复述全名仍可能承接点名。推荐与候选互斥，角色待核不作为缺席。复测须与原始首答的问题、平台、接口、模式和搜索状态一致，并且双方角色均可判定。定位引用只能证明存在引用，不能证明具体说法。${tag('截断编号 '+(rows.filter(x=>x.truncated).map(x=>x.code).join('、')||'无'))}</details>`;
  }
  function reset(){tab='compare';model=filter=search=qid='';scope=v.totals['开放选购'].total?'开放选购':''}
  function jump(id){
    const x=rows.find(x=>x.code===id);
    reset();scope='';qid=x.qid;draw();
    el.querySelector('[data-rc=read][data-id="'+CSS.escape(id)+'"]')?.closest('section')?.scrollIntoView({block:'center'});
  }
  async function act(b){
    if(pending)return;
    const a=b.dataset.rc,k=b.dataset.id;
    if(a==='reset'){reset();draw();return}
    if(a==='tab'){reset();tab=k;scope='';draw();return}
    if(a==='search'){search=val('search');draw();return}
    if(a==='ref')return jump(k);
    if(a==='qid'){
      const box=el.querySelector('.rc-matrix'),scroll=box.scrollTop;
      qid=k;draw();el.querySelector('.rc-matrix').scrollTop=scroll;
      el.querySelector('.rc-detail').scrollIntoView({block:'start'});return;
    }
    if(a==='read'){
      const old=b.nextElementSibling;
      if(old?.tagName==='PRE'){old.remove();return}
      const p=document.createElement('pre');b.after(p);p.textContent='读取中…';
      p.textContent=(await answer(k)).text;return;
    }
    if(!ready()&&!['study','local'].includes(a)||offline)return;
    const g=d.groups[k],n=d.notes[k];
    if(a==='propose')return propose(d.ref,k,n.test,'召回 '+d.id.slice(-6)+' · '+n.refs.join('、')+' · '+n.limit,d.id);
    if(a==='prepare'||a==='evidence')return prepare(d.id,a==='prepare'?'recall':'evidence',g.business+' · '+g.audience+'。复核 '+(n?.refs||[]).join('、')+'，核对选择条件、替代对象和反证。',k);
    const f=b.closest('.rc-form'),field=id=>val(id,f),x=rows.find(y=>y.code===k);
    let cmd,body;
    if(['study','local','resume','explain'].includes(a)){
      const calls=a==='local'?0:a==='explain'?1:a==='resume'?v.resumeCalls:v.fullCalls;
      if(calls&&!confirm('本次将执行 '+calls+' 次模型请求，另存一版研究。继续吗？'))return;
      cmd=['resume','explain'].includes(a)?'recallResume':'recallStudy';
      body={version:d.id,summaryOnly:a==='explain',web:field('web'),demand:field('ref'),focus:field('focus'),calls,confirmed:true};
    }else{
      const why=field('why');
      if(!why)throw Error('请填写判断或调整依据');
      if(a==='review'){
        cmd='researchDecision';body={code:k,reason:why,text:'召回 '+d.id.slice(-6)+' · '+x.role+' / '+x.risk+' · '+x.question.slice(0,260),source:'recall',target:field('target'),status:'待核'};
      }else{
        cmd='recallRevise';body={version:d.id,code:k,why};
        if(a==='rescope'){
          body.scope=field('rescope');
          const before=v.totals['开放选购'].total,after=before+first().filter(y=>y.qid===x.qid).length*(Number(body.scope==='开放选购')-Number(x.scope==='开放选购'));
          if(!confirm(x.qid+'　'+x.scope+' → '+body.scope+'。开放选购首答 '+before+' → '+after+' 份，另存一版？'))return;
        }else Object.assign(body,{role:field('role'),risk:field('risk'),quote:field('quote'),proof:field('proof')});
      }
    }
    pending=true;
    try{
      version=cmd==='researchDecision'?version:'';expand=false;
      if(await send(cmd,body)&&cmd==='researchDecision')alert('已登记，可在研究意见中回看。');
    }finally{pending=false}
  }
  async function mount(root){
    el=root;const token=++seq,s=stage();
    if(owner!==s.id){owner=s.id;d=null;version='';expand=false}
    root.innerHTML=tag('正在整理原答与复测…');
    try{
      const res=await read({version});
      if(token!==seq||stage()?.id!==s.id||!root.isConnected)return;
      v=res.desk;
      if(!d||v.study.id!==d.id){
        if(!d||v.study.parent!==d.id)reset();
        form={ref:v.study.ref,web:v.study.web?.id||'',focus:v.study.focus};
      }
      d=v.study;rows=v.rows;
      if(incoming){
        form.ref=incoming.ref;form.focus=incoming.focus;expand=d.ref!==form.ref;
        if(!expand){reset();scope='';qid=first().find(x=>x.group===incoming.group)?.qid||''}
        incoming=null;
      }
      root.onclick=ev=>{const b=ev.target.closest('[data-rc]');if(b){ev.stopPropagation();act(b).catch(err=>alert(err.message))}};
      root.onchange=ev=>{
        const k=ev.target.dataset.rf,t=ev.target.value;
        if(k==='version'){version=t;d=null;expand=false;return mount(root)}
        if(['web','ref'].includes(k)){form[k]=t;return}
        if(!['scope','model','filter'].includes(k))return;
        if(k==='scope')scope=t;if(k==='model')model=t;if(k==='filter')filter=t;
        draw();
      };
      root.oninput=ev=>{if(ev.target.dataset.rf==='focus')form.focus=ev.target.value};
      root.onkeydown=ev=>{if(ev.key==='Enter'&&ev.target.dataset.rf==='search'){search=ev.target.value.trim();draw()}};
      root.addEventListener('toggle',ev=>{if(ev.target.matches('[data-config]')&&root.contains(ev.target))expand=ev.target.open},true);
      draw();
    }catch(err){if(token===seq)root.textContent='加载失败 · '+err.message}
  }
  return {mount,fromDemand(ref,group,focus){version='';incoming={ref,group,focus}}};
};
