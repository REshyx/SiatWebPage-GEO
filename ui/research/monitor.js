/* Read-only snapshot renderer. The only write operation is an explicit save. */
window.GeoMonitor=function({stage,read,save,offline=false}){
  const h=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const stamp=v=>v?new Date(v).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'预览';
  const sum=(a,fn)=>a.reduce((v,x)=>v+Number(fn(x)||0),0),n=(a,fn)=>a.filter(fn).length;
  const ratio=(a,b)=>b?Math.round(1000*a/b)/10+'%':'—';
  const uniq=a=>[...new Set(a)],opts=(pairs,v)=>pairs.map(([k,t])=>'<option value="'+h(k)+'"'+(k===v?' selected':'')+'>'+h(t)+'</option>').join('');
  const button=(cmd,label,val='',cls='')=>'<button type="button" data-m="'+cmd+'" data-v="'+h(val)+'" class="'+cls+'">'+h(label)+'</button>';
  const tag=(t,c='')=>'<span class="mtag '+c+'">'+h(t)+'</span>';
  const select=(cmd,label,values,val='')=>'<select aria-label="'+h(label)+'" data-s="'+cmd+'">'+opts(values,val)+'</select>';
  const input=(cmd,placeholder,val='')=>'<input aria-label="'+h(placeholder)+'" data-s="'+cmd+'" value="'+h(val)+'" placeholder="'+h(placeholder)+'" maxlength="60">';
  const box=(t,sub,body)=>'<section class="mbox"><div class="mhead"><b>'+h(t)+'</b><small>'+h(sub)+'</small></div>'+body+'</section>';
  const names={role:'实体与推荐',claim:'业务说法',source:'引用核验'};
  const labels={native:'有检索轨迹',unconfirmed:'检索未确认',ai_search:'助手有轨迹',ai_search_unconfirmed:'助手未确认',none:'未检索'};
  const cols=['#5cf1cb','#93b8ff','#ffc579','#f39ad2','#c1a0ff'];
  const group=(list,key)=>{const m=new Map();for(const r of list){const k=key(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r)}return [...m]};
  const top=list=>group(list,x=>x).sort((a,b)=>b[1].length-a[1].length);
  let parent,data,seq=0,owner='',last='',selected='',tab=0,field='full',q='',facets={},offset=0,opened='',editing=false,epoch=0;
  const reset=()=>{q='';facets={};offset=0;opened=''};
  const find=k=>parent?.querySelector('[data-s="'+k+'"]');
  function metric(r,k){return k==='bound'?!!r.bound:k==='alias'?r.alias:k==='search'?['ai_search','native','tools'].includes(r.search):r.full}
  function role(r){return data.marks[r.code]?.role?.label||r.role||'待核'}
  function pairDiff(r){
    if(!r.parent||r.diff.length)return '';
    const a=data.byId.get(r.parent);if(!a)return '';
    return [a.full!==r.full?'全名变化':'',!!a.bound!==!!r.bound?'引用变化':'',
      role(a)!=='待核'&&role(r)!=='待核'&&role(a)!==role(r)?'角色变化':''].filter(Boolean).join('、');
  }
  function shape(){
    const f=data;
    f.first=f.rows.filter(r=>r.kind==='collect'&&!r.truncated);
    f.choice=f.first.filter(x=>x.choice);
    f.pairs=f.rows.filter(x=>x.kind==='repeat');
    f.byId=new Map(f.rows.map(r=>[r.code,r]));
    f.platforms=uniq(f.first.map(x=>x.platform)).sort((a,b)=>['DeepSeek','千问','豆包'].indexOf(a)-['DeepSeek','千问','豆包'].indexOf(b));
    f.samples=f.rows.filter(r=>f.marks[r.code]);
  }
  const variable={full:'写出全名',alias:'全名或别名',bound:'可定位引用',search:'有检索轨迹'};
  function chart(){
    const first=data.first,questions=group(first,r=>r.qid).slice(0,80),total=questions.length;
    if(!total)return '';
    const polar=(r,a)=>[170+r*Math.sin(a),170-r*Math.cos(a)].map(v=>v.toFixed(2)).join(' ');
    const step=(2*Math.PI-.23)/total,paths=[],model=data.platforms;
    const width=Math.min(20,75/model.length);
    for(let i=0;i<total;i++){
      const [qid,answers]=questions[i],angle=.115+i*step,end=angle+step*.87;
      const arc=(r,w,color,op=1)=>'<path d="M '+polar(r,angle)+' A '+r+' '+r+' 0 '+(end-angle>Math.PI?1:0)+' 1 '+polar(r,end)+'" fill="none" stroke="'+color+'" stroke-width="'+w+'" opacity="'+op+'"/>';
      paths.push('<g data-m="qid" data-v="'+h(qid)+'" tabindex="0" role="button" aria-label="'+h(qid+' '+answers[0].question)+'"><title>'+h(qid+' · '+answers[0].question)+'</title>');
      model.forEach((m,z)=>{
        const x=answers.filter(a=>a.platform===m),cnt=n(x,r=>metric(r,field));
        paths.push(arc(135-z*width,width-3,cnt?cols[z%cols.length]:'#daeeff',cnt?1:x.length?.125:.03));
      });
      if(i%Math.ceil(total/10)===0){
        const [x,y]=polar(156,angle+step/2).split(' ');
        paths.push('<text x="'+x+'" y="'+y+'" dy="3" text-anchor="middle" fill="#a1bdce" font-size="9">'+h(qid.slice(-4))+'</text>');
      }
      paths.push('</g>');
    }
    return '<svg class="mrings" viewBox="0 0 340 340" role="group" aria-label="逐题逐平台的首答分布">'+paths.join('')+
      '<text x="170" y="162" font-size="34" font-weight="700" fill="white" text-anchor="middle">'+ratio(n(first,r=>metric(r,field)),first.length)+'</text><text x="170" y="186" font-size="12" text-anchor="middle" fill="#a2c4d6">'+variable[field]+'</text></svg>';
  }
  function hero(){
    const a=data.first,p=data.platforms,rows=data.rows,choice=data.choice,ok=choice.filter(r=>role(r)!=='待核'),dates=rows.map(r=>r.at).filter(Boolean).sort();
    const total=n(a,r=>metric(r,field)),count=uniq(a.map(r=>r.qid)).length;
    const pill=(name,num,den,filter)=>'<button data-m="quick" data-v="'+filter+'"><span>'+name+'</span><b>'+num+'<i> / '+den+'</i></b></button>';
    return '<div class="mhero"><div class="mintro"><div class="meyebrow"><i></i> GEO　/　'+(data.id==='preview'?'当前预览':'已存快照')+'</div><h2>'+h(data.brand)+'</h2><div class="mscope">'+count+' 道原问　·　'+a.length+' 份完整首答　·　'+data.pairs.length+' 份复测</div>'+
      '<div class="mnums">'+pill('未点名选购写出全名',n(choice,r=>r.full),choice.length,'choice')+pill('带可定位引用',n(a,r=>r.bound),a.length,'cited')+pill('明确推荐 · 可判定',ok.length?n(ok,r=>role(r)==='明确推荐'):'—',ok.length,'choice')+'</div>'+
      '<div class="mlegend">'+p.map((m,i)=>{const sub=a.filter(x=>x.platform===m);return '<span><i style="background:'+cols[i%cols.length]+'"></i>'+h(m)+'　<b>'+n(sub,x=>metric(x,field))+'</b> / '+sub.length+'</span>'}).join('')+'</div>'+
      '<div class="mdim">外圈至内圈 · '+variable[field]+' '+total+' / '+a.length+' 份。'+(count>80?'仅绘前 80 题。':'')+'点扇区回查原答。</div>'+
      '<div class="mdim">观测时间　'+stamp(dates[0])+' — '+stamp(dates.at(-1))+'（北京时间）</div></div><div class="mvisual">'+chart()+'</div></div>'+
      '<div class="mtog">'+Object.entries(variable).map(([k,t])=>button('field',t,k,k===field?'on':'')).join('')+'</div>';
  }
  function heat(){
    const topics=group(data.first,r=>r.topic);
    return box('场景 × 平台',variable[field]+' · 命中 / 完整首答', '<div class="mscroll"><div class="mheat" style="--columns:'+data.platforms.length+'"><span>题目主题</span>'+data.platforms.map(x=>'<span>'+h(x)+'</span>').join('')+
      topics.map(([t,list])=>'<span title="'+h(t)+'">'+h(t)+'</span>'+data.platforms.map(m=>{
        const set=list.filter(r=>r.platform===m),cnt=n(set,r=>metric(r,field)),v=set.length?cnt/set.length:0;
        return '<button data-m="topic" data-v="'+h(JSON.stringify([t,m]))+'" style="background:hsl('+(176+25*v)+' 57% '+(96-63*v)+'%);color:'+(v>.53?'white':'#154254')+'">'+(set.length?cnt+' / '+set.length:'—')+'</button>';
      }).join('')).join('')+'</div></div><small>按题单场景分层。点击单元格查看对应样本。</small>');
  }
  function bars(pairs,cmd){
    const max=Math.max(...pairs.map(x=>x[1].length),1);
    return pairs.slice(0,8).map(([key,rows])=>'<button class="mbar" data-m="'+cmd+'" data-v="'+h(key)+'"><span>'+h(key)+'</span><i><em style="width:'+ratio(rows.length,max)+'"></em></i><b>'+rows.length+'</b></button>').join('')||'<small>没有可用记录</small>';
  }
  function comparisons(){
    const list=data.pairs,comparable=list.filter(r=>!r.diff.length),changes=comparable.filter(pairDiff),mismatch=list.filter(r=>r.diff.length);
    const valid=comparable.filter(r=>role(r)!=='待核'&&role(data.byId.get(r.parent))!=='待核');
    return box('首答与复测','按指标核对条件',list.length?'<div class="mrange"><b>'+comparable.length+' / '+list.length+'</b> 对条件一致</div><div class="mrail">'+list.map(x=>'<button title="'+h(x.code+' '+(x.diff.length?'条件变化':pairDiff(x)||'未见变化'))+'" data-m="code" data-v="'+h(x.code)+'" class="'+(x.diff.length?'skip':pairDiff(x)?'diff':'')+'"></button>').join('')+'</div>'+
      '<p>全名出现状态变化 '+n(changes,r=>pairDiff(r).includes('全名'))+' 对 · 引用有无变化 '+n(changes,r=>pairDiff(r).includes('引用'))+' 对 · 角色可比 '+valid.length+' 对</p>'+
      [...mismatch,...changes].slice(0,3).map(r=>button('code',r.qid+' · '+r.platform+'　'+(r.diff.length?'条件不同':pairDiff(r))+' ↗',r.code,'mjump')).join('')+
      '<small>橙色为观察变化，灰色为不可比。'+n(comparable,r=>r.search.includes('unconfirmed'))+' 对两轮均未确认检索，单次变化不能说明长期趋势。</small>':'<small>没有对应复测记录。</small>');
  }
  function overview(){
    const f=data,links=f.first.flatMap(r=>r.links),feedback=f.feedback,quality=f.quality;
    const domains=top(f.first.flatMap(r=>uniq(r.links.filter(x=>x.domain).map(l=>l.domain))));
    const peers=top(f.first.flatMap(r=>uniq(f.marks[r.code]?.role?.other||r.other)));
    const cover=f.choice.filter(x=>role(x)!=='待核');
    const lastMetrics=group(feedback.metric,x=>x.publication).map(([,items])=>items.slice().sort((a,b)=>a.date.localeCompare(b.date)).at(-1));
    const totals=(rows,key)=>rows.length&&rows.some(x=>x[key]!=null)?sum(rows,x=>x[key]):'—';
    return hero()+'<div class="mgrid"><div>'+heat()+box('信源分布','按域名覆盖首答数',bars(domains,'domain')+
      '<small>'+links.length+' 条地址 · '+uniq(links.map(x=>x.url)).length+' 个不同网址 · '+n(links,x=>x.bound)+' 条可定位引用。接口提供的定位信息可能不同，不能据此排名信源质量。</small>')+'</div><div>'+
      comparisons()+box('推荐与同答品牌','未点名选购',bars(top(f.choice.map(role)),'label')+
      '<small>角色可判定 '+cover.length+' / '+f.choice.length+' 份。'+(cover.length===f.choice.length&&cover.length?'明确推荐率 '+ratio(n(cover,x=>role(x)==='明确推荐'),cover.length)+'。':'仅展示已判读记录，不外推总体推荐率。')+'</small><h4>其他实体 · 已提取的首答</h4>'+bars(peers,'peer')+'<small>同答去重，出现不等于被推荐。</small>')+'</div></div>'+
      box('样本与业务记录','按快照时点汇总','<div class="mstats">'+[['首答 / 清单计划',f.first.length+' / '+(quality.expected||'—')],['采集尝试 / 失败',quality.attempts+' / '+quality.failed],['截断',quality.truncated],['关联用户记录',feedback.signal.length],['题库登记量',totals(feedback.bank,'count')],['AI 引荐到站',totals(feedback.site,'visits')],['内容发布',feedback.publish.length],['登记线索',totals(lastMetrics,'leads')]].map(([t,v])=>'<div>'+h(t)+'<b>'+h(v)+'</b></div>').join('')+
      '</div><small>线索按每个发布版本最近一期汇总，未登记以横线显示。失败包含重试前的尝试，不代表最终缺测。用户记录条数不能换算为市场热度。</small>');
  }

  function reading(x){
    const m=data.marks[x.code]||{};
    return Object.entries(m).map(([kind,v])=>'<div class="mreading">'+tag(names[kind])+tag(v.label,['待核','证据不足'].includes(v.label)?'amber':'mint')+
      (v.quote?'<blockquote>'+h(v.quote)+'</blockquote>':'')+'<p>'+h((v.label==='待核'?'未通过证据校验，以下为模型意见。':'')+v.note)+'</p>'+
      (v.other?.length?'<small>其他实体　'+h(v.other.join('、'))+'</small>':'')+
      (kind==='source'?'<div>对应引用　'+source(x.source)+'</div>'+(v.sourceQuote?'<blockquote>'+h(v.sourceQuote)+'</blockquote>':''):'')+'</div>').join('');
  }
  function source(link){
    return '<a href="'+h(link.url)+'" target="_blank" rel="noopener noreferrer">'+h(link.title||link.domain||link.url)+'</a> '+tag(link.domain||'网址')+(link.bound?tag('位置 '+(link.start+1),'mint'):tag('无定位'));
  }
  function evidence(x){
    return '<div class="mproof">'+tag(x.code)+tag(x.platform)+tag(labels[x.search]||x.search)+tag(x.full?'全名出现':'无全名')+
      '<small>'+stamp(x.at)+' · '+h(x.model)+' · '+h(x.provider)+'</small>'+reading(x)+
      (x.role?'<p>既有角色标注　'+h(x.role)+'　'+h(x.roleQuote)+'</p>':'')+
      '<details><summary>快照原文 · '+x.answer.length+' 字</summary><div class="mtext">'+h(x.answer)+'</div></details>'+
      (x.links.length?'<details><summary>随答地址 '+x.links.length+' 条 · 可定位 '+x.bound+' 条</summary>'+x.links.map(l=>'<p>'+source(l)+'</p>').join('')+'</details>':'')+'</div>';
  }
  const rules={
    all:()=>true,choice:x=>x.choice&&x.kind==='collect'&&!x.truncated,
    cited:x=>x.kind==='collect'&&x.bound&&!x.truncated,first:x=>x.kind==='collect',
    pair:x=>x.kind==='repeat',changed:x=>x.diff.length||pairDiff(x),
    role:x=>!!data.marks[x.code]?.role,claim:x=>!!data.marks[x.code]?.claim,
    source:x=>!!data.marks[x.code]?.source,review:x=>Object.values(data.marks[x.code]||{}).some(t=>t.label==='待核')
  };
  function list(){
    const rows=data.rows.filter(x=>rules[facets.type||'all'](x)&&
      (!facets.platform||facets.platform===x.platform)&&(!facets.topic||facets.topic===x.topic)&&
      (!facets.label||facets.label===role(x))&&(!facets.qid||facets.qid===x.qid)&&
      (!facets.code||facets.code===x.code)&&(!facets.domain||x.kind==='collect'&&!x.truncated&&x.links.some(l=>l.domain===facets.domain))&&
      (!facets.peer||x.kind==='collect'&&!x.truncated&&(data.marks[x.code]?.role?.other||x.other).includes(facets.peer))&&
      (!q||[x.question,x.code,x.qid,x.answer,x.topic,x.provider,...x.links.map(l=>l.domain)].join(' ').toLowerCase().includes(q.toLowerCase())));
    const holder=parent.querySelector('.mlist');
    holder.innerHTML='<div class="mhead"><b>'+rows.length+' 份记录</b><small>展开查看冻结原文及判读</small></div>'+
      rows.slice(offset,offset+10).map(x=>{
        const p=x.parent&&data.byId.get(x.parent),marks=data.marks[x.code];
        return '<details class="mitem" '+(x.code===opened||rows.length===1?'open':'')+'><summary><span><small>'+h(x.qid+'  /  '+x.code+'　'+x.platform+' · '+(x.kind==='collect'?'首答':'复测')+'　'+x.topic)+'</small><b>'+h(x.question)+'</b></span><span>'+
          (x.truncated?tag('截断','amber'):'')+(x.diff.length?tag('条件不同','amber'):pairDiff(x)?tag(pairDiff(x),'amber'):'')+
          (marks?.claim?tag(marks.claim.label):'')+(marks?.source?tag(marks.source.label):'')+
          (marks?.role||x.role?tag(role(x),role(x)==='待核'?'amber':'mint'):tag(x.full?'有全名':'无全名'))+'</span></summary>'+
          (x.diff.length?'<p>不计入配对变化 · '+h(x.diff.map(k=>({parent:'缺失首答',searchMode:'检索状态',provider:'服务入口',model:'模型',mode:'模式',question:'题面',qid:'题号',truncated:'截断',alternate:'备用通道'})[k]||k).join('、'))+'</p>':'')+
          (p?'<div class="msplit">'+evidence(p)+evidence(x)+'</div>':evidence(x))+'</details>';
      }).join('')+(!rows.length?'<p class="mempty">没有匹配的记录，试试更宽的条件。</p>':'')+
      '<div class="mhead">'+(offset?button('step','上一页','-10'):'')+'<small>'+(rows.length?offset+1:0)+' – '+Math.min(rows.length,offset+10)+' / '+rows.length+'</small>'+(rows.length>offset+10?button('step','下一页','10'):'')+'</div>';
  }
  function entries(){
    const choices=(a,text)=>[['',text],...uniq(a).map(x=>[x,x])];
    return '<section class="mbox"><div class="mtools">'+
      select('type','范围',[['all','全部记录'],['first','全部首答'],['choice','未点名选购'],['cited','带定位引用'],['pair','复测对照'],['changed','变化及条件差异'],['role','推荐判读'],['claim','业务说法'],['source','引用核验'],['review','判读待核']],facets.type)+
      select('platform','平台',choices(data.platforms,'所有平台'),facets.platform)+
      select('topic','主题',choices(data.rows.map(r=>r.topic),'所有主题'),facets.topic)+
      select('label','角色',choices(data.rows.map(role),'全部角色'),facets.label)+
      input('q','搜原文、问题、域名或编号',q)+button('reset','清空条件')+'</div>'+
      ['qid','domain','code','peer'].filter(x=>facets[x]).map(k=>tag(facets[k])).join('')+'<div class="mlist"></div></section>';
  }
  function panels(){
    const f=data,runs=f.runs||[];
    if(!runs.length&&!f.samples.length)return box('判读记录','本版只含程序统计','<p>未附加模型判读，仍可按问题、原文与引用查看样本。</p>');
    const list=Object.entries(names).map(([task,t])=>{
      const set=f.samples.filter(x=>f.marks[x.code][task]);
      return '<section class="mbox"><div class="mhead"><b>'+t+'</b><small>'+set.length+' / '+(f.summary.counts[task]||0)+' 份</small></div>'+
       top(set.map(x=>f.marks[x.code][task].label)).map(([text,a])=>'<div class="mstatrow">'+tag(text,text==='待核'||text==='证据不足'?'amber':'mint')+'<b>'+a.length+'</b></div>').join('')+
       (set.length?button('quick','查看判读证据 →',task):'<small>暂无判读</small>')+'</section>';
    }).join('');
    return '<div class="mthree">'+list+'</div>'+box('判读范围与用量',f.model,
      '<p>仅使用本次保存的问答和已有资料。'+Object.keys(names).map(t=>names[t]+' · '+({off:'关闭',sample:'抽看至多六份',choice:'未点名选购首答',all:'全部合格样本'})[f.modes[t]||'off']).join('　')+'。</p>'+
      '<p>实际已完成 '+n(runs,x=>x.state==='done')+' / '+runs.length+' 次 · 复用 '+f.summary.cached+' 项 · '+sum(runs,x=>x.tokens).toLocaleString()+' tokens · 接口累计 '+(sum(runs,x=>x.ms)/1000).toFixed(1)+' 秒</p>'+
      runs.filter(x=>x.state!=='done').map(x=>tag(names[x.task]+' · '+(x.error||x.state),'amber')).join('')+
      '<small>判读仅供回查。引用核验每份检查一个带位置的链接，优先已有正文。未保存原页片段时只能记为证据不足。角色校验未通过时保留待核。</small>')+
      box('业务说法摘录','以下为回答说法，尚需核实',f.samples.filter(x=>f.marks[x.code].claim).map(x=>'<div class="msaying">'+button('code',x.code+' ↗',x.code)+'<div>'+tag(f.marks[x.code].claim.label)+' '+h(x.question)+'<blockquote>'+h(f.marks[x.code].claim.quote||'无法提取连续原句')+'</blockquote></div></div>').join('')||'<small>本版没有业务判读。</small>');
  }
  function creation(){
    const online=stage().mode==='live';
    return '<section class="mbox mform"><div class="mhead"><b>保存当前数据的独立快照</b>'+button('edit','收起')+'</div>'+input('title','快照名称（可选）')+
      '<div class="mthree">'+Object.keys(names).map(k=>'<label>'+names[k]+select(k,names[k],online?[['off','关闭'],['sample','抽看至多 6 份'],['choice','未点名选购首答'],['all','全部合格记录']]:[['off','关闭']])+'</label>').join('')+'</div>'+
      '<small>默认仅保存现有数据，零模型调用。开启判读后按每批至多 6 份计次，排除截断及超过 6000 字的回答。抽看为定向选样，不外推总体。不会发起采集、抓页、复测或研究。</small><div class="mhead"><span class="mcost"></span>'+button('save','核算中','','mprimary')+'</div></section>';
  }
  const modes=()=>Object.fromEntries(Object.keys(names).map(k=>[k,find(k).value]));
  async function estimate(){
    const i=++epoch,btn=parent.querySelector('[data-m="save"]'),label=parent.querySelector('.mcost');
    btn.disabled=true;
    try{
      const {cost}=await read('estimate',modes());
      if(i!==epoch||!btn.isConnected)return;
      label.textContent=Object.keys(names).map(k=>names[k]+' '+cost.counts[k]+' 份').join('　')+'　缓存 '+cost.cached+' 项';
      const budget=stage().callLimit-stage().cells.filter(j=>j.attempt&&!j.local).length;
      btn.textContent=cost.calls>budget?'超出剩余 '+budget+' 次':'确认保存 · '+cost.calls+' 次调用';
      btn.dataset.v=String(cost.calls);
      btn.disabled=cost.calls>Math.min(budget,180);
    }catch(e){label.textContent=e.message}
  }
  function draw(){
    const f=data,s=stage();
    parent.innerHTML='<div class="mtoolbar"><div class="mtools">'+(offline?'<b>'+h(f.title)+'</b>':
      select('frame','选择快照',[['preview','当前数据 · 未保存'],...(s.frames||[]).map(x=>[x.id,x.title+' · '+stamp(x.at)+' / '+x.id.slice(-4)])],f.id))+'</div>'+
      (!offline&&!editing?button('edit','＋ 保存新快照','','mprimary'):'')+'</div>'+(editing?creation():'')+
      '<div class="mnav">'+['观测总览','记录与复测','判读证据'].map((x,i)=>button('tab',x,i,i===tab?'on':'')).join('')+'</div>'+
      (tab===0?overview():tab===1?entries():panels())+
      '<div class="mfoot">'+h(f.id==='preview'?'当前项目的已有记录，尚未保存。':'观测截至快照保存时点 · '+stamp(f.at)+'　'+f.id.slice(-8))+'　·　仅供回看，不会触发任何下游任务。</div>';
    if(tab===1)list();
    if(editing)estimate();
  }
  async function load(){
    const node=parent,i=++seq;
    node.innerHTML='<div class="mempty">正在读取快照…</div>';
    try{
      const result=await read(selected);
      if(i!==seq||!node.isConnected)return;
      data=result.frame;shape();draw();
    }catch(e){if(i===seq)node.textContent=e.message}
  }
  function mount(node,initial=0){
    parent=node;
    const s=stage(),latest=s.frames?.[0]?.id||'preview';
    if(owner!==s.id||last!==latest){owner=s.id;last=latest;selected=latest;editing=false;reset()}
    tab=initial;
    if(initial===1){reset();facets.type='pair'}
    else reset();
    node.onchange=e=>{
      const k=e.target.dataset.s;if(!k)return;
      if(k==='frame'){selected=e.target.value;editing=false;reset();load()}
      else if(names[k])estimate();
      else if(['type','topic','platform','label'].includes(k)){facets[k]=e.target.value;offset=0;list()}
    };
    node.oninput=e=>{if(e.target.dataset.s==='q'){q=e.target.value;offset=0;list()}};
    node.onkeydown=e=>{if(e.target.matches('g[data-m]')&&['Enter',' '].includes(e.key)){e.preventDefault();e.target.dispatchEvent(new MouseEvent('click',{bubbles:true}))}};
    node.onclick=async e=>{
      const b=e.target.closest('[data-m]');if(!b||!node.contains(b))return;
      const k=b.dataset.m,v=b.dataset.v;
      if(k==='save'){
        if(['queued','running','paused','unknown'].includes(stage().status)){node.querySelector('.mcost').textContent='请等当前任务完成后再保存。';return}
        const args={title:find('title').value,modes:modes(),calls:Number(v),confirmed:true};
        b.disabled=true;editing=false;
        try{await save(args)}catch(e){b.disabled=false;node.querySelector('.mcost').textContent=e.message}
        return;
      }
      if(k==='edit')editing=!editing;
      else if(k==='field')field=v;
      else if(k==='tab'){tab=Number(v);reset();editing=false}
      else if(k==='step'){offset+=Number(v);list();parent.scrollIntoView({block:'start'});return}
      else{
        reset();tab=1;editing=false;
        if(k==='quick')facets.type=v;
        if(k==='topic'){[facets.topic,facets.platform]=JSON.parse(v);facets.type='first'}
        if(['qid','domain','peer','label','code'].includes(k))facets[k]=v;
        if(k==='label')facets.type='choice';
        if(k==='code')opened=v;
      }
      draw();
      if(k!=='field')parent.scrollIntoView({block:'start'});
    };
    load();
  }
  return {mount};
};
