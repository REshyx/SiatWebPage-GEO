// Run from the repo root with Node 22+ and jsdom 26 (development only).
// No network, credentials, or deployed data are used.
const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const paths = new Map(Array.from(readFileSync('index.html','utf8').matchAll(/src="(ui\/[^"?]+\.js)\?/g),
  ([,file])=>[file.split('/').at(-1),file]));
const read = name => readFileSync(paths.get(name) || name,'utf8');
const flush = () => new Promise(setImmediate);
const noop = () => {};

test('The deployed script order starts the login screen without a session', async t=>{
  const {window:w}=new JSDOM(read('index.html'), {
    url:'https://example.test/geo/',runScripts:'outside-only',pretendToBeVisual:true
  });
  t.after(()=>w.close());
  const requests=[];
  w.HTMLElement.prototype.scrollIntoView=noop;
  Object.assign(w,{structuredClone,TextDecoder,matchMedia:()=>({matches:false,addEventListener:noop}),
    fetch:async url=>{
      requests.push(url);
      return {ok:true,json:async()=>({ok:true,user:null})};
    }});
  for(const el of w.document.scripts){
    const file=el.getAttribute('src').split('?')[0];
    if(file==='vendor/marked.min.js'){
      const path=process.env.MARKED_JS||file;
      if(require('node:fs').existsSync(path))w.eval(read(path));
    }else w.eval(read(file));
  }
  await flush();
  assert.equal(w.document.querySelector('#login-form').hidden,false);
  assert.equal(w.document.querySelector('#login-form [role=alert]').textContent,'');
  assert.equal(requests.length,1);
  assert.match(requests[0],/\/auth\/me$/);
  assert.ok(w.Study && w.Geo5 && w.Handbook?.length);
});

function page(t){
  const {window:w} = new JSDOM(read('index.html'), {
    url:'https://example.test/geo/#/P2',runScripts:'outside-only',pretendToBeVisual:true
  });
  t.after(()=>w.close());
  Object.assign(w,{structuredClone,TextDecoder});
  w.eval(read('reader.js'));
  return w;
}

test('Project deletion is admin-only and binds the exact name to one card', async t=>{
  const w=page(t), d=w.document, calls=[];
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  const listing={projects:['a','b'].map(id=>({id,name:'同名项目',access:{owner:'owner',manage:true,members:[]}})),pending:[]};
  let admin=false;
  w.fetch=async (url,options)=>{
    if(options?.method==='POST'){
      calls.push([url,JSON.parse(options.body)]);
      listing.projects.splice(1,1);
    }
    return {ok:true,json:async()=>({ok:true,user:{name:'owner',admin},...listing})};
  };
  w.eval(read('overview.js'));
  w.GeoHome=w.GeoOverview;
  w.eval(read('access.js'));
  const boot=()=>w.GeoAccess.projects(listing);
  await w.GeoAccess.start(boot,noop);
  assert.equal(d.querySelector('.project-more'),null);
  admin=true;
  await w.GeoAccess.start(boot,noop);
  const open=()=>{
    d.querySelector('[data-delete-project="b"]').click();
    return d.querySelector('#account-dialog form');
  };
  open().querySelector('.close-account').click();
  assert.equal(calls.length,0);
  const form=open(), input=form.elements.confirmName, button=form.querySelector('[type=submit]');
  assert.ok(button.disabled);
  for(const name of ['同名项目 ','a','同名项目']){
    input.value=name;
    input.dispatchEvent(new w.Event('input'));
    assert.equal(button.disabled,name!=='同名项目');
  }
  button.click();
  button.click();
  await flush();
  assert.deepEqual(calls,[['/geo/api/v6/projects/b/delete',{confirmName:'同名项目'}]]);
  assert.equal(d.querySelectorAll('#proj-list article').length,1);
  assert.ok(d.querySelector('[data-delete-project="a"]'));
});

test('Doubao search choice reaches both approval and manual preview',async t=>{
  const w=page(t), sent=[];
  w.HTMLElement.prototype.scrollIntoView=noop;
  w.HTMLDialogElement.prototype.show=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  const m={id:'M',state:'plan',route:'new',focus:'',web:false,hold:false,
    models:['a','b','c'],base:1,diagnostic:0,topics:[]};
  const stage={id:'S',brand:'甲',rev:1,goal:'测试',mission:m,cells:[],events:[],answers:{},
    editions:[],attachments:[],pool:[{id:'P',text:'原题'}],manifests:[],signals:[]};
  w.GeoAccess={request:async (url,init)=>{
    if(init.body)sent.push(JSON.parse(init.body));
    return {ok:true,json:async()=>({ok:true,stage:init.body?'S':stage})};
  }};
  w.GeoOverview={filterAnswers:noop,offline:noop};
  w.GeoHome={draw:noop,active:noop};
  w.Guide={title:()=>''};
  w.SpecialStudy=w.EditionStudy=w.MethodStudy=w.ContentStudio=()=>({reset:noop,canLeave:()=>true});
  for(const file of ['research-ui','monitor','brand-study','demand','recall','competition','source-study','blackboard','mission'])w.eval(read(file+'.js'));
  w.eval(read('suite.js'));
  w.eval(read('delivery.js'));
  w.eval(read('study.js'));
  await w.Study.openProject('P');
  const el=id=>w.document.getElementById(id);
  assert.ok(el('mc-assistant').checked);
  el('mc-assistant').click();
  w.document.querySelector('[data-mission=approve]').click();
  await flush();
  assert.equal(sent[0].arkSearch,'web_search');
  await w.Study.open('sample');
  assert.equal(el('st-arkSearch').value,'ai_search');
  w.document.querySelector('[data-act=preview]').click();
  await flush();
  assert.equal(sent[1].arkSearch,'ai_search');
});

