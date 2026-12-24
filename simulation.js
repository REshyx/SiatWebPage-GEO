/* A recipe is local until confirmed. Preview and save share the server allocator. */
window.Simulation53=function({stage,simulations,openPlan,command,request,path,e,short,card,bar,note,label,btn,opt,box,dialog,redraw,openAnswer,thinkingOptions}){
  const $=id=>document.getElementById(id);
  const B=(a,t,v='',cls='')=>'<button type="button" data-sim="'+a+'" data-v="'+e(v)+'" class="'+cls+'">'+e(t)+'</button>';
  const tick=(t,on,attrs)=>'<label class="sim-check"><input type="checkbox" '+(on?'checked ':'')+attrs+'>'+e(t)+'</label>';
  const inp=(k,t,n,max=160,min=0)=>'<label>'+e(t)+'<input type="number" data-cfg="'+k+'" min="'+min+'" max="'+max+'" value="'+n+'"></label>';
  const menu=(k,t,html)=>'<label>'+t+'<select data-cfg="'+k+'">'+html+'</select></label>';
  const uniq=a=>[...new Set(a)];
  const toggle=(a,k)=>a.includes(k)?a.filter(x=>x!==k):[...a,k];
  const cp=x=>JSON.parse(JSON.stringify(x));
  let s,c,plan,seq=0,timer,err='',key='',dirty=false,focus='',filter='',compare=-1,waiting=false;
  const latest=()=>simulations(s).at(-1);
  const versions=()=>[s.simPrevious,...simulations(s)].filter(Boolean);
  const old=()=>versions().at(compare);
  const frozen=()=>!!latest()?.started||!!Object.keys(s.answers).length;
  const text=k=>{
    const prefix=s.simPrefix||'H';
    return (k.startsWith(prefix)?c.added[+k.slice(prefix.length)-1]?.text:'')||
      s.raw.find(x=>x.id===k)?.text||s.pool.find(x=>x.id===k)?.text||k;
  };
  const group=k=>c.groups.find(g=>g.id===k);
  const titles=['需求与权重','独立出题','去重与选题','查漏补题'];
  const rows=()=>plan?.rows||[];
  const active=()=>s?.id===stage()?.id&&s?.rev===stage()?.rev&&!!$('sim53');
  const names=a=>a.length?a.join('、'):'无';
  function sync(){
    const t=stage();
    if(!t?.simDefaults||!t.pool.length||t.mode!=='live'||t.questionSkill&&!t.questionSkill.review)return false;
    const id=t.id+':'+t.rev;
    s=t;
    if(key!==id){
      key=id;c=cp(s.simDefaults);dirty=false;focus=filter=err='';compare=-1;plan=null;waiting=false;
      queue();
    }
    return true;
  }
  function queue(){
    clearTimeout(timer);
    const stamp=++seq;
    plan=null;err='';waiting=true;
    timer=setTimeout(async()=>{
      const current=s;
      try{
        const data=await request(path('commands'),{action:'simPreview',rev:current.rev,
          key:'preview-'+Date.now()+'-'+stamp,config:c});
        if(stamp!==seq)return;
        plan=data.plan;
      }catch(ex){if(stamp===seq)err=ex.message;}
      if(stamp===seq){waiting=false;update();}
    },180);
  }
  function change(full=false){
    dirty=true;queue();
    if(full)redraw();else update();
  }
  function update(){
    if(!active())return;
    for(const el of document.querySelectorAll('#sim53 [data-metric]'))el.textContent=metric(+el.dataset.metric);
    if($('sim-result'))$('sim-result').innerHTML=result();
    if($('sim-summary'))$('sim-summary').innerHTML=summary();
    if($('sim-gaps'))$('sim-gaps').innerHTML=gaps();
    if($('sim-count'))$('sim-count').textContent=covered();
    if($('sim-items'))$('sim-items').innerHTML=items();
  }
  const covered=()=>plan?plan.coverage.filter(x=>x.selected.length).length+' / '+c.targets.length+' 项覆盖':'待核对';
  function metric(i){
    const t=c.targets[i],n=t.ids.filter(k=>!c.excluded.includes(k)).length;
    return (plan?.coverage[i]?.selected.length??'–')+' / '+n;
  }
  function summary(){
    const prev=old()?.rows||[], has=prev.length>0;
    const delta=(a,b)=>a.filter(x=>!b.some(y=>y.text===x.text)).map(x=>x.id);
    const plus=delta(rows(),prev),minus=delta(prev,rows());
    const diff=plan&&has?(plus.length||minus.length?'新增 '+names(plus)+'　移出 '+names(minus):'入选题目未变'):'';
    return '<div class="sim-state"><div><b>'+e(err|| (waiting?'正在核算题单…':covered()+'　·　'+rows().length+' 题　·　预计 '+(plan?.calls||0)+' 次首答'))+'</b>'+
      '<small>'+e((dirty?'草稿未保存':'沿用当前参数')+'　'+(diff||'重算不调用模型，保存后另行授权采集'))+'</small></div><div class="q-flex">'+
      B('version','版本对比')+(dirty?B('reset','撤销调整'):'')+(plan?B('save',frozen()?'另存并预演':latest()?.simulationHash===plan.simulationHash?(s.mission?.state==='sample'?'回工作台确认':'查看采集题单'):'保存并预演','','q-primary'):'')+'</div></div>';
  }
  function weights(){
    const ref=s.simChecks||s.questionSkill?.review?.checks||[];
    return card(bar('研究优先级',B('newTarget','＋ 观察目标')+B('equal','等权补缺'))+
      note('拖动滑杆调整诊断题。每覆盖一个新目标，计入一次对应权重。0 分不优先，必测至少入选一道。基准题独立抽取。')+
      '<div class="sim-weight sim-caption"><span>观察目标</span><span>权重 · 0 至 10</span><span>入选 / 可用</span><span>约束</span></div>'+
      c.targets.map((t,i)=>{
        const r=ref.find(x=>x.target===t.target);
        return '<div class="sim-weight"><div>'+B('target',t.target,i,'q-link')+
          '<small>'+e(r?.weight?'模型建议 '+r.weight:r?'默认等权':'人工目标')+'</small></div>'+
          '<div class="sim-slider"><input aria-label="'+e(t.target)+'研究权重" type="range" min="0" max="10" value="'+t.weight+'" data-weight="'+i+'"><output>'+t.weight+'</output></div>'+
          '<span data-metric="'+i+'">'+metric(i)+'</span>'+tick('必测',t.must,'data-must="'+i+'"')+'</div>';
      }).join('')+note('点击目标名核对关联题号和依据。历史研究缺少建议权重时从等权 1 开始。权重仅表达研究取舍。'))+
      (s.questionSkill?.scope?.plan?.length?card(bar('初始研究计划')+s.questionSkill.scope.plan.map(x=>'<div class="q-sep">'+label(x.weight+' 分')+' '+e(x.target)+note(x.why)+'</div>').join('')):'');
  }
  function settings(){
    return '<div class="sim-fields">'+inp('base','基准题',c.base,160,s.v6?0:1)+inp('diagnostic','诊断题',c.diagnostic)+inp('seed','随机种子',c.seed,9007199254740991)+'</div>'+
      '<details class="sim-settings"><summary>采集平台与档位 · '+e(c.models.map(short).join(' / ')||'请选择')+'</summary><div class="q-flex">'+
      s.models.map(k=>tick(short(k),c.models.includes(k),'data-platform="'+e(k)+'"')).join('')+'</div>'+
      menu('qwenSearch','千问思考强度',thinkingOptions(c.qwenSearch))+menu('arkSearch','豆包联网',opt('ai_search','豆包助手联网',c.arkSearch==='ai_search')+opt('web_search','原搜索',c.arkSearch==='web_search'))+'</details>';
  }
  function result(){
    if(!plan)return note(err||'计算中…');
    return rows().map(r=>'<div class="sim-item"><div>'+label(r.base?'基准':'诊断',r.base?'':'is-on')+' '+e(r.id+'　'+r.text)+
      '<small>'+e(r.base?'分层抽样 · 入样概率 '+(100*r.prob).toFixed(1)+'%':r.why)+'</small></div>'+lock(r.id)+'</div>').join('');
  }
  const lock=k=>B('lock',c.locked.includes(k)?'已锁定':'锁定',k,c.locked.includes(k)?'q-primary':'');
  function items(){
    return c.groups.filter(g=>[g.id,g.intent,text(g.id),...g.members].join(' ').toLowerCase().includes(filter.toLowerCase())).map(g=>{
      const k=g.id,off=c.excluded.includes(k);
      return '<div class="sim-item"><div>'+label(k)+' '+e(text(k))+'<small>'+e(g.intent+' · '+g.members.length+' 条原问 · '+(off?'已排除':rows().some(r=>r.id===k)?'入选':'候选'))+'</small></div><div class="q-flex">'+
        B('group','归组',k)+(off?'':lock(k))+B('exclude',off?'恢复':'排除',k)+'</div></div>';
    }).join('')||note('没有匹配的候选。');
  }
  function select(){
    return '<div class="q-grid">'+card(bar('题单预演',label('锁定 '+c.locked.length+' 道'))+note('锁定只保证入选。已抽中的基准题不重复占诊断名额。')+'<div id="sim-result">'+result()+'</div>')+
      card(bar('归组与调整',label(c.groups.length+' 个题簇'))+'<input type="search" data-sim-filter value="'+e(filter)+'" placeholder="查找问句、题号或意图" aria-label="查找可调整的候选题">'+
      '<div id="sim-items" class="q-scroll">'+items()+'</div>')+'</div>';
  }
  function gaps(){
    const missing=c.targets.map((t,i)=>[t,i]).filter(([t])=>!rows().some(x=>t.ids.includes(x.id)));
    return (!missing.length?note('当前目标均已命中。检查反例或未建模需求后即可停止。'):'')+missing.map(([t,i])=>{
      const ids=t.ids.filter(k=>!c.excluded.includes(k));
      return '<div class="sim-item"><div>'+e(t.target)+note(ids.length?'已有 '+ids.length+' 道候选，优先换题或设为必测。':'缺少可用题，先核对关联和排除项。')+'</div><div class="q-flex">'+B('target','核对',i)+B('add','补题',i)+'</div></div>';
    }).join('');
  }
  function refreshPanel(part){
    const choices=s.questionSkill?[['scope','重新推演与复核 · 3 次'],['all','从需求重新研究 · 7 次']]:[['scope','补做推演与复核 · 3 次'],['all','重新研究 · 7 次']];
    if(!s.questionSkill&&part!==0)return '';
    const buttons=[choices,s.models.map(k=>['model',short(k)+' 单家重出 · 4 次',k]),[['classify','重新归纳与复核 · 3 次']],[['audit','定向查漏与复核 · 2 次']]][part];
    return '<div class="sim-refresh q-flex">'+buttons.map(([op,name,model])=>B('refresh',name,op+'|'+(model||''))).join('')+'</div>';
  }
  function paint(step,legacy){
    const i=[0,1,2,3,2][step]??0;
    const spent=s.cells.filter(j=>j.attempt&&['qScope','generate','classify','qAudit','qReview'].includes(j.kind)).length;
    const tools=label('问题仿真')+(spent?label('研究实发 '+spent+' 次'):'')+label(frozen()?'原批次已冻结':'采集前')+(s.originStage?B('parent','来源版本'):'');
    return '<div id="sim53">'+card(bar(s.taskName||s.brand+' · 问题仿真',tools)+'<div class="q-goal">'+e(s.goal)+'</div>'+
      '<div class="q-path">'+titles.map((x,j)=>'<button type="button" data-q52="step" data-key="'+j+'" aria-pressed="'+(j===i)+'"><b>0'+(j+1)+'</b><span>'+x+'<small '+(j===0?'id="sim-count"':'')+'>'+[covered(),s.raw.length+' 道原问',c.groups.length+' 个题簇',c.added.length+' 道人工补题'][j]+'</small></span></button>').join('')+'</div>'+
      settings()+(s.simPart?note('派生研究 · 已保留来源版本。请复核目标关联与沿用题。'+(s.simFocus?'本轮重点为'+s.simFocus:'')):'')+
      (s.mission?.state==='sample'?note('工作台已在采集前停下。按已授权的题量和平台保存，再回工作台确认。'):'')
      )+'<div id="sim-summary" aria-live="polite">'+summary()+'</div>'+
      (i===0?weights():i===1?legacy.quotas():i===2?select():card(bar('覆盖缺口',B('add','＋ 人工补题'))+'<div id="sim-gaps">'+gaps()+'</div>'))+
      refreshPanel(i)+
      (i===0&&s.questionSkill?legacy.scope():i===2?'<details class="q-config"><summary>原问分布、已保存题单与策略对照</summary>'+legacy.dist()+legacy.plans()+'</details>':i===3&&s.questionSkill?legacy.audit():'')+
      '<details class="q-config"><summary>已保存候选与历史出题记录</summary>'+legacy.candidates()+'</details></div>';
  }
  function editTarget(i){
    const t=c.targets[i]||{target:'',ids:[],weight:1,must:false};
    const source=(s.simChecks||s.questionSkill?.review?.checks||[]).find(x=>x.target===t.target);
    box('观察目标与合格题号',note(source?.why||'只关联能直接检验这个目标的问句。')+
      '<label>目标名称<input id="sim-name" maxlength="90" value="'+e(t.target)+'"></label>'+
      '<div class="q-scroll">'+c.groups.map(g=>tick(g.id+'　'+text(g.id),t.ids.includes(g.id),'data-match="'+e(g.id)+'"')).join('')+'</div>'+
      B('applyTarget','保存到草稿',i,'q-primary')+(i<c.targets.length&&c.targets.length>1?B('removeTarget','移除目标',i):''));
  }
  function editGroup(k){
    const g=group(k);
    box('归组与代表题 · '+k,'<label>主意图<input id="sim-intent" maxlength="32" value="'+e(g.intent)+'"></label>'+
      '<label>代表题<select id="sim-rep">'+g.members.map(id=>opt(id,id+' '+text(id),id===k)).join('')+'</select></label>'+
      note('拆出后单独核对目标关联。锁定题或已排除题需先解除限制才可更换代表。')+
      g.members.map(id=>'<div class="q-sep">'+e(id+'　'+text(id))+(id!==k?B('split','拆出此题',id):'')+'</div>').join('')+
      '<label>合并同义题<select id="sim-merge">'+opt('','不合并',true)+c.groups.filter(x=>x.id!==k).map(x=>opt(x.id,x.id+' '+text(x.id),false)).join('')+'</select></label>'+
      note('仅合并用户任务、对象和条件一致的问法。不同来源、点名状态或用途的题应分开。')+B('applyGroup','更新归组',k,'q-primary'));
  }
  function version(){
    const list=versions(),p=old();
    const before=p?.rows||[],after=rows();
    const differences=(a,b)=>a.filter(x=>!b.some(y=>x.text===y.text)).map(x=>'<div class="q-sep">'+e(x.id+'　'+x.text)+'</div>').join('')||note('无');
    const prev=p?.coverage||[],next=plan?.coverage||[];
    box('版本对比',!p?note('首次保存后可以对比不同方案。'):
      '<label>对照版本<select id="sim-compare">'+list.map((x,i)=>opt(i,(x===s.simPrevious?'来源批次':'版本 '+(i+1))+' · '+x.rows.length+' 题 '+(x.started?'已冻结':''),p===x)).join('')+'</select></label>'+
      note('当前草稿相对所选版本的变化。载入后仍需保存，已采集的题单保持原样。')+
      (p.simulation&&p!==s.simPrevious?B('load','载入该版本参数'):'')+
      (plan?bar('新增')+differences(after,before)+bar('移出')+differences(before,after)+bar('目标与权重')+
      uniq([...prev,...next].map(x=>x.target)).map(t=>{
        const fmt=a=>{const r=a.find(x=>x.target===t);return r?'权重 '+(r.weight??'未记录')+' · '+r.selected.length+' 题':'未设';};
        return '<div class="q-sep">'+e(t)+note(fmt(prev)+' → '+fmt(next))+'</div>';
      }).join(''):note(err||'等待计算')));
  }
  function refreshPrompt(v){
    if(dirty)throw Error('请先保存或撤销当前调整，再派生新的研究版本。');
    const [op,model]=v.split('|');
    const [count,caption]=({model:[4,short(model)+' 重出，另两家原文保留，再归纳、查漏、复核'],scope:[3,'重新推演需求，沿用原问和归组，查漏并复核'],classify:[3,'保留原问，重新归纳、查漏、复核'],audit:[2,'沿用原问和归组，重新查漏补题并复核'],all:[7,'推演需求、三家重新出题、归纳、查漏与复核']})[op];
    box('另建研究版本',bar(caption)+note('原批次保留。锁定题按原文匹配，缺失时作为沿用诊断题。新归组与目标关联需重新核对。不会发起首答采集。')+
      '<label>本轮复核重点（可选）<input id="sim-focus" maxlength="300" value="'+e(focus)+'" placeholder="例如核对节假日取送的覆盖"></label>'+
      B('run','确认执行 · '+count+' 次',v+'|'+count,'q-primary'));
  }
  function checked(ok,msg){if(!ok)throw Error(msg);}
  async function act(a,v){
    if(!active())return;
    if(a==='parent')return openAnswer(null,s.originStage,'pool');
    if(a==='save'){
      checked(plan&&!waiting,'请等待预演完成');
      if(!frozen()&&latest()?.simulationHash===plan.simulationHash){
        if(s.mission?.state==='sample')return Geo5.go('chat');
        return s.v6&&openPlan?openPlan(latest().id):Geo5.go('sample');
      }
      return command('simSave',{config:c,expected:plan.simulationHash},'sample');
    }
    if(a==='version')return version();
    if(a==='reset'){c=cp(s.simDefaults);dirty=false;compare=-1;queue();return redraw();}
    if(a==='target'||a==='newTarget')return editTarget(a==='target'?+v:c.targets.length);
    if(a==='group')return editGroup(v);
    if(a==='refresh')return refreshPrompt(v);
    if(a==='run'){
      const [part,model,calls]=v.split('|');
      focus=$('sim-focus').value.trim();dialog.close();
      return command('simRefresh',{part,model,calls:+calls,focus},'pool');
    }
    if(a==='add')return box('补充诊断题','<label>每行一道原问<textarea rows="5" maxlength="10000" id="sim-add"></textarea></label>'+
      '<label>主意图<input id="sim-add-intent" maxlength="32" value="'+e(c.targets[v]?.target.slice(0,32)||'')+'"></label>'+
      note('选择适用于这批题的目标。补题单独标记来源，不进入基准抽样。')+
      c.targets.map((t,i)=>tick(t.target,String(i)===v,'data-add="'+i+'"')).join('')+B('addDone','加入草稿并重算','','q-primary'));
    if(a==='addDone'){
      const intent=$('sim-add-intent').value.trim(),lines=$('sim-add').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
      const norm=t=>t.replace(/[\s？?，,。！!]/g,'');
      const seen=new Set([...s.raw,...s.pool,...c.added].map(x=>norm(x.text)));
      checked(intent&&lines.length&&lines.length+c.added.length<=80,'请填写问句与主意图，每版最多补 80 题。');
      for(const t of lines){checked(t.length<=240&&norm(t)&&!seen.has(norm(t)),'问句重复、为空或超过 240 字 · '+t.slice(0,30));seen.add(norm(t));}
      for(const t of lines){
        const id=(s.simPrefix||'H')+String(c.added.push({text:t})).padStart(3,'0');
        c.groups.push({id,members:[id],intent});
        dialog.querySelectorAll('[data-add]:checked').forEach(x=>c.targets[+x.dataset.add].ids.push(id));
      }
    }
    if(a==='load')c=cp(old().simulation);
    if(a==='equal')c.targets.forEach(t=>t.weight=1);
    if(a==='lock')c.locked=toggle(c.locked,v);
    if(a==='exclude'){
      checked(!c.locked.includes(v),'请先解锁该题。');
      c.excluded=toggle(c.excluded,v);
    }
    if(a==='removeTarget')c.targets.splice(+v,1);
    if(a==='applyTarget'){
      const target=$('sim-name').value.trim();
      checked(target&&!c.targets.some((t,i)=>t.target===target&&i!==+v),'请填写不重复的目标名称。');
      c.targets[+v]={weight:1,must:false,...c.targets[+v],target,ids:[...dialog.querySelectorAll('[data-match]:checked')].map(x=>x.dataset.match)};
    }
    if(a==='split'){
      const g=c.groups.find(x=>x.members.includes(v));
      g.members=g.members.filter(x=>x!==v);
      c.groups.push({id:v,members:[v],intent:g.intent});
    }
    if(a==='applyGroup'){
      const intent=$('sim-intent').value.trim(),id=$('sim-rep').value,other=$('sim-merge').value,g=group(v);
      checked(intent,'请填写意图。');
      checked(![...(other?[v,other]:[]),...(v===id?[]:[v])].some(k=>c.locked.includes(k)||c.excluded.includes(k)),'先解除被合并题或原代表题的锁定和排除。');
      const next=cp(c);
      if(other){
        g.members.push(...group(other).members);
        c.groups=c.groups.filter(x=>x.id!==other);
      }
      g.id=id;g.intent=intent;
      c.targets.forEach(t=>t.ids=uniq(t.ids.map(k=>k===v||k===other?id:k)));
      if(other){
        try{await request(path('commands'),{action:'simPreview',rev:s.rev,key:'edit-'+Date.now(),config:c});}
        catch(ex){c=next;throw ex;}
      }
    }
    if(dialog.open)dialog.close();
    change(true);
  }
  document.addEventListener('click',ev=>{
    const el=ev.target.closest('#sim53 [data-sim],#q52-drawer [data-sim]');
    if(!el)return;
    ev.preventDefault();el.disabled=true;
    act(el.dataset.sim,el.dataset.v).catch(ex=>{
      const alert=dialog.open?dialog.querySelector('[role=alert]'):$('st-alert');
      if(alert)alert.textContent=ex.message;
    }).finally(()=>el.disabled=false);
  });
  document.addEventListener('input',ev=>{
    const el=ev.target;
    if(!el.closest('#sim53')||!active())return;
    const d=el.dataset;
    if(d.simFilter!==undefined){filter=el.value;$('sim-items').innerHTML=items();return;}
    if(d.weight!==undefined){c.targets[d.weight].weight=+el.value;el.nextElementSibling.textContent=el.value;}
    else if(d.must!==undefined)c.targets[d.must].must=el.checked;
    else if(d.cfg)c[d.cfg]=el.type==='number'?(el.value===''?null:+el.value):el.value;
    else if(d.platform){c.models=s.models.filter(k=>k===d.platform?el.checked:c.models.includes(k));el.closest('details').querySelector('summary').textContent='采集平台与档位 · '+c.models.map(short).join(' / ');}
    else return;
    change();
  });
  document.addEventListener('change',ev=>{
    if(ev.target.id==='sim-compare'){compare=+ev.target.value;version();}
  });
  return {sync,paint};
};
