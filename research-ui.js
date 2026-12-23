window.GeoResearch=({stage,esc,card,tag,btn,note,opt,field,area,short,val,send,read,redraw,links})=>{
  const $=id=>document.getElementById('st-'+id);
  const vols={insight:'用户搜索洞察',strategy:'GEO 总体策略'};
  const menu=(id,label,items)=>'<label>'+esc(label)+'<select id="st-'+id+'">'+items+'</select></label>';
  const tick=(id,title,sub='')=>'<label class="iq-choice"><input id="st-'+id+'" type="checkbox" checked><span><b>'+esc(title)+'</b><small>'+esc(sub)+'</small></span></label>';
  const pick=(items,prefix)=>Object.keys(items).filter(k=>$(prefix+k)?.checked);
  const table=rows=>rows.length?'<div class="iq-scroll"><table>'+rows.map((row,i)=>'<tr>'+row.map(v=>i?'<td>'+esc(v)+'</td>':'<th>'+esc(v)+'</th>').join('')+'</tr>').join('')+'</table></div>':'';
  let selected='',owner='',origin='研究';
  const current=()=>stage().inquiry.runs.find(x=>x.id===selected)||stage().inquiry.runs[0];
  const sources=()=>Object.fromEntries(Object.values(stage().answers).map(a=>[a.code,a]));
  function cue(k){
    const info=stage().inquiry, mod=info?.modules[k];
    if(!info||!mod&&!['editions','books','compare','monitor','content','report'].includes(k))return '';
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
      return '<details class="iq-result"'+(i?'':' open')+'><summary>'+esc(f.name+'　'+f.title)+'</summary><p>'+esc(f.summary)+'</p>'+table(f.table)+note(f.limit)+
        (n?'<p><b>研究判断　</b>'+esc(n.finding)+'</p><p><b>反例与限制　</b>'+esc(n.counter)+'</p><p><b>验证建议　</b>'+esc(n.action)+'</p>'+note('引用　'+n.refs.join(' · ')):'')+
        (refs.length?'<details><summary>查原答 · '+refs.length+'</summary>'+refs.map(c=>btn('stdEvidence',c,false,ev[c].id)).join('')+'</details>':'')+
        (!r.stale&&first.length?'<details><summary>转为行动或监测计划</summary>'+menu('iqEv'+i,'选择首答',first.map(c=>opt(c,c+' '+short(ev[c].model)+' '+ev[c].question)).join(''))+
          area('iqTask'+i,'验证内容',n?.action||f.summary,2)+field('iqDate'+i,'安排日期','','date')+
          btn('geoAction','登记行动',false,i)+btn('geoPlan','加入单次监测',false,i)+'</details>':'')+'</details>';
    }).join('');
  }
  const depthMenu=id=>menu(id,'研判范围',opt('joint','联合研判 · 共享索引和取证，合计 2 次')+opt('deep','分方向深研 · 每个方向独立取证和分析，各 2 次'));
  function coverage(c){
    if(!c)return '';
    const names=stage().inquiry.modules;
    const labels={topic:'主题',kind:'类型',platform:'平台',named:'点名',literal:'全名出现'};
    const misses=Object.entries(c.missing).filter(([_,v])=>v.length).map(([k,v])=>labels[k]+' '+v.join('、')).join(' · ');
    const title=(c.keys?.map(k=>names[k][0]).join(' / ')||'总编复查');
    return '<details><summary>'+esc(title+' · 索引 '+c.indexed+' 份，节选 '+c.seen+' 份，涉及 '+c.questions+' 道题')+'</summary>'+
      Object.values(c.hypotheses||{}).map(t=>note('待检验　'+t)).join('')+note(Object.entries(c.platforms).map(([k,n])=>k+' '+n+' 份').join(' · ')+'，实际节选 '+c.readingChars+' 字。索引不等于阅读全文。')+
      (c.shortened?note('预算内有 '+c.shortened+' 项查询只保留命中数。'):'')+note(misses?'节选没有覆盖的分组　'+misses:'节选覆盖了现有的主题、平台、首答或复测类型及点名条件。')+
      table([['本地取证','条件','命中','返回编号'],...c.queries.map(x=>[x.query.op,JSON.stringify(Object.fromEntries(Object.entries(x.query).filter(([k])=>k!=='op'))),x.error||x.total,[...(x.ids||[]),...(x.separate||[])].join('、')])])+'</details>';
  }
  function explorer(){
    const s=stage();
    return '<details class="st-card"><summary>查询全部回答 · 不调用模型</summary>'+
      field('iqTerm','包含任一词（用 | 分隔，最多六个，留空查全部）')+menu('iqField','检索字段',opt('body','回答')+opt('question','提问'))+
      menu('iqPlatform','平台',opt('','全部')+s.models.map(m=>opt(short(m),short(m))).join(''))+
      menu('iqKind','类型',opt('collect','首答')+opt('repeat','复测')+opt('follow','追问')+opt('probe','独立补问')+opt('lab','专项实验'))+
      menu('iqNamed','提问条件',opt('','全部')+opt(0,'未点名')+opt(1,'点名'))+
      btn('geoFind','查原文',true)+btn('geoCount','按平台和主题汇总')+'<div id="iq-results" aria-live="polite"></div></details>';
  }
  async function inspect(a,k){
    const el=document.getElementById('iq-results'),ev=sources();
    const where={kind:val('iqKind')};
    if(val('iqPlatform'))where.platform=val('iqPlatform');
    if(val('iqNamed'))where.named=Number(val('iqNamed'));
    const offset=Number(k)||0;
    const spec=['geoAgainst','geoPair'].includes(a)?{op:a==='geoPair'?'compare':'counterexamples',code:k,limit:12}:
      {op:a==='geoCount'?'aggregate':'filter',terms:val('iqTerm').split('|').map(x=>x.trim()).filter(Boolean),field:val('iqField'),where,group:['platform','topic'],limit:10,offset};
    const {result:r}=await read('evidence-query',spec);
    if(!el.isConnected)return;
    const rows=r.groups||r.rows,step=r.groups?40:10;
    el.innerHTML=note('命中 '+r.total+' 条。'+(r.groups?'明确推荐只统计可判定记录。':'原文节选，点击编号查看完整记录。'))+
      (r.groups?table([['平台','主题','总数','写出全名','可判定','明确推荐'],...rows.map(x=>[x.platform,x.topic,x.n,x.fullName,x.judged,x.recommended??'—'])]):
      rows.map(x=>'<p>'+(ev[x.code]?btn('stdEvidence',x.code,false,x.id):x.kind==='lab'?btn('geoLab',x.code,false,x.code):btn('geoExtra',x.code,false,x.id))+
        ' '+esc(x.platform+' · '+x.question)+' '+(['collect','repeat'].includes(x.kind)?btn('geoPair','同题',false,x.code)+btn('geoAgainst','找反例',false,x.code):'')+'</p>'+note(x.quote)).join(''))+
      (spec.where&&offset?btn(a,'上一页',false,Math.max(0,offset-step)):'')+
      (spec.where&&(r.groups?rows.length===40:r.total>offset+step)?btn(a,'下一页',false,offset+step):'');
  }
  function page(){
    const s=stage(),info=s.inquiry;
    if(!info)return note('请刷新页面以加载研究组件。');
    if(owner!==s.id){owner=s.id;if(!info.runs.some(r=>r.id===selected))selected='';}
    const r=current(),online=s.mode==='live',failed=s.cells.filter(x=>x.grant===s.taskId&&x.kind.startsWith('geo')&&x.state==='failed');
    const first=Object.values(s.answers).filter(x=>x.kind==='collect').length;
    if(!first)return card('先取得一组可追溯的首答',note('已有问句可直接采集。真实用户记录和企业资料可以后续补充。')+btn('tab','进入事实采集',true,'sample'));
    let h=failed.length?card('未完成 · '+failed.length+' 项',note([...new Set(failed.map(j=>j.error))].join(' · '))+note('标注保留已完成部分。重新运行只补缺项。成书失败时选择原研究与未完成的分册即可。')):'';
    h+=explorer();
    if(!['queued','running'].includes(s.status))for(const x of info.resume||[])h+=card('继续未完成的研究',note(x.at+' · '+(x.focus||x.keys.map(k=>info.modules[k][0]).join('、')))+btn('geoResume','仅继续未完成部分 · '+x.cost+' 次',false,x.run));
    h+=card('研究方向',note(first+' 份首答 · '+info.pending+' 份首答或复测可补标。按本次决策选方向，程序会先核算事实与样本范围。')+
      '<div class="iq-grid">'+Object.entries(info.modules).map(([k,[name,type,desc]])=>tick('iqK'+k,name+' · '+type,desc)).join('')+'</div>'+
      field('iqFocus','希望解决的问题（选填，供研判和写作使用）')+
      menu('iqMode','执行方式',opt('local','程序复算 · 不调用模型')+(online?opt('analyse','复算并研判 · 沿用已有标注')+opt('review','先补标，再复算并研判') :''))+
      (online?depthMenu('iqDepth'):'')+
      '<p id="iq-cost"  aria-live="polite"></p>'+btn('geoRun','运行研究',true));
    if(r){
      h+=card('研究成果　'+r.id.slice(-8),'<div class="iq-history">'+info.runs.map(x=>btn('geoVersion',x.at.slice(0,16).replace('T',' ')+' · '+x.keys.length+' 项 · '+(x.stale?'依据已变':x.model?short(x.model):'程序')+' · '+x.id.slice(-4),x.id===r.id,x.id)).join('')+'</div>'+
        note([r.focus,r.first+' 份首答，'+r.valid+' 份有可用角色，另有 '+r.repeat+' 份复测。',r.stale?'此版本仅供回看，原始记录按钮打开当前记录。请复算后再使用。':''].filter(Boolean).join('　'))+
        (r.coverage||[]).map(coverage).join('')+findings(r)+btn('geoCopy','沿用这组方向与问题'));
      if(!r.stale&&online){
        h+=card('从这版研究生成报告','<div class="iq-grid">'+Object.entries(vols).map(([k,t])=>tick('iqB'+k,t,r.costs[k]+' 次模型调用')).join('')+'</div>'+
          note((info.illustrate?'每册由总编先取证，再综合写作，另做一次视觉设计。':'当前样本使用程序图表，每册总编取证、综合写作各一次。')+'排版不调用模型，继续时复用已保存的步骤。')+btn('geoReport','生成报告',true));
      }
      h+=(s.readings||[]).filter(x=>x.research===r.id).map(x=>card(x.name,note(x.note)+coverage(x.coverage)+links(x))).join('');
      if(!r.stale){
        h+=card('证据缺口与定向补问',r.gaps.map(g=>'<p>'+tag(info.modules[g.key][0])+' '+esc(g.text)+' '+btn('tab','去核对',false,g.target)+'</p>').join('')+
          (online?'<details><summary>补问一次 · 独立于首答和复测</summary>'+note('只向所选平台发送下方问题。补问无法替代用户记录或企业事实。完成后重新运行研究，最近八条补问节选单列供研判。')+
          menu('iqOrigin','问题来自',['研究','效果监测','内容生产','交付中心'].map(x=>opt(x,x,x===origin)).join(''))+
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
    const depth=val('iqDepth')||'joint';
    return {keys,mode,depth,focus:val('iqFocus'),calls:mode==='local'?0:batches+(depth==='deep'?2*keys.length:2)};
  }
  function report(){
    const r=current(),books=pick(vols,'iqB');
    return {run:r.id,books,calls:books.reduce((sum,k)=>sum+r.costs[k],0)};
  }
  function preset(){
    const items=Object.entries(stage().inquiry.modules);
    return '<details id="iq-preset"><summary>调整研究方向和标注方式</summary>'+
      items.map(([k,[title]])=>tick('iqStd'+k,title)).join('')+
      menu('iqStdMode','角色标注',opt('review','按所选方向补标')+opt('analyse','只用已有标注，未标注时不判断推荐率'))+
      depthMenu('iqStdDepth')+field('iqStdFocus','研究问题（选填）')+note('采集、复测共 144 次，联合研判 2 次或分方向各 2 次，双册取证、写作与视觉设计共 6 次。补标最多 24 次。')+'</details>';
  }
  function launch(){
    const info=stage().inquiry,keys=pick(info.modules,'iqStd'),mode=val('iqStdMode');
    const needs=keys.some(k=>info.judgeKeys.includes(k))&&mode==='review';
    const depth=val('iqStdDepth')||'joint';
    return {keys,mode,depth,focus:val('iqStdFocus'),calls:150+(depth==='deep'?keys.length*2:2)+(needs?Math.ceil(144/info.batch):0)};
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
    const p=plan(),button=a=>panel.querySelector('[data-act="'+a+'"]');
    const n=p.depth==='deep'?2*p.keys.length:2;
    const remaining=stage().callLimit-stage().cells.filter(x=>!x.local&&(x.attempt||x.state==='queued')).length;
    document.getElementById('iq-cost').textContent=p.keys.length+' 个方向　'+(p.calls?'补标 '+(p.calls-n)+' 次，取证和分析 '+n+' 次。':'只计算已有记录。')+' 不自动补采或访问网页。当前委托剩余 '+Math.max(0,remaining)+' 次。';
    button('geoRun').textContent='运行研究 · '+p.calls+' 次';
    if(button('geoReport'))button('geoReport').textContent='生成报告 · '+report().calls+' 次';
  }
  async function act(a,k){
    if(a==='geoOpen'){
      origin=({monitor:'效果监测',compare:'效果监测',content:'内容生产',editions:'交付中心',books:'交付中心',report:'交付中心'})[k]||'研究';
      selected=stage().inquiry.runs.find(r=>!r.stale&&(!stage().inquiry.modules[k]||r.keys.includes(k)))?.id||'';
      redraw(true);
      if($('iqOrigin'))$('iqOrigin').value=origin;
      return;
    }
    if(['geoFind','geoCount','geoAgainst','geoPair'].includes(a))return inspect(a,k);
    if(a==='geoLab'){
      const el=document.getElementById('iq-results');
      const {result:r}=await read('evidence-query',{op:'read',code:k});
      const row=r.rows[0];
      el.innerHTML='<p>'+esc(row.question)+'</p><pre class="iq-raw">'+esc(row.quote)+'</pre>'+note('当前显示 '+row.quote.length+' / '+row.length+' 字。')+btn('tab','进入专项实验',false,'special');
      return;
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
    if(a==='geoReport'){
      const b=report();if(!b.books.length)throw Error('请选择报告');return send(a,b);
    }
    if(a==='geoProbe')return send(a,{run:r.id,origin:val('iqOrigin'),gap:Number(val('iqGap')),text:val('iqText'),model:val('iqModel'),calls:1});
    if(a==='geoPlan'||a==='geoAction'){
      const e=sources()[val('iqEv'+k)],date=val('iqDate'+k),text=val('iqTask'+k);
      if(!date||!text||!e)throw Error('请核对首答、日期和验证内容');
      const args=a==='geoPlan'?{kind:'plan',qid:e.qid,cadence:'单次'}:{kind:'action',answer:e.id};
      return send('record5',{...args,date,text:'研究 '+r.id.slice(-8)+' · '+e.code+'　'+text},a==='geoPlan'?'monitor':'strategy');
    }
  }
  return {page,act,update,cue,preset,launch};
};
