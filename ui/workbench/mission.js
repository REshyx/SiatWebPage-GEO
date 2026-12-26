// One live card per assignment, rendered from the same snapshot as the research pages.
window.ResearchCard=function({esc,short,path,send,tasks={},stage,error,leave,openEdition}) {
  const $=k=>document.getElementById(k);
  const labels={plan:'待确认',running:'执行中',paused:'已暂停',blocked:'需处理',unknown:'待对账',sample:'待看题单',risk:'待核对',draft:'待审阅',released:'已交还人工',frozen:'已冻结'};
  const btn=(a,t,primary=false)=>'<button type="button" data-mission="'+a+'" class="'+(primary?'solid':'')+'">'+esc(t)+'</button>';
  const go=(k,t)=>'<button type="button" data-study-open="'+k+'">'+esc(t)+'</button>';
  const check=(id,title,on)=>'<label><input type="checkbox" id="mc-'+id+'" '+(on?'checked':'')+'> '+esc(title)+'</label>';
  const actions=h=>'<div class="mc-row mc-actions">'+h+'</div>';
  const number=(id,title,n,min,max)=>'<label>'+title+' <input id="mc-'+id+'" type="number" min="'+min+'" max="'+max+'" required value="'+n+'"></label>';
  const count=s=>Object.values(s.answers).filter(a=>a.kind==='collect').length;
  const link=(url,text)=>'<a target="_blank" rel="noopener" href="'+esc(url)+'">'+text+' ↗</a>';
  const download=r=>r?link(path('reports/'+r.id+(r.pdf?'/pdf':'/html')),r.pdf?'打开报告 PDF':'打开报告'):'';
  function config(s,m){
    const fresh=m.route==='new';
    return actions(go('standard','完整标准研究 · 洞察与策略双册'))+'<p>'+esc(s.goal)+'</p>'+(s.exclude?'<small>排除范围　'+esc(s.exclude)+'</small>':'')+
      '<label class="mc-focus">本轮重点<input id="mc-focus" maxlength="240" value="'+esc(m.focus)+'" placeholder="沿用项目目标"></label>'+
      (fresh?'<div class="mc-row">'+number('base','基准题',m.base,1,12)+number('diagnostic','诊断题',m.diagnostic,0,6)+
      '<span>每题同问三家</span></div>'+check('web','向百度、360、必应查询品牌联想',m.web)+
      '<div class="mc-row">'+check('assistant','豆包助手联网（约 ¥0.20/次，取消勾选用原搜索）',m.arkSearch!=='web_search')+'</div>'+
      '<div class="mc-row">'+check('research','问题仿真 · 研究权重、查漏补题和复核（共 7 次）',true)+'</div>'+
      check('hold','采集前停下，核对权重和题单',true):'<p>仅使用本项目已有证据，保留原版。不另行采集。</p>')+
      '<div class="mc-cost" id="mc-cost"></div>'+
      '<small>'+(fresh?'DeepSeek 梳理项目'+(s.attachments.length?'及已选 '+s.attachments.length+' 份资料的摘要':'范围')+'，三家根据业务简述各出 24 题。采集仅发原问，允许平台原生搜索。':'')+
      'DeepSeek 主笔，千问审读。有效期 24 小时，对话与临时协作另计。</small>'+
      '<details><summary>研究范围与模型明细</summary><p>'+esc(m.models.join(' · '))+'</p>'+
      (fresh?'<p>资料　'+esc(s.attachments.map(a=>a.name).join('、')||'未使用项目文件')+'</p>':'')+
      '<div class="mc-row"><span>提问需求</span>'+check('find','未点名发现',m.topics.includes('find'))+check('identity','主体角色',m.topics.includes('identity'))+'</div>'+
      '<small>相同问题只采一次。公开联想单列存放，不自动当作真实用户提问。待核内容保留原标签。</small></details>'+
      actions(btn('approve','授权并开始',true)+btn('release','暂不执行')+(fresh?'':btn('fork','新一轮研究')));
  }
  function read(m){
    const value=id=>Number($('mc-'+id)?.value||0);
    const on=id=>!!$('mc-'+id)?.checked;
    const base=m.route==='new'?value('base'):m.base,diagnostic=m.route==='new'?value('diagnostic'):m.diagnostic;
    const cap=m.route==='existing'?2:7+3*Number(on('web'))+3*Number(on('research'))+(base+diagnostic)*4;
    return {base,diagnostic,sim53:on('research'),questionMode:on('research')?'research-v1':'natural-v1',arkSearch:on('assistant')?'ai_search':'web_search',web:on('web'),hold:on('hold'),focus:$('mc-focus').value,models:m.models,
       topics:['query',...['find','identity'].filter(on)],cap,confirmed:true};
  }
  function estimate(m){
    const r=read(m),n=r.base+r.diagnostic;
    $('mc-cost').textContent=m.route==='new'?'准备 '+((r.web?8:5)+(r.questionMode==='research-v1'?3:0))+' 次　首答 ≤ '+n*3+' 次　评审 ≤ '+n+' 次　出稿 2 次':'已有证据 · 写作与审读共 2 次';
    const b=$('mission-card').querySelector('[data-mission=approve]');
    b.textContent='授权并开始 · 最多 '+r.cap+' 次';
    b.disabled=!!$('mission-card').querySelector(':invalid');
  }
  function body(s,m){
    const e=s.editions.find(e=>e.id===m.edition);
    if(m.state==='plan'){
      if(m.route==='reuse')return '<p>已找到与当前证据匹配的首报。'+(m.report?esc(new Date(m.report.at).toLocaleDateString('zh-CN'))+(m.report.version?' · V'+esc(m.report.version):'')+' · ':'')+count(s)+' 份首答，新增正式研究请求为零。</p>'+
         actions(download(m.report)+go('editions','版本与证据')+btn('fork','按今天的情况重做'));
      if(m.route==='fork')return '<p>本项目已有研究记录。新建独立项目将沿用品牌、目标和排除范围，原始文件与历史数据留在原项目。</p>'+actions(btn('fork','另建项目并预览',true)+btn('release','取消'));
      return config(s,m);
    }
    const intro='<p>'+esc(m.focus||s.goal)+'</p>';
    const stats='<div class="mc-row mc-stats"><b>已发 '+m.used+' / '+m.cap+' 次</b><span>'+m.inFlight+' 在途 · '+m.reserved+' 排队</span><span>'+s.raw.length+' 条原问 · '+count(s)+' 份首答</span></div>';
    const sequence='<div class="mc-flow">'+m.steps.map((v,i)=>'<span class="'+(v.action===m.step?'here':i<m.steps.findIndex(x=>x.action===m.step)?'past':'')+'">'+esc(v.label)+'</span>').join('')+'</div>';
    let output='';
    const release=btn('release','停止并转人工');
    if(m.state==='sample'){
      const plan=s.manifests.at(-1);
      output=(plan.coverage?'<p>'+esc('题单覆盖 '+plan.coverage.filter(c=>c.selected.length).length+' / '+plan.coverage.length+' 项研究目标')+' '+go('pool',m.sim53?'调整权重和锁题':'查看提问研究')+go('sample','查看覆盖明细')+'</p>':'')+'<div class="mc-sample">'+plan.rows.map(r=>'<label><input type="checkbox" name="mc-remove" value="'+esc(r.id)+'"> <b>'+[r.base?'基准':'',r.diagnostic?'诊断':''].filter(Boolean).join('/')+'</b> '+esc(r.text)+'</label>').join('')+'</div>'+
        actions(btn('proceed','确认采集 · '+plan.calls+' 次',true)+btn('resample','排除勾选题并重新抽样')+release);
    }else if(m.state==='risk'){
      output='<div class="mc-row">'+Object.values(s.answers).filter(a=>a.label==='待复核'||a.label==='主体待核').map(a=>go('ref:'+s.id+':answer:'+a.id,a.code+' · '+short(a.model))).join('')+'</div>'+actions(go('answer','查看首答')+btn('proceed','保留待核，继续出稿',true)+release);
    }else if(m.state==='running'){
      output=actions(btn('pause','暂停派发')+go(s.pool.length?'sample':'scope','查看研究详情'));
    }else if(m.state==='paused'){
      output=m.inFlight?'<p>等待在途请求返回，已停止派发。</p>':actions(btn('resume','继续执行',true)+release);
    }else if(m.state==='blocked'){
      const retry=m.retry;
      output='<p>'+esc([...new Set(s.cells.filter(j=>j.mission===m.id&&j.error&&!j.replaced).map(j=>short(j.model)+' '+j.error))].join(' · '))+'</p>'+
        actions((retry?btn('retry','补齐缺项 · 总上限 '+retry.cap+' 次',true)+(retry.canTrim?btn('trim','少 1 道基准题再补齐 · 上限 '+(retry.cap-4)+' 次'):''):'')+release);
    }else if(m.state==='unknown'){
      output='<p>请求结果未知，请在用量记录核对账单。系统不会自动重发。</p>';
    }else if(e){
      const issues=e.review?.issues?.length;
      const finding=e.chapters.find(c=>c.key==='find')||e.chapters[0];
      output='<h4>'+esc(finding?.title)+'</h4>'+GeoText.md(finding?.finding)+
        (finding?.key==='find'?'<div class="mc-metrics">'+e.charts.find.rows.map(([label,n,d])=>'<div><small>'+esc(label)+'</small><b>'+n+' / '+d+'</b></div>').join('')+'</div><small>各组单列，重合题不相加。'+esc(finding.gap)+'</small><br>':'')+
        '<small>'+e.chapters.length+' 章 · '+(issues===undefined?'独立审读待完成':e.review.hash!==e.stats.hash?'上版审读意见 '+issues+' 条':issues+' 条审读意见')+(e.changed.length?' · 证据有变化，请复核':'')+'</small>'+
        actions(download(e.report)+btn('edition',e.report?'查看交付版':'审阅草稿与冻结',true)+(e.report?link(path('reports/'+e.report.id+'/zip'),'交付包'):link(path('editions/'+e.id+'/preview'),'预览全文'))+btn('fork','另做一轮'));
    }
    return intro+stats+sequence+(m.limit?'<p class="mc-note">'+esc(m.limit)+'</p>':'')+(m.reason?'<p class="mc-note">'+esc(m.reason)+'</p>':'')+output+
       '<details><summary>用量与执行明细</summary><p>'+esc(m.models.join(' · '))+'</p>'+
       '<p>'+esc(m.route==='existing'?'只使用已有证据':m.base+' 道基准题 · '+m.diagnostic+' 道诊断题 · '+(m.arkSearch==='ai_search'?'豆包助手联网':'豆包原搜索')+' · '+(m.web?'开启':'关闭')+'公开联想')+'</p>'+
       (m.amendments||[]).map(x=>'<p>补齐任务 · 上限由 '+x.was+' 调整为 '+x.cap+' 次'+(x.trim?'，基准题减少一道':'')+'</p>').join('')+
       s.signals.map(x=>esc(x.channel)+' '+(x.error?'未取得有效结果':x.items.length+' 条联想')+'　').join('')+
       actions(go('pool','题库')+go('answer','原始证据')+go('log','查看记录'))+'</details>';
  }

  let currentChat='';
  function activePlan(s){
    return (s?.plans||[]).filter(p=>p.chat===currentChat).at(-1);
  }
  function planCard(s,thread){
    let box=$('mission-card'),p=activePlan(s);
    if(!p){box?.remove();return;}
    if(!box){box=document.createElement('section');box.id='mission-card';thread.append(box);}
    box.dataset.id=p.id;
    const row=p.steps[p.index],q=p.preview;
    const proposal=s.manifests.find(x=>x.id===q?.manifest),estimate=s.estimates?.[q?.manifest];
    const chain=p.chain||[];
    const volume=q?.publication,cfg=p.commission,d=p.design;
    const advancing=window.ResearchCard.advancing(p);
    const state=advancing?'正在进入下一步':p.state==='执行中'&&s.status==='paused'?'已暂停':p.state;
    const pending=p.state==='待确认'&&q&&cfg?.attachment;
    const job=s.cells?.find(x=>x.state==='running'&&x.planId===p.id&&tasks[x.kind]);
    const workTitle=job?(({insight:'提问洞察 · ',strategy:'总体策略 · '}[job.book]||'')+tasks[job.kind]):row?.title;
    const detail=p.progress?.total&&row?' · '+workTitle+' '+p.progress.done+' / '+p.progress.total:'';
    const remaining=cfg?' · 余量 '+Math.max(0,cfg.cap-(p.used||0))+' 次':q?' · '+(q.models||[]).map(short).join('、'):'';
    const reportLinks=(p.steps||[]).filter(x=>x.action==='publishBooks').flatMap(x=>x.outputs||[]).map(id=>(s.readings||[]).find(v=>v.id===id)).filter(Boolean);
    const work=row?.state==='执行中',open=row?go(row.page,'到专业页调整'):'';
    let buttons=p.state==='已完成'?go('books','查看成果')+go('plan','任务记录'):open;
    if(p.state==='待确认'&&q)buttons=btn('runStep',(cfg?.unselected?'不带资料，':'')+(cfg?'确认全程':'确认'+row.title)+' · '+(cfg||q.reserve?'上限 ':'')+q.calls+' 次',true)+buttons;
    if(p.state==='需处理'&&q?.action==='recover'&&q.alternateHash)buttons=btn('retryNative','仅缺失的 '+q.missing+' 份改用豆包原搜索并续跑 · 余量 '+q.calls+' 次')+buttons;
    if(p.state==='需处理'&&q?.action==='recover')buttons=btn('runStep','补齐 '+q.missing+' 个失败位置并续跑 · 剩余上限 '+q.calls+' 次',true)+buttons;
    if(chain.length>1)buttons+=btn('runGroup','授权列出的 '+chain.length+' 步');
    if(p.state==='执行中')buttons+=(s.status==='paused'?btn('resume','继续执行'):btn('pause','暂停派发'))+btn('takeOver','人工接管');
    else if(row&&!cfg)buttons+=((p.choices||[]).length?btn('continuePlan','关联专业页成果'):'')+btn('skipStep','跳过并记录限制');
    box.innerHTML='<div class="mc-row mc-title"><strong>'+esc(p.goal)+'</strong><span>'+esc(state)+'</span></div>'+
      '<p>'+esc(s.brand)+' · 档案第 '+s.profileRev+' 版 · '+(pending?'1 份资料待确认':s.attachments.length+' 份资料')+' · '+(s.evidenceScope?.counts.primary.first||0)+' 份主样本首答</p>'+
      (cfg&&p.index===0&&p.state==='待确认'&&!q?'<p role="alert">档案或平台已更新，请重新提交报告要求。</p>':'')+
      (pending?'<p><strong>确认后加入品牌档案并将提取文字发给研究模型</strong> · '+esc(pending.name)+'（'+pending.chars+' 字）</p>':'')+
      (cfg?.unselected&&q&&p.state==='待确认'?'<p role="alert">上传的资料尚未选入本轮研究。请先在品牌档案中选择可读资料，保存后重新提交报告要求。</p>':'')+
      '<ol>'+p.steps.map((x,i)=>'<li>'+(i===p.index?'<b>':'')+esc(x.title+' · '+(i===p.index&&(advancing||state==='已暂停')?state:x.state))+(i===p.index?'</b>':'')+(x.handoff?' · '+esc(x.handoff):'')+'</li>').join('')+'</ol>'+
      (cfg?'<p>'+esc(cfg.models.map(short).join('、'))+' · '+(cfg.books?.length===2?'双册共享研究':'单份报告')+' · 每册目标约 '+cfg.pages+' 页 · 全程上限 '+cfg.cap+' 次，含最多 '+cfg.retries+' 次自动重试。按实际派发计费，授权有效期 24 小时。</p><small>按行业决策与证据缺口选题。预算含视觉复核，使用当前视觉模型检查三张封面及内页抽样。每个平台首答与复测合计最多 '+cfg.slots+' 次，公开原页最多 '+cfg.maxPages+' 个。'+(cfg.allowArkOmission?'若豆包出题返回 403 且另两家完整，自动以 DeepSeek、千问继续并标注缺席。':'')+(cfg.nativeFallback?'豆包助手连续服务端报错时，仅非配对的缺项可改用同平台原搜索，计入总上限并标注。':'')+'档案或平台变化时停止后续步骤。</small>':'')+
      (d?'<p>从 '+d.pool+' 道候选及补缺题中选取 '+d.questions+' 题 · 含 '+d.pairs+' 组问法对照 · 复测 '+d.repeat+' 题'+(d.sourceRequests!=null?' · 查验 '+d.sourceRequests+' 个原页':'')+'</p>':'')+
      (d?.goals?'<small>入选题目涉及 '+d.covered+' / '+d.goals+' 项仿真目标。题量估计 '+d.estimate+'，向上取整后再按可用题池与复测预算调整。</small>':'')+
      (d?.verifiedTerms?.length?'<p>题面包含的关键条件 · '+esc(d.verifiedTerms.join('、'))+'</p>':'')+
      (d?.missingTerms?.length?'<p>题面未直接写出 · '+esc(d.missingTerms.join('、'))+'</p>':'')+
      (p.retries?.length?'<p>已自动重试 '+p.retries.length+' 次，计入总上限。</p>':'')+
      (volume?'<p>'+esc((volume.run?'复用现有研究':'先完成六方向联合研究')+' · 目标约 '+volume.pages+' 页 · '+(volume.retrieval==='rerank'?'混合召回与重排':'本地检索'))+'</p><small>按原问取证、逐章审校。视觉模型复核封面与内页样张，签发前逐页检查 PDF。不会触发新采集。</small>':'')+
      (reportLinks.length?actions(reportLinks.map(r=>link(path('reports/'+r.id+'/pdf'),esc(r.name))).join('')):'')+
      (row?.action==='start'&&estimate?'<details open><summary>'+esc(estimate.scope)+' · '+estimate.calls+' 次</summary>'+proposal.rows.map(x=>'<p>'+esc(x.text)+' · '+esc((proposal.matrix?.[x.id]||proposal.models).map(short).join(' / '))+'</p>').join('')+'</details>':'')+
      (row?.action==='manual'?'<p>'+esc(p.texts.join(' / '))+'</p>':'')+
      '<small>已派发 '+(p.used||0)+' 次'+esc(remaining+detail)+'</small>'+
      (chain.length>1?'<p>连续授权范围　'+chain.map(x=>esc(x.title)+' '+x.calls+' 次').join(' → ')+'。输入变化或失败即停。</p>':'')+
      (p.warning?'<p>'+esc(p.warning)+'</p>':'')+
      ((p.choices||[]).length?'<details><summary>关联已在专业页实际完成的成果</summary><select id="plan-result">'+p.choices.slice().reverse().map(x=>'<option value="'+esc(x)+'">'+esc(s.manifests.find(m=>m.id===x)?.name||s.answers[x]?.code||row?.title)+' · '+esc(x.slice(-9))+'</option>').join('')+'</select></details>':'')+
      (q?.reserve?'<small>上限含 '+q.reserve+' 次失败重试，按实际派发计费。</small>':q&&!cfg?'<small>单步确认只执行本步。连续授权仅限上列步骤，费用以实际账单为准。</small>':'')+actions(buttons)+
      '<div role="alert">'+esc(error())+'</div>';
  }
  function draw(force=false,chat){
    if(chat!==undefined)currentChat=chat;
    if(stage()?.v6)return planCard(stage(),$('thread'));
    const s=stage(),m=s?.mission,thread=$('thread');
    let box=$('mission-card');
    if(!m){box?.remove();return;}
    if(!box){box=document.createElement('section');box.id='mission-card';thread.append(box);}
    if(thread.querySelector('.g-start .mc-shortcuts')&&thread.firstElementChild!==box)thread.prepend(box);
    const key=[s.id,s.rev,m.id,m.state,m.used,m.reserved,error()].join('|');
    if(!force&&box.dataset.key===key)return;
    const opened=box.querySelector('details')?.open&&box.dataset.id===m.id;
    box.dataset.key=key;box.dataset.id=m.id;
    box.innerHTML='<div class="mc-row mc-title"><strong>'+esc(s.brand)+' · 用户提问洞察</strong><span>'+esc(m.route==='reuse'&&m.state==='plan'?'已有成果':labels[m.state])+'</span></div>'+
      body(s,m)+'<div role="alert">'+esc(error())+'</div>';
    if(opened&&box.querySelector('details'))box.querySelector('details').open=true;
    if($('mc-cost')){estimate(m);box.oninput=()=>estimate(m);}else box.oninput=null;
  }
  function locate(){
    leave();draw();
    $('mission-card')?.scrollIntoView({block:'start'});
  }
  document.addEventListener('click',async e=>{
    const b=e.target.closest('[data-mission]');
    if(!b)return;
    const a=b.dataset.mission,s=stage(),m=s?.mission;
    if(s?.v6){
      if(a==='locate')return locate();
      const p=activePlan(s);
      if(!p||b.closest('#mission-card')?.dataset.id!==p.id)return;
      if(['pause','resume'].includes(a))return send(a);
      const args={plan:p.id,position:p.index,hash:p.preview?.hash,confirmed:a==='runStep'};
      if(a==='retryNative'&&p.preview?.alternateHash)return send('runStep',{...args,hash:p.preview.alternateHash,confirmed:true,arkFallback:true});
      if(a==='runGroup'){
        const list=p.chain.map(x=>x.title+' '+x.calls+' 次').join(' → ');
        if(!confirm('授权以下步骤，输入变化或失败时停下，最长有效 24 小时。\\n'+list))return;
        return send('runStep',{...args,confirmed:true,chain:p.chain});
      }
      if(a==='continuePlan'||a==='skipStep'){
        args.skip=a==='skipStep';args.output=$('plan-result')?.value;
        const dialog=document.createElement('dialog');
        dialog.style.cssText='width:min(420px,90vw);border:1px solid #aaa;border-radius:12px;padding:20px';
        dialog.innerHTML='<form method="dialog"><label><strong></strong><textarea required maxlength="300" rows="4" style="display:block;width:100%;margin:16px 0" autofocus></textarea></label><button value="cancel" formnovalidate>取消</button> <button value="ok">确认并记录</button></form>';
        dialog.querySelector('strong').textContent=args.skip?'记录跳过原因，保留未完成标记':'核对成果 '+args.output+' 并说明处理结果';
        document.body.append(dialog);
        args.reason=await new Promise(resolve=>{
          dialog.onclose=()=>{resolve(dialog.returnValue==='ok'?dialog.querySelector('textarea').value.trim():'');dialog.remove();};
          dialog.showModal();
        });
        if(args.reason)return send('continuePlan',args);
        if(!args.reason)return;
      }
      return send(a,args);
    }
    if(!m)return;
    if(a==='locate')return locate();
    if(b.closest('#mission-card')?.dataset.id!==m.id)return;
    const run=(action,data={})=>send(action,{mission:m.id,...data});
    if(a==='approve')await run('missionApprove',read(m));
    if(a==='pause'||a==='resume')await run(a);
    if(a==='release'&&(!m.approved||confirm('停止后续自动派发并保留已完成的结果？')))await run('missionRelease');
    if(a==='fork')await run('missionFork');
    if(a==='resample')await run('missionResample',{removed:Array.from(document.querySelectorAll('[name=mc-remove]:checked'),x=>x.value)});
    if(a==='proceed')await run('missionContinue',{manifest:m.manifest,confirmed:true});
    if(a==='retry'||a==='trim'){
      const trim=a==='trim',cap=m.retry.cap-(trim?4:0);
      if(confirm('补齐失败或被阻塞的任务，保留已经完成的结果。更新后整单最多 '+cap+' 次，确定继续？'))await run('missionRetry',{trim,cap,confirmed:true});
    }
    if(a==='edition')return openEdition(m.edition);
    if(stage()?.id===s.id||a==='fork')locate();
  });
  return {draw,locate};
};
// A completed grant and its automatic successor are committed in separate transactions.
window.ResearchCard.advancing=p=>p.state==='待确认'&&(
  !!p.mandate&&p.index>0||!!p.approval?.rows?.some(r=>r.position===p.index));
