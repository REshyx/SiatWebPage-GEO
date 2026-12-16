window.MethodStudy=({esc,btn,tag,opt,note,card,field,area,val,num,short,send,render,stage,clear})=>{

  const panels={home:'方法库',edit:'新建与修订',cases:'评测集',notes:'经验',history:'试验记录'};
  const kinds={python:'隔离 Python',sql:'只读 SQL',role:'专业角色'};
  const row=h=>'<div class="st-row">'+h+'</div>';
  const line=h=>'<div class="st-line">'+h+'</div>';
  const more=(title,h)=>'<details><summary>'+esc(title)+'</summary>'+h+'</details>';
  const select=(id,label,items,current)=>'<label>'+esc(label)+'<select id="st-'+id+'">'+Object.entries(items).map(([k,t])=>opt(k,t,k===current)).join('')+'</select></label>';
  const code=x=>'<pre class="mt-code">'+esc(x)+'</pre>';
  const badge=(ok,label)=>'<b class="'+(ok?'mt-pass':'mt-fail')+'">'+esc(label)+'</b>';
  const stamp=t=>new Date(t).toLocaleString('zh-CN',{hour12:false});
  let panel='home',parent='',chosen='',memory='',filter='',kind='python';
  let focus='';
  function reset(){focus='';panel='home';parent=chosen=memory=filter='';kind='python';}
  function change(page){panel=page;clear();render(true);}
  function library(m){
    const n=m.versions.filter(v=>v.active).length;
    const last=stage().cells.filter(j=>j.kind.startsWith('method')).at(-1);
    return (last?.state==='failed'?card('本次未完成',note(last.error+' · 请调整后重新授权，详见试验记录。')):'')+card('',tag('本委托限定')+'<h2>方法与工具</h2><p>'+esc(m.description||'可从已有研究中积累经验，建立首答后可运行工具。')+'</p>'+
      note(n+' 个版本试用中 · '+m.runs.length+' 次对照与探索。试用只在这里执行，首答、评审和报告保持原版。')+
      row(btn('mtNew','让 AI 拟定方法',true)+btn('mtNew','写 SQL',false,'sql')+btn('mtNew','创建角色',false,'role')))+
      [...m.versions].reverse().map(v=>{
        const d=v.spec,t=m.trials[v.id],r=m.runs.filter(x=>x.version===v.id).at(-1);
        const state=v.active?'试用中':v.blocked?'已阻断':v.disabled?'已停用':v.eligible?'可试用':d.target==='explore'?'探索':r?.ended?(r.current?'未通过':'需重验'):'候选';
        return card('',row('<strong>'+esc(v.id+'　'+d.title)+'</strong>'+tag(kinds[d.kind])+tag(state))+
          '<p>'+esc(d.gap)+'</p>'+note([v.by,stamp(v.at),v.parent?'基于 '+v.parent:'',short(d.model)].filter(Boolean).join(' · '))+
          (v.active?'<p class="mt-pass">还可用 '+t.left+' 次，至 '+esc(stamp(t.until))+'</p>':'')+
          more(d.kind==='role'?'角色指令与权限':'查看代码与输入',code(d.content)+note(d.scope)+note(v.hash))+
          (r?line(row('<span>'+esc(r.id+'　'+(r.level||'执行中'))+'</span>'+btn('mtResult','查看对照',false,v.id))):'')+
          (d.target==='count'&&!v.disabled?select('use'+v.id,'本次结果的用途',{describe:'描述本批结果',rank:'比较平台排名',cause:'推断因果'},'describe'):'')+
          row((!v.disabled?btn(v.active?'mtApply':'mtTest',v.active?'试用并核验':d.target==='explore'?'运行探索':'运行对照',true,v.id):'')+
          btn('mtEdit','修订为新版',false,v.id)+(!v.disabled?btn('mtStop',v.active?'停用并回退':'停用',false,v.id):''))+
          (v.eligible&&!v.active?more('限量试用或恢复此版',note('同一任务只启用一个版本。关键错误自动停用，回退到仍有授权的前版或标准方法。')+
            row(field('limit'+v.id,'次数 · 1–10',2,'number')+field('hours'+v.id,'有效小时 · 1–168',24,'number')+btn('mtTrial','确认试用',true,v.id))):''));
      }).join('');
  }
  function editor(m){
    const d=m.versions.find(v=>v.id===parent)?.spec||{};
    const tool=kind!=='role';
    return card(parent?'基于 '+esc(parent)+' 修订':'新建方法',
      row(Object.entries(kinds).map(([k,t])=>btn('mtNew',t,k===kind,k)).join(''))+
      area('gap','这次需要解决什么问题',d.gap||focus||(tool?'复算可归属的推荐，排除主体不清的回答，保留优先推荐。':'辨别下单说明与实际选用建议，排除同名主体。'),2)+
      select('model','拟定模型 / 角色执行模型',Object.fromEntries(stage().models.map(k=>[k,k])),d.model)+
      (tool?select('target','用途',{count:'推荐核对 · 可验证',explore:'内部探索 · 不可引用或晋级'},d.target||(focus&&kind==='sql'?'explore':'count'))+note(m.scope):note('只读选定的题目与答复片段，不联网。逐条给出推荐判断与依据。'))+
      row(btn('mtDesign','AI 拟定候选 · 1 次请求',true))+note('只生成可编辑的候选和经验草稿。不会直接运行或替换原有方法。'))+
      card('手动保存',field('name','方法名称',d.title||'')+
      area('content',tool?'程序':'角色指令',d.content||(kind==='sql'?"SELECT DISTINCT id FROM rows WHERE valid=1 AND label IN ('R','P')":tool?'result = [r["id"] for r in rows if r["valid"] == 1 and r["label"] in ("R","P")]':''),5)+
      note('保存后重新验收。SQL 支持分组和聚合，Python 限单个列表推导式。')+btn('mtSave','另存候选',true));
  }
  function cases(m){
    const last=new Map(m.cases.map(x=>[x.id,x]));
    const x=m.candidates.find(t=>t.id===chosen)||m.candidates[0];
    if(!x)return card('评测集',note('暂无首答或审读记录。'));
    const r=last.get(x.id);
    const n=[...last.values()].filter(x=>!x.report&&x.status==='confirmed').length;
    return card('判例复核',note(m.candidates.length+' 条候选，'+n+' 条回答已确认作回归。报告按单独判据存档。角色评测剩余 '+m.remaining+' 个未见合成题组，仅用于项目试用。')+
      '<div class="mt-grid"><div class="mt-list">'+m.candidates.map(t=>'<button data-act="mtCase" data-key="'+esc(t.id)+'" class="'+(x.id===t.id?'primary':'')+'">'+esc(t.id+'　'+(last.get(t.id)?.status==='confirmed'?'已确认':last.has(t.id)?'争议':t.why.split(' · ')[0]))+'</button>').join('')+'</div>'+
      '<div>'+tag(x.id)+'　'+esc(x.question)+note(x.why)+note((x.votes||[]).join(' / '))+
      '<div class="st-answer">'+esc(x.excerpt)+'</div>'+note('来源 '+x.source+' · '+x.sha.slice(0,12)+(x.report?'':' · 截取开头最多 900 字'))+
      (x.report?area('expect','审读判据',r?.expected||'',2):select('expect','片段预期判断',Object.fromEntries(m.options.map(k=>[k,k])),r?.expected||x.expected||'存疑'))+
      area('basis','审核依据',r?.basis||'',2)+row(btn('mtConfirm','确认回归',true,x.id)+btn('mtDispute','标为争议',false,x.id))+
      more('历次判据与依据',m.cases.filter(t=>t.id===x.id).reverse().map(t=>line(esc('修订 '+t.rev+' · '+t.expected+' · '+t.basis)+note(stamp(t.at))+btn('mtRestore','恢复此判据',false,t.rev))).join(''))+'</div></div>');
  }

  function notes(m){
    const n=m.notes.find(t=>t.id===memory);
    return card('经验与检索',note('对话保留会话上下文。启用的经验按关键词检索，先限委托或项目，再选最相关的三条。团队共享关闭。只作背景，不改变采集、计数和正式报告。')+
      (n?tag('基于 '+n.id):'')+area('text','经验或事实',n?.text||'',2)+field('tags','触发词 · 空格分隔',n?.tags||'')+
      select('layer','适用范围',{'委托':'当前委托','项目':'同项目下的委托'},n?.layer)+row(btn('mtNote','保存并启用',true)+(n?btn('mtMemory','取消修订'):'')))+
      [...m.notes].reverse().map(t=>card('',row(tag(t.id+' · '+t.layer)+badge(t.enabled,t.enabled?'已启用':'未启用'))+
        '<p>'+esc(t.text)+'</p>'+note('关键词　'+t.tags+' · 来源 '+t.source+(t.parent?' · 基于 '+t.parent:''))+
        row(btn('mtMemory','修订',false,t.id)+btn('mtMute',t.enabled?'停用':'启用此版',false,t.id)))).join('')+
      card('最近检索',m.reads.map(r=>line(esc(stamp(r.at)+' · '+r.hits.map(h=>h.stage.slice(-6)+' / '+h.id+' 命中 '+h.why.join('、')).join('，')))).join('')||note('暂无命中'));
  }
  function history(m){
    const jobs=stage().cells;
    const fails=jobs.filter(j=>j.kind.startsWith('method')&&j.state==='failed');
    const list=m.runs.filter(t=>!filter||t.version===filter).reverse();
    return row('<span>同批输入对照 · 合成检查仅支持有限试用</span>'+(filter?btn('mtResult','全部版本'):'')+btn('mtPanel','返回方法库',false,'home'))+
      list.map(r=>{
        const v=m.versions.find(t=>t.id===r.version);
        const js=jobs.filter(j=>r.jobs.includes(j.id));
        const score=!r.ended?'执行中':r.table?'探索结果':r.passed?'通过':'未通过';
        return card('',row('<strong>'+esc(r.id+'　'+r.version+' · '+v.spec.title)+'</strong>'+tag(r.trial?'试用':'验收')+badge(r.passed||r.table,score))+
          note(stamp(r.at)+' · '+(r.current?'当前口径':'历史快照')+' · '+(r.level||''))+
          (r.error?note(r.error):'')+(r.cite?'<p class="st-quote">'+esc(r.cite)+'</p>':'')+
          (r.table?code(JSON.stringify(r.table,null,2))+note('共 '+r.n+' 行，最多预览 60 行'):'')+
          (r.actual?line(badge(r.actual.ok,r.actual.ok?'本批与逐答复算一致':'本批不一致')+'　'+esc(r.actual.error||r.samples+' 条首答')+
            note(r.groups.map(g=>g.model+'　'+g.n+' 条 / 可判定 '+g.valid+' / 推荐 '+g.hits.length).join('　'))+
            more('本次输入与逐答核对',note('用途 · '+({rank:'平台排名',cause:'因果推断',describe:'本批描述'})[r.use])+code(r.evidence.map(x=>[x.id,x.qid,x.platform,x.label,x.valid?'可判':'待核'].join('　')).join('\n')))+
            r.checks.map(c=>line(badge(c.ok,c.ok?'通过':'拦截')+'　'+esc(c.name+' · '+c.n+' 条　'+(c.error||''))+
              (!c.ok?note('漏计 '+(c.miss||[]).join('、')+'　误计 '+(c.extra||[]).join('、')+'　重复 '+(c.duplicates||0)):''))).join('')):'')+
          (r.tests?note('改进 '+r.improved+' 条 · 退步 '+r.regression+' 条 · '+short(r.base.model)+' 对照 '+short(v.spec.model))+
            r.tests.map(t=>line(esc(t.id+' · '+t.set+' · '+t.group+'　'+t.baseline+' → '+t.got+'　')+
              (t.expected?badge(t.ok,'预期 '+t.expected+(t.worse?' · 退步':'')):tag('待人工确认'))+note(t.reason)+more('查看片段 · '+t.target,note(t.question)+code(t.excerpt)))).join(''):'')+
          more('版本、费用与输入指纹',code(v.spec.content)+note('冻结 '+r.seal)+note(js.map(j=>[j.attempt||'待派发',j.local?'隔离计算 · 不调模型':short(j.model)+' / '+(j.usage?.total_tokens??'未知')+' tokens · 金额待对账'].join(' · ')).join('　'))));
      }).join('')+card('变更与异常',fails.map(j=>note(stamp(j.at)+' · '+j.error)).join('')+
       m.actions.slice().reverse().map(a=>line(esc([stamp(a.at),a.what,a.key,a.reason].join('　')))).join('')||note('暂无变更'));
  }
  function body(){
    const m=stage().methods;
    if(!m)return note('请刷新获取方法库');
    return '<div class="mt-nav">'+Object.entries(panels).map(([k,t])=>btn('mtPanel',t,panel===k,k)).join('')+'</div>'+
      ({home:library,edit:editor,cases,notes,history})[panel](m);
  }
  async function action(a,k){
    const m=stage().methods;
    const v=m.versions.find(t=>t.id===k);
    const post=async(key,args,page=panel)=>{
      const s=stage(),rev=s.rev;
      await send('method'+key,args);
      if(stage()?.id!==s.id||stage().rev===rev||document.getElementById('st-alert')?.textContent)return;
      panel=page;clear();render(true);
    };
    if(a==='mtPanel'){filter='';return change(k);}
    if(a==='mtNew'||a==='mtEdit'){parent=v?.id||'';kind=v?.spec.kind||k||'python';return change('edit');}
    if(a==='mtCase'){chosen=k;return change('cases');}
    if(a==='mtResult'){filter=k;return change('history');}
    if(a==='mtMemory'){memory=k;return change('notes');}
    if(a==='mtNote'){const old=memory;memory='';return post('Note',{parent:old,text:val('text'),tags:val('tags'),layer:val('layer'),enable:true});}
    if(a==='mtMute')return post('Mute',{id:k,enable:!m.notes.find(t=>t.id===k).enabled});
    if(a==='mtConfirm'||a==='mtDispute')return post('Case',{id:k,status:a==='mtConfirm'?'confirmed':'disputed',expected:val('expect'),basis:val('basis')});
    if(a==='mtRestore'){
      const t=m.cases.find(x=>x.rev===Number(k));
      return post('Case',{id:t.id,status:t.status,expected:t.expected,basis:'恢复修订 '+k+' · '+t.basis.slice(0,370)});
    }
    const args={kind,model:val('model'),gap:val('gap'),target:val('target')};
    if(a==='mtDesign')return post('Design',{...args,calls:1},'home');
    if(a==='mtSave')return post('Save',{...args,parent,title:val('name'),content:val('content')},'home');
    if(a==='mtTrial')return post('Trial',{id:k,limit:num('limit'+k),hours:num('hours'+k)});
    if(a==='mtStop')return post('Stop',{id:k});
    if(a==='mtTest'||a==='mtApply'){
      const calls=v.spec.kind==='role'?2:0;
      if(calls&&!confirm('同批片段发给基线与候选，共 2 次模型请求。'+(a==='mtTest'?'本次消耗一组未见合成题。':'本次使用已确认判例与分歧样本。')))return;
      filter=k;
      return post(a==='mtTest'?'Test':'Apply',{id:k,calls,use:val('use'+k)||'describe'},'history');
    }
  }
  function fromChat(){
    reset();
    focus=(document.getElementById('input')?.value||'').trim().slice(0,400);
    if(focus){
      kind=/按|分布|分组|汇总|SQL/i.test(focus)?'sql':/程序|Python|复算/i.test(focus)?'python':'role';
      panel='edit';
      clear();
    }
  }
  return {reset,body,action,fromChat};
};
