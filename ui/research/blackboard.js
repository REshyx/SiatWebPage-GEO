/* Stage-local blackboard. All changes still go through the revision-checked workspace queue. */
window.GeoBoard=({stage,read,send,go,answer,esc:e,short,tasks,selectNative})=>{
  let root,k,owner,seq=0,data,v,selected='',compare='',page='',filter='',busy=false,reply='',active=0;
  const fields={hypothesis:'待验证解释',counter:'反例与限制',action:'交付动作',owner:'责任岗位',accept:'验收与复测',stop:'停止条件'};
  const stages={adopt:'采用',reject:'退回',restore:'恢复候选',lock:'锁定',unlock:'解锁'};
  const id=x=>x?.slice(-6)||'—', ts=x=>new Date(x).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
  const tag=(t,c='')=>'<span class="bb-tag '+c+'">'+e(t)+'</span>';
  const btn=(a,t,z='',c='')=>'<button type="button" data-bb="'+a+'" data-key="'+e(z)+'" class="'+c+'">'+e(t)+'</button>';
  const row=(h,c='')=>'<div class="bb-row '+c+'">'+h+'</div>';
  const desc=t=>'<p class="bb-hint">'+e(t)+'</p>';
  const box=(title,h,c='')=>'<section class="bb-box '+c+'">'+(title?'<h3>'+e(title)+'</h3>':'')+h+'</section>';
  const pick=(name,title,opts,val)=>'<label>'+e(title)+'<select name="'+name+'">'+opts.map(([value,t])=>'<option value="'+e(value)+'" '+(val===value?'selected':'')+'>'+e(t)+'</option>').join('')+'</select></label>';
  const field=(name,title,val='',type='area')=>'<label>'+e(title)+(type==='area'?'<textarea rows="2" maxlength="500" name="'+name+'">'+e(val)+'</textarea>':'<input name="'+name+'" type="'+type+'" value="'+e(val)+'">')+'</label>';
  const get=name=>root.querySelector('[name="'+name+'"]')?.value.trim()||'';
  const all=m=>data.versions.filter(x=>x.module===m&&(!x.inputs?.business||!data.business||x.inputs.business===data.business)), ver=key=>data.versions.find(x=>x.id===key);
  const fmt=x=>x?'V'+(all(x.module).length-all(x.module).findIndex(y=>y.id===x.id))+' · '+id(x.id):'未建立';
  const head=m=>ver(data.heads[m]);
  const state=x=>x.stale?'依据变化':x.rejected?'已退回':x.state!=='已完成'?x.state:x.id===data.heads[x.module]?(x.legacy?'历史基版':'采用中'):x.legacy?'历史版':'候选';
  const pin=(m,key)=>btn('pin',(data.names[ver(key)?.module||m]||'线索')+' '+id(key),key,'bb-plain');
  const issue=x=>x?.impact?.map(t=>(data.names[t.module]||'引用')+' '+t.n+' 项有变化（'+t.units.join('、')+'）').join('，');
  const versions=m=>all(m).map(x=>[x.id,fmt(x)+' · '+state(x)+' · '+x.method]);
  const status=x=>tag(state(x),x.stale||x.rejected?'warn':x.id===data.heads[x.module]?'ok':'');
  const refs=x=>Object.entries(x.refs||{}).map(([m,key])=>pin(m,key)).join('')||tag('独立取证');
  const counts=obj=>Object.entries(obj||{}).map(([a,b])=>a+' '+b).join(' · ');
  function collab(s){
    const info=s.inquiry;if(!info)return '';
    const name=m=>info.modules[m]?.[0]||m;
    const active=info.teams?.at(-1);
    const last=info.runs?.find(r=>r.team&&!r.stale);
    if(!active&&!last)return '';
    const cards=active?.cards||last.coverage.map(c=>{
      const key=c.keys[0],n=last.notes.find(x=>x.key===key);
      return {...n,version:last.team.versions[key],status:last.team.review.includes(key)?'引用旧版':'已完成',read:c.seen,full:c.full.length,peers:Object.keys(c.peers||{})};
    });
    return box((active?'本轮协作':'最近协作')+' · '+id(active?.id||last.id),desc('组合研究按依赖共享已经完成的发现、反例和原答编号。下方单项研究有独立的版本记录。')+
      '<div class="bb-grid">'+cards.map(c=>box('',row('<b>'+e(name(c.key))+'</b>'+tag(c.status,c.finding?'ok':'')+tag(id(c.version)))+
      (c.waiting?.length?desc('等待 '+c.waiting.map(name).join('、')):desc(c.peers.length?'参考 '+c.peers.map(name).join('、'):'独立取证'))+
      (c.finding?'<details><summary>'+e('全文 '+c.full+' / '+c.read+' 份 · 展开发现与反例')+'</summary><p>'+e(c.finding)+'</p>'+desc(c.counter)+row(c.refs.map(code=>btn('answer',code,code,'bb-plain')).join(''))+'</details>':''))).join('')+'</div>'+
      (active?'':desc(last.synthesis?.finding||''))+row(btn('go','材料明细与单项刷新 →','inquiry','bb-on'),'end'));
  }
  function board(){
    const s=stage(), modules=Object.entries(data.names), list=Object.values(s.answers);
    const header='<div class="bb-hero"><div><small>GEO　/　研究协作</small><h2>'+e(s.brand)+' · 共享黑板</h2>'+desc('组合研究按依赖协作。切换采用版只提示受影响的引用，已交付报告保留原版。')+'</div><div class="bb-count"><b>'+list.filter(x=>x.kind==='collect').length+'</b> 份首答　<b>'+list.filter(x=>x.kind==='repeat').length+'</b> 份复测</div></div>';
    const grid=modules.map(([m,t],i)=>{
      const a=head(m), runs=all(m), x=runs[0], focus=a||x, n=runs.filter(u=>!u.rejected&&!u.legacy&&u.id!==a?.id&&!u.stale).length;
      return box('',row('<b><small>0'+(i+1)+'</small>　'+e(t)+'</b>'+(focus?status(focus):tag('尚未开始')),'between')+
        '<p>'+e(focus?.summary||'进入模块设置范围，按需启动。')+'</p>'+
        (a?desc('当前 '+fmt(a)+(data.locks[m]?' · 已锁定':'')+'　'+(n?n+' 份待看':'')):desc('未采用'))+
        (issue(focus)?'<div class="bb-warn">'+e(issue(focus))+'</div>':'')+
        row((a?btn('pin','查看当前版',a.id):'')+btn('go','进入研究 →',m,'bb-plain'),'end'));
    }).join('');
    return header+row([['','研究总览'],['posts','请求与分歧 · '+data.posts.length],['log','采用记录']].map(([z,t])=>btn('page',t,z,page===z?'bb-on':'')).join(''),'tabs')+
      (page==='posts'?messages():page==='log'?history():(collab(s)+'<div class="bb-grid">'+grid+'</div>'+desc('建议首次从品牌研究和提问洞察开始，随后核查 AI 召回。竞争与信源可独立研究，优化策略按需引用，专项研究处理未覆盖的问题。历史基版为接入时已有的完成版，未经人工确认。')));
  }
  function messages(){
    const isHub=k==='blackboard',list=data.posts.filter(x=>isHub||x.target===k||x.module===k).slice().reverse();
    const src=data.posts.find(x=>x.id===reply);
    return box('研究请求与人工意见',(!isHub?row(pick('kind','类型',['研究请求','反例','分歧','人工决定','发现','回复'].map(t=>[t,t]),src?'回复':'研究请求')+
        pick('target','交给',Object.entries(data.names),src?.module||'strategy')+field('code','原答编号（可选）',src?.code||'','text'))+
        (src?desc('回复 '+src.text):'')+field('post','内容')+row(btn('post','登记意见','','bb-on')+desc('仅传递线索，不触发采集或判读。')):'')+
        list.map(x=>'<div class="bb-entry">'+row(tag(x.kind)+e(data.names[x.module]+' → '+data.names[x.target])+'　'+e(ts(x.at))+
        (x.version?pin(x.module,x.version):'')+(x.code?btn('answer',x.code,x.code):'')+btn('reply','回复',x.id))+
        (x.parent?desc('回应 '+(data.posts.find(t=>t.id===x.parent)?.text||'')):'')+e(x.text)+'</div>').join('')+
        data.decisions.filter(x=>isHub||x.source===k||x.target===k).map(x=>'<div class="bb-entry">'+tag(x.status)+' '+e(x.text)+desc(x.reason)+'</div>').join('')+
        (!list.length?desc('暂无黑板留言。可从各项研究登记发现、请求、反例或分歧。'):''));
  }
  function history(){
    return box('版本操作记录',data.events.slice().reverse().filter(x=>k==='blackboard'||x.module===k).map(x=>row(tag(stages[x.op])+pin(x.module,x.version)+e(ts(x.at)+'　'+x.reason))).join('')||desc('尚无人工切换。'));
  }
  function sources(upgrade){
    const strategy=k==='strategy', preset=strategy?['brand','behavior','recall','roles','evidence']:[];
    let h=Object.entries(data.names).filter(([m])=>m!==k).map(([m,t])=>{
      const available=all(m).filter(x=>!x.stale&&!x.rejected&&['已完成','部分完成'].includes(x.state));
      if(!available.length)return '';
      return pick('ref-'+m,t,[['','不引用'],...available.map(x=>[x.id,fmt(x)+' · '+state(x)])],preset.includes(m)?data.heads[m]:'');
    }).join('');
    h='<div class="bb-grid">'+h+'</div>'+desc('引用保留版本号。历史基版表示接入前的研究，所选结论只作参考。');
    const posts=data.posts.slice().reverse().map(x=>'<label class="bb-check"><input type="checkbox" name="opinion" value="'+e(x.id)+'">'+e(x.kind+' · '+x.text)+'</label>').join('');
    if(posts)h+='<details><summary>选入意见或研究请求</summary>'+posts+'</details>';
    if(strategy){
      h+='<div class="bb-grid"><div id="bb-group"></div>'+pick('scene','业务场景',[['','全部适用范围'],...['开放选购','点名回答','其他未点名'].map(z=>[z,z])],v?.scope?.scene)+
        pick('modelFilter','平台',[['','全部平台'],...stage().models.map(m=>[short(m),short(m)])],v?.scope?.model)+'</div>';
    }else{
      h+=field('codes','取证编号 · 选 1 至 10 份原答，用空格分隔',v?.codes?.join(' ')||Object.keys(v?.facts||{}).filter(x=>/^E\d+$/.test(x)).slice(0,3).join(' '),'text')+
        '<details><summary>按题目挑选原答</summary><div class="bb-scroll">'+Object.values(stage().answers).sort((a,b)=>a.code.localeCompare(b.code,undefined,{numeric:true})).map(x=>row(btn('code',x.code,x.code)+e(short(x.model)+' · '+x.question))).join('')+'</div></details>';
    }
    h+=field('goal',strategy?'本轮目标与业务约束':'研判目标',v?.goal||(strategy?'按风险与证据设计可验证的优化试点':'独立复核所选原答，指出与既有判断的分歧及补证方法'))+
      row(pick('agent','判读模型',[['deepseek/deepseek-flash','DeepSeek Flash'],['qwen/qwen3.8-flash','千问 Flash']],v?.model)+
          (strategy?field('cap','调用上限 · 每 6 组一次','6','number'):'')+
          (strategy?btn('local','先复算 · 0 次'):'')+btn('agent',strategy?'生成实验候选版':'独立复核 · 1 次','','bb-on'));
    return box(strategy?'研究范围与版本引用':'升级研究 · 固定基版交叉研判',desc(strategy?'完整首答按情境与采集模式分组。同题复测另计，截断和排除题单列。每组最多选四条原答摘录供判读。':'保留原统计与原始判读，另存带原文摘录的研究结论。每份最多读取前 5000 字。')+h);
  }
  function timeline(){
    const running=['queued','running','paused'].includes(stage().status);
    const label={done:'完成',running:'执行中',queued:'待发',failed:'失败',blocked:'待补齐',unknown:'待对账',cancelled:'取消',skipped:'略过'};
    return box('执行过程',row(tag(data.gates[k]?'逐步确认':'连续执行','ok')+(!running?btn('gate',data.gates[k]?'改为连续执行':'下轮逐步确认'):'')+
      desc('逐步确认会在后续研究请求前暂停。在途请求先返回，再决定是否继续。'))+
      (data.tasks||[]).map(t=>row(tag(label[t.state]||t.state,t.state==='failed'?'warn':'')+e((tasks[t.kind]||t.kind)+' · '+short(t.model))+
        (t.kind==='strategyDesign'?tag('第 '+(t.offset+1)+'–'+Math.min(v.cards.length,t.offset+6)+' 组'):'')+e(t.error||'')+
        (t.usage?desc((t.usage.total_tokens||0)+' tokens'):'')+(t.codes||[]).map(c=>btn('answer',c,c)).join(''))).join(''))+
        (v?box('取证与引用',row(refs(v))+(v.codes||[]).map(c=>btn('answer',c,c)).join('')+desc(v.goal||v.summary)+
         (v.notes||[]).map(n=>desc(n.text||n.module+' · '+n.summary)).join('')):'');
  }
  function versionsPage(){
    if(!v)return history();
    const h=head(k), a=ver(v.id), own=h?.id===v.id, locked=data.locks[k];
    const actions=own?btn(locked?'unlock':'lock',locked?'解锁采用版':'锁定采用版'):a.rejected?btn('restore','恢复为候选'):
      ((!a.stale&&!locked&&['已完成','部分完成'].includes(a.state)?btn('adopt',v.legacy?'切换至此版本':'确认采用','','bb-on'):'')+btn('reject','退回'));
    const readable=t=>{
      if(!t)return '—';
      try{
        const obj=JSON.parse(t);
        if(k==='strategy'&&Array.isArray(obj))return [obj[0],...obj.slice(3)].join('　/　');
        if(k==='roles'&&Array.isArray(obj))return obj.map(x=>x.slice(0,4).join(' · ')).join('　/　')||'未识别竞争选项';
        if(k==='recall'&&obj.why)return [obj.why,obj.limit,obj.test].join('　/　');
      }catch{}
      return t;
    };
    const changed=(data.diffs||[]).map(x=>'<div class="bb-diff"><b>'+e(x.unit)+'</b><del>'+e(readable(x.before))+'</del><ins>'+e(readable(x.after))+'</ins></div>').join('');
    return box('复核与切换',row(status(a)+e(ts(v.at))+(v.parent?pin(k,v.parent):'')+refs(v))+
       desc(v.reason||v.summary)+(data.units?.length?'<details><summary>查看版本内容 · '+data.units.length+' 项</summary><div class="bb-scroll">'+data.units.map(u=>row((/^E\d+$/.test(u.key)?btn('answer',u.key,u.key):tag(u.key))+e(readable(u.value)))).join('')+'</div></details>':'')+(issue(a)?'<div class="bb-warn">'+e(issue(a))+'</div>':'')+
       (locked&&!own?desc('采用版已锁定。切回采用版解锁后才能切换。'):'')+
       row(field('reason','复核理由','','text')+actions)+
       (v.id.startsWith('board-')&&own?btn('report',v.cards?'带入研究组合 · 优先当前实验及另五组':'带入研究组合',v.id):'')+
       (all(k).length>1?row(pick('compare','对照基版',[['','选择对照版本'],...versions(k).filter(x=>x[0]!==v.id)],data.compare)+tag(data.diffs.length+' 项变化'))+
       '<div class="bb-scroll">'+changed+'</div>':''))+history();
  }
  function modulePage(){
    const x=v&&ver(v.id), a=head(k), recipe=data.recipe, strategy=k==='strategy';
    let h=box('',row(btn('go','共享黑板','blackboard','bb-plain')+tag(a?'采用 '+fmt(a)+(data.locks[k]?' · 已锁定':''):'尚未采用',a?'ok':'')+
      (v?pick('version','查看',versions(k),v.id)+status(x):'')+(recipe?btn('refresh','单项刷新 · '+recipe.calls+' 次'):'')+
      (strategy||v?btn('page',strategy?'设计实验':'升级研究','build','bb-on'):'')+
      '<div class="bb-tools">'+btn('page',data.gates[k]?'逐步确认中':'执行过程','trace')+btn('page','复核与版本','review')+btn('page','协作意见','posts')+(page?btn('page','收起',''):'')+'</div>',
      'bb-toolbar')+(v&&issue(x)?'<div class="bb-warn">'+e(issue(x))+'。仅在引用依据发生变化时复核。</div>':'')+
      (data.notice?desc(data.notice):''),'bb-top');
    if(page==='build'||(!v&&strategy&&!page))h+=sources();
    if(page==='trace')h+=timeline();
    if(page==='review')h+=versionsPage();
    if(page==='posts')h+=messages();
    if(v?.review)h+=box('独立研判 · '+v.method,'<strong>'+e(v.review.finding)+'</strong>'+row(btn('answer',v.review.code,v.review.code)+e(v.review.quote))+desc(v.review.counter)+desc(v.review.next));
    if(strategy&&v)h+=strategyPanel();
    return h;
  }

  function strategyPanel(){
    const cards=v.cards, card=cards[active]||cards[0], subset=cards.map((x,i)=>[x,i]).filter(([x])=>!filter||x.scene===filter);
    const total=cards.reduce((n,x)=>n+x.comparable,0),changes=cards.reduce((n,x)=>n+x.changes.length,0);
    const intro='<div class="bb-hero"><div><small>优化策略　/　'+e(fmt(ver(v.id)))+'</small><h2>哪些改变值得先验证？</h2>'+desc(v.summary)+'</div>'+
       '<div class="bb-count"><b>'+changes+'</b> / '+total+' 组可比复测角色变化</div></div>';
    const nav=row([['','全部'],...Array.from(new Set(cards.map(x=>x.scene))).map(z=>[z,z])].map(([z,t])=>btn('filter',t,z,filter===z?'bb-on':'')).join('')+
        (v.state==='部分完成'?btn('recheck','复核已存回包 · 0 次'):'')+tag('优先核查风险 → 开放机会 → 波动 → 说明'),'tabs');
    const menu='<div class="bb-list">'+subset.map(([x,i])=>'<button data-bb="card" data-key="'+i+'" class="'+(x===card?'chosen':'')+'"><b>'+e(x.title.split(' · ')[0])+'</b><span>'+e(x.scene+' / '+x.samples.length+' 份')+'</span>'+
        (x.impact.length?tag('待复核','warn'):tag(['核查风险','补足证据','对照验证','核实说明'][x.level],x.level===0?'warn':''))+'</button>').join('')+'</div>';
    const platforms=card.platforms.map(x=>{
      const bar=Object.entries(x.roles).map(([r,n])=>'<span class="bb-bar b'+(['明确推荐','候选','提及','承接点名','未提及','劝退'].indexOf(r)+1)+'" style="width:'+100*n/x.n+'%" title="'+e(r+' '+n)+'"></span>').join('');
      return '<div class="bb-platform"><b>'+e(x.model)+'</b><div><div class="bb-meter">'+bar+'</div>'+desc(counts(x.roles))+'</div><small>可判 '+x.valid+'/'+x.n+
        (v.refs.evidence?'<br>平台引用 '+x.cited+' · 检索候选 '+x.retrieved:'')+'</small></div>';
    }).join('');
    const sample=card.samples.map(x=>'<details class="bb-proof"><summary>'+e([x.code,x.model,x.role,x.question].join('　'))+'</summary>'+
      desc(x.excerpt)+row(tag(x.risk)+btn('answer','打开原答 '+x.code,x.code))+
      (x.alternatives||[]).map(y=>desc(y.name+' · '+y.role+'　'+y.quote)).join('')+
      (x.source?row(x.source.layers.map(y=>tag(y)).join(''))+x.source.checks.map(z=>'<div class="bb-entry">'+tag(z.level)+' '+e(z.subject+' · '+z.claim)+desc(z.quote+'　'+z.why)+
        (z.adoption?tag(z.adoption):'')+(/^https?:\/\//i.test(z.url)?'<a href="'+e(z.url)+'" rel="noopener noreferrer" target="_blank">核对原页 ↗</a>':'')+'</div>').join(''):'')+'</details>').join('');
    const recorded=(stage().journal||[]).find(x=>x.strategy===v.id&&x.experiment===active);
    const assign=recorded?desc('已登记行动 · '+recorded.owner+' · '+recorded.date):data.heads.strategy===v.id&&!card.impact.length&&!ver(v.id).stale?
        row(field('owner','执行人',card.owner,'text')+field('date','复核日期','','date')+btn('assign','登记优化行动','','bb-on')):desc('复核并采用有效版本后，可指定执行人和日期，登记到下方优化动作。');
    const form='<details><summary>修订此项并另存版本</summary>'+
        Object.entries(fields).map(([f,t])=>field('edit-'+f,t,card[f])).join('')+field('why','修订依据','','text')+btn('edit','保存为新候选版')+'</details>';
    const detail=box('',row(tag(card.scene)+tag(card.mode==='native'?'原问':card.mode)+tag(card.manual?'人工修订':card.refs?'Agent 研判':'程序建议','ok')+
          (card.impact.length?tag('待复核','warn'):'')+tag(card.group))+
        '<h2>'+e(card.title)+'</h2>'+desc(card.audience+'　/　'+card.condition)+desc('业务优先级 '+card.priority+' · '+card.common+'（客群与常见性待验证）')+
        card.signals.map(x=>desc(x.source+'　登记 '+x.n+' / '+x.total)).join('')+
        '<div class="bb-summary">'+e(card.baseline)+'</div>'+platforms+
        (card.rivals.length?desc('同答中明确入选的其他主体　'+card.rivals.map(([a,n])=>a+' '+n).join(' · ')):'')+
        (Object.keys(card.checks).length?desc('逐项原页核对　'+counts(card.checks)):'')+
        row(tag('可比复测 '+card.comparable)+card.changes.map(x=>btn('answer',x.model+' '+x.before+' → '+x.after+'　'+x.roles.join(' → '),x.after)).join(''))+
        (card.impact.length?'<div class="bb-warn">'+e(issue(card))+'</div>':'')+
        '<dl>'+Object.entries(fields).map(([f,t])=>'<dt>'+t+'</dt><dd>'+e(card[f])+'</dd>').join('')+'</dl>'+
        row(tag('依据')+(card.refs||card.examples).map(c=>btn('answer',c,c)).join(''))+
        (card.webRefs||[]).map(c=>desc(c+' · '+v.context.proof[c])).join('')+
        '<details><summary>查看全部 '+card.samples.length+' 份首答、对手与信源</summary>'+sample+'</details>'+
        form+assign,'bb-exp');
    return intro+nav+'<div class="bb-split">'+menu+detail+'</div>'+desc('分母仅含该组完整首答。'+(counts(v.skipped)||'')+'。平台引用与检索候选可重叠。网页核对仅支持具体表述，无法证明推荐原因。');
  }
  function groups(){
    const node=root.querySelector('#bb-group');
    if(node)node.innerHTML=pick('group','业务组',[['','全部业务组'],...(data.groups[get('ref-behavior')]||[])],v?.scope?.group);
  }
  function draw(){
    root.innerHTML=(k==='blackboard'?board():modulePage())+'<div class="bb-alert" role="alert"></div>';
    groups();
  }
  async function load(){
    const n=++seq;
    const result=await read({module:k,version:selected,compare});
    if(n!==seq||!root.isConnected)return;
    data=result.board;v=data.detail;
    if(!v?.cards?.[active]){active=0;filter=''}
    if(v?.native)selectNative(k,v.native);
    draw();
  }
  function fail(err){
    const el=root.querySelector('.bb-alert')||root;
    el.textContent=err.message;
    el.scrollIntoView({block:'nearest'});
  }
  async function submit(action,args,reset=false){
    if(busy)return;
    if(['queued','paused','running','unknown'].includes(stage().status))throw Error('请先处理在途任务。');
    busy=true;
    const last=selected;
    if(reset){selected=compare=filter='';active=0;page='';}
    try{
      if(!await send(action,args)){selected=last;return}
    }finally{busy=false}
  }
  function confirmCost(n,what){
    const s=stage(),left=s.callLimit-s.cells.filter(x=>!x.local&&x.attempt).length;
    return confirm(what+'\n仅生成本项候选或预演，不切换采用版。\n本次最多 '+n+' 次外部请求，本批次剩余约 '+left+' 次。');
  }
  async function act(a,z,el){
    const base={module:k,version:v?.id||''};
    if(a==='go'){selected='';return go(z)}
    if(a==='pin'){
      const x=ver(z);if(!x)throw Error('此项为外部线索，请在研究意见查看');
      if(x.module!==k){go(x.module)}
      return choose(z);
    }
    if(a==='page'){page=page===z?'':z;reply='';return draw()}
    if(a==='filter'){filter=z;active=Math.max(0,v.cards.findIndex(x=>!z||x.scene===z));return draw()}
    if(a==='card'){
      const top=el.parentElement.scrollTop;active=Number(z);draw();
      root.querySelector('.bb-list').scrollTop=top;
      root.querySelector('.bb-exp').scrollIntoView({block:'nearest'});return;
    }
    if(a==='report'){const focus=v?.cards?'P'+(active+1):'';go('inquiry');const pick=document.getElementById('st-iqReference');if(pick){pick.value=z;pick.dispatchEvent(new Event('change',{bubbles:true}));
        const group=document.getElementById('st-iqGroup'),strategy=document.getElementById('st-iqKstrategy');
        if(focus&&group)group.value=focus;
        if(focus&&strategy){strategy.checked=true;strategy.dispatchEvent(new Event('change',{bubbles:true}))}
        pick.scrollIntoView({block:'center'})}return}
    if(a==='code'){
      const box=root.querySelector('[name=codes]'),codes=get('codes').split(/[\s,，、]+/).filter(Boolean);
      box.value=(codes.includes(z)?codes.filter(x=>x!==z):codes.concat(z)).join(' ');return;
    }
    if(a==='answer'){
      if(el.nextElementSibling?.classList.contains('bb-raw')){el.nextElementSibling.remove();return}
      const text=(await answer(z)).text;
      el.insertAdjacentHTML('afterend','<pre class="bb-raw">'+e(text)+'</pre>');return;
    }
    if(a==='reply'){
      if(k==='blackboard'){const x=data.posts.find(p=>p.id===z);go(x.target)}
      reply=z;page='posts';if(data?.detail)draw();return;
    }
    if(a==='post')return submit('boardPost',{...base,parent:reply,kind:get('kind'),code:get('code'),target:get('target'),text:get('post')});
    if(a==='gate')return submit('boardGate',{module:k,hold:!data.gates[k]});
    if(Object.hasOwn(stages,a)){
      if(!get('reason'))throw Error('请填写复核理由');
      if(a==='adopt'&&!confirm('将 '+fmt(ver(v.id))+' 设为采用版？关联研究仅提示复核，历史报告保持原样。'))return;
      return submit('boardDecide',{...base,expectedHead:data.heads[k]||'',op:a,reason:get('reason')});
    }
    if(a==='refresh'){
      const {calls,info}=data.recipe;
      if(!confirmCost(calls,info))return;
      return submit(k==='strategy'?'strategyRun':'boardStudy',{...base,op:'refresh',calls,confirmed:true},true);
    }
    if(a==='edit')return submit('strategyEdit',{...base,index:active,reason:get('why'),fields:Object.fromEntries(Object.keys(fields).map(f=>[f,get('edit-'+f)]))},true);
    if(a==='assign')return submit('strategyAssign',{...base,index:active,owner:get('owner'),date:get('date')});
    if(a==='recheck')return submit('strategyRecheck',base,true);
    if(a==='local'||a==='agent'){
      const calls=a==='local'?0:k==='strategy'?Number(get('cap')):1;
      if(a==='agent'&&(!Number.isInteger(calls)||calls<1||calls>180))throw Error('请核对授权上限');
      const refs=Object.fromEntries(Object.keys(data.names).map(m=>[m,get('ref-'+m)]).filter(x=>x[1]));
      const posts=Array.from(root.querySelectorAll('[name=opinion]:checked'),el=>el.value);
      const args={...base,op:'upgrade',goal:get('goal'),refs,posts,calls,confirmed:true,model:get('agent')};
      if(k==='strategy')args.scope={scene:get('scene'),group:get('group'),model:get('modelFilter')};
      else args.codes=get('codes').split(/[\s,，、]+/).filter(Boolean);
      if(calls&&!confirmCost(calls,'将所选研究摘要与原答片段交给 '+short(args.model)+' 研判。'))return;
      return submit(k==='strategy'?'strategyRun':'boardStudy',args,true);
    }
  }
  async function choose(key){
    selected=key;compare=filter='';active=0;
    await load();
  }
  function mount(el,m){
    if(owner!==stage().id||k!==m){
      selected=compare=page=reply=filter='';active=0;v=data=null;owner=stage().id;
    }
    root=el;k=m;
    root.innerHTML=desc('正在读取本批次的研究与引用…');
    root.onclick=ev=>{const t=ev.target.closest('[data-bb]');if(t)act(t.dataset.bb,t.dataset.key,t).catch(fail)};
    root.onchange=ev=>{
      const t=ev.target;
      if(t.name==='version')choose(t.value).catch(fail);
      if(t.name==='compare'){compare=t.value;load().catch(fail)}
      if(t.name==='ref-behavior')groups();
    };
    load().catch(fail);
  }
  return {mount,reset(){selected=compare=filter='';active=0},follow(key){if(key&&key!==v?.native){selected=key;compare='';load().catch(fail)}}};
};
