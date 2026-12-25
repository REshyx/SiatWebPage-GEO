/* Read-only exploration. Only a confirmed draft goes through the study command handler. */
window.QuestionDesk = function({esc:e,short,btn,opt,thinkingOptions,request,path,stage,send,openAnswer,error,command,openPlan}){
  const $=id=>document.getElementById(id);
  const button=(k,t,value='',cls='',selected)=>'<button type="button" data-read data-q52="'+k+'" data-key="'+e(value)+'" class="'+cls+'"'+(selected===undefined?'':' aria-pressed="'+selected+'"')+'>'+t+'</button>';
  const chip=(k,t,v,on)=>button(k,e(t),v,'q-chip',on);
  const tail=(k,t,v)=>button(k,e(t),v,'q-link');
  const note=t=>'<p class="q-note">'+e(t)+'</p>';
  const bar=(title,tools='')=>'<div class="q-head"><strong>'+e(title)+'</strong><div class="q-flex">'+tools+'</div></div>';
  const card=h=>'<section class="q-card">'+h+'</section>';
  const label=(t,cls='')=>'<span class="q-label '+cls+'">'+e(t)+'</span>';
  const md=t=>GeoText.md(String(t||''));
  const day=t=>new Date(t).toLocaleDateString('sv-SE',{timeZone:'Asia/Shanghai'});
  const pct=(n,d)=>d?+(100*n/d).toFixed(1)+'%':'—';
  const uniq=a=>[...new Set(a)];
  const sum=(a,fn)=>a.filter(fn).length;
  const types=['需求推演','独立出题','意图归纳','查漏补题','选题复核'];
  const dialog=document.createElement('dialog');
  dialog.id='q52-drawer';dialog.className='q52';document.body.append(dialog);
  let s,m,q,raw,byId,targets,view,periods=[],limit,serial=0,modalRev;
  const box=(title,body)=>{
    modalRev=s.id+'@'+s.rev;
    dialog.innerHTML='<div class="q-title">'+bar(title,button('close','关闭'))+'</div><div class="q-body">'+body+'</div><div role="alert"></div>';
    if(!dialog.open)dialog.showModal();
  };
  const source=(r)=>'<span class="q-source"><i class="q-m'+s.models.indexOf(r.model)+'"></i>'+e(short(r.model))+'</span>';
  const go=(k,name)=>button('suite',name,k);
  const idButton=id=>button('question',e(id),id,'q-code');
  const goalIds=(x)=>targets.filter(c=>c.ids.includes(x)).map(c=>c.target);
  const hits=ids=>uniq(ids.flatMap(goalIds));
  const blocked=()=>new Set(m?.excluded??q?.excluded??[]);
  const role=x=>{const r=m?.rows.find(t=>t.id===x.id);return !r?blocked().has(x.id)?'已排除':m?'未入选':'候选':r.base&&r.diagnostic?'基准 + 诊断':r.base?'基准':'诊断';};
  const row=(x,sub='')=>button('question','<span>'+e(x.id)+'</span><div>'+e(x.text)+(sub?note(sub):'')+'</div>'+label(role(x),role(x).includes('基准')||role(x)==='诊断'?'is-on':''),x.id,'q-line');
  const why=x=>q?.review?.reasons?.[x.id]||x.why||'未提供理由';
  // A manual batch or a partial recollection cannot describe the simulation pool.
  const simulations=t=>t.v6?t.manifests.filter(x=>x.simulation&&!x.originManifest&&x.poolRevision===t.working):t.manifests;
  function sync(){
    const t=stage();
    if(!t)return;
    byId=new Map(t.pool.map(x=>[x.id,x]));
    const saved=simulations(t).at(-1);
    const plan=t.v6&&saved?.rows.some(r=>byId.get(r.id)?.text!==r.text)?undefined:saved;
    const changed=s?.id!==t.id || s?.working!==t.working || m?.id!==plan?.id;
    s=t;m=plan;q=s.questionSkill;
    targets=q?.review?.checks||[];
    const members=new Map(s.pool.flatMap(x=>(x.members||[x.id]).map(i=>[i,x])));
    raw=s.raw.map(x=>({...x,item:members.get(x.id)||byId.get(x.id),named:[s.brand,...s.aliases||[]].some(b=>b&&x.text.toLowerCase().includes(b.toLowerCase()))}));
    if(changed||!view){
      dialog.close();
      view={step:t.simDefaults?0:s.raw.length?2:q?0:4,model:'',facet:'intent',focus:'',goal:0,mode:0,group:'date',task:'',from:'',until:'',filter:'',pin:'',custom:null};
      periods=[];
    }
  }
  const actual=()=>m?.rows.map(x=>x.id)||[];
  const base=()=>m?.rows.filter(x=>x.base).map(x=>x.id)||[];
  const allowed=()=>s.pool.filter(x=>!blocked().has(x.id));
  const ranking=()=>q?.review?.priority||[];
  function stepper(){
    if(q&&!q.review){
      const progress=[q.scope?'已推演':'推演中',raw.length+' 道原问',s.pool.length+' 道候选',q.audit?'交叉复核':'待审查'];
      return card(bar(s.taskName||s.brand+' · 提问研究',label('V6.0'))+note('完整复核后开放调权与选题。')+
        '<div class="q-path">'+['需求与权重','独立出题','去重与选题','查漏补题'].map((t,i)=>button('step','<b>0'+(i+1)+'</b><span>'+t+'<small>'+progress[i]+'</small></span>',i,'',view.step===i)).join('')+'</div>');
    }
    const counts=[q?.scope?'已推演':'待推演',raw.length+' 道原问',s.pool.filter(x=>!x.supplement&&x.origin==='模拟').length+' 个题簇',(q?.audit?.add?.length||0)+' 道建议',m?m.rows.length+' 道入选':targets.length+' 项目标'];
    const spent=s.cells.filter(j=>j.attempt&&['qScope','generate','classify','qAudit','qReview'].includes(j.kind)).length;
    return card(bar(s.taskName||s.brand+' · 用户提问研究',tail('compare','两种出题方式对照')+label(q?'提问研究':'自然提问')+label(spent?'实发 '+spent+' 次':s.originStage?'沿用历史题库':'尚未执行'))+
      '<div class="q-goal">'+e(s.goal)+'</div><div class="q-path">'+(q?[0,1,2,3,4]:[1,2,4]).map((n,i)=>button('step','<b>'+String(i+1).padStart(2,'0')+'</b><span>'+types[n]+'<small>'+e(counts[n])+'</small></span>',n,'',view.step===n)).join('')+'</div>');
  }
  function dimensionChart(scope){
    const d=scope.dimensions||{},text=scope.hypothesis||'';
    // Older runs have narrative hypotheses only. Show explicit phrases without asking another model.
    const pairs=[...text.matchAll(/(?:^|[：，；。])([^：，；。]{2,15}?)更看重([^，；。]+)/g)];
    const triggers=text.match(/触发点包括([^，；。]+)/)?.[1]?.split(/、|及/)||[];
    const axes=[['潜在客群',d.people||pairs.map(x=>x[1])],['触发情境',d.triggers||triggers],['选择条件',d.criteria||pairs.map(x=>x[2])]];
    if(!axes.some(([,items])=>items.length))return '';
    return card(bar('提问从哪些需求出发？',label('需求假设摘录'))+
      '<div class="q-dim">'+axes.map(([name,list])=>'<div><b>'+e(name)+'</b>'+ (list.map(x=>label(x)).join('')||note('未单列，见完整假设'))+'</div>').join('')+'</div>'+
      note('按本轮模型原文归纳，供选题参考。各维度可组合，尚无实测市场权重。'));
  }
  function scope(){
    if(!q?.scope)return card(note('等待需求推演返回。')+btn('tab','查看执行记录',false,'log'));
    const g=q.scope;
    const lines=String(g.hypothesis||'').split(/[。；\n]/).map(x=>x.trim()).filter(Boolean);
    return dimensionChart(g)+'<div class="q-grid">'+card(bar('需求假设',label('模型推演'))+lines.map((x,i)=>'<div class="q-hyp"><b>'+String(i+1).padStart(2,'0')+'</b>'+md(x)+'</div>').join('')+bar('出题简述')+md(g.brief))+
      card(bar('待核实的边界')+md(g.unknown)+bar('如何验证')+md(g.test)+bar('本轮实际涉及')+uniq(s.pool.map(x=>x.phase)).filter(Boolean).map(t=>chip('phase',t,t,false)).join('')+note('点击阶段查看对应的模型原问。'))+'</div>'+priorities();
  }
  function quotas(){
    return '<div class="q-trio">'+s.models.map((model,i)=>{
      const rows=raw.filter(r=>r.model===model),n=sum(rows,r=>!r.named);
      return card(bar(short(model),label(rows.length+' / '+s.count+' 题'))+note('原问占比 '+pct(rows.length,raw.length)+' · 未点名 '+n+' 道')+
        '<div class="q-track"><i class="q-m'+i+'" style="width:'+100*n/(rows.length||1)+'%"></i></div>'+note('未点名比例 '+pct(n,rows.length))+
        rows.slice(0,3).map(x=>button('raw',e(x.id)+'　'+e(x.text),x.id,'q-lite')).join('')+tail('model','查看全部原问 →',model));
    }).join('')+'</div>'+card(bar('出题规则')+note('三家按相同配额独立作答。未点名按原句是否含品牌或已登记别名计算，补题和人工题不计入模型配额。')+md(q?.scope?.brief||s.brief));
  }
  function dist(){
    const rows=raw.filter(r=>!view.model||view.model===r.model);
    const groups=new Map();
    rows.forEach(r=>{
      const key=view.facet==='brand'?(r.named?'点名品牌':'未点名'):(r.item?.[view.facet]||'待归类');
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(r);
    });
    const list=[...groups].sort((a,b)=>b[1].length-a[1].length);
    const key=groups.has(view.focus)?view.focus:list[0]?.[0],focus=groups.get(key)||[];
    const legend=s.models.map(model=>source({model})).join('');
    return '<div class="q-grid">'+card(bar('原问分布',[['intent','意图'],['phase','阶段'],['brand','点名']].map(([v,t])=>chip('facet',t,v,v===view.facet)).join(''))+
      '<div class="q-flex">'+['',...s.models].map(k=>chip('model',k?short(k):'全部模型',k,k===view.model)).join('')+'</div>'+
      note('共 '+rows.length+' 道原问，含复核前原题，不含补题。未点名 '+sum(rows,x=>!x.named)+' 道。')+
      '<div class="q-bars">'+list.map(([t,xs])=>button('focus','<span>'+e(t)+'</span><span class="q-track">'+s.models.map((model,i)=>'<i class="q-m'+i+'" style="width:'+100*sum(xs,r=>r.model===model)/list[0][1].length+'%"></i>').join('')+'</span><b>'+xs.length+'</b><small>'+pct(xs.length,rows.length)+'</small>',t,'q-bar',t===key)).join('')+'</div>'+
      '<div class="q-flex q-legend">'+legend+'</div>'+note('横条按题数比较。百分比为本轮仿真占比，不能据此推算真实用户需求。'))+
      card(bar(key||'暂无原问',label(focus.length+' 道'))+'<div class="q-split">'+s.models.map(model=>'<div>'+source({model})+' <b>'+sum(focus,r=>r.model===model)+'</b></div>').join('')+'</div>'+
      '<div class="q-scroll">'+focus.map(r=>button('raw','<span>'+source(r)+'　'+e(r.id)+'</span>'+e(r.text)+'<div class="q-flex">'+label(r.named?'点名品牌':'未点名')+label(r.item?'归入 '+r.item.id+' · '+role(r.item):'待归类')+'</div>',r.id,'q-raw')).join('')+'</div>'+
      bar('来源对照',go('demand','核对真实需求'))+note('点击原问可查看归并、入选理由和对应原答。'))+'</div>';
  }
  function audit(){
    if(!q?.audit)return card(note('初审尚未完成。')+btn('tab','查看执行记录',false,'log'));
    const a=q.audit;
    return '<div class="q-grid">'+card(bar('初审发现',label(a.checks.length+' 个目标'))+md(a.summary)+a.checks.map(c=>'<div class="q-sep"><b>'+e(c.target)+'</b>'+note(c.why)+(c.ids.map(idButton).join('')||label('初审缺口'))+'</div>').join(''))+
      card(bar('补题建议',label('采纳 '+(q.review?.keep.length??'待核')+' / '+a.add.length))+a.add.map(x=>'<div class="q-sep">'+label(x.id)+' '+label(!q.review?'待核':q.review.keep.includes(x.id)?'采纳 · 仅用于诊断':'未采纳')+' <b>'+e(x.text)+'</b>'+note(x.why)+'</div>').join('')+
      bar('剔除与人工核对')+uniq([...a.reject,...q.excluded||[]]).map(k=>byId.has(k)?row(byId.get(k),why(byId.get(k))):idButton(k)).join('')+
      note('初审建议剔除 '+a.reject.length+' 道，最终建议排除 '+(q.excluded?.length||0)+' 道。可在未执行的抽样范围内恢复。')+tail('step','对照最终复核 →',2))+'</div>';
  }
  function priorities(){
    if(!ranking().length)return '';
    return card(bar('模型优先观察什么？',tail('ranks','完整顺位与理由'))+note('编号为模型给出的诊断优先顺位，可点击查看选题理由。目标的研究权重单独用于诊断选题。')+
      targets.map(t=>'<div class="q-ranks"><span>'+e(t.target)+'</span><div>'+ (ranking().map((r,i)=>t.ids.includes(r.id)?button('question','#'+(i+1)+' · '+e(r.id),r.id,'q-code'):'').join('')||label('未列入优先题'))+'</div></div>').join('')+
      (q?.review?note(q.review.strategy)+note(q.review.limit):''));
  }
  function choices(){
    const fixed=base(),current=actual().filter(id=>!fixed.includes(id)),n=current.length;
    const order=uniq([...ranking().map(x=>x.id),...allowed().map(x=>x.id)]).filter(k=>!fixed.includes(k)&&allowed().some(x=>x.id===k));
    const fill=(initial=[])=>{
      const picked=[...initial];
      while(picked.length<n){
        const known=new Set(hits([...fixed,...picked]));
        const gain=id=>goalIds(id).filter(k=>!known.has(k)).length;
        const next=order.filter(k=>!picked.includes(k)).sort((a,b)=>gain(b)-gain(a))[0];
        if(!next)break;
        picked.push(next);
      }
      return picked;
    };
    const pin=targets.find(x=>x.target===view.pin)||targets[0];
    const pinned=order.find(id=>pin?.ids.includes(id));
    const distinct=[],seen=new Set();
    for(const id of order){const goals=goalIds(id);if(goals.some(x=>!seen.has(x))){distinct.push(id);goals.forEach(x=>seen.add(x));}}
    const options=[['当前清单',current],['模型顺位',order.slice(0,n)],['分散目标',uniq([...distinct,...order]).slice(0,n)],['扩选补缺',fill()],['指定目标',fill(n&&pinned?[pinned]:[])]];
    if(view.custom)options.push(['手动替换',view.custom]);
    const [name,ids]=options[view.mode]||options[0];
    return {fixed,order,options,name,ids,pin,pinned};
  }
  function plans(){
    if(!m||!targets.length)return priorities()+card(bar('题池与抽样')+note(!m?'预演后可查看固定基准与诊断题覆盖。':'本次自然提问未生成观察目标，保留原始分层与入选理由。')+btn('tab','前往事实采集',true,'sample'));
    const {fixed,options,ids,pin,pinned}=choices(),all=[...fixed,...ids],seen=new Set(hits(fixed));
    const target=targets[view.goal]||targets[0],now=hits(all),then=hits(actual()),added=now.filter(x=>!then.includes(x)),lost=then.filter(x=>!now.includes(x));
    const detail=ids.map(id=>{
      const goals=goalIds(id).filter(x=>!seen.has(x));goals.forEach(x=>seen.add(x));
      const candidate=byId.get(id);
      if(!candidate)return note('该题已不在当前题池，请重新选题。');
      return row(candidate,'新增 '+goals.length+' 项 · '+(goals.join('、')||'与已有目标重合或未标注'));
    }).join('');
    return card(bar('选题策略对照',button('sampling','分层依据')+button('swap','替换诊断题')+button('batch','用此题单建批次','plan','q-primary'))+
      note('固定 '+fixed.length+' 道基准，比较 '+ids.length+' 道独立诊断题。切换策略只在本页推演，原采集记录保持不变。')+
      '<div class="q-plans">'+options.map(([t,xs],i)=>button('mode',t+'<b>'+hits([...fixed,...xs]).length+' / '+targets.length+' 项</b>',i,'',view.mode===i)).join('')+'</div>'+
      (view.mode===4?'<label class="q-select">优先观察<select data-qfield="pin">'+targets.map(c=>opt(c.target,c.target,c===pin)).join('')+'</select></label>'+(!pinned?note('无可增选的合格题，其他位置按补缺排序。'):''):'')+
      note('相对当前清单　增加 '+(added.join('、')||'0 项')+'　减少 '+(lost.join('、')||'0 项')))+
      '<div class="q-grid">'+card(bar('观察目标',label('选中 / 合格'))+targets.map((c,i)=>{
        const valid=c.ids.filter(k=>byId.has(k)&&!blocked().has(k)),count=sum(valid,id=>all.includes(id));
        return button('goal','<span>'+e(c.target)+'</span><b>'+count+' / '+valid.length+'</b>',i,'q-goalrow '+(count?'hit':''),i===view.goal);
      }).join('')+note(target.why)+target.ids.filter(k=>byId.has(k)).map(k=>button('question',e(k)+(all.includes(k)?' 已选':''),k,'q-code')).join(''))+
      card(bar('基准题',label(hits(fixed).length+' 个目标'))+fixed.map(idButton).join('')+bar('诊断题贡献',tail('swap','调整'))+(detail||note('本次没有独立诊断题，可在新批次重新配置。'))+note('先计基准，再按本页诊断题顺序计算新增目标。'))+'</div>'+priorities();
  }
  function question(id,rawId){
    const item=byId.get(id),rawOne=raw.find(x=>x.id===rawId);
    if(!item)return box('原问 '+(rawId||id),md(rawOne?.text||'暂无归类结果'));
    const list=raw.filter(x=>x.item?.id===id),r=m?.rows.find(x=>x.id===id),rank=ranking().findIndex(x=>x.id===id),records=Object.values(s.answers).filter(x=>x.qid===id&&(!s.v6||x.question===item.text));
    box('候选 '+id+' · '+role(item),'<h3>'+e(item.text)+'</h3>'+[item.origin,item.intent,item.phase,item.named?'点名品牌':'未点名'].filter(Boolean).map(x=>label(x)).join(' ')+
      bar('归类与复核')+md(why(item))+(r?.base?note('基准 · 层内入样概率 '+pct(r.prob,1)):'')+(r?.diagnostic?note('诊断 · '+r.why):'')+
      (rank>=0?note('模型顺位 #'+(rank+1)+' · '+ranking()[rank].why):'')+bar('相关观察目标')+(goalIds(id).map(x=>label(x)).join(' ')||note('无已标注的观察目标'))+
      bar('对应原问',label(list.length+' 道'))+list.map(x=>'<div class="q-sep">'+source(x)+' '+e(x.id)+(x.id===rawId?' · 当前原问':'')+md(x.text)+'</div>').join('')+
      bar('采集记录')+(records.map(a=>button('answer',e(short(a.model)+' · '+({collect:'首答',repeat:'复测',follow:'追问'})[a.kind]+' · '+a.label),a.id,'q-lite')).join('')||note('暂无对应回答')));
  }
  function candidateList(){
    const term=view.filter.trim().toLowerCase();
    const xs=s.pool.filter(x=>[x.id,x.text,x.intent,x.phase,...x.members||[]].join(' ').toLowerCase().includes(term));
    return bar('候选题池 · '+xs.length+' / '+s.pool.length,button('sampling','题池与抽样'))+
      '<div class="q-scroll">'+(xs.map(x=>row(x,[x.intent,x.phase,x.origin].filter(Boolean).join(' · '))).join('')||note('没有匹配的候选。'))+'</div>';
  }
  const sim=window.Simulation53?.({stage,simulations,openPlan,command,request,path,e,short,card,bar,note,label,btn,opt,box,dialog,redraw,openAnswer,thinkingOptions});
  function explore(){
    if(sim?.sync())return sim.paint(view.step,{scope,quotas,dist,audit,plans,candidates:()=>bar('已保存候选',tail('compare','历史记录'))+candidateList()});
    return stepper()+[scope,quotas,dist,audit,plans][view.step]()+
      card('<input type="search" data-qfield="filter" value="'+e(view.filter)+'" placeholder="查找题号、原问、意图或阶段" aria-label="查找候选"><div id="q-candidates">'+candidateList()+'</div>');
  }
  function pool(){
    sync();
    return '<div class="q52" id="q-explore">'+explore()+'</div>';
  }
  async function compare(){
    if(!await fetchIndex())return;
    const list=periods.filter(t=>t.brand===s.brand&&t.raw&&!t.inherited);
    const group=research=>{
      const samples=list.filter(x=>x.research===research);
      return bar(research?'提问研究 · 计划 7 次':'自然提问 · 计划 4 次')+
        note(research?'需求推演、三家独立出题、归纳、补题和复核。':'三家独立出题，再归纳意图。')+
        (samples.map(x=>'<div class="q-sep">'+e(x.name)+note(x.raw+' 道原问 · 未点名 '+x.unnamed+' 道 · 占 '+pct(x.unnamed,x.raw))+button('play','查看回放',x.id)+'</div>').join('')||note('此品牌尚无该方式的独立出题记录。'));
    };
    box('出题方式与历史记录',note('仅统计独立生成的原问。同一题库的复采批次不重复计数。')+group(false)+group(true)+button('fresh','另建项目，重新选择出题方式'));
  }
  function sampling(){
    const groups=new Map();
    const items=allowed().filter(x=>!x.supplement);
    items.forEach(x=>{
      const k=x.origin+' · '+(x.named?'点名':'未点名');
      if(!groups.has(k))groups.set(k,[]);
      groups.get(k).push(x);
    });
    const frozen=m?.rows||[],eligible=uniq(allowed().map(x=>x.intent));
    const counts=[['合格候选',allowed().length],['基准题',base().length],['诊断题',sum(frozen,x=>x.diagnostic)],['去重入选',frozen.length],['意图覆盖',uniq(frozen.map(x=>x.intent)).length+' / '+eligible.length]];
    const stratum=[...groups].map(([key,rows])=>{
      const intents=uniq(rows.map(x=>x.intent));
      const slots=sum(rows,x=>base().includes(x.id));
      const mass=intents.reduce((a,t)=>a+Math.sqrt(sum(rows,x=>x.intent===t)),0);
      return '<div class="q-sep"><b>'+e(key)+'</b>'+note('本层 '+rows.length+' 题 · 基准入选 '+slots+' 道')+
        intents.map(t=>{
          const group=rows.filter(x=>x.intent===t);
          return '<div class="q-weight"><div>'+e(t)+'<small>初始权重 '+pct(Math.sqrt(group.length),mass)+' · '+group.length+' 道</small></div><div>'+group.map(x=>idButton(x.id)).join('')+'</div>';
        }).join('')+'</div>';
    }).join('');
    box('题池与分层抽样','<div class="q-flex">'+counts.map(([k,n])=>label(k+' '+n)).join('')+'</div>'+
      note('先按来源和品牌点名分层，基准名额先均分，余量再分配。层内按意图题数的平方根分配，补题只参与诊断。下方显示初始权重，实际入样概率看已选题详情。')+
      (m?note('抽样种子 '+m.seed+' · 基准与诊断重合 '+sum(frozen,x=>x.diagnostic&&x.base)+' 道。'):'')+
      (m?.started?button('blank','沿用题库重新抽样'):button('config','配置题量和随机种子'))+stratum);
  }
  function queue(){
    const jobs=s.cells.filter(j=>j.kind==='collect'&&j.manifest===m.id);
    const names={done:'已返回',failed:'失败',cancelled:'已取消',running:'在途',unknown:'待对账',blocked:'被阻塞',queued:'待发'};
    const actual=jobs.filter(j=>!j.replaced);
    return '<details class="q-log"><summary>执行队列与对账 · '+sum(actual,j=>j.state==='done')+' / '+m.calls+' 已返回</summary>'+
      '<div class="q-flex">'+Object.entries(names).filter(([k])=>actual.some(j=>j.state===k)).map(([k,v])=>label(v+' '+sum(actual,j=>j.state===k))).join('')+go('budget','授权与用量')+'</div>'+
      note('按分片和队列顺序展示。暂停后可优先执行待发题。已发但结果未知的请求须先对账。')+
      jobs.map((j,i)=>'<div class="q-job"><span>'+(i+1)+' · 分片 '+((j.batch||0)+1)+'</span><b>'+e(j.qid)+'</b>'+source(j)+
      label((names[j.state]||j.state)+(j.replaced?' · 已补跑':''))+(j.state==='done'?tail('answer','看原答',j.id):j.state==='queued'&&s.status==='paused'?btn('prioritize','优先',false,j.qid):'')+(j.error?note(j.error):'')+'</div>').join('')+'</details>';
  }
  function matrix(){
    if(!m)return '';
    const jobs=s.cells.filter(j=>j.kind==='collect'&&!j.replaced&&j.manifest===m.id);
    const all=Object.values(s.answers).filter(a=>a.kind==='collect');
    const col=model=>all.filter(a=>a.model===model);
    const body=m.rows.map(x=>'<div class="q-matrix-row">'+button('question','<span>'+e(x.id)+' · '+role(x)+'</span>'+e(x.text),x.id,'q-matrix-text')+m.models.map(model=>{
      const a=col(model).find(a=>a.qid===x.id),j=jobs.find(j=>j.qid===x.id&&j.model===model);
      const name=({queued:'排队中',running:'采集中',failed:'失败',cancelled:'已取消',unknown:'待对账',blocked:'未发出'})[j?.state]||'未采集';
      if(!a)return '<div class="q-pending">'+name+(j?.state==='queued'&&s.status==='paused'?btn('prioritize','优先',false,x.id):'')+'</div>';
      const cited=sum(a.sources5,r=>r.depth==='cited'&&r.via!=='text');
      return button('answer','<b>'+e(a.label||'待复核')+'</b><small>'+cited+' 引用 · '+(a.queries?.length?a.queries.length+' 词':'词未知')+'</small>',a.id,'q-cell '+(a.reviewed?'checked':''));
    }).join('')+'</div>').join('');
    return card(bar(m.started?'平台采集明细':'本次采集预演',label(m.rows.length+' 题 × '+m.models.length+' 家')+label(all.length+' / '+m.calls+' 份首答','is-on'))+
      note(m.scope+' · '+m.batches.length+' 个分片 · '+(m.started?'按题查看回答、检索词与引用':'待确认授权'))+
      '<div class="q-matrix" style="--count:'+m.models.length+'"><div class="q-matrix-row q-matrix-head"><span>原问与样本类型</span>'+m.models.map(k=>'<span>'+e(short(k))+'　'+col(k).length+'/'+m.rows.length+'</span>').join('')+'</div>'+body+'</div>'+
      (m.started?note('点击平台单元格查看原答。引用只计有来源记录的正式引用，未返回的检索词显示为未知。'):''));
  }
  function sample(){
    sync();
    if(!s.pool.length)return '';
    const batch=m?button('batch','新建批次'):'';
    return '<div class="q52" id="q-collect">'+
      card(bar(s.taskName||s.brand+' · 采集题单',button('sampling','题池与抽样')+batch)+
        note((s.taskGroup||s.brand+'研究')+' · '+(s.taskDate||day(s.at))+' · '+s.pool.length+' 道候选 · '+(m?(m.started?'已冻结':'预演中')+' · '+m.rows.length+' 道入选':'等待抽样')))+
      (m?.started?matrix()+card(queue()):m?'<details class="q-config"><summary>查看各平台采集预演</summary>'+matrix()+'</details>':'')+'</div>';
  }
  function batches(){
    return '<div class="q52"><div id="q-batches">'+(periods.length?listBatches():card(note('正在读取同项目批次…')))+'</div></div>';
  }
  function listBatches(){
    const rows=periods.filter(x=>x.manifest&&(!view.task||x.task===view.task)&&(!view.from||x.date>=view.from)&&(!view.until||x.date<=view.until)).sort((a,b)=>b.date.localeCompare(a.date));
    const controls=bar('采集批次 · '+rows.length,(m?'':button('batch','新建批次'))+chip('group','按时间','date',view.group==='date')+chip('group','按任务','task',view.group==='task'))+
      '<div class="q-flex q-filter"><select aria-label="所属任务" data-qfield="task">'+opt('','全部任务',!view.task)+uniq(periods.map(x=>x.task)).map(x=>opt(x,x,x===view.task)).join('')+'</select>'+
      '<input aria-label="开始日期" type="date" data-qfield="from" value="'+e(view.from)+'"><span>至</span><input aria-label="截止日期" type="date" data-qfield="until" value="'+e(view.until)+'">'+tail('clear','重置')+'</div>';
    const group=uniq(rows.map(x=>x[view.group])).map(name=>'<div class="q-day">'+e(name)+'</div>'+rows.filter(x=>x[view.group]===name).map(x=>{
      const planned=x.questions.length*x.models.length,n=x.models.reduce((a,r)=>a+r.done,0);
      return '<div class="q-batch"><div><b>'+e(x.name)+'</b> '+(x.id===s.id?label('当前','is-on'):'')+note((view.group==='task'?x.date:x.task)+' · '+x.questions.length+' 题 × '+x.models.length+' 家 · '+(x.started?n+' / '+planned+' 份首答':'待授权'))+'</div>'+
        '<div class="q-flex">'+x.models.map(r=>'<div class="q-count">'+source(r)+' <b>'+r.done+'/'+x.questions.length+'</b><small>'+r.cited+' 答有引用'+(r.failed?' · '+r.failed+' 异常':'')+'</small></div>').join('')+'</div>'+
        '<div class="q-flex">'+button('switch',x.started?'查原答':'看预演',x.id)+tail('research','用于研究 →',x.id)+'</div></div>';
    }).join('')).join('');
    if(!periods.some(x=>x.manifest))return '';
    return card(controls+(group||note(view.from&&view.until&&view.from>view.until?'开始日期不能晚于截止日期。':'暂无匹配批次。可先预演题单或重置筛选条件。')));
  }
  async function fetchIndex(){
    const id=++serial,sid=s.id;
    const data=await request(path('collections'));
    if(id!==serial||sid!==stage()?.id)return false;
    periods=data.batches;limit=data.maxRuns;
    if($('q-batches'))$('q-batches').innerHTML=listBatches();
    return true;
  }
  function after(tab){
    if(tab==='sample'&&$('q-batches'))fetchIndex().catch(()=>{if($('q-batches'))$('q-batches').innerHTML=card(note('批次暂时无法加载。')+button('reload','重试'));});
    if(tab==='pool')$('q-explore')?.querySelector('.q-path [aria-pressed=true]')?.scrollIntoView({block:'nearest',inline:'nearest'});
  }
  function swap(){
    const {fixed,order,ids}=choices();
    if(!order.length)return box('诊断题',note('没有额外合格题。可以先在抽样范围中恢复或补充题目。'));
    box('调整诊断题',note('固定 '+fixed.length+' 道基准。选择不会改变已采集的清单。')+
      '<form><div id="q-slots"></div>'+button('add','＋ 增加诊断题')+'<div id="q-delta"></div><button class="q-primary" type="submit">应用到本页预演</button></form>');
    const f=dialog.querySelector('form'),slots=$('q-slots');
    const add=k=>slots.insertAdjacentHTML('beforeend','<div class="q-slot"><select aria-label="诊断题" name="ids">'+order.map(id=>opt(id,id+' · '+byId.get(id).text,id===k)).join('')+'</select>'+button('remove','移除')+'</div>');
    const read=()=>new FormData(f).getAll('ids');
    const update=()=>{
      const v=read(),valid=uniq(v).length===v.length&&v.length+fixed.length>0;
      $('q-delta').innerHTML=valid?note('覆盖 '+hits([...fixed,...v]).length+' / '+targets.length+' 项，原有 '+hits(actual()).length+' 项。')+v.map(id=>note(id+' · '+(goalIds(id).join('、')||'暂无映射'))).join(''):note('请保留至少一道题，诊断题不能重复。');
      f.querySelector('[type=submit]').disabled=!valid;
      f.querySelector('[data-q52=add]').disabled=v.length>=Math.min(order.length,60);
    };
    ids.forEach(add);update();f.onchange=update;
    f.onclick=evt=>{
      const el=evt.target.closest('[data-q52]');
      if(el?.dataset.q52==='add')add(order.find(k=>!read().includes(k)));
      if(el?.dataset.q52==='remove')el.parentNode.remove();
      update();
    };
    f.onsubmit=evt=>{evt.preventDefault();view.custom=read();view.mode=5;dialog.close();redraw();};
  }
  async function batch(plan){
    if(!await fetchIndex())return;
    const sources=periods.filter(x=>x.manifest&&x.brand===s.brand);
    const picked=plan?choices():null;
    const first=sources.find(t=>t.id===s.id)||sources[0];
    if(!first)return box('新建采集批次',note('还没有可沿用的题单。请先完成第一次预演。')+button('config','设置抽样范围'));
    const date=day(Date.now());
    box('新建采集批次','<form>'+
      '<label>批次名称<input required name="taskName" maxlength="100" value="'+e(s.brand+' · '+(picked?.name||'复采')+' '+date)+'"></label>'+
      '<div class="q-cols"><label>所属任务<input name="taskGroup" maxlength="80" required list="q-tasks" value="'+e(first.task)+'"><datalist id="q-tasks">'+uniq(sources.map(x=>x.task)).map(x=>opt(x,x)).join('')+'</datalist></label><label>批次日期<input required name="taskDate" type="date" value="'+date+'"></label></div>'+
      '<label>沿用题单<select name="sourceStage">'+(plan?opt(s.id,'当前预演 · '+picked.name):sources.map(x=>opt(x.id,x.name+' · '+x.questions.length+' 题',x===first)).join(''))+'</select></label>'+
      '<div class="q-flex">'+s.models.map(k=>'<label class="q-check"><input type="checkbox" name="models" value="'+e(k)+'">'+e(short(k))+'</label>').join('')+'</div>'+
      '<label>千问思考强度<select name="qwenSearch">'+thinkingOptions()+'</select></label>'+
      '<label>豆包联网方式<select name="arkSearch">'+opt('ai_search','豆包助手联网')+opt('web_search','豆包原搜索')+'</select></label>'+
      '<div id="q-forecast"></div>'+note('批次日期用于归档。保存时仅创建题单快照，资料摘录沿用来源批次。必须另行确认才会实际发起采集。')+
      '<button type="submit" class="q-primary">保存预演，不发请求</button> '+button('blank','另建空批次重新抽样')+'</form>');
    const f=dialog.querySelector('form'),src=()=>sources.find(t=>t.id===f.elements.sourceStage.value);
    const update=reset=>{
      if(reset){
        for(const el of f.querySelectorAll('[name=models]'))el.checked=src().models.some(x=>x.model===el.value);
        f.elements.arkSearch.value=src().channel;
        f.elements.taskGroup.value=src().task;
      }
      const ms=new FormData(f).getAll('models'),qs=picked?[...picked.fixed,...picked.ids].map(k=>byId.get(k)):src().questions,total=ms.length*qs.length;
      const chunks=Math.ceil(qs.length/Math.min(60,Math.floor(limit/ms.length)));
      const valid=total>0&&total<=180&&limit>=ms.length;
      f.elements.arkSearch.parentNode.hidden=!ms.some(k=>k.startsWith('ark/'));
      const qw=f.elements.qwenSearch;
      qw.parentNode.hidden=!ms.some(k=>k.startsWith('qwen/'));
      const prev=src().qwenSearch;
      const changed=!qw.parentNode.hidden&&src().models.some(x=>x.model.startsWith('qwen/'))&&prev&&prev!==qw.value;
      const hint=changed?note('来源批次的千问档位为“'+Array.from(qw.options).find(o=>o.value===prev)?.text+'”。如需同条件对照，请切回来源档位。'):'';
      $('q-forecast').innerHTML=hint+bar(qs.length+' 题 × '+ms.length+' 家 = '+total+' 次首答请求')+note(!total?'请选择题单和采集平台':!valid?'超过单次授权或分片上限，请缩小范围。':'按完整同题分 '+chunks+' 片执行。'+(ms.length<3?'部分专项研究要求三家齐全。':''))+
        '<details><summary>核对 '+qs.length+' 道原问</summary>'+qs.map(x=>note(x.id+'　'+x.text)).join('')+'</details>';
      f.querySelector('[type=submit]').disabled=!valid;
    };
    update(true);f.onchange=event=>update(event.target.name==='sourceStage');
    f.onsubmit=async event=>{
      event.preventDefault();
      const data=new FormData(f),submit=f.querySelector('[type=submit]');
      if(submit.disabled)return;
      submit.disabled=true;
      try{
        if(modalRev!==stage()?.id+'@'+stage()?.rev)throw Error('项目已更新，请重新打开');
        const args={op:'batch',...Object.fromEntries(data),models:data.getAll('models'),manifest:src().manifest};
        if(picked&&view.mode!==0)Object.assign(args,{diagnosticIds:picked.ids,strategy:picked.name});
        await send(args);
        dialog.close();
      }catch(ex){dialog.querySelector('[role=alert]').textContent=ex.message;submit.disabled=false;}
    };
  }
  function redraw(){
    if($('q-explore')){
      const pos=$('q-explore').querySelector('.q-path')?.scrollLeft||0;
      $('q-explore').innerHTML=explore();
      $('q-explore').querySelector('.q-path').scrollLeft=pos;
    }
    if($('q-batches'))$('q-batches').innerHTML=listBatches();
  }
  async function act(k,v){
    if(k==='close')return dialog.close();
    if(k==='question')return question(v);
    if(k==='raw')return question(raw.find(x=>x.id===v)?.item?.id,v);
    if(k==='answer'){dialog.close();return openAnswer(v);}
    if(k==='ranks')return box('模型诊断顺位',ranking().map((r,i)=>byId.has(r.id)?row(byId.get(r.id),'#'+(i+1)+' · '+r.why):'').join(''));
    if(k==='suite')return Suite.run(v);
    if(k==='swap')return swap();
    if(k==='batch')return batch(v==='plan');
    if(k==='blank'){dialog.close();return Suite.run('batch');}
    if(k==='config'){
      dialog.close();if(!$('q-collect'))await Geo5.go('sample');
      const field=$('st-base');if(field){const fold=field.closest('details');if(fold)fold.open=true;field.scrollIntoView({block:'center'});}
      return;
    }
    if(k==='sampling')return sampling();
    if(k==='compare')return compare();
    if(k==='play'){dialog.close();if(v===s.id)return Geo5.go('pool');return openAnswer(null,v,'pool');}
    if(k==='fresh'){dialog.close();return Suite.run('fork');}
    if(k==='reload')return fetchIndex();
    if(k==='switch'||k==='research'){
      const dest=k==='research'?'recall':periods.find(t=>t.id===v)?.started?'answer':'sample';
      if(v===s.id)return Geo5.go(dest);
      return openAnswer(null,v,dest);
    }
    if(k==='step')view.step=+v;
    if(k==='phase')Object.assign(view,{step:2,facet:'phase',focus:v,model:''});
    if(k==='focus')view.focus=v;
    if(k==='model')Object.assign(view,{model:v,step:2,focus:''});
    if(k==='facet')Object.assign(view,{facet:v,focus:''});
    if(k==='mode')view.mode=+v;
    if(k==='goal')view.goal=+v;
    if(k==='group')view.group=v;
    if(k==='clear')Object.assign(view,{task:'',from:'',until:''});
    if(k==='add'||k==='remove')return;
    redraw();
    if(k==='focus'&&innerWidth<=760)$('q-explore')?.querySelector('.q-split')?.parentNode.scrollIntoView({block:'start'});
  }
  document.addEventListener('click',event=>{
    const el=event.target.closest('.q52 [data-q52]');
    if(!el)return;
    event.preventDefault();
    act(el.dataset.q52,el.dataset.key).catch(err=>error(err.message));
  });
  document.addEventListener('change',event=>{
    const k=event.target.dataset.qfield;
    if(!['from','until','task','pin'].includes(k))return;
    view[k]=event.target.value;redraw();
  });
  document.addEventListener('input',event=>{
    if(event.target.dataset.qfield!=='filter')return;
    view.filter=event.target.value;
    $('q-candidates').innerHTML=candidateList();
  });
  return {pool,sample,batches,after};
};
