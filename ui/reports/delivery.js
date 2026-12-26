/* One brief per commission. Only an explicit action may enqueue work. */
window.GeoDelivery=function({stage,esc,btn,card,note,opt,area,tag,links,send,go,redraw,press,editions,addon,first}){
  const kinds={strategy:'总体策略',edition:'综合报告',volumes:'研究分册',lab:'专项报告',first:'提问洞察首报'};
  const volumes={insight:'用户搜索洞察',strategy:'GEO 总体策略'};
  const products={find:'可发现性与复测',mind:'认知偏差',market:'推荐与竞品',source:'来源核验',pair:'配对实验'};
  const el=k=>document.getElementById('st-'+k);
  const val=k=>el(k)?.value.trim()||'';
  const menu=(k,label,html)=>'<label>'+esc(label)+'<select id="st-'+k+'">'+html+'</select></label>';
  const check=(k,label,on)=>'<label><input type="checkbox" id="st-'+esc(k)+'" '+(on?'checked':'')+'> '+esc(label)+'</label>';
  const grid=h=>'<div class="dc-grid">'+h+'</div>';
  const row=h=>'<div class="st-row">'+h+'</div>';
  const analysisCost=(n,level)=>stage().v6?2*n+Number(n>1):level===2?2*n:n?2:0;
  const runs=()=>stage().inquiry.runs.filter(r=>!r.stale);
  const labs=()=>stage().labs.filter(l=>l.started);
  const tier=p=>p<=10?0:p<24?1:2;
  let owner='',cfg={},run='',lab='',feedback='',keys=null,expanded=false,overrides={};
  let book='insight',profiles={};
  const names={insight:'提问洞察报告',strategy:'GEO 总体策略报告'};
  function useBook(k){
    const s=stage();
    if(cfg.kind==='volumes')profiles[book]={...cfg,run};
    book=k;
    const current=profiles[k]||s.bookSettings?.[k]||{};
    const {run:ref,...fields}=current;
    cfg={kind:'volumes',chartShare:25,pages:22,focus:'',writer:s.writer||s.models[0],judge:s.judge||s.models[1]||s.models[0],
      retrieval:s.inquiry.index?.default||'off',...fields};
    const flash=s.publicationFlow?.creative;
    if(!profiles[k]&&flash&&current.policy!==s.publicationFlow.version){
      Object.assign(cfg,{writer:flash,judge:flash,retrieval:'off'});
    }
    run=ref||'';keys=null;expanded=false;feedback='';
  }
  function desk(){
    const nav=(k,num,desc)=>'<button type="button" data-act="dcBook" data-key="'+k+
      '" aria-pressed="'+(cfg.kind==='volumes'&&book===k)+'"><small>'+num+'</small><strong>'+names[k]+'</strong><span>'+desc+'</span></button>';
    return '<div class="dc-shelf">'+nav('insight','01　/　INSIGHT','从用户原问看选择条件和平台分歧')+
      nav('strategy','02　/　STRATEGY','从原答证据排出业务优先级和验证计划')+
      '<button type="button" class="dc-extra" data-act="dcKind" data-key="lab" aria-pressed="'+(cfg.kind==='lab')+'"><strong>＋ 添加专项报告</strong><span>按研究专题选择范围与成果</span></button></div>';
  }
  function sync(){
    const s=stage();
    if(owner===s.id)return;
    overrides={};owner=s.id;run=s.deliveryOptions?.run||'';lab=s.deliveryOptions?.lab||'';feedback='';keys=null;expanded=false;
    cfg={kind:'strategy',pages:18,focus:'',writer:s.writer||s.models[0],judge:s.judge||s.models[1]||s.models[0],
      retrieval:s.inquiry.index?.default||'off',...s.delivery};
    if(s.v6){cfg.kind='';profiles={};useBook(s.deliveryOptions?.books?.length===1?s.deliveryOptions.books[0]:'insight');}
  }
  function choose(kind,id){
    sync();
    if(stage().v6&&kind!=='lab'){useBook(book);run=id||run;return;}
    if(stage().v6&&cfg.kind==='volumes')profiles[book]={...cfg,run};
    cfg.kind=kind;feedback='';
    if(kind==='volumes')run=id||run;
    if(kind==='lab')lab=id||lab;
    if(kind==='edition')editions.reset();
  }
  const modelList=m=>stage().models.map(x=>opt(x,x.split('/').at(-1),x===m)).join('');
  function source(){
    const required=cfg.kind==='volumes';
    const list=runs();
    if(required&&!list.some(r=>r.id===run))run=list[0]?.id||'';
    if(!required&&!list.some(r=>r.id===run))run='';
    return menu('dcRun',required?'研究版本':'同时参考研究组合',
      (required?'':opt('','不附加组合研究',!run))+list.map(r=>opt(r.id,r.at.slice(0,16).replace('T',' ')+' · '+r.keys.length+' 项 · '+(r.focus||r.id.slice(-6)),run===r.id)).join(''));
  }
  function research(){
    const s=stage(),tasks=s.researchTasks;
    if(!tasks)return '';
    const level=tier(cfg.pages),p=tasks.combine.levels[level],l=tasks.revisit.levels[level],q=tasks.probe.levels[level];
    const use=keys||p.keys;
    const n=analysisCost(use.length,level);
    const previous=s.inquiry.runs[0],stale=previous?.stale;
    const restore=previous?btn('dcRefresh','沿用上次方向与问题'):'';
    const presets=Object.entries(tasks).filter(([,v])=>v.levels[level].preset)
      .map(([key,v])=>btn('dcPreset',v.title,false,key)).join('');
    const list=Object.entries(s.inquiry.modules).map(([k,[name]])=>check('dcK-'+k,name,use.includes(k))).join('');
    const probe=q.run?menu('dcGap','补问建议',q.items.map((x,i)=>opt(i,x.reason)).join('')+opt(-1,'自行填写问题'))+
      area('dcText','实际发给平台的问题',q.items[0]?.text||'',2)+row(menu('dcModel','补问平台',modelList(s.models[0]))+btn('dcProbe','确认补问 · 1 次'))+
      note('回答单列为定向观察，复算后可供研究参考，首答统计不变。'):note('先复算已有记录，可按证据缺口拟出补问。');
    return '<details id="dc-work" '+(expanded?'open':'')+'><summary>回到 GEO 研究　'+(stale?'依据已变，建议复算':previous?previous.gaps.length+' 项待核问题':'尚无组合研究')+'</summary>'+
      '<div class="dc-work"><div><b>更新研究或新建组合</b>'+note('按目标页数和证据缺口预选方向。选择一项可单独研究，多项可组合。保留原版本。')+
      row(presets)+grid(list)+row(btn('dcLocal','复算并保存新版 · 0 次')+btn('dcAnalyse',(s.v6?'深研与综合研判':level===2?'分方向深研':'联合研判')+' · '+n+' 次'))+
      row(restore+btn('dcDefaults','按页数重新选择')+btn('tab','查看研究记录',false,'inquiry'))+'</div>'+
      '<div><b>新建复测与核验专项</b>'+note(l.ready?'优先选取有分歧的 '+l.count+' 道题，最多核验 '+l.pages+' 个原页。预演只建立计划，在专项页另行授权。':'专项预演需要三家完整同题首答。')+
      row((l.ready?btn('dcRevisit','预演并转到专项 · 0 次'):'')+btn('tab','自定义专项',false,'special'))+
      '<b>查找新问题</b>'+probe+'</div></div></details>';
  }
  function roles(cfg,record){
    const f=stage().publicationFlow||{};
    const roles=record?.models||{editor:f.creative||cfg.writer,content:cfg.writer,design:f.creative||cfg.writer,review:cfg.judge,vision:f.vision,effort:f.effort};
    const short=x=>roles.effort==='max'&&x==='deepseek/deepseek-flash'?'DeepSeek V4.1 Flash · Max':String(x||'').split('/').at(-1);
    return '<div class="dc-grid">'+[
      ['总编','定主线、目录和取证范围',short(roles.editor)],
      ['内容','写正文，标注原答依据',short(roles.content)],
      ['设计',(record?record.iteration:f.iterationCalls)?'设计三案和正文图表，看校样改稿、对照选稿':'三套封面，选择正文图表',short(roles.design)],
      ['审核','逐章核对原答'+(roles.vision?'，审读校样':'，未配置视觉评审'),short(roles.review)+(roles.vision&&roles.vision!==roles.review?' · '+short(roles.vision):'')]
    ].map(([name,work,model])=>'<div><b>'+name+'</b>'+note(work)+note(model)+'</div>').join('')+
    '</div>'+note('排版引擎按原答计算图表、检查版面并生成 PDF 和 HTML，不调用模型。');
  }
  function header(){
    const s=stage(),idx=s.inquiry.index||{},level=tier(cfg.pages);
    const canRank=idx.enabled&&!idx.warning;
    const simple=['first','lab'].includes(cfg.kind),volume=cfg.kind==='volumes';
    const control=s.v6?desk():Object.entries(kinds).map(([k,v])=>btn('dcKind',v,k===cfg.kind,k)).join('');
    const search=canRank&&(volume||cfg.kind==='strategy')?menu('dcRetrieval','编制时检索已有记录',
      opt('off','本地检索',cfg.retrieval==='off')+(volume?opt('dense','向量召回',cfg.retrieval==='dense')+opt('hybrid','混合召回',cfg.retrieval==='hybrid'):'')+
      opt('rerank','混合召回与重排',cfg.retrieval==='rerank')):'';
    const plan=s.researchTasks?.combine.levels[level];
    const count=s.evidenceScope?.counts.primary.first??Object.values(s.answers).filter(x=>x.kind==='collect').length;
    const thin=count<cfg.pages/2?note('当前仅有 '+count+' 份首答。建议先补充样本，实际页数可能少于目标。'):'';
    return '<section id="dc-brief">'+(s.v6?control:row(control))+
      (simple?note('仅归档所选专项的已完成成果，沿用原始范围和固定版式，无需模型。'):
        '<div class="dc-budget"><label>目标页数<input id="st-dcPages" type="number" required min="6" max="60" step="1" value="'+esc(cfg.pages)+'"></label>'+
        '<div>'+row([8,18,32].map((p,i)=>btn('dcSize',['精简','标准','深研'][i]+' · '+p+' 页',cfg.pages===p,String(p))).join(''))+
        note((plan?plan.keys.length+' 个建议方向 · ':'')+['聚焦关键判断，精简图表与附录','对照多个方向，按主题核对依据','分方向研判，扩大原答复查范围'][level]+'。每册 6–60 页，实际篇幅随证据变化。')+'</div></div>'+
        (volume?'<div class="dc-share"><label for="st-dcChartShare">'+(s.publicationFlow?.readingMode?'重点配图页目标':'独立图解页目标')+' <output id="dc-share-value" for="st-dcChartShare">'+(cfg.chartShare??25)+'%</output></label>'+
          '<input id="st-dcChartShare" aria-describedby="dc-share-tip" type="range" min="0" max="50" step="1" value="'+(cfg.chartShare??25)+'">'+
          '<small id="dc-share-tip">'+(s.publicationFlow?.readingMode?'以正文章节页为分母。重点图和解释同页，原答对照、必要的明细和附录另计。':'按章节正文与独立图解合计页数估算。随证据和篇幅调整，保留必要的数据页及文中配图。')+'</small></div>':'')+
        thin+area('eFocus','要回答的业务问题'+(cfg.kind==='edition'?'（最多 240 字）':'（选填）'),cfg.focus,2)+
        (volume?roles(cfg):'')+grid(menu('dcWriter',volume?'内容主笔':'主笔',modelList(cfg.writer))+menu('dcJudge',volume?'内容审核':'复核',modelList(cfg.judge))+search)+
        row(btn('dcSave','保存编制参数')+btn('tab','报告库',false,'books')+'<span role="status">'+esc(feedback)+'</span>')+
        research())+'</section>';
  }
  function selectedBooks(){
    if(stage().v6)return [book];
    return Object.keys(volumes).filter(k=>el('dcB-'+k)?.checked);
  }
  function cost(){
    const r=runs().find(x=>x.id===run);
    if(!r){
      const m=val('dcRetrieval')||'off';
      const n=stage().v6?Object.keys(stage().inquiry.modules).length:1;
      return 4+analysisCost(n,2)+(stage().publicationFlow?.iterationCalls||0)+Number(!!stage().publicationFlow?.vision)+(m==='off'?0:(stage().inquiry.index?.batches||0)+(n+1)*(m==='rerank'?2:1));
    }
    const books=selectedBooks(),m=val('dcRetrieval')||'off',extra=m==='rerank'?2:m==='off'?0:1;
    const build=extra&&books.some(k=>r.extra[k][m]===extra)?stage().inquiry.index.batches:0;
    return build+books.reduce((n,k)=>n+r.costs[k]+(r.extra[k][m]||0),0);
  }
  function volumePanel(){
    const select=source(),r=runs().find(x=>x.id===run);
    if(stage().v6){
      const history=(stage().readings||[]).filter(x=>x.standard===names[book]||(book==='insight'&&x.standard==='用户搜索洞察报告'));
      function auditLabel(item){
        const rec=(stage().qualityHistory||[]).find(q=>q.report===item.id);
        if(!rec)return '';
        const a=rec.review, e=a.evidence, n=e.open;
        const v=a.aesthetics, review=v?.independent;
        const inspection=v?note('行业选择情境 '+(a.industry||[]).length+' 项　·　直接引文 '+a.sourceDepth.direct+' 组　·　独立审美 '+esc(review?.state==='reviewed'?v.status:review?.state==='reflow'?'重排沿用审校稿，未另调视觉评审':'缺评，待验收')+(review?.samplePages?'　·　抽查页 '+review.samplePages.join('、'):'')+(v.needsReview?.length?'　·　复看第 '+v.needsReview.join('、')+' 页':'')+(review?.assessment?'　'+review.assessment:'')):'';
        const flow=a.pipeline;
        const commission=flow?.commission;
        const subject=commission?note('项目角色 · '+commission.provider+'　／　服务对象 · '+commission.buyer)+
          note('交付内容 · '+commission.offering)+note('核心关系 · '+commission.invariant)+
          (commission.context==='无'?'':note('应用情境或辅助线索 · '+commission.context))+
          (v?.cover?.subjectFit?note('主图复核 · '+({core:'符合项目业务',incidental:'主图偏离项目业务',unclear:'业务关系待核'}[v.cover.subjectFit]||'待核')+'　'+(v.cover.reason||'')):''):'';
        const idea=flow?.concept || '';
        const concept=idea.match(/^.{8,180}?[。！？]/u)?.[0] || (idea.length>100?idea.slice(0,100)+'…':idea);
        const order=flow?.comparisonOrder?.map((v,i)=>'XY'[i]+' 为'+(v==='new'?'改稿':'原稿')).join('，');
        const iteration=(order?note('设计回看 · '+order):'')+(flow?.iteration||[]).map(v=>note('校样 '+v.id+' · '+(v.take==='new'?'采用改稿':v.action==='keep'?'原样保留':'比较后保留原稿')+'　'+v.observation+'　'+v.reason)).join('');
        const detail=flow?'<details><summary>本版分工 · '+esc(flow.state)+'</summary>'+roles(null,flow)+note('总编主线 · '+flow.thesis)+subject+(flow.drawing?note('绘图方法 · '+flow.drawing):'')+(concept?note('设计构想 · '+concept):'')+iteration+'</details>':'';
        return detail+inspection+note('研究 '+esc(rec.run.slice(-8))+'　·　'+a.visual.rendered+' 页渲染复核　·　'+a.checks+' 组引文核对　·　开放选择写出全名 '+n.named+' / '+n.first+'　·　'+e.gaps.length+' 项证据待回访');
      }
      const restore=r?.briefs?.[book]?btn('dcResume','恢复未完成的编制参数',false,book):'';
      const recent=stage().cells.filter(x=>x.book===book&&x.run===run&&!x.replaced);
      const pending=recent.filter(x=>x.grant===recent.at(-1)?.grant&&x.state==='failed');
      return card(names[book],(r?select+note(r.keys.map(k=>stage().inquiry.modules[k][0]).join('、')+' · '+r.first+' 份首答 · '+r.repeat+' 份复测'):
        note('六个方向并行取证，按依赖补读和研判，最后综合。研究使用 DeepSeek Flash Max，共 13 次，另计编制和可选检索。'))+
        row(btn('dcVolumes','生成'+names[book],true)+restore)+
        note('总编先定方案，内容与设计分别执行，审核后由排版引擎交付。缺证事项进入回访。')+
        (pending.length&&r?.briefs?.[book]?note('当前底稿未完成　'+pending.at(-1).error):'')+
        history.slice(0,4).map(x=>row(esc(x.at.slice(0,10))+'　'+esc(x.note||x.name)+links(x)+(stage().publicationFlow?.readingMode&&x.book?btn('dcReflow','按当前目标重排 · 0 次',false,x.id):''))+auditLabel(x)).join(''));
    }
    if(!r)return card('研究分册',note('当前没有有效版本。展开上方「回到 GEO 研究」，复算后即可选用。')+btn('tab','查看研究组合',false,'inquiry'));
    const failures=stage().cells.filter(j=>j.run===run&&j.book&&['failed','blocked'].includes(j.state)&&!j.replaced);
    return card('为选定研究编制分册',select+note(r.keys.map(k=>stage().inquiry.modules[k][0]).join('、')+' · '+r.first+' 份首答 · '+r.repeat+' 份复测')+
      grid(Object.entries(volumes).map(([k,t])=>check('dcB-'+k,t+' · 基础 '+r.costs[k]+' 次',(overrides.books||stage().deliveryOptions?.books||Object.keys(volumes)).includes(k))).join(''))+
      note('两册共用索引，分别取证、撰写和设计。复核模型按原问逐章审校，完成后自动生成 PDF。')+
      Object.entries(r.briefs||{}).filter(([,b])=>b).map(([k,b])=>btn('dcResume','恢复「'+volumes[k]+'」底稿参数',false,k)).join('')+
      row(btn('dcVolumes','生成分册',true))+
      (stage().readings||[]).filter(x=>x.research===r.id).map(x=>row(esc(x.name)+links(x))).join('')+
      (failures.length?note('历史未完成任务 · '+failures.slice(-2).map(x=>x.error||x.kind).join('、')):''));
  }
  function labPanel(){
    const items=labs();
    if(!items.length)return card('专项结果',note('尚无已启动的专项。')+btn('tab','新建专项研究',true,'special'));
    const l=items.find(x=>x.plan.id===lab)||items.at(-1);lab=l.plan.id;
    return card('专项结果',menu('dcLab','专项版本',items.map((x,i)=>opt(x.plan.id,'专项 '+(i+1)+' · '+x.plan.category,x===l)).join(''))+
      grid(Object.entries(products).filter(([k])=>k!=='pair'||l.plan.template).map(([k,t])=>check('dcP-'+k,t,true)).join(''))+
      btn('dcLab','生成专项报告 · 0 次',true)+l.reports.slice().reverse().map(r=>row(note(r.at.slice(0,10)+(r.stale?' · 依据已变':''))+links(r))).join(''));
  }
  function body(){
    sync();
    const s=stage();
    if(s.mode!=='live'||!Object.values(s.answers).some(x=>x.kind==='collect'))
      return (s.v6?'<section id="dc-brief">'+desk()+'</section>':'')+card('报告编制',note('请先在本项目取得首答。')+btn('tab','进入事实采集',false,'sample')+btn('tab','查看历史报告',false,'books'));
    const latest=s.researchHistory?.at(-1);
    if(overrides.pending&&latest?.grant===overrides.pending&&latest.run&&runs().some(x=>x.id===latest.run)){
      run=latest.run;overrides.pending='';feedback='研判已完成，已选用最新研究版本';
    }
    if(s.v6&&cfg.kind==='first')return '<section id="dc-brief">'+desk()+'</section>'+first();
    if(cfg.kind==='first')return '<section id="dc-brief">'+row(Object.entries(kinds).map(([k,v])=>btn('dcKind',v,k===cfg.kind,k)).join(''))+'</section>'+first();
    const top=header();
    return top+(cfg.kind==='strategy'?press(source()):cfg.kind==='edition'?editions.body():cfg.kind==='volumes'?volumePanel():labPanel());
  }
  function read(){
    if(!el('dcPages'))return;
    const pages=Number(val('dcPages'));
    if(!Number.isInteger(pages)||pages<6||pages>60)throw Error('请填写 6 至 60 的整数页数');
    if(el('dcChartShare'))cfg.chartShare=Number(val('dcChartShare'));
    Object.assign(cfg,{pages,focus:val('eFocus'),writer:val('dcWriter'),judge:val('dcJudge')});
    if(el('dcRetrieval'))cfg.retrieval=val('dcRetrieval');
    if(el('dcRun'))run=val('dcRun');
    expanded=!!document.getElementById('dc-work')?.open;
  }
  function brief(){
    read();
    const options={run,lab};
    if(el('pressVersion'))Object.assign(options,{version:val('pressVersion'),frame:val('pressFrame'),
      draftOnly:el('pressProof').checked,hold:el('pressHold').checked});
    if(el('dcB-insight')||stage().v6&&cfg.kind==='volumes')options.books=selectedBooks();
    return {...cfg,options,retrieval:val('dcRetrieval')||'off'};
  }
  function build(args){
    return send('deliveryBuild',{...args,...brief(),confirmed:true},'editions');
  }
  function mount(){
    const root=document.getElementById('dc-brief');
    if(!root)return;
    const saved={...stage().deliveryOptions,...overrides};
    for(const [name,id] of [['version','pressVersion'],['frame','pressFrame'],['draftOnly','pressProof'],['hold','pressHold']]){
      const e=el(id);
      if(e)e.onchange=()=>{overrides[name]=e.type==='checkbox'?e.checked:e.value;};
      if(e&&saved[name]!==undefined&&!e.dataset.restored){
        if(e.type==='checkbox')e.checked=saved[name];
        else if([...e.options].some(o=>o.value===saved[name]))e.value=saved[name];
        e.dataset.restored='1';
      }
    }
    const updateCost=()=>{
      const b=document.querySelector('[data-act="dcVolumes"]');
      if(b)b.textContent=(stage().v6?'生成'+names[book]:'生成分册')+' · '+cost()+' 次';
    };
    updateCost();
    const action=document.querySelector('[data-act="edMake"]');
    if(action){
      const deep=tier(cfg.pages)>0;
      action.classList.toggle('primary',!deep);
      document.querySelector('[data-act="edDeep"]').classList.toggle('primary',deep);
      const recommended=deep?document.querySelector('[data-act="edDeep"]'):action;
      recommended.textContent+=' · 推荐';
    }
    const box=document.getElementById('dc-work');
    if(box)box.ontoggle=()=>{if(box.isConnected)expanded=box.open;};
    const clearMessage=()=>{feedback='';const msg=root.querySelector('[role=status]');if(msg)msg.textContent='';};
    if(el('dcChartShare'))el('dcChartShare').oninput=()=>{
      cfg.chartShare=Number(val('dcChartShare'));
      document.getElementById('dc-share-value').textContent=cfg.chartShare+'%';
      clearMessage();
    };
    if(el('eFocus'))el('eFocus').oninput=()=>{cfg.focus=val('eFocus');clearMessage();};
    for(const e of document.querySelectorAll('#st-scroll [id^="st-dc"]')){
      e.onchange=()=>{
        if(e===el('dcPages')&&!e.checkValidity()){e.reportValidity();return;}
        if(!el('dcPages')||el('dcPages').checkValidity())read();
        clearMessage();
        if(e.id.startsWith('st-dcB-'))overrides.books=selectedBooks();
        if(e.id.startsWith('st-dcK-')){
          keys=Object.keys(stage().inquiry.modules).filter(k=>el('dcK-'+k)?.checked);
          const n=analysisCost(keys.length,tier(cfg.pages));
          document.querySelector('[data-act="dcAnalyse"]').textContent=(stage().v6?'深研与综合研判':tier(cfg.pages)===2?'分方向深研':'联合研判')+' · '+n+' 次';
        }
        if(e===el('dcGap'))el('dcText').value=stage().researchTasks.probe.levels[tier(cfg.pages)].items[Number(e.value)]?.text||'';
        if(e===el('dcLab')){lab=e.value;redraw();}
        if(e===el('dcPages')){keys=null;redraw();}
        if(cfg.kind==='volumes'&&['dcWriter','dcJudge','dcRun'].some(id=>e===el(id)))redraw();
        updateCost();
      };
    }
  }
  async function act(a,k){
    sync();
    if(a==='dcUseRun'||a==='dcUseLab'){
      choose(a==='dcUseRun'?'volumes':'lab',k);return go('editions');
    }
    if(a==='dcBook'){useBook(k);return redraw();}
    if(a==='dcKind'){choose(k);return redraw();}
    if(a==='dcRefresh'){
      const prev=stage().inquiry.runs[0];keys=prev.keys;cfg.focus=prev.focus;return redraw();
    }
    if(a==='dcPreset'){
      keys=stage().researchTasks[k].levels[tier(cfg.pages)].keys;return redraw();
    }
    if(a==='dcSize'||a==='dcDefaults'){
      if(a==='dcSize')cfg.pages=Number(k);
      keys=null;return redraw();
    }
    if(a==='dcReflow'){
      read();
      const share=cfg.chartShare??25;
      if(confirm('复用本版原答、研究和审校稿，重点配图页目标 '+share+'%，按当前配色另存单栏研究版。保留原件，不调用模型。继续吗？'))
        return send('deliveryReflow',{id:k,calls:0,chartShare:share,confirmed:true},'editions');
      return;
    }
    if(a==='dcResume'){
      const r=runs().find(x=>x.id===run);
      cfg={...r.briefs[k]};overrides.books=[k];redraw();
      if(!stage().v6)for(const x of Object.keys(volumes))el('dcB-'+x).checked=x===k;
      return mount();
    }
    if(a==='dcSave'){
      if(await send('deliverySave',brief())){feedback='已保存到项目';redraw();}
      return;
    }
    if(a==='dcLab'){
      const chosen=Object.keys(products).filter(x=>el('dcP-'+x)?.checked);
      if(!chosen.length)throw Error('请选择专项范围');
      return build({lab,products:chosen,calls:0});
    }
    if(a==='dcVolumes'){
      const books=selectedBooks(),calls=cost();
      if(!books.length)throw Error('请至少选一册');
      if(stage().v6){
        if(confirm('生成《'+names[book]+'》，最多 '+calls+' 次外部请求。只使用已采集的原答，确认开始？'))return build({books,calls,run,autoResearch:!run});
        return;
      }
      if(confirm('按当前研究版本编制 '+books.length+' 册，允许最多 '+calls+' 次外部请求？'))return build({books,calls,run});
      return;
    }
    const s=stage(),base=brief(),level=tier(cfg.pages),tasks=s.researchTasks;
    let task;
    if(a==='dcLocal'||a==='dcAnalyse'){
      const selected=keys||tasks.combine.levels[level].keys;
      if(!selected.length)throw Error('请至少选一项研究');
      task={module:'combine',keys:selected,mode:a==='dcLocal'?'local':'analyse',calls:a==='dcLocal'?0:analysisCost(selected.length,level)};
    }else if(a==='dcProbe'){
      const q=tasks.probe.levels[level],i=Number(val('dcGap'));
      task={module:'probe',gap:q.items[i]?.gap??-1,run:q.run,text:val('dcText'),model:val('dcModel'),calls:1};
    }else if(a==='dcRevisit')task={module:'revisit',calls:0};
    else throw Error('未知操作');
    if(task.calls&&!confirm((task.module==='probe'?'向 '+task.model+' 补问「'+task.text+'」':'在已有记录上运行研判')+'，确认 '+task.calls+' 次外部请求？'))return;
    if(await send('deliveryResearch',{...base,...task,confirmed:true})){
      if(task.module==='revisit'){addon.reset();return go('special');}
      if(task.module==='combine'&&task.calls)overrides.pending=stage().researchHistory?.at(-1)?.grant;
      run=task.calls?'':runs()[0]?.id||'';
      feedback=task.calls?'已提交，请在研究记录查看进度':'已生成新版研究，可作为报告依据';
      keys=null;redraw();
    }
  }
  return {body,mount,act,choose,build,focus(v){sync();cfg.focus=v;},reset(){owner='';}};
};
