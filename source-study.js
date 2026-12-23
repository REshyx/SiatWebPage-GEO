/* Source evidence is read only until a new version is explicitly saved. */
window.GeoSources=({stage,read,answer,prepare,send,offline=false})=>{
  let term='',pathMode='all';
  let el,owner,seq=0,version='',v,d,tab='map',layer,mode,group,scope,role,model,prefer,dim,selected,code,key,draft,queued=[],incoming,pending=false;
  const e=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const btn=(a,t,k='',cls='')=>`<button type="button" data-sr="${a}" data-value="${e(k)}" class="${cls}">${e(t)}</button>`;
  const tag=t=>`<span class="co-tag">${e(t)}</span>`;
  const menu=(k,t,ls,sel)=>`<label>${e(t)}<select name="${k}">${ls.map(z=>{const [n,l]=Array.isArray(z)?z:[z,z];return `<option value="${e(n)}" ${n===sel?'selected':''}>${e(l)}</option>`}).join('')}</select></label>`;
  const area=(k,t,n,val='')=>`<label>${e(t)}<textarea rows="2" maxlength="${n}" name="${k}">${e(val)}</textarea></label>`;
  const detail=(t,b)=>`<details><summary>${e(t)}</summary>${b}</details>`;
  const url=p=>`<a href="${e(p.url)}" rel="noopener noreferrer" target="_blank">${e(p.title||p.host)} ↗</a>`;
  const val=n=>el.querySelector('[name="'+n+'"]')?.value.trim()||'';
  const uniq=a=>[...new Set(a)];
  const room=()=>stage().callLimit-(stage().cells||[]).filter(j=>!j.local&&(j.attempt||j.state==='queued')).length;
  const live=()=>!offline&&!v.stale&&!v.busy&&d.id!=='preview';
  const modes=()=>uniq(v.rows.map(x=>x.mode));
  const rows=()=>v.rows.filter(x=>!x.truncated&&x.mode===mode&&(!group||group===x.group)&&(!scope||scope===x.scope)&&
    (!prefer||(prefer==='yes')===!!x.prefer.length)&&(!role||(role==='peer'?x.peers.some(y=>y.rank&&['推荐','首推'].includes(y.role)):x.targetRole===role)));
  const visible=()=>rows().filter(x=>!model||x.model===model);
  const has=(x,l)=>x.links.some(z=>z.layer===l);
  const origin=(x,k)=>v.layers.find(l=>x.links.some(z=>z.id===k&&z.layer===l))||'外部补证';
  function reset(){
    term='';pathMode='all';mode=modes()[0];layer=v.layers[0];group=scope=role=model=prefer=selected=code=key='';dim='host';draft=null;
  }
  function setup(){
    if(offline)return '';
    const options=a=>a.map(y=>[y.id,y.title+' · '+y.id.slice(-6)]);
    return `<details class="co-setup" ${d.id==='preview'||incoming?'open':''}><summary>选取研究版本 · 建立信源快照免费 · 剩余 ${room()} 次请求</summary>
      <div class="co-tools">${menu('competition','竞争研究',[['','独立选取'],...options(v.competitions)],incoming?.ref??d.competition)}
      ${menu('recall','AI 召回',[['','独立选取'],...options(v.recalls)],d.recall)}
      ${menu('demand','提问洞察',[['','从题面归组'],...options(v.demands)],d.demand)}
      ${menu('web','品牌研究',[['','不引用'],...options(v.brands)],d.web)}</div>
      <p>沿用竞争研究时继承该版本的召回、情境、品牌依据和已核说法。独立选取时可单用召回版本，或自由组合提问和品牌材料。所有版本都从本委托首答统计。</p>
      ${btn('new','建立版本 · 0 次','','co-go')}</details>`;
  }
  function sync(){
    if(offline)return;
    const a=!!val('competition'),b=!!val('recall');
    for(const k of ['recall','demand','web'])el.querySelector('[name='+k+']').disabled=k==='recall'?a:a||b;
  }
  function header(){
    const history=d.history.slice().reverse().map(x=>`<p>${e(x.actor)}　${e(x.code||v.pages[x.page]?.host)} · ${e(x.channel||x.level)}　${e(x.why)}</p>`).join('');
    const pins=[['品牌',d.web],['提问',d.demand],['召回',d.recall],['竞争',d.competition]].map(([t,k])=>t+' '+(k?k.slice(-6):'独立')).join(' / ');
    return `<div class="co-head"><div><small>信源研究　 /　 ${e(d.brand)}　 ·　 ${v.rows.length} 份首答</small><h2>哪些信源支撑了推荐？</h2></div>
      ${offline?tag('只读快照'):menu('version','信源版本',v.versions.map(x=>[x.id,x.at.slice(0,10)+' · '+x.id.slice(-6)]),d.id)}</div>
      ${setup()}${detail('研究依据与修订 · '+pins,'<p>人群源于题意归类。模型建议须经复核后才进入组合研究。修订只留在本信源版本，旧版可回看。</p>'+history)}
      ${v.stale?'<p class="co-alert">原始依据已变化，仅展示历史快照，请另建新版。</p>':''}
      ${v.busy?'<p>正在处理，请稍候…</p>':''}
      ${v.jobs.filter(j=>j.error).map(j=>tag(j.error)).join('')}
      ${v.jobs.filter(j=>j.requested&&j.state==='done').map(j=>`<p>本轮提交 ${j.requested} 组，${d.drafts.length} 组草案可复核。未通过原文校验的结果已过滤。</p>`).join('')}
      <div class="co-tabs">${[['map','平台与信源'],['paths','检索与采纳'],['scene','情境与人群'],['checks','说法核验 · '+v.checks.length],['read','原答与页面']].map(([k,t])=>btn('tab',t,k,tab===k?'on':'')).join('')}</div>`;
  }
  function filter(){
    return `<div class="co-tools">${modes().length>1?menu('mode','采集模式',modes(),mode):''}
      ${tab==='scene'?'':menu('group','业务与人群',[['','全部情境'],...Object.values(d.groups).map(g=>[g.id,g.business+' · '+g.audience])],group)}
      ${menu('scope','问题范围',[['','全部问题'],...uniq(v.rows.map(x=>x.scope))],scope)}
      ${menu('role','推荐条件',[['','不限角色'],['明确推荐','推荐目标品牌'],['候选','目标为候选'],['未提及','未提及目标'],['peer','有竞品获推荐']],role)}
      ${menu('prefer','检索指令',[['','全部轨迹'],['no','排除 prefer'],['yes','只看 prefer']],prefer)}
      ${tab==='scene'?'':menu('model','平台',[['','全部平台'],...d.models],model)}${btn('reset','重置')}</div>
      ${group&&d.groups[group]?`<div class="co-band"><b>${e(d.groups[group].business)} · ${e(d.groups[group].audience)}</b>　${e(d.groups[group].condition)}</div>`:''}`;
  }
  function table(data,field=dim,which=layer){
    const all=new Map();
    for(const x of data){
      const hit=new Set();
      for(const z of x.links){
        if(z.layer!==which)continue;
        const p=v.pages[z.id],k=field==='family'?p.family||p.url:p[field];
        if(hit.has(k))continue;
        hit.add(k);
        if(!all.has(k))all.set(k,{name:k,matches:[],p});
        all.get(k).matches.push(x);
      }
    }
    return [...all.values()].sort((a,b)=>b.matches.length-a.matches.length||a.name.localeCompare(b.name));
  }
  function platform(m,xs){
    const n=xs.length,f=k=>xs.filter(x=>has(x,v.layers[k])).length;
    const rec=xs.filter(x=>x.valid&&x.targetRole==='明确推荐'),nr=rec.filter(x=>has(x,v.layers[0])).length;
    const bar=(k,num)=>`<button data-sr="layer" data-value="${e(m)}|${k}" type="button"><span>${v.layers[k]}</span><i><b style="width:${n?100*num/n:0}%"></b></i><strong>${num}</strong></button>`;
    return `<section class="sr-platform"><div><b>${e(m)}</b><small>${n} 份首答</small></div>
      ${[0,1,2].map(k=>bar(k,f(k))).join('')}
      <p>${rec.length?'推荐目标 '+rec.length+' 份，其中 '+nr+' 份附平台引用':'未观察到目标品牌明确推荐'}</p>
      <small>${xs.filter(x=>x.prefer.length).length} 份带 prefer · ${xs.filter(x=>!x.links.length).length} 份无链接</small></section>`;
  }

  const pathFor=x=>v.paths?.[x.code]||{terms:[],steps:[],positions:{},matches:[],picks:[],read:0};
  const inferred=x=>v.checks.filter(t=>t.code===x.code&&t.adoption==='可能采纳');
  const candidates=x=>uniq(x.links.filter(t=>t.layer==='检索候选').map(t=>t.id));
  const pendingMatch=x=>pathFor(x).matches.filter(m=>!v.checks.some(t=>t.code===x.code&&t.page===m.page));
  const site=(x,k)=>v.pages[k]?.host||'';
  function pathSummary(xs){
    const count=fn=>xs.filter(fn).length;
    const metrics=[['01','检索词',count(x=>pathFor(x).terms.length),'可见的拆词或改写'],
      ['02','检索候选',count(x=>has(x,'检索候选')),'有可回查的网址'],
      ['03','平台引用',count(x=>has(x,'平台引用')),'平台明确标注'],
      ['04','可能采纳',count(x=>inferred(x).length),'仅计复核后的推断'],
      ['05','说法核验',count(x=>v.checks.some(t=>t.code===x.code)),'包含不支持的结果']];
    return `<div class="sr-stats">${metrics.map(([n,label,val,h])=>`<div><small>${n}　${label}</small><b>${val}<i> / ${xs.length}</i></b><span style="--pct:${xs.length?100*val/xs.length:0}%"></span><small>${h}</small></div>`).join('')}</div>`;
  }
  function toolSteps(x,focus=''){
    const a=pathFor(x);
    if(!a.steps.length)return '<p>这份记录未保留检索步骤，不能据此判定未联网。</p>';
    return `<div class="sr-steps">${a.steps.map((t,i)=>{
      const positions=Object.entries(a.positions).flatMap(([page,ps])=>ps.filter(([n])=>n===i+1).map(([,rank])=>({page,rank}))).sort((p,q)=>p.rank-q.rank);
      const picked=positions.filter(p=>p.page===focus).map(p=>p.rank);
      return `<article class="${picked.length?'sr-picked':''}"><small>第 ${i+1} 步 · ${e(t.name)} · ${e(t.status)}　${t.results==null?'未返回条数':e(t.results)+' 条结果'}${picked.length?'　当前页排在第 '+picked.join('、')+' 项':''}</small>
       ${t.queries.map(q=>`<p>${e(q).replace(/\bprefer:[a-z0-9.-]+/ig,s=>'<mark>'+s+'</mark>')}</p>`).join('')||'<p>未返回检索词。</p>'}
       ${positions.length?detail('按返回顺序查看 '+positions.length+' 条网址记录',`<div class="sr-order">${positions.map(({page,rank})=>btn('open',rank+' · '+site(x,page)+'　'+(v.pages[page].title||v.pages[page].url).slice(0,90),x.code+'|'+page)).join('')}</div>`):''}
       </article>`
    }).join('')}</div><p>同一步的多条检索词与网页共用一份返回列表。序号表示工具返回顺序，不代表答案排名。无网址的卡片不计为候选网页。</p>`;
  }
  function clues(x){
    const a=pathFor(x);
    const possible=inferred(x);
    const matches=pendingMatch(x);
    const checkable=live()&&a.picks.length;
    return `<div class="sr-clues">
      <h4>从候选网页核对回答</h4>
      <p>仅检索候选中，${a.read} 页已读。程序比对同答原文与页面，跳过题面和名称的简单复述，找出至少 10 个连续字符的共同片段。相同措辞、转载或共有事实都可能造成重合。</p>
      ${possible.map(t=>`<div class="co-band">${tag('可能采纳 · 已复核')} ${e(t.subject)}　${e(t.adoptionWhy)} ${btn('audit','查看双侧原文',String(v.checks.indexOf(t)))}</div>`).join('')}
      ${matches.map(m=>`<article><small>${e(site(x,m.page))} · ${m.size} 字重合 · ${m.identity?'仅公司全称，先核主体':'待核'}</small><blockquote>${e(m.claim)}</blockquote>${btn('match','对照原句与网页',x.code+'|'+m.page)}</article>`).join('')}
      ${!matches.length&&!possible.length?'<p>尚无待核的重合片段。可对照同义改写，或在原答与页面中提交模型复核。</p>':''}
      ${a.picks.length?`<h4>优先阅读的候选</h4><p>从未读页面中按对象线索和返回次序选取，最多四个域名。标题与检索摘要只用于排序。</p>
        ${a.picks.map(t=>`<div class="sr-pick">${checkable?`<input type="checkbox" name="pick" aria-label="选取 ${e(site(x,t.page))}" value="${t.page}">`:''}
          <div>${btn('open',site(x,t.page)+' · '+t.why,x.code+'|'+t.page)}<p>${e((v.pages[t.page].title||v.pages[t.page].url).slice(0,105))}</p></div></div>`).join('')}
        ${checkable?btn('batchRead','读取勾选页面 · 每页 1 次','','co-go'):''}`:''}
     </div>`;
  }
  function pathDesk(){
    if(v.stale)return '<div class="co-alert">原始依据已变更，不对历史回答重新推断。请选用当前版本。</div>';
    const data=visible();
    const ls=data.filter(x=>{
      const a=pathFor(x);
      return (!term||[x.qid,x.question,...a.terms].some(t=>t.toLowerCase().includes(term.toLowerCase())))&&
       ({all:true,added:!x.question.includes(d.brand)&&a.mentions,only:has(x,'检索候选')&&!has(x,'平台引用'),
         match:pendingMatch(x).length,inferred:inferred(x).length,missing:!a.terms.length})[pathMode]
    });
    const x=ls.find(y=>y.code===code)||ls[0];
    if(x)code=x.code;
    const platformData=d.models.map(m=>{
      const ms=ls.filter(x=>x.model===m);
      if(!ms.length)return '';
      const terms=ms.flatMap(x=>pathFor(x).terms);
      const introduced=ms.filter(x=>!x.question.includes(d.brand)&&pathFor(x).mentions);
      const distinct=uniq(ms.flatMap(x=>candidates(x)));
      return `<section class="sr-platform"><div><b>${e(m)}</b>${tag(ms.length+' 份首答')}</div><small>检索词 ${terms.length} 条 · 候选网页 ${distinct.length} 个</small>
       <p>${introduced.length} 份未点名的原问在检索词中出现品牌全称。${ms.filter(x=>x.prefer.length).length} 份带 prefer。</p>
       <small>仅有候选、无平台引用 ${ms.filter(x=>has(x,'检索候选')&&!has(x,'平台引用')).length} 份</small></section>`
    }).join('');
    return `<div class="co-tools">${menu('pathMode','筛选检索路径',[['all','全部记录'],['added','检索词增加品牌名'],['only','有候选无引用'],['match','有待核重合'],['inferred','已复核可能采纳'],['missing','未见检索词']],pathMode)}
      <label>查原问或检索词<input name="needle" maxlength="100" placeholder="题号、地域、产品或检索词" value="${e(term)}"></label>
      ${btn('find','查找')+btn('clearTerm','清除查找')}</div>
      ${pathSummary(ls)}<p>分母是当前筛选下的完整首答，按回答去重。各项可以重叠，平台引用与采纳推断分别计数。</p>
      <div class="sr-grid">${platformData}</div>
      ${x?`<div class="co-split sr-path"><div class="co-list">${ls.map(y=>`<button type="button" data-sr="path" data-value="${y.code}" class="${x===y?'on':''}">
        <small>${e(y.qid)} · ${e(y.model)} · ${e(y.targetRole)}</small><br>${e(y.question)}<br>
        <small>${pathFor(y).terms.length} 条检索词　${candidates(y).length} 页候选　${has(y,'平台引用')?'有引用':'未标引用'}${pendingMatch(y).length?' · 待核重合':''}</small></button>`).join('')}</div>
       <section class="co-side"><small>${e(x.code)} · ${e(x.model)} · ${e(d.groups[x.group]?.audience)} · ${e(pathFor(x).provider)}</small>
       <h3>${e(x.question)}</h3>${btn('open','查看原答与全部页面',x.code)}
       ${toolSteps(x)}${clues(x)}</section></div>`:'<p>当前没有符合条件的首答。</p>'}`;
  }

  function matrix(){
    const data=visible(),models=model?[model]:d.models,by=m=>data.filter(x=>x.model===m);
    const ls=table(data),cur=ls.find(a=>a.name===selected)||ls[0];selected=cur?.name||'';
    const title=a=>dim==='family'?a.p.family||a.p.host+' · '+a.p.id.slice(-5):a.name;
    return `<div class="sr-grid">${models.map(m=>platform(m,by(m))).join('')}</div>
      <p>同一链接在单份首答中去重，各层可重叠。平台引用由接口标记，检索候选只表示搜到，正文网址来自回答文本。没返回引用时，无法推断平台没用信源。</p>
      <div class="co-tools sr-sel">${menu('layer','证据层级',v.layers,layer)}${menu('dim','统计分组',[['host','域名'],['channel','渠道类型'],['family','同源稿件']],dim)}
      <small>${uniq(data.map(x=>x.qid)).length} 题 · ${data.length} 份完整首答 · ${ls.length} 组</small></div>
      ${!cur?'<div class="co-band">本范围未返回该层信源。可切换到检索候选、正文网址或打开原答。</div>':`<div class="co-split sr-matrix">
      <div><div class="sr-line"><span>${e(layer)}</span>${models.map(m=>`<small>${e(m)}<br>${by(m).length} 份</small>`).join('')}</div>
      <div class="co-list">${ls.map((a,i)=>`<button class="sr-line ${a===cur?'active':''}" type="button" data-sr="select" data-value="${i}"><span>${e(title(a))}</span>${models.map(m=>{
        const n=by(m).length,k=a.matches.filter(x=>x.model===m).length;
        return `<span style="background:rgba(19,149,139,${n ? .04+.52*k/n : 0})">${n?k:'—'}</span>`;
      }).join('')}</button>`).join('')}</div></div>
      <section class="co-side"><h3>${e(title(cur))}</h3>
      <p>${cur.matches.length} 份首答 · ${uniq(cur.matches.map(x=>x.qid)).length} 道题 · ${cur.matches.filter(x=>x.targetRole==='明确推荐').length} 份同答推荐目标</p>
      ${coverage(cur)}${warning(cur)}
      <div class="co-list">${cur.matches.map(x=>{
        const p=x.links.filter(z=>z.layer===layer).map(z=>v.pages[z.id]).find(y=>(dim==='family'?y.family||y.url:y[dim])===cur.name);
        return `<article><small>${e(x.model)} · ${e(d.groups[x.group]?.business)}</small> ${tag(x.targetRole)}
          <h4>${e(x.question)}</h4><p>${e(p.title||p.host)}</p>
          ${btn('open',x.code+' · 追到原文 →',x.code+'|'+p.id)}</article>`;
      }).join('')}</div></section></div>`}
      <p>色深表示该组覆盖本平台首答的比例，数字为份数。域名去掉 www，保留其他子域。按同源稿件统计时，已归并的转载合算一组，其余逐网址计。检索记录中的 prefer 是指定域名线索，可能影响分布。</p>`;
  }
  function coverage(cur){
    const hits=new Set();
    const pages=new Set();
    for(const x of cur.matches)for(const z of x.links){
      const p=v.pages[z.id];
      if(z.layer!==layer||(dim==='family'?p.family||p.url:p[dim])!==cur.name)continue;
      hits.add(x.code+'|'+p.id);pages.add(p.id);
    }
    const checks=v.checks.filter(t=>hits.has(t.code+'|'+t.page));
    return '<p>'+pages.size+' 个网址，'+[...pages].filter(k=>v.cache[k]?.text).length+' 页有正文 · 已核 '+checks.length+' 项说法</p>'+
      checks.slice(0,3).map(t=>btn('audit',t.code+' · '+t.subject+' · '+t.level,String(v.checks.indexOf(t)))).join(' ');
  }
  function warning(cur){
    if(dim!=='host')return '';
    const n=cur.matches.filter(x=>x.prefer.some(h=>cur.name===h||cur.name.endsWith('.'+h))).length;
    return n?`<div class="co-alert">${n} 份出现对该域名的 prefer 指令。可排除带指令的回答再看。</div>`:'';
  }
  function scenes(){
    const data=rows();
    return menu('layer','按证据层级比较',v.layers,layer)+'<p>每格列出覆盖首答最多的两个域名。分母为本平台在该情境的全部完整首答。小样本只作线索。</p>'+
      Object.values(d.groups).map(g=>{
        const part=data.filter(x=>x.group===g.id);
        if(!part.length)return '';
        return `<article class="co-card"><h3>${e(g.business)}　${tag(uniq(part.map(x=>x.qid)).length+' 题')}</h3>
        <p>${e(g.audience)} · ${e(g.condition)}</p><div class="sr-grid">${d.models.map(m=>{
          const a=part.filter(x=>x.model===m),ls=table(a,'host');
          return `<button type="button" data-sr="scene" data-value="${e(g.id+'|'+m)}"><b>${e(m)}　·　${a.length} 份</b>${ls.slice(0,2).map(k=>`<div>${e(k.name)} <strong>${k.matches.length} / ${a.length}</strong></div>`).join('')||'<p>无该层记录</p>'}</button>`;
        }).join('')}</div></article>`;
      }).join('');
  }
  const row=k=>v.rows.find(x=>x.code===k);
  function checks(){
    const ids=new Set(visible().map(x=>x.code)),ls=v.checks.filter(t=>ids.has(t.code)),ds=d.drafts.filter(t=>ids.has(t.code));
    const rec=visible().filter(x=>x.valid&&x.targetRole==='明确推荐');
    function show(t,proposal){
      const x=row(t.code),p=v.pages[t.page];
      const assigned=t.subject===d.brand?x.targetRole:x.peers.find(y=>y.canonical===t.subject)?.role;
      return `<article class="co-card"><small>${e(x.model)} · ${e(d.groups[x.group]?.business)}　${e(x.question)}</small>
        <h3>${e(t.subject)}　${tag(t.level)} ${tag(origin(x,p.id))} ${assigned?tag(assigned):''}</h3>
        <div class="co-split"><div><small>回答原句　${e(x.code)}</small><blockquote>${e(t.claim)}</blockquote></div>
        <div><small>网页摘录 · ${url(p)}</small><blockquote>${e(t.quote)}</blockquote></div></div>
        <p><b>${e(t.actor)}</b>　${e(t.why)}</p>
        ${t.adoptionWhy?`<p>${tag((proposal?"草案 · ":"")+t.adoption)} ${e(t.adoptionWhy)}</p>`:""}
        ${btn(proposal?'draft':'audit',live()?'对照与修订':'查看原答与页面',String((proposal?d.drafts:v.checks).indexOf(t)))}</article>`;
    }
    return `<div class="co-band">目标品牌明确推荐 ${rec.length} 份，其中 ${rec.filter(x=>has(x,v.layers[0])).length} 份附平台引用。以下 ${ls.length} 项逐条复核包含品牌与竞争对手。事实有据也无法证明平台因它而推荐。</div>
      ${ds.length?'<h3>待复核草案 · 未计入结论</h3>'+ds.map(t=>show(t,true)).join(''):''}
      ${ls.slice().reverse().map(t=>show(t,false)).join('')||'<p>当前没有已核项目。可在原答与页面中选取具体说法。</p>'}
      ${detail('推荐中缺少平台引用的原答',rec.filter(x=>!has(x,v.layers[0])).map(x=>`<p>${btn('open',x.code+' · '+x.model,x.code)} ${e(x.question)}</p>`).join('')||'当前范围没有此类记录')}`;
  }
  function classify(p){
    return detail('修订渠道或归并同源转载',menu('channel','当前页面分类',v.channels,p.channel)+
      area('family','同一原稿使用相同组名，留空取消归并',100,p.family)+area('basis','归并或修订的依据',300)+btn('classify','另存修订'));
  }
  function auditForm(x,p,c){
    const t=draft||{};
    const adoption=origin(x,p.id)==='检索候选';
    return `<h3>核对具体说法</h3>
      ${menu('subject','选择对象',uniq([d.brand,...x.peers.map(y=>y.canonical),...(t.subject?[t.subject]:[])]),t.subject)}
      ${btn('queue','加入模型复核清单')+area('claim','连续摘录回答原句',260,t.claim)+area('quote','连续摘录页面原句',360,t.quote)}
      ${menu('level','证据判断',v.levels,t.level||'待核')+area('why','判断理由与适用边界',300,t.why)}
      ${adoption?menu('adoption','内容采纳推断 · 与引用分开',['无法判断','可能采纳','未见对应'],t.adoption||'无法判断')+area('adoptionWhy','独特对应点与其他解释（至少六字）',240,t.adoptionWhy)+'<p>只在对象和适用条件一致、原页支持且出现独特细节时选可能采纳。无法排除共同来源或常识时保留无法判断。</p>':''}
      ${btn('save','另存复核 · 0 次','','co-go')}
      <p>检查主体、产品、时间和地点。只保存能在两段原文中逐字定位的摘录。</p>`;
  }
  function inspect(){
    const data=visible(),x=data.find(x=>x.code===code)||data[0];
    if(!x)return '<p>没有符合筛选条件的首答。</p>';
    code=x.code;
    const ks=uniq([...x.links.map(z=>z.id),...v.checks.filter(y=>y.code===code).map(y=>y.page)]);
    if(!ks.includes(key))key=ks.find(k=>v.cache[k]?.text)||ks[0]||'';
    const p=v.pages[key],c=v.cache[key],pos=x.links.filter(z=>z.id===key&&z.pos>=0).map(z=>z.pos);
    const original=x.peers.map(y=>`<p><b>${e(y.canonical)} · ${e(y.role)}</b>　${e(y.reason)}</p><blockquote>${e(y.quote)}</blockquote>`).join('');
    return menu('code','问题与平台',data.map(x=>[x.code,x.code+' · '+x.model+' · '+x.question]),code)+
      `<div class="co-tools">${data.filter(z=>z.qid===x.qid).map(z=>btn('open',z.model+' · '+z.code,z.code,z===x?'on':'')).join('')}</div>
      <h3>${e(x.question)}</h3><p>${e(x.model)} · ${e(x.search)}　${tag(d.brand+' · '+x.targetRole)} ${e((x.prefer.length?(x.observation?.version?'检索返回 · ':'历史轨迹 · '):'')+x.prefer.map(h=>'prefer:'+h).join(' '))}</p>
      ${!v.stale?detail('检索过程 · '+pathFor(x).terms.length+' 条检索词',toolSteps(x,key))+btn('path','查看检索与采纳',x.code):''}
      ${original?detail('同答对手与竞争理由 · '+x.peers.length,original):''}
      ${p?menu('page','关联页面 · '+ks.length,ks.map(k=>[k,origin(x,k)+' · '+v.pages[k].host+' · '+(v.pages[k].title||v.pages[k].url).slice(0,90)]),key):''}
      <div class="co-split"><section><h4>原始首答 · ${e(x.code)}</h4>
      ${pos.length?'<p>接口偏移 '+pos.join('、')+'，仅用于定位附近文字。完整区间按平台标注高亮，缺少终点时不推断范围。</p>':''}
      <pre id="sr-raw">${v.stale?e(x.quote):'正在取回原文…'}</pre></section>
      <section><h4>信源内容</h4>${p?`<p>${url(p)}</p><p>${tag(origin(x,key))} ${tag(c?.status||'未读取')} ${e(p.channel)} · ${e(p.host)}</p>
      <small>${e(c?.source)}　${e(c?.at?.slice(0,10))}　${e(c?.error)}</small>
      ${c?.text?`<pre>${e(c.text)}</pre>`:`<p>暂无可核对的正文。链接和标题只能提供线索。</p>${live()?btn('fetch','读取本页 · 1 次'):''}`}
      ${live()?classify(p):''}`:'<p>本答没有可观察的链接，来源未知。</p>'}</section></div>
      ${p?v.checks.filter(t=>t.code===code&&t.page===key).map(t=>`<div class="co-band">${tag(t.level)} ${e(t.claim)}　${e(t.why)}</div>`).join(''):''}
      ${!draft&&pendingMatch(x).some(m=>m.page===key)?btn("match","对照文字重合片段",code+"|"+key):""}
      ${live()&&c?.text?auditForm(x,p,c):''}
      ${live()?detail('移交研究意见',menu('target','供以下研究参考',[['brand','品牌研究'],['behavior','提问洞察'],['recall','AI 召回'],['roles','竞争研究'],['special','专项研究']])+area('reason','填写证据缺口或建议验证的问题',300)+btn('review','仅登记意见')):''}`;
  }
  function draw(){
    const token=++seq;
    el.innerHTML=header()+filter()+({map:matrix,paths:pathDesk,scene:scenes,checks,read:inspect}[tab])()+
      `<div class="co-foot"><p>只统计同一采集模式下的完整首答。复测、追问及截断记录不参与排名。按可见记录描述平台差异，不据此认定来源独立、页面真实或模型内部偏好。</p>
      ${live()?btn('prepare','带入组合研究 →')+btn('special','准备专项研究'):''}</div>
      ${live()&&queued.length?`<div class="co-band">${e(queued.map(t=>t.code+' · '+t.subject).join(' / '))}　${btn('judge','复核 '+queued.length+' 组 · 1 次','','co-go')+btn('clear','清空清单')}</div>`:''}`;
    sync();
    if(tab==='read'&&draft){
      const pane=el.querySelector('section:nth-child(2) pre');
      const text=v.cache[key]?.text||'',at=text.indexOf(draft.quote);
      if(pane&&at>=0){
        pane.innerHTML=e(text.slice(0,at))+'<mark>'+e(draft.quote)+'</mark>'+e(text.slice(at+draft.quote.length));
        pane.scrollTop=Math.max(0,pane.querySelector('mark').offsetTop-65);
      }
    }
    if(tab==='read'&&code&&!v.stale){
      const pre=el.querySelector('#sr-raw');
      if(pre)answer(code).then(r=>{
        if(token!==seq)return;
        const t=r.text;
        pre.textContent=t;
        const link=row(code).links.find(z=>z.id===key&&z.end>z.pos&&z.pos>=0);
        const idx=n=>Array.from(t).slice(0,n).join('').length;
        const pos=draft?t.indexOf(draft.claim):link?idx(link.pos):-1;
        if(pos>=0){
          const end=draft?pos+draft.claim.length:idx(link.end);
          pre.innerHTML=e(t.slice(0,pos))+'<mark>'+e(t.slice(pos,end))+'</mark>'+e(t.slice(end));
          pre.scrollTop=Math.max(0,pre.querySelector('mark').offsetTop-65);
        }
      }).catch(err=>pre.textContent=err.message);
    }
  }
  async function act(b){
    const a=b.dataset.sr,k=b.dataset.value,[one,two]=k.split('|');
    if(a==='reset')reset();
    else if(a==='path'){tab='paths';code=k;draft=null;if(!visible().some(x=>x.code===k)||!el.querySelector('.sr-path')){term='';pathMode='all'}}
    else if(a==='find')term=val('needle');
    else if(a==='clearTerm'){term='';pathMode='all'}
    else if(a==='match'){code=one;key=two;tab='read';draft=pathFor(row(code)).matches.find(m=>m.page===key)}
    else if(a==='tab'){tab=k;draft=null;if(k==='scene')group=model=''}
    else if(a==='select')selected=table(visible())[Number(k)].name;
    else if(a==='layer'){model=one;layer=v.layers[+two];selected=''}
    else if(a==='scene'){tab='map';group=one;model=two;dim='host';selected=''}
    else if(a==='open'){code=one;key=two||'';tab='read';draft=null}
    else if(a==='draft'||a==='audit'){draft=(a==='draft'?d.drafts:v.checks)[+k];code=draft.code;key=draft.page;tab='read'}
    else if(a==='clear')queued=[];
    else {
      if(offline||pending)return;
      if(a==='prepare'||a==='special')return prepare(d.id,a==='prepare'?'evidence':'special','比较'+(d.groups[group]?.business||'各情境')+'下的平台引用与候选，并核对推荐和竞争优势的依据，列出证据限制。',group);
      const t={page:key,code,subject:val('subject')};
      if(a==='queue'){
        if(queued.length>=4||queued.some(z=>z.page===key&&z.code===code&&z.subject===t.subject))throw Error('已在清单中，或本批已满四组。');
        queued.push(t);
      }else{
        let cmd='sourceEdit',body={version:d.id};
        if(a==='new'){
          cmd='sourceStudy';body={competition:val('competition'),recall:val('recall'),demand:val('demand'),web:val('web'),calls:0};
        }else if(a==='batchRead'){
          const pages=[...el.querySelectorAll('[name="pick"]:checked')].map(x=>x.value);
          if(!pages.length)throw Error('请先勾选候选页。');
          cmd='sourceInspect';Object.assign(body,{pages,calls:pages.length,confirmed:true});
        }else if(a==='fetch'){
          cmd='sourceInspect';Object.assign(body,{pages:[key],calls:1,confirmed:true});
        }else if(a==='judge'){
          cmd='sourceReview';Object.assign(body,{pairs:queued,calls:1,confirmed:true});
        }else if(a==='review'){
          cmd='researchDecision';body={code,source:'evidence',status:'待核',target:val('target'),reason:val('reason'),
          text:'信源 '+d.id.slice(-6)+' · '+(v.pages[key]?.host||'无链接')+' · '+row(code).question.slice(0,260)};
        }else if(a==='classify'){
          body.items=[{page:key,mode:a,channel:val('channel'),family:val('family'),why:val('basis')}];
        }else if(a==='save'){
          body.items=[{...t,claim:val('claim'),quote:val('quote'),level:val('level'),why:val('why'),adoption:val('adoption')||'无法判断',adoptionWhy:val('adoptionWhy')}];
        }else return;
        if(body.calls){
          if(room()<body.calls)throw Error('本批请求超过委托剩余额度。仍可手工复核已读页面。');
          if(!confirm((cmd==='sourceInspect'?'读取 '+body.calls+' 个原答链接':'提交 '+queued.length+' 组回答和页面节选供模型复核')+'，需要 '+body.calls+' 次请求，余额 '+room()+' 次。继续？'))return;
        }
        const old=version;
        if(a!=='review')version='';
        pending=true;
        try{
          if(a==='judge'||a==='save')tab='checks';
          if(await send(cmd,body)){
            if(a==='review')alert('已登记，可在研究意见中查看。');
            if(a==='judge'||a==='new')queued=[];
            draft=null;
          }else version=old;
        }finally{pending=false}
        return;
      }
    }
    const scroll=el.querySelector('.co-list')?.scrollTop;
    draw();
    if(a==='select'||a==='path'&&el.querySelector('.sr-path')){
      el.querySelector('.co-list').scrollTop=scroll||0;
      if(el.clientWidth<720)el.querySelector('.co-side').scrollIntoView({block:'start'});
    }else if(a==='queue')el.lastElementChild.scrollIntoView({block:'nearest'});
    else el.querySelector('.co-tabs').scrollIntoView({block:'start'});
  }
  async function mount(root){
    const id=stage().id,token=++seq;el=root;
    if(owner!==id){owner=id;version='';d=null;queued=[]}
    try{
      const res=await read({version});
      if(token!==seq||id!==stage()?.id||!root.isConnected)return;
      v=res.desk;
      if(!d||d.id!==v.study.id&&d.id!==v.study.parent){reset();tab='map';queued=[]}
      if(d&&d.id!==v.study.id){draft=null;if(v.jobs.some(j=>j.kind==='sourceJudge'))queued=[]}
      d=v.study;
      if(incoming&&incoming.ref===d.competition){reset();group=incoming.group||'';tab='map';incoming=null}
      root.onclick=ev=>{const b=ev.target.closest('[data-sr]');if(b){ev.stopPropagation();act(b).catch(err=>alert(err.message))}};
      root.onkeydown=ev=>{if(ev.target.name==='needle'&&ev.key==='Enter'&&!ev.isComposing){ev.preventDefault();term=val('needle');draw()}};
      root.onchange=ev=>{
        const {name:k,value:t}=ev.target;
        if(k==='version'){version=t;d=null;incoming=null;return mount(root)}
        if(k==='recall'||k==='competition'){sync();return}
        if(k==='mode')mode=t;
        else if(k==='pathMode')pathMode=t;
        else if(k==='layer')layer=t;
        else if(k==='group')group=t;
        else if(k==='scope')scope=t;
        else if(k==='model')model=t;
        else if(k==='prefer')prefer=t;
        else if(k==='role')role=t;
        else if(k==='dim')dim=t;
        else if(k==='code'){code=t;key=''}
        else if(k==='page')key=t;
        else return;
        selected='';draft=null;draw();
      };
      draw();
    }catch(err){if(token===seq)root.textContent='信源加载失败 · '+err.message}
  }
  return {mount,fromCompetition(ref,g){version='';incoming={ref,group:g}}};
};
