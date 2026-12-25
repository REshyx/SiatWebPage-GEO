// An editable selection per script version and shot. No provider calls on selection.
window.FrameDesk=({esc,action,note,src,images,rows,uploads,jobs,select,film,save,open})=>{
  const roles=['主体','角度','细节','道具','场景','授权人物','风格'];
  const names={start:'首帧',end:'尾帧',clip:'视频'};
  const img=id=>images().find(x=>x.id===id);
  const byId=id=>uploads().find(x=>x.id===id)||rows().find(x=>x.id===id);
  const title=x=>(x.preview?'素材 · ':'')+x.title;
  const mediaList=()=>images().map(x=>[x.id,title(x)]);
  const videoList=()=>[...uploads(),...rows()].filter(x=>x.kind==='video'&&(x.preview||x.file)).map(x=>[x.id,title(x)]);
  const empty=()=>({ref:'',ref2:'',role2:'细节',ref3:'',role3:'场景',start:'',end:'',clip:''});
  const preset=s=>({...empty(),ref:s.subject||'',ref2:s.ref2||'',ref3:s.ref3||'',role2:s.role2||'细节',role3:s.role3||'场景'});
  const base=(s,i)=>s.frames?.[i]||preset(s);
  const temp=new Map();
  const key=(s,i)=>s.id+'-'+s.version+'-'+i;
  const value=(s,i)=>temp.get(key(s,i))||base(s,i);
  function picture(id,name){
    const x=byId(id);
    if(!x)return '<div class="kf-placeholder">'+(id?'素材已移除':name)+'</div>';
    const url=esc(src(x));
    return x.kind==='video'?'<video src="'+url+'" controls preload="metadata" playsinline></video>':
      '<a href="'+url+'" target="_blank" rel="noopener" title="查看大图"><img loading="lazy" alt="'+esc(name)+'" src="'+url+'"></a>';
  }
  function strip(v){
    const imgs=[v.subject||v.ref,v.ref2,v.ref3];
    return '<div class="kf-strip">'+imgs.map((id,j)=>id?'<figure>'+picture(id,'参考图 '+(j+1))+
        '<figcaption>图 '+(j+1)+' · '+esc(['主体',v.role2||'细节',v.role3||'场景'][j])+'</figcaption></figure>':'').join('')+'</div>';
  }
  function control(v,make=select){
    const list=[['','不使用'],...mediaList()];
    return '<div class="kf-options">'+[2,3].map(i=>'<div class="cs-pair">'+make('参考图 '+i,'ref'+i,list,i===3&&!v.ref2)+
      make('用途','role'+i,roles,!v['ref'+i])+'</div>').join('')+'</div>';
  }
  function constraints(v){
    return '<div class="cs-pair">'+[['keep','必须保留','例如，杯型、卷纹位置、杯垫白边',400],['vary','允许变化','例如，背景、光线、机位',300]].map(
      ([k,n,h,len])=>'<label>'+n+'<input data-cs="'+k+'" value="'+esc(v[k]||'')+'" maxlength="'+len+'" placeholder="'+h+'"></label>').join('')+'</div>';
  }
  function extras(v){
    const video=v.kind==='video';
    if(video)return (v.ref?select('尾帧 · 可选','endRef',[['','只用首帧'],...mediaList()])+
      (v.endRef?'<div class="cs-thumb">'+picture(v.endRef,'尾帧')+note('请对照首尾帧的比例和标志位置。差异过大可能导致中途变形。')+'</div>':''):'')+constraints(v);
    return ((v.subject||v.ref)?control(v)+strip(v)+note('最多 3 张。按用途分配，参考图按序交给图像模型。'):'')+constraints(v);
  }
  function selectSlot(i,v){
    return (label,k,list,disabled=false)=>'<label>'+esc(label)+'<select data-slot="'+i+'" data-field="'+k+'" '+(disabled?'disabled':'')+'>'+
      list.map(t=>{const [val,text]=Array.isArray(t)?t:[t,t];return '<option value="'+esc(val)+'" '+(v[k]===val?'selected':'')+'>'+esc(text)+'</option>';}).join('')+'</select></label>';
  }
  function review(s,i,v,field){
    const j=jobs().find(r=>r.op==='review'&&r.config.parent===s.id&&r.config.rev===v.rev&&r.config.source===v[field]);
    if(!j)return '';
    if(j.status!=='done')return note(j.error||j.step);
    const issues=j.checks.filter(x=>x.status==='疑似不符').length;
    const motion=field==='clip'&&jobs().find(x=>x.op==='sample'&&x.config.source===v.clip&&x.motionNote);
    return '<details class="kf-review"><summary>'+names[field]+' · '+(motion?'画面有变化，请回看':issues?issues+' 项疑点':'查看模型意见')+'</summary>'+
      (j.samples.length?note('抽检 '+j.samples.join('、')+' 秒，其他时刻仍需播放核对。'):'')+
      j.checks.map(x=>'<p><b class="'+(x.status==='疑似不符'?'kf-alert':'')+'">'+esc(x.label+' · 模型判断'+x.status)+'</b>　'+esc(x.evidence)+'</p>').join('')+
      note('模型可能漏判或误判，标志、小字和位置请放大核对。')+'</details>';
  }
  function samples(s,v){
    const j=jobs().find(r=>r.op==='sample'&&r.config.parent===s.id&&r.config.source===v.clip);
    if(!j)return '';
    if(j.status!=='done')return note(j.error||j.step);
    return (j.motionNote?'<p class="kf-alert">'+esc(j.motionNote)+'</p>':'')+
      '<div class="kf-strip">'+j.samples.map((t,i)=>{
        const link=film.url(j.id,i+'.jpg');
        return '<figure><a href="'+link+'" target="_blank" rel="noopener"><img src="'+link+'" alt="抽帧"></a><figcaption>'+t+' 秒</figcaption></figure>';
      }).join('')+'</div>';
  }
  function board(s){
    const overview=s.scenes.map((sc,i)=>{
      const v=value(s,i);
      return '<figure>'+picture(v.start||v.ref,'暂无首帧')+action('KJump','镜 '+(i+1)+' · '+(v.start?'首帧':v.ref?'主体参考':'待选'),i)+'</figure>';
    }).join('');
    return '<div class="kf-board"><h3>逐镜关键帧</h3>'+(s.scenes.length>1?'<div class="kf-strip kf-overview">'+overview+'</div>':'')+note('先选已有画面，或起草一张新图。确认选用后可按镜核对、生成视频。选图本身不计费。')+
      s.scenes.map((sc,i)=>{
        const v=value(s,i),local=temp.has(key(s,i)),choose=selectSlot(i,v),list=[['','未选择'],...mediaList()];
        const saved=v.rev&&!local;
        return '<section class="kf-shot" data-kf="'+i+'"><div class="st-row"><b>镜头 '+(i+1)+' · '+sc.start_sec+'–'+sc.end_sec+' 秒</b>'+
          '<small>'+(saved?'已确认':local?'选图待确认':'待选用')+'</small></div><p>'+esc(sc.visual)+'</p>'+
          '<details data-selection '+(v.expanded?'open':'')+'><summary>本镜参考 · '+[v.ref,v.ref2,v.ref3].filter(Boolean).length+' 张</summary>'+
          choose('主体图','ref',list)+(v.ref?control(v,choose)+strip(v):'')+'</details>'+
          '<div class="kf-pair">'+['start','end'].map(k=>'<div>'+picture(v[k],names[k])+choose(names[k]+(k==='end'?' · 可选':''),k,list)+
          action('KImage','起草'+names[k],i+'-'+k)+(saved&&v[k]&&v.ref?action('KReview','对照检查',i+'-'+k):'')+'</div>').join('')+'</div>'+
          (v.clip?picture(v.clip,'视频'):'')+choose('成片使用的视频 · 可选','clip',[['','仅用静帧或稍后选择'],...videoList()])+
          '<div class="st-row">'+(!saved?action('KSave','确认本镜选用',i,true):'')+
          (local?action('KCancel','撤销本镜修改',i):action('Shot',saved&&v.start?'用选定帧起草视频':'转成视频提示词',i,!!saved))+
          (saved&&v.clip?action('KSample','本地抽帧 · 免费',i+'-clip'):'')+
          (saved&&v.clip&&v.ref?action('KReview','模型抽检视频',i+'-clip'):'')+'</div>'+
          (saved&&v.clip?samples(s,v):'')+
          (saved?['start','end','clip'].map(k=>v[k]?review(s,i,v,k):'').join(''):'')+'</section>';
      }).join('')+'</div>';
  }
  function update(s,el){
    const i=el.dataset.slot,k=el.dataset.field;
    const v={...value(s,i),[k]:el.value,expanded:!!el.closest('details')};
    if(k==='ref'&&!el.value)v.ref2='';
    if(!v.ref2)v.ref3='';
    if(k==='start'&&!el.value)v.end='';
    if(k!=='clip')v.clip='';
    temp.set(key(s,i),v);
  }
  function actions(x){
    if(!x?.parent||x.shotIndex==null)return '';
    const s=rows().find(y=>y.id===x.parent&&x.scriptVersion===y.version);
    if(!s)return note('分镜版本已变化。请到当前分镜重新选用素材。');
    const k=x.kind==='video'?'clip':x.frameRole||'start';
    return '<div class="st-row">'+action('KBack','返回分镜',s.id)+
      (x.file?action('KUse','选作第 '+(x.shotIndex+1)+' 镜'+names[k],k,true):'')+'</div>';
  }
  async function handle(a,arg,s){
    if(a==='KBack')return open(rows().find(x=>x.id===arg));
    if(a==='KUse'){
      const parent=rows().find(x=>x.id===s.parent&&x.version===s.scriptVersion);
      if(!parent)throw Error('分镜已更改，请重新选择');
      const v={...value(parent,s.shotIndex),[arg]:s.id};
      if(arg!=='clip'){
        Object.assign(v,{ref:s.ref,ref2:s.ref2||'',ref3:s.ref3||'',role2:s.role2||'细节',role3:s.role3||'场景',clip:''});
      }
      temp.set(key(parent,s.shotIndex),v);
      return open(parent,s.shotIndex);
    }
    const [n,field]=String(arg).split('-'),i=Number(n),v=value(s,i);
    if(a==='KCancel'){temp.delete(key(s,i));return open(s,i);}
    if(a==='KReview'||a==='KSample')return film.launch({op:a==='KReview'?'review':'sample',parent:s.id,version:s.version,shotIndex:i,rev:v.rev,target:v[field]});
    if(a==='KSave'){
      await save({action:'frame',id:s.id,version:s.version,shotIndex:i,...v});
      temp.delete(key(s,i));return;
    }
    if(a==='KImage'){
      const sc=s.scenes[i];
      return open({kind:'image',parent:s.id,shotIndex:i,scriptVersion:s.version,frameRole:field,
        ref:v.ref,ref2:v.ref2,ref3:v.ref3,role2:v.role2,role3:v.role3,keep:s.keep,vary:s.vary,refs:s.refs,
        title:s.title.slice(0,62)+' · 镜 '+(i+1)+' '+names[field],
        prompt:sc.visual+'。绘制这个镜头的'+(field==='end'?'结束':'起始')+'画面，单幅静帧，无字幕。'});
    }
  }
  return {board,extras,actions,update,handle,reset:()=>temp.clear(),pending:()=>temp.size>0,hasChanges:s=>s.scenes?.some((_,i)=>temp.has(key(s,i)))};
};
