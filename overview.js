// V4 视图只使用本项目已返回的快照。原始回答、复测与追问分别计数。
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const svg=d=>'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7" aria-hidden="true"><path d="'+d+'"/></svg>';
  const icons={
    grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    list:'M8 5h13M8 12h13M8 19h13M3 5h1M3 12h1M3 19h1',
    theme:'M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18M12 3v18M15 4v16M18 6v12',
    ask:'M4 4h16v13H9l-5 4zM8 9h8M8 12h5',
    answer:'M5 3h14v18H5zM9 8h6M9 12h6M9 16h3',
    hit:'M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18M12 8a4 4 0 1 1 0 8a4 4 0 1 1 0-8',
    star:'m12 2 3 6.5 7 1-5 5 1.2 7L12 18l-6.2 3.5 1.2-7-5-5 7-1z'
  };
  function pref(key,value){
    try{
      if(value===undefined)return localStorage.getItem('geo.v4.'+key);
      localStorage.setItem('geo.v4.'+key,value);
    }catch{}
  }
  function theme(light){
    document.documentElement.dataset.theme=light?'light':'navy';
    for(const b of document.querySelectorAll('[data-theme-switch]')){
      b.innerHTML=svg(icons.theme);
      b.title=light?'切换深色导航':'切换浅色导航';
      b.setAttribute('aria-label',b.title);
      b.onclick=()=>{pref('theme',light?'navy':'light');theme(!light);};
    }
  }
  theme(pref('theme')==='light');

  // 等高线以固定曲线绘制，缩放时保持线宽和地平线位置。
  $('wave').innerHTML='<svg viewBox="0 0 800 440" preserveAspectRatio="none" aria-hidden="true">'+
    Array.from({length:49},(_,i)=>'<path d="M-10 '+(153+i*5)+' C210 '+(340+i*4)+' 310 '+(180-i*3)+' 510 '+(165+i*3)+' S760 '+(116+i*6)+' 850 '+(12+i*3)+'" fill="none" stroke="hsl('+(180+i*1.1)+' 94% 73%)" stroke-opacity="'+(.77-i*.011)+'" stroke-width="1.25"/>').join('')+'</svg>';

  let recentKey='',recent=[],items=[],emptyText='';
  function user(name){
    recentKey='recent.'+name;
    try{const ids=JSON.parse(sessionStorage.getItem(recentKey));recent=Array.isArray(ids)?ids:[];}catch{recent=[];}
  }
  function start(id){
    recent=[id,...recent.filter(x=>x!==id)].slice(0,40);
    try{sessionStorage.setItem(recentKey,JSON.stringify(recent));}catch{}
    $('overview').innerHTML='<p role="status">正在读取项目概览…</p>';
    $('overview').scrollTop=0;
    $('overview').removeAttribute('data-stage');
    observations.clear();
  }
  function offline(){
    const wrap=$('overview');
    if(wrap.querySelector('[role=alert]'))return;
    if(!wrap.dataset.stage)wrap.replaceChildren();
    wrap.insertAdjacentHTML('afterbegin','<p role="alert">概览暂时无法更新。<button id="overview-retry">重试</button></p>');
    $('overview-retry').onclick=()=>Study.refresh();
  }
  function displayMode(list){
    $('proj-list').classList.toggle('list-mode',list);
    const btn=$('view-mode');
    btn.innerHTML=svg(list?icons.grid:icons.list);
    btn.title=list?'卡片视图':'列表视图';
    btn.setAttribute('aria-label',btn.title);
    btn.onclick=()=>{pref('layout',list?'grid':'list');displayMode(!list);};
  }
  displayMode(pref('layout')==='list');
  function renderProjects(){
    const term=$('project-search').value.trim().toLowerCase(),sort=$('project-sort').value;
    const rows=items.filter(p=>[p.name,p.research?.brand,p.access.owner,p.access.group].join(' ').toLowerCase().includes(term));
    const idx=id=>recent.includes(id)?recent.indexOf(id):Infinity;
    rows.sort((a,b)=>sort==='name'?a.name.localeCompare(b.name,'zh'):
      (sort==='recent'&&idx(a.id)-idx(b.id))||String(b.created).localeCompare(String(a.created)));
    $('proj-list').innerHTML=rows.length?rows.map(p=>{
      const r=p.research,phase=!r?'待完善品牌档案':r.reports?'已有报告':r.answers?'已采集':'研究准备中';
      return '<article><a href="#/'+encodeURIComponent(p.id)+'"><small><i class="phase '+(r?.reports?'ready':'')+'">'+phase+'</i>'+
        (p.created?esc(p.created.slice(0,10))+' 创建':'')+'</small><h2>'+esc(p.name)+' <span>↗</span></h2><p>'+
        (r?esc((r.brand!==p.name?r.brand+' · ':'')+r.goal):'完善品牌档案，添加业务信息与资料。')+'</p><footer>'+
        (r?esc(r.answers)+' 份回答　 · 　'+esc(r.reports)+' 个报告版本':'进入项目 →')+'</footer></a>'+GeoAccess.footer(p)+'</article>';
    }).join(''):'<p class="access-empty">'+esc(term?'没有匹配的项目。':emptyText)+'</p>';
  }
  $('project-search').oninput=$('project-sort').onchange=renderProjects;
  function projects(list,empty){items=list;emptyText=empty;renderProjects();}

  const open=(k,title,cls='')=>'<button class="'+cls+'" data-study-open="'+k+'">'+esc(title)+'</button>';
  const groupBy=(list,field)=>{
    const out=new Map();
    for(const item of list){
      const k=field(item);
      if(!out.has(k))out.set(k,[]);
      out.get(k).push(item);
    }
    return [...out].sort((a,b)=>b[1].length-a[1].length);
  };
  const bucket=a=>!a.reviewed||!['未提及','提及','候选','明确推荐','劝退'].includes(a.label)?'待核定':a.label;
  const platform=m=>({ark:'豆包',qwen:'千问',deepseek:'DeepSeek'})[m?.split('/')[0]]||m||'其他模型';
  const pct=(n,d)=>d?(100*n/d).toFixed(1).replace(/\.0$/,'')+'%':'—';
  const labels=['明确推荐','候选','提及','劝退','未提及','待核定'];
  function bars(first){
    if(!first.length)return '<p class="no-chart">采集后可查看每个模型的回答分布。</p>'+open('sample','选择问题并采集');
    const groups=groupBy(first,a=>a.model);
    return '<div class="v-legend">'+labels.map((l,i)=>'<span><i class="tone'+i+'"></i>'+l+'</span>').join('')+'</div>'+
      groups.map(([m,rows])=>{
        const counts=labels.map(l=>rows.filter(a=>bucket(a)===l).length);
        const name=groups.filter(([k])=>platform(k)===platform(m)).length>1?m:platform(m);
        return '<button class="v-bar" data-model-filter="'+esc(m)+'" title="'+esc(m)+' · 查看回答"><span>'+esc(name)+'</span><b>'+rows.length+' 条</b><div>'+
          counts.map((n,i)=>n?'<i class="tone'+i+'" style="width:'+100*n/rows.length+'%" title="'+labels[i]+' '+n+' 条"><span>'+labels[i]+' '+n+' 条</span></i>':'').join('')+'</div></button>';
      }).join('')+'<small>仅计首答，检索条件可能不同。点击条形查看对应原答。</small>';
  }
  function intents(pool){
    const sim=pool.filter(q=>q.origin==='模拟');
    if(!sim.length)return '<p class="no-chart">生成并归纳模拟问句后显示分布。</p>'+open('pool','查看提问');
    const groups=groupBy(sim,q=>q.intent||'未归类');
    const slices=groups.slice(0,5).map(([k,v])=>[k,v.length]);
    if(groups.length>5)slices.push(['其余意图',groups.slice(5).reduce((a,x)=>a+x[1].length,0)]);
    let end=0;
    const gradient=slices.map(([,n],i)=>{
      const from=end;end+=100*n/sim.length;
      return 'var(--c'+i+') '+from+'% '+end+'%';
    }).join(',');
    return '<div class="v-intents"><div class="v-ring" style="background:conic-gradient('+gradient+')"><div><b>'+sim.length+'</b>模拟题</div></div><div>'+
      slices.map(([k,n],i)=>'<div><i class="tone'+i+'"></i><span>'+esc(k)+'</span><b>'+n+'</b></div>').join('')+'</div></div><small>按去重后的模拟题计数，不含真实采集问句。</small>';
  }
  function draw(s,project){
    const wrap=$('overview'),stage=s?.id||'empty';
    const pos=wrap.dataset.stage===stage?wrap.scrollTop:0;
    const explain=wrap.querySelector('details')?.open;
    if(wrap.dataset.stage!==stage)delete wrap.dataset.mode;
    wrap.dataset.stage=stage;
    const heading='<div class="v-head"><div><small>项目概览</small><h1>'+esc(s?.brand||project)+'</h1></div>'+
      (s?open('editions','报告与交付 →','solid'):open('create','完善品牌档案','solid'))+'</div>';
    if(!s){
      wrap.innerHTML=heading+'<section class="v-empty"><h2>从一个研究问题开始</h2><p>完善品牌档案后，在这里查看模型回答、用户意图和最新报告。</p><button data-chat-home>与研究助手讨论 →</button></section>';
      return;
    }
    const collected=Object.values(s.answers).filter(a=>a.kind==='collect');
    const modes=groupBy(collected,a=>a.mode||'unknown');
    const mode=modes.find(([k])=>k===wrap.dataset.mode)||modes[0];
    const first=mode?.[1]||[];
    wrap.dataset.mode=mode?.[0]||'';
    const switcher=modes.length>1?'<select id="rate-mode" aria-label="概览提问模式">'+modes.map(([k,v])=>
      '<option value="'+esc(k)+'" '+(k===mode[0]?'selected':'')+'>'+esc(({native:'原问',cite:'索引提问',unknown:'未标明模式'})[k]||k)+' · '+v.length+' 条首答</option>').join('')+'</select>':'';
    const confirmed=first.filter(a=>bucket(a)!=='待核定');
    const total=confirmed.length,hits=confirmed.filter(a=>a.label!=='未提及').length;
    const rec=confirmed.filter(a=>a.label==='明确推荐').length;
    const reports=(s.editions||[]).filter(e=>e.report),last=reports.at(-1);
    const todo=first.length-total;
    const stats=[
      ['ask','候选问句',s.pool.length,'已采集 '+new Set(first.map(a=>a.qid)).size+' 道题','pool'],
      ['answer','首答记录',first.length,'已核定 '+total+' 条','answer'],
      ['hit','品牌提及率',pct(hits,total),!total?'暂无已核定首答':hits+' / '+total+' 条已核定首答','answer'],
      ['star','明确推荐率',pct(rec,total),!total?'暂无已核定首答':rec+' / '+total+' 条已核定首答','answer']
    ];
    const summary=last?.summary?.[0];
    const actions=s.mission?'<button data-mission="locate">查看首报任务 →</button>':
      !s.brief?open('scope','梳理业务范围 →'):!s.pool.length?open('pool','准备问题 →'):!first.length?open('sample','选题与采集 →'):
      todo?'<button data-answer-stat="todo">核对 '+todo+' 条首答 →</button>':open('special','进入专项研究 →');
    wrap.innerHTML=heading+'<p class="v-goal">'+esc(s.goal)+'</p>'+switcher+
      '<div class="v-stats">'+stats.map(([icon,k,n,desc,key])=>'<button '+(key==='answer'&&first.length?'data-answer-stat="'+icon+'"':'data-study-open="'+key+'"')+'>'+svg(icons[icon])+k+'<b>'+n+'</b><small>'+desc+'</small></button>').join('')+'</div>'+
      '<div class="v-layout"><section><h2>模型回答分布</h2>'+bars(first)+'</section><section><h2>用户意图分布</h2>'+intents(s.pool)+'</section>'+
      '<section><h2>'+(summary?'最新报告发现':'当前项目')+'</h2>'+
      (summary?'<h3>'+esc(summary.title)+'</h3><p>'+esc(summary.body)+'</p>'+(last.changed?.length?'<p class="g-warn">报告依据有更新，需核对最新证据。</p>':'')+open('editions','阅读完整报告 →'):
        '<p>'+esc(s.brief?.slice(0,220)||'补充业务资料，确认要研究的客户、产品及服务范围。')+'</p>'+open('scope','查看业务与资料 →'))+
      '</section><section><h2>研究进度</h2><p>'+s.reports.length+' 份首报　·　'+reports.length+' 份综合报告</p>'+
      (s.gaps.length?'<p>'+esc(s.gaps[0])+'</p>':'')+actions+'</section></div>'+
      '<details class="v-note"><summary>查看指标口径</summary>比例按本项目已核定的首答汇总，排除追问、复测、主体待核与待复核。提及含候选、明确推荐及劝退。未核定时显示「—」。当前提问模式下的统计仅描述样本，不能据此判断平台优劣。</details>';
    if($('rate-mode'))$('rate-mode').onchange=e=>{wrap.dataset.mode=e.target.value;draw(s,project);};
    if(explain)wrap.querySelector('details').open=true;
    wrap.scrollTop=pos;
  }

  const observations=new Map();
  function evidence(all,groups){
    observations.clear();
    for(const a of all)observations.set(a.id,a);
    const select=(id,label,values)=>'<select id="'+id+'" aria-label="'+label+'"><option value="">'+label+'</option>'+
      values.map(([k,v])=>'<option value="'+esc(k)+'">'+esc(v)+'</option>').join('')+'</select>';
    const models=groupBy(all,a=>a.model).map(([k])=>[k,platform(k)+' · '+k.split('/').at(-1)]);
    const promptModes=groupBy(all,a=>a.mode||'unknown').map(([k])=>[k,({native:'原问',cite:'索引提问',unknown:'未标明模式'})[k]||k]);
    const modes=groupBy(all,a=>a.kind).map(([k])=>[k,({collect:'首答',follow:'追问',repeat:'复测'})[k]||k]);
    return '<details class="v-groups"><summary>分组统计 · '+groups.size+' 组</summary><small>基准与诊断可能重合，各组不相加。</small>'+
      [...groups].map(([k,list])=>'<div><b>'+esc(k)+'</b><span>'+list.length+' 条</span><span>'+
        esc(groupBy(list,bucket).map(([k,v])=>k+' '+v.length).join('　'))+'</span></div>').join('')+'</details>'+
      '<div class="v-filters"><input type="search" id="obs-query" placeholder="搜索问题或摘录" aria-label="搜索问题或摘录">'+
      select('obs-model','全部模型',models)+select('obs-kind','全部类型',modes)+
      (promptModes.length>1?select('obs-mode','提问模式',promptModes):'')+select('obs-label','全部判断',[['mentioned','所有提及（含劝退）'],...labels.map(k=>[k,k])])+'<span role="status" id="obs-count"></span></div>';
  }
  function filterAnswers(){
    if(!$('obs-count'))return;
    const term=$('obs-query').value.toLowerCase().trim(),model=$('obs-model').value,kind=$('obs-kind').value,label=$('obs-label').value;
    const mode=$('obs-mode')?.value;
    let n=0;
    for(const group of document.querySelectorAll('.obs-block')){
      let show=false;
      for(const el of group.querySelectorAll('[data-observation]')){
        const a=observations.get(el.dataset.observation);
        el.hidden=!a||!!((mode&&(a.mode||'unknown')!==mode)||(kind&&a.kind!==kind)||(model&&a.model!==model)||(label==='mentioned'?['待核定','未提及'].includes(bucket(a)):label&&bucket(a)!==label)||
          (term&&![group.dataset.question,a.quote,a.reason,a.qid,a.code].join(' ').toLowerCase().includes(term)));
        if(!el.hidden){n++;show=true;}
      }
      group.hidden=!show;
    }
    $('obs-count').textContent=n?'显示 '+n+' 条':'无匹配回答';
  }
  document.addEventListener('input',e=>{if(e.target.closest('.v-filters'))filterAnswers();});
  $('overview').addEventListener('click',async e=>{
    const b=e.target.closest('[data-model-filter],[data-answer-stat]');
    if(!b)return;
    const stage=Study.stageId(),project=Study.project();
    await Study.open('answer');
    if(project!==Study.project()||stage!==Study.stageId()||!$('obs-model')||!$('study').open)return;
    $('obs-model').value=b.dataset.modelFilter||'';
    $('obs-kind').value='collect';
    if($('obs-mode'))$('obs-mode').value=$('overview').dataset.mode;
    $('obs-label').value=({star:'明确推荐',hit:'mentioned',todo:'待核定'})[b.dataset.answerStat]||'';
    $('obs-query').value='';
    filterAnswers();
  });
  window.GeoOverview={draw,user,start,projects,offline,evidence,filterAnswers};
})();