function desk(t){
  const w=page(t), timers=[], calls=[], alerts=[];
  w.Study={stageId:()=> 's',leave:noop,openProject:noop,canLeave:()=>true};
  w.GeoHome={drawer:noop,overview:noop};
  w.GeoOverview={start:noop};
  w.setTimeout=(fn,ms)=>{const x={fn,ms};timers.push(x);return x};
  w.clearTimeout=x=>{const i=timers.indexOf(x);if(i>=0)timers.splice(i,1)};
  w.mockApi=url=>new Promise(resolve=>calls.push({url,resolve}));
  w.mockToast=msg=>alerts.push(msg);
  // Replace transport and unrelated rendering only inside this disposable window.
  w.eval(read('app.js').replace('GeoAccess.start(boot,toast);', `
    api=window.mockApi; toast=window.mockToast;
    renderChatList=renderHistory=loadChats=loadSources=()=>{};
    uploadSource=entry=>window.fakeUpload(entry);
    window.desk={state,openChat,consume,recoverRound,goHome,queueSources,enterProject,beginChatAction};
  `));
  const d=w.desk;
  Object.assign(d.state,{project:'P1',chatId:'A',messages:[]});
  async function fire(ms){
    const i=timers.findIndex(x=>x.ms===ms);
    assert.ok(i>=0,'missing timer '+ms);
    timers.splice(i,1)[0].fn();
    await flush();
  }
  return {...d,w,alerts,calls,timers,fire};
}

test('Changing projects retains upload destinations, progress and order',async t=>{
  const d=desk(t), uploaded=[], finish=[];
  d.w.fakeUpload=e=>new Promise(resolve=>{
    uploaded.push([e.project,e.name,e.mediaOnly]);finish.push(resolve);
  });
  const files=['one.txt','two.txt','three.txt'].map(name=>({name,size:5}));
  d.queueSources(files);
  const view=()=>d.w.document.querySelector('#src-queue').textContent;
  assert.match(view(),/two.txt/);
  const opening=d.enterProject('P2');
  d.calls.shift().resolve({project:{name:'P2'}});
  await opening;
  assert.equal(view(),'');
  const media=d.w.ProjectFiles.upload([{name:'clip.mp4',size:8}]);
  assert.match(view(),/clip.mp4/);
  assert.doesNotMatch(view(),/one.txt/);
  for(let i=0;i<3;i++){
    finish.shift()({});await flush();await d.fire(80);
  }
  finish.shift()({});
  await media;
  assert.deepEqual(uploaded,[...files.map(x=>['P1',x.name,false]),['P2','clip.mp4',true]]);
});

const chat=(id,messages=[])=>({id,stageId:'s',messages});
test('Only the latest selected chat can replace the active thread',async t=>{
  const d=desk(t);
  const b=d.openChat('B'),c=d.openChat('C');
  d.calls[1].resolve({chat:chat('C')});await c;
  d.calls[0].resolve({chat:chat('B')});await b;
  assert.equal(d.state.chatId,'C');
  const late=d.openChat('D');
  d.goHome();
  d.calls[2].resolve({chat:chat('D')});await late;
  assert.equal(d.state.chatId,'');
});

test('Recovery ignores old answers and other turns, then accepts the matching reply',async t=>{
  const d=desk(t), old=[{role:'assistant',content:'old'},{role:'assistant',turnId:'other'}];
  d.recoverRound('P1','wanted',{body:{}});
  await d.fire(4000);
  d.calls.shift().resolve({chat:chat('A',old)});await flush();
  assert.deepEqual(d.alerts,[]);
  await d.fire(6000);
  d.calls.shift().resolve({chat:chat('A',[...old,{role:'assistant',turnId:'wanted'}])});await flush();
  assert.equal(d.state.messages.at(-1).turnId,'wanted');
  assert.equal(d.alerts.length,1);
  assert.equal(d.timers.length,0);
});

test('Missing initial event uses turn ID, switching chats cancels pending recovery',async t=>{
  const d=desk(t);
  d.state.chatId='';
  d.recoverRound('P1','wanted',{body:{}});
  await d.fire(4000);
  d.calls.shift().resolve({chats:[{id:'X'},{id:'Y',lastTurnId:'wanted'}]});await flush();
  const lookup=d.calls.shift();
  assert.match(lookup.url,/chats\/Y$/);
  const next=d.openChat('Z');
  d.calls.shift().resolve({chat:chat('Z')});await next;
  lookup.resolve({chat:chat('Y',[{role:'assistant',turnId:'wanted'}])});await flush();
  assert.equal(d.state.chatId,'Z');
  assert.equal(d.alerts.length,0);
});

test('An incomplete stream fails, explicit errors and successful completion are distinct',async t=>{
  const d=desk(t);
  const stream=(...chunks)=>({body:new ReadableStream({start(c){
    chunks.forEach(part=>c.enqueue(Buffer.from(part)));c.close();
  }})});
  const head='event: chat\ndata: {"id":"X"}\n\n';
  await assert.rejects(d.consume(stream(head)),/未接收完整/);
  await assert.rejects(d.consume(stream(head,'event: error\ndata: {"text":"模型错误"}\n\n')),
    e=>e.serverError===true&&e.message==='模型错误');
  await d.consume(stream(head,'event: done\r','\ndata: {"chat":"X"}\r\n\r\n'));
  assert.equal(d.state.chatId,'X');
});

