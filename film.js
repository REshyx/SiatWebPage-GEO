// Creative brief, optional reference analysis and a shot list share one stage context.
window.FilmDesk=({esc,tag,note,card,action,db,stage,path,src,media,request,upload,changeTab,refresh,ask,insert,redraw})=>{
  const dimensions={
    camera:['镜头语言','围绕主体从整体到细节安排景别和机位，说明每镜如何运动。','例如，低机位特写，缓慢推近，再切到使用动作。'],
    rhythm:['节奏逻辑','按需求分配各段时长，开头迅速切入，重点处留出观察时间。','例如，开头 2 秒抓住注意力，中间放慢，结尾停留。'],
    story:['叙事结构','先提出具体需求，再演示解决方法，最后回到实际结果。','例如，先抛问题，再演示解决办法，最后给出结果。'],
    light:['构图光色','突出主体，交代主体位置、留白、主光方向和色调。','例如，偏右构图，左侧留白，柔和自然光。'],
    tone:['口播语气','像向朋友讲解一样，多用简短自然的句子。','例如，像朋友讲解，短句，不夸大。'],
    captions:['字幕风格','每屏一句短语，底部居中，避开主体和画面文字。','例如，下方居中，每次只强调一个短语。']
  };
  let brief,movie,bench,pending='',epoch=0;
  const jobs=()=>db()?.films||[], job=id=>jobs().find(j=>j.id===id);
  const active=j=>['queued','running'].includes(j?.status);
  const finished=op=>jobs().filter(j=>j.op===op&&j.status==='done');
  const catalog=()=>[...(db()?.uploads||[]),...(db()?.items||[]).filter(x=>x.file)];
  const assets=()=>catalog().filter(x=>!x.preview||/\.(jpg|jpeg|png|webp|gif|bmp|mp4|mov|webm)$/i.test(x.title));
  const asset=id=>assets().find(x=>x.id===id);
  const videos=()=>assets().filter(x=>x.kind==='video');
  const records=()=>jobs().filter(x=>x.status==='done'&&['cut','analyze'].includes(x.op));
  const url=(id,f)=>path('content/film/'+id+'/'+f);
  const row=(line='',asset='',seconds=4)=>({seconds,asset,voiceover:line,subtitle:line,offset:0,visual:''});
  const time=t=>new Date(t).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'});
  function reset(){
    epoch++;pending='';
    brief={product:'',goal:'',reference:'',selected:{},values:{},manual:{},open:false};
    movie={title:'',parent:'',voice:'anna',speed:1,ratio:'9:16',mode:'tts',burn:true,pace:false,scenes:[row()]};
    bench={source:'',selected:'',visual:true,transcribe:true};
  }
  reset();
  const input=(id,val,placeholder='',max=180,type='text')=>'<input data-f="'+id+'" value="'+esc(val)+'" type="'+type+'" maxlength="'+max+'" placeholder="'+esc(placeholder)+'"'+(type==='number'?' min="0.2" max="180" step="0.01"':'')+'>';
  const area=(id,val,hint='',length=180)=>'<textarea data-f="'+id+'" maxlength="'+length+'" rows="2" placeholder="'+esc(hint)+'">'+esc(val||'')+'</textarea>';
  const options=(id,selected,list)=>'<select data-f="'+id+'">'+list.map(([v,n])=>'<option value="'+esc(v)+'" '+(String(v)===String(selected)?'selected':'')+'>'+esc(n)+'</option>').join('')+'</select>';
  const check=(id,on,label)=>'<label><input type="checkbox" data-f="'+id+'" '+(on?'checked':'')+'> '+esc(label)+'</label>';
  const group=(...items)=>'<div class="fm-group">'+items.join('')+'</div>';
  const field=(name,html)=>'<label>'+name+html+'</label>';
  const button=(key,title,k='',primary=false)=>action('F'+key,title,k,primary);
  const link=(href,name,file)=>'<a href="'+esc(href)+'" download="'+esc(file||'')+'">'+esc(name)+'</a>';
  const listLabel=j=>(j.op==='cut'?'切镜':'分析')+' · '+j.config.title+' · '+time(j.created);
  const titleFor=x=>(x.preview?'项目素材 · ':'成品 · ')+x.title;
  const refs=()=>records().map(j=>[j.id,listLabel(j)]);
  const defaultBrief=()=>brief.product.trim()||stage().brand;
  function extract(j,k){
    if(!j)return '';
    const shots=j.shots;
    if(k==='rhythm')return '共 '+shots.length+' 镜，依次为 '+shots.map(x=>x.seconds).join('、')+' 秒。参考时长比例，按目标片长和口播调整。';
    return j.recipe?.[k]||'';
  }
  const suggestion=k=>extract(job(brief.reference),k)||dimensions[k][1];
  function chooseRef(id){
    brief.reference=id;
    for(const k of Object.keys(dimensions)){
      if(!brief.manual[k])brief.values[k]=suggestion(k);
    }
  }
  const fieldsFor=kind=>({copy:['story','tone'],image:['light']})[kind]||Object.keys(dimensions);
  const labelFor=(kind,k)=>kind==='copy'&&k==='tone'?'文案语气':dimensions[k][0];
  function prompt(kind){
    const lines=fieldsFor(kind).filter(k=>brief.selected[k]&&brief.values[k]?.trim())
      .map(k=>labelFor(kind,k)+' · '+brief.values[k].trim());
    return ['主体 · '+defaultBrief(),brief.goal.trim()?'需求 · '+brief.goal.trim():'',
      ...(lines.length?['以下只借鉴表现手法，另写原创内容。以自己的产品与资料为准。',...lines]:[])].filter(Boolean).join('\n');
  }
  function briefBox(kind,existing,subject,extras){
    const j=job(brief.reference);
    const video=kind==='video'||kind==='script';
    const example=({copy:'例如，介绍手工陶杯的工艺和使用场景',image:'例如，自然光下的陶杯产品特写'})[kind]||'例如，15 秒讲清手作釉色的特点';
    const picks=fieldsFor(kind).filter(k=>brief.selected[k]);
    const controls=fieldsFor(kind).map(k=>'<label class="fm-pill">'+
        '<input type="checkbox" data-f="pick.'+k+'" '+(brief.selected[k]?'checked':'')+'>'+labelFor(kind,k)+'</label>').join('');
    const examples=picks.map(k=>{
      const origin=extract(j,k)?'标杆建议':'通用建议';
      return group('<b>'+labelFor(kind,k)+' · '+(brief.manual[k]?'自定义':origin)+'</b>',
        brief.manual[k]?button('Suggest','使用'+origin,k):'')+
        area('custom.'+k,brief.values[k],dimensions[k][2],1200);
    }).join('');
    return '<details class="st-card fm-brief" data-brief '+(!existing&&video||brief.open?'open':'')+'><summary>'+ (video?'创作需求':kind==='copy'?'辅助起草文案':'辅助编写图片提示词')+
      (picks.length?' · 已选 '+picks.length+' 项参考':'')+'</summary>'+
      '<div class="fm-pair">'+field('我们的产品或主体',input('b.product',defaultBrief(),'例如，一只青釉手工陶杯',100))+
      field('这次要做什么',input('b.goal',brief.goal,example,600))+'</div>'+
      (video||refs().length?'<div class="fm-ref">'+options('b.reference',brief.reference,[['','不使用标杆 · 自由创作'],...refs()])+
      (video?button('Board','拆解标杆视频'):'')+'</div>':'')+
      '<div class="fm-pills">'+controls+'</div>'+examples+
      (kind==='script'?extras:'')+
      '<details><summary>查看将追加的提示词</summary><div class="st-answer" data-prompt>'+esc(prompt(kind))+'</div></details>'+
      group(action('Ask',kind==='image'?'起草图片提示词':kind==='copy'?'起草文案':'在工作台起草','',true),kind==='script'?'':button('Insert',kind==='copy'?'填入文案区':'填入提示词'),
        check('web',false,'允许联网核实'))+
      note(video?'只追加已勾选的非空要求。切换标杆保留自定义内容。参考图只在确认生成时发给媒体模型。':'起草会把要求带到工作台，核对后再发送。')+'</details>';
  }
  function showBrief(el,web){
    const ctrl=el.querySelector('[data-f=web]');if(ctrl)ctrl.checked=!!web;
    const d=el.querySelector('[data-brief]');
    if(d)d.ontoggle=()=>{if(d.isConnected)brief.open=d.open;};
  }
  const track=(j)=>j?'<div class="fm-track" role="status">'+tag(j.step)+(j.error?' '+esc(j.error):'')+
    (j.notes?.length?note(j.notes.join('。')):'')+'</div>':'';
  const audio=(j,name)=>'<audio controls preload="metadata" src="'+url(j.id,name)+'"></audio>';
  function downloads(x){
    const j=job(x.job);
    if(!j)return '';
    return group(link(url(j.id,'mix.wav'),'下载音轨','音轨.wav'),j.subtitles?link(url(j.id,'captions.srt'),'下载字幕','字幕.srt'):'',
      button('Reuse','再做一版',j.id));
  }
  function board(){
    const history=records(),recent=jobs().find(j=>['cut','analyze'].includes(j.op));
    if(!bench.source)bench.source=videos()[0]?.id||'';
    const selected=job(bench.selected)||history[0];
    const base=selected?.op==='analyze'?job(selected.config.cut):selected;
    const paths=videos().map(x=>[x.id,titleFor(x)]);
    return '<div class="fm-layout"><aside>'+card('选择参考视频',
        note('可跳过这一步，直接在创作中填写产品和需求。')+
        (paths.length?options('a.source',bench.source,paths):note('请先上传一条视频。'))+
        group(upload(),paths.length?button('Cut','本地自动切镜','',true):'')+
        note('最长 180 秒，最多保留 12 镜。初次切镜与抽帧不调用外部模型。')+
        (pending?note(pending):track(recent))+
        (history.length?field('拆解记录',options('a.selected',selected.id,refs())):''))+
      (base?card('按需补充分析',note('所选拆解 · '+base.config.title)+
        check('a.visual',bench.visual,'分析画面、文字并归纳全片手法')+
        (base.info.audio?check('a.transcribe',bench.transcribe,'逐镜转写口播'):note('原片没有音轨'))+
        button('Analyze','预估并分析',base.id,true)+note('分析前会列明发送的关键帧、音轨和费用。结果供核对。')):'')+
      '</aside><div>'+(selected?
      card(selected.config.title,group(tag(selected.shots.length+' 镜'),tag(selected.info.duration+' 秒'),
        db().videoPlans?action('PFromJob','带入短片方案',selected.id,true):'',button('Apply','选择要借鉴的手法 →',selected.id),link(url(selected.id,'recipe'),'下载拆解包'))+
        (selected.recipe?'<details><summary>全片手法 · 新片建议</summary>'+Object.entries(dimensions)
          .map(([k,[name]])=>extract(selected,k)?'<p><b>'+name+'</b>　'+esc(extract(selected,k))+'</p>':'').join('')+'</details>':'')+
        (selected.shots.some(x=>x.speech)?button('Original','用原声和转写做字幕片',selected.id):'')+
        '<details><summary>调整切点</summary>'+field('以秒为单位，逗号分隔，留空则合并为一镜',input('a.points',bench.points??selected.shots.slice(1).map(x=>x.start).join(', ')))+
        button('Recut','按这些切点重新抽帧',base.id)+'</details>'+
        note('每镜展示前、中、后三帧。全片建议用于新片创作。镜头运动和叙事功能是推测，画面文字与转写需核对。')+
        selected.shots.map((x,i)=>'<section class="st-line"><b>镜头 '+(i+1)+'　'+x.start+' – '+x.end+' 秒</b> '+tag(x.seconds+' 秒')+
        '<img loading="lazy" alt="第 '+(i+1)+' 镜代表帧" class="fm-strip" src="'+url(base.id,i+'.jpg')+'">'+
        [['景别与运镜',[x.shot,x.move,x.action]],['构图与光色',[x.composition,x.light]],['叙事与话术',[x.beat,x.sound]],['字幕',[x.template,x.screen]],['语音转写',[x.speech]]]
          .map(([title,parts])=>parts.some(Boolean)?'<p><b>'+title+'</b>　'+esc(parts.filter(Boolean).join(' · '))+'</p>':'').join('')+'</section>').join('')):
      card('提取可选的创作参考',note('切镜后可以只借用时间节奏，也可以分析画面与口播。原片不会自动成为新片素材。')+button('Return','先写创作需求')))+
      '</div></div>';
  }
  function loadParent(key){
    const x=db().items.find(t=>t.id===key);
    movie.mode="tts";movie.parent=key;movie.version=x?.version;movie.title=x?.title||'';
    if(!x){movie.scenes=[row()];return;}
    if(x.kind==='script'){
      movie.scenes=x.scenes.map((s,i)=>{
        const pick=x.frames?.[i];
        const clip=pick?asset(pick.clip):videos().find(v=>v.parent===x.id&&v.scriptVersion===x.version&&v.shotIndex===i);
        return {...row(s.voiceover,clip?.id||pick?.start||pick?.ref||x.subject||'',+(s.end_sec-s.start_sec).toFixed(3)),visual:s.visual,subtitle:s.subtitle};
      });
    }else{
      const parts=x.prompt.split(/(?<=[。？！!?])|\n+/).map(t=>t.trim()).filter(Boolean);
      const n=Math.max(x.pictures?.length||0,Math.min(12,parts.length));
      movie.scenes=Array.from({length:n},(_,i)=>row(parts.slice(Math.round(i*parts.length/n),Math.round((i+1)*parts.length/n)).join(''),x.pictures?.[i%x.pictures.length]||''));
    }
  }
  function setup(x){
    if(['copy','script'].includes(x.kind))loadParent(x.id);
    else {
      movie.parent='';movie.title=x.title.slice(0,80);
      movie.scenes=[row('',x.id,Math.min(180,x.duration||5))];
      movie.mode=x.kind==='video'?'original':'tts';
    }
    changeTab('film');
  }
  function shot(sc,i){
    const a=asset(sc.asset), prefix='sc.'+i+'.';
    return '<section class="st-line fm-scene"><div>'+
      group('<b>镜头 '+(i+1)+'</b>',movie.scenes.length>1?button('Remove','移除',i):'')+
      (a?(a.kind==='image'?'<img alt="本镜画面" src="'+src(a)+'">':'<video controls playsinline preload="metadata" src="'+src(a)+'"></video>'):'')+
      '</div><div>'+(sc.visual?note(sc.visual):'')+field('画面',options(prefix+'asset',a?.id||'',[['','选择图片或视频'],...assets().map(x=>[x.id,titleFor(x)])]))+
      (movie.mode==='tts'?field('口播',area(prefix+'voiceover',sc.voiceover,'留空则本镜无旁白')):'')+
      field('字幕',input(prefix+'subtitle',sc.subtitle,'留空不显示'))+
      group(movie.mode==='tts'?button('Match','字幕同口播',i):'',
          movie.mode!=='tts'||movie.pace||!sc.voiceover?field('时长（秒）',input(prefix+'seconds',sc.seconds,'',0,'number')):note('时长跟随配音'))+'</div></section>';
  }
  function editor(){
    const recent=jobs().find(j=>['render','preview'].includes(j.op));
    const preview=finished('preview')[0],result=finished('render')[0];
    const item=db().items.find(x=>x.id===result?.output);
    const parent=db().items.filter(x=>['script','copy'].includes(x.kind)).map(x=>[x.id,(x.kind==='script'?'分镜 · ':'图文 · ')+x.title]);
    return '<div class="fm-layout"><div>'+card('简单成片',
      field('选一份已有内容，或手动填入镜头',options('m.parent',movie.parent,[['','手动填写'],...parent]))+
      field('片名',input('m.title',movie.title,'给短片起名',80))+
      '<div class="fm-pair">'+field('画幅',options('m.ratio',movie.ratio,[['9:16','竖屏 9:16'],['16:9','横屏 16:9'],['1:1','方形 1:1']]))+
      field('声音',options('m.mode',movie.mode,[['tts','新配音 · 替换原声'],['original','保留视频原声'],['mute','静音']]))+'</div>'+
      (movie.mode==='tts'?'<div class="fm-pair">'+field('音色',options('m.voice',movie.voice,Object.entries(db().voices)))+
          field('语速',options('m.speed',movie.speed,[[.85,'舒缓 0.85×'],[1,'自然 1×'],[1.15,'明快 1.15×']]))+'</div>'+
          check('m.pace',movie.pace,'保留计划时长，口播更长则自动延长'):'')+
      check('m.burn',movie.burn,'把字幕压到画面中，同时保留 SRT 文件')+
      (movie.mode==='original'?note('原视频已有字幕时，建议关闭压字幕，避免文字重叠。'):'')+
      note('按镜头顺序合成，短片段停留末帧，长片段截到本镜时长。画幅不同会保留画面并虚化填边。')+
      group(upload(),movie.scenes.length<12?button('Add','＋ 添加镜头'):'')+
      movie.scenes.map(shot).join('')+
      group(movie.mode==='tts'?button('Preview','试听第一段口播'):'',button('Render','预估并合成','',true))+
      note('上限 12 镜、180 秒。合成本身不收取模型费用。'))+
      '</div><aside>'+card('制作结果',(pending?note(pending):track(recent))+
      (!recent?note('选好画面和声音后，在这里试听或播放成片。'):'')+
      (preview?'<h3>最近试听</h3>'+audio(preview,'preview.wav')+note(preview.config.scenes[0].voiceover):'')+
      (item?'<h3>'+esc(item.title)+'</h3><video playsinline controls preload="metadata" src="'+src(item)+'"></video>'+
      note(item.duration+' 秒 · '+item.ratio+' · '+time(item.created))+group(link(src(item),'下载成片',item.title+'.mp4'),
        link(path('content/'+item.id+'/zip'),'交接包'))+downloads(item):'')+
      button('Gallery','查看全部成品'))+'</aside></div>';
  }

  function onInput(el,form){
    const id=el.dataset.f;
    if(!id)return;
    const [part,k,field]=id.split('.');
    const val=el.type==='checkbox'?el.checked:el.value;
    if(part==='web')form.web=val;
    if(part==='custom'){
      brief.values[k]=val;brief.manual[k]=true;
      const header=el.previousElementSibling;
      if(header&&!header.querySelector('button'))header.innerHTML='<b>'+labelFor(form.kind,k)+' · 自定义</b>'+
        button('Suggest','使用'+(extract(job(brief.reference),k)?'标杆建议':'通用建议'),k);
    }
    if(part==='pick'){
      brief.selected[k]=val;
      if(val&&!brief.manual[k])brief.values[k]=suggestion(k);
    }
    if(part==='b'){
      if(k==='reference')chooseRef(val);
      else brief[k]=val;
    }
    if(part==='a'){
      bench[k]=val;
      if(k==='selected')delete bench.points;
    }
    if(part==='m'){
      if(k==='parent')loadParent(val);
      else movie[k]=k==='speed'?Number(val):val;
    }
    if(part==='sc'){
      const sc=movie.scenes[k];
      if(field==='asset')sc.offset=0;
      sc[field]=field==='seconds'?Number(val):val;
    }
    if(el.tagName==='SELECT'||el.type==='checkbox'){
      if(el.closest('[data-brief]'))brief.open=true;redraw();
    }else{
      const preview=document.querySelector('[data-prompt]');
      if(preview)preview.textContent=prompt(form.kind);
    }
  }
  async function launch(payload){
    if(pending)return;
    if(jobs().some(active))throw Error('当前委托还有任务进行中，请稍后再试。');
    const id=epoch,address=path('content/film');
    try{
      pending='核对素材与费用…';redraw();
      const {quote:q}=await request(address,{...payload,action:'quote'});
      if(epoch!==id||address!==path('content/film'))return;
      if(!['cut','sample'].includes(payload.op)&&!confirm(({review:'核对主体一致性',preview:'试听第一段口播',analyze:'补充标杆分析',render:'制作一条短片'})[payload.op]+
          '？\n'+q.scope+'。\n预估 ¥'+q.cost.toFixed(4)+' · '+q.calls+' 次模型请求，以实际账单为准。'+
          (q.calls?'\n请确认素材与语音文本已获授权。':'')))return;
      pending='正在提交…';
      const result=await request(address,{...payload,action:'start',confirm:q.key,
        request:crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')});
      if(epoch!==id)return;
      if(['cut','analyze'].includes(result.job.op)){
        bench.selected='';delete bench.points;
      }
      await refresh();
    }finally{
      if(id===epoch){pending='';redraw();}
    }
  }
  async function handle(a,k,form){
    if(a==='Board')return changeTab('board');
    if(a==='Gallery')return changeTab('gallery');
    if(a==='Return'){brief.open=true;return changeTab('edit');}
    if(a==='Apply'){
      chooseRef(k);brief.open=true;return changeTab('edit');
    }
    if(a==='Suggest'){
      brief.manual[k]=false;brief.values[k]=suggestion(k);return redraw();
    }
    if(a==='Insert')return insert(prompt(form.kind));

    if(a==='Reuse'){
      movie=JSON.parse(JSON.stringify(job(k).config));
      if(movie.parent&&!db().items.some(x=>x.id===movie.parent&&x.version===movie.version))movie.parent='';
      return changeTab('film');
    }
    if(a==='Original'){
      const selected=job(k);
      movie.parent='';movie.title=('字幕版 · '+selected.config.title).slice(0,80);
      movie.mode='original';movie.burn=!selected.shots.some(sc=>sc.screen&&sc.screen!=='待核');
      movie.ratio=selected.info.width>selected.info.height?'16:9':selected.info.height>selected.info.width?'9:16':'1:1';
      movie.scenes=selected.shots.map(sc=>({...row('',selected.config.source,sc.seconds),offset:sc.start,subtitle:sc.speech||''}));
      return changeTab('film');
    }
    if(a==='Cut')return launch({op:'cut',source:bench.source});
    if(a==='Recut'){
      const base=job(k);
      const values=bench.points??base.shots.slice(1).map(sc=>sc.start).join(',');
      return launch({op:'cut',source:base.config.source,points:values.trim()?values.trim().split(/[，,\s]+/).map(Number):[]});
    }
    if(a==='Analyze')return launch({op:'analyze',cut:k,visual:bench.visual,transcribe:bench.transcribe});
    if(a==='Preview'||a==='Render')return launch({...movie,op:a==='Render'?'render':'preview'});
    if(a==='Add')movie.scenes.push(row());
    if(a==='Remove')movie.scenes.splice(+k,1);
    if(a==='Match')movie.scenes[k].subtitle=movie.scenes[k].voiceover;
    redraw();
  }
  return {chooseSource(key,id){bench.source=key||'';bench.selected=id||'';delete bench.points;},reset,launch,url,setup,handle,onInput,briefBox,showBrief,board,editor,downloads,prompt,
    live:()=>jobs().some(active),hasBrief:()=>brief.goal||brief.product||Object.values(brief.selected).some(Boolean)};
};
