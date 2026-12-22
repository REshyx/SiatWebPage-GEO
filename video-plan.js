// One plan belongs to the active commission. Assets remain in the project library.
window.VideoPlan=({root,db,stage,esc,tag,card,note,action,path,request,src,film,upload,
                   jump,draw,load,compose,assistant,message})=>{
  const uuid=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
  const steps=['需求与依据','选标杆','分镜制作','审片与交付'];
  const methods={camera:'镜头语言',rhythm:'节奏逻辑',story:'叙事结构',light:'构图光色',tone:'口播语气',captions:'字幕风格'};
  const roles=['角度','细节','道具','场景','授权人物','风格'];
  const button=(a,t,k='',primary=false)=>action('P'+a,t,k,primary);
  const row=(...x)=>'<div class="st-row">'+x.join('')+'</div>';
  const pair=(...x)=>'<div class="cs-pair">'+x.join('')+'</div>';
  const money=n=>'¥'+n.toFixed(2);
  const list=()=>db()?.plans||[];
  const jobs=()=>db()?.films||[];
  const job=id=>jobs().find(x=>x.id===id);
  const assets=()=>[...db().uploads,...db().items.filter(x=>x.file)];
  const asset=id=>assets().find(x=>x.id===id);
  const images=()=>assets().filter(x=>x.kind==='image'&&(!x.preview||/\.(jpe?g|png|webp)$/i.test(x.title)));
  const videos=()=>assets().filter(x=>x.kind==='video');
  const item=id=>db().items.find(x=>x.id===id);
  const plansUrl=()=>path('content/plans');
  const active=x=>['queued','running'].includes(x.status);
  const sec=n=>+Number(n).toFixed(3);
  const size=()=>sec(plan.shots.reduce((t,x)=>t+Number(x.seconds||0),0));
  const cleanShot=()=>({id:uuid(),visual:'',voiceover:'',subtitle:'',seconds:5,offset:0,segments:[],methods:[],refs:[],
    adaptation:'',fact:'',ref:'',ref2:'',ref3:'',role2:'细节',role3:'场景',start:'',end:'',clip:'',approved:false});
  const empty=()=>({title:'',product:stage().brand||'',audience:'',goal:(stage().goal||'').slice(0,600),platform:'',cta:'',keep:'',vary:'',avoid:'',
    note:'',origin:'',job:'',methods:[],guidance:{},refs:[],evidence:{},shots:[cleanShot()],ratio:'9:16',mode:'mute',
    speed:1,voice:'anna',burn:true,pace:true});
  let plan,idx,step,dirty,busy,serial=0,refs,record,base,change,baseline,problem,recordDirty;
  const sc=()=>plan.shots[idx];
  const source=()=>job(plan.job);
  function reset(){
    serial++;plan=base=record=baseline=null;refs=[];idx=step=0;problem=[];change='';
    dirty=busy=recordDirty=false;
  }
  reset();
  const setPlan=x=>{plan=x;base=structuredClone(x);idx=Math.min(idx,x.shots.length-1);problem=[];dirty=false;change='';};
  const hasChanges=()=>dirty||recordDirty;
  const canLeave=()=>!hasChanges()||confirm('有未保存的短片修改，确认放弃？');
  const pending=()=>jobs().some(j=>j.config.planId===plan?.id&&plan?.id&&active(j));
  const locked=()=>plan.frozen||pending();
  const matchPlan=x=>x.planId||x.settings?.planId;
  const family=()=>list().filter(x=>x.family===plan.family);
  const selected=()=>source()?.shots||[];
  const opt=(value,list)=>list.map(v=>{
    const [k,t]=Array.isArray(v)?v:[v,v];
    return '<option value="'+esc(k)+'" '+(String(value)===String(k)?'selected':'')+'>'+esc(t)+'</option>';
  }).join('');
  const input=(obj,k,t,max=180,kind='text')=>{
    const prop='data-vp="'+k+'" data-scope="'+(obj===record?'r':obj===sc()?'s':obj===plan.guidance?'g':'p')+'"';
    const v=obj[k]??'';
    const el=Array.isArray(kind)?'<select '+prop+'>'+opt(v,kind)+'</select>':
      kind==='area'?'<textarea '+prop+' rows="2" maxlength="'+max+'">'+esc(v)+'</textarea>':
      kind==='check'?'<input '+prop+' type="checkbox" '+(v?'checked':'')+'>':
      '<input '+prop+' type="'+kind+'" '+(kind==='number'?'min="0" step="0.001"':'maxlength="'+max+'"')+' value="'+esc(v)+'">';
    return '<label'+(kind==='check'?' class="vp-check"':'')+'>'+(kind==='check'?el+esc(t):esc(t)+el)+'</label>';
  };
  const field=(k,t,max,kind)=>input(plan,k,t,max,kind);
  const slot=(k,t,max,kind)=>input(sc(),k,t,max,kind);
  const sel=(k,t,opts)=>slot(k,t,0,opts);
  const check=(k,v,title,yes)=>'<label class="vp-check"><input type="checkbox" data-vp-list="'+k+'" value="'+esc(v)+'" '+(yes?'checked':'')+'>'+esc(title)+'</label>';
  const options=(arr,none)=>[['',none],...arr.map(x=>[x.id,x.title])];
  const media=(key,role='')=>{
    const x=asset(key);
    return !x?'':x.kind==='video'?'<video data-vp-video="'+role+'" preload="metadata" controls playsinline src="'+esc(src(x))+'"></video>':
      '<img class="vp-photo" alt="'+esc(x.title)+'" loading="lazy" src="'+esc(src(x))+'">';
  };
  const allSources=()=>({...db().sources,...Object.fromEntries(Object.entries(plan.evidence||{}).filter(([k])=>/^[SF]/.test(k))),...Object.fromEntries((item(plan.script)?.refs||[]).filter(x=>/^[SF]/.test(x.code)).map(x=>[x.code,x]))});
  const flags=x=>[x.clip||x.start?x.approved?'已确认':'待确认':'待选画面',x.methods.length?x.methods.length+' 项手法':'自主设计'].join(' · ');
  function brief(){
    const evidence=allSources();
    const docs=Object.entries(evidence).sort(([a],[b])=>Number(plan.refs.includes(b))-Number(plan.refs.includes(a)));
    return [card('这条视频要回答什么？',
      pair(field('title','片名',80),field('product','产品或服务'))+
      field('goal','用户问题与创作目标',600,'area')+pair(field('audience','给谁看'),field('cta','期望观众下一步做什么',240))+
      pair(field('platform','目标平台',40),field('ratio','画幅',0,[['9:16','竖屏 9:16'],['16:9','横屏 16:9'],['1:1','方形 1:1']]))+
      field('keep','必须保留的外观与细节',400)+field('vary','允许改动',300)+field('avoid','禁用词与旧品牌 · 逗号分隔，逐镜检查',300)+
      field('note','制作备注与待核项',600,'area')+(plan.origin?note('选题来源 · '+esc(plan.origin)):'')+
      row(button('Seed','按目标铺三镜'),button('Ask','交给研究助手起草'))+
      note('可直接创作。三镜模板先安排问题、演示与收束，再按实际资料修改。助手仅预填需求，发送后可导入返回的分镜。'))+
      card('导入已有分镜',db().items.filter(x=>x.kind==='script').map(x=>row('<span>'+esc(x.title)+'</span>',button('Import','采用分镜',x.id))).join('')||note('暂无已保存分镜。')),
      card('可用依据 · '+plan.refs.length+' / 16',note('资料 D 和网页 F 需核对适用范围。原答 E 和摘要 S 仅作选题线索。')+
      '<div class="cs-sources">'+docs.map(([k,r])=>'<details><summary>'+esc(k+' · '+r.title)+(plan.refs.includes(k)?' ✓':'')+'</summary>'+
        GeoText.evidence(r.excerpt)+check('refs',k,'关联 '+k,plan.refs.includes(k))+'</details>').join('')+'</div>'+
      (!docs.length?note('可先从业务与资料授权产品说明，或从项目图开始。'):'')+
      plan.refs.filter(k=>!evidence[k]||plan.evidence[k]?.hash!==evidence[k].hash).map(k=>check('refs',k,k+' 已变化 · 取消后重选',true)).join(''))+
      card('项目素材',upload()+note('产品图、局部细节和场景可在每镜分别选用。')+
        '<div class="vp-thumbs">'+images().slice(0,6).map(x=>media(x.id)).join('')+'</div>')];
  }
  function ranks(){
    const terms=[plan.product,plan.audience,plan.goal,plan.platform].join(' ').toLowerCase();
    return refs.map(x=>{
      const tokens=[...new Set(x.tags.toLowerCase().split(/[\s，、,；;]+/).filter(t=>t&&terms.includes(t)))];
      const same=x.platform&&x.platform===plan.platform;
      return {x,tokens,same,score:tokens.length+(same?1:0)};
    }).sort((a,b)=>Number(!!b.x.pinned)-Number(!!a.x.pinned)||Number(!!b.x.asset)-Number(!!a.x.asset)||
      b.score-a.score||(b.x.percentile||0)-(a.x.percentile||0)||b.x.published.localeCompare(a.x.published)||b.x.updated.localeCompare(a.x.updated));
  }
  function refForm(){
    if(!record)return button('Register','＋ 登记标杆')+
      '<details><summary>批量导入网址 · CSV</summary>'+note('UTF-8，每次最多 100 条。前两列必填，重复时整批不导入。日期格式 YYYY-MM-DD。')+
      '<p>标题,网址,平台,作者,行业,类型,发布日期,统计日期,互动量,指标口径,数据出处,投流,标签,作品编号,备注,示例</p>'+
      '<input type="file" accept=".csv" data-vp-csv></details>';
    const f=(k,t,n=80,kind='text')=>input(record,k,t,n,kind);
    return f('title','标杆名称')+f('asset','已授权视频',0,options(videos(),'仅登记网址'))+
      (record.asset?f('allowed','已获本地分析授权',0,'check')+f('external','允许外发模型分析',0,'check')+f('reusable','另有成片素材使用授权',0,'check'):'')+
      f('url','作品网址 · 仅登记，不自动下载',1000)+pair(f('platform','平台',40),f('author','作者'))+
      pair(f('industry','行业'),f('format','内容类型'))+f('externalId','平台作品编号')+
      f('tags','适合的产品、场景或人群 · 逗号分隔',240)+
      pair(f('published','发布日期',32,'date'),f('observed','统计日期',32,'date'))+
      f('interactions','互动量 · 未知留空',0,'number')+f('sourceNote','数据出处',160)+
      pair(f('metric','指标口径'),f('paid','是否投流',0,['未知','是','否']))+f('memo','人工笔记与缺少的条件',400,'area')+
      f('demo','示例记录 · 单独统计',0,'check')+f('pinned','置顶',0,'check')+
      (record.observations?.length?'<details><summary>历次采样</summary>'+record.observations.map(x=>note(esc(x.observed+' · '+x.metric+' '+x.interactions+' · '+x.sourceNote))).join('')+'</details>':'')+
      row(button('StoreRef','保存标杆','',true),button('CancelRef','取消'),record.id?button('Unregister','解除登记',record.id):'');
  }
  function refScreen(){
    const j=source(),records=jobs().filter(x=>['analyze','cut'].includes(x.op)&&x.status==='done');
    const pool=ranks().map(({x,tokens,same})=>{
      const last=records.find(r=>r.config.source===x.asset);
      return '<div class="vp-ref"><b>'+esc(x.title)+'</b>'+(x.demo?tag('示例'):'')+(x.pinned?tag('置顶'):'')+note(esc([x.platform,x.author,x.industry,x.format,x.tags].filter(Boolean).join(' · ')))+
        note([same?'同平台':'',tokens.length?'匹配 '+esc(tokens.join('、')):'',x.interactions==null?'热度未知':'互动 '+x.interactions+' · '+esc(x.observed+' '+x.sourceNote)].filter(Boolean).join(' · '))+
        note(esc([x.metric,x.rankNote,x.memo,x.asset?(x.external?'允许模型分析':'仅本地拆解'):''].filter(Boolean).join(' · ')))+
        row(last?button('Job','选用拆解',last.id,true):x.asset?button('Cut','去拆解',x.asset):tag('待提供视频'),button('Register','编辑',x.id))+'</div>';
    }).join('');
    return [card('选择拆解记录',row(button('Cut','上传或拆解视频'),plan.job?button('Job','取消标杆'):'')+
      note('也可跳过标杆，自主设计。更换记录会清除旧时段和映射，保留手写的画面。')+
      (records.length?'<label>本次委托的已完成记录<select data-vp-job>'+opt(plan.job,[['','自主设计'],...records.map(x=>[x.id,x.config.title+' · '+(x.op==='cut'?'切镜':'分析')+' · '+x.shots.length+' 镜 · '+x.created.slice(5,16)])])+'</select></label>':'')+
      (j?'<div class="vp-range">'+selected().map((x,i)=>'<figure><img loading="lazy" src="'+film.url(j.config.cut||j.id,i+'.jpg')+'" alt="代表帧"><figcaption>'+esc((i+1)+' · '+x.start+'–'+x.end+' 秒')+'</figcaption></figure>').join('')+'</div>'+
      '<div class="vp-pills">'+Object.entries(methods).map(([k,t])=>check('methods',k,t,plan.methods.includes(k))).join('')+'</div>'+
      plan.methods.map(k=>input(plan.guidance,k,methods[k]+(j.recipe?.[k]||k==='rhythm'?' · 建议可编辑':' · 自定义'),1000,'area')).join('')+
      row(button('Map','按顺序匹配到新镜头'),button('Cut','查看完整拆解',j.config.source))+
      note('初步映射可在每镜修改。一项手法可用于多镜，每项都需分配并说明改编。'):note('暂无选中标杆。')))+
      card('标杆库 · '+refs.length,note('按素材可用性、标签、平台、组内表现与日期排序。互动为登记值，同平台、行业、类型、统计日、片龄段、投流与口径可比。')+(pool||note('还没有标杆，可以从项目内的视频或网址开始。'))),
      card('登记参考作品',refForm())+card('使用范围',note('标杆只提供拍摄手法。画面分析、音轨转写单独确认，成片使用自有素材。')+upload())];
  }
  function pricing(x){
    const v=db().models.find(m=>m.kind==='video'&&m.default);
    const image=db().models.find(m=>m.kind==='image'&&(x.ref?m.input:m.default));
    const d=[...v.durations].sort((a,b)=>a-b).find(t=>t>=x.seconds);
    return {d,price:d*v.price+(x.start?0:image.price),v,image};
  }
  function mapping(x){
    return (plan.methods.length?'<div class="vp-pills">'+plan.methods.map(k=>check('shotMethods',k,methods[k],x.methods.includes(k))).join('')+'</div>'+
      (x.methods.length?selected().map((s,i)=>check('segments',i,'第 '+(i+1)+' 段 · '+s.start+'–'+s.end+' 秒',x.segments.includes(i))).join('')+
      x.methods.map(k=>note(esc(plan.guidance[k]))).join('')+slot('adaptation','这次如何改拍',400,'area'):''):note('自主设计，选标杆后可关联原片时段。'))+
      (plan.refs.length?plan.refs.map(k=>check('shotRefs',k,k+' · '+plan.evidence[k].title,x.refs.includes(k))).join(''):note('可在「需求与依据」选择资料。'))+
      slot('fact','核实后的产品主张 · 需关联 D 或 F',300,'area');
  }
  function reviewInfo(x){
    const matches=jobs().filter(j=>plan.id&&j.config.planId===plan.id&&j.config.shotId===x.id&&j.config.rev===x.rev&&['sample','review'].includes(j.op));
    return ['sample','review'].map(op=>{
      const j=matches.find(t=>t.op===op);
      if(!j)return '';
      if(j.status!=='done')return note(esc(j.error||j.step));
      if(op==='sample')return '<div class="vp-range">'+j.samples.map((s,i)=>'<figure><img src="'+film.url(j.id,i+'.jpg')+'" alt="抽帧"><figcaption>'+s+' 秒</figcaption></figure>').join('')+'</div>'+note(esc(j.motionNote));
      return (j.checks||[]).map(c=>'<p>'+esc(c.label+' · '+c.status+'　'+c.evidence)+'</p>').join('')+note('模型抽检仅供参考，请完整回看。');
    }).join('');
  }
  function compare(x){
    const j=source(),t=x.segments.map(i=>selected()[i]).filter(Boolean);
    if(!j||!t.length)return '';
    const left=media(j.config.source,'original'),right=media(x.clip||x.start,'current');
    return '<section class="vp-compare"><div><small>原片 · '+t.map(z=>z.start+'–'+z.end+' 秒').join('、')+'</small>'+left+'</div>'+
      '<div><small>项目画面</small>'+(right||note('待选择'))+'</div></section>'+
      (x.clip?row(...t.map((s,i)=>button('Sync','同步对照 '+s.start+'–'+s.end+' 秒',i)),button('Stop','暂停')):'');
  }
  function timeline(){
    let t=0;
    return '<div class="vp-timeline">'+plan.shots.map((x,i)=>{
      const a=t;t=sec(t+x.seconds);
      return '<button type="button" data-act="csPPick" data-key="'+i+'" aria-pressed="'+(idx===i)+'">'+
        '<span>镜 '+(i+1)+'　'+a+'–'+t+' 秒</span><small>'+esc(x.visual.slice(0,26)||'待编写')+'</small><small>'+flags(x)+'</small></button>';
    }).join('')+'</div>';
  }
  const shotTitle=()=> '镜头 '+(idx+1)+' / '+plan.shots.length+'　·　'+size()+' 秒';
  function durationNote(x){
    const calc=pricing(x);
    return note(calc.d?'生成档位 '+calc.d+' 秒，剪入 '+x.seconds+' 秒。'+(x.start?'已选首帧。':'可直接选择已有视频。'):'超过模型单段时长，可拆镜或选已有素材。');
  }
  function priceNote(x){
    const calc=pricing(x);
    return note(calc.d?'新制 '+calc.d+' 秒视频'+(x.start?'':'与一张首帧')+'，预估 '+money(calc.price):'请拆镜或使用已有片段。');
  }
  function summary(){
    let cost=0,count=0,split=0;
    for(const x of plan.shots)if(!x.start&&!x.clip){
      const calc=pricing(x);
      if(calc.d){cost+=calc.price;count++;}else split++;
    }
    return row(tag(size()+' 秒'),tag(plan.ratio),tag(plan.shots.filter(x=>x.approved).length+' / '+plan.shots.length+' 镜确认'))+
      (count?note('空缺 '+count+' 镜若新制首帧和视频，约 '+money(cost)+'，可换用现有素材。'):
        split?'':note('已选素材不重复生成。'))+
      (split?note(split+' 镜超过 15 秒，请选已有素材或拆镜。'):'');
  }
  // Update only the readouts. Replacing the focused input would interrupt editing.
  function refreshTiming(){
    const line=root.querySelector('.vp-timeline');
    if(!line)return;
    line.closest('.st-card').querySelector('h3').textContent=shotTitle();
    line.outerHTML=timeline();
    root.querySelector('[data-vp-duration]').innerHTML=durationNote(sc());
    root.querySelector('[data-vp-price]').innerHTML=priceNote(sc());
    root.querySelector('[data-vp-summary]').innerHTML=summary();
  }
  function storyboard(){
    const x=sc(),img=options(images(),'未选择'),v=videos().filter(o=>o.id!==source()?.config.source);
    const ready=x.start||x.clip;
    return [card(shotTitle(),timeline()+
      row(button('Add','＋ 镜头'),button('Up','前移'),button('Down','后移'),button('Remove','移除本镜'))+
      slot('visual','画面与动作',1800,'area')+
      pair(slot('seconds','剪入秒数',0,'number'),slot('offset','片段起点（秒）',0,'number'))+
      pair(slot('voiceover','口播',180,'area'),slot('subtitle','字幕',180,'area'))+
      '<details><summary>四列脚本 · 复制或导入</summary><textarea rows="5" data-vp-text>'+esc(lines())+'</textarea>'+button('Text','按行导入脚本')+'</details>')+
      card('选择或制作画面',upload()+sel('ref','主体图',img)+
      (x.ref?pair(sel('ref2','辅助图 2',img),sel('role2','用途',roles)):'')+
      (x.ref2?pair(sel('ref3','辅助图 3',img),sel('role3','用途',roles)):'')+
      '<div class="vp-thumbs">'+[x.ref,x.ref2,x.ref3].map(id=>media(id)).join('')+'</div>'+
      pair(sel('start','首帧 / 静图',img),sel('end','尾帧 · 可选',img))+
      '<div class="vp-thumbs">'+[x.start,x.end].map(id=>media(id)).join('')+'</div>'+
      (ready?row(button('Redo','仅重做本镜'),tag(x.clip?'已选视频':'使用静图')):'')+
      row(button('Draft','起草首帧','start'),button('Draft','起草尾帧','end'),button('Draft','起草视频片段','clip'))+
      '<div data-vp-duration>'+durationNote(x)+'</div>'+
      sel('clip','本镜选片 · 未选时使用首帧',options(v,'使用静图或待制作'))+
      (x.segments.length?compare(x):media(x.clip))+
      (ready?slot('approved','已核对该镜画面、依据及使用授权',0,'check')+row(x.clip?button('Sample','本地抽帧'):'',x.ref?button('Review','主体对照 · 先报价'):'')+reviewInfo(x):note('选择一张首帧或一条视频后确认。'))),
      card('本镜手法与依据',mapping(x))+card('制作预估',note('按默认模型估算，不含配音、分析或重试。最终按每次提交报价。')+
        '<div data-vp-price>'+priceNote(x)+'</div>'+tasks(x))];
  }
  function tasks(x){
    return db().items.filter(r=>r.shotId===x.id&&r.planId&&r.planId===plan.id).map(r=>
      row(button('Open',r.title,r.id),tag(({draft:'草稿',failed:'待核账',done:'已完成',queued:'排队',running:'生成中'})[r.status]))).join('');
  }
  function results(){
    const recent=jobs().find(j=>plan.id&&j.config.planId===plan.id&&['render','preview'].includes(j.op));
    const output=db().items.find(x=>plan.id&&x.settings?.planId===plan.id);
    if(output)plan.frozen=true;
    const notes=plan.shots.map((x,i)=>{
      const a=asset(x.clip||x.start),v=a?.duration,actual=output?.scenes?.[i];
      return '<div class="vp-ref">'+row(button('EditShot','第 '+(i+1)+' 镜',i),tag(x.seconds+' 秒'),tag(x.approved?'已确认':'待确认'))+
        (actual?note('成片 '+actual.start_sec+'–'+actual.end_sec+' 秒'):'')+
        '<p>'+esc(x.visual)+'</p>'+note(esc((a?.title||'缺少画面')+(x.clip?' · 从 '+x.offset+' 秒开始':' · 静图')))+
        (x.voiceover?note('口播 · '+esc(x.voiceover)):'')+note('字幕 · '+esc(x.subtitle||'无'))+
        (v&&v-x.offset<x.seconds?note('片段不足，末帧将停留。'):'')+'</div>';
    }).join('');
    return [card(output?'已交付 · '+esc(plan.title):'时间线预演 · '+size()+' 秒',
      (output?media(output.id)+note(output.duration+' 秒 · '+esc(output.note))+
        row('<a href="'+path('content/plans/'+output.id+'/delivery')+'">下载客户包</a>',
          '<a href="'+path('content/'+output.id+'/zip')+'">内部交接包</a>',button('Branch','基于此版修改'))+
          note('客户包仅含成片与可用字幕。内部交接包含来源和制作参数。'): '')+notes),
      card('合成设置',
        field('mode','声音',0,[['mute','静音'],['original','保留视频原声'],['tts','新配音 · 替换原声']])+
        (plan.mode==='tts'?field('voice','音色',0,Object.entries(db().voices))+field('speed','语速',0,[[.85,'舒缓'],[1,'自然'],[1.15,'明快']])+
         field('pace','保留计划时长，口播过长时延长',0,'check')+button('Preview','试听第一段'):'')+
        field('burn','将字幕压入画面',0,'check')+note('短片段停留末帧，长片段按计划截取。合成成功后锁定本版，修改请另存。')+
        (!locked()?button('Render','预估并合成','',true):'')+
        (recent?note(esc(recent.error||recent.step))+(recent.status==='done'&&recent.op==='preview'?'<audio controls src="'+film.url(recent.id,'preview.wav')+'"></audio>':''):'')
      )+versionCard()];
  }
  function versionCard(){
    if(!plan.id)return '';
    return card('版本对照',family().map(x=>row(x.id===plan.id?tag('当前 · '+esc(x.title)):button('Load',x.title,x.id),x.id!==plan.id?button('Compare','对比',x.id):'')).join('')+
      (baseline?note('对照 · '+esc(baseline.title))+plan.shots.map((x,i)=>{
        const y=baseline.shots.find(t=>t.id===x.id);
        const result=!y?'新增镜头':[['visual','画面'],['clip','选片'],['start','首帧'],['end','尾帧'],['seconds','时长'],['offset','起点'],['voiceover','口播'],['subtitle','字幕'],['adaptation','拍法'],['ref','主体']].filter(([k])=>x[k]!==y[k]).map(a=>a[1]).join('、')||'沿用';
        return note('第 '+(i+1)+' 镜 · '+result);
      }).join('')+note('对照版独有 '+baseline.shots.filter(y=>!plan.shots.some(x=>x.id===y.id)).length+' 镜'):''));
  }
  function lines(){
    return plan.shots.map(x=>[x.seconds,x.visual,x.voiceover||'无',x.subtitle||'无'].join('｜')).join('\n');
  }
  function screen(){
    if(!plan)return note('正在读取短片方案…');
    if(plan.id&&list().some(x=>x.id===plan.id&&x.frozen))plan.frozen=true;
    const [left,right]=[brief,refScreen,storyboard,results][step]();
    const disabled=locked()||busy;
    const links=options(list(),'切换已保存方案');
    return '<section class="vp"><div class="vp-head"><div><h3>'+esc(plan.title||'新建短片方案')+'</h3>'+
      '<small data-vp-state>'+status()+'</small></div>'+row('<select aria-label="切换已保存方案" data-vp-open>'+opt('',links)+'</select>',
      button('New','新建'),plan.id?button('Load','重新载入',plan.id):'',plan.id?button('Branch','另做一版'):'',
      disabled?'':button('Save','保存方案','',true))+'</div>'+
      '<div class="vp-steps">'+steps.map((t,i)=>button('Step',t,i,i===step)).join('')+'</div>'+
      (problem.length?note(esc(problem.join(' · '))):'')+
      '<div class="cs-layout"><div>'+left+'</div><aside>'+right+
      card('当前版本','<div data-vp-summary>'+summary()+'</div>'+
      (change?note(esc(change)):'')+
      (plan.id&&!disabled&&!dirty&&step===0?button('Archive','归档草稿'):'')+
      (step<3?button('Step','下一步 · '+steps[step+1],step+1,true):'')+
      (step>0?button('Step','上一步',step-1):''))+'</aside></div></section>';
  }
  function status(){
    return busy?'正在保存…':pending()?'制作任务进行中':plan.frozen?'已合成 · 只读，修改请另做一版':
      dirty?'有未保存的修改':plan.id?'已保存 · '+esc(plan.actor)+' · '+esc(plan.updated.slice(0,16))+' UTC':'未保存';
  }
  function mark(){
    dirty=true;problem=[];
    const line=root.querySelector('[data-vp-state]');if(line)line.innerHTML=status();
  }
  function bind(){
    if(!root.querySelector('.vp'))return;
    if(locked()||busy){
      root.querySelectorAll('.vp input,.vp textarea,.vp select:not([data-vp-open]),.vp button').forEach(x=>{
        if(!['csPPick','csPEditShot','csPStep','csPBranch','csPCompare','csPLoad','csPNew','csPSync','csPStop','csPOpen'].includes(x.dataset.act))x.disabled=true;
      });
    }
  }
  function invalidate(x,reason){
    x.approved=false;x.rechecked=false;
    if(x===sc()){
      const check=root.querySelector('[data-vp=approved]');
      if(check)check.checked=false;
    }
    if(x.clip||x.start)change=reason+'，需重新核对选片。其他镜头可继续使用。';
  }
  function update(el,isChange){
    if(!plan||locked()||busy)return;
    const k=el.dataset.vp,listKey=el.dataset.vpList;
    if(!k&&!listKey)return;
    if(listKey){
      if(!isChange)return;
      const x=sc(),key=listKey.replace('shotRefs','refs').replace('shotMethods','methods');
      const obj=['shotRefs','shotMethods','segments'].includes(listKey)?x:plan;
      const val=key==='segments'?+el.value:el.value;
      if(el.checked)obj[key]=[...new Set([...obj[key],val])];
      else obj[key]=obj[key].filter(v=>v!==val);
      if(listKey==='refs'){
        if(el.checked)plan.evidence[val]=allSources()[val];
        else delete plan.evidence[val];
      }
      if(listKey==='methods'){
        if(el.checked)plan.guidance[val]=source()?.recipe?.[val]||(val==='rhythm'?'节奏参考 '+selected().map(z=>z.seconds).join('、')+' 秒':'');
        else delete plan.guidance[val];
      }
      if(obj===plan){
        for(const shot of plan.shots){
          if(!el.checked&&shot[key].includes(val)){shot[key]=shot[key].filter(v=>v!==val);invalidate(shot,'参考项已调整');}
        }
      }else invalidate(x,'关联依据已修改');
      mark();draw();return;
    }
    const mode=el.dataset.scope;
    const obj=mode==='r'?record:mode==='g'?plan.guidance:mode==='s'?sc():plan;
    const val=el.type==='checkbox'?el.checked:el.type==='number'?(el.value===''&&mode==='r'?null:Number(el.value)):k==='speed'?Number(el.value):el.value;
    if(obj[k]===val&&!isChange)return;
    if(obj[k]!==val){
      obj[k]=val;
      if(mode==='r')recordDirty=true;
      else{
        mark();
        if(mode==='s'){
          if(k==='approved')obj.rechecked=val;
          else if(k!=='subtitle'&&k!=='voiceover')invalidate(obj,'本镜内容已改动');
          else change=k==='subtitle'?'仅更新字幕与交付文件，保留画面。':'更新配音与时间线，保留画面。';
          if(k==='ref'&&!val){obj.ref2='';obj.ref3='';}
          if(k==='ref2'&&!val)obj.ref3='';
          if(k==='start'&&!val)obj.end='';
          if(k==='start'||k==='end'){obj.clip='';obj.offset=0;}
          if(k==='clip')obj.offset=0;
        }else if(['product','ratio','vary','keep'].includes(k)||mode==='g')plan.shots.forEach(x=>invalidate(x,'方案要求已变化'));
      }
    }
    if(mode==='s'&&k==='seconds')refreshTiming();
    if(isChange&&(el.tagName==='SELECT'||el.type==='checkbox'))draw();
  }
  root.addEventListener('input',e=>{if(e.target.tagName!=='SELECT'&&e.target.type!=='checkbox')update(e.target,false);});
  root.addEventListener('change',e=>{
    const el=e.target;
    if(el.hasAttribute('data-vp-csv')&&el.files[0]){
      const n=serial,url=plansUrl(),file=el.files[0];
      if(file.size>100000){message('CSV 限 100 KB');return;}
      file.text().then(csv=>n===serial?request(url,{action:'import',csv}):null).then(r=>{
        if(n!==serial||!r)return;
        refs=r.references;draw();
      }).catch(e=>{if(n===serial)message(e.message);});return;
    }
    if(el.hasAttribute('data-vp-open')&&el.value){open('Load',el.value).catch(err=>message(err.message));el.value='';return;}
    if(el.hasAttribute('data-vp-job')){handle('Job',el.value).catch(err=>message(err.message));return;}
    update(el,true);
  });
  function importScript(x){
    if(!x?.scenes?.length)throw Error('请选择已保存分镜');
    if(x.scenes.length>12||x.scenes.at(-1).end_sec>180)throw Error('请先拆为 12 镜、180 秒以内的脚本。');
    if(!plan.title)plan.title=x.title;
    plan.script=x.id;plan.scriptVersion=x.version;
    if(x.keep)plan.keep=x.keep;
    if(x.vary)plan.vary=x.vary;
    for(const code of [...plan.refs])if(/^[FS]/.test(code)){
      plan.refs=plan.refs.filter(k=>k!==code);delete plan.evidence[code];
    }
    const existing=allSources();
    for(const r of x.refs||[])if(existing[r.code]?.hash===r.hash){plan.refs=[...new Set([...plan.refs,r.code])];plan.evidence[r.code]=r;}
    plan.shots=x.scenes.map((a,i)=>{
      const slot=x.frames?.[i]||{ref:x.subject,ref2:x.ref2,ref3:x.ref3,role2:x.role2,role3:x.role3};
      return {...cleanShot(),...slot,visual:a.visual,seconds:sec(a.end_sec-a.start_sec),voiceover:a.voiceover,subtitle:a.subtitle};
    });idx=0;mark();step=2;
  }
  function selectJob(id){
    const j=job(id);
    plan.job=id;plan.methods=j?['rhythm']:[];plan.guidance=j?{rhythm:'节奏参考 '+j.shots.map(x=>x.seconds).join('、')+' 秒'}:{};
    for(const x of plan.shots){x.methods=[];x.segments=[];x.adaptation='';invalidate(x,'标杆已更换');}
    mark();step=1;
  }
  function mapShots(){
    const total=selected().length,n=plan.shots.length;
    if(!total||!plan.methods.length)throw Error('请选择手法和参考时段');
    plan.shots.forEach((x,i)=>{
      const first=Math.floor(i*total/n),last=Math.max(first+1,Math.floor((i+1)*total/n));
      x.segments=Array.from({length:last-first},(_,j)=>first+j);x.methods=[...plan.methods];
      if(!x.adaptation)x.adaptation='参考第 '+x.segments.map(z=>z+1).join('、')+' 段的'+plan.methods.map(k=>methods[k]).join('、')+'，改拍'+(x.visual||plan.product);
      invalidate(x,'拍法映射已更新');
    });idx=0;step=2;mark();
  }
  async function open(a='',key='',seed){
    if(busy)return;
    if(plan&&!a){jump('plan');return;}
    if(plan&&!canLeave())return;
    const url=plansUrl(),n=++serial;
    const catalog=await request(url);
    if(n!==serial||url!==plansUrl())return;
    refs=catalog.references;db().plans=catalog.plans;
    const target=a==='Load'?key:!a?list()[0]?.id:'';
    let value;
    let reasons=[];
    if(target){const data=await request(path('content/plans/'+target));value=data.plan;reasons=data.issues;}
    if(n!==serial||url!==plansUrl())return;
    idx=step=0;record=baseline=null;recordDirty=false;
    setPlan(value||empty());problem=reasons;
    if(value)step=plan.frozen?3:2;
    if(a==='From')importScript(item(key));
    if(a==='FromJob')selectJob(key);
    if(a==='Refs')step=1;
    if(a==='Topic'){
      plan.goal=seed.goal.slice(0,600);plan.title=seed.goal.slice(0,65);plan.origin=seed.origin.slice(0,240);
      const doc=Object.entries(db().sources).find(([,r])=>r.answer&&r.answer===seed.id);
      if(doc){plan.refs=[doc[0]];plan.evidence[doc[0]]=doc[1];}mark();
    }
    jump('plan');
  }
  async function save(branch=false){
    if(!branch&&plan.id&&!dirty)return true;
    const title=branch?prompt('新版本名称',plan.title.slice(0,70)+' · 新版'):plan.title;
    if(!title?.trim()){if(branch)return false;throw Error('请填写片名');}
    const url=plansUrl(),n=++serial;
    const payload={action:branch?'branch':'save',id:plan.id,rev:plan.rev,request:uuid(),plan:{...plan,title}};
    const previous=plan.id;
    busy=true;draw();
    try{
      const r=await request(url,payload);
      if(n!==serial||url!==plansUrl())return false;
      setPlan(r.plan);problem=r.issues;
      db().plans=[r.plan,...list().filter(x=>x.id!==r.plan.id)];
      if(branch){step=2;baseline=previous? (await request(path('content/plans/'+previous))).plan:null;}
      return n===serial&&url===plansUrl();
    }finally{if(n===serial){busy=false;draw();}}
  }
  function sync(which){
    const a=root.querySelector('[data-vp-video=original]'),b=root.querySelector('[data-vp-video=current]');
    if(!a||!b)return;
    a.ontimeupdate=b.ontimeupdate=null;a.pause();b.pause();
    if(which==null)return;
    const t=selected()[sc().segments[+which]],x=sc();
    if(!t)return;
    a.muted=true;b.muted=true;
    a.currentTime=t.start;b.currentTime=x.offset;
    const d=Math.min(x.seconds,b.duration-x.offset),length=t.end-t.start;
    if(!(d>0&&length>0))throw Error('请等视频载入并核对起点');
    a.playbackRate=Math.min(4,Math.max(.25,length/d));
    b.ontimeupdate=()=>{
      const pos=(b.currentTime-x.offset)/d;
      if(pos>=.995||b.ended||pos<0){a.pause();b.pause();return;}
      const target=t.start+pos*length;
      if(Math.abs(a.currentTime-target)>.16)a.currentTime=target;
    };
    b.onpause=()=>a.pause();a.play().catch(()=>{});b.play().catch(()=>a.pause());
  }
  function draft(key){
    const x=sc(),video=key==='clip',q=pricing(x);
    if(video&&!q.d)throw Error('请先拆镜或选用现有视频。');
    const prompt=[plan.product,x.visual,x.adaptation,...x.methods.map(k=>methods[k]+' · '+plan.guidance[k]),
      key==='end'?'本镜最终定格':video?'按画面要求完成动作':'本镜开始画面',
      plan.avoid?'避免出现 '+plan.avoid:''].filter(Boolean).join('\n');
    if(prompt.length>2000)throw Error('本镜提示词超过 2000 字，请精简画面或手法。');
    compose({kind:video?'video':'image',title:(plan.title+' · 镜 '+(idx+1)+({clip:'视频',start:'首帧',end:'尾帧'})[key]).slice(-80),
      prompt,ref:video?x.start:x.ref,endRef:video?x.end:'',ref2:video?'':x.ref2,ref3:video?'':x.ref3,
      role2:x.role2,role3:x.role3,keep:plan.keep,vary:plan.vary,refs:x.refs.filter(k=>db().sources[k]),
      ratio:plan.ratio,duration:q.d,planId:plan.id,planRev:plan.rev,shotId:x.id,frameRole:key});
  }
  async function handle(a,k){
    if(busy)return;
    if(a==='Home')return open();
    if(a==='FromJob'&&plan&&!locked()&&confirm('把这次拆解带回当前方案？取消则新建方案。')){selectJob(k);jump('plan');return;}
    if(a==='Refs'&&plan&&!locked()){step=1;jump('plan');return;}
    if(['New','Load','From','Refs','FromJob'].includes(a))return open(a,k);
    if(a==='Use'){
      const r=item(k);
      if(!r?.file||!r.shotId)throw Error('请先等待生成完成');
      if(plan?.id!==r.planId)await open('Load',r.planId);
      if(plan?.id!==r.planId)return;
      if(locked())throw Error('此版本不可修改，请另做一版并从素材中选用');
      const i=plan.shots.findIndex(x=>x.id===r.shotId);
      if(i<0)throw Error('原镜头已移除，请手动选片。');
      if((dirty||r.planRev!==plan.rev)&&!confirm('方案已修改，仍要把这份结果放入第 '+(i+1)+' 镜核对吗？'))return;
      idx=i;step=2;
      const x=sc(),key=r.kind==='video'?'clip':r.frameRole;
      x[key]=r.id;x.offset=0;
      if(key!=='clip')x.clip='';
      invalidate(x,'已选新画面');mark();jump('plan');return;
    }
    if(!plan)return;
    if(a==='Save'||a==='Branch'){await save(a==='Branch');draw(true);return;}
    if(a==='Sync'||a==='Stop')return sync(a==='Sync'?k:null);
    if(a==='Open')return compose(item(k));
    if(a==='Step')step=+k;
    if(a==='Pick'||a==='EditShot'){idx=+k;step=2;}
    if(a==='Compare'){
      const n=serial,r=await request(path('content/plans/'+k));
      if(n!==serial)return;
      baseline=r.plan;
    }
    if(a==='Register'){
      record=structuredClone(refs.find(x=>x.id===k)||{asset:'',allowed:false});recordDirty=false;
    }
    if(a==='CancelRef'){record=null;recordDirty=false;}
    if(a==='StoreRef'){
      const n=serial,r=await request(plansUrl(),{action:'reference',record});
      if(n!==serial)return;
      refs=r.references;record=null;recordDirty=false;
    }
    if(a==='Unregister'&&confirm('解除标杆登记？原素材和拆解记录会保留。')){
      const n=serial,r=await request(plansUrl(),{action:'unregister',id:k,rev:record.rev});
      if(n!==serial)return;
      refs=r.references;record=null;recordDirty=false;
    }
    if(a==='Archive'&&confirm('归档这份未交付的草稿并解除选片引用？')){
      const n=serial;
      await request(plansUrl(),{action:'archive',id:plan.id,rev:plan.rev,request:uuid()});
      if(n!==serial)return;
      dirty=false;return open('New');
    }
    if(a==='Job'&&plan.job!==k)selectJob(k);
    if(a==='Cut'){film.chooseSource(k,source()?.config.source===k?plan.job:'');jump('board');return;}
    if(a==='Map')mapShots();
    if(a==='Redo'&&confirm('解除本镜首尾帧和选片？保留其他镜头、原有成品和参考图。')){
      Object.assign(sc(),{start:'',end:'',clip:'',offset:0,approved:false,rechecked:false});
      mark();change='仅本镜待重做，重新选用已有素材不会产生生成费用。';
    }
    if(a==='Add'){
      if(plan.shots.length>=12)throw Error('一条短片最多 12 镜');
      plan.shots.splice(++idx,0,cleanShot());mark();
    }
    if(a==='Remove'&&confirm('确定移除此镜？已生成的素材会保留。')){
      plan.shots.splice(idx,1);if(!plan.shots.length)plan.shots=[cleanShot()];idx=Math.max(0,idx-1);mark();
    }
    if(a==='Up'||a==='Down'){
      const to=idx+(a==='Up'?-1:1);
      if(plan.shots[to]){plan.shots.splice(to,0,plan.shots.splice(idx,1)[0]);idx=to;mark();}
    }
    if(['Seed','Import','Text'].includes(a)){
      if(plan.shots.some(x=>x.visual||x.start||x.clip||x.subtitle||x.voiceover)&&!confirm('重新铺镜会替换当前镜头和选片，已制作素材仍保留。继续？'))return;
      if(a==='Import')importScript(item(k));
      else if(a==='Seed'){
        if(!plan.goal)throw Error('请先写明用户问题或创作目标');
        plan.shots=['开场提出问题 · '+plan.goal,'演示 '+plan.product+' 的使用过程，特写已核实的细节','展示使用场景 · '+(plan.cta||'回到开头的问题')].map((visual,i)=>({...cleanShot(),visual,seconds:[3,7,5][i]}));
      }else{
        const rows=root.querySelector('[data-vp-text]').value.trim().split(/\r?\n/);
        if(rows.length>12)throw Error('最多 12 镜');
        plan.shots=rows.map((t,i)=>{
          const cells=t.split(/[|｜]/).map(v=>v.trim());
          const [d,visual,voiceover,subtitle]=cells,seconds=Number(d.replace(/秒$/,''));
          if(cells.length!==4||!(seconds>=.2&&seconds<=180)||!visual)throw Error('第 '+(i+1)+' 行请按 秒数｜画面｜口播｜字幕 填写');
          const old=plan.shots[i];
          return {...(visual===old?.visual?old:cleanShot()),seconds,visual,voiceover:voiceover==='无'?'':voiceover,subtitle:subtitle==='无'?'':subtitle};
        });
      }
      idx=0;step=2;mark();
    }
    if(a==='Ask'){
      const prompt=[plan.goal,plan.product,plan.platform,plan.audience,plan.cta,plan.avoid?'禁用 '+plan.avoid:'',
        '只使用以下已选依据中的产品事实，未核实的不要写入脚本。E 与 S 仅作选题。不得移用参考片的品牌、原文和卖点。',
        ...plan.refs.map(k=>k+' '+plan.evidence[k].title+' · '+(plan.evidence[k].excerpt||'')),...plan.methods.map(k=>methods[k]+' · '+plan.guidance[k]),
        '逐镜安排如下',lines()].filter(Boolean).join('\n');
      return assistant({kind:'script',fromPlan:true,title:plan.title,keep:plan.keep,vary:plan.vary,prompt,refs:plan.refs.filter(k=>db().sources[k])});
    }
    if(['Draft','Review','Sample','Preview','Render'].includes(a)){
      if(!await save())return;
      if(a==='Draft'){if(problem.length)throw Error(problem[0]);return draft(k);}
      const x=sc();
      return film.launch({op:a.toLowerCase(),planId:plan.id,planRev:plan.rev,shotId:x.id,target:x.clip||x.start});
    }
    draw(['Step','EditShot','Seed','Import','Map'].includes(a));
  }
  return {reset,hasChanges,screen,bind,handle,open};
};