test('Submitting a message recovers a truncated stream without resending',async t=>{
  const d=desk(t), {w}=d, doc=w.document;
  const sent=[];
  w.Study.takeCreative=noop;
  w.GeoAccess={request:async (url,opts)=>{
    sent.push(JSON.parse(opts.body));
    return new Response('event: chat\ndata: {"id":"A"}\n\n');
  }};
  doc.getElementById('lead-model').add(new w.Option('test','test'));
  doc.getElementById('input').value='新问题';
  doc.getElementById('composer').dispatchEvent(new w.Event('submit',{cancelable:true}));
  await flush();
  assert.equal(sent.length,1);
  assert.match(sent[0].turnId,/^[a-z0-9-]{12,80}$/i);
  assert.equal(d.state.busy,false);
  assert.match(doc.getElementById('thread').textContent,/连接中断/);
  await d.fire(4000);
  d.calls.shift().resolve({chat:chat('A',[{role:'assistant',turnId:sent[0].turnId,content:'新回答'}])});
  await flush();
  assert.equal(d.state.messages.at(-1).content,'新回答');
  assert.equal(sent.length,1);
});

async function content(t){
  const w=page(t),doc=w.document;
  for(const name of ['film.js','frames.js','video-plan.js','content.js'])w.eval(read(name));
  const slot=doc.createElement('div');
  slot.id='cs-slot';doc.body.append(slot);
  const db={items:[],uploads:[],sources:{},films:[],videoPlans:true,plans:[],references:[],
    models:[{kind:'image',default:true,price:.1},{kind:'video',default:true,price:.5,durations:[5,8,10,15]}]};
  const studio=w.ContentStudio({esc:String,tag:String,note:x=>'<p>'+x+'</p>',opt:String,
    btn:(a,t,primary,k='')=>'<button data-act="'+a+'" data-key="'+k+'">'+t+'</button>',
    card:(h,v)=>'<div class="st-card"><h3>'+h+'</h3>'+v+'</div>',
    stage:()=>({id:'s',brand:'样例',reports:[],gaps:[]}),path:String,request:async()=>db});
  studio.mount();await flush();
  const get=s=>slot.querySelector(s);
  const click=async act=>{get(act).click();await flush()};
  function input(el,v){el.focus();el.value=v;el.dispatchEvent(new w.Event('input',{bubbles:true}))}
  return {w,studio,click,get,input};
}
test('Cancelling departure retains unsaved text and warns before unloading',async t=>{
  const {w,studio,get,click,input}=await content(t);
  w.confirm=()=>false;
  input(get('[data-cs=prompt]'),'未保存的正文');
  assert.equal(studio.canLeave(),false);
  assert.equal(w.dispatchEvent(new w.Event('beforeunload',{cancelable:true})),false);
  await click('[data-act=csTab][data-key=edit]');
  assert.equal(get('[data-cs=prompt]').value,'未保存的正文');
  w.confirm=()=>true;
  assert.equal(studio.canLeave(),true);
  studio.reset();
  w.confirm=()=>false;
  assert.equal(studio.canLeave(),true);
});
test('Editing seconds refreshes price, timeline and total without replacing the input',async t=>{
  const {w,studio,get,click,input}=await content(t);
  await click('[data-act=csPNew]');
  await click('[data-act=csPStep][data-key="2"]');
  const seconds=get('[data-vp=seconds]');
  assert.match(get('[data-vp-price]').textContent,/2\.60/);
  input(seconds,'10');
  assert.equal(w.document.activeElement,seconds);
  assert.match(get('[data-vp-duration]').textContent,/生成档位 10 秒/);
  assert.match(get('[data-vp-price]').textContent,/5\.10/);
  assert.match(get('[data-vp-summary]').textContent,/5\.10/);
  assert.match(get('.vp-timeline').textContent,/0–10 秒/);
  input(seconds,'16');
  assert.match(get('[data-vp-price]').textContent,/拆镜/);
  w.confirm=()=>false;
  assert.equal(studio.canLeave(),false);
});

test('V5 keeps mobile sessions visible when More closes asynchronously',async t=>{
  const w=page(t),d=w.document;
  w.HTMLElement.prototype.scrollIntoView=noop;
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){
    this.open=false;
    setImmediate(()=>this.dispatchEvent(new w.Event('close')));
  };
  w.eval(read('navigation.js'));
  w.Geo5.init({});
  assert.equal(d.querySelectorAll('#quick-nav button').length,6);
  d.querySelector('#quick-nav [data-go5="more"]').click();
  d.querySelector('#more5 [data-go5="sessions"]').click();
  await flush();
  assert.ok(d.querySelector('#more5 #chat-list'));
  d.getElementById('more5').close();
  await flush();
  assert.ok(d.querySelector('#sub5 #chat-list'));
  w.Geo5.active('special');
  assert.equal(d.querySelector('#sub5 [aria-current]').textContent.trim(),'专项研究');
  assert.equal(d.querySelector('#quick-nav [aria-current]').textContent.trim(),'研究');
});

test('V5 excludes pending judgments and repeats from first-answer rates',t=>{
  const w=page(t);
  w.HTMLElement.prototype.scrollIntoView=noop;
  w.eval(read('navigation.js'));
  w.Geo5.init({tasks:{},status:{}});
  const base={kind:'collect',model:'m',label:'提及',reviewed:true};
  const s={id:'s',goal:'<unsafe>',models:['m'],answers:{a:base,b:{...base,label:'未提及'},c:{...base,kind:'repeat'},d:{...base,reviewed:false}}};
  w.Geo5.draw(s,'project');
  const html=w.Geo5.home(s,'project');
  assert.match(html,/提及率<strong>50%/);
  assert.match(html,/已核 2 \/ 3 份/);
  assert.ok(!html.includes('<unsafe>'));
});

