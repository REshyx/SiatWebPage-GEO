/* Public provider events only. A candidate and a citation can share a URL. */
window.GeoNative=(()=>{
  const e=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const providers={deepseek_server_tool:'DeepSeek',dashscope_responses_web_search:'千问', 'doubao_app.ai_search':'豆包助手',ark_web_search_options:'豆包原搜索'};
  const title=r=>(providers[r.provider]||r.model)+(r.provider==='dashscope_responses_web_search'?' · '+(r.observation?.thinking==='平台默认'?'平台默认':r.observation?.thinking==='关闭'?'轻量':r.observation?.effort||'历史'):'');
  const tag=t=>`<span class="no-tag">${e(t)}</span>`;
  const formal=x=>x.depth==='cited'&&x.via!=='text';
  const candidate=x=>!!x.retrieval?.length||x.depth==='retrieved'||x.candidate;
  function numbers(a){
    const ls=a.refs||a.sources5||[],o=a.observation||{};
    return {call:o.completed??Number(['native','ai_search'].includes(a.searchMode)),formal:ls.filter(formal).length,
      located:ls.filter(x=>formal(x)&&x.spans?.length).length,candidate:ls.filter(candidate).length,
      prefer:o.returnedPrefer?.length||a.queries?.some(q=>/\bprefer:/i.test(q))||0};
  }
  function panel(first){
    if(!first.length)return '';
    const groups=new Map();
    for(const a of first){
      const key=title(a);
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(numbers(a));
    }
    return `<section class="native-obs"><h3>原生检索记录 · ${first.length} 份首答</h3>
      <div class="no-grid">${[...groups].map(([key,ls])=>`<article><b>${e(key)}　${ls.length} 份</b>
      ${[['call','有轨迹'],['candidate','有候选'],['formal','有引用'],['located','有区间'],['prefer','含 prefer']].map(([k,t])=>{
        const n=ls.filter(x=>x[k]).length;
        return `<div class="no-row">${t}<i><b style="width:${100*n/ls.length}%"></b></i><strong>${n}</strong></div>`;
      }).join('')}</article>`).join('')}</div>
      <p>按首答覆盖计数。检索、引用与原文区间可以重叠。没有返回记录时，无法判断平台是否联网。${first.some(x=>!x.observation?.version)?'历史记录只显示当时留存的字段，未补造引用区间或检索候选。':''}</p></section>`;
  }
  function inspect(a){
    const o=a.observation||{},n=numbers(a),refs=a.refs||[],points=Array.from(a.answer||'');
    const by=(fn)=>refs.filter(fn);
    const sections=[['平台引用',by(formal)],['检索候选',by(candidate)],['正文网址',by(x=>x.via==='text'||x.textStart>=0)],
      ['其他来源',by(x=>!formal(x)&&!candidate(x)&&x.via!=='text')]];
    const trace=(a.trace||[]).map((t,i)=>{
      const qs=t.args?.queries||t.args?.query||[],list=Array.isArray(qs)?qs:[qs];
      return `<article><b>第 ${i+1} 步　${e(t.name)}</b> ${tag(t.ok?'完成':t.status||'未确认')}
        ${typeof t.args?.results==='number'?tag(t.args.results+' 条返回记录'):''}
        ${list.map(q=>`<p>${e(q).replace(/\bprefer:[A-Za-z0-9.-]+/gi,z=>'<mark>'+z+'</mark>')}</p>`).join('')||'<p>未返回检索词</p>'}</article>`;
    }).join('');
    return `<section class="native-obs">
      <h3>检索与引用　${e(title(a))}</h3>
      ${o.version?`<div class="no-banner">${tag(o.status)} ${tag(o.thinking==='平台默认'?'平台默认':o.thinking+'思考')}
      ${tag(o.unchanged?(a.kind==='follow'?'沿用追问上下文':'按原问发送'):'请求有附加内容')} ${tag((o.ms/1000).toFixed(1)+' 秒')}
      <p>请求模型 ${e(o.requestModel)}　返回模型 ${e(o.responseModel||'未提供')}　工具 ${e(o.tools.join('、'))}</p>
      <p>出站输入 prefer　${e(o.inputPrefer.join('、')||'无')}<br>服务端检索词新增 prefer　${e(o.providerPrefer.join('、')||'无')}</p>
      ${o.providerPrefer.length?'<p>指定域名首次见于平台返回的工具参数。仅凭接口无法区分模型生成与服务端策略。</p>':''}
      ${o.emptyCards||o.omitted?`<p>缺少网址的记录 ${o.emptyCards} 条，网址无效或超过容量的记录 ${o.omitted} 条。均未计入可用信源。</p>`:''}
      </div>`:'<p>历史回答未保存出站诊断，无法判定当时的请求指令来源。</p>'}
      <div class="no-kpi">${[['完成调用',n.call],['检索候选',n.candidate],['平台引用',n.formal],['完整区间',o.spans??'—']].map(([t,k])=>`<div>${t}<b>${e(k)}</b></div>`).join('')}</div>
      <p>候选和引用在单答内按完整 URL 去重，同一页面可同时出现。平台标注区间仅帮助定位，仍需核对网页是否支持说法。</p>
      <details ${o.providerPrefer?.length?'open':''}><summary>检索过程 · ${a.trace?.length||0} 步</summary>
      ${trace||'<p>未观察到检索步骤。</p>'}
      ${o.version?`<p>响应事件　${e(o.outputTypes.join('、'))}</p>
      <p>平台计次　${e(Object.entries(o.counts).map(([k,v])=>k+' = '+v).join('　')||'未提供')}<br>计次口径由各平台定义，与返回的调用步骤可能不同。</p>
      <small>请求输入摘要 SHA-256　${e(o.inputHash)}</small>`:''}</details>
      ${sections.filter(([,ls])=>ls.length).map(([t,ls])=>`<details ${t==='平台引用'?'open':''}><summary>${t} · ${ls.length} 条</summary>
        <div class="no-list">${ls.map(x=>`<article>
        ${/^https?:\/\//i.test(x.url)?`<a href="${e(x.url)}" target="_blank" rel="noopener noreferrer">${e(x.title||x.domain||x.url)} ↗</a>`:''}
        <small>　${e(x.domain)}</small>
        ${t==='平台引用'?(x.spans?.length?x.spans.map(([l,h])=>`<blockquote><small>区间 [${l}, ${h})</small>　${e(points.slice(l,h).join(''))}</blockquote>`).join(''):tag(x.start>=0?'仅有起点 '+x.start:'平台未提供位置')):''}
        ${t==='检索候选'?`<p>${e((x.retrieval||[]).map(([s,r])=>'第 '+s+' 步 · 第 '+r+' 项').join(' / '))}</p>${x.snippet?'<p>检索摘要　'+e(x.snippet)+'</p>':''}`:''}
        </article>`).join('')}</div></details>`).join('')}
      ${refs.length?'':'<p>没有返回可用链接。</p>'}</section>`;
  }
  return {inspect,panel,title};
})();
