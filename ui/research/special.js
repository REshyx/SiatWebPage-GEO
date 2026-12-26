/* Research add-ons share the parent stage, queue, evidence and report transport. */
window.SpecialStudy = function (ctx) {
  const {esc,btn,tag,opt,note,card,field,area,val,num,short,search,send,path,request,render,live,stage}=ctx;
  const types={labAsk:'同题采集',labVote:'独立盲审',labPage:'抓取原页',labVerify:'主张核验',labMind:'认知对照',labMarket:'比较同业',labNext:'模拟决策',labReply:'自然追问'};
  const $=id=>document.getElementById('st-'+id);
  let panel='home',which='',item='',data=null,origin='',lastStage='',viewId=0;
  const buttons=(list,key,sel)=>list.map(([k,t])=>btn(key,t,k===sel,k)).join('');
  const link=k=>btn('lxRef',k,false,k);
  const rows=a=>'<div class="lx-lines">'+a.map(t=>'<div class="st-line">'+t+'</div>').join('')+'</div>';
  const row=(t,v)=>'<div class="st-row"><span>'+t+'</span>'+v+'</div>';
  const select=(id,label,vals,def)=>'<label>'+esc(label)+'<select id="st-'+id+'">'+vals.map(k=>opt(k,k,k===def)).join('')+'</select></label>';
  const current=()=>stage()?.labs?.find(x=>x.plan.id===which)||stage()?.labs?.at(-1);
  const qlist=()=>stage().manifests.at(-1)?.rows||[];
  function fresh(s) {
    if(s?.id!==lastStage){
      which='';data=null;panel='home';item='';lastStage=s?.id;viewId++;
    }
  }
  function draftPlan(s){
    if(s.mode==='replay'||!qlist().length)return card('专项研究',note('先在本项目完成三家同题首答，再选择需要复核的范围。历史回放支持只读首报。'));

    return card('从已有回答继续研究',note('保留本期的首答与复核版本。新采集只进入专项，预演不发外部请求。')+
      field('lxCat','目标品类与区域')+area('lxExpected','企业希望被如何理解（盲审结束后才用于对照）',s.brief,4)+
      '<div class="st-row">'+field('lxRandom','随机抽查题数',1,'number')+field('lxTarget','定向题数',2,'number')+field('lxPages','原页数量上限',8,'number')+field('lxSeed','随机种子',20261216,'number')+'</div>'+
      '<details><summary>指定定向题，留空由系统选择</summary>'+note('先分层抽查，再查入口冲突、主体混淆和发现缺口。同一题只发一次。')+qlist().map(q=>'<label><input type="checkbox" id="st-lxFocus-'+esc(q.id)+'"> '+esc(q.id+'　'+q.text)+'</label>').join('')+'</details>')+
      card('可选 · 单因素配对实验',note('只改变一个变量。用 {品牌} 与 {变量} 标记替换位置，其他措辞相同。留空则跳过配对。')+
      field('lxHyp','待检验的假设')+area('lxTpl','实验问法', '',2)+
      '<div class="st-row">'+field('lxLow','条件一')+field('lxHigh','条件二')+field('lxControl','参照品牌（可选）')+'</div>'+
      note('判定方向为从条件一到条件二，建议是否变弱。首测出现变化或低档已劝退时，三家全部倒序复测。符合预设规则后才追加参照。'))+
      btn('lxPlan','预演并冻结清单',true);
  }
  function overview(l){
    const p=l.plan;
    const cells=stage().cells.filter(j=>j.lab===p.id);
    const used=cells.filter(x=>x.attempt);
    const completed=cells.filter(x=>x.state==='done');
    const left=cells.filter(x=>x.state==='running'||x.state==='queued');
    const excluded=cells.filter(x=>x.state==='skipped');
    const resultCount=Object.values(l.answers).filter(x=>x.judges===2).length;
    const revisit=p.selected.map(r=>row(tag(r.qid)+' '+esc(qlist().find(q=>q.id===r.qid)?.text),tag(r.role))+note(r.reason));
    let h=card('研究范围',tag(p.category)+' '+esc(p.expected)+note('三家各自答题，其余两家独立盲审。盲审不含企业期望、答题平台、既有标签或其他裁判结论。'));
    h+=card(l.started?'本次专项进度':'授权前预演','<div class="lx-stats">'+[
      ['首期复用',Object.keys(p.base).length],['复测题',p.selected.length],['实验上限',p.tasks.filter(x=>x.phase!=='R').length+' 答'],['已发 / 已排上限',used.length+' / '+(l.scheduled||p.calls)]
      ].map(([k,v])=>'<div><small>'+esc(k)+'</small><b>'+esc(v)+'</b></div>').join('')+'</div>'+
      note('初始计划上限 '+p.calls+' 次，追问和认知另计。'+Object.entries(p.estimate).map(([k,n])=>types[k]+' '+n+' 次').join('　·　'))+
      (!l.started?field('lxCalls','本轮请求上限（含盲审和原页核查）',p.calls,'number')+btn('lxStart','按清单启动专项',true):
      note('已完成 '+completed.length+' 项　·　待完成 '+left.length+' 项　·　条件未触发 '+excluded.length+' 项　·　双审 '+resultCount+' 答')+
      (Object.entries(l.answers).some(([k,r])=>!k.startsWith('F')&&r.judges<2)?btn('lxCheck','补齐缺失盲审'):'')+
      (l.baseChanged?note('首期标注已有变化，本专项保留原采样依据。'):''))+
      note('按请求次数控制。原生检索、超时与计费以平台账单为准。'));
    h+=card('补采依据 · 种子 '+p.seed,rows(revisit)||note('本轮不做复测。'));
    if(p.template)h+=card('已冻结的实验',esc(p.hypothesis)+note(p.template+'　'+p.low+' → '+p.high)+note(p.gate)+
      '<details><summary>实际题面与顺序</summary>'+rows(p.tasks.filter(x=>x.phase!=='R').map(x=>tag(x.code)+' '+esc(short(x.model)+'　顺序 '+x.position+'　'+x.text)))+'</details>');
    return h+note('计划指纹　'+l.seal);
  }
  function find(l){
    const a=l.matches;
    let h=card('同平台复测',note('只有原题、模型和检索状态一致，且两次均可判断时才比较。随机抽查与定向复测单列，复测不加入首答。'));
    for(const role of ['随机','定向']){
      const m=a.filter(x=>x.role===role),valid=m.filter(x=>x.comparable);
      if(!m.length)continue;
      h+=card(role+' · 可比 '+valid.length+' / '+m.length,rows(m.map(x=>row(esc(x.qid+'　'+short(x.model)+'　')+link(x.parent)+' '+esc(x.before)+' → '+link(x.code)+' '+esc(x.after),tag(x.direction)))));
    }
    const roots=Object.keys(l.plan.base).sort();
    h+=card('自然追问路径',note('根据实际回答选择继续问、另查或结束。轮数设置仅用于限制支出，用户决定离开后停止。')+
      '<label>起点<select id="st-lxRoot">'+roots.map(k=>opt(k,k+' · '+short(l.answers[k].model)+' · '+l.answers[k].question)).join('')+'</select></label>'+
      field('lxTurns','最多追加轮数，每轮至多 2 次请求',2,'number')+btn('lxPath','运行路径')+
      Object.values(l.paths).map(p=>'<div class="st-line">'+link(p.root)+' '+esc(l.answers[p.root].question)+p.decisions.map((x,i)=>'<p>'+tag(x.action)+' '+esc(x.why)+' '+(p.steps[i]?link(p.steps[i])+' '+esc(x.text):'')+'</p>').join('')+note(p.closed||'执行中或未完成')+'</div>').join(''));
    return h;
  }
  function market(l){
    return card('每组实际分母',rows(l.groups.map(g=>'<b>'+esc(g.name)+'</b>'+note(g.q+' 题　'+g.total+' 答　品牌字面出现 '+g.present+'　可判 '+g.valid)+
      esc(Object.entries(g.choices).map(([k,n])=>k+' '+n).join('　'))+'<div class="st-row">'+g.ids.map(link).join('')+'</div>')))+
      card('未点名题中的其他商家',l.market.length?rows(l.market.map((x,i)=>row(link(x.code)+' '+esc(x.name)+' '+tag(x.excluded?'已排除':x.role),btn('lxPeer',x.excluded?'恢复':'排除',false,i))+note(x.quote)+(x.review?note('复核依据 · '+x.review):''))):note('在认知偏差中运行对照，按原文提取同业名称与角色。'));
  }
  function mind(l){
    const a=l.analysis;
    return card('企业期望',esc(l.plan.expected)+note('只对可归属到目标的回答提炼印象与限制。例证不代表需求频率。')+
      (l.analysisStale?'<p class="st-note">标注已变化，需重新对照。</p>':'')+btn('lxAnalyze',a?'重新对照':'对照认知并分析其他商家',true)+note('本次至多 '+(l.market.length?1:2)+' 次模型请求。'))+
      card('逐字核对',note('只统计主体相符的首答，按检索状态列出次数和实际分母。否定和引用也会命中，不能直接判断认同。修改不调用模型。')+
        field('lxTerms','用逗号分隔，最多十个词',l.terms.map(x=>x.term).join('，'))+btn('lxTerms','更新核对词')+
        rows(l.terms.map(r=>'<b>'+esc(r.term)+'</b>'+r.hits.map(x=>row(esc(search(x.mode))+'　'+x.ids.map(link).join(' '),tag(x.ids.length+' / '+x.total))).join(''))))+
      (a?a.themes.map(t=>card(t.dimension,tag('期望')+' '+esc(t.expected)+GeoText.md(t.observation)+
        ['matches','limits'].map(k=>'<b>'+(k==='matches'?'呼应':'边界与反例')+'</b>'+rows(t[k].map(r=>link(r.code)+' '+esc(r.text)))).join(''))).join(''):'')+
      card('需单独核实的主体表述',note('即使双审一致，也要对照原文中的经营主体、同名或归属措辞。关键词命中仅作提示。')+rows(Object.entries(l.alerts).map(([k,texts])=>link(k)+' '+tag(l.results[k].via)+note(texts[0]))))+
      card('主体归属与分歧',rows(Object.entries(l.results).filter(([k,v])=>v.via==='双审分歧'||['混合','存疑','错位'].includes(v.identity)).map(([k,v])=>row(link(k)+' '+esc(l.answers[k].question),tag(v.identity+' · '+v.via)))));
  }
  function pairs(l){
    const p=l.plan;
    if(!p.template)return note('本次未安排配对实验。');
    const g=l.gates;
    return card('实验判定',esc(p.hypothesis)+'<p>'+tag(l.verdict.label)+'　严格可比 '+l.verdict.valid+' 对'+'</p>'+note(p.gate)+
      note('A 首测　B 反转顺序　C 参照品牌。对照值 '+p.low+' → '+p.high+'。参照品牌另列。')+
      Object.entries(g).map(([key,x])=>row(tag(key)+' '+(x.run?'已触发':'未触发'),(!x.run&&(key==='B'?l.verdict.repeat:l.verdict.control))?btn('lxContinue','复核后继续 · 上限 9 次',false,key):'')).join(''))+
      card('每对的原文与结论',rows(l.pairs.map(x=>row(tag(x.phase)+' '+esc(short(x.model))+' '+link(x.codes[0])+' '+esc(x.grades[0])+' → '+link(x.codes[1])+' '+esc(x.grades[1]),tag(x.direction))+note(x.reason||search(x.search)))))+
      note('任一侧存在评审标签分歧，整对排除。即使各档持平，风险提醒也可能不同。');
  }
  function source(l){
    return card('引用与原页核对',note('按网址去重，优先涉及品牌的页面，同时覆盖不同域名。网页能读不代表主张成立，每页先核一条，再由顾问复核。')+
      rows(l.plan.pages.map(x=>{
        const c=l.checks[x.key],p=l.pages[x.key];
        return row(link(x.key)+' '+esc(x.domain)+' '+esc(x.title),tag(p?.status||'待采'))+
          (c?'<p>'+tag(c.level)+' '+tag(c.identity)+' '+link(c.code)+' '+esc(c.claim)+'</p>'+note(c.note):'')+
          '<div class="st-row"><small>关联原答</small>'+[...new Set(x.links.map(t=>t.code))].map(link).join('')+'</div>';
      })));
  }
  function listing(l){
    return card('全部观测 · '+Object.keys(l.answers).length,rows(Object.keys(l.answers).sort().map(k=>{
      const x=l.answers[k],d=l.results[k];
      return row(link(k)+' '+esc(short(x.model)+'　'+x.question),tag(k.startsWith('F')?'路径':d.identity+' · '+d.choice))+
      note(search(x.search)+'　'+x.refs+' 条来源　'+(k.startsWith('F')?'不计入首答':d.via));
    })));
  }
  function inspect(l){
    const a=data.answer,d=data.decision;
    const back=btn('lxBack','← 返回专项');
    if(a){
      return back+'<h2>'+esc(item+' · '+a.question)+'</h2>'+tag(short(a.model))+' '+tag(search(a.searchMode))+note(a.at+'　原答摘要 '+a.sha)+
      (item.startsWith('F')?'':card('独立判断 · '+d.via,'<div class="st-grid">'+Object.entries(data.judges).map(([m,x])=>card(short(m),tag(x.identity)+' '+tag(x.choice)+' '+tag(x.grade)+
          GeoText.md(x.impression)+'<div class="st-quote">'+GeoText.md(x.quote)+'</div>'+GeoText.md(x.reason)+note('限制 '+(x.risk||'未摘录')))).join('')+'</div>'+
          '<details><summary>复核主体、选择或档位</summary>'+
          select('lxI','主体',['相符','未现','存疑','混合','错位','缺失'],d.identity)+select('lxChoice','选择',['未提及','提及','候选','条件推荐','明确推荐','劝退','不明'],d.choice)+select('lxGrade','配对档位',['劝退','保留','条件','推荐','排除'],d.grade)+
          area('lxQuote','连续原答摘录',d.quote||'')+field('lxReason','复核依据')+btn('lxCorrect','保存复核',true)+'</details>'))+
      card('原答',GeoText.evidence(a.answer))+
      card('引用与检索',rows(a.refs.map(r=>esc(r.title||r.domain)+' '+tag(r.depth)+' '+esc(r.via)+' '+(r.start>=0?'位置 '+r.start:'未绑定')+note(r.url)))+
      '<details><summary>检索轨迹</summary><div class="st-answer">'+esc(JSON.stringify(a.trace,null,2))+'</div></details>')+
      note('保留 '+data.history.length+' 次复核。');
    }
    const p=data.page,c=data.check||{},r=l.plan.pages.find(x=>x.key===item);
    return back+'<h2>'+esc(r.key+'　'+(p.title||r.title))+'</h2>'+card('原页证据',tag(p.status)+' '+esc(p.at)+note(p.final||r.url)+note('页面日期 '+(p.date||'未识别')+' · 内容摘要 '+(p.hash||'未获取'))+
      note('同网址的原答及引用位置')+rows(r.links.map(x=>link(x.code)+' '+esc(x.via+' / '+x.depth+'　'+(x.offset>=0?'位置 '+x.offset:'未绑定')))))+
      card('主张与支撑',GeoText.md(c.claim)+GeoText.md(c.note)+tag(c.level||'尚未核验')+' '+tag(c.identity||'未确认')+'<p class="st-quote">'+esc(c.quote)+'</p>'+
      '<details><summary>调整核验</summary>'+select('lxCode','原答编号',[...new Set(r.links.map(t=>t.code))],c.code)+
      select('lxLevel','关系',['不足','支持','冲突','不相关'],c.level)+select('lxMatch','主体',['不明','相符','异主体'],c.identity)+
      area('lxClaim','原答中的具体主张',c.claim||'')+area('lxQuote','原页中的依据',c.quote||'')+field('lxReason','地域、时点与核验依据')+btn('lxSaveSource','保存核验',true)+'</details>')+
      card('已抓取的正文',GeoText.evidence(p.text||p.error||'无可读原文'));
  }
  function modules(s){
    const entries=Object.entries(s.researchTasks||{}).filter(([,v])=>v.levels[1].preset);
    if(!entries.length||s.mode!=='live')return '';
    const latest=(s.researchHistory||[]).slice(-4).reverse();
    return card('按问题新建专项',note('每项都可以单独运行，结果保存在研究组合。下方实验另有复测、盲审和原页核验。')+
      '<div class="dc-grid">'+area('lxQuestion','专项要回答的问题（可选）','',2)+
      '<label>研究模块<select id="st-lxModule">'+entries.map(([k,v])=>opt(k,v.title)).join('')+'</select></label></div>'+
      '<div class="st-row">'+btn('lxTask','复算已有记录 · 0 次',true,'local')+btn('lxTask',s.v6?'双方向深研与综合研判 · 5 次':'联合研判 · 2 次',false,'analyse')+
      btn('tab','自选模块组合',false,'inquiry')+'</div>'+
      (latest.length?'<details><summary>最近的研究任务</summary>'+latest.map(x=>note(x.at.slice(0,16).replace('T',' ')+' · '+x.origin+' · '+(s.researchTasks[x.module]?.title||x.module)+' · '+x.calls+' 次上限')).join('')+'</details>':''));
  }
  function body(){
    const s=stage();fresh(s);
    const l=current();
    const tools=modules(s);
    if(!l)return tools+draftPlan(s);
    const all=s.labs;
    if(data)return inspect(l);
    const panes=[['home','计划'],['find','复测与追问'],['mind','认知'],['market','推荐'],['source','证据链'],['pair','实验'],['list','原答']];
    const header=tools+'<div class="st-row"><span><b>'+esc(s.brand)+' / 专项验证</b></span>'+buttons(all.map((r,i)=>[r.plan.id,'专项 '+(i+1)]),'lxSelect',panel==='new'?'':l.plan.id)+btn('lxNew','＋ 新专项')+'</div>'+
      '<div class="st-row">'+buttons(panes,'lxPanel',panel)+'</div>';
    if(panel==='new')return header+draftPlan(s);
    if(!l.started&&panel!=='home')return header+note('请先在计划中核定范围并授权。');
    return header+(l.started?btn('dcUseLab','带到交付中心',false,l.plan.id):'')+({home:overview,find,mind,market,source,pair:pairs,list:listing})[panel](l);
  }
  async function action(a,k){
    const l=current();
    const cmd=(action,obj={})=>send(action,{lab:l?.plan.id,...obj},'special');
    function goto(tab){
      data=null;item='';panel=tab;viewId++;
      ctx.clear();
      render(true);
    }
    if(a==='lxTask'){
      const calls=k==='local'?0:stage().v6?5:2;
      if(calls&&!confirm('只研判已有证据，确认授权 '+calls+' 次外部请求？'))return;
      return send('researchTask',{module:val('lxModule'),focus:val('lxQuestion'),mode:k,level:1,confirmed:true,calls},'inquiry');
    }
    if(a==='lxPanel')return goto(k);
    if(a==='lxSelect'){which=k;return goto('home');}
    if(a==='lxNew')return goto('new');
    if(a==='lxBack')return goto(panel);
    if(a==='lxRef'){
      const id=++viewId;
      if(!l.answers[k]&&!l.pages[k])throw new Error('该条尚未完成，查看记录了解进度');
      const r=await request(path('special/'+l.plan.id+'/'+k));
      if(viewId!==id||l.plan.id!==current()?.plan.id)return;
      ctx.clear();item=k;data=r;render(true);return;
    }
    if(a==='lxTerms')return cmd('labTerms',{terms:val('lxTerms').split(/[,，、]/).map(x=>x.trim()).filter(Boolean)});
    if(a==='lxPeer'){
      const x=l.market[Number(k)];
      const reason=window.prompt('请记录'+(x.excluded?'恢复':'排除')+'「'+x.name+'」的依据');
      if(reason?.trim())return cmd('labPeer',{unit:x.code,name:x.name,include:!!x.excluded,reason});
      return;
    }
    if(a==='lxPlan'){
      const focus=qlist().filter(q=>$('lxFocus-'+q.id)?.checked).map(q=>q.id);
      const opts={category:val('lxCat'),expected:val('lxExpected'),template:val('lxTpl'),low:val('lxLow'),high:val('lxHigh'),control:val('lxControl'),hypothesis:val('lxHyp'),
        random:num('lxRandom'),target:num('lxTarget'),pages:num('lxPages'),seed:num('lxSeed')};
      if(focus.length)opts.focus=focus;
      const old=stage().labs?.length||0;
      await cmd('labPlan',opts);
      if(stage().labs.length>old){which='';goto('home');}
      return;
    }
    if(a==='lxStart')return cmd('labStart',{seal:l.seal,calls:num('lxCalls')});
    if(a==='lxCheck')return cmd('labRecheck',{calls:Math.max(1,Object.entries(l.answers).reduce((n,[k,v])=>n+(k.startsWith('F')?0:2-v.judges),0))});
    if(a==='lxAnalyze')return cmd('labInterpret',{calls:2});
    if(a==='lxContinue')return cmd('labContinue',{phase:k,calls:9});
    if(a==='lxPath')return cmd('labPath',{turns:num('lxTurns'),calls:2*num('lxTurns'),unit:val('lxRoot')});
    if(a==='lxSaveSource'||a==='lxCorrect'){
      const version=stage().rev;
      if(a==='lxCorrect')await cmd('labCorrect',{unit:item,identity:val('lxI'),choice:val('lxChoice'),grade:val('lxGrade'),quote:val('lxQuote'),reason:val('lxReason')});
      else await cmd('labCheck',{unit:item,identity:val('lxMatch'),code:val('lxCode'),claim:val('lxClaim'),quote:val('lxQuote'),level:val('lxLevel'),reason:val('lxReason')});
      if(stage().rev!==version)goto(panel);
    }
  }
  return {body,action,types,reset(){which='';data=null;panel='home';lastStage='';viewId++;}};
};