test('Reading and copying an observation never rewrites the source', async t=>{
  const w=page(t), box=w.document.createElement('div');
  const src='**原答**\r\n\n  1. <原样> & "引文"';
  let copied;
  Object.defineProperty(w.navigator,'clipboard',{value:{writeText:async text=>{copied=text;}}});
  w.document.body.append(box);
  box.innerHTML=w.GeoText.evidence(src);
  assert.match(box.querySelector('.geo-prose').textContent,/<原样>/);
  box.querySelector('[data-read=source]').click();
  assert.equal(box.querySelector('.geo-raw').textContent,src);
  assert.equal(box.querySelector('.geo-prose').hidden,true);
  box.querySelector('[data-read=view]').click();
  box.querySelector('[data-read=copy]').click();
  await flush();
  assert.equal(copied,src);
  assert.equal(box.querySelector('.geo-prose').hidden,false);
});

test('Model text cannot inject UI actions or load external media',t=>{
  const w=page(t),d=w.document.createElement('div');
  w.marked={Renderer:class{},parse:()=>'<button data-go5="projects">X</button><img src="https://example.org/img"><a href="javascript:alert(1)">x</a><a onclick="test()" data-act="start" href="https://example.org/">ok</a>'};
  d.innerHTML=w.GeoText.md('text');
  assert.equal(d.querySelectorAll('a').length,1);
  assert.equal(d.querySelectorAll('button,img,[data-act],[data-go5],[onclick]').length,0);
  assert.equal(d.querySelector('a').rel,'noopener noreferrer');
});

test('Marked renders lists, code, links and horizontally scrollable tables',t=>{
  const w=page(t),d=w.document.createElement('div');
  const path=process.env.MARKED_JS||'vendor/marked.min.js';
  if(!require('node:fs').existsSync(path))return t.skip('Set MARKED_JS to the deployed marked.min.js');
  w.eval(read(path));
  d.innerHTML=w.GeoText.evidence('## 对照\n\n- **测试**\n- [引用](https://example.org)\n\n| 问 | 答 |\n|---|---|\n|一|二|\n\n    hello');
  assert.equal(d.querySelectorAll('h2,li,strong,a,.md-table-scroll table,pre code').length,7);
});

test('Study distribution counts original prompts, links their merged candidate and ignores supplements',t=>{
  const w=page(t),d=w.document;
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  w.eval(read('questions.js'));
  const s={id:'demo',models:['a','b'],cells:[],manifests:[],brand:'样例店',answers:{},
    raw:[{id:'A',text:'怎么送洗',model:'a'},{id:'B',text:'样例店送洗怎么约',model:'b'}],
    pool:[{id:'A',text:'怎么送洗',members:['A','B'],intent:'取送',origin:'模拟'},
          {id:'R',text:'补题',members:['R'],supplement:true,intent:'费用'}]};
  const q=w.QuestionDesk({esc:x=>String(x??''),short:x=>x,stage:()=>s});
  d.getElementById('study').innerHTML=q.pool();
  assert.equal(d.querySelectorAll('.q-bar').length,1);
  assert.equal(d.querySelectorAll('.q-raw').length,2);
  d.querySelector('[data-q52=model][data-key=b]').click();
  assert.equal(d.querySelectorAll('.q-raw').length,1);
  d.querySelector('.q-raw').click();
  const drawer=d.getElementById('q52-drawer');
  assert.match(drawer.textContent,/候选 A/);
  assert.match(drawer.textContent,/样例店送洗怎么约/);
});

test('Standard study previews the question mix and sends an explicit bounded grant',async t=>{
  const w=page(t), sent=[];
  w.HTMLElement.prototype.scrollIntoView=noop;
  w.HTMLDialogElement.prototype.show=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  const stage={id:'S',brand:'甲',rev:1,goal:'测试',cells:[],events:[],answers:{},canStandard:true,raw:[],
    editions:[],attachments:[],pool:[],manifests:[],signals:[],proposedQuestions:[{topic:'设备',intent:'求推荐',text:'家用设备有哪些选择？',repeat:true}]};
  w.GeoAccess={request:async (url,init)=>{
    if(init.body)sent.push(JSON.parse(init.body));
    return {ok:true,json:async()=>({ok:true,stage:init.body?'S':stage})};
  }};
  w.GeoOverview={filterAnswers:noop,offline:noop};
  w.GeoHome={draw:noop,active:noop};
  w.Guide={title:()=>''};
  w.SpecialStudy=w.EditionStudy=w.MethodStudy=w.ContentStudio=()=>({reset:noop,canLeave:()=>true});
  for(const file of ['research-ui','monitor','brand-study','demand','recall','competition','source-study','blackboard','mission'])w.eval(read(file+'.js'));
  w.eval(read('suite.js'));
  w.eval(read('delivery.js'));
  w.eval(read('study.js'));
  await w.Study.openProject('P');
  w.Suite.draw(stage,'P');
  stage.inquiry={modules:{behavior:['提问洞察']},judgeKeys:['behavior'],batch:6,index:{enabled:false},runs:[]};
  const doc=w.document;
  async function checkCollection(){
    for(const page of ['pool','sample','answer']){
      await w.Study.open(page);
      assert.doesNotMatch(doc.getElementById('st-scroll').textContent,/总体策略|双册|总策略/);
      assert.equal(doc.querySelector('[data-act=standardLaunch],[data-act=strategyBook],[data-act=standardPlan]'),null);
      assert.ok(doc.querySelector('header .s-tools:not([open]) [data-six=assistant]'));
    }
  }
  await checkCollection();
  await w.Study.open('standard');
  const click=async a=>{doc.querySelector('[data-act='+a+']').click();await flush()};
  assert.match(doc.querySelector('#st-mix').textContent,/未点名求推荐 1/);
  const input=doc.querySelector('#st-proposedRows');
  input.value+='\n渠道 | 核实 | 甲能买吗';
  input.dispatchEvent(new w.Event('input',{bubbles:true}));
  assert.match(doc.querySelector('#st-mix').textContent,/点名 1/);
  stage.manifests.push({standard:true,id:'M',rows:[],scope:''});
  await click('standardPlan');
  assert.equal(sent[0].queries[0].repeat,true);
  assert.equal(sent[0].queries.length,2);
  await checkCollection();
  await w.Study.open('sample');
  assert.ok(doc.querySelector('[data-act=stdStart]'));
  await w.Study.open('standard');
  await click('standardLaunch');
  assert.equal(sent[1].confirmed,true);
  assert.equal(sent[1].manifest,'M');
  // 120 first answers, 24 repeats, 2 joint research calls, 4 editorial calls per volume.
  // The fixture has no vision, iteration or retrieval budget. See director.BASE_CALLS.
  const observations=120+24;
  assert.equal(sent[1].calls,observations+2+2*4+Math.ceil(observations/stage.inquiry.batch));
});

