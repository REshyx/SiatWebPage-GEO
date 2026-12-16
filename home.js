(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const icon=(d)=>'<svg aria-hidden="true" width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"><path d="'+d+'"/></svg>';
  const paths={scope:'M3 5h5l2 2h7v9H3z',pool:'M6 5h11M6 10h11M6 15h11M3 5h.1M3 10h.1M3 15h.1',answer:'M13.5 13.5l4 4M15 9a6 6 0 1 1-12 0 6 6 0 0 1 12 0',special:'M3 3v14h14M7 13V9m4 4V5m4 8v-3',editions:'M5 2h7l4 4v12H5zM11 2v5h5M8 11h5m-5 3h4',notes:'M10 6Q7 4 2 5v11q5-1 8 1 3-2 8-1V5q-5-1-8 1v11',methods:'M4 4v12m6-12v12m6-12v12M2 8h4m2 5h4m2-6h4',cases:'M4 4h12v13H4zM7 4V2h6v2M7 11l2 2 4-5',team:'M3 17h14M5 17V6l6-3v14m0-10 5 2v8',leads:'M2 6h16v11H2zM7 6V3h6v3M2 10h16m-9 0v2h2v-2'};
  const menu={scope:'业务发现',pool:'用户与提问',answer:'采集与证据',special:'分析与研究',editions:'报告与交付',notes:'记忆与经验',methods:'方法与工具',cases:'研究评测集'};
  const open=(k,label,cls='')=>'<button type="button" class="'+cls+'" data-study-open="'+k+'">'+esc(label)+'</button>';
  const team=(k,label)=>'<button type="button" data-team="'+k+'">'+icon(paths[k])+label+'</button>';
  const ask=t=>'<button type="button" data-inquiry="'+esc(t)+'">'+esc(t)+'</button>';
  const model=m=>({ark:'豆包',qwen:'千问',deepseek:'DeepSeek'})[m?.split('/')[0]]||m;
  const rail=document.querySelector('.rail'),list=$('chat-list'),nav=$('panel-nav');
  const links=team('team','团队行业研究')+team('leads','商机与售前');
  document.querySelector('.chat-rail').insertAdjacentHTML('beforeend','<div class="g-mobile">'+links+'</div>');
  const media=matchMedia('(min-width:1000px)');
  rail.insertAdjacentHTML('afterbegin','<div class="geo-logo"><b>G</b> GEO 研究工作台</div>');
  nav.insertAdjacentHTML('beforeend','<section class="g-path">'+Object.entries(menu).map(([k,label])=>'<button type="button" data-study-open="'+k+'">'+icon(paths[k])+label+'</button>').join('')+'</section>');
  nav.insertAdjacentHTML('afterend','<div class="g-history"><div class="g-over">研究会话<button id="g-new" title="新对话">＋</button></div></div><div class="g-team">'+links+'</div>');
  document.querySelector('.chat-toolbar').insertAdjacentHTML('afterbegin','<button type="button" id="g-home">研究首页</button>');
  document.querySelector('.chat-toolbar').insertAdjacentHTML('beforeend','<button id="g-space" type="button" title="切换研究概览">概览</button>');
  document.querySelector('.chat-main').insertAdjacentHTML('afterbegin','<div id="g-context"></div>');
  document.querySelector('#lobby .lobby-head').insertAdjacentHTML('beforeend','<div class="g-team">'+links+'</div><div id="g-feature"></div>');
  document.querySelector('#input').placeholder='针对当前发现继续提问，或说明你希望核对的证据…';
  document.querySelector('.chat-toolbar-title').textContent='研究助手';
  const move=()=>{
    const dest=document.querySelector(media.matches?'.g-history':'.chat-rail');
    dest.append(list);
  };
  move();media.addEventListener('change',move);
  $('g-new').onclick=()=>$('btn-new-chat').click();
  $('g-space').onclick=()=>document.body.classList.toggle('g-expanded');
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-inquiry]');
    if(b){$('input').value=b.dataset.inquiry;$('input').focus();}
  });
  function panel(s){
    const n=Object.values(s.answers).filter(x=>x.kind==='collect').length;
    const l=s.labs?.at(-1),pairs=l?.pairs||[],e=s.editions?.filter(x=>x.report).at(-1);
    const title=e?.summary?.[0],unresolved=pairs.filter(p=>p.direction==='不可比').length;
    const questions=new Set(Object.values(s.answers).filter(x=>x.kind==='collect').map(a=>a.qid)).size;
    const grouped=[...new Set(pairs.map(x=>x.model))];
    const phases=[...new Set(pairs.map(x=>x.phase))];
    const label=p=>!p?'待核':p.direction==='不可比'?'不可比':p.grades[0]===p.grades[1]?'均'+p.grades[0]:p.grades.join(' → ');
    const compare=pairs.length?'<div class="g-sub"><b>专项对照</b>'+open('pair','查看实验 ↗')+'</div><p>待验证假设 · '+esc(l.plan.hypothesis)+'</p><p><span>'+esc(l.verdict.label)+'</span>　'+pairs.length+' 对中有 '+unresolved+' 对不可比。以下按 '+esc(l.plan.low)+' → '+esc(l.plan.high)+' 展示。</p>'+
      '<div class="g-table"><table><thead><tr><th>模型</th>'+phases.map(p=>'<th>'+esc(({A:'首测',B:'倒序复测',C:'参照'})[p]||p)+'</th>').join('')+'<th>判断依据</th></tr></thead><tbody>'+
      grouped.map(m=>{const group=pairs.filter(x=>x.model===m);return '<tr><td>'+esc(model(m))+'</td>'+phases.map(p=>'<td>'+esc(label(group.find(x=>x.phase===p)))+'</td>').join('')+'<td>'+esc([...new Set(group.map(x=>x.reason||x.direction))].join('、'))+'</td></tr>';}).join('')+'</tbody></table></div>':'';
    return '<div class="g-intro"><div class="g-label">当前委托　/　'+esc(s.brand)+'　·　'+questions+' 道题　'+n+' 条首答</div>'+
      '<h1>'+esc(title?.title||s.goal)+'</h1><p>'+esc(title?.body||s.brief?.slice?.(0,200)||'先梳理业务范围，再安排问题生成与同题采集。')+'</p>'+
      (e?.changed?.length?'<p class="g-warn">报告部分证据有更新，请回到报告核对。</p>':'')+
      '<div class="g-btns">'+open(n?'answer':'scope',n?'核对原问与首答':'开始业务发现')+open('sample','选题与采集')+open('editions','报告与交付')+'</div>'+
      compare+'<div class="g-ask"><small>继续问研究助手</small><div class="g-btns">'+
      (unresolved?ask('为什么有 '+unresolved+' 对不可比？'):'')+ask(n?'哪些判断仍缺证据？':'这次应该先研究哪些需求？')+ask('下一轮最值得核对什么？')+'</div></div></div>';
  }
  function home(s,project){
    if(!s)return '<div class="g-intro"><div class="g-label">GEO　/　研究助手</div><h1>从一个研究问题开始</h1><p>'+esc(project)+' · 先讨论业务，或用一个品牌名建立委托。已有材料可在资料页上传。</p><div class="g-btns">'+open('create','建立研究委托')+ask('帮我从现有资料里梳理业务和研究空白')+'</div><div class="g-mobile">'+links+'</div></div>';
    return panel(s)+'<div class="g-mobile">'+links+'</div>';
  }
  function draw(s,project,data){
    const root=$('g-context'),side=$('study-side');
    root.innerHTML=s?'<div><b>'+esc(s.brand)+'</b><span> / '+esc(s.product)+'</span></div>'+open('scope','切换委托 ▾'):'';
    const holder=$('thread').querySelector(':scope > .g-start');
    if(holder)holder.innerHTML=home(s,project);
    if(!s){side.insertAdjacentHTML('afterbegin','<button class="g-close">收起概览 ×</button>');side.querySelector('.g-close').onclick=()=>document.body.classList.remove('g-expanded');return;}
    const r=s.editions?.filter(x=>x.report).at(-1),lab=s.labs?.at(-1);
    const calls=s.cells.filter(x=>x.attempt&&!x.local).length;
    const link=(o,title)=>o?'<a rel="noopener" href="/geo/api/v3/projects/'+encodeURIComponent(project)+'/reports/'+o.id+'/'+(o.pdf?'pdf':'html')+'?stage='+encodeURIComponent(s.id)+'" target="_blank">'+esc(title)+' ↗</a>':'';
    const counts=[['模拟问句',s.raw.length,'pool'],['首答记录',Object.values(s.answers).filter(x=>x.kind==='collect').length,'answer'],['方法版本',s.methods?.versions.length||0,'methods']];
    const chunks=side.innerHTML;
    side.innerHTML='<div class="g-summary"><h2>研究概览</h2><small>当前研究问题</small><h3>'+esc(s.goal)+'</h3>'+
      '<div class="g-progress"><span style="width:'+Math.min(100,calls/s.callLimit*100)+'%"></span></div><small>委托请求 '+calls+' / '+s.callLimit+' 次</small>'+
      '<div class="g-counts">'+counts.map(([k,v,a])=>'<button data-study-open="'+a+'"><b>'+v+'</b>'+k+'</button>').join('')+'</div>'+
      '<section><h3>证据与产物</h3>'+link(r?.report,'最新报告 · '+r?.stats.sources+' 份独立回答')+link(s.reports.at(-1),'首报 · 用户提问洞察')+link(lab?.reports.at(-1),'专项研究报告')+open('editions','查看版本与交付包 →')+'</section>'+
      '<section><h3>待核实的问题</h3>'+[...(r?.chapters?.map(x=>x.gap).filter(Boolean)||[]),...s.gaps].slice(0,2).map(g=>'<p>'+esc(g)+'</p>').join('')+open('special','查看专项研究 →')+'<button data-team="library">核对行业依据 →</button>'+'</section></div>'+
      '<details><summary>全部研究记录</summary>'+chunks+'</details>';
    side.insertAdjacentHTML('afterbegin','<button class="g-close">收起概览 ×</button>');
    side.querySelector('.g-close').onclick=()=>document.body.classList.remove('g-expanded');
  }
  window.GeoHome={home,draw};
})();
