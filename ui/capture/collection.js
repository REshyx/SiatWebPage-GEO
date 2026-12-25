/* History, independent proposals and their per-position execution ledger. */
window.CollectionDesk=({state,request,path,btn,card,esc,short,stamp,note,opt,thinking,send,redraw})=>{
  const el=id=>document.getElementById('co-'+id),val=id=>el(id)?.value.trim()||'';
  const input=(k,t,v='',type='text')=>'<label>'+esc(t)+'<input id="co-'+esc(k)+'" type="'+type+'" value="'+esc(v)+'"></label>';
  const menu=(k,t,items)=>'<label>'+esc(t)+'<select id="co-'+esc(k)+'">'+items+'</select></label>';
  const channel=v=>opt('ai_search','豆包助手联网',v==='ai_search')+opt('web_search','原生搜索',v==='web_search');
  const box=(key,t,on=false,extra='')=>'<label><input type="checkbox" id="co-'+esc(key)+'" '+(on?'checked ':'')+extra+'> '+esc(t)+'</label>';
  const rows=html=>'<div class="st-row">'+html+'</div>';
  const active=attr=>[...document.querySelectorAll('['+attr+']:checked')].map(x=>x.getAttribute(attr));
  let focus='',frame=null,query=null;
  function matrix(m){
    const s=state(),k=m.id,answers=Object.values(s.answers),jobs=s.cells.filter(j=>j.manifest===k&&j.kind==='collect'&&!j.replaced);
    const first=answers.filter(x=>x.batchId===k&&x.kind==='collect');
    const names={queued:'待发',failed:'失败',running:'在途',blocked:'未发',unknown:'待对账',cancelled:'取消',done:'已收'};
    let opts=rows(input('name'+k,'批次名称',m.name||'复采')+input('task'+k,'所属任务',m.taskGroup||'')+input('date'+k,'批次日期',m.taskDate||'','date')+
      menu('purpose'+k,'用途',opt('supplement','定向补采',!!m.started)+opt('initial','主采集',!m.started)+opt('recollect','原题复采'))+
      menu('q'+k,'千问',thinking(m.qwenSearch))+menu('a'+k,'豆包',channel(m.arkSearch)));
    let parts=m.rows.map((q,i)=>{
      const number=m.batches.findIndex(xs=>xs.includes(q.id))+1;
      const cells=s.models.map((model,j)=>{
        const a=first.find(x=>x.qid===q.id&&x.model===model),job=jobs.find(x=>x.qid===q.id&&x.model===model);
        const had=(m.matrix?.[q.id]||m.models).includes(model);
        let status=had?(job?names[job.state]:'计划'):'新增';
        let h=box(k+'-'+i+'-'+j,short(model)+' · '+status,!m.started&&had,'data-pos="'+esc(k)+'" data-q="'+esc(q.id)+'" data-model="'+esc(model)+'"');
        if(a)h+=btn('stdEvidence',a.code+' · '+a.refN+' 引用',false,a.id)+box('r'+a.id,'复测',(m.repeatRows||[]).includes(q.id)&&!answers.some(x=>x.parent===a.id&&x.kind==='repeat'),'data-repeat="'+esc(k)+'" data-answer="'+esc(a.id)+'"');
        if(job?.state==='queued'&&s.status==='paused')h+=btn('coPriority','优先执行',false,job.id);
        if(['failed','blocked'].includes(job?.state)){
          h+=note(esc(job.error||'未完成'))+btn('coRetry','重试该位置',false,job.id);
          if(m.arkSearch==='ai_search'&&model.startsWith('ark/')&&job.error?.includes('HTTP 5'))h+=btn('coArk','切换原生搜索',false,job.id);
        }
        return '<div>'+h+'</div>';
      }).join('');
      return '<div class="st-line"><b>'+esc('分片 '+number+' · '+q.id+'　'+q.text)+'</b>'+note(esc(q.why||q.origin))+rows(cells)+'</div>';
    }).join('');
    return '<details class="st-card" id="co-wave'+esc(k)+'" '+(focus===k||!m.started&&s.estimate?.manifest===k?'open':'')+'><summary>'+esc((m.taskDate||stamp(m.started||m.at))+' · '+(m.taskGroup||m.name||'题单')+' · '+m.rows.length+' 题 · '+(m.started?first.length+'/'+m.calls+' 答':'草稿 · '+m.calls+' 次')+' · '+k.slice(-6))+'</summary>'+
      note(esc(m.scope+' · '+(m.name||'')+' · '+({initial:'主采集',supplement:'补采',recollect:'原题复采',resample:'抽样'}[m.purpose]||'选题')))+
      (!m.started?btn('coUse','查看并确认这一版',true,k):btn('coCopy','按原条件复采 · 先预演',false,k))+
      opts+parts+rows(btn('coCopyChanged','保留题面，沿用原位置并调整设置',false,k)+btn('coMatrix','按勾选位置另存预演',false,k)+(first.length?btn('coRepeat','复测勾选的首答',false,k):''))+'</details>';
  }
  function panel(){
    const s=state(),m=s.manifests.find(x=>x.id===focus)||s.manifests.at(-1),estimate=m&&s.estimates?.[m.id];
    const header=estimate?card((m.name||'仿真题单')+' · '+estimate.calls+' 次请求',note(esc(estimate.scope))+
      (m.profileRev!==s.profileRev?note('沿用品牌第 '+m.profileRev+' 版的题面与依据。当前品牌为第 '+s.profileRev+' 版，请核对差异。'):'')+
      (m.changes?.length?note('与原批次条件不同，请分别统计 · '+m.changes.map(x=>({models:'平台',positions:'题位',qwenSearch:'千问档位',arkSearch:'豆包联网方式'}[x])).join('、')):'')+
      '<ol>'+m.rows.map(q=>'<li>'+esc(q.text)+note((m.matrix?.[q.id]||m.models).map(short).join(' · '))+'</li>').join('')+'</ol>'+
      note('摘要 '+estimate.seal.slice(0,16)+' · 仅派发所列位置。')+btn('v6Start','确认采集 · '+estimate.calls+' 次',true,m.id)):card('事实采集',btn('tab','前往问题仿真',false,'pool'));
    return header+rows(input('search','按日期、任务、题面或批次查找')+btn('tab','查看原始记录',false,'answer'))+
      s.manifests.slice().reverse().map(matrix).join('');
  }
  document.addEventListener('input',e=>{
    if(e.target.id==='co-search')for(const m of state().manifests){
      const node=el('wave'+m.id);if(node)node.hidden=!node.textContent.toLowerCase().includes(e.target.value.trim().toLowerCase());
    }
  });
  const sources=()=>state().frameSources||[];
  function pool(){
    const s=state();
    if(!sources().length)return '';
    const all=sources(),origins=[...new Set(all.flatMap(x=>x.origins))];
    return '<details class="st-card" '+(frame?'open':'')+'><summary>项目题池与版本 · '+all.length+' 个来源</summary>'+note('选择适用的业务版本，按原题去重。重复采集不会增加入选机会。定向补题仅供诊断。')+
      menu('origin','来源',opt('','全部来源')+origins.map(o=>opt(o,o,query?.origin===o)).join(''))+
      all.map((x,i)=>box('f'+i,x.day+' · 品牌 V'+x.profile+' · '+x.name+' · '+x.count+' 题',query?.frames.includes(x.id),'data-frame="'+esc(x.id)+'"')).join('')+
      btn('coFrame','查看抽样框')+'<div id="co-sample">'+(frame?sampling():'')+'</div></details>';
  }
  function sampling(){
    const s=state(),f=frame;
    return note('来源 '+f.seen+' 条 · 来源筛选后 '+f.sourceCount+' 条 · 去重 '+f.unique+' 题 · 排除 '+f.excluded.length+' 题 · 可作基准 '+f.eligible+' 题')+
      f.rows.map((q,i)=>rows(esc(q.text)+' · '+esc(q.origin)+' · '+q.sources.length+' 次来源'+box('l'+i,'锁定',false,'data-lock="'+esc(q.id)+'"')+box('x'+i,'排除',false,'data-skip="'+esc(q.id)+'"'))).join('')+
      btn('coExclude','应用排除并重算')+rows([...new Set(f.rows.map(q=>q.intent))].map((x,i)=>input('w'+i,x+' 权重',1,'number')+box('must'+i,'必测')).join(''))+
      rows(input('base','基准',Math.min(f.eligible,6),'number')+input('diagnostic','诊断',f.eligible?0:1,'number')+input('seed','种子',17,'number')+
      s.models.map((x,i)=>box('model'+i,short(x),true,'data-sampler="'+esc(x)+'"')).join('')+menu('fq','千问',thinking('medium'))+menu('fa','豆包',channel('ai_search')))+
      rows(input('preset','预设名')+input('repeat','优先复测题数',0,'number')+btn('coPreset','保存预设')+Object.keys(s.presets6||{}).map(k=>btn('coLoad',k,false,k)).join(''))+btn('coDraw','按此抽样并预演',true);
  }


  async function action(a,k){
    const s=state(),m=s.manifests.find(x=>x.id===k);
    if(a==='coUse'){focus=k;redraw();return;}
    if(a==='v6Start'){
      const e=s.estimates[k];return send('start',{manifest:k,calls:e.calls,seal:e.seal,confirmed:true},'answer');
    }
    if(a==='coPriority'){const j=s.cells.find(x=>x.id===k);return send('prioritize',{qid:j.qid,manifest:j.manifest});}
    if(a==='coRetry'||a==='coArk'){
      if(confirm((a==='coArk'?'切换搜索方式，本次条件有变化。':'沿用原条件。')+'仅重试该位置，允许 1 次请求？'))return send('retry',{ids:[k],calls:1,arkFallback:a==='coArk'});
      return;
    }
    if(a==='coRepeat'){
      const ids=[...document.querySelectorAll('[data-repeat]:checked')].filter(x=>x.dataset.repeat===k).map(x=>x.dataset.answer);
      if(!ids.length)return alert('先勾选复测位置');
      const prev=Object.fromEntries(ids.map(id=>[id,Object.values(s.answers).filter(x=>x.parent===id&&x.kind==='repeat').length]));
      if(confirm('按原条件复测 '+ids.map(id=>s.answers[id].code).join('、')+'，共 '+ids.length+' 次？'))return send('repeatSet',{ids,previous:prev,calls:ids.length,confirmed:true});
      return;
    }
    if(['coMatrix','coCopy','coCopyChanged'].includes(a)){
      const args={manifest:k,copy:a!=='coMatrix',purpose:'recollect'};
      if(a!=='coCopy')Object.assign(args,{taskGroup:val('task'+k),taskDate:val('date'+k),name:val('name'+k),purpose:a==='coMatrix'?val('purpose'+k):'recollect',arkSearch:val('a'+k),qwenSearch:val('q'+k)});
      if(a==='coMatrix'){
        args.matrix={};
        for(const x of document.querySelectorAll('[data-pos]:checked'))if(x.dataset.pos===k)(args.matrix[x.dataset.q]??=[]).push(x.dataset.model);
      }
      return send('matrix',args,'sample');
    }
    if(a==='coFrame'||a==='coExclude'){
      query={frames:active('data-frame'),origin:val('origin'),excluded:a==='coExclude'?[...frame.excluded,...active('data-skip')]:[]};
      const resp=await request(path('commands'),{...query,key:crypto.randomUUID(),rev:s.rev,action:'framePreview'});
      if(state()?.id===s.id&&el('sample')){frame=resp.frame;el('sample').innerHTML=sampling();}
      return;
    }
    if(a==='coLoad'){
      const p=s.presets6[k];
      for(const x of ['base','diagnostic','repeat'])el(x).value=p[x];
      el('fq').value=p.qwenSearch;el('fa').value=p.arkSearch;
      s.models.forEach((x,i)=>el('model'+i).checked=p.models.includes(x));return;
    }
    const cfg={models:active('data-sampler'),name:val('preset'),base:+val('base'),diagnostic:+val('diagnostic'),seed:+val('seed'),repeat:+val('repeat'),qwenSearch:val('fq'),arkSearch:val('fa')};
    if(a==='coPreset')return send('savePreset',cfg);
    if(a==='coDraw'){
      const intents=[...new Set(frame.rows.map(q=>q.intent))];
      return send('frameSample',{...query,...cfg,frameHash:frame.hash,weights:Object.fromEntries(intents.map((x,i)=>[x,+val('w'+i)])),must:intents.filter((x,i)=>el('must'+i).checked),locked:active('data-lock')},'sample');
    }
  }
  return {panel,pool,action,focus:id=>{focus=id;},reset:()=>{focus='';frame=query=null;}};
};