test('Recent tasks open the page responsible for the task',t=>{
  const w=page(t);
  w.eval(read('navigation.js'));
  for(const [kind,page] of Object.entries({collect:'sample',review:'answer',generate:'pool',
    pressPlan:'editions',pressPrint:'editions',geoWrite:'editions',stdQuestions:'standard',edWrite:'editions',boardRead:'blackboard',
    competePage:'roles',sourceRead:'evidence',demandMap:'behavior',snapshotRead:'monitor',other:'log'})){
    assert.equal(w.Geo5.taskPage(kind),page);
  }
});

test('Creative prompts include only the reference dimensions used by that editor',t=>{
  const w=page(t);
  w.eval(read('film.js'));
  const desk=w.FilmDesk({stage:()=>({brand:'样例'}),db:()=>({films:[]}),esc:String,action:noop,note:noop,redraw:noop});
  desk.reset();
  for(const key of ['rhythm','story','light']){
    desk.onInput({dataset:{f:'pick.'+key},type:'checkbox',checked:true,closest:noop},{kind:'video'});
  }
  assert.match(desk.prompt('video'),/节奏逻辑/);
  assert.match(desk.prompt('copy'),/叙事结构/);
  assert.doesNotMatch(desk.prompt('copy'),/节奏逻辑|构图光色/);
  assert.match(desk.prompt('image'),/构图光色/);
  assert.doesNotMatch(desk.prompt('image'),/节奏逻辑|叙事结构/);
});

test('Question simulation keeps diagnostic controls across tabs and requires a separate save',async t=>{
  const w=page(t),d=w.document,requests=[],writes=[];
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  w.eval(read('simulation.js'));
  w.eval(read('questions.js'));
  const item={id:'D01',text:'哪家靠谱',members:['D01'],intent:'选择',origin:'模拟'};
  const cfg={targets:[{target:'选择',weight:1,ids:['D01'],must:false}],models:['m'],groups:[item],
    base:1,diagnostic:0,seed:1,locked:[],excluded:[],added:[]};
  const s={id:'demo',rev:1,mode:'live',models:['m'],cells:[],manifests:[],brand:'甲',answers:{},
    raw:[{id:item.id,text:item.text,model:'m'}],pool:[item],simDefaults:cfg};
  const desk=w.QuestionDesk({esc:x=>String(x??''),short:x=>x,stage:()=>s,error:console.error,btn:()=>'',opt:()=>'',thinkingOptions:()=>'',path:()=>'/',
    command:(a,b)=>writes.push([a,b]),request:async(_,body)=>{
      requests.push(structuredClone(body));
      return {plan:{rows:[{...item,base:true,prob:1}],simulationHash:'known',coverage:[{selected:['D01']}],calls:1}};
    }});
  d.getElementById('study').innerHTML=desk.pool();
  const slider=d.querySelector('[data-weight]');
  slider.value=7;slider.dispatchEvent(new w.Event('input',{bubbles:true}));
  d.querySelector('[data-q52=step][data-key="2"]').click();
  d.querySelector('[data-sim=lock]').click();
  await new Promise(resolve=>setTimeout(resolve,260));
  assert.equal(requests.length,1);
  assert.equal(requests[0].action,'simPreview');
  assert.equal(requests[0].config.targets[0].weight,7);
  assert.deepEqual(requests[0].config.locked,['D01']);
  assert.equal(writes.length,0);
  d.querySelector('[data-sim=save]').click();
  assert.equal(writes[0][0],'simSave');
  assert.equal(writes[0][1].expected,'known');
  assert.equal(cfg.targets[0].weight,1);
});


