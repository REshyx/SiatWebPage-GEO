(() => {
  'use strict';
  const $=id=>document.getElementById(id), dialog=$('study'), side=$('study-side');
  const esc=v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
  const tag=t=>'<span class="st-tag">'+esc(t)+'</span>';
  const note=t=>'<p><small>'+esc(t)+'</small></p>';
  const card=(t,h)=>'<div class="st-card">'+(t?'<h3>'+esc(t)+'</h3>':'')+h+'</div>';
  const btn=(a,t,primary=false,k='')=>'<button type="button" data-act="'+a+'" data-key="'+esc(k)+'" class="'+(primary?'primary':'')+'">'+esc(t)+'</button>';
  const thinkingOptions=(value='medium')=>[['medium','中等思考 · medium（工作区默认）'],['auto','平台默认 · 自主搜索'],['low','低思考 · low'],['light','关闭思考']].map(([v,t])=>opt(v,t,v===value)).join('');
  const opt=(v,t,on=false)=>'<option value="'+esc(v)+'" '+(on?'selected':'')+'>'+esc(t)+'</option>';
  const short=m=>({deepseek:'DeepSeek',qwen:'千问',ark:'豆包'})[m?.split('/')[0]]||m||'';
  const field=(id,label,v='',type='text')=>'<label>'+esc(label)+'<input type="'+type+'" id="st-'+id+'" value="'+esc(v)+'"></label>';
  const area=(id,label,v='',rows=3)=>'<label>'+esc(label)+'<textarea rows="'+rows+'" id="st-'+id+'">'+esc(v)+'</textarea></label>';
  const val=id=>$('st-'+id)?.value.trim()||'';
  const num=id=>Number(val(id));
  const meter=(a,b)=>'<div class="st-meter"><i style="width:'+100*a/Math.max(1,b)+'%"></i></div>';
  const addr=()=> 'v6/projects/'+encodeURIComponent(project)+'/';
  let selection='',chatKey='';
  const choices=new Map(), chatScopes=new Map();
  const sectionKey=key=>['editions','books','versions','report','press'].includes(key)?'books':
    ['monitor','compare'].includes(key)?'monitor':key;
  function useScope(id){
    selection=id;choices.set(sectionKey(tab),id);blackboard.reset();
  }
  const path=(op)=>'/geo/api/'+addr()+op+'?v=6&selection='+encodeURIComponent(selection);
  const mode=v=>({native:'原问',cite:'索引提问'})[v]||v;
  const search=v=>({ai_search:'豆包助手 · 有检索轨迹',ai_search_unconfirmed:'豆包助手 · 未确认检索',native:'有检索轨迹',unconfirmed:'未确认检索',none:'未检索',tools:'工具检索'})[v]||v;
  const channel=a=>a.provider==='doubao_app.ai_search'?'豆包助手联网':a.provider==='ark_web_search_options'?'豆包原搜索':short(a.model);
  const names={create:'项目',scope:'业务发现',pool:'提问',sample:'选题与采集',answer:'回答分析',report:'首报',special:'专项研究',editions:'报告与交付',methods:'方法与工具',log:'记录'};
  const tasks={recommendColors:'报告配色推荐',pressPlan:'总编取证',pressRead:'分章研读',pressProof:'逐章编校',pressPolish:'交付终校',pressEdit:'跨章核查',pressPrint:'总策略排版',boardRead:'研究 · 交叉研判',strategyDesign:'优化 · 实验设计',sourceRead:'信源 · 读取原页',sourceJudge:'信源 · 逐句核验',competeRead:'竞争 · 原答判读',competePage:'竞争 · 核对原页',recallRead:'召回 · 原答判读',recallExplain:'召回 · 情境对照',demandMap:'提问 · 需求归组',demandAudit:'提问 · 补题复核',brandSearch:'品牌公开检索',brandPage:'品牌原页核对',brandRead:'品牌诊断',snapshotRead:'快照判读',geoIndex:'回答向量化',geoVector:'语义检索',geoRerank:'候选重排',geoEditor:'总编 · 目录与取证',geoJudge:'角色与同类主体标注',geoPlan:'方向取证',geoAnalyse:'方向研判',geoSynthesis:'综合研判',geoWrite:'内容 · 撰写分册',geoProof:'审核 · 逐章核对原答',geoTaste:'审核 · 视觉校样',geoArt:'设计 · 封面与正文图表',geoRevise:'设计 · 看校样改稿',geoCompare:'设计 · 对照两版选稿',geoPrint:'排版引擎 · 交付',geoProbe:'定向补问',stdQuestions:'标准研究拟题',stdChapter:'分章写作',stdAudit:'独立审读',stdSynthesis:'综合判断',stdDesign:'图表设计',stdPublish:'双册排版',discover:'业务发现',signal:'公开联想',qScope:'需求推演',qAudit:'查漏与补题',qReview:'选题复核',generate:'模拟',classify:'归纳',collect:'采集',review:'评审',follow:'追问',repeat:'复测',report:'首报'};
  const failText=x=>x==='TimeoutError'?'接口超时，已发费用待核':x;
  const status={ready:'待规划',queued:'排队中',running:'执行中',paused:'已暂停',cancelled:'已取消',done:'本轮结束',failed:'失败',unknown:'待对账',blocked:'待补齐'};
  let project='',stage='',data={},s=null,tab='',timer=0,sequence=0,pending=false,current='',detail=null,draft={},lastError='';
  const labels=['未提及','提及','候选','明确推荐','劝退','主体待核','待复核'];
  const live=()=>['running','queued'].includes(s?.status)||s?.cells.some(j=>j.state==='running');
  const failures=()=>s?.cells.filter(j=>['failed','blocked'].includes(j.state)&&!j.replaced&&!['boardRead','strategyDesign','edGraphics','edCover','edRead','edDemand','edCases','edFinish'].includes(j.kind)&&!j.kind.startsWith('press')&&!j.kind.startsWith('brand')&&!j.kind.startsWith('demand')&&!j.kind.startsWith('recall')&&!j.kind.startsWith('compete')&&!['sourceRead','sourceJudge'].includes(j.kind)&&j.kind!=='snapshotRead'&&!j.kind.startsWith('method')&&!j.kind.startsWith('std')&&!j.kind.startsWith('geo'))||[];
  const answers=()=>Object.values(s?.answers||{}).sort((a,b)=>[a.qid,a.kind,a.model].join('|').localeCompare([b.qid,b.kind,b.model].join('|'),'en'));
  const manifest=()=>s?.manifests.at(-1);
  const next=()=>!s?'create':s.reports.length?'report':answers().length?'answer':s.pool.length?'sample':s.brief?'pool':'scope';
  const counts=items=>{const c=new Map();for(const v of items)c.set(v,(c.get(v)||0)+1);return [...c].sort((a,b)=>b[1]-a[1]);};
  const links=r=>'<div class="st-row"><a target="_blank" rel="noopener" href="'+path('reports/'+r.id+'/html')+'">审阅 HTML</a>'+(r.pdf?'<a class="primary" href="'+path('reports/'+r.id+'/pdf')+'">下载 PDF</a>':'可打印 HTML')+'</div>';
  const stats=()=>[['模拟问句',s.raw.length],['候选题',s.pool.length],['有效首答',answers().filter(a=>a.kind==='collect').length]].map(([k,n])=>'<div class="st-stat">'+k+'<b>'+n+'</b></div>').join('');
  const request=async(url,body)=>{
    const res=await GeoAccess.request(url,body?{method:'POST',headers:{'Content-Type':'application/json','X-Geo-Action':'consultant'},body:JSON.stringify(body)}:{cache:'no-store'});
    const j=await res.json();
    if(!res.ok||!j.ok)throw new Error(j.error||'请求未成功');
    return j;
  };
  const addon=window.SpecialStudy({esc,btn,tag,opt,note,card,field,area,val,num,short,search,send,path,request,render,live,links,stage:()=>s,
    clear(){ for(const k of Object.keys(draft))if(k.startsWith('special'))delete draft[k]; }});
  const editions=window.EditionStudy({build:b=>delivery.build(b),focus:v=>delivery.focus(v),files:()=>data.files||[],esc,btn,tag,opt,note,card,field,area,val,num,short,search,send,path,request,render,live,links,stage:()=>s,
    clear(){ for(const k of Object.keys(draft))if(k.startsWith('editions'))delete draft[k]; }});
  const delivery=window.GeoDelivery({first:report,stage:()=>s,esc,btn,card,note,opt,area,tag,links,send,go:switchTab,
    press:pressPanel,editions,addon,redraw(){remember();render();}});
  const methods=window.MethodStudy({esc,btn,tag,opt,note,card,field,area,val,num,short,send,render,stage:()=>s,
    clear(){ for(const k of Object.keys(draft))if(k.startsWith('methods'))delete draft[k]; }});
  Object.assign(tasks,addon.types,{methodDesign:'拟定方法',methodJudge:'角色对照',methodTest:'隔离计算',edGraphics:'DeepSeek 设计封面与正文插图',edCover:'DeepSeek 设计封面',edRead:'核对长文证据',edDemand:'研究搜索需求',edCases:'撰写案例',edFinish:'审读与排版',edPlan:'拟定研究计划',edSection:'分章对照原答',edRevise:'按审读意见修订',edWrite:'综合研判与写作',edReview:'独立审读',edWeave:'跨章研判'});
  status.skipped='条件未触发';
  const monitorUI=window.GeoMonitor({stage:()=>s,read:(id,modes)=>request(path('snapshots/'+encodeURIComponent(id))+(modes?'&modes='+encodeURIComponent(JSON.stringify(modes)):'')),
    save:args=>send('snapshotCreate',args)});
  const researchDesk=window.GeoResearchDesk({stage:()=>s,send,go:switchTab,read:args=>request(path('research-desk')+'&'+new URLSearchParams(args)),prepare:prepareResearch});
  function prepareResearch(ref,k,focus,group){
    if(k==='evidence'&&ref.startsWith('compete-')){
      sourcesUI.fromCompetition(ref,group);return switchTab('evidence');
    }
    if(k==='recall'&&ref.startsWith('demand-')){
      recallUI.fromDemand(ref,group,focus);return switchTab('recall');
    }
    switchTab('inquiry');
    if(!$('st-iqReference'))return;
    $('st-iqReference').value=ref;
    if(focus)$('st-iqFocus').value=focus.slice(0,200);
    if(s.inquiry.modules[k])for(const key of Object.keys(s.inquiry.modules))$('st-iqK'+key).checked=k===key;
    researchUI.update();
    if($('st-iqGroup')&&group)$('st-iqGroup').value=group;
    $('st-iqReference').scrollIntoView({block:'center'});
  }
  const collectionDesk=window.CollectionDesk?.({state:()=>s,request,path,btn,card,esc,short,stamp:t=>shortStampQ(t),note,opt,thinking:thinkingOptions,send,redraw:()=>render(true)});
  function demandStage(id,target){
    if(s.v6){
      collectionDesk.focus(id);
      switchTab('sample');
      requestAnimationFrame(()=>document.getElementById('co-wave'+id)?.scrollIntoView({block:'start'}));
      return;
    }
    const picker=$('st-switch');
    picker.value=id;
    if(!picker.value){picker.value=stage;throw Error('请刷新批次列表');}
    picker.dispatchEvent(new CustomEvent('change',{detail:{target}}));
  }
  const demandUI=window.GeoDemand({stage:()=>s,send,prepare:prepareResearch,openStage:demandStage,
    read:args=>request(path('demand')+'&'+new URLSearchParams(args)),
    answer:(code,id)=>request('/geo/api/'+addr()+'research-desk?stage='+encodeURIComponent(id||stage)+'&answer='+encodeURIComponent(code))});
  const sourcesUI=window.GeoSources({stage:()=>s,send,prepare:prepareResearch,
    read:args=>request(path('source-study')+'&'+new URLSearchParams(args)),
    answer:code=>request(path('research-desk')+'&answer='+encodeURIComponent(code))});
  const competitionUI=window.GeoCompetition({stage:()=>s,send,prepare:prepareResearch,
    read:args=>request(path('competition')+'&'+new URLSearchParams(args)),
    plan:args=>request(path('competition-plan')+'&'+new URLSearchParams(args)),
    answer:code=>request(path('research-desk')+'&answer='+encodeURIComponent(code))});
  const recallUI=window.GeoRecall({stage:()=>s,send,prepare:prepareResearch,
    read:args=>request(path('recall')+'&'+new URLSearchParams(args)),
    answer:code=>request(path('research-desk')+'&answer='+encodeURIComponent(code)),
    propose:(...args)=>{if(demandUI.suggest(...args))switchTab('behavior')}});
  const researchUI=window.GeoResearch({stage:()=>s,esc,btn,tag,note,card,opt,field,area,short,val,send,links,
    read:(k,spec,projectWide)=>request(path(k)+(spec?'&spec='+encodeURIComponent(JSON.stringify(spec)):'')+(projectWide?'&compare=project':'')),redraw(open){
      if(open)return switchTab('inquiry');
      remember();
      clearResearchFields();
      render();
    }});
  const nativeMenus={brand:'#br7 [data-bf="version"]',behavior:'#dm7 [data-f="version"]',recall:'#rc8 [data-rf="version"]',roles:'#co9 [name="version"]',evidence:'#sr10 [name="version"]'};
  const blackboard=window.GeoBoard({stage:()=>s,send,go:switchTab,esc,short,tasks,
    read:args=>request(path('blackboard')+'&'+new URLSearchParams(args)),
    answer:code=>request(path('research-desk')+'&answer='+encodeURIComponent(code)),
    selectNative(k,id){
      if(k!==tab)return;
      const menu=nativeMenus[k]&&document.querySelector(nativeMenus[k]);
      if(menu&&menu.value!==id&&Array.from(menu.options).some(o=>o.value===id)){
        menu.value=id;menu.dispatchEvent(new Event('change',{bubbles:true}));
      }
    }});
  dialog.addEventListener('change',event=>{
    if(nativeMenus[tab]&&event.target.matches(nativeMenus[tab]))blackboard.follow(event.target.value);
  });
  function clearResearchFields(){
    for(const key of Object.keys(draft))if(/^inquiryst-iq(Ev|Date|Task|Text|Gap|B)/.test(key))delete draft[key];
  }
  function remember(){
    if(!dialog.querySelector('#st-scroll'))return;
    for(const el of dialog.querySelectorAll('#st-scroll [id]'))if(!filesPanel.contains(el)&&!el.closest('#dc-brief')&&!/^st-(dc|press)/.test(el.id)&&el.matches('input:not([type=file]),textarea,select'))draft[tab+el.id]=el.type==='checkbox'?el.checked:el.value;
  }
  const mission=window.ResearchCard({esc,short,path,send,tasks,stage:()=>s,error:()=>lastError,leave,
    async openEdition(id){
      reveal();delivery.choose('edition');switchTab('editions');await editions.action('edOpen',id);await refresh();
    }});
  let lastStage='';
  async function refresh(keep=true){
    const id=++sequence;
    clearTimeout(timer);
    if(!project)return;
    try{
      const cursor=keep&&s?.id===stage?s.events.at(-1)?.n||0:0;
      const result=await request(path('workspace')+'&after='+cursor);
      if(result.workspace)result.stage=result.workspace;
      if(cursor&&result.stage&&result.stage.id===s?.id)result.stage.events=[...s.events,...result.stage.events].slice(-300);
      if(id!==sequence)return;
      if(keep)remember();
      if(result.stage?.inquiry?.runs[0]?.id!==s?.inquiry?.runs[0]?.id)clearResearchFields();
      data=result;s=data.stage||null;stage=s?.id||'';

      GeoHome.draw(s,project,data);
      mission.draw();
      if(lastStage!==stage){lastStage=stage;document.dispatchEvent(new CustomEvent('geo-context'));}
      if(dialog.open)render();
      if(live()||s?.plans?.some(window.ResearchCard.advancing))timer=setTimeout(refresh,3000);
    }catch(e){
      if(id!==sequence)return;
      GeoOverview.offline();
      side.innerHTML=note('研究计划暂时不可用')+btn('refresh','重试');
      if(dialog.open&&$('st-alert'))$('st-alert').textContent=e.message;
      timer=setTimeout(refresh,12000);
    }
  }
  async function send(action,args={},target=''){
    if(pending)return;
    const newStage=action==='simRefresh'||action==='simSave'&&!!manifest()?.started||action==='demandHandoff'||action==='create'||action==='missionFork'||action==='suite'&&['batch','fork'].includes(args.op);
    if(newStage&&!studio.canLeave())return;
    pending=true;
    clearTimeout(timer);
    const pid=project;
    const key=crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
    const body={action,key,selection,rev:s?.rev,profileRev:s?.profileRev,...args};
    try{
      let r;
      try{r=await request('/geo/api/'+addr()+'commands',body);}
      catch(e){if(!(e instanceof TypeError)||pid!==project)throw e;r=await request('/geo/api/'+addr()+'commands',body);}
      if(pid!==project)return;
      if(r.manifest)collectionDesk?.focus(r.manifest);
      if(r.selection)useScope(r.selection);
      stage=r.project||r.stage;lastError='';detail=null;current='';
      if(target)tab=target;
      if(newStage){studio.reset();draft={};intent=selectionOwner='';addon.reset();editions.reset();methods.reset();}
      if(/^(brandStudy|demand|recall|compete|source|lab|geoRun|researchTask)/.test(action))blackboard.reset();
      if(action.startsWith('delivery')){remember();if(action==='deliveryResearch')blackboard.reset();}
      if(action==='researchTask'){researchUI.latest();clearResearchFields();}
      if(action.startsWith('geo')){remember();clearResearchFields();}
      if(action==='researchDecision'||action==='brandStudy')remember();
      if(action.startsWith('lab')||action.startsWith('ed'))draft={};
      if(['profile','manual','create','edit','preview','candidate','label','questions','start','standardQuestions','standardPlan','simSave','simRefresh'].includes(action))draft={};
      await refresh(false);
      return true;
    }catch(e){
      lastError=e.message;
      if(pid===project)await refresh();
    }finally{pending=false;}
  }
  const filesPanel=$('files-panel');
  let files=[], selected=new Set(), selectionOwner='', intent='';
  const frozen=()=>!!(s.cells.some(x=>!x.kind.startsWith('brand')&&!x.kind.startsWith('demand'))||s.raw.length||s.answers&&Object.keys(s.answers).length||s.manifests.length);
  const picked=()=>s?.attachments.map(a=>a.name)||[];
  function choose(){
    const holder=$('file-options');
    if(!holder)return;
    const owner=tab==='create'?'create':stage;
    if(selectionOwner!==owner){
      selectionOwner=owner;selected=new Set(tab==='create'?[]:picked());
    }
    const list=new Map(files.map(f=>[f.name,f]));
    holder.innerHTML=Array.from(new Set([...list.keys(),...selected])).map(name=>{
      const file=list.get(name),state=!file?'原件已移除':file.status==='pending'?'解析中':'';
      return '<label><input type="checkbox" data-source="'+esc(name)+'" '+(selected.has(name)?'checked':'')+
        (state&&!selected.has(name)?' disabled':'')+'> '+esc(name)+(state?' · '+state:'')+'</label>';
    }).join('')||note('暂无资料。可以先写下研究对象，稍后再补充。');
  }
  dialog.addEventListener('change',e=>{
    if(!e.target.hasAttribute('data-source'))return;
    const n=e.target.dataset.source;
    if(e.target.checked&&selected.size>=8){e.target.checked=false;$('st-alert').textContent='每次最多选 8 份资料';return;}
    if(e.target.checked)selected.add(n);else selected.delete(n);
    const b=dialog.querySelector('[data-act=documents]');if(b)b.textContent='保存资料选择';
    $('st-alert').textContent='';
  });
  function attachments(){
    return '<h3>本次使用的资料</h3><div id="file-options"></div>'+note('可不选，最多 8 份。研究时会将所选资料的提取文本发给模型，请确认授权。每份最多 9,000 字，合计最多 18,000 字。');
  }
  const business=h=>'<div class="business"><div>'+h+'</div><div id="src-slot"></div></div>';
  function create(){
    return business(card('新建研究项目',field('brand','研究对象',s?.brand||(project.startsWith('测试-')?'':project))+
      area('goal','希望了解什么（可选）')+field('exclude','排除范围（可选）')+field('region','适用地域')+field('taskName','项目名称（选填）')+attachments()+btn('create','完善品牌档案',true)+note('完善品牌档案不会调用模型。')));
  }
  function reportColors(){
    const white=s.reportStyle!=='brand';
    const styles='<div class="rc-mode" role="group" aria-label="研究分册版式">'+
      [['whitepaper',s.v6?'单栏研究版':'白底研究版'],['brand','品牌底色版']].map(([k,t])=>'<button type="button" data-act="reportStyle" data-key="'+k+'" aria-pressed="'+(white===(k==='whitepaper'))+'">'+t+'</button>').join('')+'</div>';
    const c=s.reportColors||{}, options=c.options||[], active=c.pinned||options[0];
    const task=s.cells.filter(j=>j.kind==='recommendColors').at(-1);
    const state=['running','queued'].includes(task?.state);
    const swatch=(color,i)=>'<span style="background:#'+color+'" title="'+['主色','强调色','辅助色','对照色'][i]+' #'+color+'"></span>';
    const sample=(bg,i,v)=>white&&!s.v6?'<span class="rc-mini"><svg viewBox="0 0 104 38" aria-hidden="true"><path d="M4 3V34H101 M4 18H101" fill="none" stroke="#d6dee3"/><path fill="none" stroke="#'+v.colors[0]+'" stroke-width="2" d="M4 33H15V29H21V26H29V17H38V14H49V10H67V5H100"/><path fill="none" stroke="#'+v.colors[1]+'" stroke-width="2" d="M4 33H24V31H39V25H60V12H77V7H95V5H100"/></svg></span>':'<span style="background:#'+bg+';color:#'+ink(bg)+';border-left:5px solid #'+v.colors[i]+'">'+(i?'02　策略':'01　洞察')+'</span>';
    function ink(hex){
      const rgb=hex.match(/../g).map(h=>parseInt(h,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
      return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722>.179?'111111':'FFFFFF';
    }
    const list=options.slice();
    if(c.pinned&&!options.some(x=>x.id===c.pinned.id))list.push(c.pinned);
    const cards=list.map((v,i)=>{
      const selected=active.id===v.id;
      return '<article class="rc-item'+(selected?' rc-active':'')+'"><header><strong>'+esc(v.name)+'</strong>'+(i===0&&options.length?tag('首选'):'')+'</header>'+
        '<div class="rc-duo">'+(white&&!s.v6?sample(null,0,v):v.papers.map((bg,i)=>sample(bg,i,v)).join(''))+'</div>'+
        '<div class="rc-strip">'+v.colors.map(swatch).join('')+'</div><p>'+esc(v.reason)+'</p>'+
        ((!white||s.v6)&&v.paperReasons?'<div class="rc-why">'+v.paperReasons.map((reason,j)=>'<div><b>'+(j?'策略':'洞察')+'</b> '+esc(reason)+'</div>').join('')+'</div>':'')+
        (selected&&c.pinned?'<strong>已手动锁定</strong>':btn('chooseColors',selected?'自动使用中 · 锁定此方案':'使用此方案',false,v.id))+'</article>';
    }).join('');
    const custom=active?'<details class="rc-custom"><summary>微调当前方案</summary><div>'+
      [...active.colors,...(white&&!s.v6?[]:active.papers)].map((v,i)=>'<label>'+['主色','强调色','辅助色','对照色','洞察底色','策略底色'][i]+'<input data-tint="'+i+'" type="color" value="#'+v+'"><code>#'+v+'</code></label>').join('')+
      '</div>'+btn('chooseColors','保存自定义配色',false,'custom')+'</details>':'';
    return '<section class="rc" aria-label="报告配色"><div class="rc-head"><h3>报告配色</h3>'+tag(c.pinned?'手动锁定 · '+active.name:active?'自动 · '+active.name:'自动推荐')+'</div>'+
      styles+note(state?'正在根据品牌档案和资料推荐配色…':white&&s.v6?'白底内页按单栏连续排版。封面轮廓由逐题首答数据生成，底色沿用本项目配色。可以在分册历史中按当前配图目标重排。':white?'新编制时由模型设计三张行业封面，数据取自首答。旧报告可在下方「版本和排版」另选 AI 重设计。':active?'两册底色按品牌和使用场景分别确定，可以同色。系统会校正文字和图形的对比度。':'自动编制时，模型在业务发现或报告设计阶段结合行业推荐多套配色，默认采用第一套。')+
      (task?.state==='failed'?note('上次推荐未完成，原配色不变。'+(task.error||'')):'')+
      (c.stale?note('档案有变化，已保留手动选择。可按新资料重新推荐。'):'')+
      (cards?'<div class="rc-grid">'+cards+'</div>':'')+custom+
      '<div class="rc-actions">'+(c.pinned?btn('chooseColors',options.length?'恢复自动 · 采用首选':'恢复自动',false,'auto'):'')+
      btn('recommendColors',options.length?'重新推荐 · 模型 1 次':'根据已存档案推荐 · 模型 1 次')+
      (tab==='scope'?btn('tab','前往报告库',false,'books'):btn('tab','查看品牌档案',false,'scope'))+'</div>'+
      note('推荐使用已保存的品牌信息与资料摘要。配色用于新编制的研究双册，在报告库重新排版可另存新版。')+'</section>';
  }
  dialog.addEventListener('input',e=>{
    if(e.target.matches('input[data-tint]'))e.target.nextElementSibling.textContent=e.target.value.toUpperCase();
  });
  function scope(){
    if(s.v6)return card('品牌资料 · 第 '+s.profileRev+' 版',
      field('brand','品牌或业务对象',s.brand)+field('region','适用地域',s.region)+field('store','门店或渠道',s.store)+field('matter','研究事项',s.matter)+field('products','产品与服务',s.products)+field('competitors','竞品',s.competitors)+field('counter','已知反例',s.counter)+field('aliases','别名，用顿号分开',(s.aliases||[]).join('、'))+
      area('goal','希望解决的问题',s.goal)+field('exclude','排除范围',s.exclude)+area('brief','用于问题仿真的简述',s.brief,4)+
      attachments()+note('勾选后保存本次可供研究读取的资料快照。已执行的题单保留当时的依据。')+
      btn('profile','保存新版本',true)+btn('profileColors','保存并推荐配色 · 模型 1 次')+btn('tab','管理资料',false,'docs')+btn('tab','前往问题仿真',false,'pool'))+
      card('业务发现',note(s.lines.map(x=>x.name+' · '+x.basis).join('　')||'可让模型根据资料梳理业务，再编辑简述。')+
        (s.raw.length?'':'<label><input id="st-web" type="checkbox"> 加入三家公开联想 · 额外 3 次</label>'+btn('discover','梳理业务 · 模型 1 次')))+reportColors();

    const docs=frozen()?'<h3>已使用的资料快照</h3>'+(s.attachments.map(a=>'<p>'+esc(a.name)+'　'+tag(a.chars+' 字')+'</p>').join('')||note('本次未使用项目资料。'))+
      note('研究已开始，新增资料可用于下一份项目。')+btn('tab','另建研究项目',false,'create'):attachments()+btn('documents','保存资料选择');
    const profile=[s.region,s.store,s.matter,s.aliases?.join('、'),s.counter&&'反例 '+s.counter].filter(Boolean);
    let h=card(s.brand,esc(s.goal)+(profile.length?note(profile.join(' · ')):'')+(s.exclude?note('排除范围 · '+s.exclude):'')+docs);
    if(!s.raw.length)h+=card('业务发现','<label><input type="checkbox" id="st-web" checked> 查询百度、360 和必应的品牌联想</label>'+
      btn('discover',s.brief?'重新发现':'开始业务发现',true)+note('业务发现调用模型 1 次。勾选公开联想将额外发出 3 次公开请求。'));
    h+=card('提供给提问模型的业务简述',!s.raw.length?area('brief','只写必要业务线索，去除具名竞品和个人信息',s.brief,5)+btn('edit','确认简述，进入问题仿真',true):GeoText.md(s.brief)+'<p>'+btn('tab','查看问题仿真 →',true,'pool')+'</p>');
    if(s.lines.length)h+=card('业务拆解',s.lines.map(r=>'<div class="st-line"><b>'+esc(r.name)+'</b><p>'+esc(r.basis)+'</p>'+(r.uncertain?note('待核 · '+r.uncertain):'')+'</div>').join(''));
    if(s.gaps.length)h+=card('待核问题',s.gaps.map(x=>'<p>'+esc(x)+'</p>').join(''));
    return window.Geo5?h+btn('tab','管理项目资料',false,'docs'):business(h);
  }
  function onSection(section){
    const slot=$('page-tools');
    if(tab!=='content'||!slot||slot.dataset.page===section)return;
    slot.dataset.page=section;
    slot.innerHTML=Suite.tools(section);
    dialog.querySelector('header strong').textContent=Geo5.titles[section]||'内容生产';
  }
  const studio=window.ContentStudio({onSection,esc,btn,card,opt,note,tag,stage:()=>s,path,request,leave,links});
  function content(){
    return s?'<div id="cs-slot"></div>':card('直接开始创作',Suite.emptyButton()+note('首次创作会建立项目创作空间，可以稍后关联研究原答。'));
  }
  function plan(){
    if(s.v6)return card('计划与停点',(s.plans||[]).slice().reverse().map(p=>'<div class="st-line">'+tag(p.state)+' '+esc(p.goal)+note(p.steps.map(x=>x.title+' · '+x.state).join(' → '))+'</div>').join('')||note('可以直接在专业页操作，或在对话中说出研究目标。'))+
      card('任务记录',s.grants.slice().reverse().map(g=>{
        const list=s.cells.filter(j=>j.grant===g.id);
        return '<details><summary>'+esc(tasks[list[0]?.kind]||g.kind)+' · 已发 '+list.filter(x=>x.attempt&&!x.local).length+' / '+g.cap+' 次</summary>'+
        note(shortStampQ(g.at)+' · '+g.actor+' · '+(g.selection||g.scope))+list.map(j=>note([j.qid,short(j.model),status[j.state],j.error,j.attempt].filter(Boolean).join(' · '))).join('')+'</details>';
      }).join('')+btn('tab','用量与记录',false,'log'));

    const n=s.cells.filter(j=>j.attempt&&!j.local).length;
    return card(s.taskName||s.brand,esc(s.goal)+note('外部请求已发 '+n+' / '+s.callLimit+' 次')+meter(n,s.callLimit)+
      '<div class="st-row">'+btn('tab','查看研究记录',false,'log')+'<button type="button" data-go5="ask:请为这次研究设计可执行的研究计划，先给我看范围和预算。">请 AI 拟定计划</button></div>')+
      card('研究进展',[['scope','品牌档案',s.lines.length+' 条业务线索'],['pool','问题仿真',s.raw.length+' 条原始问句'],['sample','事实采集',s.pool.length+' 个候选问题'],['answer','原始记录',answers().length+' 份回答'],['special','专项研究',s.labs.length+' 个专项'],['books','报告库',(s.editions.length+s.reports.length+(s.readings||[]).length)+' 份报告与版本']].map(([k,t,n])=>'<div class="st-row st-line"><span>'+n+'</span>'+btn('tab',t+' →',false,k)+'</div>').join(''))+
      (s.gaps.length?card('还需要核实',s.gaps.map(x=>'<p>'+esc(x)+'</p>').join('')):'');
  }
  function researchInfo(q){
    if(!q)return s.raw.length?tag('原版 · 自然提问'):'';
    const {scope,audit,review}=q;
    let h=note('维度与侧重由模型按业务推演，仅供选题。模拟频次不代表真实市场占比。');
    if(!review)h+=note('复核尚未完成，进度与补跑入口见记录。')+btn('tab','查看记录',false,'log');
    if(scope)h+='<b>需求假设</b>'+GeoText.md(scope.hypothesis)+'<details><summary>出题简述与判断依据</summary>'+GeoText.md(scope.brief)+note(scope.test)+note('待核实　'+scope.unknown)+'</details>';
    if(audit)h+='<b>题池审查</b>'+GeoText.md(audit.summary)+
      '<details><summary>初审依据与建议剔除题</summary>'+audit.checks.map(c=>note(c.target+' · '+(c.ids.join('、')||'缺口')+'　'+c.why)).join('')+note('建议剔除　'+(audit.reject.join('、')||'无'))+'</details>'+
      audit.add.map(x=>'<p>'+tag(x.id)+' '+tag(!review?'待复核':review.keep.includes(x.id)?'采纳为诊断候选':'未采纳')+' '+esc(x.text)+'</p>'+note(x.why)).join('');
    if(review)h+='<b>选题策略</b>'+note(review.strategy)+note(review.limit)+
      '<details><summary>目标与合格题号 · '+review.checks.length+' 项</summary>'+review.checks.map(c=>note(c.target+' · '+(c.ids.filter(i=>!q.excluded.includes(i)).join('、')||'缺口')+'　'+c.why)).join('')+'</details>'+
      '<details><summary>诊断题优先顺序</summary>'+review.priority.filter(x=>!q.excluded.includes(x.id)).map(x=>note(x.id+'　'+s.pool.find(r=>r.id===x.id)?.text+'　'+x.why)).join('')+'</details>'+
      '<details><summary>范围外或复核剔除 · '+q.excluded.length+' 题</summary>'+q.excluded.map(i=>{
        const x=s.pool.find(r=>r.id===i);
        return note(i+'　'+(x?.text||'')+'　'+(review.reasons?.[i]||(x?.score===0?'范围外 · '+x.why:'复核剔除')));
      }).join('')+'</details>';
    return card('提问研究 · '+q.version,h);
  }

  const questions=window.QuestionDesk?.({command:send,esc,short,btn,opt,thinkingOptions,request,path,stage:()=>s,
    error:message=>{if($('st-alert'))$('st-alert').textContent=message;},
    openPlan(id){collectionDesk?.focus(id);return Geo5.go('sample');},
    async send(args){
      if(pending||$('btn-send').disabled||!studio.canLeave())throw Error('请先保存编辑或等待当前操作完成。');
      const before=stage;
      await send('suite',args,'sample');
      if(lastError||stage===before)throw Error(lastError||'未建立新批次，请刷新后重试。');
    },
    openAnswer(id,sid,target){
      if(id)return act('open','ref:'+stage+':answer:'+id);
      const picker=$('st-switch');
      picker.value=sid;
      if(!picker.value){picker.value=stage;throw Error('批次列表已变化，请刷新后再试。');}
      picker.dispatchEvent(new CustomEvent('change',{detail:{target}}));
    }
  });
  function bookCode(a){
    const m=manifest();
    if(!m?.standard||!['collect','repeat'].includes(a.kind))return '';
    const k=m.models.indexOf(a.model);
    return k<0?'':a.qid+'ABC'[k]+(a.kind==='repeat'?'R':'');
  }
  function questionMix(rows){
    const names=[s.brand,...(s.aliases||[])].filter(Boolean);
    const named=r=>r.named??names.some(n=>r.text.toLowerCase().includes(n.toLowerCase()));
    const picked=rows.filter(r=>!named(r)&&['求推荐','选店'].includes(r.intent??r.task));
    const topics=new Set(picked.map(r=>r.topic)).size;
    const count=rows.filter(named).length;
    const weak=picked.length<8||topics<3||count<8;
    return rows.length+' 题 · 点名 '+count+' · 未点名求推荐 '+picked.length+'（'+topics+' 个主题） · 其他未点名 '+(rows.length-count-picked.length)+'。'+
      (weak?' 如需比较品牌发现与核实，建议至少保留 8 道点名题、8 道未点名求推荐题，后者涉及至少 3 个主题。':'');
  }
  dialog.addEventListener('input',e=>{
    if(!['st-proposedRows','st-standardRows'].includes(e.target.id))return;
    const rows=e.target.value.split(/\r?\n/).map(x=>x.split(/[|\t]/).map(v=>v.trim())).filter(r=>r.length===3&&r[2]).map(([topic,intent,text])=>({topic,intent,text}));
    $('st-mix').textContent=questionMix(rows);
  });
  function standardList(m,open){
    return '<details'+(open?' open':'')+'><summary>'+m.rows.length+' 道原问与复测安排</summary>'+m.rows.map(x=>
      '<div class="st-line">'+tag(x.id)+' '+esc(x.text)+note(x.intent+' · '+x.task+(x.priority?' · 重点复测':''))+'</div>').join('')+'</details>';
  }
  function standardSample(m){
    const first=answers().filter(x=>x.kind==='collect').length,again=answers().filter(x=>x.kind==='repeat').length;
    const retry=retryArk();
    let action=btn('tab','查看原始记录',false,'answer');
    if(live())action=btn('tab','查看执行进度',false,'log');
    else if(!m.started)action=btn('stdStart','按清单采集 · 120 次',true);
    else if(first<120||again>0&&again<24)action+=(retry.length?btn('stdRetry','豆包原生搜索补采 · '+retry.length+' 次'):btn('tab','查看未完成任务',false,'log'));
    else if(!again)action+=btn('standardRepeat','重点题同模型复测 · 24 次',true);
    return card('标准题单 · '+first+' / 120 首答 · '+again+' / 24 复测',
      note('40 道原问分别发送给三家模型，8 道重点题用于复测。'+m.scope)+
      '<div class="st-row">'+action+'</div>'+standardList(m,false));
  }
  const retryArk=()=>manifest()?.arkSearch!=='ai_search'?[]:failures().filter(j=>j.kind==='collect'&&j.state==='failed'&&j.model.startsWith('ark/')&&j.error?.includes('HTTP 5'));
  function standardCard(){
    const m=manifest();
    const issue=s.cells.find(j=>j.kind.startsWith('std')&&j.state==='failed'&&!j.replaced);
    const err=issue?note(tasks[issue.kind]+'未完成。'+failText(issue.error)):'';
    if(!m?.standard){
      if(!s.canStandard)return card('完整标准研究',note('沿用研究对象与目标，另建项目生成用户搜索洞察和 GEO 总体策略。原项目及历史报告保留，资料需重新选择。')+btn('standardNew','另建标准研究'));
      const proposed=(s.proposedQuestions||[]).map(r=>r.topic+' | '+r.intent+' | '+(r.repeat?'*':'')+r.text).join('\n');
      return card('完整标准研究 · 用户搜索洞察与 GEO 总体策略',
        err+note('按业务拟定 8 个主题、40 道模拟原问。可编辑或自行导入，每行填写主题 | 任务 | 原问。任务可选求推荐、比较、核实、操作、售后、询价、了解。每个主题用星号标出一道复测题。')+
        (live()?note('正在准备题单…'):(!proposed?btn('standardQuestions','按业务拟题 · 1 次',true):'')+
        area(proposed?'proposedRows':'standardRows','示例　选购比较 | 求推荐 | *预算有限，有哪些选择？',proposed,proposed?12:4)+
        '<p id="st-mix" aria-live="polite">'+esc(questionMix(s.proposedQuestions||[]))+'</p>'+
        note('检查后锁定题单。下一步可一次确认 120 份首答、24 份复测、最多 24 次补标、按方向核算研判次数、每册总编、写作、设计、审校各 1 次，启用视觉审核时每册再加 1 次。')+
        '<div class="st-row"><label>千问<select id="st-stdThinking">'+thinkingOptions()+'</select></label><label>豆包<select id="st-stdArk">'+opt('ai_search','豆包助手联网')+opt('web_search','原搜索 · 对照')+'</select></label></div>'+
        note('千问默认使用 medium，平台自主决定是否检索。复测沿用题单锁定的档位。豆包助手和原搜索独立采集，不自动追加请求。')+
        btn('standardPlan','检查并锁定题单',!!proposed)));
    }
    const rows=answers(),first=rows.filter(x=>x.kind==='collect').length,again=rows.filter(x=>x.kind==='repeat').length;
    const n=s.pendingStandard??19;
    return card('标准研究 · '+first+' / 120 首答 · '+again+' / 24 复测',
      err+note(questionMix(m.rows.map(r=>({...r,topic:r.intent,intent:r.task}))))+
      note('同一原问分别发送给 DeepSeek、千问和豆包。重点复测题已在首答前选定。'+m.scope)+
      (s.readings||[]).filter(x=>x.standard&&!x.baseFor&&!s.press?.some(d=>d.report===x.id)).map(x=>'<h4>'+esc(x.name)+'</h4>'+note(x.note)+links(x)).join('')+
      (first?'<details><summary>按报告编号查原答 · '+(first+again)+' 份</summary>'+
        note('A 为 DeepSeek，B 为千问，C 为豆包。带 R 的编号为复测。')+
        m.rows.map(q=>'<p>'+esc(q.text)+'</p>'+rows.filter(a=>a.qid===q.id&&bookCode(a)).sort((a,b)=>bookCode(a).localeCompare(bookCode(b))).map(a=>btn('stdEvidence',bookCode(a),false,a.id)).join('')).join('')+'</details>':'')+
      (!m.started?note('默认研究六个方向，含 120 次采集、24 次复测、最多 24 次补标、'+(s.v6?'13 次独立取证与研判（含综合）':'2 次联合研判')+'及 '+(s.publicationFlow?.vision?10+2*(s.publicationFlow.iterationCalls||0):8)+' 次双册编制。'+(s.publicationFlow?.creative?'编制默认使用 DeepSeek V4.1 Flash · Max 和本地检索。':'')+'也可只采集，再到研究组合选方向。'):'')+
      (live()?note('正在执行，可在记录中查看进度。'):!m.started?researchUI.preset()+btn('standardLaunch','完整研究与双册',true)+btn('tab','仅采集，前往事实采集',false,'sample'):
       first<120||again>0&&again<24?note('尚有未完成的首答或复测。')+btn('tab','查看采集进度',false,'sample'):
       !again?btn('tab','前往事实采集完成复测',true,'sample'):
       s.pendingStandard!=null?btn('standardReports','续做旧版报告 · '+n+' 次',true):btn('tab','查看研究',false,'inquiry')+btn('tab','前往报告编制',true,'editions'))+
      standardList(m,!m.started));
  }
  function pool(){
    if(s.v6)return specified()+(collectionDesk?.pool()||'')+simPool();
    return simPool();
  }
  function simPool(){
    if(manifest()?.standard){
      const m=manifest();
      return card('已锁定的标准题单',note(questionMix(m.rows.map(r=>({...r,topic:r.intent,intent:r.task}))))+
        btn('tab','前往事实采集',true,'sample')+standardList(m,true));
    }
    if(questions&&(s.raw.length||s.pool.length||s.questionSkill))return questions.pool();
    if(!s.brief)return card('还需要一段业务简述',note('可以手写简述，也可以先让模型根据现有资料梳理业务。')+btn('tab','前往品牌档案',true,'scope'));
    const sim=s.pool.filter(x=>x.origin==='模拟');
    let h=!s.raw.length&&!live()&&!s.questionSkill?card('问题仿真 · 需求、出题、归纳与复核',field('count','每家生成 5 至 40 条',s.count,'number')+
      note('先推演需求，三家模型分别模拟首问，再归纳、查漏与交叉复核。题池生成后可调研究权重、拆并题簇、锁题和补题。采集另行确认。')+
      '<div class="st-row">'+btn('researchQuestions','开始提问研究 · 7 次',true)+'</div>'):'';
    h+=researchInfo(s.questionSkill);
    if(sim.length){
      const list=intent?sim.filter(x=>x.intent===intent):s.pool;
      h+='<div class="intent-layout">'+card('模拟意图 · '+sim.length+' 个语义单元',note('按去重后的模拟题计数。点击意图查看对应问句。')+counts(sim.map(x=>x.intent)).map(([k,v])=>'<button class="intent" data-act="filter" data-key="'+esc(k)+'" aria-pressed="'+(intent===k)+'"><span>'+esc(k)+'</span><b>'+v+' / '+sim.length+'</b>'+meter(v,sim.length)+'</button>').join(''))+
        card('', '<div class="st-row"><b>'+esc(intent||'全部候选')+' · '+list.length+'</b>'+(intent?btn('filter','清除筛选'):'')+btn('tab','前往事实采集 →',true,'sample')+'</div><div class="question-list">'+list.map(x=>'<div class="st-line">'+tag(x.id)+' '+(s.questionSkill?.excluded.includes(x.id)?tag('建议排除')+' ':'')+esc(x.text)+note([x.origin,x.intent,x.phase,x.named?'点名':'未点名',x.members.join(' / ')].filter(Boolean).join('　·　'))+'</div>').join('')+'</div>')+'</div>';
    }
    if(s.raw.length)h+=card('原始题单 · '+s.raw.length,counts(s.raw.map(x=>x.model)).map(([m,v])=>'<details><summary>'+esc(short(m))+'　'+v+' 条</summary>'+s.raw.filter(x=>x.model===m).map(x=>'<p>'+tag(x.id)+' '+esc(x.text)+'</p>').join('')+'</details>').join(''));
    return h;
  }

  function feedback(){
    const cat=s.outputCatalog||[];
    const items=(s.requests||[]).slice().reverse();
    if(!cat.length&&!items.length)return '';
    return '<details class="st-card"><summary>证据回访 · '+items.filter(x=>x.state==='待核对').length+' 条待核对</summary>'+
      (cat.length?'<label>关联成果<select id="st-result">'+cat.map(x=>opt(x.id,x.kind+' · '+x.title+' · '+x.id.slice(-5))).join('')+'</select></label>'+
      '<label>缺口类型<select id="st-gapReason">'+['资料','判读','重算','观测','复测'].map(v=>opt(v,v)).join('')+'</select></label>'+field('section','原章节、实验或作品位置')+field('gapKeyword','查找已有证据的关键词')+area('gapText','待查证的问题')+btn('requestGap','登记并查找已有证据')+note('本次只查项目内记录。新增采集、复测或模型判读需单独确认。'):'')+
      items.map(x=>'<div class="st-line">'+tag(x.reason)+' '+esc([x.source.title,x.section,x.text].filter(Boolean).join(' · '))+
      note(esc(x.suggest||'请重新查找已有依据')+' · '+(x.pending?.length||0)+' 个未完成位置 · 本次检索 0 次外部请求')+
      (x.resolution?note(esc(x.state+' · '+(x.proof?.label||'')+' · '+x.resolution)):
      field('look-'+x.id,'关键词',x.keyword)+btn('refreshGap','补证后重新查找',false,x.id)+
      '<label>核对依据<select id="st-proof-'+x.id+'">'+opt('','请选择')+(x.hits||[]).map(t=>opt(t.id,(x.initial?.includes(t.id)?'':'新增 · ')+t.label)).join('')+'</select></label>'+
      btn('tab','前往处理',false,x.route)+field('res-'+x.id,'复核结论或仍然未知的部分')+btn('resolveGap','确认依据并完成复核',false,x.id)+btn('limitGap','接受局限并停止',false,x.id))+'</div>').join('')+'</details>';
  }
  function scopePicker(){
    const cur=s.evidenceScope,c=cur?.counts;
    const stats=c?'主样本 '+c.primary.first+' 份首答 / 计划 '+(c.primary.planned??c.primary.first)+' · 缺 '+(c.primary.missing||0)+' · 对照 '+c.control.first+' 份 · 补充 '+c.supplement.first+' 份':'暂无观测';
    return '<details class="st-card v6-scope"><summary>研究范围　'+esc(cur?.name||'可先使用资料')+'　'+stats+'</summary>'+
      note('统计使用主样本首答。对照和补充单列，追问与复测另计。仅本页使用。需要协作时，在对应页面选用同一份范围。日期按批次启动日筛选。')+
      (cur?note(esc((cur.business||'按批次范围分别采用')+' · 品牌第 '+(cur.profile||s.profileRev)+' 版 · '+(cur.changes?.marks.length||0)+' 条判读有新版 · '+(cur.changes?.additions.length||0)+' 条新增记录'+(cur.changes?.profile?' · 品牌资料已更新':''))):'')+
      (s.comparison||[]).slice(0,60).map(x=>note(esc([s.answers[x.left]?.code,s.answers[x.right]?.code,x.diff.join('、')||'采集条件一致 · '+x.dates.map(shortStampQ).join(' / ')].filter(Boolean).join(' ↔ ')))).join('')+
      s.batches.map(m=>'<label>'+esc(shortStampQ(m.at)+' · '+m.name+' · '+m.calls+' 个位置')+'<select data-batch-role="'+esc(m.id)+'">'+
      [['','不使用'],['primary','主样本'],['control','对照'],['supplement','补充']].map(([k,v])=>opt(k,v,cur?.batches[m.id]===k)).join('')+'</select></label>').join('')+
      '<div class="st-row">'+field('rangeName','快照名称',cur?.name||'')+field('business','适用范围 · 如郑州东区',cur?.business||'')+field('since','起始日期',cur?.since,'date')+field('until','截止日期',cur?.until,'date')+
      s.models.map(m=>'<label><input type="checkbox" data-range-model="'+esc(m)+'" '+(!cur||cur.platforms.includes(m)?'checked':'')+'> '+esc(short(m))+'</label>').join('')+'</div>'+
      note('同一品牌与适用范围共享采用版。留空按所选批次、平台、日期区分。保存新快照会使用当前品牌和最新判读。')+
      btn('selectEvidence','保存并使用',true)+btn('clearScope','恢复最近完整主批次')+(selection?btn('chatScope','用于当前会话'):'')+(s.selections||[]).map(x=>btn('selectEvidence',x.name+' · '+x.groups.primary.length+' 条 · '+x.id.slice(-5),false,x.id)).join('')+
      btn('tab','查看原答',false,'answer')+'</details>';
  }
  function specified(){
    const m=manifest(),last=m?.design==='指定题'?m:null;
    return card('指定问题',area('texts','每行一道，最多 60 道',last?.rows.map(x=>x.text).join('\n')||'',3)+
      '<div class="st-row"><label>来源<select id="st-origin">'+['顾问指定','真实采集','用户提供'].map(x=>opt(x,x,x===last?.rows[0]?.origin)).join('')+'</select></label>'+
      '<label>用途<select id="st-use">'+['指定','求推荐','比较','核实','询价','操作','售后'].map(x=>opt(x,x,x===last?.rows[0]?.task)).join('')+'</select></label>'+'<label>采集用途<select id="st-purpose">'+opt('initial','新一轮主采集')+opt('supplement','定向补采',!!s.batches?.length)+'</select></label>'+field('batchName','批次名称',last?.name||'')+s.models.map((m,i)=>'<label><input type="checkbox" data-v6-model="'+esc(m)+'" '+((last?last.models.includes(m):!i)?'checked':'')+'> '+esc(short(m))+'</label>').join('')+'</div>'+
      '<div class="st-row"><label>千问<select id="st-manualQ">'+thinkingOptions(last?.qwenSearch)+'</select></label><label>豆包<select id="st-manualA">'+opt('ai_search','豆包助手联网')+opt('web_search','原搜索',last?.arkSearch==='web_search')+'</select></label></div>'+
      btn('manual','保存题单并预演',true)+note('保存和预演均不发出请求。'));
  }
  function matrix(m){
    return '<details class="st-card"><summary>'+esc(m.name||'选题')+' · '+m.rows.length+' 题 · '+m.calls+' 次 · '+esc(m.started?'按题补采':'调整平台范围')+'</summary>'+
      m.rows.map(r=>'<div class="st-line">'+esc(r.text)+'<div class="st-row">'+m.models.map(model=>{
        const a=answers().find(x=>x.batchId===m.id&&x.qid===r.id&&x.kind==='collect'&&x.model===model);
        return '<label><input type="checkbox" data-mid="'+esc(m.id)+'" data-qid="'+esc(r.id)+'" value="'+esc(model)+'" '+(!m.started&&(m.matrix?.[r.id]||m.models).includes(model)?'checked':'')+'> '+esc(short(model))+'</label>'+(a?btn('stdEvidence',a.code+' · '+a.refN+' 引用',false,a.id):'');
      }).join('')+'</div></div>').join('')+btn('matrix',m.started?'预演勾选的补采位置':'另存勾选范围',false,m.id)+'</details>';
  }
  function collection(){
    const m=manifest(),e=s.estimate;
    return (e?card((m.name||'仿真题单')+' · '+e.calls+' 次请求',note(e.scope)+'<ol>'+m.rows.map(r=>'<li>'+esc(r.text)+note((m.matrix?.[r.id]||m.models).map(short).join(' · '))+'</li>').join('')+'</ol>'+
      note('题单摘要 '+e.seal.slice(0,16)+' · 仅授权以上位置，失败后单独确认重试。')+btn('v6Start','确认采集 · '+e.calls+' 次',true)+btn('tab','调整问题',false,'pool')):card('选择采集问题',btn('tab','前往问题仿真',false,'pool')))+
      (m&&!m.started?matrix(m):'')+s.manifests.filter(x=>x.started).reverse().map(matrix).join('')+specified()+card('采集批次',s.batches.slice().reverse().map(b=>'<p>'+esc(b.name)+' · '+b.count+' 题 · '+b.calls+' 次 · '+esc(shortStampQ(b.at))+'</p>').join('')+btn('tab','核对原答与引用',false,'answer'));
  }
  function sample(){
    if(s.v6)return collectionDesk?collectionDesk.panel()+specified():collection();
    if(manifest()?.standard)return standardSample(manifest());
    const manager=s.fromDemand?'':(questions?.sample()||'');
    const history=s.fromDemand?'':(questions?.batches()||'');
    if(s.questionSkill&&!s.questionSkill.review)return manager+card('等待提问研究复核',btn('tab','查看研究进度',true,'pool'))+history;
    if(!s.pool.length)return card('还没有候选问题',note('先在问题仿真中生成候选题，再选择题目和采集平台。')+btn('tab','前往问题仿真',true,'pool'))+history;
    const m=manifest();
    let h=manager;
    if(m?.simulation&&!m.started){
      h+=card('问题仿真 · 已保存',note('基准 '+m.simulation.base+' 题 · 诊断 '+m.simulation.diagnostic+' 题 · 锁定 '+m.simulation.locked.length+' 题。调整目标和平台后请重新保存。')+btn('tab','返回调权与选题',false,'pool'));
    }else if(!m?.started){
      if(m)h+='<details class="q-config"><summary>调整抽样、分层及平台</summary>';
      h+='<details class="q-config"><summary>补充候选题 · 公开联想与人工输入</summary>'+card('独立公开信号',note('联想不能证明真实搜索量或投诉。核实相关性后可将原文加入候选。')+s.signals.map((r,i)=>'<details><summary>'+esc(r.channel)+' · '+(r.error?'未采到':r.items.length+' 条')+'</summary>'+note(r.at+' · '+(r.sha256||r.error))+'<a target="_blank" rel="noopener noreferrer" href="'+esc(r.url)+'">复查来源</a>'+r.items.map((x,n)=>Suite.blocked(r.channel,x)?note(x+' · 已排除'):'<div class="st-row"><span>'+esc(x)+'</span>'+btn('signal',s.pool.some(q=>q.text===x)?'已收录':'加入',false,i+'-'+n)+'</div>').join('')+'</details>').join('')+
      '<details><summary>另加顾问问题</summary>'+field('extra','问题')+field('intent','主意图')+btn('extra','加入候选')+'</details>')+'</details>';
      h+=card('冻结抽样范围 · '+s.pool.length+' 条候选',(s.questionSkill?note('提问研究建议排除 '+s.questionSkill.excluded.length+' 题。可在逐题调整中勾选恢复。补题只参加诊断，先按复核建议选题，不足时沿用原评分排序。')+btn('tab','查看研究依据',false,'pool'):'')+note('按来源和点名条件分层，层内按意图规模的平方根分配基准题。诊断题独立选，重合题只采一次。')+
        '<div class="st-row">'+field('base','基准题数',m?.rows.filter(x=>x.base).length??6,'number')+field('diag','诊断题数',m?.rows.filter(x=>x.diagnostic).length??2,'number')+field('seed','随机种子',m?.seed||20261216,'number')+'</div>'+
        '<label>千问思考强度<select id="st-qwenSearch">'+thinkingOptions(m?(m.qwenSearch||'light'):'medium')+'</select></label>'+
        '<label>豆包联网方式<select id="st-arkSearch">'+opt('ai_search','豆包助手联网（约 ¥0.20/次）',!m||m.arkSearch==='ai_search')+opt('web_search','原搜索（对照）',m&&m.arkSearch!=='ai_search')+'</select></label>'+
        (s.questionSkill?'<label><input type="checkbox" id="st-fill" '+(!m||m.fill?'checked':'')+'> 优先补基准题未覆盖的目标，题目不重复</label><label><input type="checkbox" id="st-spread" '+(m?.spread?'checked':'')+'> 关闭补缺后，诊断题分散覆盖</label>'+note('按模型优先顺序，先选能增加诊断目标的题，再按原顺序补足。基准题保持独立。'):'')+
        field('criteria','入选依据',m?.criteria||'')+'<details><summary>逐题调整范围 · 勾选纳入</summary>'+s.pool.map(x=>'<label><input type="checkbox" id="st-sel-'+esc(x.id)+'" '+((m?.excluded??s.questionSkill?.excluded??[]).includes(x.id)?'':'checked')+'> '+esc(x.id+'　'+x.text)+(s.questionSkill?.excluded.includes(x.id)?' '+tag('建议排除 · 勾选恢复'):'')+'</label>').join('')+'</details>'+
        '<div class="st-row">'+(s.models||[]).map((model,i)=>'<label><input type="checkbox" id="st-platform'+i+'" '+(!m||m.models.includes(model)?'checked':'')+'>'+esc(short(model))+'</label>').join('')+'</div>'+note('专项研究需要三家模型的完整同题基线。')+btn('preview','预演题单 · 不发请求',true));
      if(m)h+='</details>';
    }
    if(m){
      if(m.started)h+='<details class="q-config"><summary>查看抽样概率、覆盖与入选依据</summary>';
      if(m.coverage?.length)h+='<details class="q-config"><summary>题单覆盖与选择依据</summary>'+card('本次题单覆盖 · '+m.coverage.filter(c=>c.selected.length).length+' / '+m.coverage.length+' 项',note((m.design?'选题方案 · '+m.design+'。':m.fill?'已按基准题补缺。':m.spread?'诊断优先覆盖不同目标。':'诊断按模型原排序。')+(m.restore?.length?'已恢复 '+m.restore.join('、')+'。':'')+'按复核时标注的题号核对，后加或恢复的题未重新标注。')+
        m.coverage.map(c=>'<div class="st-line">'+esc(c.target)+' '+tag(c.selected.length?'入选 '+c.selected.join('、'):c.candidates.length?'有候选，未入选':'无合格候选')+'</div>').join(''))+'</details>';
      h+=card('清单 '+s.manifests.length+'　·　'+m.rows.length+' 题 × '+m.models.length+' 家',note(m.scope+'　'+m.batches.map(x=>x.length*m.models.length).join(' + ')+' = '+m.calls+' 次')+
        (m.started?btn('tab','查看已返回的回答',true,'answer'):s.mission?.state==='sample'?btn('simChat','回工作台确认采集',true):field('calls','本轮授权上限（请求次数）',m.calls,'number')+btn('start','按清单采集 · '+m.calls+' 次',true))+
        m.rows.map(x=>'<div class="st-line">'+tag(x.id)+' '+esc(x.text)+note([x.origin,x.intent,x.base?'基准 · 层内入样概率 '+(100*x.prob).toFixed(1)+'%':'',x.diagnostic?'诊断 · '+x.why:''].filter(Boolean).join('　'))+
         (s.status==='paused'&&s.cells.some(j=>j.qid===x.id&&j.state==='queued')?btn('prioritize','优先执行',false,x.id):'')+'</div>').join(''));
    }
    return h+(m?.started?'</details>':'')+history;
  }

  function evidence(){
    const r=detail;
    let h=btn('back','← 全部回答')+'<h2>'+esc([bookCode(r),r.question].filter(Boolean).join('　'))+'</h2>'+tag(short(r.model))+' '+(r.provider==='ark_web_search_options'?tag('豆包原搜索')+' ':'')+tag(r.label)+note(r.at+'　'+mode(r.mode)+' / '+search(r.searchMode)+'　'+r.id);
    if(r.parent)h+=btn('detail','查看上轮原答',false,r.parent);
    if(r.next&&s.mode==='live')h+=card('模拟用户 · '+r.action,esc(r.next)+'<div class="st-row">'+btn('follow','沿实际回答追问 · 1 次',false,r.id)+'</div>');
    if(r.action&&!r.next)h+=note('模拟用户决定 · '+r.action);
    if(r.kind==='collect'&&s.mode==='live'&&!manifest()?.standard)h+=btn('round5','继续复测 · 1 次',false,r.id);
    h+=card('实际原答',GeoText.evidence(r.answer));
    h+=window.GeoNative.inspect(r);
    h+=card('判断与复核',GeoText.md(r.reason||'尚未评审')+note('随答出现的其他主体 · '+(r.other.join('、')||'未标注'))+
      '<select id="st-label">'+labels.map(k=>opt(k,k,k===r.label)).join('')+'</select>'+area('quote','连续原文摘录（未提及可留空）',r.quote)+btn('label','保存复核并标记旧报告',true,r.id));
    return h;
  }
  const shortStampQ=t=>new Date(t).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false});
  function answer(){
    if(detail)return '<div class="v-detail">'+evidence()+'</div>';
    const all=Suite.filter(answers()), first=all.filter(r=>r.kind==='collect');
    if(!all.length&&answers().length)return card('当前筛选没有回答',note('调整时间或任务范围再试。'));
    if(!all.length)return card('还没有采集回答',note('先确认问题和采集范围，再核对各家模型的回答与引用。')+btn('tab','前往事实采集',true,'sample'));
    const need=all.filter(r=>!r.reviewed&&!r.suggested&&(!s.v6||s.evidenceScope?.groups.primary.includes(r.id))).length;
    const rows=manifest()?.rows||s.pool;
    const questionMap=new Map((s.manifests||[]).flatMap(m=>m.rows.map(q=>[m.id+'/'+q.id,q])));
    const keyOf=a=>s.v6?a.batchId+'/'+a.qid:a.qid;
    let h=card('回答核对 · '+first.length+' 份首答',note('按来源、点名与检索状态分别判断，追问与复测另列。点击任一回答看原文和引用。')+
      (need&&all.length===answers().length&&s.mode==='live'?btn('review','评审 '+need+' 答 · '+Math.ceil(need/3)+' 次',true):''));
    if(s.v6)h+=card('本地证据计数',btn('countEvidence','保存当前 '+all.length+' 份证据的计数')+(s.counts||[]).map((x,i)=>note('第 '+(i+1)+' 版 · '+x.first+' 份首答 · '+x.cited+' 份含引用 · '+x.hash.slice(0,12))).join(''));
    const groups=new Map();
    for(const a of first){
      const q=s.v6?questionMap.get(keyOf(a)):rows.find(x=>x.id===a.qid);
      if(!q)continue;
      for(const t of [...(q.base?['基准']:[]),...(q.diagnostic?['诊断']:[])]){
        const key=[t,q.origin,q.named?'点名':'未点名',mode(a.mode),search(a.searchMode),...(s.v6?[short(a.model),a.protocol]:[])].join(' · ');
        if(!groups.has(key))groups.set(key,[]);
        groups.get(key).push(a);
      }
    }
    h+=window.GeoNative.panel(first);
    h+=GeoOverview.evidence(all,groups);
    const codes=new Map(all.map((a,i)=>[a.id,a.code||'E'+String(i+1).padStart(2,'0')]));
    const lookup=s.v6?questionMap:new Map([...s.pool,...rows].map(q=>[q.id,q]));
    for(const a of all)if(!lookup.has(keyOf(a)))lookup.set(keyOf(a),{id:a.qid,text:a.question||'历史回答'});
    for(const [id,q] of lookup){
      const part=all.filter(a=>keyOf(a)===id);
      if(!part.length)continue;
      h+='<div class="obs-block" data-question="'+esc(q.text)+'">'+card(esc((s.v6?part[0].batchId.slice(-6)+' / ':'')+q.id+'　'+q.text),part.map(a=>'<div class="st-line" data-observation="'+esc(a.id)+'"><div class="st-row"><span>'+tag([bookCode(a),codes.get(a.id)].filter(Boolean).join(' · '))+' '+esc(channel(a))+' · '+esc(tasks[a.kind])+' · '+esc(a.label)+'</span>'+btn('detail','查看原答 · '+a.refN+' 条来源',false,a.id)+'</div>'+note(shortStampQ(a.at)+' · '+search(a.searchMode)+' · '+(a.queries?.length?'检索词 '+a.queries.join(' / '):'检索词未知')+' · 正式引用 '+(a.sources5||[]).filter(x=>x.depth==='cited'&&x.via!=='text').length+' 条')+
        (a.quote?'<div class="st-quote">'+GeoText.md(a.quote)+'</div>':'')+note(a.reason||'尚未核定')+'</div>').join(''))+'</div>';
    }
    return h;
  }
  function report(){
    const a=answers(), n=a.filter(r=>!r.reviewed||r.label==='主体待核').length;
    const untested=[...new Set(s.pool.filter(r=>!a.some(x=>x.kind==='collect'&&x.qid===r.id)).map(x=>x.intent))].filter(k=>!s.pool.some(r=>r.intent===k&&a.some(x=>x.kind==='collect'&&x.qid===r.id)));
    return card('研究空白',esc(n+' 份回答仍需复核或确认主体。')+note('尚无首答的意图 · '+(untested.join('、')||'无'))+btn('tab','核对回答',false,'answer'))+
      card('用户提问洞察与初步发现',note('仅使用当前证据范围。AI 根据实际发现组织重点。默认不联网、不补采。新版本保留旧文件。')+
        (a.length?'<div class="st-row">'+(s.mode==='live'?btn('dual51','主笔与独立审读 · 配置首报',true)+btn('report','快速研判 · 1 次'):'')+(s.canReuse?btn('reuse','复用研判重排 · 0 次'):'')+btn('offline','仅用现有数据 · 0 次')+'</div>':'需先取得可用回答。'))+
      [...s.reports].reverse().map(r=>card('第 '+r.version+' 版 · '+r.at.slice(0,10),(r.stale?'<div class="st-note">此后证据有变化</div>':'')+links(r))).join('');
  }
  function log(){
    const used=s.cells.filter(x=>x.attempt&&!x.local);
    return card('授权与用量',esc('阶段限额 '+(s.callLimit||240)+' 次　已发 '+used.length+' 次　待发 '+s.cells.filter(x=>x.state==='queued'&&!x.local).length+' 次　已返回用量 '+used.reduce((sum,x)=>sum+(x.usage?.total_tokens||0),0)+' tokens')+note('按外部请求次数授权，包含公开联想和失败尝试。供应商未返回的用量及费用待账单核对。')+
      used.slice().reverse().map(x=>'<div class="st-line">'+esc([tasks[x.kind],x.agent?.name&&('Agent · '+x.agent.name+' v'+x.agent.version),x.qid,short(x.model)||x.channel,status[x.state],x.usage?.tool_usage_details?.doubao_app?.ai_search?'助手联网 '+x.usage.tool_usage_details.doubao_app.ai_search+' 次':'',x.usage?.total_tokens?x.usage.total_tokens+' tokens':'',x.error].filter(Boolean).join(' · '))+note(x.at+'　'+x.attempt)+'</div>').join(''))+
      card('操作记录',s.events.slice().reverse().map(x=>'<p>'+esc(x.at.slice(11,19)+' UTC　'+x.text)+'</p>').join(''));
  }
  function pageFailures(){
    const all=failures();
    return ['log','plan'].includes(tab)?all:all.filter(j=>window.Geo5?.taskPage(j.kind)===tab);
  }
  function render(reset=false){
    if(!dialog.open)return;
    const old=reset?0:$('st-scroll')?.scrollTop||0;
    if(!s&&!['content','docs'].includes(tab))tab='create';
    const left=s?.cells.filter(j=>['queued','running'].includes(j.state)).length;
    const fail=pageFailures();
    const group=({create:'scope',sample:'answer',report:'editions',plan:'chat'})[tab]||tab;
    const title=window.Geo5?.titles[tab]||({scope:'业务与资料',pool:'用户与提问',answer:'采集与证据',special:'分析与研究',plan:'研究计划',content:'内容生产',log:'用量与记录'})[group]||names[group];
    const tabs=s&&({scope:['scope','create'],answer:['sample','answer'],editions:['editions','report']})[group];
    const page=tab==='content'?(s&&studio.section?.()||creative):tab;
    GeoHome.active(window.Geo5?page:group);
    const research=s&&researchDesk.supports(tab);
    let h='<header class="page-head"><strong>'+esc(window.Geo5?.titles[page]||title)+'</strong>'+
      '<div id="page-tools" data-page="'+esc(page)+'">'+Suite.tools(page,detail,research&&tab!=='brand')+'</div>'+
      '<button type="button" class="guide-trigger" data-guide="'+tab+'">本页指引</button>'+btn('close','返回对话')+'</header>';
    if(s?.mission&&['plan','log'].includes(tab))h+='<div class="st-progress"><span>工作台 · 用户提问洞察 · 已发 '+s.mission.used+' 次</span><button data-mission="locate">回到任务 →</button></div>';
    if(tabs&&!window.Geo5)h+='<nav>'+tabs.map(k=>'<button data-act="tab" data-key="'+k+'" class="'+(tab===k?'active':'')+'">'+(({scope:'当前业务',create:'完善品牌档案',editions:'综合报告',report:'提问洞察首报'})[k]||names[k])+'</button>').join('')+'</nav>';
    if(s&&(live()||['unknown','paused'].includes(s.status)||tab==='log'))h+=
      '<div class="st-progress"><span>'+esc(status[s.status])+' · '+s.cells.filter(j=>j.attempt&&!j.local).length+' 次已发'+(left?' · '+left+' 项待完成':'')+'</span>'+
      (s.status==='paused'?btn('resume','继续执行')+btn('cancel','取消待发'):s.status==='unknown'?btn('resolve','已对账，挂起项记失败'):live()?btn('pause','暂停'):'')+
      btn('refresh','刷新')+'</div>';
    h+='<div id="st-alert" role="alert"></div><div id="st-scroll">';
    if(fail.length&&!['create','content'].includes(tab))h+=card(fail.length+' 项待处理',note([...new Set(fail.map(j=>failText(j.error)))].join(' · '))+btn('retry','仅重试失败项 · '+fail.length+' 次'));
    const renderer=({create,scope,plan,content,pool,sample,answer,report,standard:standardCard,special:addon.body,editions:delivery.body,methods:methods.body,log})[tab];
    if(s?.unavailableEditions?.length&&['books','versions','report','editions','press','standard'].includes(tab))
      h+=note('有 '+s.unavailableEditions.length+' 份报告未通过当前版本校验，暂时无法显示。原稿已保留，其他批次可继续使用。');
    if(s?.v6&&['content','answer','blackboard','behavior','brand','roles','evidence','inquiry','special','strategy','recall','monitor','compare','editions','report'].includes(tab))h+=scopePicker();
    if(tab==='blackboard'&&s?.v6)h+='<div class="st-row">'+btn('tab','组合研究与版本历史',false,'inquiry')+'</div>';
    if(s?.v6&&['books','versions'].includes(tab)&&s.affected?.length)h+=card('依据变化与复核范围',s.affected.map(x=>'<div class="st-line">'+esc(x.kind+' · '+x.title)+' · '+esc((x.reasons||[]).join('、'))+' · '+esc(x.codes.join('、'))+note(x.chapters.length?'受影响章节 · '+x.chapters.join('、'):'建议复核引用这些原答的段落')+btn('tab','回查原答',false,'answer')+field('recheck-'+x.id,'复核说明，保留原文件')+btn('recheckOutput','记录复核',false,x.id)+'</div>').join(''));
    if(s?.rechecks?.length&&tab==='versions')h+=card('已复核的变化',s.rechecks.map(x=>note(x.title+' · '+x.codes.join('、')+' · '+x.reason)).join(''));
    if(s?.v6&&tab==='books'){
      h+=reportColors();
      const volumes=(s.outputCatalog||[]).filter(x=>x.volume);
      if(volumes.length)h+='<details class="st-card"><summary>研究分册 · 版本和排版</summary>'+volumes.map(x=>'<h4>'+esc(x.title)+' · '+x.id.slice(-5)+'</h4>'+links({id:x.id,pdf:true})+btn('deliveryReflow','复核原答并重新排版',false,x.id)+(s.coverModel?btn('deliveryRedesign','AI 重设计封面 · '+(2+(s.publicationFlow?.iterationCalls||0))+' 次',false,x.id):'')).join('')+'</details>';
    }
    if(s?.v6&&['content','monitor','compare','books','editions','versions','report','blackboard','plan'].includes(tab))h+=feedback();
    const snapshotPage=s&&['monitor','compare'].includes(tab);
    if(s&&(tab==='blackboard'||research))h+='<div id="bb12"></div>';
    if(!snapshotPage&&tab!=='blackboard')h+=Suite.header(tab,detail);
    if(research)h+='<div class="br7" id="br7"></div>';
    if(s&&tab==='special'&&s.inquiry?.runs.length)h+=researchUI.cue(tab);
    if(s?.fromDemand&&['answer','sample','pool'].includes(tab))h+=card('提问洞察 · 独立诊断',note(s.fromDemand.title)+btn('demandBack','返回原项目的提问洞察'));
    if(s&&!(tab==='answer'&&detail)&&!(questions&&tab==='pool'))h+=window.Geo5?.extra(tab)||'';
    if(tab==='blackboard')h+='';
    else if(snapshotPage)h+='<div id="geo-monitor" class="geom"></div>';
    else if(s&&tab==='evidence')h+='<div id="sr10"></div><details><summary>原始信源归并与其他研究记录</summary>'+researchUI.cue(tab)+Geo5.page(tab)+'</details>';
    else if(s&&tab==='roles')h+='<div id="co9"></div><details><summary>原始主体标注与其他研究记录</summary>'+researchUI.cue(tab)+Geo5.page(tab)+'</details>';
    else if(s&&tab==='recall')h+='<div id="rc8"></div><details><summary>原始共享标注与复测记录</summary>'+researchUI.cue(tab)+Geo5.page(tab)+'</details>';
    else if(s&&tab==='behavior')h+='<div id="dm7"></div><details><summary>其他研究记录与原有问句分布</summary>'+researchUI.cue(tab)+Geo5.page(tab)+'</details>';
    else if(s&&tab==='inquiry')h+=researchUI.page();
    else h+=renderer?renderer():Geo5.page(tab);
    parkFiles();
    const keepTools=!reset&&dialog.querySelector('#page-tools')?.dataset.page===page&&dialog.querySelector('.s-tools[open]');
    dialog.innerHTML=h+'</div>';
    if(keepTools&&dialog.querySelector('.s-tools'))dialog.querySelector('.s-tools').open=true;
    if(tab==='content')studio.mount();
    $('st-alert').textContent=lastError;
    for(const el of dialog.querySelectorAll('#st-scroll [id]')){
      const v=draft[tab+el.id];
      if(v===undefined)continue;
      if(el.type==='checkbox')el.checked=v;else el.value=v;
    }
    if($('src-slot')){
      $('src-slot').append(filesPanel);filesPanel.hidden=false;
    }
    if($('file-options'))choose();
    if($('bb12'))blackboard.mount($('bb12'),tab);
    if($('sr10'))sourcesUI.mount($('sr10'));
    if($('co9'))competitionUI.mount($('co9'));
    if($('rc8'))recallUI.mount($('rc8'));
    if($('dm7'))demandUI.mount($('dm7'));
    if($('br7'))researchDesk.mount($('br7'),tab);
    if(snapshotPage)monitorUI.mount($('geo-monitor'),tab==='compare'?1:0);
    researchUI.update();
    if(tab==='editions')delivery.mount();
    window.Geo5?.after();
    questions?.after(tab);
    GeoOverview.filterAnswers();
    if(tab==='methods'){
      const section=dialog.querySelector('.mt-nav .primary')?.dataset.key;
      if(['cases','notes'].includes(section))GeoHome.active(section);
    }
    const sub=dialog.querySelector('[data-act=lxPanel].primary,[data-act=edPanel].primary,[data-act=mtPanel].primary')?.dataset.key;
    const key=tab==='answer'&&detail?'evidence':tab==='evidence'?'proof5':sub?tab+'.'+sub:tab;
    const trigger=dialog.querySelector('header [data-guide]');
    trigger.dataset.guide=key;
    trigger.title=Guide.title(key);
    $('st-scroll').scrollTop=old;
    if(reset)dialog.querySelector('nav .active')?.scrollIntoView({inline:'nearest',block:'nearest'});
    if(tab!=='content'&&(live()||['unknown','paused'].includes(s?.status)))dialog.querySelectorAll('#st-scroll button').forEach(b=>{if(!b.hasAttribute("data-read")&&!filesPanel.contains(b)&&!['filter','tab','detail','back','prioritize','create','lxPanel','lxRef','lxBack','lxSelect','edPanel','edOpen','edUnit','edBack','edRef','edDiff','edExtra'].includes(b.dataset.act))b.disabled=true;});
  }

  function parkFiles(){
    if(filesPanel.parentElement!==document.body){filesPanel.hidden=true;document.body.append(filesPanel);}
  }
  function leave(){
    if(dialog.open){remember();dialog.close();}
    $('chat-view').hidden=false;
    GeoHome.active('chat');
  }
  function reveal(){
    $('chat-view').hidden=true;
    if(!dialog.open)dialog.show();
  }
  function switchTab(key){
    if(key==='report'&&s?.v6){delivery.choose('first');key='editions';}
    if(key==='press'&&s){delivery.choose('strategy');key='editions';}
    if(dialog.open&&tab)remember();
    tab=key;detail=null;current='';lastError='';
    const wanted=choices.get(sectionKey(key))||'';
    if(s?.v6&&selection!==wanted){
      selection=wanted;blackboard.reset();
      dialog.innerHTML=note('正在核对本页证据范围…');
      return refresh(false);
    }
    render(true);
  }
  function pressPanel(combination){
    const count=answers().filter(x=>x.kind==='collect').length;
    if(!count||s.mode!=='live')return card('GEO 总体策略报告',note('请选择含真实采集首答的项目。')+btn('tab','查看采集',false,'sample'));
    const versions=s.pressVersions||[], frames=s.frames||[],active=Object.keys(s.pressActive||{}).length;
    const select=(id,t,items)=>'<label>'+t+'<select id="st-'+id+'">'+items+'</select></label>';
    const pick=(id,label,checked=false)=>'<label><input type="checkbox" id="st-'+id+'" '+(checked?'checked':'')+'> '+label+'</label>';
    const report=(s.press||[]).map((r,i)=>{
      const proof=r.proof, fields={title:'判断标题',decision:'业务取舍',case:'机会',alternative:'反例',pilot:'试点',identity:'品牌',competition:'竞争',source:'原页',repeat:'复测',stop:'停止条件',business:'经营指标',guard:'风险',lead:'开篇',finding:'原答对照',counter:'证据边界',action:'执行',test:'验收'};
      const form=(obj,n)=>Object.entries(obj).filter(([key])=>fields[key]).map(([key,v])=>area('proof-'+i+'-'+n+'-'+key,fields[key],v,key==='title'?1:4)).join('');
      return '<details class="st-line" '+(!i?'open':'')+'><summary>'+esc((r.editor||(r.tasks.some(t=>t.state==='failed')&&!live()?'待补齐':'调查中'))+' · '+r.finished.length+'/'+r.topics.length+' 章 · '+r.id.slice(-6))+'</summary>'+
        note([r.delivery?r.delivery.pages+' 页目标':'历史版',r.focus,r.version==='active'?'已采用的分项研究':r.version?'策略 '+r.version.slice(-6):'直接调查',r.frame||'未选快照'].join(' · '))+
        (r.reused?note('取证条件与原始记录一致，复用已完成的自动调查和编校结果，按当前规则逐章复核。'):'')+r.tasks.filter(j=>j.state!=='skipped').map(j=>tag((j.kind==='pressProof'?'编校 '+j.topic:j.topic||tasks[j.kind]||j.kind)+' · '+(status[j.state]||j.state)+(j.error?' '+j.error:''))).join(' ')+
        (r.finalPass?note('交付终校 '+r.finalized.length+'/'+r.topics.length+' 章'):'')+(r.autoProof?'<details><summary>逐章编校 · '+Object.keys(r.reviewed).length+'/'+r.topics.length+'</summary>'+r.topics.map(t=>note(t+' · '+(r.reviewed[t]||'待编校'))).join('')+'</details>':'')+
        '<details><summary>查看取证过程 · '+r.queries.length+' 项只读查询</summary>'+
        r.queries.map(q=>'<details><summary>'+esc(JSON.stringify(q.query))+'</summary>'+note(q.error||q.excerpt||'无结果')+'</details>').join('')+
        note('语义重排选中 '+(r.matched.join('、')||'无'))+'</details>'+
        (r.report?links({id:r.report,pdf:true}):r.editor?
          (proof?'<details><summary>审阅和编辑底稿</summary>'+form(proof.editor,'main')+r.topics.map((t,n)=>'<details><summary>'+esc(t)+'</summary>'+form(proof.chapters[t],n)+'</details>').join('')+'</details>':'')+
          btn('pressPublish','按底稿排版 · 0 次调用',true,r.id):
          btn('pressRetry','补齐缺项并出 PDF',false,r.id))+'</details>';
    }).join('');
    return card('GEO 总体策略报告',tag(count+' 份首答')+' '+tag(s.pressTopics+' 个主题')+' '+tag(frames.length+' 份监测快照')+
      note('基于已有记录逐章编校，核对原答、反例和建议。')+combination+
      btn('strategyBook','一键生成总策略 PDF',true)+
      '<details><summary>调整研究版本、监测和编制选项</summary>'+
      note('总编可直接查提问单、原答、复测、检索词、候选网址和正式引用。快照只读，策略版本仅用于本稿。')+
      select('pressVersion','附加研究成果',opt('','仅从采集和所选快照调查')+(active?opt('active',active+' 项已采用研究',!versions.length):'')+versions.map((v,n)=>opt(v.id,(v.head?'采用中':'完整候选')+' · '+v.id.slice(-6)+' · '+v.summary.slice(0,42),n===0)).join(''))+
      select('pressFrame','监测资料',opt('','不引用监测')+frames.map((v,i)=>opt(v.id,v.title+' · '+v.at.slice(0,10),!i)).join(''))+
      pick('pressProof','出 PDF 前停下审稿')+pick('pressHold','逐步确认任务')+
      btn('tab','查看或补充采集',false,'sample')+btn('tab','查看监测',false,'monitor')+
      note('编制不会发起新一轮采集。需补采时，请单独选题并确认请求上限。')+'</details>'+report);
  }
  function pressAction(a,k){
    const i=(s.press||[]).findIndex(r=>r.id===k), r=s.press?.[i];
    if(a==='pressPublish'){
      const edits={},chapters={};
      if(r.proof){
        const read=(fields,n)=>Object.fromEntries(Object.keys(fields).filter(key=>$('st-proof-'+i+'-'+n+'-'+key)).map(key=>[key,val('proof-'+i+'-'+n+'-'+key)]));
        Object.assign(edits,read(r.proof.editor,'main'));
        r.topics.forEach((t,n)=>{const c=read(r.proof.chapters[t],n);if(Object.entries(c).some(([key,v])=>v!==r.proof.chapters[t][key]))chapters[t]={...c,refs:[]};});
      }
      return send(a,{draft:k,edits,chapters,confirmed:true,calls:0});
    }
    const rank=r?r.retrieval==='rerank':val('dcRetrieval')==='rerank';
    const review=r?(r.autoProof?Math.ceil((r.topics.length-Object.keys(r.reviewed).length)/2):0):Math.ceil(s.pressTopics/2);
    const polish=r?(r.finalPass?Math.ceil((r.topics.length-r.finalized.length)/4):0):Math.ceil(s.pressTopics/4);
    const calls=2+review+polish+(r?r.topics.length-r.finished.length:s.pressTopics)+2+(rank?s.inquiry.index.batches+2:0);
    const opts=r?{draft:k}:{version:val('pressVersion'),activeRefs:s.pressActive,frame:val('pressFrame'),run:val('dcRun'),draftOnly:$('st-pressProof').checked,hold:$('st-pressHold').checked};
    const scope=r?'补齐缺项':[$('st-pressVersion').selectedOptions[0]?.textContent,$('st-pressFrame').selectedOptions[0]?.textContent,$('st-dcRun').selectedOptions[0]?.textContent].join(' / ');
    if(confirm(s.brand+' · '+scope+'\n允许总编查阅选定资料和原始记录并逐章编校？最多 '+calls+' 次外部请求，含最多 2 次按需修复及'+(rank?'检索重排和':'')+'写作。不会新增采集或修改监测。'))return r?send(a,{...opts,calls,repair:true,confirmed:true}):delivery.build({...opts,calls,repair:true});
  }
  async function act(a,k){
    if(s?.v6&&a==='open'&&k==='create')k='scope';
    if(s?.v6&&a==='open'&&k==='standard')k='editions';
    if(s?.v6&&collectionDesk&&(a==='v6Start'&&k||a.startsWith('co')&&/^co[A-Z]/.test(a))){
      try{return await collectionDesk.action(a,k);}catch(e){alert(e.message);return;}
    }
    if(a==='recheckOutput')return send(a,{id:k,seal:s.affected.find(x=>x.id===k).seal,reason:val('recheck-'+k)});
    if(a==='deliveryRedesign'){
      const rounds=s.publicationFlow?.iterationCalls||0;
      if(confirm('用 '+s.coverModel+' 根据原研究范围和品牌摘要设计三张封面，'+(rounds?'看校样改稿并逐案对比两版，':'')+'再由审核独立评图。共调用 '+(2+rounds)+' 次，保留原件，另存新版本。继续吗？'))return send(a,{id:k,model:s.coverModel,confirmed:true,calls:2+rounds},'books');
      return;
    }
    if(a==='deliveryReflow'){
      if(confirm('按原研究范围复核正文，应用'+(s.reportStyle==='brand'?'品牌底色版':s.v6?'单栏研究版':'白底研究版')+'和当前配色，另存修订版？保留原件，不调用外部服务。'))return send(a,{id:k,confirmed:true,calls:0},'books');
      return;
    }
    if(a==='requestGap')return send(a,{source:val('result'),section:val('section'),reason:val('gapReason'),text:val('gapText'),keyword:val('gapKeyword')});
    if(a==='refreshGap')return send(a,{id:k,keyword:val('look-'+k)});
    if(a==='resolveGap'||a==='limitGap'){
      const proof=val('proof-'+k),hit=s.requests.find(x=>x.id===k).hits?.find(y=>y.id===proof);
      return send('resolveGap',{id:k,reason:val('res-'+k),proof,seal:hit?.seal,decision:a==='limitGap'?'limit':'verified'});
    }
    if(a==='clearScope'){useScope('');return refresh(false);}
    if(a==='chatScope'){chatScopes.set(chatKey,selection);return alert('已为当前会话选用此范围。');}
    if(a==='selectEvidence'){
      if(k)return send(a,{use:k});
      const batches=Object.fromEntries([...dialog.querySelectorAll('[data-batch-role]')].filter(x=>x.value).map(x=>[x.dataset.batchRole,x.value]));
      return send(a,{batches,business:val('business'),name:val('rangeName'),since:val('since'),until:val('until'),platforms:[...dialog.querySelectorAll('[data-range-model]:checked')].map(x=>x.dataset.rangeModel)});
    }
    if(a==='recommendColors'||a==='chooseColors'||a==='reportStyle'){
      remember();
      if(a==='reportStyle')return k===(s.reportStyle||'whitepaper')?true:send(a,{style:k});
      if(a==='recommendColors')return send(a,{calls:1});
      const values=[...dialog.querySelectorAll('input[data-tint]')].map(el=>el.value);
      return send(a,k==='custom'?{choice:k,colors:values.slice(0,4),papers:values.length>4?values.slice(4):(s.reportColors.pinned||s.reportColors.options[0]).papers}:{choice:k});
    }
    if(a==='profile'||a==='profileColors')return send('profile',{...(a==='profileColors'?{recommendColors:true,calls:1}:{}),profileRev:s.profileRev,store:val('store'),products:val('products'),competitors:val('competitors'),matter:val('matter'),counter:val('counter'),brand:val('brand'),goal:val('goal'),brief:val('brief'),region:val('region'),exclude:val('exclude'),aliases:val('aliases'),files:[...selected]});
    if(a==='manual')return send(a,{texts:val('texts').split(/\r?\n/).map(x=>x.trim()).filter(Boolean),origin:val('origin'),use:val('use'),purpose:val('purpose'),name:val('batchName'),models:[...dialog.querySelectorAll('[data-v6-model]:checked')].map(x=>x.dataset.v6Model),arkSearch:val('manualA'),qwenSearch:val('manualQ')},'sample');
    if(a==='matrix'){
      const matrix={};
      for(const x of dialog.querySelectorAll('[data-mid]:checked'))if(x.dataset.mid===k)(matrix[x.dataset.qid]??=[]).push(x.value);
      return send('matrix',{manifest:k,matrix,name:manifest()?.id===k&&!manifest()?.started?'自选平台':'定向补采'},'sample');
    }
    if(a==='v6Start')return send('start',{manifest:s.estimate.manifest,seal:s.estimate.seal,calls:s.estimate.calls,confirmed:true},'answer');
    if(a==='countEvidence')return send(a,{ids:Suite.filter(answers()).map(x=>x.id)});
    if(a.startsWith('dc'))return delivery.act(a,k);
    if(['strategyBook','pressPublish','pressRetry'].includes(a))return pressAction(a,k);
    if(a==='demandBack')return demandStage(s.fromDemand.stage,'behavior');
    if(a==='brReview')return researchDesk.finding(k);
    if(a.startsWith('geo'))return researchUI.act(a,k);
    if(a==='standardNew')return send('create',{brand:s.brand,goal:s.goal,region:s.region,exclude:s.exclude,taskName:'标准研究 · '+s.brand},'standard');
    if(a==='standardQuestions')return send(a,{calls:1},'standard');
    if(a==='standardLaunch')return send(a,{manifest:manifest().id,confirmed:true,...researchUI.launch()},'standard');
    if(a==='standardPlan'){
      const queries=val(s.proposedQuestions?.length?'proposedRows':'standardRows').split(/\r?\n/).map(x=>x.trim()).filter(Boolean).map(line=>{
        const cols=line.split(/[|\t]/).map(x=>x.trim());
        if(cols.length!==3)throw Error('每题需要三列，请检查分隔符。');
        const [topic,intent,text]=cols;
        return {topic,intent,text:text.replace(/^[*＊]\s*/,''),repeat:/^[*＊]/.test(text)};
      });
      return send(a,{queries,qwenSearch:val('stdThinking'),arkSearch:val('stdArk')},'standard');
    }
    if(a==='stdRetry'){
      const ids=retryArk().map(j=>j.id);
      return send('retry',{ids,calls:ids.length,arkFallback:true},'sample');
    }
    if(a==='stdStart')return send('start',{manifest:manifest().id,calls:120},'sample');
    if(a==='standardRepeat')return send(a,{calls:24},'sample');
    if(a==='standardReports')return send(a,{calls:s.pendingStandard??19},'standard');
    if(a==='round5'){
      const previous=answers().filter(x=>x.parent===k&&x.kind==='repeat').length;
      if(confirm('按原渠道复测第 '+(previous+1)+' 轮，发出 1 次模型请求？'))return send('repeat',{id:k,previous,calls:1});
      return;
    }
    if(a==='dual51'){delivery.choose('edition');switchTab('editions');return editions.action('edMode','first');}
    if(a==='ed5'){delivery.choose('edition');switchTab('editions');return editions.action('edOpen',k);}
    if(a==='vpTopic'){studio.topic(JSON.parse(k));switchTab('content');return;}
    if(a.startsWith('mt'))return methods.action(a,k);
    if(a.startsWith('lx'))return addon.action(a,k);
    if(a.startsWith('ed')&&a!=='edit')return editions.action(a,k);
    if(a==='close')return leave();
    if(a==='filter'){
      intent=intent===k?'':k;render();
      if(innerWidth<=800)dialog.querySelector('.question-list')?.parentElement.scrollIntoView({block:'start'});
      return;
    }
    if(a==='refresh')return refresh();
    if(a==='simChat')return Geo5.go('chat');
    if(a==='tab')return switchTab(k);
    if(a==='back'){detail=null;current='';render(true);return;}
    if(a==='open'){
      if(k.startsWith('creation:')){
        if(!s||!studio.open(k.slice(9)))return;
        k='content';
      }
      if(!s&&!['content','docs'].includes(k))k='create';
      if(['notes','cases'].includes(k)){
        reveal();switchTab('methods');await methods.action('mtPanel',k);await refresh();return;
      }
      if(k.startsWith('ref:')){
        const [,owner,type,id,code]=k.split(':');
        if(owner!==stage)return;
        reveal();
        if(type==='answer'){
          switchTab('answer');await act('detail',id);
        }else{
          switchTab('special');await addon.action('lxSelect',id);await addon.action('lxRef',code);
        }
        return;
      }
      if(k==='pair'){
        reveal();switchTab('special');await addon.action('lxSelect',s.labs.at(-1).plan.id);
        await addon.action('lxPanel','pair');await refresh();return;
      }
      if(k==='methods')methods.fromChat();
      if(k==='brief'){
        delivery.choose('edition');editions.fromChat();k='editions';
        for(const key of Object.keys(draft))if(key.startsWith('editions'))delete draft[key];
      }
      reveal();switchTab(k||next());await refresh();return;
    }
    if(a==='stdEvidence'){switchTab('answer');return act('detail',k);}
    if(a==='detail'){
      if(tab==='content')switchTab('answer');
      remember();
      const id=project,st=stage;
      const result=await request(path('observations/'+encodeURIComponent(k)));
      if(id===project&&st===stage&&dialog.open&&tab==='answer'){
        delete draft['answerst-quote'];delete draft['answerst-label'];
        detail=result.item;current=k;render(true);
      }
      return;
    }
    if(a==='create'&&$('btn-send').disabled)throw Error('请等待当前对话完成');
    if(a==='create')return send(a,{brand:val('brand'),goal:val('goal')||'识别用户提问与品牌发现机会',files:[...selected],region:val('region'),taskName:val('taskName'),exclude:val('exclude')},'scope');
    if(a==='documents'){
      await send(a,{files:[...selected]});
      if(!lastError&&$('st-alert')){const b=dialog.querySelector('[data-act=documents]');if(b)b.textContent='已保存 · '+picked().length+' 份资料';}
      return;
    }
    if(['discover','edit'].includes(a)&&!frozen()&&JSON.stringify(picked())!==JSON.stringify([...selected]))throw Error('请先保存资料选择，再继续研究。');
    if(a==='discover')return send(a,{web:$('st-web')?.checked||false,calls:$('st-web')?.checked||false?4:1});
    if(a==='edit')return send(a,{brief:val('brief')},'pool');
    if(a==='researchQuestions')return send('questions',{count:num('count'),questionMode:'research-v1',calls:7});
    if(a==='questions')return send(a,{count:num('count'),calls:4});
    if(a==='signal'){
      const [i,n]=k.split('-'),r=s.signals[i];
      const intent=prompt('为“'+r.items[n]+'”填写主意图，核对相关性后加入候选');
      if(intent)return send('candidate',{text:r.items[n],channel:r.channel,intent});
      return;
    }
    if(a==='extra')return send('candidate',{text:val('extra'),intent:val('intent')});
    if(a==='preview')return send(a,{models:s.models?.filter((_,i)=>$('st-platform'+i)?.checked!==false),...(s.questionSkill?{fill:!!$('st-fill')?.checked,spread:$('st-spread').checked,restore:s.questionSkill.excluded.filter(id=>$('st-sel-'+id).checked)}:{}),qwenSearch:val('qwenSearch'),arkSearch:val('arkSearch'),base:num('base'),diagnostic:num('diag'),seed:num('seed'),criteria:val('criteria'),excluded:s.pool.filter(x=>!$('st-sel-'+x.id).checked).map(x=>x.id)});
    if(a==='start'&&manifest()?.simulation)return send(a,{manifest:manifest().id,calls:num('calls')},'sample');
    if(a==='start'){
      const m=manifest();
      if(num('base')!==m.rows.filter(x=>x.base).length||num('diag')!==m.rows.filter(x=>x.diagnostic).length||
        num('seed')!==m.seed||val('criteria')!==(m.criteria||'').trim()||
        s.pool.some(x=>$('st-sel-'+x.id).checked===(m.excluded||[]).includes(x.id)))throw Error('题单参数已调整，请先重新预演。');
    }
    if(a==='start'&&s.questionSkill&&($('st-fill').checked!==!!manifest().fill||$('st-spread').checked!==!!manifest().spread))throw Error('诊断题策略已调整，请重新预演。');
    if(a==='start'&&s.models?.some((m,i)=>$('st-platform'+i).checked!==manifest().models.includes(m)))throw Error('选择的平台已变化，请重新预演。');
    if(a==='start'&&val('qwenSearch')!==(manifest().qwenSearch||'light'))throw Error('千问思考强度已调整，请重新预演题单。');
    if(a==='start'&&val('arkSearch')!==(manifest().arkSearch||'web_search'))throw Error('豆包联网方式已调整，请重新预演题单。');
    if(a==='start')return send(a,{manifest:manifest().id,calls:num('calls')},'sample');
    if(a==='prioritize')return send(a,{qid:k});
    if(a==='retry')return send(a,{ids:pageFailures().map(j=>j.id),calls:pageFailures().length});
    if(a==='review')return send(a,{calls:Math.ceil(answers().filter(r=>!r.reviewed&&!r.suggested&&(!s.v6||s.evidenceScope?.groups.primary.includes(r.id))).length/3)});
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
  $('st-switch').addEventListener('change',e=>{
    if(e.target.id==='st-switch'){
      if($('btn-send').disabled||pending||!studio.canLeave()){e.target.value=stage;return;}
      const wanted=e.target.value;
      pending=true;
      request(path('workspace').split('?')[0]+'?stage='+encodeURIComponent(wanted)).then(result=>{
        if(!data.stages?.some(x=>x.id===wanted))return;
        ++sequence;clearTimeout(timer);addon.reset();editions.reset();methods.reset();draft={};intent=selectionOwner='';
        studio.reset();stage=wanted;if(['pool','sample','answer','recall','behavior'].includes(e.detail?.target))tab=e.detail.target;else if(!tab||tab==='create')tab='scope';detail=null;lastError='';s=result.stage;data=result;lastStage=stage;
        GeoHome.draw(s,project,data);document.dispatchEvent(new CustomEvent('geo-context'));
        if(dialog.open)render(true);
        if(live()||s?.plans?.some(window.ResearchCard.advancing))timer=setTimeout(refresh,3000);
      }).catch(err=>{if($('st-alert'))$('st-alert').textContent=err.message;else alert(err.message);e.target.value=stage;}).finally(()=>{pending=false;});
    }
  });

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
  let creative='library';
  Suite.init({
    research:key=>researchDesk.openPanel(key),
    get:(k,sid)=>request(sid?path(k).split('?')[0]+'?stage='+encodeURIComponent(sid):path(k)),
    post:b=>request(path('content'),b),
    url:path,
    preview:(type,id)=>request(path('suite/'+type)+'&preview=1&id='+encodeURIComponent(id)),
    async save(b,target){
      if(pending)throw Error('请等待上次操作完成');
      if(['batch','fork'].includes(b.op)&&(!studio.canLeave()||$('btn-send').disabled))throw Error('请先保存编辑或等待对话完成');
      await send(b.kind?'record5':'suite',b,target);
      if(lastError)throw Error(lastError);
    },
    redraw(){remember();render();},
    async create(k){
      if(!s)await send('create',{brand:project.slice(0,50),taskName:'创作空间',goal:'项目创作空间',files:[]},'content');
      if(!s)throw Error(lastError||'请稍后重试');
      if(studio.navigate(k)){creative=k;return act('open','content');}
    }
  });
  window.Geo5?.init({find:q=>request(path('project-find')+'&q='+encodeURIComponent(q)),tasks,status,btn,links,files:()=>data.files||[],get:k=>request(path(k)),
    async record(args){if(pending)return '有请求正在处理';await send('record5',args);return lastError;},
    studio(k){if(!s)return Suite.empty(k);if(studio.navigate(k)){creative=k;return act('open','content');}}
  });
  window.Study={chatKey:id=>{chatKey=id||'';},selection:()=>chatScopes.get(chatKey)||'',canLeave:studio.canLeave,mission,refresh,takeCreative:studio.take,progress:()=>s&&({brief:!!s.brief,pool:s.pool.length,answers:answers().length,running:live(),delivered:!!(s.reports.length||s.editions.some(e=>e.report))}),open:k=>act('open',k),leave,files(rows){files=rows;choose();},references,stageId:()=>stage,async prefill(name,goal){
    await act('open','create');$('st-brand').value=name;$('st-goal').value=goal;
  },project:()=>project,home:()=>GeoHome.home(s,project),openProject(id){
    studio.reset();addon.reset();editions.reset();delivery.reset();methods.reset();++sequence;clearTimeout(timer);leave();parkFiles();dialog.innerHTML='';files=[];selected.clear();selectionOwner=intent=tab=lastStage=stage='';project=id;selection='';collectionDesk?.reset();choices.clear();chatScopes.clear();detail=null;data={stages:[]};$('st-switch').hidden=true;draft={};s=null;
    document.body.classList.remove('st-managed');lastError='';side.innerHTML='';return refresh(false);
  }};
})();
