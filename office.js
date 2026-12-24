(() => {
 'use strict';
 const dialog=document.createElement('dialog');
 dialog.className='study team-dialog';
 dialog.id='team';
 document.body.append(dialog);
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const $=id=>dialog.querySelector('#tm-'+id);
 const val=id=>$(id)?.value.trim()||'';
 const btn=(a,t,key='',primary=false)=>'<button type="button" data-tm="'+a+'" data-id="'+esc(key)+'" class="'+(primary?'primary':'')+'">'+esc(t)+'</button>';
 const row=h=>'<div class="st-row">'+h+'</div>';
 const block=(label,h)=>'<div class="st-card"><h3>'+esc(label)+'</h3>'+h+'</div>';
 const note=t=>'<p><small>'+esc(t)+'</small></p>';
 const detail=(t,h)=>'<details><summary>'+esc(t)+'</summary>'+h+'</details>';
 const field=(id,t,v='',type='text')=>'<label>'+esc(t)+'<input type="'+type+'" id="tm-'+id+'" value="'+esc(v)+'"></label>';
 const tick=(id,t,on=false)=>'<label><input type="checkbox" id="tm-'+id+'" '+(on?'checked':'')+'> '+esc(t)+'</label>';
 const select=(id,t,obj,v)=>'<label>'+esc(t)+'<select id="tm-'+id+'">'+Object.entries(obj).map(([k,name])=>'<option value="'+esc(k)+'" '+(k===v?'selected':'')+'>'+esc(name)+'</option>').join('')+'</select></label>';
 const time=t=>new Date(t).toLocaleString('zh-CN',{hour12:false});
 const kinds={signal:'百度、360 公开联想',suggest:'AI 拟定课题',compare:'三家轻量模型对照 · 不联网'};
 const states={draft:'提案',queued:'排队',hold:'暂缓',done:'已完成',partial:'未收齐',closed:'已结束',running:'在途',failed:'失败',cancelled:'取消',reserved:'已预留',unknown:'待对账'};
 const tabs={team:'行业课题',add:'新建课题',library:'行业库',leads:'商机与售前',budget:'授权与记录'};
 let page='team',data=null,busy=false,error='',draft={},seq=0,timer,ctx;
 async function api(action,args={}){
   const r=await GeoAccess.request('/geo/api/office',{method:'POST',credentials:'same-origin',cache:'no-store',
     headers:{'X-GEO-Office':'1','Content-Type':'application/json'},body:JSON.stringify({action,...args})});
   const d=await r.json();
   if(!d.ok){if(r.status===403)data=null;throw Error(d.error);}
   return d;
 }
 const admin=()=>data?.user.role==='admin';
 function login(){
   return block('团队身份验证','<p>团队课题与销售资料仅对已授权成员开放。客户项目可继续独立使用。</p>'+
     note('在已授权工作机双击「打开团队工作台.cmd」进入，或输入管理员签发的一次性登录码。登录码有效 90 秒。')+
     field('ticket','一次性登录码','','password')+btn('login','进入团队空间','',true));
 }
 function team(){
   const b=data.budget,c=data.spent;
   return block('团队自主研究',row('<span>'+esc(data.paused?'已暂停新派发':'授权范围内自动执行')+'</span>'+
     (admin()?btn(data.paused?'resume':'pause',data.paused?'恢复派发':'暂停全部'):'')+btn('tab','新建课题','add',true))+
     note(b.id?[b.area,b.industry,'已占 '+c.calls+' / '+b.calls+' 次','在途 '+c.running+' 次','占用 ¥'+(c.fen/100).toFixed(2)+' / ¥'+(b.fen/100).toFixed(2),'至 '+time(b.until)].join('　'):'未设置授权，当前只保存提案。')+
     note(data.rate?'模型费用按单次上界占用，实际费用待账单核对。':'当前允许零付费公开联想。付费模型未配置费用上界，只保留提案。'))+
     [...data.topics].reverse().sort((a,b)=>Number(b.pin)-Number(a.pin)).map(t=>{
       const r=t.result,ok=t.state==='done',k=t.id;
       const evidence=t.jobs.map(j=>'<div class="st-line"><b>'+esc(j.name)+'</b>　'+esc(states[j.state])+
         (j.result?'<p>'+esc(j.result.items?.join('　')||j.result.answer||j.result.question||'无匹配联想')+'</p>'+note(j.result.why||j.result.url||'')+note((j.result.sha256||'')+' '+(j.at?time(j.at):'')):'')+'</div>').join('');
       const words=r?.items||[];
       const repeat=Object.entries(t.repeated||{}).map(([k,v])=>note(k+' 同词复测重现 '+v.length+' 条 · '+v.join('、'))).join('');
       return block((t.pin?'置顶　':'')+t.question,'<span class="st-tag">'+esc(states[t.state])+'</span> '+esc(t.seed+' · '+kinds[t.kind]+' · '+t.group+' 次')+
         note(t.why+'　'+time(t.at))+(t.reason?note(t.reason):'')+
         (r?GeoText.md(r.summary)+repeat+GeoText.md(r.risk):'')+
         (evidence?detail('核对来源和原始结果',evidence):'')+
         (r?.proposal&&t.kind==='suggest'?row(esc(r.proposal)+btn('adopt','另存对照提案',k)):'')+
         (t.shared?note('已审核进入行业库')+(admin()?btn('withdraw','撤回共享',k):''):admin()&&ok&&words.length&&!t.retired?
           detail('选择可共享的公开线索',note('逐条确认与业务相关且不含私有信息。重复出现仅用作复测线索。')+words.map((x,i)=>tick(k+i,x)).join('')+btn('publish','审核并加入行业库',k,true)):'')+
         row((['hold','draft'].includes(t.state)?btn('queue','加入队列',k,true):'')+
         (['queued','draft'].includes(t.state)?btn('hold','暂缓',k):'')+
         (['queued','hold','draft'].includes(t.state)?btn('pin',t.pin?'取消置顶':'置顶',k)+btn('closeTask','结束课题',k):'')+
         (t.state!=='queued'?btn('edit',r?'复测或修订':'修订',k):'')));
     }).join('');
 }
 function add(){
   const b=data.budget,t=draft;
   return block('研究一个可核实的问题',note('不绑定客户。请只填写可公开检索的内容，不带入私有资料。')+
     '<div class="st-grid">'+field('area','地域',t.area||b.area)+field('industry','行业',t.industry||b.industry)+'</div>'+
     field('seed','公开搜索词',t.seed)+field('question','研究问题',t.question)+field('why','研究原因与停止条件',t.why)+
     select('kind','最小验证组',kinds,t.kind)+tick('public','确认搜索词可公开使用')+
     note('公开联想一次核对两个渠道。模型对照使用独立的非联网请求。整组收齐即停，重测另存。')+btn('propose','保存提案','',true));
 }
 function library(){
   return block('已审核的公开依据',note('仅显示获准复用的公开联想。研究问题、原始回答、客户资料与销售备注分开保存。')+
     (data.context?note('当前项目 · '+data.context.brand+'　已挂接 '+data.context.refs.length+' 组。切换后按项目重新核对。'):note('从获授权的客户项目打开后可挂接公开依据。')))+
     data.library.map(t=>block(t.seed+' · '+t.area+t.industry,note(time(t.at)+' · '+t.summary)+'<p>'+esc(t.common.join('、'))+'</p>'+
       note('已确认跨渠道或同源复测重现　'+(t.stable.join('、')||'暂无'))+
       (admin()&&data.context?(data.context.refs.some(x=>x.id===t.id)?'<b>已挂接当前项目</b>':btn('attach','挂接当前项目',t.id)):'')+
       (data.leads&&t.stable.length?detail('提名待验证对象',field('goal'+t.id,'需要进一步核验的问题','消费者能否核实'+t.seed+'的服务入口与实际运营主体？')+btn('nominate','提交线索',t.id)):'')
     )).join('');
 }
 function leads(){
   return block('商机与售前',note('从行业库提名。商机价值不影响研究结论。禁止自动联系与报价。')+btn('tab','查看行业库','library'))+
     data.leads.map(l=>{
       const refs=l.refs.map(id=>data.library.find(t=>t.id===id)).filter(Boolean),d=data.drafts?.find(x=>x.source===l.id);
       const states=['候选','暂缓','排除','售前','成交待交接'];
       return block(l.brand+' · '+l.status,'<p>'+esc(l.goal)+'</p>'+note('负责人 '+l.owner+'　'+l.area+' / '+l.industry)+
         refs.map(t=>note(time(t.at)+'　'+t.stable.join('、'))).join('')+
         note(refs.length!==l.refs.length?'存在已撤回的依据，禁止交接。':'联想无法证明存在投诉、客户流失或购买意愿。先核对服务入口、同名对象和证据出处。')+
         select('status'+l.id,'阶段',Object.fromEntries(states.map(x=>[x,x])),l.status)+field('note'+l.id,'仅销售可见的备注',l.note)+
         row(btn('sale','保存跟进',l.id,true)+(admin()&&(l.status==='成交待交接'||(l.status==='售前'&&l.goal.startsWith('【内部测试】')))&&!d?btn('draft',l.status==='售前'?'演练交接':'建立交接草稿',l.id):''))+
         (d?detail(d.rehearsal?'测试交接 · 未成交':'交接草稿 · 已剔除内部备注',esc(d.brand+' / '+d.goal)+note(d.refs.map(x=>x.summary).join(' '))+
             (data.context?btn('transfer','带入新项目表单',d.id):note('请从获授权项目进入再交接。'))):''));
     }).join('');
 }
 function budget(){
   const b=data.budget;
   return block('团队独立额度',note('每次覆盖完整对照组。无费用上界不派发付费任务。修改额度不重置已占用次数。')+
     '<div class="st-grid">'+field('area','地域',b.area)+field('industry','行业',b.industry)+'</div>'+
     field('seeds','允许的公开搜索词，逗号分隔',b.seeds?.join('，'))+
     row(field('calls','总次数',b.calls??0,'number')+field('each','单项上限',b.each??2,'number')+field('hours','有效小时',1,'number')+field('fen','总额（分）',b.fen??0,'number'))+
     (data.rate?tick('paid','允许付费模型，每次最多 '+data.rate+' 分',b.kinds?.includes('suggest'))+tick('auto','允许根据公开结果自动拟一道题，再做三模型对照',b.auto):note('模型费用上限未核定。'))+
     tick('renew','开启新一期，保留历史账目')+btn('grant','确认授权','',true))+
     block('操作记录',data.audit.map(x=>note([time(x.at),x.user,x.op,x.ref.slice(-8)].join('　'))).join(''));
 }

 function render(){
   clearTimeout(timer);
   const visible=data?Object.keys(tabs).filter(k=>k==='library'||(k==='leads'?data.leads:k==='budget'?admin():data.topics)):[];
   if(data&&!visible.includes(page))page=visible[0];
   dialog.innerHTML='<header><strong>团队研究空间</strong><button type="button" class="guide-trigger" data-guide="'+(data?page:'login')+'">指引</button>'+(data?esc(data.user.name)+btn('logout','退出'):'')+btn('dismiss','关闭')+'</header>'+
     (data?'<nav>'+visible.map(k=>btn('tab',tabs[k],k,page===k)).join('')+btn('refresh','刷新')+'</nav>':'')+
     '<div role="alert" id="tm-alert">'+esc(error)+'</div><div class="team-scroll">'+(data?({team,add,library,leads,budget})[page]():login())+'</div>';
   if(data&&page==='team'&&data.topics?.some(t=>t.state==='queued'&&!t.reason)&&dialog.open){
     timer=setTimeout(()=>{if(!busy&&!dialog.querySelector('details[open]'))refresh();},2300);
   }
 }
 async function refresh(){
   const id=++seq;
   try{
     let r=await api('read');
     if(ctx&&['admin','research'].includes(r.user.role)){
       try{r=await api('read',{context:ctx});}catch{ctx=null;}
     }
     if(id===seq)data=r;
   }catch(e){if(id===seq){error=e.message;data=null;}}
   if(id===seq&&dialog.open)render();
 }
 function close(){clearTimeout(timer);seq++;dialog.close();dialog.innerHTML='';data=ctx=null;draft={};}
 async function open(k,ticket){
   page=k;error='';data=null;
   ctx=window.Study?.stageId()?{project:Study.project(),stage:Study.stageId()}:null;
   dialog.showModal();dialog.innerHTML='<header>正在核对团队身份…</header>';
   if(ticket){try{await api('login',{ticket});}catch(e){error=e.message;render();return;}}
   await refresh();
 }
 window.GeoTeam5=open;
 dialog.addEventListener('cancel',e=>{e.preventDefault();close();});
 document.addEventListener('geo-context',()=>{if(dialog.open&&ctx)close();});
 window.addEventListener('hashchange',()=>{if(dialog.open)close();});
 document.addEventListener('click',e=>{const b=e.target.closest('[data-team]');if(b)open(b.dataset.team);});
 dialog.addEventListener('click',async e=>{
   const b=e.target.closest('[data-tm]');if(!b||busy)return;
   const a=b.dataset.tm,k=b.dataset.id;
   error='';
   if(a==='dismiss')return close();
   if(a==='refresh')return refresh();
   if(a==='tab'){page=k;draft={};return render();}
   if(a==='transfer'){
     const d=data.drafts.find(x=>x.id===k);
     if(!ctx||ctx.project!==Study.project()||ctx.stage!==Study.stageId())return;
     if(!confirm('仅将公开对象和研究问题带入表单。确认项目授权且不含内部资料后再点击完善品牌档案。'))return;
     try{
       const fresh=await api('read',{context:ctx});
       if(!fresh.drafts?.find(x=>x.id===d.id)||fresh.context?.stage!==Study.stageId())throw Error('草稿或项目授权已变化');
       close();await Study.prefill(d.brand,d.goal);
     }catch(e){error=e.message;if(dialog.open)render();}
     return;
   }
   const t=data?.topics?.find(x=>x.id===k);
   if(a==='edit'||a==='adopt'){
     draft=a==='edit'?t:{...t,id:'',kind:'compare',question:t.result.proposal,why:t.jobs[0].result.why};
     page='add';return render();
   }
   busy=true;
   try{
     if(a==='logout'||a==='login'){
       await api(a,{ticket:val('ticket')});
       if(a==='logout'){data=null;return render();}
       return await refresh();
     }
     let args={id:k,key:crypto.randomUUID(),rev:data.rev};
     if(a==='propose'){
       if(!$('public').checked)throw Error('请确认可公开使用');
       Object.assign(args,{area:val('area'),industry:val('industry'),seed:val('seed'),kind:val('kind'),question:val('question'),why:val('why'),public:true,parent:draft.id});
     }
     if(a==='grant'){
       Object.assign(args,{area:val('area'),industry:val('industry'),seeds:val('seeds').split(/[，,]/).map(v=>v.trim()),auto:!!$('auto')?.checked,paid:!!$('paid')?.checked,renew:$('renew').checked});
       for(const key of ['fen','each','hours','calls'])args[key]=Number(val(key));
     }
     if(a==='publish')Object.assign(args,{selected:t.result.items.filter((v,i)=>$(k+i).checked),reviewed:true});
     if(a==='nominate')Object.assign(args,{brand:data.library.find(x=>x.id===k).seed,goal:val('goal'+k)});
     if(a==='attach')Object.assign(args,ctx);
     if(a==='draft')args.rehearsal=data.leads.find(x=>x.id===k)?.status==='售前';
     if(a==='sale')Object.assign(args,{note:val('note'+k),status:val('status'+k)});
     if(['grant','resume','withdraw','closeTask','draft','publish'].includes(a)&&!confirm('确认执行「'+b.textContent+'」？'))return;
     await api(a==='closeTask'?'close':a,args);
     if(a==='propose'||a==='grant'){page='team';draft={};}
     if(a==='nominate')page='leads';
     await refresh();
   }catch(e){error=e.message;if(!data)render();else $('alert').textContent=error;}
   finally{busy=false;}
 });
 const m=location.hash.match(/^#office=([\w-]{54})$/);
 if(m){
   history.replaceState(null,'',location.pathname);
   window.addEventListener('geo-login',()=>open('team',m[1]),{once:true});
 }
})();
