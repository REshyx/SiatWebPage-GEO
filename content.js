// The research view refreshes independently. Keep the editor (including focus) alive across polls.
window.ContentStudio = ({esc,btn,card,opt,note,tag,stage,path,request,leave,links}) => {
  const titles={copy:'图文',script:'分镜脚本',image:'图片',video:'视频'};
  const state={draft:'草稿',failed:'生成失败',running:'生成中',queued:'排队中',done:'已完成'};
  const tips={
    copy:'写清用户的问题、简短答案、依据和下一步。也可以先交给主模型起草。',
    script:'5｜门店全景，镜头平移｜取送前先确认服务范围。｜先核对服务范围\n5｜镜头推向柜台｜再向门店询问费用与时效。｜确认费用与时效',
    image:'描述主体、场景、构图、光线和文字留白。输入 @ 可引用一张图。',
    video:'描述开场、主体动作、镜头运动、节奏和声音。输入 @ 可选首帧。'
  };
  const $=id=>document.getElementById(id);
  const chip=document.createElement('button');
  chip.type='button';chip.className='cs-bind';chip.hidden=true;
  $('input').before(chip);
  let transfer=null,lastRequest='';
  function withoutLast(value,last){
    const content=value.trim();
    return last&&(content===last||content.endsWith('\n'+last))?content.slice(0,-last.length).trimEnd():content;
  }
  function clearTransfer(){transfer=null;lastRequest='';chip.hidden=true;}
  chip.onclick=clearTransfer;
  $('input').addEventListener('input',()=>{if(!$('input').value.trim())clearTransfer();});
  document.addEventListener('geo-context',clearTransfer);
  const media=k=>k==='image'||k==='video';
  const busy=x=>['queued','running'].includes(x?.status);
  const money=n=>'¥'+Number(n||0).toFixed(2);
  const root=document.createElement('div');
  root.className='cs';
  let db,owner='',timer,seq=0,tab='edit',form={},dirty=false,working=false,target='',message='';
  const rows=()=>db?.items||[];
  const entry=id=>rows().find(x=>x.id===id);
  const file=id=>path('content/'+id+'/file');
  const pack=id=>'<a href="'+path('content/'+id+'/zip')+'">下载交接包</a>';
  const spec=()=>db.models.find(x=>x.id===form.model);
  const price=()=>spec()?.price*(form.kind==='video'?Number(form.duration):1);
  const images=()=>[...db.uploads.filter(x=>x.kind==='image'),...rows().filter(x=>x.kind==='image'&&x.file)];
  const src=x=>x.preview?ProjectFiles.url(x.title)+'&v='+x.id:file(x.id);
  const usable=()=>images().filter(x=>!x.preview||/\.(jpe?g|png|webp)$/i.test(x.title));
  const refImage=()=>images().find(x=>x.id===form.ref);
  const visible=()=>root.isConnected&&$('study').open;
  const action=(a,label,k='',primary=false)=>btn('cs'+a,label,primary,k);
  const select=(label,key,choices,disabled=false)=>'<label>'+esc(label)+'<select data-cs="'+key+'" '+(disabled?'disabled':'')+'>'+
    choices.map(v=>{const [id,title]=Array.isArray(v)?v:[v,v];return opt(id,title,String(form[key])===String(id));}).join('')+'</select></label>';
  const film=window.FilmDesk({esc,tag,note,card,action,db:()=>db,stage,path,src,media:usable,request,upload,ask,
    redraw:()=>draw(),refresh:()=>load(true),changeTab:k=>{
      if(k==='edit'&&form.origin==='film')edit({kind:'script'});
      tab=k;draw(true);
    },
    insert(text){
      if(busy(form)||form.status==='done')throw Error('请先另存为新稿');
      const val=[withoutLast(form.prompt,form.addition),text].filter(Boolean).join('\n');
      if(val.length>(media(form.kind)?2000:16000))throw Error('内容较长，请精简要求或交给工作台起草');
      form.addition=text;form.prompt=val;dirty=true;draw();
    }});
  const frameKeys=['ref2','ref3','role2','role3','endRef','keep','vary'];
  const frameDesk=window.FrameDesk({esc,action,note,src,images:usable,rows,uploads:()=>db.uploads, jobs:()=>db.films||[],select,film,
    open(x,i){
      edit(x);dirty=!x.id;draw(i==null);
      if(i!=null)root.querySelector('[data-kf="'+i+'"]')?.scrollIntoView({block:'center'});
    },
    async save(payload){
      const id=++seq,url=owner;working=true;draw();
      try{
        const result=await request(url,payload);
        if(owner!==url||id!==seq)return;
        db.items[db.items.findIndex(x=>x.id===payload.id)]=result.item;
        edit(result.item);
      }finally{if(id===seq)working=false;}
    }});
  let topic;
  const vp=window.VideoPlan({root,db:()=>db,stage,esc,tag,card,note,action,path,request,src,film,upload,draw,load,
    jump:k=>{tab=k;draw(true);},compose:x=>{if(abandon()){edit(x);dirty=!x.id;draw(true);}},
    assistant:x=>{if(abandon()){edit(x);ask('script');}},message:e=>{message=e;draw(true);}});
  function planLinks(x){
    if(!db.videoPlans||!x)return '';
    const id=x.planId||x.settings?.planId;
    return x.kind==='script'?action('PFrom','建立短片方案',x.id):id?
      action('PLoad','打开短片方案',id)+(x.file&&x.shotId?action('PUse','选回原镜',x.id,true):''):'';
  }
  function reset(){
    vp.reset();topic=null;
    film.reset();frameDesk.reset();
    clearTransfer();clearTimeout(timer);seq++;owner='';db=null;form={};dirty=working=false;tab='edit';target=message='';root.replaceChildren();
  }
  function defaults(){
    if(!media(form.kind))return;
    let model=spec();
    if(!model||model.kind!==form.kind||form.ref&&!model.input){
      model=db.models.find(x=>x.kind===form.kind&&(form.ref?x.input:x.default));
      form.model=model.id;
    }
    for(const key of ['duration','ratio','resolution','size']){
      const list=model[key+'s'];
      if(list&&!list.includes(form[key]))form[key]=list[0];
    }
  }
  function edit(x){
    form={ref2:'',ref3:'',endRef:'',role2:'细节',role3:'场景',keep:'',vary:'',title:'',prompt:'',pictures:[],refs:[],note:'',negative:'',ref:'',...x};
    form.refs=(x.refs||[]).map(r=>r.code||r);
    defaults();tab='edit';dirty=false;message='';
  }
  let destination="";
  function mount(){
    const slot=$('cs-slot');
    if(!slot||!stage())return;
    if(owner!==path('content')){const wanted=target,seed=topic;reset();target=wanted;topic=seed;owner=path('content');}
    slot.append(root);
    if(!db)root.innerHTML=note('正在读取本次委托的内容…');
    if(!working)load();
  }
  async function load(force=false){
    const id=++seq;
    clearTimeout(timer);
    try{
      const next=await request(owner);
      if(id!==seq)return;
      const changed=force||!!target||!db||JSON.stringify(next)!==JSON.stringify(db);
      db=next;
      if(!form.kind)edit({kind:'copy'});
      if(destination){
        const dest=destination;destination='';
        if(['copy','image','video','script'].includes(dest)){
          if(form.kind!==dest)edit({kind:dest});
          tab='edit';
        }else tab=dest;
        draw(true);
      }
      if(target){
        const row=entry(target);
        if(row)edit(row);
        else message='该草稿已删除或不在当前委托中';
        target='';
      }else if(tab==='edit'&&form.id&&!dirty&&entry(form.id))edit(entry(form.id));
      if(topic){const seed=topic;topic=null;await vp.open('Topic','',seed);}
      else if(changed)draw();
      if(visible()&&(rows().some(busy)||film.live()))timer=setTimeout(load,2500);
    }catch(e){
      if(id!==seq)return;
      message=e.message;
      if(db)draw();else root.innerHTML=note(message)+action('Reload','重试');
    }
  }
  function gallery(list){
    return '<div class="cs-grid">'+list.map(x=>'<article class="st-card">'+
      (x.file?(x.kind==='image'?'<a class="cs-preview" href="'+file(x.id)+'" target="_blank" rel="noopener"><img loading="lazy" src="'+file(x.id)+'" alt="'+esc(x.title)+'"></a>':
        '<video controls playsinline preload="metadata" src="'+file(x.id)+'"></video>'):'')+
      '<div class="st-row">'+tag(x.origin==='film'?'合成短片':titles[x.kind])+'<small>'+state[x.status]+(media(x.kind)?' · 预估 '+money(x.cost):'')+'</small></div>'+
      '<h3>'+esc(x.title)+'</h3><div class="cs-excerpt">'+(x.kind==='copy'?GeoText.md(x.prompt):esc(x.prompt))+'</div>'+
      (x.error?'<p class="st-note">'+esc(x.error)+'</p>':'')+
      '<div class="st-row">'+action('Open',x.file?'制作详情':'打开草稿',x.id)+pack(x.id)+
      (x.file?'<a download href="'+file(x.id)+'">下载'+titles[x.kind]+'</a>':'')+'</div>'+
      planLinks(x)+(x.origin==='film'?film.downloads(x):['script','copy'].includes(x.kind)||x.file?action('Make','用于成片',x.id):'')+
      (x.kind==='image'&&x.file?'<div class="st-row">'+action('Image','图生图',x.id)+action('Video','用作视频首帧',x.id)+'</div>':'')+
      '</article>').join('')+'</div>';
  }
  function options(){
    const m=spec(),ref=refImage(),vid=form.kind==='video';
    return '<div class="cs-pair">'+select('生成模型','model',db.models.filter(x=>x.kind===form.kind).map(x=>[x.id,x.label+' · '+money(x.price)+(vid?'/秒':'/张')]))+
      select(vid?'参考图 · 首帧':'参考图','ref',[['','不使用'],...usable().map(x=>[x.id,x.title])])+'</div>'+
      (ref?'<div class="cs-thumb"><img alt="" src="'+src(ref)+'"><span>'+esc(ref.title)+(ref.preview?' · 生成时将发送原图至媒体模型':'')+'</span></div>':'')+
      ((ref||vid)?frameDesk.extras(form):'')+(!busy(form)&&!form.file?upload():'')+
      (vid?'<div class="cs-pair three">'+select('时长（秒）','duration',m.durations)+select('分辨率','resolution',m.resolutions)+
      select(ref?'画幅 · 跟随首帧':'画幅','ratio',m.ratios,!!ref)+'</div>':m.input?note('编辑图片由模型决定输出尺寸。'):select('尺寸','size',m.sizes))+
      (vid?'':
      '<label>排除内容（可选）<input data-cs="negative" maxlength="500" value="'+esc(form.negative)+'" placeholder="例如，避免画面出现多余文字"></label>');
  }
  function upload(){
    return '<label class="cs-upload">＋ 上传图片或视频<input type="file" accept=".png,.jpg,.jpeg,.webp,.gif,.mp4,.mov,.webm" multiple hidden data-upload></label>';
  }
  function assets(){
    return '<div class="st-row">'+upload()+note('单个 ≤20 MB · 与项目资料共用，仅保存原件，不自动识别。')+'</div>'+
      (db.uploads.length?'<div class="cs-grid">'+db.uploads.map(x=>'<article class="st-card">'+
        (x.kind==='video'?'<video controls preload="metadata" playsinline src="'+src(x)+'"></video>':'<img loading="lazy" src="'+src(x)+'" alt="">')+
        '<p>'+esc(x.title)+'</p><div class="st-row"><a download href="'+src(x)+'">下载</a>'+
        action('Make','用于成片',x.id)+(usable().some(i=>i.id===x.id)?action('Image','图生图',x.id)+action('Video','用作首帧',x.id):'')+'</div></article>').join('')+'</div>':
        card('还没有项目素材',note('可从这里或业务与资料上传现场照片、产品图片和短视频。')));
  }
  function illustrations(){
    const all=images(),picked=form.pictures;
    const tiles=all.map(x=>'<label title="'+esc(x.title)+'" class="cs-tile"><img loading="lazy" src="'+src(x)+'" alt=""><span><input type="checkbox" data-pic="'+esc(x.id)+'" '+(picked.includes(x.id)?'checked':'')+'> '+esc(x.title)+'</span></label>').join('');
    return '<div class="cs-illustrate"><b>配图 · 已选 '+picked.length+' 张</b><div class="st-row">'+upload()+
      action('Generate','生成新图')+(all.length?'<input type="number" min="1" max="'+Math.min(12,all.length)+'" value="'+Math.min(3,all.length)+'" aria-label="随机配图数量" data-count> 张'+action('Random','随机选图')+action('Clear','清空'):'')+'</div>'+
      (tiles?'<div class="cs-tiles">'+tiles+'</div>':note('可上传项目图片，或先生成新图。'))+'</div>';
  }
  function sources(){
    const related=entry(form.id||form.parent)?.refs||[];
    const all={...db.sources};
    for(const r of related)if(!all[r.code])all[r.code]=r;
    const list=Object.entries(all).sort(([a],[b])=>Number(form.refs.includes(b))-Number(form.refs.includes(a)));
    return card('关联来源 · '+form.refs.length,
      (list.length?'<div class="cs-sources">'+list.map(([key,r])=>
      '<div class="st-line"><label><input type="checkbox" data-cite="'+key+'" '+(form.refs.includes(key)?'checked':'')+'> '+tag(key)+' '+esc(r.title)+'</label>'+
      '<details><summary>'+esc(r.type)+' · 查看摘录</summary>'+GeoText.evidence(r.excerpt||'无摘录')+
      (r.answer?btn('detail','查看原答',false,r.answer):'')+
      (/^https?:\/\//i.test(r.url||'')?'<a href="'+esc(r.url)+'" rel="noopener noreferrer" target="_blank">打开网页 ↗</a>':'')+'</details></div>').join('')+'</div>':
      note('当前委托还没有资料或原答。可先添加资料，或让主模型查找公开来源。')+btn('tab','业务与资料',false,'scope'))+
      note('勾选后随稿保存。原答和检索摘要仅供追溯，请核实对外陈述。'));
  }
  function ideas(){
    const s=stage(),e=s.editions?.filter(x=>x.report).at(-1);
    const gaps=[...(e?.chapters||[]).map(c=>c.gap),...s.gaps].filter(Boolean);
    return card('从研究选题',(e?.changed?.length?note('报告依据已有变化，请回看证据。'):'')+
      (gaps.length?gaps.slice(0,6).map(t=>'<div class="st-line"><p>'+esc(t)+'</p>'+action('Idea','用这个选题',t)+'</div>').join(''):
      note('完成业务发现或报告后，这里会列出值得回应的问题。'))+
      btn('tab','回看报告与交付',false,'editions')+(e?.report?links(e.report):s.reports.length?links(s.reports.at(-1)):''));
  }
  function editor(){
    const k=form.kind,x=entry(form.id),locked=busy(x)||x?.status==='done';
    if(x?.origin==='film')return card(x.title,'<video controls playsinline src="'+file(x.id)+'"></video>'+
      note(x.duration+' 秒 · '+x.ratio+' · '+(x.note||'已合成'))+film.downloads(x)+
      '<div class="st-row">'+pack(x.id)+action('Delete','删除')+'</div>');
    const out=x?.file?(k==='video'?'<video controls playsinline src="'+file(x.id)+'"></video>':'<img class="cs-output" alt="'+esc(x.title)+'" src="'+file(x.id)+'">'):'';
    return '<div class="cs-layout"><div>'+card('', '<div class="cs-kinds">'+Object.entries(titles).map(([id,t])=>action('New',id==='video'?'视频片段':t,id,id===k)).join('')+(db.videoPlans?action('PNew','新建短片方案')+(db.plans?.length?action('PHome','继续短片'):''):'')+'</div>'+
      film.briefBox(k,!!x,form.subject,k==='script'?select('主体参考图 · 可逐镜更换','subject',[['','暂不绑定'],...usable().map(x=>[x.id,x.title])])+frameDesk.extras(form):'')+
      (x?'<div class="st-row">'+tag(state[x.status])+'<small>'+esc(x.author?'工作台 · '+x.author.split('/').at(-1):'手动编辑')+'</small></div>':'')+out+
      '<fieldset '+(locked?'disabled':'')+'><label>标题<input data-cs="title" maxlength="80" placeholder="便于查找这份内容" value="'+esc(form.title)+'"></label>'+
      '<label>'+(media(k)?'生成提示词':k==='script'?'分镜 · 每行按「秒数｜画面｜口播｜字幕」填写':'文案正文')+
      '<textarea rows="'+(media(k)?5:6)+'" data-cs="prompt" maxlength="'+(media(k)?2000:16000)+'" placeholder="'+esc(tips[k])+'">'+esc(form.prompt)+'</textarea></label><div class="cs-mentions" hidden></div>'+
      (media(k)?options():k==='copy'?illustrations():'')+
      '<label>备注与待核事项<input data-cs="note" maxlength="600" value="'+esc(form.note)+'"></label></fieldset>'+
      (x?.error?'<p class="st-note">'+esc(x.error)+'，重试前请核对供应商账单。</p>':'')+
      (x?.warnings?.length&&!dirty?'<div class="st-note">'+esc(x.warnings.join('。'))+'</div>':'')+
      (media(k)?note(db.ready?'预估 '+money(price())+' · 以实际账单为准。生成前会再次确认。':'当前不可生成媒体，可先保存提示词。'):'')+
      '<div class="st-row cs-actions">'+(!locked?action('Save','保存草稿','',!media(k))+(media(k)&&db.ready?action('Run','生成'+titles[k]+' · '+money(price()),'',true):''):'')+
      (x?pack(x.id)+action('Copy','另存为新稿')+(busy(x)?'':action('Delete','删除')):'')+
      (x?.file?'<a download href="'+file(x.id)+'">下载成品</a>':'')+'</div>'+
      (!dirty?planLinks(x):'')+(x?.scenes?.length&&!dirty?frameDesk.board(x):'')+
      (!dirty?frameDesk.actions(x):'')+
      (x?.file&&entry(x.parent)?.kind==='copy'?action('Use','选用此图并返回原稿','',true):'')+
      (x&&['copy','script'].includes(k)?action('Make','配音与成片',x.id,true):'')+
      (k==='copy'&&x?action('Adapt','改编为分镜脚本'):'')
      )+'</div><aside>'+      sources()+ideas()+'</aside></div>';
  }

  function draw(top=false){
    if(!db)return;
    root.dataset.mode=tab;
    const section=tab==='edit'?({script:'video'}[form.kind]||form.kind):['board','assets'].includes(tab)?'assets':['plan','film'].includes(tab)?'video':'library';
    root.dataset.section=section;
    if(visible())window.Geo5?.active(section);
    const shortcuts={library:['library','gallery'],assets:['assets','board'],video:['edit','plan','film'],copy:[],image:[]}[section];
    const focused=root.contains(document.activeElement)?document.activeElement:null;
    const cursor=focused?.selectionStart, end=focused?.selectionEnd;
    const drafts=rows().filter(x=>!x.file),done=rows().filter(x=>x.file);
    const list=tab==='library'?drafts:done;
    root.innerHTML='<div class="cs-bar">'+[['edit','创作'],...(db.videoPlans?[['plan','短片方案']]:[]),['board','标杆拆解'],['film','简单成片'],['library','稿件与任务 '+drafts.length],['gallery','成品 '+done.length],['assets','项目素材']].filter(([v])=>!window.Geo5||shortcuts.includes(v)).map(([v,t])=>action('Tab',v==='edit'?'分镜与片段':t,v,v===tab)).join('')+
      (window.Geo5&&['copy','image'].includes(section)?action('New','＋ 新建'+titles[section],section):'')+
      (window.Geo5&&section==='library'?'<button data-go5="form:publish">登记上线</button><button data-go5="form:metric">创意表现</button><button data-go5="strategy">上线记录</button>':'')+
      (window.Geo5&&section==='video'?'<button data-go5="form:shot">分镜核验</button>':'')+action('Reload','刷新')+'</div><div role="status" class="cs-message">'+esc(message)+'</div>'+
      (tab==='plan'?vp.screen():tab==='film'?film.editor():tab==='board'?(db.videoPlans?'<div class="vp-tools">'+action('PRefs','标杆库与登记')+'</div>':'')+film.board():tab==='edit'?editor():tab==='assets'?assets():list.length?gallery(list):card(tab==='gallery'?'还没有图片或视频成品':'还没有稿件',note('可以自己填写，或让工作台根据资料起草。')+action('Tab','开始创作','edit',true)));
    if(tab==='plan')vp.bind();
    film.showBrief(root,form.web);
    if(working)root.querySelectorAll('input,textarea,select,button').forEach(b=>b.disabled=true);
    if(tab==='edit'&&(busy(form)||form.status==='done'))root.querySelectorAll('[data-cite]').forEach(b=>b.disabled=true);
    if(top&&visible())$('st-scroll').scrollTop=0;
    else if(focused?.dataset.vp){
      const el=root.querySelector('[data-vp="'+focused.dataset.vp+'"][data-scope="'+focused.dataset.scope+'"]');
      el?.focus({preventScroll:true});
      if(el&&cursor!=null)el.setSelectionRange(cursor,end);
    }else if(focused?.dataset.cs){
      const el=root.querySelector('[data-cs="'+focused.dataset.cs+'"]');
      el?.focus({preventScroll:true});
      if(el&&cursor!=null)el.setSelectionRange(cursor,end);
    }
  }
  function ask(kind){
    if($('btn-send').disabled)throw Error('请等当前对话结束');
    const input=$('input');
    const extra=form.fromPlan?'':film.prompt();
    const body=withoutLast(form.prompt,form.addition);
    const info=[form.title,body,form.note,form.keep?'必须保留 · '+form.keep:'',form.vary?'允许变化 · '+form.vary:'',body.includes(extra)?'':extra].filter(Boolean).join('\n');
    const source=form.refs.map(k=>db.sources[k]?k+' '+db.sources[k].title:(entry(form.id||form.parent)?.refs||[]).find(r=>r.code===k)?.url).filter(Boolean);
    const text='根据当前委托起草'+titles[kind]+(media(kind)?'提示词':'')+'，在内容生产中另存一份可编辑草稿。'+
      (kind==='video'?'时长 '+form.duration+' 秒，画幅 '+form.ratio+'。':'')+
      (form.web?'可联网检索并打开公开网页核实。':'本次不要联网。')+
      '注明实际用到的来源，缺失信息放在待核事项。'+(source.length?'\n优先核对：'+source.join('、'):'')+
      (info?'\n创作要求或原稿：\n'+info:'\n创作要求：');
    transfer={stage:stage().id,kind,web:!!form.web,parent:form.id||form.parent};
    if(kind===form.kind){
      if(form.shotIndex!=null){
        transfer.parent=form.parent;
        for(const k of ['shotIndex','scriptVersion','frameRole'])transfer[k]=form[k];
      }
      for(const k of frameKeys)transfer[k]=form[k];
      if(kind==='script')transfer.subject=form.subject||'';
      if(kind==='copy')transfer.pictures=[...form.pictures];
      if(media(kind))for(const k of ['ref','model','duration','ratio','resolution','size'])transfer[k]=form[k];
    }
    chip.textContent=titles[kind]+' · '+(form.web?'可检索':'不联网')+(transfer.ref||transfer.subject?' · 已选参考图':transfer.pictures?.length?' · 配图 '+transfer.pictures.length+' 张':'')+'  ×';
    chip.title='取消本次创作参数，保留输入的文字';
    chip.hidden=false;
    input.value=[withoutLast(input.value,lastRequest),text].filter(Boolean).join('\n');lastRequest=text.trim();
    leave();input.focus();input.setSelectionRange(input.value.length,input.value.length);
  }
  function hasUnsavedContent(){
    return dirty||frameDesk.pending()||vp.hasChanges();
  }
  function canLeave(){
    return !hasUnsavedContent()||confirm('有未保存的稿件、选图或短片修改，确认放弃并离开？');
  }
  window.addEventListener('beforeunload',e=>{
    if(hasUnsavedContent()){e.preventDefault();e.returnValue='';}
  });
  function abandon(){return !dirty||confirm('当前内容还没保存，放弃修改并切换？');}
  function bind(id){
    form.ref=id;
    if(!id)form.ref2=form.ref3=form.endRef='';
    if(form.kind==='image')form.model=db.models.find(m=>m.kind==='image'&&(id?m.input:m.default)).id;
    defaults();dirty=true;draw();
  }
  root.addEventListener('input',e=>{
    const el=e.target,key=el.dataset.cs;
    if(el.dataset.f&&el.tagName!=='SELECT'&&el.type!=='checkbox')return film.onInput(el,form);
    if(!key||el.tagName==='SELECT')return;
    form[key]=el.type==='checkbox'?el.checked:el.value;
    if(key!=='web')dirty=true;
    if(key!=='prompt'||!media(form.kind))return;
    const box=root.querySelector('.cs-mentions'),match=el.value.slice(0,el.selectionStart).match(/@([^@\n]{0,40})$/);
    box.hidden=!match;
    if(match){
      const options=usable().filter(x=>x.title.includes(match[1]));
      box.dataset.start=match.index;box.dataset.end=el.selectionStart;
      box.innerHTML=options.slice(0,8).map(x=>action('Mention',x.title,x.id)).join('')||note('暂无匹配的参考图');
    }
  });
  root.addEventListener('change',async e=>{
    const el0=e.target;
    if(el0.dataset.slot!=null){frameDesk.update(form,el0);draw();return;}
    if(el0.dataset.f&&(el0.tagName==='SELECT'||el0.type==='checkbox')){
      return film.onInput(el0,form);
    }
    if(el0.hasAttribute('data-upload')){
      const url=owner,files=[...el0.files];
      if(!files.length||working)return;
      working=true;clearTimeout(timer);seq++;message='正在上传…';draw();
      let error='';
      try{await ProjectFiles.upload(files);}catch(e){error=e.message;}
      if(url===owner){working=false;message='';await load(true);if(error){message=error;draw(true);}}
      return;
    }
    if(el0.dataset.pic){
      const set=new Set(form.pictures);
      if(el0.checked)set.add(el0.dataset.pic);else set.delete(el0.dataset.pic);
      if(set.size>12){el0.checked=false;alert('每份图文最多 12 张图片');return;}
      form.pictures=[...set];dirty=true;
      root.querySelector('.cs-illustrate b').textContent='配图 · 已选 '+set.size+' 张';return;
    }
    const el=e.target,k=el.dataset.cs;
    if(el.dataset.cite){
      const set=new Set(form.refs);
      if(el.checked)set.add(el.dataset.cite);else set.delete(el.dataset.cite);
      form.refs=[...set];dirty=true;draw();return;
    }
    if(!k||el.tagName!=='SELECT')return;
    if(k==='ref')return bind(el.value);
    form[k]=k==='duration'?Number(el.value):el.value;
    if(k==='model'&&!spec().input)form.ref=form.ref2=form.ref3=form.endRef='';
    if(k==='subject'&&!form.subject)form.ref2=form.ref3='';
    if(k==='ref2'&&!form.ref2)form.ref3='';
    dirty=true;defaults();draw();
  });
  async function act(a,k){
    if(working)return;
    message='';
    if(a.startsWith('P'))return vp.handle(a.slice(1),k);
    if(a==='KJump'){root.querySelector('[data-kf="'+k+'"]')?.scrollIntoView({block:'start',behavior:'smooth'});return;}
    if(a.startsWith('K')){
      await frameDesk.handle(a,k,form);
      if(a==='KSave'){draw();root.querySelector('[data-kf="'+k+'"]')?.scrollIntoView({block:'nearest'});}
      return;
    }
    if(a.startsWith('F'))return film.handle(a.slice(1),k,form);
    if(a==='Make'){
      if(form.id===k&&frameDesk.hasChanges(form))throw Error('请先确认或撤销本镜选图');
      if(form.id===k&&dirty)throw Error('请先保存稿件再制作成片');
      return film.setup(entry(k)||db.uploads.find(x=>x.id===k));
    }
    if(a==='Reload'){if(dirty&&form.id){if(!abandon())return;dirty=false;}return load(true);}
    if(a==='Tab'){
      if(k==='plan')return vp.handle('Home');
      tab=k;
      if(tab==='edit'&&!dirty&&entry(form.id))edit(entry(form.id));
      draw(true);return;
    }
    if(a==='Open'||a==='New'||a==='Image'||a==='Video'){
      if(a==='New'&&form.kind===k&&!form.id&&!dirty&&tab==='edit')return;
      if(!abandon())return;
      if(a==='Open')edit(entry(k));
      else if(a==='New')edit({kind:k});
      else {edit({kind:a.toLowerCase(),parent:entry(k)?.id,refs:entry(k)?.refs});bind(k);}
      draw(true);return;
    }
    if(a==='Random'||a==='Clear'){
      const n=a==='Random'?Number(root.querySelector('[data-count]').value):0,list=images();
      if(a==='Random'&&(!Number.isInteger(n)||n<1||n>Math.min(list.length,12)))throw Error('请填写 1 到 '+Math.min(list.length,12)+' 之间的数量');
      form.pictures=Array.from({length:n},()=>list.splice(Math.floor(Math.random()*list.length),1)[0].id);
      dirty=true;draw();return;
    }
    if(a==='Generate'){
      if(dirty||!form.id){
        if(!form.prompt.trim()){if(!abandon())return;edit({kind:'image'});draw(true);return;}
        await act('Save','');
      }
      if(!form.id||form.kind!=='copy')return;
      edit({kind:'image',parent:form.id,refs:form.refs,title:form.title.slice(0,70)+' · 配图',
            prompt:'根据以下内容设计一张配图，主体清晰，构图简洁，不额外添加文字。'+form.prompt.slice(0,1200)});
      dirty=true;draw(true);return;
    }
    if(a==='Use'){
      const image=form.id,parent=entry(form.parent);
      if(!parent||parent.pictures.length>=12)throw Error('请打开原稿核对配图数量');
      edit(parent);form.pictures=[...new Set([...form.pictures,image])];dirty=true;draw(true);return;
    }
    if(a==='Ask'||a==='Adapt')return ask(a==='Adapt'?'script':form.kind);
    if(a==='Mention'){
      const box=root.querySelector('.cs-mentions');
      form.prompt=form.prompt.slice(0,+box.dataset.start)+'@'+images().find(x=>x.id===k).title+' '+form.prompt.slice(+box.dataset.end);
      bind(k);return;
    }
    if(a==='Copy'){
      const parent=form.shotIndex!=null?form.parent:form.id;
      edit({...form,id:'',version:'',parent,planId:'',shotId:'',planRev:'',frames:undefined,title:form.title.slice(0,74)+' · 新版',file:'',status:'draft'});
      dirty=true;draw(true);return;
    }
    if(a==='Idea'){
      if((form.id||dirty)&&!abandon())return;
      edit({kind:form.kind,title:k.slice(0,80),note:k.slice(0,600)});dirty=true;draw(true);return;
    }
    if(a==='Shot'){
      const pick=form.frames?.[k];
      const r=form.scenes[k],secs=+(r.end_sec-r.start_sec).toFixed(3);
      edit({kind:'video',shotIndex:+k,scriptVersion:form.version,ref:pick?pick.start||pick.ref:form.subject||'',endRef:pick?.end||'',keep:form.keep,vary:form.vary,title:form.title.slice(0,68)+' · 镜头 '+(+k+1),parent:form.id,refs:form.refs,
        duration:[5,8,10,15].find(d=>d>=secs)||15,ratio:'9:16',prompt:r.visual+(r.voiceover?'。口播：'+r.voiceover:''),
        note:'原分镜 '+secs+' 秒。'+(r.subtitle?'字幕：'+r.subtitle:'')});
      dirty=true;draw(true);return;
    }
    if(!['Save','Delete','Run'].includes(a))return;
    if(a==='Delete'&&!confirm('删除「'+form.title+'」及其成品？此操作无法撤销。'))return;
    const resetting=a==='Save'&&form.kind==='script'&&Object.keys(form.frames||{}).length&&
      ['prompt','subject',...frameKeys].some(k=>(form[k]||'')!==(entry(form.id)[k]||''));
    if(resetting&&!confirm('修改脚本或主体要求后需重新选择各镜头画面，原有成品会保留。继续保存？'))return;
    const inputIds=[form.ref,form.ref2,form.ref3,form.endRef].filter(Boolean);
    if(a==='Run'){
      if(spec().input==='required'&&!form.ref)throw Error('请先选择参考图');
      if(!form.prompt.trim())throw Error('请填写生成提示词');
      const files=inputIds.map((id,i)=>{
        const x=usable().find(t=>t.id===id);
        if(!x)throw Error('参考图已移除，请重新选择');
        return (form.kind==='video'?['首帧','尾帧']:['主体',form.role2,form.role3])[i]+' · '+x.title+(x.preview?'（项目原图）':'');
      });
      if(!confirm('确认生成一项'+titles[form.kind]+'？\n'+spec().label+' · '+(form.kind==='video'?form.duration+' 秒 · '+form.resolution:spec().input?'多图编辑':form.size)+
          '\n预估 '+money(price())+'，以实际账单为准。'+(files.length?'\n将按顺序发送至媒体模型，请确认已获授权。\n'+files.join('\n'):'')+
          (form.status==='failed'?'\n上次请求可能已计费，请先核对账单。':'')))return;
    }
    working=true;clearTimeout(timer);
    const n=++seq,url=owner;
    draw();
    try{
      if(a==='Delete'){
        await request(url,{action:'delete',id:form.id,version:form.version});
        if(n!==seq)return;
        edit({kind:form.kind});tab='library';message='已删除';
      }else{
        const cost=price();
        if(dirty||!form.id||a==='Save'){
          const fields=[...frameKeys,'planId','shotId','planRev','frameRole','id','parent','shotIndex','scriptVersion','subject','version','title','prompt','note','pictures','kind','model','refs','ref','negative','duration','ratio','resolution','size'];
          const result=await request(url,{action:'save',resetFrames:!!resetting,...Object.fromEntries(fields.map(k=>[k,form[k]]))});
          if(n!==seq)return;
          edit(result.item);message='草稿已保存';
        }
        if(a==='Run'){
          const result=await request(url,{action:'run',request:crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-'),id:form.id,version:form.version,confirmedCost:cost,confirmedInputs:inputIds,confirmedUpload:refImage()?.preview?form.ref:''});
          if(n!==seq)return;
          edit(result.item);message='已排队，完成后可在成品中查看。';
        }
      }
    }finally{
      if(n===seq){
        working=false;
        const info=message;
        await load(true);
        if(owner===url&&info&&!message){message=info;draw();}
      }
    }
  }
  root.addEventListener('click',e=>{
    if(dirty&&tab==='edit'&&e.target.closest('a[href*="/zip?"]')){
      e.preventDefault();message='请先保存修改，再下载最新交接包。';draw(true);return;
    }
    const b=e.target.closest('[data-act^="cs"]');
    if(!b)return;
    e.stopPropagation();
    act(b.dataset.act.slice(2),b.dataset.key).catch(err=>{message=err.message;draw(true);});
  });
  return {section:()=>destination||root.dataset.section,navigate(k){
    if(working||dirty&&form.kind!==k&&['copy','image','video','script'].includes(k)&&!abandon())return false;
    destination=k;return true;
  },mount,reset,topic:x=>{topic=x;},canLeave,take(){const value=transfer;clearTransfer();return value;},open(id){if(owner===path('content')&&!abandon())return false;target=id;return true;}};
};