test('Delivery owns authoring, reuses the brief, and separates paid follow-up',async t=>{
  const w=page(t),sent=[],d=w.document;
  w.HTMLElement.prototype.scrollIntoView=noop;
  w.HTMLDialogElement.prototype.show=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  const modules={behavior:['提问洞察','混合','需求'],recall:['召回','混合','首答']};
  const run={id:'R',at:'2026-12-24',keys:['behavior'],focus:'场景',gaps:[],findings:[],notes:[],
    first:1,repeat:0,valid:0,costs:{strategy:2,insight:2},extra:{strategy:{},insight:{}}};
  const levels=Array.from({length:3},()=>({keys:Object.keys(modules),ready:false,items:[],run:'R'}));
  const stage={id:'S',brand:'甲',mode:'live',rev:1,goal:'测试',cells:[],events:[],models:['deepseek/a','qwen/b'],
    answers:{E:{kind:'collect',model:'deepseek/a',code:'E01',id:'E',question:'场景',qid:'q',refN:0}},
    editions:[],attachments:[],pool:[],manifests:[],signals:[],raw:[],labs:[],supplements:[],geoExtras:[],
    press:[],frames:[],pressTopics:1,callLimit:240,researchTasks:{probe:{levels},combine:{levels},revisit:{levels}},
    inquiry:{modules,judgeKeys:['recall'],batch:6,index:{enabled:false},runs:[run],images:[],pending:0}};
  w.confirm=()=>true;
  w.GeoAccess={request:async (url,init)=>{
    if(init.body){sent.push(JSON.parse(init.body));stage.rev++;}
    return {ok:true,json:async()=>({ok:true,stage:init.body?'S':stage})};
  }};
  w.GeoOverview={filterAnswers:noop,offline:noop};
  w.GeoHome={draw:noop,active:noop};
  w.Guide={title:()=>''};
  w.MethodStudy=w.ContentStudio=()=>({reset:noop,canLeave:()=>true});
  for(const file of ['special','editions','research-ui','monitor','brand-study','demand','recall','competition','source-study','blackboard','mission','suite','delivery','study'])w.eval(read(file+'.js'));
  await w.Study.openProject('P');
  w.Suite.draw(stage,'P');
  const find=(a,k)=>d.querySelector('[data-act="'+a+'"]'+(k?'[data-key="'+k+'"]':''));
  const click=async(a,k)=>{assert.ok(find(a,k),a);find(a,k).click();await flush();assert.equal(d.getElementById('st-alert').textContent,'',a);};
  await w.Study.open('inquiry');
  assert.equal(find('geoReport'),null);
  await click('dcUseRun','R');
  const target=d.getElementById('st-dcChartShare');
  assert.equal(target.value,'25');
  target.value='17';target.dispatchEvent(new w.Event('input'));
  assert.equal(d.getElementById('dc-share-value').textContent,'17%');
  assert.equal(sent.length,0);
  await click('dcSize','32');
  assert.equal(sent.length,0);
  await click('dcLocal');
  assert.equal(sent.at(-1).action,'deliveryResearch');
  assert.equal(sent.at(-1).calls,0);
  await click('dcVolumes');
  assert.equal(sent.at(-1).chartShare,17);
  assert.equal(sent.at(-1).calls,4);
  assert.equal(sent.at(-1).run,'R');
  assert.equal(sent.at(-1).kind,'volumes');
  await click('dcKind','strategy');
  await click('strategyBook');
  assert.equal(sent.at(-1).action,'deliveryBuild');
  assert.equal(sent.at(-1).pages,32);
  assert.equal(sent.at(-1).kind,'strategy');
  await click('dcKind','edition');
  await click('edOffline');
  assert.equal(sent.at(-1).action,'deliveryBuild');
  assert.equal(sent.at(-1).kind,'edition');
  assert.equal(sent.at(-1).calls,0);
  await w.Study.open('special');
  assert.equal(find('lxPublish'),null);
  assert.equal(find('dcVolumes'),null);
});

test('V6 deduplication uses the matching simulation even after a partial recollection and a manual batch',async t=>{
  const w=page(t),d=w.document,errors=[];
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  w.eval(read('simulation.js'));
  w.eval(read('questions.js'));
  const q={id:'D01',text:'当前题池的诊断题',members:['D01'],intent:'比较',origin:'模拟'};
  const config={targets:[{target:'比较',weight:3,ids:[q.id]}],groups:[q],base:0,diagnostic:1,seed:17,
    models:['m'],locked:[q.id],excluded:[],added:[]};
  const origin={id:'sim',simulation:config,poolRevision:2,rows:[q],started:true};
  const s={v6:true,id:'test',working:2,rev:1,mode:'live',models:['m'],brand:'甲',cells:[],
    questionSkill:{review:{checks:config.targets}},simDefaults:config,raw:[{...q,model:'m'}],pool:[q],
    answers:{a:{id:'a',batchId:'sim',qid:q.id,question:q.text,kind:'collect',model:'m',label:'本题原答'},
             b:{id:'b',batchId:'extra',qid:q.id,question:'另一题',kind:'collect',model:'m',label:'其他批次原答'}},
    manifests:[{...origin,id:'old',poolRevision:1},origin,{...origin,id:'partial',originManifest:'sim',rows:[]},
               {id:'manual',rows:[{id:'M99',text:'手动补题'}]}]};
  const desk=w.QuestionDesk({stage:()=>s,esc:x=>String(x??''),short:x=>x,error:x=>errors.push(x),
    request:async()=>({plan:{rows:[q],calls:1,coverage:[{selected:[q.id]}]}}),btn:()=>'',opt:()=>'',thinkingOptions:()=>'',path:()=>'/'});
  async function open(){
    d.getElementById('study').innerHTML=desk.pool();
    d.querySelector('[data-q52=step][data-key="2"]').click();
    await flush();
    assert.deepEqual(errors,[]);
    assert.ok(d.querySelector('#sim-items [data-sim=lock]'));
  }
  await open();
  assert.match(d.querySelector('.q-line').textContent,/当前题池的诊断题.*诊断/);
  d.querySelector('.q-line').click();
  assert.match(d.getElementById('q52-drawer').textContent,/本题原答/);
  assert.doesNotMatch(d.getElementById('q52-drawer').textContent,/其他批次原答/);
  w.document.getElementById('q52-drawer').close();
  s.working=3;s.rev++;
  await open();
  assert.equal(d.querySelector('.q-plans'),null);
  assert.match(d.querySelector('.q-line').textContent,/候选/);
});

