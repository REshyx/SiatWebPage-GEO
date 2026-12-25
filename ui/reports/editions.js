/* Staged reports. The server owns the selected evidence, counters and immutable versions. */
window.EditionStudy=function(ctx){
  const {esc,btn,tag,opt,note,card,area,val,num,field,links,stage,path,request,send,live,render,clear}=ctx;
  const topics={query:'提问与需求',find:'未点名发现',identity:'主体与业务',mind:'定位与认知',market:'推荐与竞品',source:'主张与原页',repeat:'同题复测',pair:'单因素实验',path:'用户路径'};
  const modes={full:'综合诊断',first:'初步发现',brief:'发现简报'};
  const charts={bars:'分组条形',compare:'对照表',list:'数据清单'};
  const el=k=>document.getElementById('st-'+k);
  const row=h=>'<div class="st-row">'+h+'</div>';
  const check=(id,text,on=false)=>'<label><input id="st-'+esc(id)+'" type="checkbox" '+(on?'checked':'')+'>'+esc(text)+'</label>';
  const download=r=>'<div class="ed-links">'+links(r)+'<a href="'+path('reports/'+r.id+'/zip')+'">下载交付包</a></div>';
  const tabs=(items,sel,act)=>row(Object.entries(items).map(([k,t])=>btn(act,t,k===sel,k)).join(''));
  const labs=()=>stage().labs.filter(l=>l.started);
  const books=()=>stage().editions||[];
  const edition=()=>books().find(x=>x.id===chosen)||books().at(-1);
  const master=()=>labs().find(x=>x.plan.id===primary)||labs().at(-1);
  const extras=p=>stage().supplements.filter(x=>x.parent===p);
  const info=e=>modes[e.spec.mode]+' · 第 '+e.number+' 版';
  const link=k=>btn('edRef',k,false,k);
  let chosen='',primary='',panel='',mode='full',unit='',detail=null,diff=null,focus='',serial=0,editing=false;
  const reset=()=>{chosen=primary=panel=unit=focus='';mode='full';detail=diff=null;editing=false;serial++;};
  const goto=p=>{panel=p;unit='';detail=diff=null;editing=false;serial++;clear();render(true);};
  function primaryChoice(){
    return labs().length>1?card('主专项 · 首答使用本批认定',row(labs().map((l,i)=>btn('edPrimary','专项 '+(i+1),l===master(),l.plan.id)).join(''))):'';
  }
  function extraChoice(id,selected=[]){
    const items=extras(id);
    const others=labs().filter(x=>x.plan.id!==id);
    if(!items.length&&!others.length)return '';
    return '<h3>选择并入的批次</h3>'+note('另选批次仅追加复测、网页或实验。首答按观测编号去重，每批结果分开展示。')+
      others.map(x=>check('eb-'+x.plan.id,'专项 '+(labs().indexOf(x)+1)+'　'+x.plan.category,selected.includes(x.plan.id))).join('')+
      items.map(x=>check('eb-'+x.id,x.title+' · '+x.at.slice(0,16).replace('T',' ')+' UTC · '+(x.selected.length?x.selected.map(q=>q.qid).join('、')+'　'+x.answers+' 答':Object.keys(x.checks).length+' 项核验'),selected.includes(x.id))).join('');
  }
  function create(){
    const l=master(),s=stage();
    const flags={query:s.pool.length,identity:1,find:s.manifests.at(-1)?.rows.some(x=>!x.named),path:Object.values(s.answers).some(a=>a.kind==='follow')};
    const cost=mode==='full'?3:2;
    const basic=mode==='first'||!l;
    if(!basic)Object.assign(flags,{mind:Object.values(l.results).some(v=>v.identity==='相符'),market:l.market.length,
      source:Object.keys(l.checks).length||extras(l.plan.id).some(x=>Object.keys(x.checks).length),
      repeat:l.matches.length||extras(l.plan.id).some(x=>x.answers),pair:l.plan.template});
    return card('本次要交付什么',tabs(modes,mode,'edMode')+
      note(({first:'侧重用户需求、直接影响和限制。仅使用首期记录。',full:'由 AI 根据证据决定章节顺序、挑选图表和代表案例。',brief:'围绕一个发现延伸研究，保留原报告，单独交付 PDF。'})[mode])+
      (mode==='brief'?note('请在上方填写研究问题。'):''))+
      (basic?'':primaryChoice())+
      card('研究范围','<div class="ed-choices">'+Object.keys(topics).filter(k=>flags[k]).map(k=>check('et-'+k,topics[k],mode!=='brief')).join('')+'</div>'+
      (basic?'':extraChoice(l.plan.id))+
      note('不发起新搜索或采集。仅分析本项目冻结的证据。各类分母、图表数值和引文由程序核对。'))+
      card('生成与审读',note('深度研判先拟定研究问题，按章或分组对照原答，再汇总、独立审读。发现问题时自动修订并复审一次。每次最多六组，另可选择快速版。')+
      row(btn('edDeep','深度研判 · 至多 12 次',true)+btn('edMake','快速版 · 至多 '+cost+' 次')+btn('edOffline','数据草稿 · 0 次')));
  }
  function supplement(){
    const l=master();
    if(!l)return note('先完成一期同题采集和二期专项。');
    const p=l.plan;
    const batches=extras(p.id);
    return primaryChoice()+card('同题复测',note('选一至三题。每题向原来三家各发一次相同原问，整批再用三次交叉盲审。每次独立会话，实际检索条件不同的回答会排除。')+
       stage().manifests.at(-1).rows.map(x=>check('eq-'+x.id,x.id+'　'+x.text)).join('')+
       row(field('eTestMax','授权次数，选题数 × 3 ＋ 3',6,'number')+btn('edRepeat','单独授权复测',true)))+
      card('外部补证（默认关闭）',note('仅重新读取所选的已关联公开网页，最多三页。每页一次读取，另加一次模型核验。原页记录和旧报告不变。')+
       check('eWeb','本次允许访问下列已选原页')+
       p.pages.map(x=>check('ep-'+x.key,x.key+' · '+x.domain+'　'+x.title)).join('')+
       row(field('eWebMax','本次授权，页数 ＋ 1',2,'number')+btn('edVerify','单独授权核验')))+
      batches.slice().reverse().map(x=>card(x.title+'　'+x.at.slice(0,16).replace('T',' ')+' UTC',
        note(x.calls+' 次上限　'+x.answers+' 答　'+x.reviews+' 份盲审　'+Object.keys(x.checks).length+' 项主张核验')+
        row(Array.from({length:x.selected.length*3},(_,i)=>btn('edExtra','R'+String(i+1).padStart(2,'0'),false,x.id+'-R'+String(i+1).padStart(2,'0'))).join(''))+
        Object.entries(x.pages).map(([k,v])=>row(btn('edExtra',k,false,x.id+'-'+k)+tag(v)+esc(x.checks[k]?.level||''))).join('')+note('请在新报告或新版中勾选并入。'))).join('');
  }
  function stats(e){
    return '<div class="ed-stats">'+[['独立回答',e.stats.sources],['章节',e.stats.chapters],['锁定',e.chapters.filter(x=>x.locked).length],['审读意见',e.review?.issues.length??'—']].map(([k,n])=>'<span><b>'+n+'</b>'+k+'</span>').join('')+'</div>';
  }
  function library(){
    return books().slice().reverse().map(e=>card(info(e),row(tag(e.report?'已冻结':'草稿')+(e.changed.length?tag(e.changed.length+' 章证据变化'):'')+esc(e.at.slice(0,16).replace('T',' ')+' UTC')+btn('edOpen','打开',true,e.id))+
      '<p>'+esc(e.spec.focus||e.chapters[0].title)+'</p>'+stats(e)+(e.report?download(e.report):''))).join('')||note('尚无版本，请新建报告。');
  }
  function chart(c,r){
    return '<div class="ed-chart"><b>'+esc(c.title)+'</b>'+note(c.basis)+c.rows.map(([label,n,d])=>
      '<div class="ed-data"><span>'+esc(label)+'</span>'+(r.chart==='bars'?'<div><i style="width:'+100*n/d+'%"></i></div>':'')+'<b>'+n+' / '+d+(r.chart==='compare'?'　其余 '+(d-n):'')+'</b></div>').join('')+'</div>';
  }
  function chapter(e,r){
    const c=e.charts[r.key],readOnly=e.report||r.locked||e.changed.length;
    const examples=c.examples.map(([k,text],i)=>editing?check('ex-'+i,k+'　'+text,r.picks.includes(i)):r.picks.includes(i)?'<p class="st-quote">'+esc(k+'　'+text)+'</p>':'').join('');
    let content=editing&&!readOnly?field('eTitle','标题（34 字以内）',r.title)+area('eFinding','发现（380 字以内）',r.finding,4)+area('eImpact','直接影响（200 字以内）',r.impact,2)+area('eGap','待核问题（200 字以内）',r.gap,2)+
      '<label>图表<select id="st-eChart">'+Object.entries(charts).map(([k,t])=>opt(k,t,k===r.chart)).join('')+'</select></label>'+note('修改章节后需重新生成跨章首页。正文只写观察和边界。计数和例证由系统引用，不在正文手填数字。')+examples+
      row(btn('edSave','保存章节',true)+btn('edCancel','取消编辑')):
      GeoText.md(r.finding)+GeoText.md(r.impact)+chart(c,r)+examples+'<b>待核问题</b>'+GeoText.md(r.gap)+(r.gap?btn('vpTopic','用作视频选题',false,JSON.stringify({goal:r.gap,origin:'报告 · '+r.title})): '')+
      (!readOnly?row(btn('edEdit','修改章节')+btn('edMove','上移',false,'-1')+btn('edMove','下移',false,'1')):'');
    return card(r.title,row(tag(r.author)+tag(r.locked?'已锁定':charts[r.chart])+(!e.report&&!editing&&!e.changed.length?btn('edLock',r.locked?'解锁':'锁定本章'):'')+btn('edBrief','以此追问'))+
      content);
  }
  function chapterEvidence(e,r){
    const c=e.charts[r.key],issues=(e.review?.issues||[]).filter(x=>x.key===r.key);
    return '<aside class="ed-proof">'+card('章节依据',note(c.limit)+(r.pending?note(r.pending):'')+(e.outline?.[r.key]?note('研究问题 · '+e.outline[r.key].question)+note('验证方法 · '+e.outline[r.key].test):'')+
      (c.ids.length?'<details class="ed-refs" open><summary>回看原答 · '+c.ids.length+' 份</summary>'+row(c.ids.map(link).join(''))+'</details>':'')+
      (issues.length?'<h3>审读意见</h3>'+issues.map(x=>note(x.level+' · '+x.note)).join(''):''))+'</aside>';
  }
  function editor(e){
    const draft=!e.report&&!e.changed.length;
    const plain=e.chapters.filter(x=>x.author==='数据版').length;
    const now=e.review&&e.review.hash===e.stats.hash;
    const r=e.chapters.find(r=>r.key===unit)||e.chapters[0];
    let h=card(info(e),row(tag(e.report?'已冻结':'草稿')+tag(e.report?'交付版已确认':now?'已独立审读':'当前正文待审')+
       '<a target="_blank" rel="noopener" href="'+path('editions/'+e.id+'/preview')+'">预览全文</a>'+(draft?'<a target="_blank" rel="noopener" href="'+path('editions/'+e.id+'/draft.pdf')+'">审阅稿 PDF</a>':'')+btn('edDiff','对比版本'))+
       '<p>'+esc(e.spec.focus||stage().brand)+'</p>'+stats(e)+(e.reason?note('修订依据 · '+e.reason):'')+
       (e.changed.length?'<p class="ed-alert">依据已有更新，原版本保留。影响章节　'+esc(e.changed.map(k=>e.charts[k]?.title||k).join('、'))+'</p>':'')+
       (plain?note(plain+' 章为数据版，请核对是否需要补写解读。'):'')+(e.report?download(e.report):'')+
       '<details><summary>从当前版本新建修订</summary>'+note('沿用证据未变的章节和锁定状态。变动章节重新核对，原版本仍可查阅。')+
       (e.spec.primary?extraChoice(e.spec.primary,e.spec.batches):'')+btn('edFork','复制为新版 · 0 次')+'</details>');
    if(books().length>1)h+='<label>对比起点<select id="st-eCompare">'+books().filter(x=>x.id!==e.id).map(x=>opt(x.id,info(x)+' · '+x.at.slice(0,16).replace('T',' ')+' UTC',x.id===(e.parent||books().find(v=>v.parent===e.id)?.id))).join('')+'</select></label>';
    if(diff)h+=card('版本变化',note(diff.from+' → '+info(e))+diff.rows.map(x=>{
      const before=new Map((x.oldRows||[]).map(([t,n,d])=>[t,n+' / '+d]));
      const changed=(x.newRows||[]).filter(([t,n,d])=>before.get(t)!==n+' / '+d);
      return '<div class="st-line">'+tag(x.changes.join('、'))+' '+esc(x.after?.title||x.before.title)+note((x.before?.finding||'—')+' → '+(x.after?.finding||'—'))+
        changed.map(([t,n,d])=>note(t+'　'+(before.get(t)||'—')+' → '+n+' / '+d)).join('')+'</div>';
    }).join('')+(diff.rows.length?'':note('未发现章节变化')));
    if(e.summary.length)h+=card('首页综合研判',e.summary.map((z,i)=>'<div class="st-line"><b>'+esc(z.title)+'</b>'+GeoText.md(z.body)+row(z.keys.map(k=>btn('edUnit',topics[e.charts[k].topic],false,k)).join(''))+'</div>').join('')+
      (draft?'<details><summary>编辑首页文字</summary>'+e.summary.map((z,i)=>field('head'+i,'标题',z.title)+area('body'+i,'观察',z.body)).join('')+btn('edSummary','保存首页')+'</details>':''));
    h+='<div class="ed-layout"><div class="ed-map">'+e.chapters.map((a,i)=>btn('edUnit',(a.locked?'◆ ':'')+(i+1)+'　'+a.title,r===a,a.key)).join('')+'</div><div>'+chapter(e,r)+'</div>'+chapterEvidence(e,r)+'</div>';
    h+=card('审读与交付',note('本版已核对引文、分母及证据编号。'+(now?'独立审读意见 '+e.review.issues.length+' 条。':e.report?'本版经工作台复核确认，以下为前次审读记录。':'正文与最近审读不一致或尚未审读。'))+
      (e.review?.issues||[]).map(x=>row(btn('edUnit',x.level,false,x.key)+GeoText.md(x.note))).join('')+
      (draft&&!editing?row((now&&e.review.issues.some(x=>e.chapters.some(r=>r.key===x.key&&!r.locked))?btn('edRepair','按意见修订并复审 · 至多 3 次'):'')+btn('edDeepRewrite','深度重写 · 至多 12 次')+btn('edRewrite','重写并审读 · 至多 '+(e.spec.mode==='full'?3:2)+' 次')+(e.chapters.length>1?btn('edWeave','仅重组首页并审读 · 2 次'):'')+btn('edReview','重新审读 · 1 次'))+
      area('eResolve','复核说明（未审或有重要意见时必填）','',2)+check('eConfirmed','已核对当前版本、引文及交付范围')+btn('edPublish','冻结并生成 PDF 与交付包',true):note(e.resolution||''))+
      note('证据摘要　'+e.seal));
    return h;
  }
  function ruling(e){
    if(!detail?.code?.startsWith('E')||!e?.report||!e.latest||e.changed.length||!e.spec.primary||!e.charts.identity)return '';
    const select=(key,values)=>'<select aria-label="'+key+'" id="st-'+key+'">'+values.map(x=>opt(x,x)).join('')+'</select>';
    return card('复核这份首答的归属',note('修订只影响该报告系列。保留原版和原专项判断，调整后生成新草稿。')+
      '<label>研究对象'+select('eIdentity',['相符','存疑','混合','错位','未现'])+'</label>'+
      '<label>选择角色'+select('eChoice',['提及','候选','条件推荐','明确推荐','劝退','不明','未提及'])+'</label>'+
      area('eQuote','连续原文',detail.quote,2)+area('eReason','复核理由','',2)+btn('edRuling','保存认定并生成新版'));
  }
  function longform(e){
    const files=(ctx.files?.()||[]).filter(x=>/\.pdf$/i.test(x));
    const ready=(stage().readings||[]).filter(x=>x.edition===e.id&&!x.baseFor);
    const sample=e.sampleSize;
    const scope=sample?note('本版实测 '+sample.questions+' 道题 · '+sample.first+' 份首答 · '+sample.later+' 份后续回答'+
      (sample.pairs?' · 角色可比 '+sample.comparable+' / '+sample.pairs+' 组':'')+
      (sample.candidates?'。候选题共 '+sample.candidates+' 条，未采集的候选题不计为实测。':'。')):'';
    const themes={auto:'默认配色',umber:'陶土与橄榄',plum:'梅紫与烟粉',sage:'松绿与赭石',graphite:'石墨灰'};
    const palette='<label>全篇配色 <select id="st-bookTheme">'+Object.entries(themes).map(([key,title])=>'<option value="'+key+'">'+title+'</option>').join('')+'</select></label>';
    return card('自动长文 · 用户搜索洞察',scope+
      row(palette+check('answersOnly','仅用实测回答和复核记录'))+
      (files.length?note('历史 PDF 可选，最多四份。选中后发给本项目模型。仅用实测时不读取历史 PDF、候选题和企业资料。')+files.map((x,i)=>check('history-'+i,x)).join(''):'')+
      row(btn('edFeatureArt','精读长文与设计封面 · 5 次',true)+btn('edFeature','精读长文 · 4 次'))+
      note('正文优先对照原答。仅在有差异可比较时绘图。已有报告可直接精简图表并换色，无需调用模型，原版保留。')+
      ready.map(r=>row(note(r.note+(themes[r.theme]?' · '+themes[r.theme]:''))+links(r)+(r.coverEligible===false?'':btn('edReflow','精简图表并换色',false,r.id)+(r.reading?'':btn('edGraphics','重新设计原版插图 · 1 次',false,r.id))+btn('edCover','单独设计封面 · 1 次',false,r.id)))).join(''));
  }
  function body(){
    if(stage().mode!=='live'||!Object.keys(stage().answers).length)return card('报告与交付',note('先取得在线项目的首答。'));
    const e=edition(),tab=panel==='edit'&&!e?'history':panel||'new';
    if(detail)return btn('edBack','← 返回')+card(detail.question||detail.title||'核验原页',note([detail.label,detail.model,detail.at,detail.hash].filter(Boolean).join(' · '))+GeoText.evidence(detail.answer||detail.text||detail.error||detail.status))+ruling(e);
    return tabs({...e?{edit:'报告审阅'}:{},new:'新建报告',history:'版本库',more:'复测与补证'},tab,'edPanel')+
      (tab==='new'?create():tab==='history'?library():tab==='more'?supplement():longform(e)+editor(e));
  }


  async function action(a,k){
    const e=edition(),l=master(),r=e?.chapters.find(v=>v.key===unit)||e?.chapters[0];
    const picked=prefix=>Array.from(document.querySelectorAll('#st-scroll input[id^="st-'+prefix+'"]:checked'),x=>x.id.slice(3+prefix.length));
    async function cmd(action,b={},target=''){
      const rev=stage().rev,sid=stage().id;
      if(action==='edNew')await ctx.build(b);
      else await send(action,{edition:e?.id,...b},'editions');
      if(stage()?.id!==sid||stage().rev===rev)return;
      diff=null;
      if(target){chosen='';goto(target);}
    }
    const theme=el('bookTheme')?.value||'auto';
    if(a==='edReflow')return cmd(a,{report:k,theme});
    if(a==='edCover')return cmd('edGraphics',{report:k,calls:1,coverOnly:true});
    if(a==='edGraphics')return cmd(a,{report:k,calls:1});
    if(a==='edFeature'||a==='edFeatureCover'||a==='edFeatureArt'){
      const files=(ctx.files?.()||[]).filter(x=>/\.pdf$/i.test(x)).filter((x,i)=>el('history-'+i)?.checked);
      const options={files};
      if(theme!=='auto')options.theme=theme;
      if(el('answersOnly')?.checked)Object.assign(options,{onlyAnswers:true,files:[]});
      if(a==='edFeatureArt')return cmd('edFeature',{...options,calls:5,design:true,graphics:true});
      return cmd('edFeature',a==='edFeatureCover'?{...options,calls:5,design:true}:{...options,calls:4});
    }
    if(a==='edPanel')return goto(k);
    if(a==='edPrimary'){primary=k;return goto(panel);}
    if(a==='edOpen'){chosen=k;return goto('edit');}
    if(a==='edMode'){focus=val('eFocus');mode=k;return goto('new');}
    if(a==='edBrief'){focus='为什么会出现“'+r.title+'”？哪些解释有依据？';ctx.focus(focus);mode='brief';primary=e.spec.primary;goto('new');const x=el('et-'+e.charts[r.key].topic);if(x)x.checked=true;return;}
    if(a==='edDeep'||a==='edMake'||a==='edOffline'){
      const offline=a==='edOffline';
      return cmd('edNew',{mode,primary:mode==='first'?'':l?.plan.id,topics:picked('et-'),batches:picked('eb-'),focus:val('eFocus'),offline,deep:a==='edDeep',calls:offline?0:a==='edDeep'?12:mode==='full'?3:2},'edit');
    }
    if(a==='edRepeat')return cmd('edSupplement',{primary:l.plan.id,questions:picked('eq-'),calls:num('eTestMax')});
    if(a==='edVerify')return cmd('edSupplement',{primary:l.plan.id,pages:picked('ep-'),externalCheck:el('eWeb').checked,calls:num('eWebMax')});
    if(a==='edRuling')return cmd('edRuling',{unit:detail.code,identity:val('eIdentity'),choice:val('eChoice'),quote:val('eQuote'),reason:val('eReason')},'edit');
    if(a==='edFork')return cmd(a,{batches:picked('eb-')},'edit');
    if(a==='edSummary')return cmd(a,{summary:e.summary.map((x,i)=>({...x,title:val('head'+i),body:val('body'+i)}))});
    if(a==='edRepair')return cmd('edRepair',{calls:3});
    if(a==='edDeepRewrite')return cmd('edWrite',{deep:true,calls:12});
    if(a==='edWeave')return cmd(a,{calls:2});
    if(a==='edRewrite'||a==='edReview')return cmd(a==='edRewrite'?'edWrite':a,{calls:a==='edRewrite'?(e.spec.mode==='full'?3:2):1});
    if(a==='edPublish')return cmd(a,{confirmed:el('eConfirmed').checked,resolution:val('eResolve'),signature:e.stats.hash});
    if(a==='edUnit'){unit=k;editing=false;clear();render();document.querySelector('#st-scroll .ed-layout')?.scrollIntoView({block:'start'});return;}
    if(a==='edLock'||a==='edMove')return cmd(a,{unit:r.key,delta:Number(k)});
    if(a==='edEdit'||a==='edCancel'){editing=a==='edEdit';unit=r.key;clear();render();return;}
    if(a==='edSave'){
      const content={title:val('eTitle'),finding:val('eFinding'),impact:val('eImpact'),gap:val('eGap'),chart:val('eChart'),picks:picked('ex-').map(Number)};
      const rev=stage().rev;
      await cmd('edEdit',{unit:r.key,content});
      if(stage().rev!==rev){editing=false;render();}
      return;
    }
    if(a==='edBack'){detail=null;render(true);return;}
    const seq=++serial;
    if(a==='edDiff'){
      const other=val('eCompare')||e.parent||books().find(v=>v.parent===e.id)?.id||books().find(v=>v.id!==e.id)?.id;
      if(!other)throw Error('还没有其他版本，可从此版新建修订。');
      const res=await request(path('editions/'+e.id+'/diff/'+other));
      if(seq===serial){diff={from:info(books().find(x=>x.id===other)),rows:res.changes};render(true);el('eCompare').value=other;}
      return;
    }
    if(a==='edRef'||a==='edExtra'){
      const idx=k.lastIndexOf('-');
      const res=await request(path(a==='edRef'?'editions/'+e.id+'/evidence/'+k:'special/'+k.slice(0,idx)+'/'+k.slice(idx+1)));
      if(seq===serial){detail=res.item||res.answer||res.page;render(true);}
    }
  }
  function fromChat(){
    reset();panel='new';mode='brief';focus=(document.getElementById('input')?.value||'').trim().slice(0,240);ctx.focus(focus);
  }
  return {body,action,reset,fromChat,download};
};
