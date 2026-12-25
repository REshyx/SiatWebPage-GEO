/* Icons from lucide-static
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
window.Geo5=(()=>{
  'use strict';
  const $=id=>document.getElementById(id),desk=$('desk'),sub=$('sub5'),hist=document.querySelector('.g-history');
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const icons={"layout-grid":"  <rect width=\"7\" height=\"7\" x=\"3\" y=\"3\" rx=\"1\" />\n  <rect width=\"7\" height=\"7\" x=\"14\" y=\"3\" rx=\"1\" />\n  <rect width=\"7\" height=\"7\" x=\"14\" y=\"14\" rx=\"1\" />\n  <rect width=\"7\" height=\"7\" x=\"3\" y=\"14\" rx=\"1\" />","folder-open":"  <path d=\"m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2\" />","messages-square":"  <path d=\"M16 10a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 14.286V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z\" />\n  <path d=\"M20 9a2 2 0 0 1 2 2v10.286a.71.71 0 0 1-1.212.502l-2.202-2.202A2 2 0 0 0 17.172 19H10a2 2 0 0 1-2-2v-1\" />","scan-search":"  <path d=\"M3 7V5a2 2 0 0 1 2-2h2\" />\n  <path d=\"M17 3h2a2 2 0 0 1 2 2v2\" />\n  <path d=\"M21 17v2a2 2 0 0 1-2 2h-2\" />\n  <path d=\"M7 21H5a2 2 0 0 1-2-2v-2\" />\n  <circle cx=\"12\" cy=\"12\" r=\"3\" />\n  <path d=\"m16 16-1.9-1.9\" />","clapperboard":"  <path d=\"m12.296 3.464 3.02 3.956\" />\n  <path d=\"M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3z\" />\n  <path d=\"M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z\" />\n  <path d=\"m6.18 5.276 3.1 3.899\" />","chart-no-axes-combined":"  <path d=\"M12 16v5\" />\n  <path d=\"M16 14.639V21\" />\n  <path d=\"M20 10.656V21\" />\n  <path d=\"m22 3-8.646 8.646a.5.5 0 0 1-.708 0L9.354 8.354a.5.5 0 0 0-.707 0L2 15\" />\n  <path d=\"M4 18.463V21\" />\n  <path d=\"M8 14.656V21\" />","files":"  <path d=\"M15 2h-4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8\" />\n  <path d=\"M16.706 2.706A2.4 2.4 0 0 0 15 2v5a1 1 0 0 0 1 1h5a2.4 2.4 0 0 0-.706-1.706z\" />\n  <path d=\"M5 7a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h8a2 2 0 0 0 1.732-1\" />","flask-conical":"  <path d=\"M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2\" />\n  <path d=\"M6.453 15h11.094\" />\n  <path d=\"M8.5 2h7\" />","library-big":"  <rect width=\"8\" height=\"18\" x=\"3\" y=\"3\" rx=\"1\" />\n  <path d=\"M7 3v18\" />\n  <path d=\"M20.4 18.9c.2.5-.1 1.1-.6 1.3l-1.9.7c-.5.2-1.1-.1-1.3-.6L11.1 5.1c-.2-.5.1-1.1.6-1.3l1.9-.7c.5-.2 1.1.1 1.3.6Z\" />","settings":"  <path d=\"M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915\" />\n  <circle cx=\"12\" cy=\"12\" r=\"3\" />","panels-left-right":"  <rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\" />\n  <path d=\"M9 3v18\" />\n  <path d=\"M15 3v18\" />","circle-help":"  <circle cx=\"12\" cy=\"12\" r=\"10\" />\n  <path d=\"M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5\" />\n  <path d=\"M12 17h.01\" />","layers":"  <path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\" />\n  <path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\" />\n  <path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\" />","search":"  <path d=\"m21 21-4.34-4.34\" />\n  <circle cx=\"11\" cy=\"11\" r=\"8\" />","database":"  <ellipse cx=\"12\" cy=\"5\" rx=\"9\" ry=\"3\" />\n  <path d=\"M3 5v14a9 3 0 0 0 18 0V5\" />\n  <path d=\"M3 12a9 3 0 0 0 18 0\" />","git-fork":"  <circle cx=\"12\" cy=\"18\" r=\"3\" />\n  <circle cx=\"6\" cy=\"6\" r=\"3\" />\n  <circle cx=\"18\" cy=\"6\" r=\"3\" />\n  <path d=\"M18 9v2c0 .6-.4 1-1 1H7c-.6 0-1-.4-1-1V9\" />\n  <path d=\"M12 12v3\" />","sparkles":"  <path d=\"M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z\" />\n  <path d=\"M20 2v4\" />\n  <path d=\"M22 4h-4\" />\n  <circle cx=\"4\" cy=\"20\" r=\"2\" />","list-checks":"  <path d=\"M13 5h8\" />\n  <path d=\"M13 12h8\" />\n  <path d=\"M13 19h8\" />\n  <path d=\"m3 17 2 2 4-4\" />\n  <path d=\"m3 7 2 2 4-4\" />","file-text":"  <path d=\"M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z\" />\n  <path d=\"M14 2v5a1 1 0 0 0 1 1h5\" />\n  <path d=\"M10 9H8\" />\n  <path d=\"M16 13H8\" />\n  <path d=\"M16 17H8\" />","chart-column":"  <path d=\"M3 3v16a2 2 0 0 0 2 2h16\" />\n  <path d=\"M18 17V9\" />\n  <path d=\"M13 17V5\" />\n  <path d=\"M8 17v-3\" />","image":"  <rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\" ry=\"2\" />\n  <circle cx=\"9\" cy=\"9\" r=\"2\" />\n  <path d=\"m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21\" />","video":"  <path d=\"m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5\" />\n  <rect x=\"2\" y=\"6\" width=\"14\" height=\"12\" rx=\"2\" />","calendar":"  <path d=\"M8 2v3\" />\n  <path d=\"M16 2v3\" />\n  <rect x=\"3\" y=\"3\" width=\"18\" height=\"18\" rx=\"2\" />\n  <path d=\"M3 9h18\" />","clock":"  <circle cx=\"12\" cy=\"12\" r=\"10\" />\n  <path d=\"M12 6v6l4 2\" />","circle-check":"  <circle cx=\"12\" cy=\"12\" r=\"10\" />\n  <path d=\"m16 9-5.5 5.5L8 12\" />","clipboard-list":"  <rect width=\"8\" height=\"4\" x=\"8\" y=\"2\" rx=\"1\" ry=\"1\" />\n  <path d=\"M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2\" />\n  <path d=\"M12 11h4\" />\n  <path d=\"M12 16h4\" />\n  <path d=\"M8 11h.01\" />\n  <path d=\"M8 16h.01\" />","book-open":"  <path d=\"M12 5v16\" />\n  <path d=\"M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z\" />","panel-left-close":"  <rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\" />\n  <path d=\"M9 3v18\" />\n  <path d=\"m16 15-3-3 3-3\" />","message-square":"  <path d=\"M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z\" />","quote":"  <path d=\"M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z\" />\n  <path d=\"M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z\" />"};
  const icon=k=>'<svg class="ico5" viewBox="0 0 24 24" aria-hidden="true">'+icons[k]+'</svg>';
  const nav=[
    ['工作台','layout-grid',{chat:'AI 工作台',overview:'项目概览',plan:'任务记录',sessions:'研究会话'}],
    ['品牌与资料','folder-open',{scope:'品牌档案',docs:'项目资料',facts:'事实核验'}],
    ['提问与采集','messages-square',{pool:'问题仿真',sample:'事实采集',answer:'原始记录'}],
    ['GEO 研究','scan-search',{blackboard:'共享黑板',brand:'品牌研究',behavior:'提问洞察',recall:'AI 召回研究',roles:'竞争研究',evidence:'信源研究',special:'专项研究',strategy:'优化策略'}],
    ['内容生产','clapperboard',{library:'作品库',copy:'图文创作',image:'图片生成',video:'视频制作',assets:'素材与标杆'}],
    ['GEO 监测','chart-no-axes-combined',{monitor:'监测快照',compare:'复测对照'}],
    ['交付中心','files',{books:'报告库',editions:'报告编制',versions:'版本与审读'}],
    ['研究工具','flask-conical',{methods:'研究工具',log:'研究记录'}],
    ['行业研究','library-big',{team:'行业课题',add:'新建课题',libraryTeam:'行业库',leads:'商机与售前'}],
    ['项目管理','settings',{projects:'客户项目',members:'项目成员',accounts:'账号管理',manual:'操作手册'}]
  ];
  const titles=Object.assign({create:'品牌资料',inquiry:'组合研究',report:'提问洞察首报'},...nav.map(x=>x[2]));
  const keyOf=k=>({create:'scope',inquiry:'blackboard',report:'editions',content:'library',notes:'methods',cases:'methods'})[k]||k;
  const group=k=>k==='industry'?8:k==='admin'?9:Math.max(0,nav.findIndex(x=>keyOf(k) in x[2]));
  const labelFor=k=>k==='accounts'&&$('manage-accounts').hidden?'我的账号':titles[k];
  const more=$('more5'),buttons=(k,name,ico='')=>'<button type="button" data-go5="'+esc(k)+'">'+(ico?icon(ico):'')+'<span>'+esc(name||labelFor(k))+'</span></button>';
  const primary=(i,name)=>buttons(i===8?'industry':i===9?'admin':Object.keys(nav[i][2])[0],name||nav[i][0],nav[i][1]);
  let current='',s=null,api=null,project='',works=[],running=false;
  const items=k=>(s?.journal||[]).filter(r=>r.kind===k),answers=()=>Object.values(s?.answers||{}),first=()=>answers().filter(x=>x.kind==='collect');
  const judged=a=>a.reviewed&&!a.truncated&&!['待复核','主体待核'].includes(a.label);
  const pct=(n,d)=>d?Math.round(n*100/d)+'%':'—';
  const short=m=>({deepseek:'DeepSeek',ark:'豆包',qwen:'千问'})[m?.split('/')[0]]||m;
  const date=t=>new Date(t).toLocaleDateString('sv-SE',{timeZone:'Asia/Shanghai'});
  const row=h=>'<div class="r5">'+h+'</div>',note=h=>'<p class="n5">'+esc(h)+'</p>';
  const box=(title,h)=>'<section class="st-card box5"><h3>'+esc(title)+'</h3>'+h+'</section>';
  const to=(k,label)=>buttons(k,label);
  const subIcons={chat:'message-square',overview:'chart-column',plan:'clipboard-list',sessions:'clock',docs:'files',facts:'circle-check',
    sample:'database',answer:'file-text',blackboard:'panels-left-right',brand:'folder-open',behavior:'messages-square',recall:'sparkles',roles:'chart-column',
    evidence:'search',special:'flask-conical',strategy:'list-checks',inquiry:'layers',library:'layout-grid',copy:'file-text',image:'image',video:'video',assets:'library-big',
    compare:'git-fork',press:'file-text',standard:'book-open',editions:'clipboard-list',report:'messages-square',versions:'clock',log:'clock'};
  function taskPage(kind){
    if(['qReview','qScope','classify','generate','qAudit'].includes(kind))return 'pool';
    if(['review','repeat','follow'].includes(kind))return 'answer';
    if(['discover','signal'].includes(kind))return 'scope';
    if(['geoEditor','geoWrite','geoProof','geoArt','geoRevise','geoCompare','geoTaste','geoPrint'].includes(kind))return 'editions';
    const routes={press:'editions',std:'standard',lab:'special',ed:'editions',brand:'brand',demand:'behavior',recall:'recall',compete:'roles',source:'evidence',
      board:'blackboard',strategy:'strategy',snapshot:'monitor',geo:'inquiry',method:'methods',collect:'sample',report:'report'};
    return routes[Object.keys(routes).find(prefix=>kind.startsWith(prefix))]||'log';
  }
  function active(key){
    let k=keyOf(key);
    if(current===k)return;
    current=k;
    const i=group(k),[title,ico,children]=nav[i];
    desk.dataset.module=k;
    sub.querySelector('h2').innerHTML=esc(title)+'<button data-go5="fold" title="折叠二级菜单">'+icon('panel-left-close')+'</button>';
    sub.querySelector('nav').innerHTML=Object.entries(children).map(([id,n])=>buttons(id,n,subIcons[id]||ico)).join('');
    for(const el of desk.querySelectorAll('#panel-nav button,#quick-nav button,#sub5 nav button')){
      const v=el.dataset.go5,selected=el.closest('#sub5')?v===k:el.closest('#quick-nav')&&![0,2,3,4,6].includes(i)?v==='more':group(v)===i&&v!=='more';
      if(selected)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
    }
    hist.hidden=i!==0;
    sub.querySelector('[aria-current]')?.scrollIntoView({block:'nearest',inline:'nearest'});
  }
  function init(hooks){
    api=hooks;
    $('panel-nav').innerHTML=nav.map((n,i)=>(i===1||i===7?'<div class="nav-caption">'+(i===1?'项目空间':'知识与工具')+'</div>':'')+primary(i)).join('');
    sub.append(hist);
    $('quick-nav').innerHTML=primary(0)+primary(2,'提问与采集')+primary(3,'研究')+primary(4,'创作')+primary(6,'报告')+buttons('more','更多','layout-grid');
    $('nav-toggle').onclick=()=>go(matchMedia('(max-width:960px)').matches?'more':'fold');
    $('find5').innerHTML=icon('search')+'<span> 搜索　Ctrl K</span>';
    document.addEventListener('keydown',e=>{if(!desk.hidden&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!document.querySelector('dialog:modal')){e.preventDefault();go('find');}});
    let origin;
    document.querySelector('.stage-wrap').addEventListener('touchstart',e=>{
      origin=null;
      if(innerWidth>960||e.touches.length!==1||e.target.closest('input,textarea,button,select,video,canvas,table,[contenteditable]'))return;
      for(let el=e.target;el&&el!==desk;el=el.parentElement)if(el.scrollWidth>el.clientWidth+5&&/auto|scroll/.test(getComputedStyle(el).overflowX))return;
      origin=e.touches[0];
    },{passive:true});
    desk.addEventListener('touchend',e=>{
      if(!origin)return;
      let dx=origin.clientX-e.changedTouches[0].clientX,dy=origin.clientY-e.changedTouches[0].clientY;
      origin=null;
      const keys=Object.keys(nav[group(current)][2]),next=keys[keys.indexOf(current)+Math.sign(dx)];
      if(next&&Math.abs(dx)>65&&Math.abs(dx)>2*Math.abs(dy))go(next);
    });
    active('chat');
  }
  function modal(title,h){
    more.innerHTML='<header><b>'+esc(title)+'</b><button type="button" data-go5="close" aria-label="关闭">×</button></header><div class="inside5">'+h+'</div>';
    if(!more.open)more.showModal();
  }
  function search(){
    modal('搜索当前项目','<input id="search5" placeholder="搜题单、原文、引用、研究和成果"><div id="results5"></div>');
    const list=Object.entries(titles).map(([k])=>[k,labelFor(k),nav[group(k)][0]]).concat((s?.pool||[]).map(q=>['pool',q.id+' '+q.text,q.intent]),answers().map(a=>['ref:'+a.id,a.code+' '+a.question,short(a.model)]),api.files().map(x=>['docs',x,'资料']));
    const input=$('search5'),results=$('results5'),owner=s?.id;
    let timer,seq=0;
    const render=rows=>results.innerHTML=rows.slice(0,80).map(([k,t,g])=>buttons(k,g+'  /  '+t)).join('')||note('未找到匹配项');
    input.oninput=()=>{
      const id=++seq,q=input.value.toLowerCase().trim().slice(0,100);
      clearTimeout(timer);
      const local=list.filter(x=>x.join(' ').toLowerCase().includes(q));
      render(local);
      if(!q||!owner)return;
      timer=setTimeout(async()=>{
        const current=()=>seq===id&&owner===s?.id&&input.isConnected&&more.open;
        if(!current())return;
        try{
          const {items}=await api.find(q);
          if(current())render(items.concat(local.filter(x=>!items.some(y=>x[0]===y[0]&&x[0].startsWith('ref:')))));
        }catch(e){if(current())results.insertAdjacentHTML('beforeend',note('项目全文检索暂不可用'));}
      },200);
    };
    input.oninput();input.focus();
  }
  async function go(k){
    if(more.open)more.close();
    if(!k||k==='close')return;
    if(k==='create')k='scope';
    if(k==='standard')k='editions';
    if(k==='press')return Study.open('press');
    const directory=items=>'<div class="directory5">'+Object.keys(items).map(id=>buttons(id)).join('')+'</div>';
    if(k==='more')return modal('全部功能',nav.map(([t,i,c])=>'<h4>'+icon(i)+t+'</h4>'+directory(c)).join(''));
    if(k==='find')return search();
    if(k==='fold')return desk.classList.toggle('fold5');
    if(k==='sessions'){
      modal('研究会话','');more.querySelector('.inside5').append(hist);hist.hidden=false;
      more.onclose=()=>{if(more.open&&more.contains(hist))return;sub.append(hist);hist.hidden=group(current)!==0;more.onclose=null;};
      return;
    }
    if(k==='chat')return $('g-home').click();
    if(k==='overview')return GeoHome.overview();
    if(k==='manual')return $('manual').click();
    if(k==='projects')return $('btn-back').click();
    if(k==='industry'||k==='admin'){
      return modal(nav[group(k)][0],directory(nav[group(k)][2]));
    }
    if(k==='members')return GeoAccess.members(Study.project());
    if(k==='accounts')return $($('manage-accounts').hidden?'account-menu':'manage-accounts').click();
    if(group(k)===8)return GeoTeam5(k==='libraryTeam'?'library':k);
    if(k.startsWith('ref:'))return Study.open('ref:'+s.id+':answer:'+k.slice(4));
    if(k.startsWith('work:'))return Study.open('creation:'+k.slice(5));
    if(k==='form:brief'&&s)return Suite.run('brief');
    if(k==='form:fact'&&s)return Suite.run('fact');
    if(k.startsWith('form:'))return form(k.slice(5));
    if(k.startsWith('print:'))return printBrief(k.slice(6));
    if(k.startsWith('ask:')){
      const text=k.slice(4),input=$('input');
      Study.leave();
      if(!input.value.endsWith(text))input.value+=(input.value.trim()?'\n\n':'')+text;
      input.dispatchEvent(new Event('input',{bubbles:true}));input.focus();return;
    }
    if(group(k)===4)return api.studio(k);
    return Study.open(k);
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-go5]');
    if(b){e.preventDefault();go(b.dataset.go5).catch(err=>alert(err.message));}
    if(more.open&&e.target.closest('.chat-open,#btn-new-chat'))more.close();
  });
  function performance(){
    const base=first().filter(judged),yes=base.filter(a=>a.label!=='未提及'),best=base.filter(a=>a.label==='明确推荐');
    const metric=(name,n)=>'<div>'+name+'<strong>'+pct(n,base.length)+'</strong>'+n+' / '+base.length+'</div>';
    return '<div class="stats5">'+metric('品牌提及率',yes.length)+metric('明确推荐率',best.length)+'</div><h4>各平台提及率</h4>'+note('蓝色为明确推荐，绿色为其余提及')+(s?.models||[]).map(m=>{
      let n=base.filter(a=>a.model===m).length,y=yes.filter(a=>a.model===m).length,b=best.filter(a=>a.model===m).length;
      return '<div class="bar5"><span>'+esc(short(m))+'</span><i><b style="width:'+pct(b,n||1)+'"></b><em style="width:'+pct(y-b,n||1)+'"></em></i>'+pct(y,n)+'</div>';
    }).join('')+note('按可判定首答计算 · 已核 '+base.length+' / '+first().length+' 份');
  }
  function home(stage,name){
    const groupTasks=new Map();
    for(const r of stage?.cells||[]){groupTasks.delete(r.kind);groupTasks.set(r.kind,r);}
    const recent=[...groupTasks.values()].reverse().slice(0,5).map(r=>{
      const t=api.tasks[r.kind]||r.kind, dest=taskPage(r.kind);
      return row(buttons(dest,t,nav[group(dest)][1])+'<small>'+esc(api.status[r.state]||r.state)+'</small>');
    }).join('');
    const latest=stage?.reports?.at(-1);
    const report=latest?row(buttons('report','用户提问洞察首报','file-text')+'<small>'+date(latest.at)+'</small>'):'';
    return '<div class="dash5"><div class="links5">'+[['pool','问题仿真','messages-square'],['sample','事实采集','database'],['special','专项研究','scan-search'],['video','视频分镜','clapperboard'],['books','报告库','files'],['facts','事实核验','git-fork']].map(x=>buttons(...x)).join('')+'</div><div class="grid5">'+box('最近工作',(stage?'<div class="s-strip"><button data-six="history">样本与回放</button><button data-six="tasks">关联任务</button><button data-six="budget">预算</button></div>':'')+(report||recent?report+recent:note(stage?.goal||name))+(stage?to('log','全部记录 →'):to('create','建立第一份项目')))+box('品牌表现',performance()+to('roles','查看研究 →'))+'</div></div>';
  }
  const facts=()=>Object.values(Object.fromEntries(items('fact').map(x=>[x.name,x])));
  const choose=(k,title,rows)=>'<label>'+title+'<select name="'+k+'" '+(k==='counter'?'':'required')+'><option value="">请选择</option>'+rows.map(([id,n])=>'<option value="'+esc(id)+'">'+esc(n)+'</option>').join('')+'</select></label>';
  const reference=a=>to('ref:'+a.id,(a.code||a.qid)+' · '+short(a.model)+' · '+a.label);
  const label=a=>(a.code||a.qid)+' · '+short(a.model)+' · '+a.question;
  const forms={
    fact:['核验事实','name|事实名称 · 同名更新版本','text|事实内容','source|核验来源与日期'],
    signal:['登记用户证据','qid|关联候选题','source|来源与样本范围','text|用户原话或记录','priority|业务优先级|高,中,低'],
    audit:['核对事实','answer|原答','fact|核对项','result|核对结果|准确,有误,存疑,未覆盖','text|原文依据或缺失说明'],
    link:['归并信源','answer|原答','url|原答链接','origin|同源组 · 例如原发布机构和稿件名','text|支持或冲突的具体说法'],
    action:['制定优化动作','answer|目标原问','text|要补的证据、动作和验收标准','date|计划完成日期'],
    publish:['登记上线版本','answer|目标原问','work|关联作品','url|公开链接','date|上线日期','text|渠道与改动'],
    site:['登记站点观测','url|目标页面','date|观测日期','source|数据来源与口径','bots|爬虫访问次数','visits|AI 引荐到站次数'],
    metric:['登记创意表现','publication|上线版本','date|统计截至日','views|累计曝光','clicks|累计点击','leads|累计线索'],
    shot:['分镜核验','work|分镜脚本','scene|镜号，从 1 开始','fact|依据','text|画面、口播与字幕核对意见'],
    brief:['编制报告','period|类型|周报,月报,专项简报','name|客户问题','text|核心回答','answer|主要证据','counter|反例或例外（可选）','decision|决策、限制与下一步']
  };
  const destinations={fact:'facts',audit:'roles',signal:'behavior',site:'strategy',metric:'strategy',publish:'strategy',shot:'facts',brief:'books',action:'strategy',link:'evidence'};
  async function form(kind){
    if(!s)return Study.open('create');
    const owner=s.id,rev=s.rev;
    if(['publish','shot'].includes(kind))works=(await api.get('content')).items;
    if(owner!==s?.id)return;
    const inputs={qid:s.pool.map(x=>[x.id,x.id+' · '+x.text]),answer:answers().filter(x=>!['action','publish'].includes(kind)||x.kind==='collect').map(x=>[x.id,label(x)]),
      counter:answers().map(x=>[x.id,label(x)]),fact:facts().map(x=>[x.code,x.name+' · '+x.text]),work:works.filter(x=>kind!=='shot'||x.kind==='script').map(x=>[x.id,x.title+' · '+(x.scenes?.length?x.scenes.length+' 镜 · ':'')+x.version.slice(0,8)]),
      publication:items('publish').map(x=>[x.id,x.title+' · '+x.date])};
    if(kind==='plan')inputs.qid=inputs.qid.filter(([id])=>first().some(a=>a.qid===id));
    if(kind==='link'){inputs.url=[];inputs.answer=answers().filter(a=>a.sources5.length).map(x=>[x.id,label(x)]);}
    const [title,...spec]=forms[kind];
    const missing=spec.map(x=>x.split('|')[0]).find(k=>inputs[k]&&!inputs[k].length&&!['counter','url'].includes(k));
    if(missing){
      const [t,d]=({answer:['先采集原答，核对来源时需要带链接的回答','answer'],work:['请先保存作品或分镜脚本','copy'],fact:['先在品牌资料中登记核验事实','facts'],qid:kind==='plan'?['请先完成原题采集','sample']:['先生成候选题','pool'],publication:['先登记上线作品','form:publish']})[missing];
      return modal(title,note(t)+to(d,'前往处理 →'));
    }
    const html=spec.map(f=>{
      const [k,t,o]=f.split('|');
      if(o||inputs[k])return choose(k,t,o?o.split(',').map(v=>[v,v]):inputs[k]);
      const num=['scene','views','clicks','leads','visits','bots'].includes(k);
      return '<label>'+t+(['text','decision'].includes(k)?'<textarea name="'+k+'" rows="3" required maxlength="1600"></textarea>':'<input name="'+k+'" required maxlength="'+(k==='url'?1600:180)+'" '+(k==='date'?'type="date" value="'+date(Date.now())+'"':k==='url'?'type="url"':num?'type="number" min="0"':'')+'>')+'</label>';
    }).join('');
    modal(title,'<form id="form5">'+html+note(({brief:'保存时冻结项目内统计和原答快照。周报为近七天，月报为本月至今。',plan:'仅提醒，不自动调用付费接口。',fact:'同名修订会保留旧版本，并标出关联稿件。'})[kind]||'记录仅保存在当前项目。')+'<div role="alert"></div><button class="save5">'+(kind==='brief'?'定稿并存入报告库':'保存记录')+'</button></form>');
    const f=$('form5');
    if(kind==='brief'){
      const sync=()=>{const a=s.answers[f.elements.answer.value];f.elements.counter.replaceChildren(new Option('无',''),...answers().filter(v=>a&&a.id!==v.id&&v.question===a.question).map(v=>new Option(label(v),v.id)));};
      f.elements.answer.onchange=sync;sync();
    }
    if(kind==='link')f.elements.answer.onchange=()=>{f.elements.url.replaceChildren(...(s.answers[f.elements.answer.value]?.sources5||[]).map(x=>new Option(x.url,x.url)));};
    if(kind==='brief')f.elements.period.value='周报';
    f.onsubmit=async e=>{
      e.preventDefault();if(running)return;
      const data=Object.fromEntries(new FormData(f));
      if(owner!==s?.id||rev!==s.rev){f.querySelector('[role=alert]').textContent='项目有变更，请重新打开';return;}
      if(data.work)data.version=works.find(w=>w.id===data.work).version;
      running=true;
      try{
        const error=await api.record({kind,...data});
        if(error){f.querySelector('[role=alert]').textContent=error;return;}
        more.close();await go(destinations[kind]);
      }finally{running=false;}
    };
  }
  const add=(k,t)=>to('form:'+k,t||'＋ '+forms[k][0]);
  const briefHtml=r=>'<article class="paper5"><small>'+esc(s.brand+' / '+r.period+' · '+r.start+' 至 '+r.end)+'</small><h2>'+esc(r.name)+'</h2>'+GeoText.md(r.text)+'<h3>当期采集</h3><p>首答 '+r.total+' 份，已复核 '+r.reviewed+' 份。下列证据可跨期引用。</p>'+r.evidence.map((a,i)=>'<h3>'+(i?'反例':'证据')+' · '+esc(short(a.model))+'</h3><p>'+esc(a.question)+'</p><blockquote>'+GeoText.md(a.quote||a.label)+'</blockquote>'+note(date(a.at)+' / '+a.id)).join('')+'<h3>决策与限制</h3>'+GeoText.md(r.decision)+note('快照 '+r.seal)+'</article>';
  function printBrief(id){
    const r=items('brief').find(x=>x.id===id);
    modal(r.period,briefHtml(r)+buttons('close','关闭')+'<button id="pdf5">打印 / 另存 PDF</button>');
    $('pdf5').onclick=()=>window.print();
  }
  function bars(list){
    const counts=new Map();
    for(const key of list)counts.set(key,(counts.get(key)||0)+1);
    return [...counts].sort((a,b)=>b[1]-a[1]).map(([name,n])=>'<div class="bar5"><span>'+esc(name)+'</span><i><b style="width:'+pct(n,list.length)+'"></b></i>'+n+' · '+pct(n,list.length)+'</div>').join('');
  }
  function questionInsights(){
    const rows=s.pool.map(q=>({q,records:items('signal').filter(x=>x.qid===q.id)}))
      .filter(x=>x.records.length).sort((a,b)=>b.records.length-a.records.length);
    const context=[s.goal,s.region,s.brief].filter(Boolean).join(' · ');
    return box('提问洞察 · 业务与服务对象',
      (context?note(context.slice(0,420)):note('尚未登记业务背景。'))+
      note('从服务对象、业务场景和决策条件核对问题。推测的人群需结合用户原话验证。')+
      (rows.length?'<details open><summary>用户记录覆盖 '+rows.length+' / '+s.pool.length+' 道候选题</summary>'+
        rows.map(({q,records})=>row('<b>'+esc(q.text)+'</b>'+note([q.intent,q.task||q.phase,records.length+' 条记录','业务优先级 '+(records.at(-1).priority||'未设定')].filter(Boolean).join(' · '))+
          '<details><summary>来源与原话</summary>'+records.map(x=>note(x.source+' · '+x.text)).join('')+'</details>')).join('')+'</details>'+
        note('按关联记录条数排序。记录未按用户去重，跨来源样本量可能不同，不能据此推算市场搜索量。'):
        note('提问常见程度未知。请关联客服咨询、检索记录等用户证据。题单里的题量只说明研究覆盖。')));
  }
  function simulation(){
    const q=s.questionSkill,steps=[['需求推演',q?.scope],['独立出题',s.raw.length],['意图归纳',s.pool.length],['查漏补题',q?.audit],['选题复核',q?.review]];
    if(!s.pool.length&&!q)return '';
    const evidence=items('signal'),review=q?.review;
    const targets=(review?.checks||[]).map(c=>row('<b>'+esc(c.target)+'</b>'+note(c.why)+'<small>'+esc(c.ids.join('、')||'暂无候选')+'</small>')).join('');
    return box('问题仿真 · 推演依据','<div class="steps5">'+steps.filter((x,i)=>q||i===1||i===2).map(([k,on])=>'<span class="'+(on?'on':'')+'">'+(on?'✓ ':'○ ')+k+'</span>').join('')+'</div>'+bars(s.pool.map(x=>x.intent))+note('条形表示候选题占比，不代表市场需求或模型内部权重。')+(targets?'<details><summary>维度、入选依据与覆盖</summary>'+targets+'</details>':'')+'<details><summary>三方对照 · 模型顺位 / 用户证据 / 业务优先级</summary>'+s.pool.map(x=>{
      const hits=evidence.filter(y=>y.qid===x.id),rank=review?.priority.findIndex(y=>y.id===x.id)??-1;
      return row(esc(x.id+' · '+x.text)+note('模型 '+(rank>=0?'第 '+(rank+1)+' 位':'未排序')+' · 相关性 '+x.score+'/3 · 用户记录 '+hits.length+' · 优先级 '+(hits.at(-1)?.priority||'未设定'))+hits.map(y=>note(y.source+' · '+y.text)).join(''));
    }).join('')+'</details>'+add('signal'));
  }
  function pairs(){
    const ret=answers().filter(x=>x.kind==='repeat'),ok=ret.filter(a=>a.paired);
    const changes=s.labs.flatMap(l=>l.pairs||[]).filter(x=>!x.reason);
    return box('可比性检查 · '+ok.length+' / '+ret.length+' 组',note('限同题、同模型、同检索通道和状态。双方须已复核、主体明确且未截断。')+ret.map(a=>row(esc(a.question)+reference(s.answers[a.parent])+reference(a)+note(a.paired?'可比较':'条件不一致或待复核，已排除'))).join('')+(ok.length?note('同题角色变化 '+ok.filter(x=>x.label!==s.answers[x.parent].label).length+' / '+ok.length+' 组，可作为改写实验的波动参照。'):'')+(s.manifests.at(-1)?.standard?note('标准题单按预选重点题整组复测。'):first().map(a=>row(esc(a.question)+reference(a)+api.btn('round5','第 '+(ret.filter(r=>r.parent===a.id).length+1)+' 轮复测 · 1 次',false,a.id))).join(''))+note('专项条件对照 · 可比 '+changes.length+' 组，角色上升或下降 '+changes.filter(x=>['上升','下降'].includes(x.direction)).length+' 组。各实验条件不同，分开解释。')+to('special','进入改写对照实验'));
  }
  function factsPanel(){
    const all=items('fact'),retired=all.filter(x=>!facts().includes(x));
    return box('事实版本与变更影响',add('fact')+all.slice().reverse().map(x=>row('<b>'+esc(x.code+' · '+x.name)+'</b> '+(retired.includes(x)?'旧版':'当前')+GeoText.md(x.text)+note(x.source+' · '+date(x.at)))).join('')+'<div id="impact5">检查关联作品…</div>')+box('逐镜核验',add('shot')+items('shot').map(x=>row(to('work:'+x.work,x.title+' · 第 '+x.scene+' 镜')+note(x.fact+' · '+x.text)+note([x.snapshot.visual,x.snapshot.voiceover,x.snapshot.subtitle].filter(Boolean).join(' / ')))).join(''));
  }
  async function impact(){
    const el=$('impact5');if(!el)return;
    const db=await api.get('content');if(!el.isConnected)return;
    const stale=items('fact').filter(x=>!facts().includes(x)).map(x=>x.code),hits=[];
    for(const w of db.items){
      const shots=items('shot').filter(x=>x.work===w.id&&(stale.includes(x.fact)||x.version!==w.version));
      if(shots.length||w.refs?.some(x=>stale.includes(x.code))){
        const lines=shots.map(x=>'镜头 '+x.scene).join('、')||'正文或提示词';
        hits.push(row(to('work:'+w.id,w.title+' · '+lines)+to('ask:请根据当前核验事实，仅为《'+w.title+'》的'+lines+'提出修订。保留无关内容，列明依据并生成新草稿。原稿如下\n'+w.prompt.slice(0,3800),'交给 AI 修订')));
      }
    }
    for(const r of items('brief'))if(r.facts.some(x=>stale.includes(x)))hits.push(row(to('print:'+r.id,r.name+' · 事实版本已变化')));
    el.innerHTML=note('关联旧事实或版本变化，待复核 '+hits.length+' 项。原稿及定稿保留。')+hits.join('');
  }
  function page(k){
    const all=answers(),a=first(),list=(kind,fn)=>items(kind).reverse().map(x=>row(fn(x))).join('');
    if(k==='facts')return factsPanel();
    if(k==='behavior')return questionInsights()+simulation()+box('问题任务与决策阶段',bars(s.pool.map(x=>x.phase||'未归类'))+note('模拟问句 '+s.raw.length+' · 用户记录 '+items('signal').length+' · 公开联想 '+s.signals.reduce((n,r)=>n+r.items.length,0))+
      s.signals.map(x=>note(x.channel+' · '+(x.items.join('、')||x.error||'未返回'))).join('')+to('pool')+to('sample','查看采集范围'));
    if(k==='recall')return box('AI 召回 · 首答分布',performance()+bars(a.map(x=>x.label))+to('special','改写实验'))+pairs();
    if(k==='roles'){
      const audit=Object.values(Object.fromEntries(items('audit').filter(x=>facts().some(f=>f.code===x.fact)&&s.answers[x.answer].kind==='collect').map(x=>[x.answer+x.fact,x]))),covered=audit.filter(x=>x.result!=='未覆盖'),certain=covered.filter(x=>x.result!=='存疑');
      return box('品牌事实 · 按首答和事实逐项核对',add('audit')+note('已核对 '+audit.length+' / '+a.length*facts().length+' 项 · 覆盖 '+covered.length+' / '+audit.length+' · 准确 '+certain.filter(x=>x.result==='准确').length+' / '+certain.length+' 个可判定项')+
        list('audit',x=>reference(s.answers[x.answer])+esc(x.fact+' · '+x.result)+GeoText.md(x.text)))+box('随答出现的其他主体',bars(a.flatMap(x=>x.other||[]))+note('按已标注主体次数统计，不能推算市场份额。')+to('answer','核对原答'));
    }
    if(k==='strategy')return box('优化动作',add('action')+list('action',x=>reference(s.answers[x.answer])+note(x.date+' · '+x.text)))+
      box('站点与 AI 引荐',add('site')+list('site',x=>esc(x.date+' · '+x.url)+note(x.source+' · 爬虫访问 '+x.bots+' · AI 引荐到站 '+x.visits)))+
      box('上线记录与复测',add('publish')+add('metric')+list('publish',x=>{
        const metrics=items('metric').filter(r=>r.publication===x.id).sort((a,b)=>a.date.localeCompare(b.date)),r=metrics.at(-1),stamp=s.ledger?.filter(r=>r.op==='online'&&r.target===x.id).at(-1),launch=stamp&&Date.parse(stamp.time+':00+08:00'),ret=all.filter(y=>y.paired&&y.parent===x.answer&&(stamp?stamp.status==='有效'&&date(y.at)<=stamp.end&&Date.parse(y.at)>=launch&&Date.parse(s.answers[x.answer].at)<launch:date(y.at)>x.date&&date(s.answers[x.answer].at)<x.date));
        return to('work:'+x.work,x.title+' · '+x.version.slice(0,8))+reference(s.answers[x.answer])+note(x.text+' · '+x.date)+'<a rel="noopener" target="_blank" href="'+esc(x.url)+'">查看上线页面 ↗</a>'+note(r?'截至 '+r.date+' · 曝光 '+r.views+' · 点击率 '+pct(r.clicks,r.views)+' · 线索 '+r.leads:'尚未登记创意数据')+note('GEO · 跨上线时间的可比复测 '+ret.length+' 组')+ret.map(reference).join('');
      })+to('compare','查看复测'));
    if(k==='evidence'){
      const urls=all.flatMap(x=>x.sources5),linked=items('link');
      return box('引用与独立证据',note('链接 '+urls.length+' 条 · 去重地址 '+new Set(urls.map(x=>x.url)).size+' 个 · 人工归并 '+new Set(linked.map(x=>x.origin)).size+' 组')+add('link')+list('link',x=>reference(s.answers[x.answer])+esc(x.origin)+note(x.text+' · '+x.url)))+
        box('逐答回查',all.map(r=>row(reference(r)+esc(r.question)+note('原答关联 '+r.refN+' 条 · 可定位 '+r.sources5.filter(x=>x.bound).length+' 条'))).join('')+to('special','专项核对原页'));
    }
    if(k==='versions'||k==='books'){
      const library=k==='books',press=new Set((s.press||[]).map(d=>d.report).filter(Boolean));
      const section=(name,body)=>body?box(name,body):'';
      const readings=(s.readings||[]).filter(r=>!library||!r.baseFor);
      const saved=r=>row(esc(r.name)+note(r.note)+api.links(r));
      const briefs=(s.ledger||[]).filter(x=>x.op==='brief').reverse().map(x=>
        row('<button type="button" data-six="print" data-id="'+esc(x.id)+'">'+esc(x.title)+'</button>'+note(x.start+' 至 '+x.end))).join('')+
        list('brief',x=>to('print:'+x.id,x.name+' · '+x.period)+note(x.start+' 至 '+x.end)+x.evidence.map(y=>reference(s.answers[y.id])).join(''));
      const general=r=>press.has(r.id)||r.standard==='GEO 总体策略报告';
      const insight=r=>['提问洞察报告','用户搜索洞察报告'].includes(r.standard);
      const contents=section('提问洞察报告',readings.filter(insight).map(saved).join(''))+
        section('GEO 总体策略报告',readings.filter(general).map(saved).join(''))+
        section('研究报告与专题长文',readings.filter(r=>!general(r)&&!insight(r)).map(saved).join(''))+
        section('综合报告',s.editions.map(e=>row(api.btn('ed5','第 '+e.number+' 版 · '+(e.spec.focus||'综合研究'),false,e.id)+
          note(e.changed?.length?'证据已变化':e.report?'已定稿':e.review?'已审读':'草稿')+(e.report?api.links(e.report):''))).join(''))+
        section('专项报告',s.labs.flatMap(l=>l.reports).map(r=>row(api.links(r))).join(''))+
        section('提问洞察首报',s.reports.map(r=>row(api.links(r)+note(r.stale?'证据已更新':'已定稿'))).join(''))+
        section('周报、月报与专项简报',briefs);
      return contents||box(library?'还没有报告':'还没有可审读的版本',note(library?'编制完成后，可在这里查看报告、简报和原始依据。':'已有的报告、证据快照与审读记录会出现在这里。')+(library?'':to('books','前往报告库')));
    }
    if(k==='docs')return '<div id="src-slot"></div>';
    return '';
  }
  function extra(k){
    if(k==='pool')return simulation();
    if(k==='books')return '<div class="delivery-start">'+
      [['editions','报告编制','提问洞察、GEO 总体策略与专项报告'],['form:brief','周报与简报','按时间范围汇总已选批次']].map(([id,name,desc])=>
        '<button type="button" data-go5="'+id+'">'+icon(subIcons[id]||'calendar')+'<span><b>'+name+'</b><small>'+desc+'</small></span></button>').join('')+'</div>';
    if(k==='sample'&&s.manifests.length>1)return '<details class="q-config"><summary>历史预演对照</summary>'+s.manifests.slice(-3).map(m=>row(esc((m.fill?'基准补缺':m.spread?'分散覆盖':'原顺位')+' · '+m.rows.length+' 道 / '+m.calls+' 次 · '+(m.coverage?'目标覆盖 '+m.coverage.filter(c=>c.selected.length).length+'/'+m.coverage.length:'')+' · '+m.rows.map(q=>q.id).join('、')))).join('')+'</details>';
    return '';
  }
  function batch(a){
    const j=s.cells.find(x=>x.id===a.id);
    return a.kind==='collect'?'首答 · 批次 '+((j?.batch||0)+1):a.kind==='repeat'?'复测':'追问';
  }
  function after(){
    impact().catch(e=>{if($('impact5'))$('impact5').textContent=e.message;});
  }
  return {go,init,active,taskPage,icon,home,titles,page,extra,after,draw(stage,id){if(s?.id!==stage?.id||project!==id)works=[];s=stage;project=id;}};
})();