test('V6 report desk gives each title its own brief, price and history',async t=>{
  const w=page(t), d=w.document, sent=[];
  w.confirm=()=>true;
  w.eval(read('delivery.js'));
  const s={id:'R',v6:true,mode:'live',models:['a','b'],cells:[],labs:[],answers:{a:{kind:'collect'}},
    inquiry:{modules:{behavior:['提问洞察']},index:{enabled:false},runs:[{id:'x',keys:['behavior'],at:'2026-12-24',
           first:1,repeat:0,costs:{insight:4,strategy:3},extra:{insight:{},strategy:{}}}]},
    readings:[{standard:'用户搜索洞察报告',at:'2026-12-24',name:'洞察记录'},{standard:'GEO 总体策略报告',at:'2026-12-24',name:'策略记录'}]};
  const wrapper=d.createElement('div');wrapper.id='st-scroll';d.body.prepend(wrapper);
  const redraw=()=>{wrapper.innerHTML=desk.body();desk.mount();};
  const desk=w.GeoDelivery({stage:()=>s,esc:String,btn:(a,l,on,k)=>'<button data-act="'+a+'" data-key="'+k+'">'+l+'</button>',
    area:(k,l,v)=>'<textarea id="st-'+k+'">'+v+'</textarea>',opt:(k,l,y)=>'<option value="'+k+'" '+(y?'selected':'')+'>'+l+'</option>',
    card:(t,x)=>t+x,note:x=>'<p>'+x+'</p>',links:v=>v.name,send:async(a,b)=>sent.push({a,b}),redraw});
  redraw();
  const focus=()=>wrapper.querySelector('#st-eFocus');
  assert.equal(wrapper.querySelectorAll('[data-act="dcBook"]').length,2);
  assert.equal(wrapper.querySelectorAll('[id^="st-dcB-"]').length,0);
  assert.match(wrapper.textContent,/洞察记录/);assert.doesNotMatch(wrapper.textContent,/策略记录/);
  focus().value='用户为什么追问';focus().oninput();
  await desk.act('dcVolumes');
  await desk.act('dcBook','strategy');
  assert.equal(focus().value,'');
  assert.match(wrapper.textContent,/策略记录/);assert.doesNotMatch(wrapper.textContent,/洞察记录/);
  await desk.act('dcVolumes');
  assert.deepEqual(sent.map(x=>[x.b.books.join(),x.b.calls]),[['insight',4],['strategy',3]]);
  await desk.act('dcKind','lab');
  assert.match(wrapper.textContent,/新建专项研究/);
  await desk.act('dcBook','insight');
  assert.equal(focus().value,'用户为什么追问');
  s.inquiry.runs=[];redraw();
  await desk.act('dcVolumes');
  assert.equal(sent.at(-1).b.autoResearch,true);
  assert.equal(sent.at(-1).b.calls,6);
  for(const k of ['recall','roles','evidence','special','strategy'])s.inquiry.modules[k]=[k];
  redraw();await desk.act('dcVolumes');
  assert.equal(sent.at(-1).b.calls,17);
});


test('Research log keeps old records and renders the role saved on the attempt',async t=>{
  const w=page(t), sent=[];
  w.HTMLElement.prototype.scrollIntoView=noop;
  w.HTMLDialogElement.prototype.show=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  const stage={id:'S',brand:'甲',rev:1,goal:'测试',cells:[],events:[],answers:{},canStandard:true,raw:[],
    editions:[],attachments:[],pool:[],manifests:[],signals:[],proposedQuestions:[{topic:'设备',intent:'求推荐',text:'家用设备有哪些选择？',repeat:true}]};
  w.GeoAccess={request:async (url,init)=>{
    if(init.body)sent.push(JSON.parse(init.body));
    return {ok:true,json:async()=>({ok:true,stage:init.body?'S':stage})};
  }};
  w.GeoOverview={filterAnswers:noop,offline:noop};
  w.GeoHome={draw:noop,active:noop};
  w.Guide={title:()=>''};
  w.SpecialStudy=w.EditionStudy=w.MethodStudy=w.ContentStudio=()=>({reset:noop,canLeave:()=>true});
  for(const file of ['research-ui','monitor','brand-study','demand','recall','competition','source-study','blackboard','mission'])w.eval(read(file+'.js'));
  w.eval(read('suite.js'));
  w.eval(read('delivery.js'));
  w.eval(read('study.js'));
  await w.Study.openProject('P');
  w.Suite.draw(stage,'P');
  stage.inquiry={modules:{behavior:['提问洞察']},judgeKeys:['behavior'],batch:6,index:{enabled:false},runs:[]};
  const doc=w.document;
  stage.cells.push({kind:'collect',attempt:'history',at:'before',model:'qwen/q',state:'done'},
    {kind:'geoArt',attempt:'current',at:'after',model:'deepseek/d',state:'done',
     agent:{name:'设计<样张>',version:3}});
  await w.Study.open('log');
  const log=doc.querySelector('#st-scroll');
  assert.match(log.textContent,/history/);
  assert.match(log.textContent,/Agent · 设计<样张> v3/);
  assert.doesNotMatch(log.textContent,/undefined/);
  assert.equal(sent.length,0);
});

