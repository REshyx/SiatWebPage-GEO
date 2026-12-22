/* Cross-batch views share one project selection. Writes always target the active stage. */
window.Suite=(()=>{
'use strict';
const $=id=>document.getElementById(id),E=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
md=x=>GeoText.md(String(x||'')),note=x=>'<p class="s-note">'+E(x)+'</p>',row=x=>'<div class="s-row">'+x+'</div>',block=(name,x)=>'<section class="s-group"><h4>'+E(name)+'</h4>'+x+'</section>',
b=(k,t,id='')=>'<button type="button" data-read data-six="'+E(k)+'" data-id="'+E(id)+'">'+E(t)+'</button>',
option=(k,t,x)=>'<option value="'+E(k)+'" '+(k===x?'selected':'')+'>'+E(t)+'</option>',
select=(k,t,list,x)=>'<label>'+E(t)+'<select name="'+k+'">'+list.map(v=>Array.isArray(v)?option(v[0],v[1],x):option(v,v,x)).join('')+'</select></label>',
field=(k,t,v='',type='text',req=false)=>'<label>'+E(t)+(type==='area'?'<textarea rows="4" name="'+k+'" '+(req?'required':'')+'>'+E(v)+'</textarea>':'<input name="'+k+'" type="'+type+'" value="'+E(v)+'" '+(req?'required':'')+' '+(type==='number'?'min="0"':'')+'>')+'</label>',
check=(k,t,v='',yes=false)=>'<label class="s-check"><input type="checkbox" name="'+E(k)+'" value="'+E(v)+'" '+(yes?'checked':'')+'>'+E(t)+'</label>',
unique=a=>[...new Set(a.filter(Boolean))],tot=(a,k)=>a.reduce((v,x)=>v+Number(x[k]||0),0),
date=x=>new Date(x).toLocaleDateString('sv-SE',{timeZone:'Asia/Shanghai'}),today=()=>date(Date.now()),offset=n=>date(Date.now()+86400000*n),
time=x=>new Date(x).toLocaleString('sv-SE',{timeZone:'Asia/Shanghai'}).slice(0,16),
model=x=>({ark:'豆包',deepseek:'DeepSeek',qwen:'千问'})[x?.split('/')[0]]||x||'未知',
desc=a=>[a.code||a.qid,model(a.model),a.question].join(' · '),full=a=>b('raw',desc(a),(a.stage||s.id)+'/'+a.id),
J=k=>(s?.journal||[]).filter(x=>x.kind===k),L=k=>(s?.ledger||[]).filter(x=>x.op===k),A=()=>Object.values(s.answers),
fresh=(list,key)=>Object.values(Object.fromEntries(list.map(x=>[key(x),x]))),facts=()=>fresh(J('fact'),x=>x.name),
find=(a,k)=>a.find(x=>x.id===k),entries=a=>a.map(x=>[x.id,x.title||x.text||x.name]),answers=a=>a.map(x=>[x.id,desc(x)]),
empty=note('本范围暂无记录'),link=x=>/^https?:\/\//i.test(x)?'<a rel="noopener noreferrer" target="_blank" href="'+E(x)+'">'+E(x)+'</a>':E(x),
range=(start=offset(-30),end=today())=>field('start','从',start,'date',true)+field('end','至',end,'date',true),
inside=(d,v)=>d>=v.start&&d<=v.end,read=f=>Object.fromEntries(new FormData(f)),
download=async(type,params={})=>{
 const url=api.url('suite/'+type)+'&'+new URLSearchParams(params);
 if(/Android.*; wv\)/i.test(navigator.userAgent)){location.assign(url);return;}
 try{
  const response=await GeoAccess.request(url,{cache:'no-store'});
  if(!response.ok||!response.headers.get('content-disposition'))throw Error('下载失败，请刷新项目后重试');
  const a=document.createElement('a');a.download=({template:'导入模板.csv',questions:'仿真题单.json',batches:'原始记录.json',public:'对外摘要.md',internal:'研究简报.md'})[type];
  a.href=URL.createObjectURL(await response.blob());document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
 }catch(e){error(e);}
};
// The installed shell signals Back by clearing the project hash.
window.addEventListener('hashchange',event=>{
 if(!/Android.*; wv\)/i.test(navigator.userAgent)||location.hash||!project||!box.open)return;
 event.stopImmediatePropagation();
 history.replaceState(history.state,'',event.oldURL);
 box.close();
},true);
const box=document.createElement('dialog');box.id='suite';document.body.append(box);
let api,s,project,chosen=[],batches=[],works=[],pickDate='',pickTask='',quick=localStorage.getItem('geo.common')==='yes',creative='library',activeTab='',owner='',busy=false;
const selected=()=>batches.filter(t=>chosen.includes(t.id)),obs=()=>selected().flatMap(t=>t.answers),go=k=>{box.close();return Geo5.go(k);},
load=async()=>{const sid=s.id,r=await api.get('suite');if(s?.id!==sid)throw Error('委托已切换');batches=r.batches;},
media=async()=>{const sid=s.id,r=await api.get('content');if(s?.id!==sid)throw Error('委托已切换');works=r.items;},
getRaw=async key=>{const [sid,id]=key.split('/');return (await api.get('observations/'+encodeURIComponent(id),sid)).item;},
save=async(op,v={},target='',next='')=>{if(owner!==s.id+'@'+s.rev)throw Error('数据已变化，请重新打开');await api.save({op,...v},target);box.close();if(next)await run(next);},
show=(title,body)=>{
 owner=s.id+'@'+s.rev;
 box.innerHTML='<header><strong>'+E(title)+'</strong>'+b('close','关闭')+'</header><div class="s-body">'+body+'</div><footer role="alert"></footer>';
 if(!box.open)box.showModal();box.querySelector('.s-body').scrollTop=0;
},
error=e=>{if(box.open)box.querySelector('footer').textContent=e.message;else alert(e.message);},
form=(title,h,fn,submit='保存')=>{
 show(title,'<form>'+h+'<div class="s-actions"><button class="s-primary">'+E(submit)+'</button></div></form>');
 const f=box.querySelector('form');
 f.onsubmit=async e=>{e.preventDefault();if(busy)return;busy=true;try{await fn(read(f),new FormData(f));}catch(e){error(e)}finally{busy=false;}};
 return f;
},
panel=(title,h,fn)=>{
 show(title,'<form class="s-controls">'+h+'</form><article></article>');
 const f=box.querySelector('form'),el=box.querySelector('article');
 const update=()=>{try{el.innerHTML=fn(read(f))||empty;}catch(e){error(e)}};
 f.onsubmit=e=>e.preventDefault();f.oninput=update;f.onchange=update;update();return f;
};
const actions={
 scope:'scope signals history',docs:'history',facts:'fact verify impact',pool:'map signals demand',sample:'swap export',answer:'compare external verify export',
 plan:'tasks budget scope history',log:'budget tasks history',behavior:'bank map demand',recall:'trace compare external',roles:'entities verify compare',special:'trace entities convert',
 strategy:'tasks convert review online',evidence:'trace sources verify impact',content:'convert attach bind review online',monitor:'schedule online stats external',compare:'compare trend verify online',books:'brief reports models',versions:'reports review impact',editions:'models brief reports',report:'models reports',methods:'tasks budget'
},titles={history:'历史回放',scope:'范围与修订',signals:'联想去噪',batch:'新建批次',tasks:'关联任务',budget:'用量与预算',bank:'原问题库',reuse:'复用题目',map:'原问反查',swap:'替换与回退',export:'批量导出',compare:'两期对照',external:'App / Web 样本',entities:'实体归并',trace:'检索路径',sources:'同源与主张',fact:'核验事实',verify:'自动取证',impact:'变更影响',models:'模型分工',brief:'跨批次简报',reports:'简报与审读',convert:'发现转创作',review:'验收与退改',attach:'补挂依据',bind:'片段与事实',online:'上线回查',schedule:'计划与限额',stats:'引荐与播放',trend:'平台趋势',demand:'漏题分析'};
function draw(stage,p){
 if(project!==p||s?.id!==stage?.id){box.close();chosen=[stage?.id].filter(Boolean);batches=[];works=[];pickDate=pickTask='';}
 s=stage;project=p;
}
const task=a=>a.kind==='collect'?'首答 · 分片 '+((s.cells.find(j=>j.id===a.id)?.batch||0)+1):a.kind==='repeat'?'复测':'追问';
function header(k,detail){
 activeTab=k;
 if(!s||k==='create')return '';
 const tools=(actions[k]||'').split(' ').filter(Boolean);
 let h='<div class="s-strip">'+b('history',(s.taskName||s.brand)+' · '+chosen.length+' 批 ▾')+b('assistant','交给 AI')+b('quick',quick?'切到专业':'切到常用')+'<button class="s-all" data-go5="more" type="button">全部模块 ▾</button></div>';
 if(['pool','sample'].includes(k))return h.slice(0,-6)+(quick?b('more','更多操作'):tools.map(id=>b(id,titles[id])).join(''))+'</div>';
 if(detail)return h+'<div class="s-strip">'+b('geo','地域与改判记录',detail.id)+b('trace','检索路径',detail.id)+b('compare','两期对照')+b('convert','转创作',detail.id)+'</div>';
 h+='<div class="s-strip">'+tools.slice(0,quick?2:tools.length).map(k=>b(k,titles[k])).join('')+(quick&&tools.length>2?b('more','更多操作'):'' )+'</div>';
 if(k==='answer')h+='<div class="s-strip" id="scope51">'+field('date','日期',pickDate,'date')+select('task','任务',[['','全部任务'],...unique(A().map(task))],pickTask)+b('reset','清除')+'</div>';
 if(k==='scope')h+=note([s.region,s.store,s.matter,s.aliases?.join('、'),s.counter&&'反例 '+s.counter].filter(Boolean).join(' · '));
 if(k==='books'||k==='versions')h+=L('brief').slice(-4).reverse().map(r=>row(b('print',r.title,r.id)+E(r.start+' — '+r.end))).join('');
 if(k==='monitor')h+=Object.values(s.schedules||{}).map(x=>row(E(x.status+' · '+x.text+' · '+x.date+' · '+x.used+'/'+x.limit)+' '+b('editplan','编辑',x.target))).join('');
 if(k==='strategy'||k==='plan')h+=L('task').slice(-5).map(r=>row(b('review',r.title,r.id)+E(state(r.id)+' · '+r.steps))).join('');
 if(chosen.length>1&&['answer','recall','behavior','books','editions','compare'].includes(k))h+=row(b('summary','汇总已选 '+chosen.length+' 批')+note('下方单批操作与原有报告使用当前批次。跨批次对照、趋势和简报共用上述选择。'));
 return h;
}
document.addEventListener('change',e=>{if(e.target.closest('#scope51')){if(e.target.name==='date')pickDate=e.target.value;else pickTask=e.target.value;api.redraw();}});
document.addEventListener('click',e=>{const btn=e.target.closest('[data-six]');if(btn){e.preventDefault();run(btn.dataset.six,btn.dataset.id).catch(error);}});
const cap=x=>L('budget').filter(y=>y.target===x.id).at(-1)?.budget??x.budget;
const state=id=>L('work').filter(x=>x.target===id).at(-1)?.status||'待办';
async function run(k,id=''){
 if(k==='close')return box.close();
 if(k==='quick'){quick=!quick;localStorage.setItem('geo.common',quick?'yes':'no');return api.redraw();}
 if(k==='more')return show('本页操作',actions[activeTab].split(' ').map(x=>b(x,titles[x])).join(''));
 if(k==='reset'){pickDate=pickTask='';return api.redraw();}
 if(k==='create')return api.create(creative);
 if(k==='go')return go(id);
 if(k==='open')return go('ref:'+id);
 if(k==='assistant')return go('ask:围绕「'+(s.taskName||s.brand)+'」的'+(Geo5.titles[activeTab]||'项目工作')+'，根据现有证据和未完成任务，给出下一步、关联工作与预计请求次数。请标明需要我确认的地方。');
 if(k==='switch'){box.close();const el=$('st-switch');el.value=id;el.dispatchEvent(new Event('change')) ;return;}
 if(k==='raw'){const a=await getRaw(id);return show(a.question,note(model(a.model)+' · '+time(a.at)+' · '+a.label)+md(a.answer)+a.refs.map(x=>row(link(x.url||x.title))).join('')+(id.startsWith(s.id+'/')?b('open','查看原始记录',a.id):'')+b('compare','返回对照'));}
 if(['history','summary','export','bank','reuse','demand','external','compare','trend','attach','brief','convert','tasks'].includes(k))await load();
 if(['budget','review','audit','bind','part','impact','online','stats','revise'].includes(k))await media();
 if(k==='history'){
  const f=form('选择样本与历史回放',field('day','按任务日期查找','','date')+note('当前批次始终保留。回放只读取历史快照，不发起模型请求。')+b('batch','＋ 同委托新批次')+b('fork','＋ 修订范围')+b('export','导出已选')+b('summary','汇总已选')+batches.map(t=>'<section class="s-row" data-day="'+E(t.date)+'">'+check('ids',t.name,t.id,chosen.includes(t.id))+E(' '+t.date+' · '+t.answers.length+' 答 · '+(t.group===s.engagement?'本委托':'其他委托'))+note(t.goal)+b('replay','只读回放',t.id)+(s.id===t.id?'当前 · 正式':b('switch','切为当前',t.id))+'</section>').join(''),(v,fd)=>{chosen=unique([s.id,...fd.getAll('ids')]);box.close();api.redraw();},'应用于研究与简报');
  f.onchange=()=>{chosen=unique([s.id,...new FormData(f).getAll('ids')]);api.redraw();};
  f.elements.day.onchange=e=>f.querySelectorAll('[data-day]').forEach(el=>el.hidden=!!e.target.value&&el.dataset.day!==e.target.value);return;
 }
 if(k==='summary')return show('选中样本 · '+obs().length+' 答',selected().map(t=>block(t.name,note(t.date+' · '+t.pool.length+' 题 · 首答 '+t.answers.filter(a=>a.kind==='collect').length+' / 应采 '+t.expected)+b('replay','历史回放',t.id))).join('')+b('compare','两期对照')+b('trend','趋势')+b('brief','出简报'));
 if(k==='replay'){
  const t=(await api.get('workspace',id)).stage;
  return show('只读回放 · '+(t.taskName||t.brand),note(t.goal)+md(t.brief)+block('资料快照',t.attachments.map(x=>note(x.name+' · '+x.chars+' 字 · '+x.hash.slice(0,10))).join(''))+block('仿真原问与题单',t.raw.map(x=>note(model(x.model)+' · '+x.id+' '+x.text)).join('')+t.manifests.map(x=>row(E(time(x.at)+' · '+x.rows.map(q=>q.id).join('、')))).join(''))+block('原始记录',Object.values(t.answers).map(x=>row(full({...x,stage:id}))).join(''))+block('操作记录',t.events.map(x=>note(time(x.at)+' · '+x.text)).join(''))+b('history','返回样本范围'));
 }
 if(k==='export'){
  if(chosen.length>40)throw Error('每次最多导出 40 批');
  return download('batches',{ids:chosen.join(',')});
 }
 if(['scope','fork','batch'].includes(k)){
  let copy=k!=='scope'||s.cells.length||s.raw.length||A().length;
  let op=k==='batch'?k:copy?'fork':'scope';
  const inputs=field('taskName','任务名称',op==='scope'?s.taskName||s.brand:s.brand+(k==='batch'?' 复采':' 范围修订'), 'text',true)+field('taskDate','任务日',today(),'date',true)+
   field('goal','研究目标',s.goal,'area',true)+field('region','地域',s.region)+field('store','门店',s.store)+field('matter','适用事项',s.matter)+field('aliases','品牌别名 · 逗号分隔',s.aliases?.join('、'))+field('exclude','排除',s.exclude)+field('counter','反例与边界',s.counter,'area')+
   (copy?block('沿用资料摘录',s.attachments.map(x=>check('copies',x.name+' · '+x.chars+' 字',x.name,true)).join('')||empty):'')+'<article></article>';
  const f=form(k==='batch'?'新批次 · 沿用题库':copy?'另存为同一委托的修订版':'业务范围',inputs,(v,fd)=>save(op,{...v,copies:fd.getAll('copies')},op==='batch'?'sample':'scope'),copy?'确认另存，不调用模型':'更新');
  const impact=()=>{const v=read(f),diff=['goal','region','aliases','matter','counter','store','exclude'].filter(i=>(v[i]||'')!==(i==='aliases'?s.aliases?.join('、')||'':s[i]||''));
   const removed=copy?s.attachments.filter(x=>!new FormData(f).getAll('copies').includes(x.name)):[];
   const changed=diff.length||removed.length,aliases=diff.includes('aliases'),regional=diff.some(x=>['store','region','matter'].includes(x));
   const groups={'复用':[],'重判':[],'新采':[],'待确认':[]};
   for(const a of A().filter(a=>a.kind==='collect')){
    const key=op==='batch'?'新采':regional&&(v.region&&a.geo&&a.geo!==v.region||v.store&&a.store&&a.store!==v.store)?'新采':!a.reviewed||a.truncated||changed&&!aliases?'待确认':aliases?'重判':'复用';
    groups[key].push(a);
   }
   f.querySelector('article').innerHTML=note('变更 '+diff.length+' 项，移除 '+removed.length+' 份摘录。保留历史证据。以下是建议范围，新版不会自动发起请求。')+Object.entries(groups).map(([key,xs])=>'<details><summary>'+key+' · '+xs.length+' 答'+(key==='新采'?' · 预计 '+xs.length+' 次':key==='重判'?' · 人工 0 次，模型约 '+Math.ceil(xs.length/3)+' 次':'')+'</summary>'+xs.map(x=>note(desc(x))).join('')+'</details>').join('');};f.oninput=impact;impact();return;
 }
 if(k==='signals'){
  const xs=s.signals.flatMap(t=>t.items.map(text=>({source:t.channel,text})));
  if(!xs.length)return show('联想去噪',note('本批未采集公开联想。可在品牌档案的业务发现中启用。')+b('go','品牌档案','scope'));
  const f=form('联想去噪与恢复',select('index','原始信号',xs.map((x,i)=>[i,x.source+' · '+x.text]))+select('status','决策',['采用','噪声','排除','恢复'])+field('reason','判断依据','','area',true)+block('历次处理',L('decision').map(x=>row(E(x.source+' · '+x.text+' · '+x.status)+md(x.reason))).join('')),(v)=>save('decision',{...v,...xs[v.index]},'','signals'));
  return;
 }
 if(k==='cap'){
  const x=find(L('task'),id);return form('调整任务预算 · '+x.title,field('budget','新上限 · 不修改已发请求或自动授权',cap(x),'number',true)+field('reason','调整原因','','area',true)+L('budget').filter(y=>y.target===id).map(y=>note(time(y.at)+' · '+y.budget+' 次 · '+y.reason)).join(''),v=>save('budget',{...v,target:id},'','budget'));
 }
 if(k==='tasks'||k==='budget'){
  const jobs=s.grants.map(g=>{let js=s.cells.filter(x=>x.grant===g.id);
   return row(E(time(g.at)+' · '+(g.kind||g.scope)+' · 上限 '+g.cap+' / 已发 '+js.filter(x=>x.attempt).length+' / 预留 '+js.filter(x=>x.state==='queued').length+' / 未知 '+js.filter(x=>x.state==='unknown').length+' / 已释放 '+js.filter(x=>['cancelled','skipped','blocked'].includes(x.state)).length)+(js.some(j=>j.state==='queued')?b('go','暂停后可取消待发','log'):''));
  }).join('');
  if(k==='budget')return show('用量与预算',note('模型按请求计数，未结算金额不估填。任务清单为计划值，执行前另行授权。')+block('计划与变更',L('task').map(x=>row(E(x.title+' · '+cap(x)+' 次 · '+state(x.id))+b('cap','变更预算',x.id))).join('')||empty)+block('委托授权',jobs||empty)+block('媒体 · 已记录 ¥'+tot(works,'cost').toFixed(2),works.map(x=>note(x.title+' · '+x.status+' · '+(x.cost?'¥'+x.cost:'未计费或待结算'))).join('')));
  const steps=[['pool','仿真'],['sample','采集'],['special','专项'],['copy','图文'],['image','配图'],['video','分镜'],['compare','复验'],['books','报告']];
  return form('关联任务与变更预算',field('title','任务名称','','text',true)+field('text','范围、依赖与验收条件','','area',true)+steps.map(x=>check('step',x[1],x[0])).join('')+field('budget','计划次数 · 不自动派发',0,'number',true)+block('任务清单',L('task').map(t=>row(E(t.title+' · '+state(t.id)+' · '+cap(t)+' 次')+md(t.text)+t.steps.split(',').map(k=>b('go',Geo5.titles[k],k)).join('')+b('cap','预算',t.id)+b('review','跟进',t.id)+b('go','AI 统筹','ask:'+t.text+' 请按 '+t.steps.split(',').map(x=>Geo5.titles[x]).join('、')+' 梳理可执行任务，总预算不超过'+cap(t)+'次，先确认。'))).join('')||empty),(v,fd)=>save('task',{...v,steps:fd.getAll('step').join(',')},'','tasks'),'加入清单');
 }

 if(k==='map'||k==='mapto'){
  const chosen=s.manifests.at(-1)?.rows||[];
  const qfor=r=>s.pool.find(q=>q.members?.includes(r.id)||q.id===r.id);
  return panel('模型原问 → 候选 → 入选题',select('model','出题方',[['','全部模型'],...s.models])+select('qid','反查候选',[['','全部候选'],...entries(s.pool)],id)+b('questions','导出题单'),v=>{
   const xs=s.raw.filter(x=>(!v.model||x.model===v.model)&&(!v.qid||qfor(x)?.id===v.qid));
   return block('原问分布 · '+xs.length+' 条',bars(xs.map(x=>qfor(x)?.phase||'未归类'))+bars(xs.map(x=>qfor(x)?.intent||'未归类')))+xs.map(x=>{
    const q=qfor(x);return row(E(model(x.model)+' · '+x.id+' '+x.text)+note(q?q.id+' · '+q.text+' · '+(find(chosen,q.id)?'已入选':'未入选'):'未归入候选')+(q?b('mapto','同组原问',q.id):''));
   }).join('')+(v.qid?note(find(s.pool,v.qid)?.why):'');
  });
 }
 if(k==='questions')return download('questions');
 if(k==='swap'){
  const m=s.manifests.at(-1);
  if(!m)return show('预演对照',note('请先预演一次题单。')+b('go','事实采集','sample'));
  const fixed=!!m.started||A().length,checks=s.questionSkill?.review?.checks||[],candidates=s.pool.filter(q=>!find(m.rows,q.id)&&!m.excluded?.includes(q.id));
  const describe=xs=>{let seen=new Set();return xs.map(x=>{const adds=checks.filter(c=>c.ids.includes(x.id)&&!seen.has(c.target));adds.forEach(c=>seen.add(c.target));return row(E((x.base?'基准 · ':'诊断 · ')+x.id+' '+x.text)+note('新增目标 '+adds.length+' · '+adds.map(c=>c.target).join('、')));}).join('');};
  const old=m.rows.filter(x=>!x.base);
  const h=block('当前顺位',describe(m.rows))+block('历史预演',s.manifests.map((x,i)=>row(E('第 '+(i+1)+' 版 · '+x.rows.map(q=>q.id).join('、'))+(fixed||x===m?'':b('restore','还原',x.id)))).join(''));
  if(fixed||!old.length||!candidates.length)return show('基准与诊断题',h+note(fixed?'已执行的题单保持原样。请建新批次再预演。':'需要有可替换的诊断题和未选候选。')+b('batch','新批次'));
  const f=form('逐题替换 · 固定基准',h+select('old','原诊断题',entries(old))+select('new','替换为',entries(candidates))+'<article></article>',v=>save('swap',{...v,manifest:m.id},'sample'),'另存预演');
  const update=()=>{let v=read(f),xs=m.rows.map(q=>q.id===v.old?find(candidates,v.new):q),hit=(list,c)=>list.some(x=>c.ids.includes(x.id));
   f.querySelector('article').innerHTML=note('替换前后 · '+checks.filter(c=>hit(m.rows,c)).length+' → '+checks.filter(c=>hit(xs,c)).length+' / '+checks.length)+checks.filter(c=>hit(m.rows,c)!==hit(xs,c)).map(c=>row(E((hit(xs,c)?'新增 · ':'失去 · ')+c.target))).join('')+describe(xs);};f.onchange=update;update();return;
 }
 if(k==='restore')return save('restore',{manifest:id},'sample');
 if(k==='reuse'){
  const f=form('从本项目题库复用',select('source','来源批次',entries(batches),s.id)+'<article></article>'+note('不改变已预演的版本。已冻结时先建新批次。')+b('batch','同委托新批次'),(v,fd)=>save('reuse',{source:v.source,keys:fd.getAll('keys')},'pool'),'加入候选');
  const update=()=>{let t=find(batches,f.elements.source.value);f.querySelector('article').innerHTML=[...t.pool,...t.records.filter(x=>x.op==='bank')].map(q=>check('keys',q.text,q.id)).join('')||empty;};f.elements.source.onchange=update;update();return;
 }
 if(k==='bank'||k==='demand'){
  const list=selected().flatMap(t=>[...t.records.filter(x=>x.op==='bank'),...t.journal.filter(x=>x.kind==='signal').map(x=>({...x,count:1,date:date(x.at)}))].map(x=>({...x,sid:t.id,cluster:t.records.filter(y=>y.op==='cluster'&&y.target===x.id).at(-1)?.cluster||x.cluster})));
  return panel('真实原问与漏题',range()+select('source','渠道',[['','全部'],...unique(list.map(x=>x.source))])+select('model','仿真方',[['','全部模型'],...s.models])+b('import','批量导入','bank')+b('reuse','复用')+b('cluster','人工归簇'),v=>{
   let xs=list.filter(x=>inside(x.date,v)&&(!v.source||v.source===x.source)),raw=s.raw.filter(x=>!v.model||x.model===v.model),miss=0;
   const html=xs.map(x=>{const near=s.pool.filter(q=>raw.some(r=>q.members?.includes(r.id))&&(q.id===x.qid&&x.sid===s.id||q.text===x.text||x.cluster&&x.cluster===(L('cluster').filter(y=>y.target===q.id).at(-1)?.cluster||q.intent)));
    if(!near.length)miss++;
    return row(E(x.text)+note(x.source+' · '+x.date+' · '+x.count+' 条 · '+(x.cluster||'未归簇')+' · '+(near.length?'对应 '+near.map(q=>q.id).join('、'):'疑似漏题'))+(x.sid===s.id&&x.op==='bank'?b('cluster','归簇',x.id):''));}).join('');
   return note('真实样本 '+tot(xs,'count')+' · 疑似漏题 '+miss+' 组 · 按原文、已绑定候选与人工词簇匹配，待人工确认')+bars(xs.flatMap(x=>[x.source]))+html;
  });
 }
 if(k==='cluster')return form('人工词簇',select('target','原问或候选',entries([...L('bank'),...s.pool]),id)+field('cluster','词簇名称','','text',true),v=>save(k,v,'','bank'));
 if(k==='import'){
  const spec={bank:'date,source,count,cluster,text',external:'date,client,model,qid,auth,text',site:'date,source,url,bots,visits,leads',metric:'date,publication,views,clicks,leads,plays,complete'}[id].split(',');
  const names={date:'日期 YYYY-MM-DD',source:'来源',count:'样本量',cluster:'词簇',text:'原文',model:'模型',client:'App 或 Web',qid:'题号',auth:'授权依据',url:'页面 URL',bots:'爬虫',visits:'访问',leads:'咨询',publication:'上线编号',views:'曝光',clicks:'点击',plays:'播放',complete:'完播'};
  const sample=id==='external'?s.pool.map(q=>note(q.id+' '+q.text)).join(''):id==='metric'?J('publish').map(p=>note(p.id+' · '+p.title)).join(''):'';
  const f=form('批量导入 · '+({bank:'真实问句',external:'经授权的消费端原答',site:'站点每日增量',metric:'作品每日增量'})[id],note('按列顺序粘贴表格或选择 CSV / TSV。支持带引号的多行原文。每批最多 300 行。')+note(spec.map(x=>names[x]).join(' / '))+b('template','下载表头',id)+'<input type="file" accept=".tsv,.csv,.txt" name="file">'+field('text','数据','','area',true)+sample,v=>{
   let vals=parse(v.text);if(vals[0]?.join(',')===spec.join(','))vals.shift();
   let rows=vals.map((r,i)=>{if(r.length!==spec.length)throw Error('第 '+(i+1)+' 行列数不符');return Object.fromEntries(spec.map((k,j)=>[k,r[j]]));});
   return save(id,{rows},'',id==='metric'||id==='site'?'stats':id);
  },'检查并导入');
  f.elements.file.onchange=async e=>{if(e.target.files[0])f.elements.text.value=await e.target.files[0].text();};return;
 }
 if(k==='template')return download('template',{kind:id});
 if(k==='external')return show('消费端样本 · 独立统计',b('import','导入已授权样本','external')+note('仅使用手动导入的实际记录，不模拟消费端登录。')+selected().map(t=>t.records.filter(x=>x.op==='external').map(x=>block(x.question,note(x.client+' · '+x.model+' · '+x.date+' · 授权 '+x.auth)+'<div class="s-pair"><section>'+md(x.text)+'</section><section>'+t.answers.filter(a=>a.question===x.question).map(a=>b('externalPair','与 '+model(a.model)+' 并排查看',x.id+'/'+a.stage+'/'+a.id)).join('')+'</section></div>')).join('')).join(''));
 if(k==='externalPair'){
  const [key,stage,aid]=id.split('/'),r=find(find(batches,stage).records,key),a=await getRaw(stage+'/'+aid);
  return show(r.question,columns(r.client+' · '+r.model,r.text,'API · '+model(a.model),a.answer));
 }
 if(k==='geo'){
  const a=s.answers[id];
  return form('地域判断与改判历史',note(a.question)+field('geo','原答适用地域',a.geo||s.region,'text',true)+field('store','门店',a.store)+field('reason','判断依据','','area',true)+block('地域历史',L('geo').filter(x=>x.answer===id).map(x=>row(E(time(x.at)+' '+x.geo+' '+x.store)+md(x.reason))).join(''))+block('标签历史',[...a.previous||[],a].map(x=>row(E((x.judgedAt?time(x.judgedAt):'历史')+' · '+x.label)+md(x.quote)+note(x.reason))).join('')),v=>save('geo',{...v,answer:id},'answer'));
 }
 if(k==='compare'){
  const periods=[];
  for(const t of selected()){
   let rounds={};
   for(const a of [...t.answers].sort((a,b)=>a.at.localeCompare(b.at))){
    if(a.kind==='follow')continue;
    const n=a.kind==='collect'?0:(rounds[a.parent]=(rounds[a.parent]||0)+1);
    const key=t.id+'@'+n;
    if(!find(periods,key))periods.push({id:key,name:t.name+(n?' · 第 '+n+' 轮':' · 首答'),items:[]});
    find(periods,key).items.push(a);
   }
  }
  if(periods.length<2)return show('两期对照',note('需要至少两期首答或一次复测。')+b('history','选择批次')+b('go','原答复测','answer'));
  periods.sort((a,b)=>a.items[0].at.localeCompare(b.items[0].at));
  return panel('两期对照 · 同问题、模型与搜索口径',select('a','基线',entries(periods),periods[0].id)+select('b','复查',entries(periods),periods.at(-1).id)+select('group','变化',[['','全部'],'新增','漏测','变好','变差','未变','不可比'])+select('rule','口径',['复核标签','同规则重判 · 品牌字面出现'])+b('trend','平台趋势'),v=>{
   if(v.a===v.b)return note('请选择不同期次。');
   const left=find(periods,v.a).items,right=find(periods,v.b).items,key=x=>JSON.stringify([x.question,x.model]),pairs=unique([...left,...right].map(key)).map(k=>{
    let x=left.find(a=>key(a)===k),y=right.find(a=>key(a)===k),same=x&&y&&['provider','searchMode','mode'].every(k=>x[k]===y[k]),rule=v.rule!=='复核标签';
    const score=a=>!a||a.truncated?null:rule?a.literal==null?null:+a.literal:!a.reviewed?null:({'劝退':-1,'未提及':0,'提及':1,'候选':2,'明确推荐':3})[a.label];
    const i=score(x),j=score(y);
    const label=!x?'新增':!y?'漏测':!same||i==null||j==null?'不可比':i<j?'变好':i>j?'变差':'未变';
    return {label,html:row(E(label+' · '+desc(x||y))+note([x,y].map(a=>a?(rule?(a.literal?'出现':'未出现'):a.label)+' · '+a.searchMode:'缺测').join(' → '))+(x&&y?b('pair','并排全文',[x.stage,x.id,y.stage,y.id].join('/')):full(x||y)))};
   });
   return note('每题每模型限本轮一条。未核对、截断或渠道差异单列，字面重判不改变原判。')+bars(pairs.map(x=>x.label))+pairs.filter(x=>!v.group||v.group===x.label).map(x=>x.html).join('');
  });
 }
 if(k==='pair'){
  const [p,i,q,j]=id.split('/'),[a,d]=await Promise.all([getRaw(p+'/'+i),getRaw(q+'/'+j)]);
  return show(a.question,b('compare','返回对照')+columns(time(a.at)+' · '+a.label,a.answer,time(d.at)+' · '+d.label,d.answer));
 }
 if(k==='trend'){
  const by=selected().flatMap(t=>t.answers.filter(a=>a.kind==='collect').map(a=>({...a,period:date(a.at)}))),dates=unique(by.map(x=>x.period)).sort();
  return show('平台趋势 · 按上海时间',note('仅统计首答。可比集按各期均有的同题、同模型、同检索链路且核定的样本取交集。提及率变化 ≥20 个百分点提示复查。')+unique(by.map(x=>x.model)).map(m=>{
   const sets=dates.map(d=>by.filter(x=>x.period===d&&x.kind==='collect'&&x.model===m)),key=x=>JSON.stringify([x.question,x.searchMode,x.provider,x.mode]),valid=a=>a.reviewed&&!a.truncated&&!['主体待核','待复核'].includes(a.label);
   const common=unique(sets.flat().map(key)).filter(k=>sets.every(xs=>xs.some(x=>valid(x)&&key(x)===k)));
   let prev;
   return block(model(m),sets.map((xs,i)=>{const items=common.map(k=>xs.find(a=>key(a)===k&&valid(a))),p=items.length?Math.round(items.filter(a=>a.label!=='未提及').length/items.length*100):null,alert=p!=null&&prev!=null&&Math.abs(p-prev)>=20;prev=p;return row(E(dates[i]+' · 首答 '+xs.length+' · 可比 '+items.length+' · 提及 '+(p==null?'未知':p+'%')+(alert?' ⚠ 漂移待核':''))+(p==null?'':'<progress max="100" value="'+p+'"></progress>'));}).join(''));
  }).join(''));
 }

 if(k==='trace'){
  if(!A().length)return show('检索路径',empty);
  return panel('原问、检索词与来源重合度',select('a','原问',answers(A()),id)+select('b','对照原问 / 改写 / 复测',answers(A()),A()[1]?.id),v=>{
   const left=s.answers[v.a],right=s.answers[v.b],urls=a=>unique(a.sources5.map(x=>x.url)),l=urls(left),r=urls(right),all=unique([...l,...r]),n=l.filter(x=>r.includes(x)).length;
   return note((left.question===right.question?'同句':'不同问法')+' · 可见来源交集 '+n+' / 并集 '+all.length+' · '+(l.length&&r.length?Math.round(100*n/all.length)+'%':'未知')+'。平台未返回的检索候选与主张支持均为未知。')+b('sources','核定主张与同源')+[left,right].map(a=>block(desc(a),full(a)+note('检索词 · '+(a.queries?.join(' / ')||'未知'))+note('可见来源 '+a.sources5.length+' · '+a.searchMode)+a.sources5.map(x=>row(E((x.depth==='cited'&&x.via!=='text'?(x.bound?'正式引用':'正式引用 · 定位未知'):x.depth==='fetched'?'读取页面':'可见候选 / 引用位置未知')+' · '+(x.title||x.domain))+' '+link(x.url)+note(L('evidence').filter(y=>y.url===x.url&&y.answer===a.id).at(-1)?.claim||'主张支持未知'))).join(''))).join('');
  });
 }
 if(k==='entities'){
  const list=fresh(L('entity'),x=>x.name),names=x=>[x.name,...x.aliases.split(/[,，、\n]/).map(y=>y.trim()).filter(Boolean)],groups={};
  for(const a of A())for(const name of unique([...(a.other||[]),...(a.reviewed&&!['未提及','主体待核','待复核'].includes(a.label)?[s.brand]:[])])){
   const key=list.find(x=>names(x).includes(name))?.name||name;
   (groups['#'+key]??=new Set()).add(a);
  }
  return form('实体归并与选择依据',field('name','标准名称','','text',true)+field('aliases','别名 · 同名重填可取消旧映射')+field('reason','选择或拆分依据','','area',true)+Object.entries(groups).map(([key,set])=>block(key.slice(1)+' · '+set.size+' 答',note(list.find(x=>x.name===key.slice(1))?.reason)+[...set].map(a=>row(full(a)+md(a.reason))).join(''))).join(''),v=>save('entity',v,'','entities'));
 }
 if(k==='sources'){
  const list=A().flatMap(a=>a.sources5.map(x=>({...x,a})));
  if(!list.length)return show('同源与主张',empty);
  const latest=fresh(L('evidence'),x=>JSON.stringify([x.answer,x.url,x.claim])).filter(x=>x.end>=today());
  const f=form('逐主张去重 · 同文与机构',note('建议按标题和域名合并。请复核后确认，拆分时更改同文组或机构名。')+select('ix','原答和链接',list.map((x,i)=>[i,x.a.code+' · '+(x.title||x.url)]))+field('group','同文组','','text',true)+field('org','机构','','text',true)+field('claim','可支持的主张','','area',true)+field('end','有效至',offset(90),'date',true)+block('有效主张',unique(latest.map(x=>x.claim)).map(c=>{let xs=latest.filter(x=>x.claim===c);return row(E(c+' · '+unique(xs.map(x=>x.group)).length+' 同文组 / '+unique(xs.map(x=>x.org)).length+' 机构')+xs.map(x=>note(x.group+' · '+x.org+' · '+x.end)).join(''));}).join('')||empty),v=>save('evidence',{...v,answer:list[v.ix].a.id,url:list[v.ix].url},'','sources'));
  const suggest=()=>{const x=list[f.elements.ix.value],last=latest.find(y=>y.url===x.url);f.elements.org.value=last?.org||x.domain;f.elements.group.value=last?.group||(x.title||x.url.split('?')[0]).slice(0,180);f.elements.claim.value=last?.claim||'';};
  f.elements.ix.onchange=suggest;suggest();return;
 }
 if(k==='fact'){
  const old=J('fact').find(x=>x.code===id)||{};
  return form('事实版本 · 同名修订',field('name','名称',old.name,'text',true)+field('text','已核定内容',old.text,'area',true)+field('source','来源和核定日期',old.source,'text',true)+field('aliases','品牌别名',old.aliases||s.aliases?.join('、'))+field('region','地域',old.region||s.region)+field('store','门店',old.store||s.store)+field('matter','适用事项关键词',old.matter)+field('needle','正确表述的连续原文',old.needle)+field('wrong','已知错误表述',old.wrong)+field('start','生效日',old.start,'date')+field('end','失效日',old.end,'date')+field('conflict','冲突来源及裁决说明',old.conflict,'area')+facts().map(x=>b('fact','修订 '+x.code+' '+x.name,x.code)).join(''),v=>{
    if(facts().some(x=>x.name===v.name&&x.text!==v.text)&&!v.conflict)throw Error('同名事实内容变化，请写明冲突处理或更新依据。');
    return save('fact',{kind:'fact',...v},'facts');
  },'保存事实版本');
 }
 if(k==='verify'){
  if(!facts().length)return run('fact');
  const docs=[];for(let i=0;i<A().length;i+=6)docs.push(...await Promise.all(A().slice(i,i+6).map(a=>getRaw(s.id+'/'+a.id))));
  return panel('适用范围与自动取证',select('fact','事实',facts().map(x=>[x.code,x.name]))+select('status','筛选',['全部','待核实','疑似冲突','匹配','不适用'])+b('fact','修订事实'),v=>{
   const x=facts().find(r=>r.code===v.fact);
   return md(x.text)+note('按记录地域、门店、适用时间和原文匹配。未命中或缺少地域判断的样本均不计作答错。')+docs.map(a=>{
    const t=date(a.at),scope=[['region','geo'],['store','store']].filter(([k])=>x[k]);
    const outside=scope.some(([k,n])=>a[n]&&a[n]!==x[k])||x.start&&t<x.start||x.end&&t>x.end||x.matter&&!(a.question+a.answer).includes(x.matter);
    const possible=scope.every(([,n])=>a[n])&&[s.brand,...s.aliases||[],...(x.aliases||'').split(/[,，、]/)].some(k=>k&&(a.question+a.answer).includes(k));
    const key=x.wrong&&a.answer.includes(x.wrong)?x.wrong:x.needle||x.text,i=a.answer.indexOf(key);
    const state=outside?'不适用':!possible||i<0?'待核实':key===x.wrong?'疑似冲突':'匹配';
    if(v.status!=='全部'&&v.status!==state)return '';
    const record=J('audit').filter(y=>y.answer===a.id&&y.fact===v.fact).at(-1);
    return row(E(state+' · '+(record?'人工 '+record.result:'待核对'))+full({...a,code:s.answers[a.id].code})+(i>=0?note('第 '+(i+1)+' 字 · '+a.answer.slice(Math.max(0,i-50),i+key.length+50)):'')+b('geo','地域',a.id)+(outside?'':b('confirm','转核实',a.id+'/'+v.fact)));
   }).join('');
  });
 }
 if(k==='confirm'){
  const [answer,fact]=id.split('/'),a=await getRaw(s.id+'/'+answer);
  return form('核对事实 '+fact,md(facts().find(x=>x.code===fact).text)+select('result','判定',['存疑','准确','有误','未覆盖'])+field('text','依据与定位','','area',true)+md(a.answer),v=>save('audit',{kind:'audit',answer,fact,...v},'','verify'));
 }
 if(k==='impact'){
  const stale=J('fact').filter(x=>!facts().some(y=>y.code===x.code)).map(x=>x.code),hits=[];
  for(const x of [...L('binding'),...J('shot')])if(stale.includes(x.fact)||find(works,x.work)?.version!==x.version)hits.push(row(E(x.fact+' · '+x.title+' · '+(x.part||'镜头')+' '+(x.scene||'')+' · '+(x.excerpt||x.text))+b('go','局部修订','work:'+x.work)));
  for(const x of works)if(x.refs?.some(y=>stale.includes(y.code)))hits.push(row(b('go',x.title,'work:'+x.id)));
  for(const x of L('brief'))if(x.facts.some(y=>stale.includes(y.code)))hits.push(row(b('print',x.title,x.id)+note(x.facts.filter(f=>stale.includes(f.code)).map(f=>f.code+' '+(f.paragraphs?.length?'结论第 '+f.paragraphs.join('、')+' 行':'全文引用')).join(' / '))));
  const again=unique(J('audit').filter(x=>stale.includes(x.fact)).map(x=>x.answer)),missing=s.cells.filter(x=>x.kind==='collect'&&!s.answers[x.id]&&!x.replaced),check=A().filter(a=>!a.reviewed||a.truncated||a.label==='主体待核');
  return show('变更影响与预算',note('按已登记事实版本和已绑定片段核对。待确认项需人工决定是否重采。')+block('复用 · 0 次',A().filter(a=>!again.includes(a.id)&&!check.includes(a)).map(full).join('')||empty)+block('重判 · 人工 0 次，批评审估算 '+Math.ceil(again.length/3)+' 次',again.map(i=>full(s.answers[i])).join('')+b('verify','核对事实'))+block('新采 · 预计 '+missing.length+' 次',missing.map(x=>note(x.text+' · '+x.model)).join('')+b('batch','新批次'))+block('待确认 · 不自动调用',check.map(full).join('')+hits.join('')||empty));
 }
 if(k==='models')return form('写作与审读',select('writer','主笔',s.models,s.writer||s.models[0])+select('judge','复核',s.models,s.judge||s.models[1])+note('快速研判 1 次。手动双模型首报与助手首报均由主笔和审读各请求 1 次。综合报告最多主笔 2 次、审读 1 次。服务未返回单价时使用请求次数对照。')+s.models.map(m=>note(m+' · 已发 '+s.cells.filter(x=>x.attempt&&x.model===m).length+' 次 · 金额未知')).join(''),v=>save('models',v));
 if(k==='brief'){
  let list=obs().filter(x=>x.kind!=='follow'&&find(batches,x.stage).brand===s.brand);
  if(!list.length)return show('跨批次简报',note('所选范围还没有可用首答。')+b('history','选择批次'));
  const f=form('报告快照 · '+selected().map(x=>x.name).join(' / '),select('period','类型',['周报','月报','专项简报'])+range(offset(-6))+field('title','标题',s.brand+'周报','text',true)+select('answer','主证据',answers(list))+select('counter','同题反例',[])+block('本次实际引用事实 · 在结论中用 [V1] 这样的编号定位段落',facts().map(x=>check('facts',x.code+' '+x.name,x.code)).join(''))+field('text','内部结论、限制与下一步 · Markdown','','area',true)+field('public','对外摘要 · 仅写可公开内容，不自动带入原答、客户资料或行动记录','','area'),(v,fd)=>save('brief',{...v,batches:selected().filter(t=>t.brand===s.brand).map(t=>t.id),facts:fd.getAll('facts')},'books','reports'),'冻结证据并定稿');
  const el=f.elements;
  const update=()=>{const v=read(f),xs=list.filter(a=>inside(date(a.at),v));
   el.answer.replaceChildren(...xs.map(a=>new Option(time(a.at)+' '+desc(a),a.id,false,v.answer===a.id)));
   const a=find(xs,el.answer.value);
   el.counter.replaceChildren(new Option('无',''),...xs.filter(y=>a&&y.id!==a.id&&y.question===a.question).map(y=>new Option(time(y.at)+' '+desc(y),y.id,false,v.counter===y.id)));
  };
  f.onchange=e=>{if(e.target===el.period){el.title.value=s.brand+el.period.value;el.start.value=el.period.value==='周报'?offset(-6):el.period.value==='月报'?today().slice(0,8)+'01':date(s.at);}if(['period','answer','start','end'].includes(e.target.name))update();};update();return;
 }
 if(k==='reports')return show('跨批次归档',b('brief','新简报')+L('brief').slice().reverse().map(x=>row(b('print',x.title,x.id)+E(x.start+' — '+x.end+' · '+state(x.id))+b('audit','审读',x.id)+b('public','对外版',x.id))).join(''));
 if(k==='print'||k==='public'){
  const x=find(L('brief'),id),pub=k==='public';
  const type=pub?'public':'internal',body=(await api.preview(type,id)).text;
  show(pub?'对外版 · 导出前请复核':'内部版 · '+state(id),'<article>'+md(body||'未填写对外摘要，内部内容不会自动导出。')+'</article>'+(body?'<button id="save51">下载 Markdown</button><button id="pdf51">打印 / PDF</button>':'')+(pub?'':b('audit','审读与退改',id)+b('public','查看对外版',id)));
  if(body){$('save51').onclick=()=>download(type,{id});$('pdf51').onclick=()=>window.print();}return;
 }

 if(k==='attach'){
  const xs=batches.flatMap(t=>t.answers);
  if(!xs.length)return show('关联依据',note('本项目尚无研究原答，可先直接创作。'));
  return form('把研究原答加入创作依据',select('key','项目内原答',xs.map(x=>[x.stage+'/'+x.id,find(batches,x.stage).name+' · '+desc(x)]))+note('保存后在编辑器的来源中选择对应 R 编号。'),v=>{const [source,answer]=v.key.split('/');return save('attach',{source,answer},'content');});
 }
 if(k==='convert'){
  if(!A().length)return run('attach');
  const f=form('发现转创作 · 只生成草稿',select('answer','原问与依据',answers(A()),id)+select('counter','反例',[])+select('kind','作品类型',[['copy','图文'],['image','配图'],['script','分镜'],['video','视频']])+field('title','选题','','text',true)+field('text','研究发现和创作要求','','area',true)+field('accept','验收标准','原问有回应，事实有出处，避免夸大承诺','area',true)+note('创建后可继续编辑、选择参考图和关键帧。不会自动调用付费生成。'),async v=>{
   const a=s.answers[v.answer],c=s.answers[v.counter],refs=[a.code,c?.code].filter(Boolean),note=('原问 '+a.question+' · 反例 '+(c?c.code+' '+(c.quote||c.label):s.counter||'未选')+' · 验收 '+v.accept).slice(0,600),clean=x=>x.replace(/[|｜\n\r]/g,' ');
   const r=await api.post({action:'save',title:v.title,kind:v.kind,refs,note,prompt:v.kind==='script'?'5｜'+clean(v.text)+'｜'+clean(a.question)+'｜'+clean(v.title):v.text});
   return go('work:'+r.item.id);
  },'创建并编辑');
  const sync=()=>{const a=s.answers[f.elements.answer.value];f.elements.counter.replaceChildren(new Option('无',''),...A().filter(x=>x.id!==a.id&&x.question===a.question).map(x=>new Option(desc(x),x.id)));f.elements.title.value=a.question.slice(0,70);f.elements.text.value=(a.reason||a.quote||a.question).slice(0,800);};f.elements.answer.onchange=sync;sync();return;
 }
 if(k==='review'||k==='audit'){
  const list=[...J('action'),...L('task'),...L('brief'),...L('binding')];
  if(!list.length)return show('任务验收',note('先登记优化动作、任务、片段或编制跨批次简报。')+b('tasks','关联任务')+b('go','优化策略','strategy'));
  const f=form('负责人、验收与退改',select('target','动作 / 版本',entries(list),id)+select('work','关联作品版本',[['','无'],...entries(works)])+field('owner','负责人','','text',true)+select('status','状态',['执行中','待验收','退改','完成','重新打开'])+field('text','验收证据或退改意见','','area',true)+'<article></article>',v=>save('work',{...v,version:find(works,v.work)?.version},'','review'));
  const sync=()=>{const key=f.elements.target.value;f.querySelector('article').innerHTML=block('历次审读',L('work').filter(x=>x.target===key).map(x=>row(E(time(x.at)+' · '+x.owner+' · '+x.status+' · '+(x.title||'')+' '+(x.version||'').slice(0,8))+md(x.text)+(x.snapshot?'<details><summary>当时版本</summary>'+md(x.snapshot)+'</details>':''))).join('')||empty);};f.elements.target.onchange=sync;sync();return;
 }
 if(k==='bind'){
  if(!works.length||!facts().length)return show('片段与事实',note('先建立事实版本与作品。')+b('fact','新增事实')+b('go','作品库','library'));
  const f=form('片段核验 · 双向定位',select('work','作品',entries(works),id)+select('part','核对对象',['正文','图片标注','镜头画面','口播','字幕'])+field('scene','镜号 · 全文填 0',0,'number',true)+select('fact','事实版本',facts().map(x=>[x.code,x.code+' '+x.name]))+field('excerpt','连续原文或图片标注','','area',true)+'<article></article>',v=>save('binding',{...v,version:find(works,v.work).version},'','bind'));
  const sync=()=>{const v=read(f),w=find(works,v.work);f.querySelector('article').innerHTML=block('作品正文与事实',md(w.prompt)+md(facts().find(x=>x.code===v.fact)?.text))+block('当前作品或所选事实的关联',L('binding').filter(x=>x.work===w.id||x.fact===v.fact).map(x=>row(E(x.title+' · '+x.part+' '+x.scene+' · '+x.fact+' · '+(find(works,x.work)?.version===x.version?'当前':'历史版本'))+md(x.excerpt)+b('go','定位并编辑','work:'+x.work)+b('revise','只改此片段',x.id))).join('')||empty);};f.onchange=sync;sync();return;
 }
 if(k==='revise'){
  const x=find(L('binding'),id),w=find(works,x.work);
  if(!w||w.version!==x.version||!w.prompt.includes(x.excerpt))throw Error('原稿已变或仅为标注，请打开作品重新定位。');
  return form('另存局部修订',note('保留原版。请另行核查新稿的资料编号与素材。')+field('text','替换片段',x.excerpt,'area',true),async v=>{
   const lines=w.prompt.split('\n'),index=x.scene?lines.map((l,i)=>l.trim()?i:null).filter(i=>i!==null)[x.scene-1]:-1;
   const replace=l=>{if(l.split(x.excerpt).length!==2)throw Error('片段不唯一，请在编辑器中修改');return l.replace(x.excerpt,()=>v.text);};
   if(index>=0)lines[index]=replace(lines[index]);
   const r=await api.post({...w,id:undefined,action:'save',parent:w.id,title:(w.title.slice(0,70)+' · 修订'),refs:w.refs.map(r=>r.code),prompt:index>=0?lines.join('\n'):replace(w.prompt)});
   return go('work:'+r.item.id);
  },'另存为新版本');
 }
 if(k==='schedule')return show('监测计划 · 提醒与自动执行',note('仅已授权的自动计划会发起请求。到期或用尽次数自动停止，停用不取消已派发请求。')+b('go','新增提醒','form:plan')+J('plan').map(t=>{const x=s.schedules?.[t.id]||t;return row(E((x.status||'提醒')+' · '+x.date+' · '+x.text)+note(x.limit?'已用 '+x.used+' / '+x.limit+' · 截止 '+x.end+' '+(x.error||''):t.cadence)+b('editplan','编辑 / 停用',t.id));}).join(''));
 if(k==='editplan'){
  const t=find(J('plan'),id),x=s.schedules?.[id]||t;
  const choices=answers(A().filter(a=>a.kind==='collect'&&a.qid===t.qid));
  return form('编辑监测 · 新授权重新计数',field('text','计划名称',x.text,'text',true)+select('answer','同题首答',choices.length?choices:[['','暂无首答，可编辑提醒或停用']],x.answer)+select('status','执行方式',choices.length?['提醒','停用','自动']:['提醒','停用'],x.status==='自动'?'提醒':x.status)+field('date','下次日期',x.date,'date',true)+field('end','截止日期',x.end||(x.date>offset(60)?x.date:offset(60)),'date',true)+field('interval','间隔天数',x.interval||7,'number',true)+field('limit','最多请求次数（1–30）',x.limit||1,'number',true)+check('armed','确认授权自动发起上述付费复测，今天到期会立即开始','yes'),v=>save('schedule',{...v,target:id,armed:v.armed==='yes'},'monitor'));
 }
 if(k==='online'){
  const sites=[...J('site'),...L('site')],pubs=J('publish');
  return show('上线版本与回查',b('go','登记上线','form:publish')+b('stats','窗口表现')+note('登记实际发布结果，不代发。回查只读取公开网页，撤下状态须人工确认。')+[...pubs,...sites].map(x=>{
   const status=L('online').filter(y=>y.target===x.id).at(-1),log=L('page').filter(y=>y.target===x.id).at(-1),repeats=A().filter(a=>a.parent===x.answer&&a.kind==='repeat');
   const outcome=repeats.map(a=>{
    const launch=status&&Date.parse(status.time+':00+08:00'),active=status&&status.status==='有效'&&Date.parse(s.answers[x.answer].at)<launch&&Date.parse(a.at)>=launch&&date(a.at)<=status.end;
    const base=s.answers[x.answer],hit=a.sources5.some(z=>z.url===x.url&&z.bound),judged=J('audit').filter(y=>y.answer===a.id).at(-1),before=J('audit').filter(y=>y.answer===x.answer&&y.fact===judged?.fact).at(-1);
    return row(full(a)+note(!active?'时间或版本不适用，不能归因':'目标页 '+(hit?'有定位引用':'未见定位引用')+' · 事实纠正 '+(before?.result==='有误'&&judged?.result==='准确'?'已核实':'待核实')+' · 推荐 '+(a.paired?base.label+' → '+a.label:'不可比')));
   }).join('');
   return block(x.title||x.source,link(x.url)+note(x.date+' · '+(status?(status.end<today()?'已过期':status.status)+' · '+status.time+' — '+status.end:'未登记精确时间'))+(x.work?b('status','有效期与撤下',x.id):'')+b('page','回查正文',x.id)+(log?note(time(log.at)+' · '+log.status+' · '+(log.match===null?'未知':log.match?'命中':'未找到原文')+' '+log.excerpt):'')+outcome);
  }).join(''));
 }
 if(k==='status'){
  const t=find(J('publish'),id);return form('上线状态',note(t.title+' · '+t.version)+field('time','上线时间（上海）',t.date+'T12:00','datetime-local',true)+field('end','有效至',offset(90),'date',true)+select('status','版本状态',['有效','失效','已撤下'])+field('reason','核验依据','','area',true)+check('check','保存后自动回查公开网页（1 次）','yes')+field('needle','回查关键词'),v=>save('online',{...v,target:id},'monitor',v.check?'':'online'));
 }
 if(k==='page')return form('页面内容核对',field('needle','应出现的连续原文','','text',true)+note('只读取一次公开网址，不调用模型。'),v=>save('page',{target:id,...v},'monitor'),'发起回查');
 if(k==='stats')return panel('同窗表现 · 按日增量汇总',range()+b('import','批量导入站点','site')+b('import','批量导入作品','metric')+b('online','页面可读性'),v=>{
  const sites=[...J('site'),...L('site')].filter(x=>inside(x.date,v)),metrics=L('metric').filter(x=>inside(x.date,v));
  const days=1+(Date.parse(v.end)-Date.parse(v.start))/86400000;if(days<1)return note('检查日期范围');
  return note('咨询来自导入来源，不推断因果。旧版累计快照单列，不与每日增量相加。')+unique(sites.map(x=>x.url)).map(url=>{
   const xs=sites.filter(x=>x.url===url),n=A().filter(a=>a.kind==='collect'&&inside(date(a.at),v)&&a.sources5.some(z=>z.url===url&&z.bound)).length;
   return block(url,note('同期定位引用 '+n+' 答')+unique(xs.map(x=>x.source)).map(src=>{const ys=xs.filter(x=>x.source===src);return row(E(src+' · 爬虫 '+tot(ys,'bots')+' · 访问 '+tot(ys,'visits')+' · 咨询 '+tot(ys,'leads')));}).join(''));
  }).join('')+J('publish').map(p=>{
   const xs=metrics.filter(x=>x.publication===p.id).sort((a,b)=>a.date.localeCompare(b.date)),plays=tot(xs,'plays'),max=Math.max(1,...xs.map(x=>x.plays)),n=Math.max(1,days-Math.max(0,(Date.parse(p.date)-Date.parse(v.start))/86400000));
   return block(p.title+' · '+p.version.slice(0,8),note(p.question+' · 记录 '+xs.length+' / '+n+' 天 · 曝光 '+tot(xs,'views')+' · 点击 '+tot(xs,'clicks')+' · 咨询 '+tot(xs,'leads')+' · 播放 '+plays+' · 记录日日均 '+(xs.length?(plays/xs.length).toFixed(1):'—')+' · 完播率 '+(plays?(100*tot(xs,'complete')/plays).toFixed(1)+'%':'—'))+xs.map(x=>row(E(x.date+' · '+x.plays+' 播放 / '+x.complete+' 完播')+'<progress max="'+max+'" value="'+x.plays+'"></progress>')).join('')+J('metric').filter(x=>x.publication===p.id&&inside(x.date,v)).map(x=>note(x.date+' 累计曝光 '+x.views+' · 点击 '+x.clicks+' · 咨询 '+x.leads)).join(''));
  }).join('');
 });
}
function columns(t1,x,t2,y){return '<div class="s-pair">'+block(t1,md(x))+block(t2,md(y))+'</div>';}
function bars(list){return unique(list).map(k=>{const n=list.filter(x=>x===k).length;return '<div class="s-bar">'+E(k)+'<progress value="'+n+'" max="'+list.length+'"></progress>'+n+'</div>';}).join('');}
function parse(t){
 t=t.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');
 const sep=t.split('\n')[0].includes('\t')?'\t':',',out=[];let quoted=false,col='',row=[];
 for(let i=0;i<=t.length;i++){
  const c=t[i]??'\n';
  if(c==='"'){if(quoted&&t[i+1]==='"'){col+='"';i++;}else quoted=!quoted;}
  else if(!quoted&&(c===sep||c==='\n')){row.push(col);col='';if(c==='\n'){if(row.some(x=>x.trim()))out.push(row);row=[];}}
  else col+=c;
 }
 if(quoted)throw Error('引号未闭合');return out;
}
return {blocked:(source,text)=>['排除','噪声'].includes(L('decision').filter(x=>x.source===source&&x.text===text).at(-1)?.status),init:h=>api=h,draw,header,run,empty:k=>{creative=k;return Study.open('content');},emptyButton:()=>b('create','开始创作'),filter:a=>a.filter(x=>(!pickDate||date(x.at)===pickDate)&&(!pickTask||pickTask===task(x)))};
})();
