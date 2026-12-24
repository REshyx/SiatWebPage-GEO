// Research navigation shares evidence and decisions, never launches a downstream job.
window.GeoResearchDesk=({stage,read,send,go,prepare,offline=false})=>{
  const labels={brand:'品牌研究',behavior:'提问洞察',recall:'AI 召回研究',roles:'竞争研究',evidence:'信源研究',special:'专项研究',strategy:'优化策略',inquiry:'研究组合'};
  const h=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const btn=(k,t,v='',cls='')=>'<button type="button" data-read data-br="'+k+'" data-v="'+h(v)+'" class="'+cls+'">'+h(t)+'</button>';
  const opt=(k,t,sel)=>'<option value="'+h(k)+'" '+(sel===k?'selected':'')+'>'+h(t)+'</option>';
  const select=(k,t,items,sel)=>'<select aria-label="'+h(t)+'" data-bf="'+k+'">'+items.map(x=>opt(x[0],x[1],sel)).join('')+'</select>';
  const group=(t,c,extra='')=>'<article><div class="br-flex br-between"><h3>'+t+'</h3>'+extra+'</div>'+c+'</article>';
  const note=s=>'<div class="br-note">'+h(s)+'</div>',row=html=>'<div class="br-flex">'+html+'</div>';
  const stamp=at=>new Date(at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}).slice(0,-3);
  const uniq=a=>[...new Set(a)],hits=a=>a.filter(x=>x.full).length, ratio=a=>a.length?hits(a)+' / '+a.length:'—';
  const by=(a,key)=>a.reduce((m,x)=>{(m[x[key]]??=[]).push(x);return m},Object.create(null));
  const field=(k,t,v='',rows=2)=>'<label>'+h(t)+'<textarea rows="'+rows+'" data-bf="'+k+'">'+h(v)+'</textarea></label>';
  const tag=t=>'<span class="br-pill">'+h(t)+'</span>';
  let root,tab,owner,seq=0,data,d,version='',mode='',show=false,review=null,code='',filter='choice',keyword='',kind='',host='',cursor=0,plan={},err='',busy=false;
  const val=k=>root?.querySelector('[data-bf="'+k+'"]')?.value||'';
  const active=()=>Object.values(Object.fromEntries((data?.decisions||[]).map(x=>[x.thread,x]))).reverse();
  const relevant=()=>active().filter(x=>x.source===tab||x.target===tab);
  const isLive=()=>['running','queued','paused','unknown'].includes(stage().status);
  function head(){
    const stats=data.stats,t=stats.choice,p=d?.summary;
    const metric=(name,x,y)=>'<div><span>'+h(name)+'</span><strong>'+(y?x+' <em>/ '+y+'</em>':'—')+'</strong><i><u style="width:'+(y?100*x/y:0)+'%"></u></i></div>';
    return '<div class="br-hero"><div><div class="br-kicker">品牌品效诊断　/　当前委托</div><h2>'+h(stage().brand)+'</h2><p>'+h([data.region,...data.names.slice(1),stats.all.total+' 份完整首答'].filter(Boolean).join(' · '))+'</p></div><div class="br-kpis">'+
      metric('点名时写出全名',stats.named.full,stats.named.total)+metric('未点名选购写出全名',t.full,t.total)+metric('有可定位引用',stats.all.cited,stats.all.total)+'</div></div>'+
      note('以上按完整首答统计。写出全名不代表推荐，可定位引用含其他主体。未采集时显示横线。')+
      '<div class="br-flex br-between br-nav">'+row([['summary','综合诊断'],['assets','互联网存在位'],['answers','原答对照'],['journal','研究发现 · '+active().length]].map(([k,t])=>btn('mode',t,k,mode===k?'sel':'')).join(''))+
      (!offline?btn('mode','＋ 新调查','plan','main'):'')+'</div>'+
      (d&&['summary','assets'].includes(mode)?'<div class="br-flex br-between br-versions">'+select('version','调查版本',data.versions.map(x=>[x.id,stamp(x.at)+' · '+x.id.slice(-5)+' · '+x.state+(x.old?' · 历史依据':'')]),d.id)+
       (d.old?tag('依据已变化，仅供回看'):!offline&&d.state!=='执行中'&&data.rows.length?btn('use','引用这版调查 →',d.id):'')+'</div>':'');
  }
  function survey(){
    const s=stage(),online=s.mode==='live';
    if(!Object.keys(plan).length)plan={focus:s.goal.slice(0,300),queries:'',seeds:'',pages:'0',ai:false};
    const priors=(s.inquiry?.runs||[]).filter(x=>!x.stale);
    return group('互联网存在位调查',note('默认只整理已有首答中标题命中品牌的链接。需要扩展时可增加公开检索、指定网址、网页抽查或一次诊断。')+
      field('focus','调查问题',plan.focus)+(priors.length?'<label>已有研究 · 选择后随本版保留，开启模型时发送摘要和发现</label>'+select('prior','参考已有研究',[['','独立调查'],...priors.map(x=>[x.id,stamp(x.at)+' · '+(x.focus||'程序复算').slice(0,30)])],plan.prior):'')+
      (online?row(btn('template','填入建议检索词')+btn('clear','仅本地整理'))+
      field('queries','公开检索词 · 每行一条，最多 5 条。仅将这些检索词发往搜索服务',plan.queries,3)+field('seeds','指定公开网址 · 每行一个，最多 8 个，优先抽查',plan.seeds)+
      row('<label>最多抽查 '+select('pages','抽查数量',Array.from({length:11},(_,i)=>[String(i),i+' 页']),plan.pages)+'</label><label><input type="checkbox" data-bf="ai" '+(plan.ai?'checked':'')+'> 由模型综合判读一次</label>')+
      note('网页优先覆盖不同渠道和主机。仅抓公开 HTML 或文本，保留正文节选。开启判读将发送调查问题、主体信息、汇总数据及前 24 个候选节选。'):'')+
      '<div data-cost class="br-box"></div>'+btn('start','确认范围并保存调查','','main')+btn('mode','返回','summary'));
  }
  const split=k=>uniq((plan[k]||'').split('\n').map(x=>x.trim()).filter(Boolean));
  function cost(){
    const q=split('queries').length,p=+plan.pages,a=+plan.ai;
    root.querySelector('[data-cost]').textContent='公开检索 '+q+' 次　·　网页读取最多 '+p+' 次　·　模型 '+a+' 次　/　合计上限 '+(q+p+a)+' 次';
    return {queries:split('queries'),seeds:split('seeds'),pages:p,ai:plan.ai,focus:plan.focus,prior:plan.prior,confirmed:true,calls:q+p+a};
  }
  function summary(){
    const s=stage(),stats=data.stats,topics=by(data.rows.filter(x=>x.choice),'topic');
    const cuts=Object.entries(topics).map(([k,a])=>'<button class="br-bar" data-br="topic" data-v="'+h(k)+'"><span>'+h(k)+'</span><i><u style="width:'+100*hits(a)/a.length+'%"></u></i><b>'+ratio(a)+'</b></button>').join('');
    const diagnosis=d?d.notes.map((x,i)=>'<section><div class="br-flex br-between"><b>'+h(x.topic)+'</b>'+tag(labels[x.target])+'</div><p>'+h(x.text)+'</p>'+row(x.refs.map(k=>btn('proof',k,k,'code')).join(''))+note('可验证问题 · '+x.next)+
       row((!d.old?btn('suggest','评议与转交',''+i):'')+(!offline&&!d.old?btn('route','去'+labels[x.target],x.target):''))+'</section>').join(''):'';
    const hints=(s.inquiry?.runs||[]).find(x=>!x.stale);
    const articles=(hints?.findings||[]).map(x=>{
      const judgment=hints.notes?.find(n=>n.key===x.key);
      return '<details><summary>'+h(labels[x.key])+'　'+h(x.title)+'</summary><p>'+h(x.summary)+'</p>'+note(judgment?.finding||'仅程序统计')+(judgment?note('反例与限制 · '+judgment.counter)+note('下一步 · '+judgment.action)+row(judgment.refs.map(k=>data.rows.some(x=>x.code===k)?btn('answer',k,k,'code'):tag(k+' · 复测')).join(''))+
      (data.noTruncation&&/回答.{0,6}截断/.test(judgment.finding)?'<div class="br-box">待复核 · 采集记录没有截断标记。模型所见的节选可能不完整，不能判为原答截断。</div>':''):'')+(!offline?btn('finding','评议与转交',hints.id+'|'+x.key):'')+'</details>'}).join('');
    const journal=s.journal||[],sites=journal.filter(x=>x.kind==='site'),perf=journal.filter(x=>x.kind==='metric');
    const accepted=active().filter(x=>x.status==='采纳'&&x.basis===data.basis);
    return '<div class="br-grid"><div>'+group('互联网存在位',d?profile()+btn('mode','查看网页与引用 →','assets'):note('还没有调查版本。无需先采集问答，可以从品牌名称和公开网页开始。')+btn('mode','设置调查范围','plan'))+
      group('用户没有点名时',cuts?note('选购场景 · 全名出现份数 / 完整首答，点击回查原问。')+cuts:note('没有可识别的未点名选购样本。'))+
      group('主体与业务边界','<p>'+h(s.brief||s.goal)+'</p>'+note('本次委托 · '+(s.attachments?.length||0)+' 份材料，'+journal.filter(x=>x.kind==='fact').length+' 条事实登记，'+sites.length+' 条站点记录，'+perf.length+' 条业务指标。')+
       (!sites.length&&!perf.length?note('到站、咨询与转化尚无依据。'):note('业务结果按发布版本核验，页面命中不能用作成交归因。'))+(!offline?row(btn('route','核定事实','facts')+btn('route','业务指标','strategy')):''))+'</div><div>'+
      group('研究判断', (d?.prior?note('参考已有研究 · '+d.prior.id.slice(-6)):'')+(d?'<p>'+h(d.focus)+'</p>'+note('版本内未点名选购全名出现 '+d.stats.choice.full+' / '+d.stats.choice.total+' · '+d.state+' · '+(d.ai?'模型初读，待人工核实':'程序整理')):'')+
       (diagnosis||note('暂无模型判断，可直接查看原文并记录自己的发现。'))+(d?d.jobs.filter(x=>x.error).map(x=>note(x.error)).join(''):'')+
       accepted.map(x=>'<section>'+tag('已采纳 · '+labels[x.source])+' '+h(x.text)+'</section>').join(''))+
      group('其他方向的研究成果',articles||note('暂无有效研究版本。可从任一方向开始，结果按需引用。'),offline?'':btn('route','研究组合 →','inquiry'))+'</div></div>';
  }
  function profile(){
    const p=d.summary;
    return '<div class="br-numbers">'+[['候选网址',p.urls],['已抽查',p.attempted],['读到正文',p.read],['页面命中',p.mentions]].map(([k,n])=>'<div><strong>'+n+'</strong>'+k+'</div>').join('')+'</div>'+
     note('覆盖 '+p.domains+' 个主机名。'+p.linked+' 个候选网址有首答引用位置。主机数不代表独立信源数。')+
     Object.entries(p.channels).sort((a,b)=>b[1]-a[1]).map(([k,n])=>'<button class="br-bar" data-br="channel" data-v="'+h(k)+'"><span>'+h(k)+'</span><i><u style="width:'+100*n/p.urls+'%"></u></i><b>'+n+'</b></button>').join('')+
     note('渠道按网址初分。仅表示样本分布，不能推算全网覆盖率。');
  }
  const flag=a=>!a.page?'未抽查':a.page.status!=='已读取'?a.page.status:a.page.hit?'页面命中':'页面未命中';
  function assets(){
    if(!d)return group('暂无调查',note('先保存一版调查。'));
    const owner=new Map();
    for(const x of active().reverse())if(x.version===d.id&&['品牌自有','第三方','无关'].includes(x.status))owner.set(x.ref,x.status);
    const list=d.assets.filter(x=>(!host||x.kind===host)&&(!kind||flag(x)===kind)&&(!keyword||[x.code,x.host,x.title,x.snippet,x.page?.excerpt].join(' ').toLowerCase().includes(keyword.toLowerCase())));
    const all=d.assets;
    return group('发现与查证',profile()+note('首答中的网址去重后 '+d.urlCount+' 个，标题命中 '+d.titleHits+' 个，最多取 180 个。公开检索每词最多 8 条，标题或摘要须命中品牌或别名。依据链接去重，跨组可重叠。')+
      d.searches.map(x=>note(x.query+'　·　'+(x.status?x.engine+' 返回 '+x.returned+' 条，入选 '+x.results.length+' 条　'+x.status:'未完成'))).join('')+
      note('模型使用量 · '+d.jobs.reduce((n,j)=>n+(j.usage?.total_tokens||0),0)+' tokens。按服务器取得的网页文本前 14000 字核对，含标题与导航，命中不代表支持主张，网页读取时间晚于原答。')+
      note('人工认定自有 '+[...owner.values()].filter(x=>x==='品牌自有').length+' 页。网页归属、内容事实和推荐需要分别核实。'))+
      group('网址证据 · '+list.length,row(select('host','渠道',[['','全部渠道'],...Object.keys(d.summary.channels).map(x=>[x,x])],host)+select('kind','核对结果',[['','全部状态'],...uniq(all.map(flag)).map(x=>[x,x])],kind)+
        '<input data-bf="keyword" placeholder="编号、标题、域名或正文" value="'+h(keyword)+'">'+btn('search','搜索')+btn('reset','清除'))+
        list.slice(cursor,cursor+10).map(a=>'<section><div class="br-flex">'+tag(a.code)+'<a target="_blank" rel="noopener noreferrer" href="'+h(a.url)+'">'+h(a.title||a.host)+' ↗</a>'+tag(flag(a))+tag(owner.get(a.code)||'归属待核')+'</div>'+
          note([a.host,a.kind,a.sources.join(' / '),'首答关联 '+a.answers.length+' 份','可定位 '+a.cited.length+' 份'].join(' · '))+
          (a.page?.excerpt?'<blockquote>'+h(a.page.excerpt)+'</blockquote>':'')+
          (a.page?note([stamp(a.page.at),a.page.http?'HTTP '+a.page.http:'',a.page.error,a.page.title,a.page.hash?'内容摘要 '+a.page.hash.slice(0,12):''].filter(Boolean).join('　')):'')+
          (a.snippet?note('检索摘要 · '+a.snippet):'')+
          row(a.answers.map(k=>btn('answer',k,k,'code')).join('')+(!d.old&&d.state!=='执行中'?btn('asset','核定归属 / 评议',a.code):'')+
          (!offline?btn('seed','加入下次抽查',a.code):''))+'</section>').join('')+row((cursor?btn('prev','上一页'):'')+(cursor+10<list.length?btn('next','下一页'):'')));
  }
  function answers(){
    const a=data.rows;
    if(!a.length)return group('暂无完整首答',note('有采集结果后可以逐题核对。'));
    const list=a.filter(x=>(filter==='all'||filter==='choice'&&x.choice||filter==='named'&&x.named||filter==='open'&&!x.named||filter==='topic'&&x.topic===keyword&&x.choice));
    let r=list.find(x=>x.code===code)||list[0];code=r?.code||'';
    const qs=by(list,'qid');
    const options=[['all','全部首答'],['choice','未点名选购'],['named','点名'],['open','未点名']];
    if(filter==='topic')options.push(['topic',keyword]);
    const top=row(select('filter','样本范围',options,filter)+note('全名出现 '+ratio(list)+'　·　同题各平台一起核对'));
    if(!r)return group('原答对照',top+note('这个范围暂无记录。'));
    const other=list.filter(x=>x.qid!==r.qid);
    const cells=Object.entries(qs).map(([q,arr])=>'<button class="br-q '+(r.qid===q?'sel':'')+'" data-br="answer" data-v="'+h(arr[0].code)+'"><span>'+h(q)+'</span><span>'+h(arr[0].question)+'</span><b>'+hits(arr)+'/'+arr.length+'</b></button>').join('');
    const judged=active().filter(x=>x.answer===code&&x.basis===data.basis);
    return '<div class="br-grid">'+group('样本范围',top+'<div class="br-scroll">'+cells+'</div>')+
     group(h(r.question),row(qs[r.qid].map(x=>btn('answer',x.model+' · '+x.code,x.code,x.code===code?'sel':'')).join(''))+
      note([r.topic,r.task,r.full?'出现全名':'未出现全名','基线角色 '+r.label,r.bound+' 条定位引用'].join(' · '))+
      '<div class="br-text" data-body>载入原答…</div>'+row(btn('judge','改判 / 评议',code,'main')+btn('isolate','单列整题',code))+
      note('当前筛选内若单列 '+r.qid+'，全名出现 '+ratio(list)+' → '+ratio(other)+'。探索口径不改变基线。')+
      judged.map(x=>note(labels[x.source]+' · '+x.status+' '+(x.role||'')+'　'+x.reason)).join(''))+'</div>';
  }
  function journal(){
    const arr=tab==='brand'||tab==='inquiry'?active():relevant();
    return group('研究发现 · '+arr.length,note('只在本委托留存。采纳、质疑和改判分别记录，不回写原答。选择方向或引用时不会自动运行。')+
     (arr.length?arr.map(x=>{
       const old=x.basis!==data.basis,versions=data.decisions.filter(v=>v.thread===x.thread);
       const valid=stage().inquiry?.references?.some(v=>v.id===x.id);
       return '<section>'+row(tag(x.status+(x.role?' · '+x.role:''))+h(labels[x.source]+' → '+labels[x.target])+' '+(old?tag('历史依据'):'')+note(stamp(x.at)))+
       '<b>'+h(x.text)+'</b><p>'+h(x.reason)+'</p>'+
       (x.scope?note('未点名选购全名出现 '+x.scope.before.full+'/'+x.scope.before.total+' → '+x.scope.after.full+'/'+x.scope.after.total+' · '+x.scope.topic+' '+x.scope.topicBefore.full+'/'+x.scope.topicBefore.total+' → '+x.scope.topicAfter.full+'/'+x.scope.topicAfter.total):'')+
       row((x.answer?btn('answer',x.answer+' · '+x.qid,x.answer,'code'):'')+(x.version?btn('version',x.ref+' · 调查 '+x.version.slice(-5),x.version):'')+
       (!old?btn('revise','追加意见',x.id):'')+(!offline&&!old?btn('route','去'+labels[x.target],x.target)+(valid&&data.rows.length?btn('use','带入研究组合',x.id,'main'):''):''))
       +'<details><summary>依据及处理历史 · '+versions.length+'</summary>'+note(x.question||x.original||x.suggestion?.text||'')+Object.entries(x.proof||{}).map(([k,t])=>note(k+'　'+t)).join('')+versions.map(v=>note(stamp(v.at)+' · '+v.status+' '+(v.role||'')+' · '+v.text+' / '+v.reason)).join('')+'</details></section>';
     }).join(''):note('从网页、原答或研究结果中选择一项开始评议。'))+btn('export','导出研究记录'));
  }
  function editor(){
    const x=review;
    let choices=['待核','采纳','质疑','退回'];
    if(x.code)choices.push('角色改判','单列对照','恢复纳入');
    if(x.ref?.startsWith('W'))choices.push('品牌自有','第三方','无关');
    return group('人工评议 · '+h(labels[x.source]),note(x.caption)+(x.code?'<details><summary>评议时回看原答</summary><div class="br-text" data-body>载入原文…</div></details>':'')+field('text','发现或判断',x.text)+field('reason','依据、异议或待验证问题',x.reason)+
      row(select('status','处理方式',choices.map(y=>[y,y]),x.status)+(x.status==='角色改判'?select('role','改判角色',['待复核','未提及','提及','候选','明确推荐','劝退','主体待核'].map(y=>[y,y]),x.role):'')+' 转交 '+select('target','下一研究方向',Object.entries(labels),x.target))+
      note('仅保存此方向意见。单列将同题全部首答作为对照，带入研究时并列原始和探索口径。正式复测须预先锁定规则。')+
      row(btn('save','保存意见','','main')+btn('dismiss','取消')));
  }
  function paint(scroll=false){
    const current=root;
    if(!data||!current?.isConnected)return;
    d=data.study;
    let html=tab==='brand'?head():show?row(btn('toggle','收起评议')+btn('mode','查看原答','answers')+btn('mode','关联发现 · '+relevant().length,'journal')):'';
    if(show||tab==='brand'){
      if(review)html+=editor();
      else html+=({summary,assets,answers,journal,plan:survey})[mode]();
    }
    current.hidden=!html&&!err;
    current.innerHTML=html+'<div class="br-err" role="alert">'+h(err)+'</div>';
    if(current.querySelector('[data-cost]'))cost();
    const body=current.querySelector('[data-body]');
    if(body)read({answer:review?.code||code}).then(x=>body.textContent=x.text).catch(e=>body.textContent=e.message);
    if(scroll)current.scrollIntoView({block:'start'});
  }
  function finding(k){
    const [run,direction]=k.split('|'),r=stage().inquiry.runs.find(x=>x.id===run),f=r?.findings.find(x=>x.key===direction);
    if(!f)return;
    root.hidden=false;show=true;review={run,direction,source:direction,target:'strategy',status:'待核',caption:f.title,text:r.notes.find(n=>n.key===direction)?.finding||f.summary,reason:''};if(!data)load().then(()=>root.scrollIntoView({block:'start'}));else paint(true);
  }
  async function load(){
    const n=++seq,node=root;
    try{
      const result=await read(version?{version}:{});
      if(n!==seq||!node.isConnected)return;
      data=result.desk;paint();
    }catch(e){if(n===seq)node.textContent=e.message}
  }
  function reset(){host=keyword=kind='';cursor=0}
  function mount(node,k){
    const s=stage();
    if(s.id!==owner){owner=s.id;version='';plan={};code='';review=null;data=null;reset()}
    if(root&&tab!==k){review=null;show=false;mode='';reset()}
    tab=k;root=node;err='';
    if(!mode)mode=k==='brand'?'summary':'answers';
    if(!code)filter='choice';
    if(filter==='topic'&&!keyword)filter='choice';
    node.oninput=e=>{
      const key=e.target.dataset.bf;
      if(!key)return;
      if(review)review[key]=e.target.value;
      else if(mode==='plan'){plan[key]=key==='ai'?e.target.checked:e.target.value;cost()}
    };
    node.onchange=e=>{
      const key=e.target.dataset.bf,v=e.target.value;
      if(!key)return;
      if(mode==='plan'&&!review){plan[key]=key==='ai'?e.target.checked:v;cost();return}
      if(review){review[key]=v;if(key==='status')paint();return}
      if(key==='version'){version=v;reset();load();return}
      if(key==='filter')filter=v;else if(key==='kind')kind=v;else if(key==='host')host=v;else return;
      cursor=0;paint()
    };
    node.onclick=async e=>{
      const b=e.target.closest('[data-br]');if(!b||busy)return;
      if(!data){
        if(b.dataset.br==='route')return go(b.dataset.v);
        if(!['mode','toggle'].includes(b.dataset.br))return;
        mode=b.dataset.br==='toggle'?'answers':b.dataset.v;show=true;return load();
      }
      const k=b.dataset.br,v=b.dataset.v,r=data.rows.find(x=>x.code===v);
      err='';
      try{
        if(k==='route')return go(v);
        if(k==='toggle'){show=!show;mode='answers';review=null}
        if(k==='mode'){mode=v;show=true;review=null;reset()}
        if(k==='template')plan.queries=data.queries.join('\n');
        if(k==='clear')Object.assign(plan,{queries:'',pages:'0',ai:false,seeds:''});
        if(k==='seed'){plan={focus:d.focus,queries:'',seeds:d.assets.find(x=>x.code===v).url,pages:'1',ai:false};mode='plan'}
        if(k==='search'){keyword=val('keyword').trim();cursor=0}
        if(k==='reset')reset();
        if(k==='next'||k==='prev')cursor+=k==='next'?10:-10;
        if(k==='channel'){reset();host=v;mode='assets'}
        if(k==='topic'){keyword=v;filter='topic';mode='answers'}
        if(k==='answer'){if(mode!=='answers'||filter!=='topic'&&filter!=='all'&&!(filter==='choice'&&r?.choice||filter==='named'&&r?.named||filter==='open'&&!r?.named))filter='all';mode='answers';code=v}
        if(k==='proof'){reset();if(v==='A1'&&d.old){mode='summary';err='该版本完整首答 '+d.stats.all.total+' 份，全名出现 '+d.stats.all.full+' 份，当前委托已变更。'}else if(v==='A1'){mode='answers';filter='all'}else{mode='assets';keyword=v}}
        if(k==='version'){version=v;mode='summary';return load()}
        if(k==='suggest'){
          const x=d.notes[+v];review={source:'brand',version:d.id,ref:'N'+(+v+1),text:x.text,caption:x.topic,reason:x.next,status:'待核',target:x.target}
        }
        if(k==='asset'){
          const x=d.assets.find(a=>a.code===v);review={source:'brand',version:d.id,ref:v,text:(x.title||x.url).slice(0,480),caption:x.host+' · '+flag(x),reason:'',status:'待核',target:'evidence'}
        }
        if(k==='judge'||k==='isolate')review={source:tab,code:v,text:r.question.slice(0,480),caption:v+' / '+r.model+' · '+r.qid,reason:'',status:k==='judge'?'角色改判':'单列对照',role:'待复核',target:k==='judge'?'recall':'behavior'};
        if(k==='revise'){
          const x=active().find(x=>x.id===v);
          review={source:x.source,code:x.answer,version:x.version,ref:x.ref,run:x.run,direction:x.direction,parent:x.id,caption:x.reason,text:x.text,status:x.status,role:x.role,target:x.target,reason:''};
        }
        if(k==='dismiss')review=null;
        if(k==='finding')return finding(v);
        if(k==='use'){
          const x=active().find(a=>a.id===v);
          return prepare(v,x?.target||'inquiry',x?.text||d?.focus||'');
        }
        if(k==='export'){
          const url=URL.createObjectURL(new Blob([JSON.stringify({brand:s.brand,version:d,decisions:data.decisions},null,2)],{type:'application/json'}));
          const a=document.createElement('a');a.href=url;a.download=s.brand+'-研究依据.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return;
        }
        if(k==='start'||k==='save'){
          if(isLive())throw Error('当前任务尚未结束。');
          if(k==='save'&&(!review.text.trim()||!review.reason.trim()))throw Error('请填写研究判断和依据。');
          busy=true;b.disabled=true;
          const args=k==='start'?cost():{...review};
          const id=s.id;
          const ok=await send(k==='start'?'brandStudy':'researchDecision',args);
          if(ok&&stage()?.id===id){
            version='';review=null;mode=k==='start'?'summary':'journal';show=true;reset();await load();
          }
          return;
        }
        paint(['mode','channel','proof','topic','suggest','asset','revise','seed','judge','isolate'].includes(k));
      }catch(ex){const error=node.querySelector('.br-err');if(error)error.textContent=ex.message}
      finally{busy=false;b.disabled=false}
    };
    if(k!=='brand'&&!show&&!review){
      ++seq;data=null;
      node.hidden=true;
      return;
    }
    node.hidden=false;node.innerHTML=note('正在整理研究依据…');
    load();
  }
  function openPanel(key){
    show=true;mode=key;review=null;root.hidden=false;reset();
    if(data)paint(true);else load().then(()=>root.scrollIntoView({block:'start'}));
  }
  return {mount,finding,openPanel,supports:k=>Object.hasOwn(labels,k)};
};
