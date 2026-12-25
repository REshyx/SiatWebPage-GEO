// Render untrusted model output and source text without touching the original record.
window.GeoText=(()=>{
  'use strict';
  const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const tags=new Set('P BR HR H1 H2 H3 H4 H5 H6 BLOCKQUOTE UL OL LI STRONG B EM I DEL S PRE CODE A TABLE THEAD TBODY TR TH TD'.split(' '));
  const fallback=text=>escape(text).replace(/\r\n?|\n/g,'<br>');
  const url=value=>{
    try{
      if(!/^https?:\/\//i.test(value))return '';
      const link=new URL(value);
      return link.username||link.password?'':link.href;
    }catch{return '';}
  };
  function clean(html){
    // Template content is inert. Never mount images, raw HTML, forms, or application data attributes.
    const template=document.createElement('template');
    template.innerHTML=html;
    for(const el of template.content.querySelectorAll('*')){
      if(!tags.has(el.tagName)||el.namespaceURI!=='http://www.w3.org/1999/xhtml'){
        el.replaceWith(document.createTextNode(el.tagName==='IMG'?el.getAttribute('alt')||'':el.textContent));
        continue;
      }
      const href=el.getAttribute('href'),start=el.getAttribute('start'),align=el.getAttribute('align');
      for(const key of el.getAttributeNames())el.removeAttribute(key);
      if(el.tagName==='A'){
        const safe=url(href);
        if(!safe){el.replaceWith(...el.childNodes);continue;}
        el.href=safe;el.target='_blank';el.rel='noopener noreferrer';
      }
      if(el.tagName==='OL'&&/^\d{1,9}$/.test(start))el.setAttribute('start',start);
      if(['TD','TH'].includes(el.tagName)&&['left','center','right'].includes(align))el.setAttribute('align',align);
    }
    for(const table of template.content.querySelectorAll('table')){
      const wrap=document.createElement('div');
      wrap.className='md-table-scroll';wrap.tabIndex=0;
      wrap.setAttribute('role','region');wrap.setAttribute('aria-label','数据表格，可横向滚动');
      table.replaceWith(wrap);wrap.append(table);
    }
    return template.innerHTML;
  }
  function html(value){
    const text=String(value??'');
    if(!window.marked?.parse)return fallback(text);
    try{
      const renderer=new marked.Renderer();
      renderer.html=token=>/^<br\s*\/?>$/i.test(token.text.trim())?'<br>':escape(token.text);
      renderer.image=token=>{
        const href=url(token.href),caption=escape(token.text||'图片链接');
        return href?'<a href="'+escape(href)+'">'+caption+'</a>':caption;
      };
      renderer.checkbox=token=>token.checked?'☑ ':'☐ ';
      return clean(marked.parse(text,{async:false,gfm:true,breaks:true,renderer}));
    }catch{return fallback(text);}
  }
  const md=value=>'<div class="md geo-prose">'+html(value)+'</div>';
  function evidence(value){
    const src=String(value??'');
    return '<section class="geo-reader" data-original="'+escape(JSON.stringify(src))+'">'+
      '<div class="geo-read-tools"><div role="group" aria-label="显示方式">'+
      '<button type="button" data-read="view" aria-pressed="true">排版</button>'+
      '<button type="button" data-read="source" aria-pressed="false">原文</button></div>'+
      '<button type="button" data-read="copy" aria-live="polite">复制原文</button></div>'+
      '<div class="st-answer">'+md(src)+'<div class="geo-raw" hidden></div></div></section>';
  }
  document.addEventListener('click',async e=>{
    const b=e.target.closest('.geo-reader [data-read]');
    if(!b)return;
    const holder=b.closest('.geo-reader'),key=b.dataset.read;
    const raw=holder.querySelector('.geo-raw'),text=JSON.parse(holder.dataset.original);
    if(key==='copy'){
      try{
        await navigator.clipboard.writeText(text);
        b.textContent='已复制';
      }catch{
        holder.querySelector('[data-read=source]').click();
        const range=document.createRange();range.selectNodeContents(raw);
        const selected=window.getSelection();selected.removeAllRanges();selected.addRange(range);
        b.textContent='请手动复制';
      }
      setTimeout(()=>{b.textContent='复制原文';},2000);
      return;
    }
    const show=key==='source';
    if(show)raw.textContent=text;
    raw.hidden=!show;
    holder.querySelector('.geo-prose').hidden=show;
    for(const button of holder.querySelectorAll('[aria-pressed]'))button.setAttribute('aria-pressed',String(button===b));
  });
  return {html,md,evidence};
})();
