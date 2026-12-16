(() => {
  'use strict';
  const $=id=>document.getElementById(id), dialog=$('study'), side=$('study-side');
  const esc=v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
  const tag=t=>'<span class="st-tag">'+esc(t)+'</span>';
  const note=t=>'<p><small>'+esc(t)+'</small></p>';
  const card=(t,h)=>'<div class="st-card">'+(t?'<h3>'+esc(t)+'</h3>':'')+h+'</div>';
  const btn=(a,t,primary=false,k='')=>'<button type="button" data-act="'+a+'" data-key="'+esc(k)+'" class="'+(primary?'primary':'')+'">'+esc(t)+'</button>';
  const opt=(v,t,on=false)=>'<option value="'+esc(v)+'" '+(on?'selected':'')+'>'+esc(t)+'</option>';
  const short=m=>({deepseek:'DeepSeek',qwen:'千问',ark:'豆包'})[m?.split('/')[0]]||m||'';
  const field=(id,label,v='',type='text')=>'<label>'+esc(label)+'<input type="'+type+'" id="st-'+id+'" value="'+esc(v)+'"></label>';
  const area=(id,label,v='',rows=3)=>'<label>'+esc(label)+'<textarea rows="'+rows+'" id="st-'+id+'">'+esc(v)+'</textarea></label>';
  const val=id=>$('st-'+id)?.value.trim()||'';
  const num=id=>Number(val(id));
  const meter=(a,b)=>'<div class="st-meter"><i style="width:'+100*a/Math.max(1,b)+'%"></i></div>';
  const addr=()=> 'v3/projects/'+encodeURIComponent(project)+'/';
  const path=(op)=>'/geo/api/'+addr()+op+'?stage='+encodeURIComponent(stage||'');
  const mode=v=>({native:'原问',cite:'索引提问'})[v]||v;
  const search=v=>({native:'有检索轨迹',unconfirmed:'未确认检索',none:'未检索',tools:'工具检索'})[v]||v;
  const names={create:'委托',scope:'业务发现',pool:'提问',sample:'选题与采集',answer:'回答分析',report:'首报',special:'专项研究',editions:'报告与交付',methods:'方法与工具',log:'记录'};
  const tasks={discover:'业务发现',signal:'公开联想',generate:'模拟',classify:'归纳',collect:'采集',review:'评审',follow:'追问',repeat:'复测',report:'首报'};
  const failText=x=>x==='TimeoutError'?'接口超时，已发费用待核':x;
  const status={ready:'待规划',queued:'排队中',running:'执行中',paused:'已暂停',cancelled:'已取消',done:'本轮结束',failed:'失败',unknown:'待对账',blocked:'待补齐'};
  let project='',stage='',data={},s=null,tab='',timer=0,sequence=0,pending=false,current='',detail=null,draft={},lastError='';
  const labels=['未提及','提及','候选','明确推荐','劝退','主体待核','待复核'];
  const live=()=>['running','queued'].includes(s?.status)||s?.cells.some(j=>j.state==='running');
  const failures=()=>s?.cells.filter(j=>['failed','blocked'].includes(j.state)&&!j.replaced&&!j.kind.startsWith('method'))||[];
  const answers=()=>Object.values(s?.answers||{}).sort((a,b)=>[a.qid,a.kind,a.model].join('|').localeCompare([b.qid,b.kind,b.model].join('|'),'en'));
  const manifest=()=>s?.manifests.at(-1);
  const next=()=>!s?'create':s.reports.length?'report':answers().length?'answer':s.pool.length?'sample':s.brief?'pool':'scope';
  const counts=items=>{const c=new Map();for(const v of items)c.set(v,(c.get(v)||0)+1);return [...c].sort((a,b)=>b[1]-a[1]);};
  const links=r=>'<div class="st-row"><a target="_blank" rel="noopener" href="'+path('reports/'+r.id+'/html')+'">审阅 HTML</a>'+(r.pdf?'<a class="primary" href="'+path('reports/'+r.id+'/pdf')+'">下载 PDF</a>':'可打印 HTML')+'</div>';
  const stats=()=>[['模拟问句',s.raw.length],['候选题',s.pool.length],['有效首答',answers().filter(a=>a.kind==='collect').length]].map(([k,n])=>'<div class="st-stat">'+k+'<b>'+n+'</b></div>').join('');
  const request=async(url,body)=>{
    const res=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'});
    const j=await res.json();
    if(!res.ok||!j.ok)throw new Error(j.error||'请求未成功');
    return j;
  };
  const addon=window.SpecialStudy({esc,btn,tag,opt,note,card,field,area,val,num,short,search,send,path,request,render,live,links,stage:()=>s,
    clear(){ for(const k of Object.keys(draft))if(k.startsWith('special'))delete draft[k]; }});
  const editions=window.EditionStudy({esc,btn,tag,opt,note,card,field,area,val,num,short,search,send,path,request,render,live,links,stage:()=>s,
    clear(){ for(const k of Object.keys(draft))if(k.startsWith('editions'))delete draft[k]; }});
  const methods=window.MethodStudy({esc,btn,tag,opt,note,card,field,area,val,num,short,send,render,stage:()=>s,
    clear(){ for(const k of Object.keys(draft))if(k.startsWith('methods'))delete draft[k]; }});
  Object.assign(tasks,addon.types,{methodDesign:'拟定方法',methodJudge:'角色对照',methodTest:'隔离计算',edWrite:'综合研判与写作',edReview:'独立审读',edWeave:'跨章研判'});
  status.skipped='条件未触发';
  function remember(){
    if(!dialog.querySelector('#st-scroll'))return;
    for(const el of dialog.querySelectorAll('#st-scroll [id]'))if(el.matches('input,textarea,select'))draft[tab+el.id]=el.type==='checkbox'?el.checked:el.value;
  }
  function renderSide(){
    const report=s?.reports.at(-1), recent=s?.labs?.at(-1)?.reports.at(-1), last=s?.editions?.at(-1);
    document.body.classList.toggle('st-managed',data.stages.some(x=>x.mode==='live'));
    side.innerHTML='<div class="st-eyebrow">GEO　 /　阶段研究</div><h2>研究与交付</h2>'+
      (s?'<div class="st-row">'+tag(status[s.status])+esc(s.brand)+'</div><p>'+esc(s.goal)+'</p>'+card('',stats())+
        (failures().length?'<div class="st-note">'+failures().length+' 项待处理</div>':'')+btn('open','查看'+names[next()]+'　→',true)+
        (s.mode==='live'&&answers().length?'<div class="st-line">'+btn('open','报告与交付',true,'editions')+
            (last?note((last.report?'最新交付':'最新草稿')+' · '+last.chapters.length+' 章　'+last.stats.sources+' 份独立回答'+(last.changed.length?'　证据已变化':''))+
             (last.report?links(last.report):''):'')+'</div>':'')+
        (s.raw.length?'<div class="st-line">'+btn('open',s.labs?.length?'查看专项研究':'追加专项研究',false,'special')+(recent?links(recent):'')+'</div>':'')+
        (report?'<div class="st-line"><b>首报 · 第 '+report.version+' 版</b>'+links(report)+(report.stale?note('证据已有更新'):'')+'</div>':'')+
        '<div class="st-line">'+btn('open','方法与工具',false,'methods')+'</div>'+
        note('已发 '+s.cells.filter(x=>x.attempt&&!x.local).length+' 次请求 · '+s.reports.length+' 份首报 · '+s.editions.length+' 个研判版本'):
        '<p>从品牌或一份资料开始，了解人们会怎样提问，核对三家 AI 的实际回答。</p>'+btn('open','新建研究　→',true)+note('提交研究范围后再确认采集用量。'));
  }
  let lastStage='';
  async function refresh(keep=true){
    const id=++sequence;
    clearTimeout(timer);
    if(!project)return;
    try{
      const cursor=keep&&s?.id===stage?s.events.at(-1)?.n||0:0;
      const result=await request(path('workspace')+'&after='+cursor);
      if(cursor&&result.stage&&result.stage.id===s?.id)result.stage.events=[...s.events,...result.stage.events].slice(-300);
      if(id!==sequence)return;
      if(keep)remember();
      data=result;s=data.stage||null;stage=s?.id||'';
      renderSide();
      GeoHome.draw(s,project,data);
      if(lastStage!==stage){lastStage=stage;document.dispatchEvent(new CustomEvent('geo-context'));}
      if(dialog.open)render();
      if(live())timer=setTimeout(refresh,3000);
    }catch(e){
      if(id!==sequence)return;
      side.innerHTML=note('研究计划暂时不可用')+btn('refresh','重试');
      if(dialog.open&&$('st-alert'))$('st-alert').textContent=e.message;
      timer=setTimeout(refresh,12000);
    }
  }
  async function send(action,args={},target=''){
    if(pending)return;
    pending=true;
    clearTimeout(timer);
    const pid=project;
    const key=crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
    const body={action,key,stage,rev:s?.rev,...args};
    try{
      let r;
      try{r=await request('/geo/api/'+addr()+'commands',body);}
      catch(e){if(!(e instanceof TypeError)||pid!==project)throw e;r=await request('/geo/api/'+addr()+'commands',body);}
      if(pid!==project)return;
      stage=r.stage;lastError='';detail=null;current='';
      if(target)tab=target;
      if(action.startsWith('lab')||action.startsWith('ed'))draft={};
      if(['create','edit','preview','candidate','label','questions','start'].includes(action))draft={};
      await refresh(false);
    }catch(e){
      lastError=e.message;
      if(pid===project)await refresh();
    }finally{pending=false;}
  }
  function create(){
    return card('新建提问洞察委托',field('brand','研究对象',project.startsWith('测试-')?'':project)+area('goal','想了解什么（可选）')+
      field('exclude','排除范围（可选）')+'<label>使用本项目资料<select id="st-source">'+opt('','只用品牌和目标')+data.files.map(x=>opt(x,x)).join('')+'</select></label>'+
      note('不确定客户身份也可以开始。选用资料后，业务发现会将提取的文字发给研究模型。请选有研究授权的资料。启用后旧采集改为只读，原有记录仍可查看。')+
      btn('create','建立委托',true));
  }
  function scope(){
    const replay=s.mode==='replay';
    let h=card(s.brand,esc(s.goal)+note('资料 · '+(s.source||'未指定')+'　排除 · '+(s.exclude||'无'))+
      (!s.raw.length?'<label><input type="checkbox" id="st-web" checked> 同步查询百度、360 和必应的品牌联想</label>'+
      btn('discover',s.brief?'重新发现':'开始业务发现',true)+note('业务发现 1 次模型请求。选中公开联想将另发 3 次公开请求。'):''));
    if(!s.raw.length&&data.batches.length&&!s.cells.length)h+=card('历史数据回放','<select id="st-batch">'+data.batches.map(x=>opt(x.id,x.id+' · '+x.count+' 答')).join('')+'</select>'+btn('replay','只读回放 · 无模型费用'));
    if(!replay){
      h+=card('给生成模型的简述',!s.raw.length?area('brief','仅提供必要业务线索，去除具名竞品和个人信息',s.brief,5)+btn('edit','确认简述并选生成数量',true):esc(s.brief));
      h+='<div class="st-grid">'+s.lines.map(r=>card(r.name,esc(r.basis)+note('待核 · '+r.uncertain))).join('')+'</div>';
      if(s.gaps.length)h+=card('待核问题',s.gaps.map(x=>'<p>'+esc(x)+'</p>').join(''));
    }
    return h;
  }
  function pool(){
    if(!s.brief&&s.mode!=='replay')return btn('tab','先填写业务简述',true,'scope');
    const sim=s.pool.filter(x=>x.origin==='模拟');
    let h=!s.raw.length&&!live()?card('自然提问 · 三家轻量模型',field('count','每家生成 5 至 40 条',s.count,'number')+
      note('各自独立生成，不设阶段比例。三家合计 3 次生成，再使用 1 次语义归纳。')+btn('questions','生成并归纳 · 4 次',true)):'';
    if(sim.length)h+=card('模拟意图 · '+sim.length+' 个语义单元',counts(sim.map(x=>x.intent)).map(([k,v])=>esc(k)+'　'+v+' / '+sim.length+meter(v,sim.length)).join(''));
    h+=card('原始题单 · '+s.raw.length,counts(s.raw.map(x=>x.model)).map(([m,v])=>'<details><summary>'+esc(short(m))+'　'+v+' 条</summary>'+s.raw.filter(x=>x.model===m).map(x=>'<p>'+tag(x.id)+' '+esc(x.text)+'</p>').join('')+'</details>').join(''));
    if(s.pool.length)h+=card('归纳结果 · '+s.pool.length,s.pool.map(x=>'<div class="st-line">'+tag(x.members.join(' / '))+' '+esc(x.text)+note([x.origin,x.intent,x.phase,x.named?'点名':'未点名'].join('　·　'))+'</div>').join(''));
    return h;
  }
  function sample(){
    if(!s.pool.length||s.mode==='replay')return btn('tab',s.mode==='replay'?'查看回放':'先生成问题',true,s.mode==='replay'?'answer':'pool');
    const m=manifest();
    let h='';
    if(!m?.started){
      h+=card('独立公开信号',note('联想不能证明真实搜索量或投诉。核实相关性后可将原文加入候选。')+s.signals.map((r,i)=>'<details><summary>'+esc(r.channel)+' · '+(r.error?'未采到':r.items.length+' 条')+'</summary>'+note(r.at+' · '+(r.sha256||r.error))+'<a target="_blank" rel="noopener noreferrer" href="'+esc(r.url)+'">复查来源</a>'+r.items.map((x,n)=>'<div class="st-row"><span>'+esc(x)+'</span>'+btn('signal',s.pool.some(q=>q.text===x)?'已收录':'加入',false,i+'-'+n)+'</div>').join('')+'</details>').join('')+
      '<details><summary>另加顾问问题</summary>'+field('extra','问题')+field('intent','主意图')+btn('extra','加入候选')+'</details>');
      h+=card('冻结抽样范围 · '+s.pool.length+' 条候选',note('按来源和点名条件分层，层内按意图规模的平方根分配基准题。诊断题独立选，重合题只采一次。')+
        '<div class="st-row">'+field('base','基准题数',m?.rows.filter(x=>x.base).length||6,'number')+field('diag','诊断题数',m?.rows.filter(x=>x.diagnostic).length??2,'number')+field('seed','随机种子',m?.seed||20261216,'number')+'</div>'+
        field('criteria','入选依据',m?.criteria||'')+'<details><summary>逐题调整范围 · 勾选纳入</summary>'+s.pool.map(x=>'<label><input type="checkbox" id="st-sel-'+esc(x.id)+'" '+(m?.excluded.includes(x.id)?'':'checked')+'> '+esc(x.id+'　'+x.text)+'</label>').join('')+'</details>'+
        btn('preview','预演题单 · 不发请求',true));
    }
    if(m){
      h+=card('清单 '+s.manifests.length+'　·　'+m.rows.length+' 题 × '+m.models.length+' 家',note(m.scope+'　'+m.batches.map(x=>x.length*m.models.length).join(' + ')+' = '+m.calls+' 次')+
        (m.started?btn('tab','查看已返回的回答',true,'answer'):field('calls','本轮授权上限（请求次数）',m.calls,'number')+btn('start','按清单采集 · '+m.calls+' 次',true))+
        m.rows.map(x=>'<div class="st-line">'+tag(x.id)+' '+esc(x.text)+note([x.origin,x.intent,x.base?'基准 · 层内入样概率 '+(100*x.prob).toFixed(1)+'%':'',x.diagnostic?'诊断 · '+x.why:''].filter(Boolean).join('　'))+
         (s.status==='paused'&&s.cells.some(j=>j.qid===x.id&&j.state==='queued')?btn('prioritize','优先执行',false,x.id):'')+'</div>').join(''));
    }
    return h;
  }

  function evidence(){
    const r=detail;
    let h=btn('back','← 全部回答')+'<h2>'+esc(r.question)+'</h2>'+tag(short(r.model))+' '+tag(r.label)+note(r.at+'　'+mode(r.mode)+' / '+search(r.searchMode)+'　'+r.id);
    if(r.parent)h+=btn('detail','查看上轮原答',false,r.parent);
    if(r.next&&s.mode==='live')h+=card('模拟用户 · '+r.action,esc(r.next)+'<div class="st-row">'+btn('follow','沿实际回答追问 · 1 次',false,r.id)+'</div>');
    if(r.action&&!r.next)h+=note('模拟用户决定 · '+r.action);
    if(r.kind==='collect'&&s.mode==='live')h+=btn('repeat','原题复测 · 1 次',false,r.id);
    h+=card('实际原答','<div class="st-answer">'+esc(r.answer)+'</div>');
    h+=card('判断与复核',esc(r.reason||'尚未评审')+note('随答出现的其他主体 · '+(r.other.join('、')||'未标注'))+
      '<select id="st-label">'+labels.map(k=>opt(k,k,k===r.label)).join('')+'</select>'+area('quote','连续原文摘录（未提及可留空）',r.quote)+btn('label','保存复核并标记旧报告',true,r.id));
    h+=card('来源与检索轨迹',note('检索候选、原生引用与正文链接均待核实。缺少位置时不绑定主张。')+
      r.refs.map(v=>'<p>'+tag(v.depth==='retrieved'?'检索候选':v.via==='text'?'正文链接':'原生引用')+' '+(v.start>=0?'位置 '+v.start:'未绑定')+' '+(/^https?:\/\//i.test(v.url)?'<a target="_blank" rel="noopener noreferrer" href="'+esc(v.url)+'">'+esc(v.title||v.domain||'原始链接')+'</a>':'')+'</p>').join('')+
      (r.refs.length?'':note('无引用'))+'<details><summary>检索过程</summary><div class="st-answer">'+esc(JSON.stringify(r.trace,null,2))+'</div></details>');
    return h;
  }
  function answer(){
    if(detail)return evidence();
    const all=answers(), first=all.filter(r=>r.kind==='collect');
    const need=all.filter(r=>!r.reviewed&&!r.suggested).length;
    const rows=manifest()?.rows||s.pool;
    let h=card('回答核对 · '+first.length+' 份首答',note('按来源、点名与检索状态分别判断，追问与复测另列。点击任一回答看原文和引用。')+
      (need&&s.mode==='live'?btn('review','评审 '+need+' 答 · '+Math.ceil(need/3)+' 次',true):''));
    const groups=new Map();
    for(const a of first){
      const q=rows.find(x=>x.id===a.qid);
      for(const t of [...(q.base?['基准']:[]),...(q.diagnostic?['诊断']:[]),...(s.mode==='replay'?['回放']:[])]){
        const key=[t,q.origin,q.named?'点名':'未点名',mode(a.mode),search(a.searchMode)].join(' · ');
        if(!groups.has(key))groups.set(key,[]);
        groups.get(key).push(a);
      }
    }
    h+='<div class="st-grid">'+[...groups].map(([k,list])=>card(k,tag(list.length+' 答')+' '+esc(counts(list.map(a=>a.reviewed?a.label:'待核')).map(([label,n])=>label+' '+n).join('　')))).join('')+'</div>';
    const codes=new Map(all.map((a,i)=>[a.id,a.code||'E'+String(i+1).padStart(2,'0')]));
    for(const q of rows){
      const part=all.filter(a=>a.qid===q.id);
      if(!part.length)continue;
      h+=card(q.id+'　'+q.text,part.map(a=>'<div class="st-line"><div class="st-row"><span>'+tag(codes.get(a.id))+' '+esc(short(a.model))+' · '+esc(tasks[a.kind])+' · '+esc(a.label)+'</span>'+btn('detail','查看原答 · '+a.refN+' 条来源',false,a.id)+'</div>'+
        (a.quote?'<p class="st-quote">'+esc(a.quote)+'</p>':'')+note(a.reason||'尚未核定')+'</div>').join(''));
    }
    return h;
  }
  function report(){
    const a=answers(), n=a.filter(r=>!r.reviewed||r.label==='主体待核').length;
    const untested=[...new Set(s.pool.filter(r=>!a.some(x=>x.kind==='collect'&&x.qid===r.id)).map(x=>x.intent))].filter(k=>!s.pool.some(r=>r.intent===k&&a.some(x=>x.kind==='collect'&&x.qid===r.id)));
    return card('研究空白',esc(n+' 份回答仍需复核或确认主体。')+note('尚无首答的意图 · '+(untested.join('、')||'无'))+btn('tab','核对回答',false,'answer'))+
      card('用户提问洞察与初步发现',note('仅使用本次委托快照。AI 根据实际发现组织重点。默认不联网、不补采。新版本保留旧文件。')+
        (a.length?'<div class="st-row">'+(s.mode==='live'?btn('report','生成报告 · 1 次研判',true):'')+(s.canReuse?btn('reuse','复用研判重排 · 0 次'):'')+btn('offline','仅用现有数据 · 0 次')+'</div>':'需先取得可用回答。'))+
      [...s.reports].reverse().map(r=>card('第 '+r.version+' 版 · '+r.at.slice(0,10),(r.stale?'<div class="st-note">此后证据有变化</div>':'')+links(r))).join('');
  }
  function log(){
    const used=s.cells.filter(x=>x.attempt&&!x.local);
    return card('授权与用量',esc('阶段限额 '+(s.callLimit||240)+' 次　已发 '+used.length+' 次　待发 '+s.cells.filter(x=>x.state==='queued'&&!x.local).length+' 次　已返回用量 '+used.reduce((sum,x)=>sum+(x.usage?.total_tokens||0),0)+' tokens')+note('按外部请求次数授权，包含公开联想和失败尝试。供应商未返回的用量及费用待账单核对。')+
      used.slice().reverse().map(x=>'<div class="st-line">'+esc([tasks[x.kind],x.qid,short(x.model)||x.channel,status[x.state],x.usage?.total_tokens?x.usage.total_tokens+' tokens':'',x.error].filter(Boolean).join(' · '))+note(x.at+'　'+x.attempt)+'</div>').join(''))+
      card('操作记录',s.events.slice().reverse().map(x=>'<p>'+esc(x.at.slice(11,19)+' UTC　'+x.text)+'</p>').join(''));
  }
  function render(reset=false){
    if(!dialog.open)return;
    const old=reset?0:$('st-scroll')?.scrollTop||0;
    if(!s)tab='create';
    const left=s?.cells.filter(j=>['queued','running'].includes(j.state)).length;
    const fail=failures();
    let h='<header><strong>研究计划</strong>'+(s?'<select aria-label="切换委托" id="st-switch">'+data.stages.map((v,i)=>opt(v.id,v.brand+' · '+(data.stages.length-i)+(v.mode==='replay'?' 回放':''),stage===v.id)).join('')+'</select>'+btn('tab','＋ 委托',false,'create'):'')+btn('close','关闭')+'</header>';
    if(s)h+='<nav>'+Object.entries(names).filter(([k])=>k!=='create').map(([k,v])=>'<button data-act="tab" data-key="'+k+'" class="'+(tab===k?'active':'')+'">'+v+'</button>').join('')+'</nav>'+
      '<div class="st-progress"><span>'+esc(status[s.status])+' · '+s.cells.filter(j=>j.attempt&&!j.local).length+' 次已发'+(left?' · '+left+' 项待完成':'')+'</span>'+
      (s.status==='paused'?btn('resume','继续执行')+btn('cancel','取消待发'):s.status==='unknown'?btn('resolve','已对账，挂起项记失败'):live()?btn('pause','暂停'):'')+
      btn('refresh','刷新')+'</div>';
    h+='<div id="st-alert" role="alert"></div><div id="st-scroll">';
    if(fail.length)h+=card(fail.length+' 项待处理',note([...new Set(fail.map(j=>failText(j.error)))].join(' · '))+btn('retry','仅重试失败项 · '+fail.length+' 次'));
    h+=({create,scope,pool,sample,answer,report,special:addon.body,editions:editions.body,methods:methods.body,log})[tab]();
    dialog.innerHTML=h+'</div>';
    $('st-alert').textContent=lastError;
    for(const el of dialog.querySelectorAll('#st-scroll [id]')){
      const v=draft[tab+el.id];
      if(v===undefined)continue;
      if(el.type==='checkbox')el.checked=v;else el.value=v;
    }
    $('st-scroll').scrollTop=old;
    if(reset)dialog.querySelector('nav .active')?.scrollIntoView({inline:'nearest',block:'nearest'});
    if(live()||['unknown','paused'].includes(s?.status))dialog.querySelectorAll('#st-scroll button').forEach(b=>{if(!['tab','detail','back','prioritize','create','lxPanel','lxRef','lxBack','lxSelect','edPanel','edOpen','edUnit','edBack','edRef','edDiff','edExtra'].includes(b.dataset.act))b.disabled=true;});
  }

  function switchTab(key){
    if(dialog.open&&tab)remember();tab=key;detail=null;current='';lastError='';render(true);
  }
  async function act(a,k){
    if(a.startsWith('mt'))return methods.action(a,k);
    if(a.startsWith('lx'))return addon.action(a,k);
    if(a.startsWith('ed')&&a!=='edit')return editions.action(a,k);
    if(a==='close'){remember();dialog.close();return;}
    if(a==='refresh')return refresh();
    if(a==='tab')return switchTab(k);
    if(a==='back'){detail=null;current='';render(true);return;}
    if(a==='open'){
      if(!s)k='create';
      if(['notes','cases'].includes(k)){
        dialog.showModal();switchTab('methods');await methods.action('mtPanel',k);await refresh();return;
      }
      if(k.startsWith('ref:')){
        const [,owner,type,id,code]=k.split(':');
        if(owner!==stage)return;
        dialog.showModal();
        if(type==='answer'){
          switchTab('answer');await act('detail',id);
        }else{
          switchTab('special');await addon.action('lxSelect',id);await addon.action('lxRef',code);
        }
        return;
      }
      if(k==='pair'){
        dialog.showModal();switchTab('special');await addon.action('lxSelect',s.labs.at(-1).plan.id);
        await addon.action('lxPanel','pair');await refresh();return;
      }
      if(k==='methods')methods.fromChat();
      if(k==='brief'){
        editions.fromChat();k='editions';
        for(const key of Object.keys(draft))if(key.startsWith('editions'))delete draft[key];
      }
      dialog.showModal();switchTab(k||next());await refresh();return;
    }
    if(a==='detail'){
      const id=project,st=stage;
      const result=await request(path('observations/'+encodeURIComponent(k)));
      if(id===project&&st===stage){
        delete draft['answerst-quote'];delete draft['answerst-label'];
        detail=result.item;current=k;render(true);
      }
      return;
    }
    if(a==='create'&&$('btn-send').disabled)throw Error('请等待当前对话完成');
    if(a==='create')return send(a,{brand:val('brand'),goal:val('goal')||'识别用户提问与品牌发现机会',source:val('source'),exclude:val('exclude')},'scope');
    if(a==='discover')return send(a,{web:$('st-web').checked,calls:$('st-web').checked?4:1});
    if(a==='edit')return send(a,{brief:val('brief')},'pool');
    if(a==='replay')return send(a,{batch:val('batch')},'answer');
    if(a==='questions')return send(a,{count:num('count'),calls:4});
    if(a==='signal'){
      const [i,n]=k.split('-'),r=s.signals[i];
      const intent=prompt('为“'+r.items[n]+'”填写主意图，核对相关性后加入候选');
      if(intent)return send('candidate',{text:r.items[n],channel:r.channel,intent});
      return;
    }
    if(a==='extra')return send('candidate',{text:val('extra'),intent:val('intent')});
    if(a==='preview')return send(a,{base:num('base'),diagnostic:num('diag'),seed:num('seed'),criteria:val('criteria'),excluded:s.pool.filter(x=>!$('st-sel-'+x.id).checked).map(x=>x.id)});
    if(a==='start')return send(a,{manifest:manifest().id,calls:num('calls')},'sample');
    if(a==='prioritize')return send(a,{qid:k});
    if(a==='retry')return send(a,{ids:failures().map(j=>j.id),calls:failures().length});
    if(a==='review')return send(a,{calls:Math.ceil(answers().filter(r=>!r.reviewed&&!r.suggested).length/3)});
    if(a==='follow'||a==='repeat')return send(a,{id:k,calls:1});
    if(a==='label')return send(a,{id:k,label:val('label'),quote:val('quote')},'answer');
    if(a==='reuse')return send('report',{reuse:true,calls:0});
    if(a==='offline'||a==='report')return send('report',{offline:a==='offline',calls:a==='offline'?0:1});
    if(a==='cancel'&&!confirm('取消剩余请求并保留已采集的原答？'))return;
    if(a==='resolve'&&!confirm('请确认已经核对供应商账单。未知请求将标记失败，系统不会自动重发。'))return;
    return send(a);
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-study-open],#study [data-act],#study-side [data-act]');
    if(!b||pending)return;
    const [a,k]=b.hasAttribute('data-study-open')?['open',b.dataset.studyOpen]:[b.dataset.act,b.dataset.key];
    act(a,k).catch(e=>{lastError=e.message;if($('st-alert'))$('st-alert').textContent=e.message;});
  });
  dialog.addEventListener('change',e=>{
    if(e.target.id==='st-switch'){
      if($('btn-send').disabled||pending){e.target.value=stage;return;}
      addon.reset();editions.reset();methods.reset();draft={};stage=e.target.value;tab='scope';detail=null;lastError='';refresh(false);
    }
  });
  dialog.addEventListener('cancel',remember);
  function references(box,content){
    if(!s||!box.closest('#thread'))return;
    const refs=new Map();
    for(const k of new Set(content.match(/\b(?:E\d{2,3}|[ABC]\d+[HL]|R\d{2,3})\b/g)||[])){
      const base=Object.values(s.answers).find(a=>a.code===k);
      const labs=s.labs.filter(l=>l.answers[k]);
      if(base)refs.set(k,'answer:'+base.id);
      else if(labs.length===1)refs.set(k,'lab:'+labs[0].plan.id+':'+k);
    }
    if(!refs.size)return;
    const row=document.createElement('div');
    row.className='g-refs';row.textContent='回查原答';
    for(const [label,id] of refs){
      const b=document.createElement('button');
      b.textContent=label;b.type='button';b.dataset.studyOpen='ref:'+stage+':'+id;row.append(b);
    }
    box.append(row);
  }
  window.Study={references,stageId:()=>stage,async prefill(name,goal){
    await act('open','create');$('st-brand').value=name;$('st-goal').value=goal;
  },project:()=>project,home:()=>GeoHome.home(s,project),openProject(id){
    addon.reset();editions.reset();methods.reset();++sequence;clearTimeout(timer);dialog.close();dialog.innerHTML='';tab='';lastStage=stage='';project=id;$('g-context').innerHTML='';detail=null;data={files:[],batches:[]};draft={};s=null;
    document.body.classList.remove('st-managed');lastError='';side.innerHTML='';return refresh(false);
  }};
})();
