window.GeoDemand=({stage,read,send,answer,prepare,openStage,offline=false})=>{

  const e=t=>String(t??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
  const btn=(a,t,key='',cls='',off=false)=>`<button type="button" class="${cls}" data-dm="${a}" data-k="${e(key)}" ${off?'disabled':''}>${e(t)}</button>`;
  const op=(v,name,selected)=>`<option value="${e(v)}" ${selected?'selected':''}>${e(name)}</option>`;
  const select=(id,arr,v)=>`<select aria-label="${e(id)}" data-f="${id}">${arr.map(x=>Array.isArray(x)?op(x[0],x[1],x[0]===v):op(x,x,x===v)).join('')}</select>`;
  const input=(k,v,label,n=180)=>`<label>${e(label)}<input data-f="${k}" value="${e(v)}" maxlength="${n}"></label>`;
  const area=(k,v,label,n=300)=>`<label>${e(label)}<textarea rows="2" maxlength="${n}" data-f="${k}">${e(v)}</textarea></label>`;
  const hint=t=>`<small>${e(t)}</small>`;
  const label=t=>`<span class="dm-tag">${e(t)}</span>`;
  const time=t=>new Date(t).toLocaleString('zh-CN',{hour12:false});
  const model=m=>({deepseek:'DeepSeek',qwen:'千问',ark:'豆包'})[m.split('/')[0]]||m;
  let root,v,d,suggestion,owner='',version='',section='map',gid='',seq=0,basket=new Map(),models=[],ark='',title='',drafts={},pending=false;
  const find=(k,at=root)=>at.querySelector('[data-f="'+k+'"]');
  const val=(k,at)=>find(k,at)?.value.trim()||'';
  const group=id=>v.groups.find(x=>x.id===id);
  const question=id=>d.rows.find(q=>q.id===id);
  const saved=()=>d.id!=='preview'&&!v.stale&&v.state!=='分析中';
  const groups=()=>v.groups.map(x=>[x.id,x.id+' · '+x.business]);
  const go=(id='')=>{gid=id||gid;section='map';draw();root.querySelector('.dm-detail')?.scrollIntoView({block:'nearest'})};
  function panel(){
    const src=d.reference;
    return `<details class="dm-pane" ${!saved()?'open':''}><summary>${src?'依据 · '+e(src.title):'独立研究 · 未引用品牌调查'}　${offline?'查看研究范围':'调整业务与研究依据'}</summary>
    ${src?`<p>${hint('引用版本 '+src.id.slice(-6)+'　'+time(src.at)+' · 只作待核线索')}</p>${(src.notes||[]).map(n=>`<p>${label(n.refs.join(' '))} ${e(n.text)}</p>`).join('')}${e(src.decision?.text)}`:''}
    ${offline?`<p>${e(d.business)}</p>`:`<div class="dm-form">
      ${area('goal',d.goal,'研究问题',500)}${area('business',d.business||stage().brief,'业务范围与服务群体 · 可写待验证假设',900)}
      <label>研究依据${select('reference',[['','独立研究'],...v.sources.map(x=>[x.id,x.title+' · '+x.id.slice(-5)])],src?.id)}</label>
      ${hint('用当前题库、首答覆盖和登记样本重新研究。模型可读脱敏问题、样本统计、部分未关联原话与所选品牌线索。不会发起采集。')}
      <div class="dm-row">${btn('save','保存程序统计 · 0 次')}${btn('study','分析客群与缺口 · 2 次','','dm-primary',stage().mode!=='live'||v.state==='分析中')}</div></div>`}
      ${d.history.map(x=>hint(time(x.at)+' '+x.group+' '+x.qid+' '+x.reason)).join('')}
      ${v.jobs.map(j=>hint((j.kind==='demandMap'?'客群分组':'缺口复核')+' · '+j.state+' '+(j.error||'')+(j.usage?' · '+j.usage.total_tokens+' tokens':''))).join('')}
    </details>`;
  }
  function metrics(){
    const cnt=fn=>d.rows.filter(fn).length;
    const stat=(n,t)=>`<div><b>${e(n)}</b><span>${e(t)}</span></div>`;
    return `<div class="dm-top"><div class="dm-row"><b>${e(d.brand)}　/　需求与决策</b>
      ${offline?hint('离线 · '+time(d.at)):select('version',v.versions.length?v.versions.map((x,i)=>[x.id,'V'+(v.versions.length-i)+' · '+time(x.at)+' · '+x.state+(x.stale?' · 旧依据':'')]):[['','题库预览']],d.id)}</div>
      <h2>${e(d.goal||'哪些人会在什么条件下提问？')}</h2>
      <div class="dm-stats">${stat(v.groups.length,'业务情境')+stat(cnt(q=>q.selected)+' / '+d.rows.length,'入选 / 候选题')+stat(v.groups.reduce((n,x)=>n+x.valid,0),'有效首答')+stat(v.groups.reduce((n,x)=>n+x.missing,0),'缺答席位')+stat(v.frames.length?v.frames.length+' 组':'未知','登记样本频度')}</div></div>
      ${v.stale?'<p class="dm-warn">原问、业务或记录有变化。此版保留历史，重新保存后可引用和移交。</p>':''}
      ${v.refreshable&&!offline?btn('refresh','沿用分组，更新样本频数 · 0 次','','dm-primary'):''}
      ${v.state==='部分完成'?'<p class="dm-warn">部分判读失败。请核对程序分组和任务记录。</p>':''}
      ${panel()}
      <div class="dm-nav">${[['map','业务与人群'],['sample','问题常见性'],['plan','补题与复采 '+basket.size],['link','采集回看 '+v.links.length]].map(([k,t])=>btn('nav',t,k,section===k?'on':'')).join('')}</div>`;
  }
  function evidence(code,t,sid=''){
    return btn('answer',t,sid+'|'+code,'dm-code');
  }
  function row(q){
    const observations=v.frames.map(f=>{
      const n=d.records.reduce((n,x)=>n+(x.qid===q.id&&x.kind===f.kind&&x.source===f.source?x.count:0),0);
      return n?hint(f.kind+' · '+f.source+'　'+n+' / '+f.total+' 次，占该来源 '+(100*n/f.total).toFixed(1)+'%'):'';
    }).join('');
    const warning=d.checks.find(x=>x.qid===q.id);
    return `<div class="dm-question"><div class="dm-row"><b>${e(q.id)}　${e(q.text)}</b>
       ${btn('add',basket.has('q/'+q.id)?'已选 · 移除':q.selected?'＋ 复采':'＋ 采集','q/'+q.id,'',!saved())}</div>
       ${hint([q.origin,q.named?'点名':'未点名',q.use,q.selected?'入选':'候选',q.manual].filter(Boolean).join(' · '))}
       ${observations}${warning?`<p class="dm-warn">需复核　${e(warning.why)}</p>`:''}
       <div class="dm-row">${d.models.map(m=>q.answers[m]?evidence(q.answers[m],m+' '+q.answers[m]):hint(m+(q.selected?' 缺答':' 未选'))).join('')}</div>
       ${offline||!saved()?'':`<details><summary>调整归组或用途</summary><div class="dm-form">${select('move',groups(),q.group)}${select('use',v.uses,q.use)}${input('reason','','改判依据',240)}${btn('move','另存修订版',q.id)}</div></details>`}
    </div>`;
  }
  function map(){
    const g=group(gid)||v.groups[0];
    if(!g)return '<p>还没有业务分组。可先填写业务范围，运行客群分析或从提问页导入问题。</p>';
    gid=g.id;
    const max=Math.max(1,...v.groups.map(x=>x.ids.length));
    const counts={};
    d.rows.forEach(x=>counts[x.origin]=(counts[x.origin]||0)+1);
    return `<p>${hint(Object.entries(counts).map(([k,n])=>k+' '+n+' 题').join('　')+'　条长表示题数，深色段为未点名开放选择。分组数和优先级均不能说明需求频率。')}</p>
    <div class="dm-grid"><div class="dm-list">${v.groups.map(x=>`<button data-dm="group" data-k="${x.id}" class="${x.id===gid?'on':''}" aria-pressed="${x.id===gid}"><span>${e(x.business)}</span><b>${x.ids.length}</b>
    <i style="width:${100*x.ids.length/max}%"><i style="width:${100*x.open/Math.max(1,x.ids.length)}%"></i></i></button>`).join('')}</div>
    <div class="dm-detail"><div class="dm-row">${label(g.id+'　'+g.source)}${label('业务优先级 · '+g.priority)}${label(g.level)}</div>
    <h3>${e(g.business)}</h3><dl>${[['服务对象',g.audience],['提问契机',g.trigger],['选择条件',g.condition],['判断依据',g.reason]].map(([k,x])=>`<dt>${k}</dt><dd>${e(x||'待核')}</dd>`).join('')}</dl>
    ${v.frames.length?btn('nav','分来源看记录','sample'):hint('没有可用的频次记录，暂按情境假设处理。')}
    ${offline||!saved()?'':`<details><summary>修订业务判断</summary><div class="dm-form">${input('task',g.business,'业务决策',80)}${input('people',g.audience,'服务对象',90)}${input('trigger',g.trigger,'提问契机',240)}${input('condition',g.condition,'选择条件')}<label>情境判断${select('level',v.levels,g.level)}</label><label>业务优先级${select('priority',v.priorities,g.priority)}</label>${area('reason','','判断依据',240)}${btn('revise','另存修订版')}</div></details>
    <div class="dm-row">${btn('prepare','带入 AI 召回研究','recall')+btn('prepare','带入信源研究','evidence')}</div>`}
    <h4>原问与首答　${g.complete} / ${g.selected} 题已收齐 · ${g.open} 道开放题</h4>
    ${g.ids.map(id=>row(question(id))).join('')||hint('尚无原题，可自行补题')}
    ${btn('nav','查看补题与复采 →','plan')}
    </div></div>`;
  }
  function samples(){
    const rows=d.records.filter(x=>(!drafts.from||x.date>=drafts.from)&&(!drafts.to||x.date<=drafts.to));
    const sources=new Map();
    for(const x of rows){
      const k=x.kind+' · '+x.source;
      if(!sources.has(k))sources.set(k,[]);
      sources.get(k).push(x);
    }
    const stats=[...sources].map(([k,list])=>{
      const dates=list.map(x=>x.date).sort(),n=list.reduce((n,x)=>n+x.count,0);
      let other=0;
      const counts=new Map();
      list.forEach(x=>{
        const q=question(x.qid);
        if(!q)other+=x.count;
        else counts.set(q.group,(counts.get(q.group)||0)+x.count);
      });
      return `<div class="dm-pane"><b>${e(k)}</b>${hint(dates[0]+' 至 '+dates.at(-1)+'　登记 '+n+' 次 · 未关联 '+other+' 次')}
      ${[...counts].sort((a,b)=>b[1]-a[1]).map(([key,m])=>`<div class="dm-row">${btn('group',group(key).business,key)}<span>${m} / ${n}　${(100*m/n).toFixed(1)}%</span></div>`).join('')}</div>`;
    }).join('');
    const current=v.liveRecords;
    return `<div class="dm-pane"><h3>同一来源里，哪些问题反复出现？</h3>
    <p>按记录类型、来源与日期分别计算。分母保留未关联记录，同一咨询可能被多个渠道登记。样本占比仅适用于该批登记，不能当作全网搜索量。</p>
    <div class="dm-row"><label>起始 <input type="date" data-f="from" value="${drafts.from||''}"></label><label>截至 <input type="date" data-f="to" value="${drafts.to||''}"></label>${btn('filter','筛选此版')}</div>
    ${stats||'<p class="dm-warn">该范围内无登记样本，常见程度未知。建议按日期导入客服、站内搜索或门店咨询，保留相同来源的完整样本。</p>'}
    <details><summary>公开联想 · ${d.public.length} 条，仅用于找线索</summary>${d.public.map(x=>hint(x.source+' · '+x.text)).join('')}</details>
    </div>
    ${offline?'':`<div class="dm-pane dm-form"><h3>登记脱敏咨询</h3>
      ${hint('每行按 日期 | 来源 | 次数 | 原话 | 原题编号 填写，可粘贴制表符分列。题号选填。同来源、同日、同原话请先合并。日期用 YYYY-MM-DD。')}
      <textarea rows="4" data-f="log" placeholder="日期 | 来源 | 次数 | 已去除个人信息的原话 | S01"></textarea>
      ${btn('log','登记原话 · 不调用模型')}
      <h4>当前登记 · ${current.length} 条</h4>${hint('原话唯一匹配时自动关联。登记和改绑后请重新保存统计，历史版本不变。关联登记使用登记日。')}
      ${current.map(x=>`<div class="dm-question">${hint(x.kind+' · '+x.date+' · '+x.source+' · '+x.count+' 次 · '+x.via)}${e(x.text)}
      <div class="dm-row">${select('bind',[['','待关联'],...stage().pool.map(q=>[q.id,q.id+' '+q.text])],x.qid)}${btn('bind','保存关联',x.id)}</div></div>`).join('')}
    </div>`}`;
  }
  function source(id){return id.startsWith('p/')?d.proposals.find(x=>x.id===id.slice(2)):question(id.slice(2))}
  function plan(){
    const all=v.groups.flatMap(g=>g.ids.map(id=>question(id))).filter(x=>!x.selected||d.models.some(k=>!x.answers[k]));
    return `<div class="dm-pane"><h3>补足选择条件</h3>${hint('建议由模型推演。对照相邻题，确认新增条件有用再勾选。原题可从业务分组加入。')}
    ${d.proposals.map(q=>`<div class="dm-question"><div class="dm-row"><b>${e(q.text)}</b>${btn('add',basket.has('p/'+q.id)?'已选 · 移除':'＋ 选入','p/'+q.id,'',!saved())}</div>
       <p>${label(q.group+' · '+group(q.group).business)} ${e(q.why)}</p>
       ${q.near?hint('相邻题 '+q.near+'　'+question(q.near).text):''}</div>`).join('')||hint('当前无模型补题，可自拟或选取原问。')}
    <details><summary>未入选或有缺答 · ${all.length} 题</summary>${all.map(row).join('')}</details>
    <details><summary>待复核 · ${d.checks.length} 项</summary>${d.checks.map(x=>row(question(x.qid))).join('')}</details></div>
    <div class="dm-pane"><h3>诊断题单 · ${basket.size} 题</h3>
    ${hint('可以改写、删除和补充。平台共用这份题单。只发最终题面，客户资料、品牌判断和补题理由留在研究中。')}
    ${[...basket].map(([k,q])=>`<div class="dm-question dm-form" data-item="${e(k)}">
      ${k==='manual'?(q.recall?hint('来自召回研究 '+q.recall.slice(-6)+' · '+group(q.group).business):select('manual',groups(),q.group)):hint('来自 '+k.slice(2)+' · '+source(k).text)}
      ${area('text',q.text,'最终题面',200)}${input('why',q.why,'选题理由',300)}${btn('remove','移除',k)}</div>`).join('')}
    <div class="dm-row">${btn('manual','＋ 自拟一题','','',basket.has('manual')||!saved()||!v.groups.length)}
    ${stage().models.map(m=>`<label><input type="checkbox" data-model="${e(m)}" ${models.includes(m)?'checked':''}> ${e(model(m))}</label>`).join('')}</div>
    ${models.some(m=>m.startsWith('ark/'))?select('ark',[['ai_search','豆包助手联网'],['web_search','豆包原搜索']],ark):''}
    ${input('title',title,'诊断项目名称',100)}
    <div class="dm-row"><b>预计采集 ${basket.size} × ${models.length} ＝ ${basket.size*models.length} 次</b>
    ${btn('send',offline?'离线预演 · 不提交':'移交独立题单 · 0 次','','dm-primary',offline||!saved()||!basket.size||!models.length)}</div>
    ${hint('移交后在采集页另行确认。不会改动原题单。'+(!saved()?'请先保存当前统计或重新研究。':''))}</div>`;
  }
  function links(){
    return v.links.map(x=>`<div class="dm-pane"><div class="dm-row"><h3>${e(x.name)}</h3>
      ${offline?'':btn('stage',x.started?'进入补采证据':'查看并确认采集',x.batch||x.stage)}</div>
      ${hint(time(x.at)+' · 依据 '+x.version.slice(-6)+' · '+x.status+' · 有效首答 '+x.answers.length+' / '+x.calls)}
      ${x.questions.map(q=>`<p>${hint(q.sourceText?'原建议 / 原问　'+q.sourceText:'自拟补题')}<b>${e(q.id+'　'+q.text)}</b></p><p>${e(q.why)}</p>
      ${x.answers.filter(a=>a.qid===q.id).map(a=>`<div class="dm-question">${evidence(a.code,a.model+' · '+a.code,x.batch||x.stage)} ${hint('引用记录 '+a.refs+' 条 · 回答节选，未经企业核实')}<p>${e(a.preview)}…</p></div>`).join('')}`).join('')}</div>`).join('')||'<p>尚未移交诊断题单。移交后可在这里回看独立采集进度与原文。</p>';
  }
  function draw(){
    root.innerHTML=metrics()+({map,sample:samples,plan,link:links})[section]();
    for(const k of ['goal','business','reference','log'])if(find(k)&&drafts[k]!=null)find(k).value=drafts[k];
  }
  async function mount(el){
    root=el;
    const id=stage().id,token=++seq;
    if(id!==owner){owner=id;version='';gid='';section='map';d=null}
    if(suggestion?.owner===id)version=suggestion.ref;
    el.innerHTML=hint('正在核对题库与回答…');
    try{
      const res=await read({version});
      if(token!==seq||!el.isConnected||stage()?.id!==id)return;
      v=res.desk;
      if(v.study.id!==d?.id){
        basket.clear();drafts={};models=stage().models.slice();title='提问洞察 · '+stage().brand+'诊断补采';
        ark=stage().manifests.at(-1)?.arkSearch||'ai_search';
      }
      d=v.study;
      if(suggestion?.owner===id&&suggestion.ref===d.id){
        section='plan';basket.set('manual',suggestion);suggestion=null;
        setTimeout(()=>el.querySelector('[data-item="manual"]')?.scrollIntoView({block:'center'}),0);
      }
      el.onclick=event=>{
        const b=event.target.closest('[data-dm]');
        if(b){event.stopPropagation();action(b).catch(err=>alert(err.message))}
      };
      el.oninput=event=>{
        const t=event.target,k=t.dataset.f,box=t.closest('[data-item]');
        if(['goal','business','reference','log'].includes(k))drafts[k]=t.value;
        if(box)basket.get(box.dataset.item)[k==='manual'?'group':k]=t.value;
        if(k==='title')title=t.value;
        if(k==='ark')ark=t.value;
      };
      el.onchange=event=>{
        const t=event.target;
        if(t.dataset.f==='version'){
          if(basket.size&&!confirm('切换版本会清空未移交选题，继续吗？')){t.value=d.id;return}
          version=t.value;gid='';section='map';mount(el);
        }
        if(t.dataset.model){models=[...el.querySelectorAll('[data-model]:checked')].map(x=>x.dataset.model);draw()}
      };
      draw();
    }catch(err){if(token===seq)el.textContent='加载失败 · '+err.message}
  }
  async function action(b){
    if(pending)return;
    const {dm:a,k}=b.dataset;
    const form=b.closest('.dm-form'),field=x=>val(x,form);
    if(a==='nav'){section=k;draw();return}
    if(a==='group')return go(k);
    if(a==='answer'){
      const [sid,code]=k.split('|');
      const old=b.parentElement.querySelector('pre');
      if(old){old.remove();if(old.dataset.code===code)return}
      const pre=document.createElement('pre');pre.dataset.code=code;pre.textContent='读取首答…';b.parentElement.append(pre);
      pre.textContent=(await answer(code,sid)).text;return;
    }
    if(a==='filter'){drafts={...drafts,from:val('from'),to:val('to')};draw();return}
    if(a==='manual'||a==='remove'||a==='add'){
      const id=a==='manual'?'manual':k;
      if(basket.has(id))basket.delete(id);
      else{
        const q=id==='manual'?{group:gid||v.groups[0].id,text:'',why:''}:source(id);
        basket.set(id,{source:id,group:q.group,text:q.text,why:q.why??'核对原问在不同平台的回答'});
      }
      draw();return;
    }
    if(offline)return;
    if(a==='stage')return openStage(k,v.links.find(x=>(x.batch||x.stage)===k).started?'answer':'sample');
    if(a==='prepare'){
      const g=group(gid);
      return prepare(d.id,k,g.business+' · '+g.audience+'。请独立复核 '+g.ids.join('、')+'，重点看'+g.condition,gid);
    }
    let cmd,args,target='';
    if(a==='refresh'){cmd='demandRefresh';args={version:d.id}}
    else if(a==='save'||a==='study'){
      if(a==='study'&&!confirm('按当前范围执行两次模型判读，是否继续？'))return;
      cmd='demandStudy';args={goal:val('goal'),business:val('business'),reference:val('reference'),calls:a==='save'?0:2,confirmed:true};
    }else if(a==='move'||a==='revise'){
      cmd='demandRevise';args={version:d.id,reason:field('reason'),...(a==='move'?{qid:k,group:field('move'),use:field('use')}:{group:gid,business:field('task'),audience:field('people'),trigger:field('trigger'),condition:field('condition'),level:field('level'),priority:field('priority')})};
      if(!args.reason)throw Error('请填写调整依据');
    }else if(a==='log'){
      cmd='demandLog';args={rows:val('log').split(/\r?\n/).filter(Boolean).map((s,i)=>{
        const fields=s.split(s.includes('\t')?'\t':'|').map(x=>x.trim());
        if(fields.length<4||fields.length>5)throw Error('请核对第 '+(i+1)+' 行的分列');
        const [date,source,n,text,qid='']=fields;return {date,source,count:Number(n),text,qid};
      })};
    }else if(a==='bind'){
      cmd='demandBind';args={id:k,qid:val('bind',b.parentElement)};
    }else if(a==='send'){
      cmd='demandHandoff';args={title,version:d.id,items:[...basket.values()].map(({source,group,text,why,recall})=>({source,group,text,why,recall})),expected:models.length*basket.size,models,arkSearch:ark};target='sample';
      if(args.items.some(x=>!x.text.trim()||!x.why.trim()))throw Error('请填写题面和选题依据');
    }else return;
    if(basket.size&&a!=='send'&&!confirm('更新研究会清空未移交选题，继续吗？'))return;
    pending=true;
    try{version='';if(await send(cmd,args,target)){basket.clear();if(a==='log'){delete drafts.log;if(find('log'))find('log').value=''}}}finally{pending=false}
  }
  return {mount,suggest(ref,group,text,why,recall){
    if(stage().id===owner&&basket.size&&(ref!==d?.id||basket.has('manual'))&&!confirm('已有未移交题面，确认切换到这条验证题？'))return false;
    suggestion={source:'manual',owner:stage().id,ref,group,text,why,recall};return true;
  }};
};