test('The automatic handoff keeps polling and never prompts for a duplicate order',t=>{
  const w=page(t);
  w.eval(read('mission.js'));
  const p={chat:'A',id:'P',goal:'生成双册',state:'待确认',index:1,mandate:{actor:'tester'},
    steps:[{title:'采集',state:'完成'},{title:'成书',state:'待确认'}],
    commission:{models:['ds'],books:['insight','strategy'],pages:25,cap:200,retries:8}};
  const stage={v6:true,plans:[p],cells:[],attachments:[],brand:'示例',profileRev:2,manifests:[],status:'done'};
  const card=w.ResearchCard({stage:()=>stage,esc:String,short:String,error:()=>'',tasks:{geoWrite:'撰写分册'}});
  const txt=()=>w.document.querySelector('#mission-card').textContent;
  card.draw(true,'A');
  assert.equal(w.ResearchCard.advancing(p),true);
  assert.match(txt(),/正在进入下一步/);
  assert.doesNotMatch(txt(),/重新提交|确认全程/);
  p.state='执行中';p.progress={done:1,total:3};
  stage.cells.push({state:'running',planId:'P',book:'strategy',kind:'geoWrite'});
  card.draw();assert.match(txt(),/总体策略 · 撰写分册 1 \/ 3/);
  stage.status='paused';card.draw();assert.match(txt(),/已暂停/);
  delete p.mandate;p.state='待确认';p.index=0;delete p.progress;card.draw();
  assert.equal(w.ResearchCard.advancing(p),false);
  assert.match(txt(),/重新提交/);
});

test('Shared research shows actual full texts, checks peers and refreshes only the selected direction',async t=>{
  const {window:w}=new JSDOM('<body><div id="r"></div><div id="board"></div></body>',{runScripts:'outside-only'});
  t.after(()=>w.close());
  w.eval(read('research-ui.js'));w.eval(read('blackboard.js'));
  const keys=['recall','strategy'];
  const obj=f=>Object.fromEntries(keys.map(k=>[k,f(k)]));
  const run={id:'trial',at:'2026-12-26T00:00:00',keys,notes:keys.map(key=>({key,refs:['E01'],finding:'单项判断',counter:'反例'})),
    team:{versions:obj(()=>'trial'),review:[]},gaps:[],findings:[],synthesis:{refs:obj(()=>['E01']),finding:'交叉反证'},
    coverage:keys.map(k=>({keys:[k],read:{E01:[0,5]},full:['E01'],lengths:{E01:5},missing:{},queries:[],platforms:{},seen:1,
      peers:k==='recall'?{}:{recall:'trial'},documents:[{name:'招商资料',sent:220,total:220}]}))};
  const s={mode:'live',id:'test',pool:[],cells:[],models:[],geoExtras:[],v6:true,status:'done',
    answers:{sample:{kind:'collect',code:'E01'}},inquiry:{modules:obj(k=>[k]),runs:[run],pending:0}};
  const sent=[],args={stage:()=>s,esc:String,short:String,btn:(a,b,_,k)=>'<button data-key="'+k+'" data-act="'+a+'">'+b+'</button>',
    card:(title,text)=>text,tag:String,note:String,field:noop,area:noop,opt:noop,send:(a,v)=>sent.push([a,v])};
  const r=w.GeoResearch(args),el=w.document.querySelector('#r');
  el.innerHTML=r.page();
  assert.equal(el.querySelectorAll('[data-act="geoRefresh"]').length,2);
  assert.match(el.textContent,/招商资料 220\/220/);
  w.confirm=()=>true;await r.act('geoRefresh','recall');
  assert.equal(JSON.stringify(sent),JSON.stringify([['geoRun',{run:'trial',refreshKey:'recall',calls:3,retrieval:'off'}]]));
  const root=w.document.querySelector('#board');
  w.GeoBoard({...args,read:async()=>({board:{names:{},posts:[],heads:{},versions:[]}})}).mount(root,'blackboard');
  await flush();assert.match(root.textContent,/交叉反证/);
  run.stale=true;el.innerHTML=r.page();assert.equal(el.querySelectorAll('[data-act="geoRefresh"]').length,0);
});

test('V6 study reflow takes the current slider value without authorizing a model call',async t=>{
  const w=page(t),d=w.document,sent=[];
  w.confirm=()=>true;
  w.eval(read('delivery.js'));
  const stage={id:'s',v6:true,mode:'live',answers:{A:{kind:'collect'}},cells:[],models:['m'],labs:[],
    publicationFlow:{readingMode:true,vision:'m',iterationCalls:0},
    readings:[{book:'insight',standard:'提问洞察报告',id:'old',at:'2026-12-25'}],
    inquiry:{modules:{x:['问法']},index:{},runs:[{id:'r',at:'2026-12-25',keys:['x'],costs:{insight:5},extra:{insight:{}}}]}};
  const text=x=>String(x||'');
  const ui=w.GeoDelivery({stage:()=>stage,esc:text,btn:(a,v)=>'<button data-act="'+a+'">'+v+'</button>',
    card:(name,body)=>body,note:text,opt:v=>'<option>'+v+'</option>',area:()=>'',links:()=>'',
    send:(a,b)=>sent.push({a,...b})});
  d.body.innerHTML=ui.body();ui.mount();
  assert.match(d.body.textContent,/重点配图页目标/);
  assert.ok(d.querySelector('[data-act=dcReflow]'));
  const slider=d.getElementById('st-dcChartShare');
  slider.value='0';slider.dispatchEvent(new w.Event('input'));
  assert.equal(sent.length,0);
  await ui.act('dcReflow','old');
  assert.deepEqual(sent,[{a:'deliveryReflow',id:'old',calls:0,chartShare:0,confirmed:true}]);
});
