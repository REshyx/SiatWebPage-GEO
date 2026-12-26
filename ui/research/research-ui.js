window.GeoResearch=({stage,esc,card,tag,btn,note,opt,field,area,short,val,send,read,redraw,links})=>{
  const $=id=>document.getElementById('st-'+id);
  const menu=(id,label,items)=>'<label>'+esc(label)+'<select id="st-'+id+'">'+items+'</select></label>';
  const tick=(id,title,sub='')=>'<label class="iq-choice"><input id="st-'+id+'" type="checkbox" checked><span><b>'+esc(title)+'</b><small>'+esc(sub)+'</small></span></label>';
  const pick=(items,prefix)=>Object.keys(items).filter(k=>$(prefix+k)?.checked);
  const table=rows=>rows.length?'<div class="iq-scroll"><table>'+rows.map((row,i)=>'<tr>'+row.map(v=>i?'<td>'+esc(v)+'</td>':'<th>'+esc(v)+'</th>').join('')+'</tr>').join('')+'</table></div>':'';
  let selected='',owner='',origin='研究';
  const current=()=>stage().inquiry.runs.find(x=>x.id===selected)||stage().inquiry.runs[0];
  const sources=()=>Object.fromEntries(Object.values(stage().answers).map(a=>[a.code,a]));
  function cue(k){
    const info=stage().inquiry, mod=info?.modules[k];
    if(!info||!mod&&!['editions','books','content','report'].includes(k))return '';
    const run=info.runs.find(r=>!r.stale&&(!mod||r.keys.includes(k)));
    const f=run?.findings.find(x=>x.key===k);
    const label=f?f.summary:run?'可用研究 · '+run.keys.map(x=>info.modules[x][0]).join('、'):'选择研究方向，复算现有证据，或把新问题带回研究。';
    return '<div class="iq-cue"><span>'+esc(label)+'</span>'+btn('geoOpen',mod?'查看研究组合':'研究与补问',false,k)+'</div>';
  }
  function findings(r){
    const ev=sources();
    return r.findings.map((f,i)=>{
      const n=r.notes.find(x=>x.key===f.key), refs=[...new Set([...(n?.refs||[]),...f.refs])].filter(c=>ev[c]);
      const first=refs.filter(c=>ev[c].kind==='collect');
      return '<details class="iq-result"'+(i?'':' open')+'><summary>'+esc((stage().inquiry.modules[f.key]?.[0]||f.name)+'　'+f.title)+'</summary><p>'+esc(f.summary)+'</p>'+table(f.table)+note(f.limit)+
        (n?'<p><b>研究判断　</b>'+esc(n.finding)+'</p><p><b>反例与限制　</b>'+esc(n.counter)+'</p><p><b>验证建议　</b>'+esc(n.action)+'</p>'+note('引用　'+n.refs.join(' · '))+(/回答.{0,6}截断/.test(n.finding)&&n.refs.every(c=>ev[c]&&!ev[c].truncated)?note('待核 · 所引原答没有截断标记。请区分节选不完整与采集截断。'):''):'')+
        (!r.stale?btn('brReview','评议与转交',false,r.id+'|'+f.key):'')+
        (refs.length?'<details><summary>查原答 · '+refs.length+'</summary>'+refs.map(c=>btn('stdEvidence',c,false,ev[c].id)).join('')+'</details>':'')+
        (!r.stale&&first.length?'<details><summary>登记研究行动</summary>'+menu('iqEv'+i,'选择首答',first.map(c=>opt(c,c+' '+short(ev[c].model)+' '+ev[c].question)).join(''))+
          area('iqTask'+i,'验证内容',n?.action||f.summary,2)+field('iqDate'+i,'安排日期','','date')+
          btn('geoAction','登记行动',false,i)+'</details>':'')+'</details>';
    }).join('');
  }
  const extraReview=n=>Number(!!stage().v6&&n>1);
  const depthMenu=id=>stage().v6?note('DeepSeek Flash · Thinking Max。每个方向取证、研判共 2 次。并行取证后按依赖读上游成果，多方向再综合研判 1 次。'):menu(id,'研判范围',opt('joint','联合研判 · 共享索引和取证，合计 2 次')+opt('deep','分方向深研 · 每个方向独立取证和分析，各 2 次'));
  function collaboration(r){
    const s=stage(), t=r.team, info=s.inquiry;
    if(!t)return '';
    const name=k=>info.modules[k][0], busy=['queued','running','paused'].includes(s.status);
    const canRefresh=r.synthesis&&!r.stale&&!r.snapshot&&!r.reference&&!busy&&s.mode==='live';
    const list=keys=>keys.map(name).join('、');
    const rows=r.coverage||[], full=new Set(rows.flatMap(c=>c.full||[]));
    const all=new Set(rows.flatMap(c=>Object.keys(c.read||{})));
    return '<div class="iq-cue"><b>协作与材料覆盖</b><span>'+esc('去重后送入研判 '+all.size+' 份，其中全文 '+full.size+' 份。全文指已保存的回答，平台截断仍保留。')+'</span></div>'+
      (t.parent?note('基于 '+t.parent.slice(-8)+' 刷新'+list(t.changed)+'，其他方向复用原版本。'):'')+
      (t.review.length?note('以下笔记仍引用旧版，已交综合研判复核。'+list(t.review)):'')+
      (canRefresh?note('单项刷新使用本地检索，取证、研判和综合各 1 次。保留原报告和其他方向，生成候选版本，不自动替换采用版。'):'')+
      '<div class="iq-grid">'+rows.map(c=>{
        const k=c.keys[0], docs=c.documents||[], n=r.notes.find(x=>x.key===k);
        const peer=Object.entries(c.peers||{}).map(([u,v])=>name(u)+' · '+v.slice(-6)+(t.versions[u]!==v?'（旧版）':'')).join('、');
        const details=(c.warnings||[]).map(note).join('')+
          note('已读方向　'+(peer||'独立取证')+'　黑板留言 '+(c.messages||[]).length+' 条')+
          note('项目材料　'+(docs.map(d=>d.name+' '+d.sent+'/'+d.total+' 字').join('、')||'无')+'　原页核验 '+(c.checks||[]).length+' 条')+
          note('分工题组　'+(c.assigned||[]).join('、'))+note('结论引用　'+(n?.refs||[]).join('、'))+
          table([['原答','起始位置','送入 / 全文','阅读范围'],...Object.entries(c.read).map(([id,[pos,len]])=>[id,pos,len+' / '+c.lengths[id],c.full.includes(id)?'全文':'节选'])]);
        return '<div class="iq-choice"><span><b>'+esc(name(k)+' · '+t.versions[k].slice(-6))+'</b><small>'+esc(c.questions+' 道题 · '+c.full.length+' 份全文 / '+c.seen+' 份原答 · '+c.readingChars+' 字')+'</small>'+
          '<details><summary>材料与版本引用'+(c.warnings?.length?' · 归属待核':'')+'</summary>'+details+'</details>'+
          (canRefresh?btn('geoRefresh','刷新'+name(k)+' · 3 次',false,k):'')+'</span></div>';
      }).join('')+'</div>';
  }
  function coverage(c){
    if(!c)return '';
    const names=stage().inquiry.modules;
    const labels={topic:'主题',kind:'类型',platform:'平台',named:'点名',literal:'全名出现'};
    const misses=Object.entries(c.missing).filter(([_,v])=>v.length).map(([k,v])=>labels[k]+' '+v.join('、')).join(' · ');
    const title=(c.keys?.map(k=>names[k][0]).join(' / ')||'总编复查');
    return '<details><summary>'+esc(title+' · 索引 '+c.indexed+' 份，节选 '+c.seen+' 份，涉及 '+c.questions+' 道题')+'</summary>'+
      receipt(c.retrieval)+Object.values(c.hypotheses||{}).map(t=>note('待检验　'+t)).join('')+note(Object.entries(c.platforms).map(([k,n])=>k+' '+n+' 份').join(' · ')+'，实际节选 '+c.readingChars+' 字。索引不等于阅读全文。')+
      (c.shortened?note('预算内有 '+c.shortened+' 项查询只保留命中数。'):'')+note(misses?'节选没有覆盖的分组　'+misses:'节选覆盖了现有的主题、平台、首答或复测类型及点名条件。')+
      table([['本地取证','条件','命中','返回编号'],...c.queries.map(x=>[x.query.op,JSON.stringify(Object.fromEntries(Object.entries(x.query).filter(([k])=>k!=='op'))),x.error||x.total,[...(x.ids||[]),...(x.separate||[])].join('、')])])+'</details>';
  }
  const axes={platform:'平台',topic:'主题',task:'任务',phase:'决策阶段',day:'日期',month:'月份',batch:'采集批号',label:'角色',annotation:'标注来源',checkedFact:'事实核对',named:'点名',origin:'问句来源',search:'检索状态',channel:'接口',qid:'题号',other:'已识别竞品'};
  const labelFor=m=>({dense:'语义向量',hybrid:'关键词与向量融合',rerank:'融合后重排'})[m]||m;
  const extra=m=>m==='rerank'?2:m==='dense'||m==='hybrid'?1:0;
  const defaultSearch=()=>stage().inquiry.index?.default||'off';
  const retrievalChoice=id=>defaultSearch()==='off'?'off':val(id)||defaultSearch();
  const indexing=method=>method==='off'?0:stage().inquiry.index?.batches||0;
  function retrievalMenu(id){
    const v=stage().inquiry.index;
    if(!v?.enabled||v.warning)return note(v?.warning||'百炼不可用，当前仅使用本地检索。');
    const local=id==='iqStdRetrieval'&&!!stage().publicationFlow?.creative;
    return menu(id,'语义增强（每份取证计划）',opt('rerank','混合召回 + Rerank · 加 2 次',!local)+opt('dense','向量召回 · 加 1 次')+opt('hybrid','混合召回 · 加 1 次')+opt('off','只用本地检索',local));
  }
  function receipt(x){
    if(!x?.final)return '';
    return note((x.image?(x.method==='rerank'?'图片向量后重排':'图片向量'):labelFor(x.method))+' · '+x.query+' · 范围 '+x.size+' 条，候选 '+x.pool.length+' 条 · 接口 '+Math.round(x.latency.reduce((a,b)=>a+b,0))+' ms · 按标价约 ¥'+x.fees.reduce((a,b)=>a+b,0).toFixed(6));
  }
  function explorer(){
    const s=stage(),index=s.inquiry.index,ev=sources();
    const choices=Object.entries(axes).map(([k,t])=>opt(k,t)).join('');
    const options=values=>opt('','全部')+values.map(x=>opt(x,x)).join('');
    const retrieval=s.geoSearch?.retrieval;
    const results=retrieval?.final?receipt(retrieval)+retrieval.final.filter(k=>ev[k]).map((k,i)=>'<p>'+btn('stdEvidence',(i+1)+' · '+k,false,ev[k].id)+' '+esc(short(ev[k].model)+'　'+ev[k].question)+'</p>').join(''):'';
    const vl=!index?'':note('Qwen3-VL · 回答索引 '+index.indexed+' / '+index.total+' · 仅首答及复测，使用原文摘要校验。')+
      (index.warning?note(index.warning):!index.enabled?note('当前不可调用百炼'):index.batches?btn('geoIndex','补齐回答向量 · '+index.batches+' 次'):
       field('iqQuery','语义问题')+(s.inquiry.images?.length?menu('iqImage','或选一张资料图片作为查询（优先使用图片）',opt('','使用文字')+s.inquiry.images.map(n=>opt(n,n)).join('')):'')+
       note('只检索首答或复测。沿用上方结构化筛选，独立于关键词框。图片可用纯向量或重排。候选不作统计分母。')+
       btn('geoSearch','纯向量 · 1 次',false,'dense')+btn('geoSearch','混合召回 · 1 次',false,'hybrid')+btn('geoSearch','召回并重排 · 2 次',true,'rerank'));
    return '<details class="st-card" id="iq-explorer" '+(s.geoSearch&&s.cells.some(x=>x.grant===s.taskId&&x.search===s.geoSearch.id)?'open':'')+'><summary>'+'查询全部回答 · 条件、原文与语义'+'</summary>'+
      '<div class="iq-grid">'+menu('iqPlatform','平台',options(s.models.map(short)))+
      menu('iqKind','类型',opt('collect','首答')+opt('repeat','复测')+opt('follow','追问')+opt('probe','独立补问')+opt('lab','专项实验'))+
      menu('iqNamed','提问条件',opt('','全部')+opt(0,'未点名')+opt(1,'点名'))+
      menu('iqLabel','角色',options(['不可判定','未提及','提及','候选','明确推荐','劝退']))+
      menu('iqAnnotation','标注来源',options(['未标注','人工','模型','已复核']))+
      menu('iqPhase','阶段',options([...new Set(s.pool.map(x=>x.phase).filter(Boolean))]))+
      field('iqSince','开始日期（北京时间）','','date')+field('iqUntil','结束日期（含当天）','','date')+
      field('iqDomain','随答域名（精确）')+field('iqIds','限定原答编号，如 E01 E02')+'</div>'+
      '<details open><summary>本地原文与统计 · 不调用模型</summary>'+
      '<div class="iq-grid">'+field('iqTerm','关键词（| 分隔，至多六个）')+menu('iqMatch','匹配',opt('any','任一词')+opt('all','全部词'))+
      field('iqExclude','整条排除词（| 分隔）')+field('iqNear','所有词首的最大间距（字符）','','number')+field('iqRegex','附加正则表达式')+
      menu('iqField','检索字段',opt('body','回答')+opt('question','提问'))+
      menu('iqAxis','分组一',choices)+menu('iqAxisB','分组二',opt('topic','主题')+opt('','不分组')+choices.replace(opt('topic','主题'),''))+'</div>'+
      btn('geoFind','查原文',true)+btn('geoCount','交叉统计')+btn('geoCross','对照本项目最近 12 个项目')+
      '<div id="iq-results" aria-live="polite"></div></details>'+'<h4>语义检索 · 百炼</h4>'+vl+results+'</details>';
  }
  function scope(){
    const where={kind:val('iqKind')};
    for(const [key,id] of Object.entries({platform:'Platform',phase:'Phase',label:'Label',annotation:'Annotation'}))if(val('iq'+id))where[key]=val('iq'+id);
    if(val('iqNamed'))where.named=Number(val('iqNamed'));
    if(val('iqIds'))where.code=val('iqIds').split(/[\s,，、]+/).map(x=>x.toUpperCase());
    return {where,since:val('iqSince'),until:val('iqUntil'),domain:val('iqDomain')};
  }
  async function inspect(a,k){
    const el=document.getElementById('iq-results'),ev=sources(),offset=Number(k)||0;
    const group=[...new Set([val('iqAxis'),val('iqAxisB')].filter(Boolean))];
    const split=id=>val(id).split('|').map(x=>x.trim()).filter(Boolean);
    const spec=['geoAgainst','geoPair'].includes(a)?{op:a==='geoPair'?'compare':'counterexamples',code:k,limit:12}:
      {...scope(),op:a==='geoFind'?'filter':'aggregate',terms:split('iqTerm'),field:val('iqField'),group,limit:10,offset,
       exclude:split('iqExclude'),pattern:val('iqRegex'),match:val('iqMatch'),near:val('iqNear')?Number(val('iqNear')):null};
    if(a==='geoCross'&&spec.where.code)throw Error('原答编号仅在当前项目有效，跨项目时请清空编号');
    const {result:r}=await read('evidence-query',spec,a==='geoCross');
    if(!el.isConnected)return;
    function groups(item){
      return table([[...group.map(k=>axes[k]),'原问','总数','写出全名','可判定','明确推荐'],...item.groups.map(x=>[...group.map(k=>x[k]||x[k]===0?x[k]:'—'),x.questions,x.n,x.fullName,x.judged,x.recommended??'—'])]);
    }
    if(r.comparisons){
      el.innerHTML=note('各项目独立计算。每组最多展示前 40 行，先核对题单与检索条件再作比较。')+r.comparisons.map(x=>'<h4>'+esc(x.name)+' · '+esc(x.at?.slice(0,10))+' · '+x.total+' 条</h4>'+groups(x)).join('');
      return;
    }
    const rows=r.groups||r.rows,step=r.groups?40:10;
    const freq=Object.entries(r.stats||{}).map(([t,x])=>t+' '+x.count+' 次 / '+x.documents+' 条');
    if(r.regexCount!=null)freq.push('正则 '+r.regexCount+' 次');
    el.innerHTML=note('命中 '+r.total+' 条。'+(r.groups?'明确推荐只统计可判定记录。':'原文节选，点击编号查看完整记录。')+freq.join(' · '))+
      (r.groups?groups(r):rows.map(x=>'<p>'+(ev[x.code]?btn('stdEvidence',x.code,false,x.id):x.kind==='lab'?btn('geoLab',x.code,false,x.code):btn('geoExtra',x.code,false,x.id))+
        ' '+esc(x.day+' · '+x.platform+' · '+x.question)+' '+(['collect','repeat'].includes(x.kind)?btn('geoPair','同题',false,x.code)+btn('geoAgainst','找反例',false,x.code):'')+'</p>'+note((x.position>=0?'命中位置 '+(x.position+1)+'　':'')+x.quote)).join(''))+
      (spec.where&&offset?btn(a,'上一页',false,Math.max(0,offset-step)):'')+
      (spec.where&&(r.groups?rows.length===40:r.total>offset+step)?btn(a,'下一页',false,offset+step):'');
  }
  function page(){
    const s=stage(),info=s.inquiry;
    if(!info)return note('请刷新页面以加载研究组件。');
    if(owner!==s.id){owner=s.id;if(!info.runs.some(r=>r.id===selected))selected='';}
    const ev=sources(),r=current(),online=s.mode==='live',failed=s.cells.filter(x=>x.grant===s.taskId&&!x.book&&x.kind.startsWith('geo')&&x.state==='failed');
    const first=Object.values(s.answers).filter(x=>x.kind==='collect').length;
    if(!first)return card('先取得一组可追溯的首答',note('已有问句可直接采集。真实用户记录和企业资料可以后续补充。')+btn('tab','进入事实采集',true,'sample'));
    let h=failed.length?card('未完成 · '+failed.length+' 项',note([...new Set(failed.map(j=>j.error))].join(' · '))+note('标注保留已完成部分。重新运行只补缺项。')):'';
    h+=explorer();
    if(s.frames?.length)h+=card('参考监测快照',menu('iqFrame','取证时可选，仅限当前项目',opt('','独立研究，不带入快照')+s.frames.map(x=>opt(x.id,x.title+' · '+new Date(x.at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})+' / '+x.id.slice(-4))).join(''))+
      note('选中后保留快照摘要与判读样例。研究仍独立回查原答，快照不会修改角色统计或发起任务。')+
      '<div id="iq-snapshot-preview" aria-live="polite"></div>'+btn('tab','回看快照',false,'monitor')+btn('tab','进入专项研究',false,'special'));
    if(!['queued','running'].includes(s.status))for(const x of info.resume||[])h+=card('继续未完成的研究',note(x.at+' · '+(x.focus||x.keys.map(k=>info.modules[k][0]).join('、')))+btn('geoResume','仅继续未完成部分 · '+x.cost+' 次',false,x.run));
    if(info.references?.length)h+=card('研究依据',menu('iqReference','引用已采用策略、单项研究版本或人工意见',opt('','独立取证')+info.references.map(x=>opt(x.id,x.title+' · '+x.id.slice(-5))).join(''))+'<div id="iq-group"></div>'+note('保留原始全量统计。选中后会把相应版本作为研究、总编的参考材料，单列题仅影响探索对照。'));
    h+=card('组合研究模块',note('单选独立研究，多选并行深研后综合研判。复测、盲审和原页核验在专项研究中执行。')+btn('tab','打开专项研究',false,'special')+note(first+' 份首答 · '+info.pending+' 份首答或复测可补标。按本次决策选方向，程序会先核算事实与样本范围。')+
      '<div class="iq-grid">'+Object.entries(info.modules).map(([k,[name,type,desc]])=>tick('iqK'+k,name+' · '+type,desc)).join('')+'</div>'+
      field('iqFocus','希望解决的问题（选填）')+
      menu('iqMode','执行方式',opt('local','程序复算 · 不调用模型')+(online?opt('analyse','复算并研判 · 沿用已有标注',defaultSearch()!=='off')+opt('review','先补标，再复算并研判') :''))+
      (online&&info.pending?'<p id="iq-label-hint"></p>':'')+
      (online?depthMenu('iqDepth')+retrievalMenu('iqRetrieval'):'')+
      '<p id="iq-cost"  aria-live="polite"></p>'+btn('geoRun','运行研究',true));
    if(r){
      h+=card('研究成果　'+r.id.slice(-8),'<div class="iq-history">'+info.runs.map(x=>btn('geoVersion',x.at.slice(0,16).replace('T',' ')+' · '+x.keys.length+' 项 · '+(x.stale?'依据已变':x.model?short(x.model):'程序')+' · '+x.id.slice(-4),x.id===r.id,x.id)).join('')+'</div>'+
        note([r.focus,r.first+' 份首答，'+r.valid+' 份有共享角色标注，另有 '+r.repeat+' 份复测。',r.stale?'此版本仅供回看，原始记录按钮打开当前记录。请复算后再使用。':''].filter(Boolean).join('　'))+
        (r.reference?note('已参考 · '+r.reference.title+' / '+r.reference.id.slice(-5)+(r.reference.focusGroup?' · '+r.reference.focusGroup.business:'')):'')+
        (r.reference?.decision?note(r.reference.decision.status+' · '+r.reference.decision.reason):'')+
        (r.reference?.scope?.exploratory?note('探索口径 · 未点名选购全名出现 '+r.reference.scope.exploratory.choice.full+' / '+r.reference.scope.exploratory.choice.total+'，不改写以下全量表格。'):'')+
        (r.snapshot?note('已参考快照 · '+r.snapshot.title+' / '+r.snapshot.id.slice(-4)+' · 未点名选购全名出现 '+r.snapshot.fullName+' / '+r.snapshot.openChoice+' · 有可定位引用 '+r.snapshot.cited+' / '+r.snapshot.valid):'')+
        (r.synthesis?'<details class="iq-result" open><summary>综合研判 · DeepSeek Flash Max</summary>'+
          '<p>'+esc(r.synthesis.finding)+'</p><p><b>反证与限制　</b>'+esc(r.synthesis.counter)+'</p><p><b>优先验证　</b>'+esc(r.synthesis.action)+'</p>'+
          Object.entries(r.synthesis.refs).map(([k,refs])=>'<div>'+esc(info.modules[k][0])+'　'+refs.map(c=>ev[c]?btn('stdEvidence',c,false,ev[c].id):esc(c)).join('')+'</div>').join('')+'</details>':'')+
        collaboration(r)+(r.coverage||[]).map(coverage).join('')+findings(r)+btn('geoCopy','沿用这组方向与问题'));
      if(!r.stale&&online)h+=btn('dcUseRun','带到交付中心',false,r.id);
      if(!r.stale){
        h+=card('证据缺口与定向补问',r.gaps.map(g=>'<p>'+tag(info.modules[g.key][0])+' '+esc(g.text)+' '+btn('tab','去核对',false,g.target)+'</p>').join('')+
          (online?'<details><summary>补问一次 · 独立于首答和复测</summary>'+note('只向所选平台发送下方问题。补问无法替代用户记录或企业事实。完成后重新运行研究，最近八条补问节选单列供研判。')+
          menu('iqOrigin','问题来自',['研究','内容生产','交付中心'].map(x=>opt(x,x,x===origin)).join(''))+
          menu('iqGap','关联缺口',opt(-1,'自定义问题')+r.gaps.map((g,i)=>opt(i,g.text)).join(''))+
          menu('iqModel','平台',s.models.map(m=>opt(m,short(m))).join(''))+area('iqText','实际发给平台的问句','',2)+btn('geoProbe','提交补问 · 1 次')+'</details>':''));
      }
    }
    if(s.geoExtras.length)h+=card('单列补问',s.geoExtras.map(x=>'<p>'+tag(x.origin+' · '+short(x.model))+' '+esc(x.question)+btn('geoExtra','查看原答',false,x.id)+'</p><pre class="iq-raw" id="iq-'+esc(x.id)+'"></pre>').join(''));
    return '<div id="iq-panel">'+h+'</div>';
  }
  function plan(){
    const info=stage().inquiry,keys=pick(info.modules,'iqK'),mode=val('iqMode');
    const batches=mode==='review'&&keys.some(x=>info.judgeKeys.includes(x))?Math.ceil(info.pending/info.batch):0;
    const depth=stage().v6?'deep':val('iqDepth')||'joint';
    const retrieval=mode==='local'?'off':retrievalChoice('iqRetrieval');
    return {keys,mode,depth,retrieval,reference:val('iqReference'),referenceGroup:val('iqGroup'),snapshot:val('iqFrame'),focus:val('iqFocus'),calls:mode==='local'?0:batches+extraReview(keys.length)+(depth==='deep'?keys.length:1)*(2+extra(retrieval))+indexing(retrieval)};
  }
  function preset(){
    const items=Object.entries(stage().inquiry.modules);
    return '<details id="iq-preset"><summary>调整研究方向和标注方式</summary>'+
      items.map(([k,[title]])=>tick('iqStd'+k,title)).join('')+
      menu('iqStdMode','角色标注',opt('review','按所选方向补标')+opt('analyse','只用已有标注，未标注时不判断推荐率'))+
      depthMenu('iqStdDepth')+retrievalMenu('iqStdRetrieval')+field('iqStdFocus','研究问题（选填）')+note('采集、复测共 144 次，研究次数按所选方向计算，双册编制共 '+(stage().publicationFlow?.vision?10+2*(stage().publicationFlow.iterationCalls||0):8)+' 次。补标最多 24 次。')+'</details>';
  }
  function launch(){
    const info=stage().inquiry,keys=pick(info.modules,'iqStd'),mode=val('iqStdMode');
    const needs=keys.some(k=>info.judgeKeys.includes(k))&&mode==='review';
    const depth=stage().v6?'deep':val('iqStdDepth')||'joint';
    const retrieval=retrievalChoice('iqStdRetrieval'),units=depth==='deep'?keys.length:1;
    const reserve=retrieval==='off'?0:info.index.reserve;
    return {keys,mode,depth,retrieval,focus:val('iqStdFocus'),calls:144+(stage().publicationFlow?.vision?10+2*(stage().publicationFlow.iterationCalls||0):8)+2*units+extraReview(keys.length)+(needs?Math.ceil(144/info.batch):0)+reserve+extra(retrieval)*(units+2)};
  }
  function update(){
    const settings=document.getElementById('iq-preset');
    if(settings){
      settings.onchange=update;
      const p=launch();
      settings.parentElement.querySelector('[data-act="standardLaunch"]').textContent=p.keys.length+' 个方向与双册 · 最多 '+p.calls+' 次';
    }
    const panel=document.getElementById('iq-panel');
    if(!panel)return;
    panel.onchange=update;
    const holder=document.getElementById('iq-group'),ref=val('iqReference');
    if(holder&&holder.dataset.ref!==ref){
      holder.dataset.ref=ref;
      const options=stage().inquiry.references?.find(x=>x.id===ref)?.options;
      holder.innerHTML=options?.length?menu('iqGroup','重点核对的业务情境',opt('','全题库')+options.map(([id,name])=>opt(id,id+' · '+name)).join(''))+note('模型判读优先读本组前两道有首答的跨平台原问，全量分母不变。'):'';
    }
    const preview=document.getElementById('iq-snapshot-preview'),fid=val('iqFrame');
    if(preview&&preview.dataset.frame!==fid){
      preview.dataset.frame=fid;
      preview.textContent=fid?'正在读取快照…':'';
      if(fid)read('snapshots/'+encodeURIComponent(fid)).then(({frame:f})=>{
        if(!preview.isConnected||preview.dataset.frame!==fid)return;
        const first=f.rows.filter(x=>x.kind==='collect'&&!x.truncated),choice=first.filter(x=>x.choice);
        const roles=choice.map(x=>f.marks[x.code]?.role?.label||x.role||'待核');
        const n=roles.filter(x=>x==='待核').length,complete=f.runs.every(x=>x.state==='done');
        preview.innerHTML=note('未点名选购 '+choice.length+' 份，写出全名 '+choice.filter(x=>x.full).length+' 份。明确推荐 '+roles.filter(x=>x==='明确推荐').length+' 份，角色待核 '+n+' 份。可定位引用覆盖 '+first.filter(x=>x.bound).length+' / '+first.length+' 份首答。'+(complete?'':'本版判读未完成，仅供回看。'))+
          '<details><summary>按编号检查快照判读</summary>'+table([['编号','题面','角色','业务说法','引用'],...f.rows.filter(r=>f.marks[r.code]).map(r=>{const a=f.marks[r.code];return [r.code,r.question,a.role?.label||'—',a.claim?.label||'—',a.source?.label||'—']})])+'</details>';
      }).catch(e=>{if(preview.dataset.frame===fid)preview.textContent=e.message});
    }
    const p=plan(),button=a=>panel.querySelector('[data-act="'+a+'"]');
    const n=p.depth==='deep'?2*p.keys.length:2,vl=extra(p.retrieval)*n/2,build=indexing(p.retrieval);
    if($('iqRetrieval'))$('iqRetrieval').disabled=p.mode==='local';
    const hint=document.getElementById('iq-label-hint'),info=stage().inquiry;
    if(hint)hint.textContent=p.mode!=='review'&&p.keys.some(k=>info.judgeKeys.includes(k))?
      '有 '+info.pending+' 份回答待标注。语义检索不会判定推荐角色。需要计算推荐率或对照竞品时，可选“先补标，再复算并研判”。':'';
    const remaining=stage().callLimit-stage().cells.filter(x=>!x.local&&(x.attempt||x.state==='queued')).length;
    document.getElementById('iq-cost').textContent=p.keys.length+' 个方向　'+(p.calls?'补标 '+(p.calls-n-vl-build-extraReview(p.keys.length))+' 次，取证和分析 '+n+' 次，综合研判 '+extraReview(p.keys.length)+' 次，补齐索引 '+build+' 次，语义增强 '+vl+' 次。':'只计算已有记录。')+' 不自动补采或访问网页。'+(stage().v6?'本阶段请求上限 '+stage().callLimit+' 次。':'当前项目剩余 '+Math.max(0,remaining)+' 次。');
    button('geoRun').textContent='运行研究 · '+p.calls+' 次';
  }
  async function act(a,k){
    if(a==='geoOpen'){
      origin=({content:'内容生产',editions:'交付中心',books:'交付中心',report:'交付中心'})[k]||'研究';
      selected=stage().inquiry.runs.find(r=>!r.stale&&(!stage().inquiry.modules[k]||r.keys.includes(k)))?.id||'';
      redraw(true);
      if($('iqOrigin'))$('iqOrigin').value=origin;
      return;
    }
    if(['geoFind','geoCount','geoCross','geoAgainst','geoPair'].includes(a))return inspect(a,k);
    if(a==='geoIndex')return send(a,{calls:stage().inquiry.index.batches});
    if(a==='geoSearch'){
      const image=val('iqImage'),query=val('iqQuery');
      if(!query&&!image)throw Error('请输入语义问题或选择图片');
      if(image&&k==='hybrid')throw Error('图片请选择纯向量或召回并重排');
      if(!['collect','repeat'].includes(val('iqKind')))throw Error('语义检索请选择首答或复测');
      return send(a,{image,query,scope:scope(),method:k,calls:extra(k)});
    }
    if(a==='geoLab'){
      const el=document.getElementById('iq-results');
      const {result:r}=await read('evidence-query',{op:'read',code:k});
      const row=r.rows[0];
      el.innerHTML='<p>'+esc(row.question)+'</p><pre class="iq-raw">'+esc(row.quote)+'</pre>'+note('当前显示 '+row.quote.length+' / '+row.length+' 字。')+btn('tab','进入专项实验',false,'special');
      return;
    }
    if(a==='geoRefresh'){
      const r=current();
      if(!r?.team||r.stale||!r.keys.includes(k))throw Error('请重新选择可用的协作版本');
      if(!window.confirm('刷新'+stage().inquiry.modules[k][0]+'并重新综合研判，共 3 次模型请求。其他方向和旧报告保持原样。'))return;
      selected='';return send('geoRun',{run:r.id,refreshKey:k,calls:3,retrieval:'off'});
    }
    if(a==='geoResume'){selected='';return send(a,{run:k,calls:stage().inquiry.resume.find(x=>x.run===k).cost});}
    if(a==='geoVersion'){selected=k;return redraw(false);}
    if(a==='geoRun'){
      const p=plan();if(!p.keys.length)throw Error('请至少选择一个方向');
      selected='';return send(a,p);
    }
    if(a==='geoExtra'){
      const el=document.getElementById('iq-'+k);
      if(el.textContent){el.textContent='';return;}
      const {item}=await read('research-extra/'+encodeURIComponent(k));
      el.textContent=(item.truncated?'回答截断\n':'')+item.answer;
      el.scrollIntoView({block:'nearest'});
      return;
    }
    const r=current();
    if(a==='geoCopy'){
      for(const k of Object.keys(stage().inquiry.modules))$('iqK'+k).checked=r.keys.includes(k);
      $('iqFocus').value=r.focus;$('iqMode').value='local';update();$('iqFocus').focus();return;
    }
    if(a==='geoProbe')return send(a,{run:r.id,origin:val('iqOrigin'),gap:Number(val('iqGap')),text:val('iqText'),model:val('iqModel'),calls:1});
    if(a==='geoAction'){
      const e=sources()[val('iqEv'+k)],date=val('iqDate'+k),text=val('iqTask'+k);
      if(!date||!text||!e)throw Error('请核对首答、日期和验证内容');
      const args={kind:'action',answer:e.id};
      return send('record5',{...args,date,text:'研究 '+r.id.slice(-8)+' · '+e.code+'　'+text},'strategy');
    }
  }
  return {page,act,update,cue,preset,launch,latest(){selected='';}};
};
