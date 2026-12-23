(() => {
  "use strict";
  const chapters=window.Handbook;
  // Each guide points to a handbook chapter and optionally a navigation target, never a paid command.
  const pages={
    docs:[chapters.length-1,"项目资料","上传后先查看解析预览。在品牌档案里选择本次研究所用的文件，已开始执行的委托保留原快照。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    facts:[chapters.length-1,"核验品牌事实","输入名称、内容和来源。同名修订保留旧版，引用旧事实的图文、分镜、简报会列入复查。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    brand:[chapters.length-1,"品牌研究","先看已有首答和主体边界，再根据需要发起互联网存在位调查。","先核对检索词和外部访问上限。网址线索、正文命中、人工确认的自有页面分别统计。","选原答或页面保留意见。单列只影响研究对照，历史基线不变。","在发现中指定研究方向，再由人决定是否继续。"],
    inquiry:[chapters.length-1,"研究组合","选择需要回答的问题和方向，先复算已有记录。","联合研判共两次，分方向深研每个方向两次。补标只覆盖未处理的首答和复测。可查表格、反例、建议与原答。","补问单列，原始依据变化后须复算。","选择研究版本生成报告，或登记行动。"],
    behavior:[chapters.length-1,"提问洞察","结合业务和服务对象看用户在什么场景提问。用登记的原话核对常见问题，区分记录条数、业务优先级和模拟题量。","选择品牌依据，保存统计或用两次调用研究客群与缺口。可改判单题、登记分渠道原话，再勾选补题和平台，移交独立题单。到采集页确认后才发出原问。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    recall:[chapters.length-1,"AI 召回研究","按业务情境核查未点名选购、点名回答和排除题。候选与明确推荐分开，疑点需额外证据核定。","可选择品牌与提问版本。点矩阵看同题原答、摘录与复测。修订另存，验证题需移交后再确认采集。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    roles:[chapters.length-1,"竞争研究","分开看开放选购和点名比较，按人群和业务核对入选、首现与明确建议。","点选对手查看原句与同题回答。可补录、改判、归并名称或逐句核验网页，另存版本后按需交给组合研究。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    strategy:[chapters.length-1,"优化策略","选原问、登记动作和作品上线版本，再单独记录创意表现。跨上线日复测只展示可比结果。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    proof5:[chapters.length-1,"信源研究","按情境比较平台引用、检索候选和正文网址。点选域名回查原答，按同一原稿归并转载。","沿用竞争研究或独立选材。可排除指定域名的检索，核对页面摘录、修订判断，将版本带入组合研究。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    monitor:[chapters.length-1,"GEO 监测","保存已采回答的快照，按需选择实体、业务说法和引用判读。不会发起复测、研究或网页访问。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    compare:[chapters.length-1,"复测对照","对照快照内的首答、复测和检索条件。展开查看前后原文。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    books:[chapters.length-1,"报告库","查看首报、专项报告和综合报告。周报或月报可加入主证据、反例和决策，定稿后可打印。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    versions:[chapters.length-1,"版本与审读","核对冻结的证据和原文，进入对应报告版本审读。已交付的文件保持原样。","按页面上的记录入口操作，点击回答编号回查证据。","数据范围为当前委托。","查看项目概览或切换其他模块。"],
    lobby:[0,"从客户项目开始","把同一客户的研究集中管理。","选已有项目，或点「新建项目」填写名称。进入后核对顶部的研究对象。","项目可以有多份委托。委托是一项有明确对象和范围的研究。","先建立一份委托，再考虑是否需要正式采集。"],
    chat:[1,"让主模型协调研究","先把客户的疑问说清楚，再决定要查哪些证据。","试说“帮我做一份这个品牌的用户提问洞察报告”。核对研究计划，按需调整题量、公开联想和题单停点，授权后可离开页面。待核问题与报告审阅会回到任务卡。点输入框下的模型名可更换主模型。","一轮只有一个主模型答复。它可按需请其他模型核对，默认仅限轻量模型，最多 2 次，另计用量。协作意见不计入正式样本。","查看研究计划","plan"],
    plan:[1,"核对研究进度","判断已有资料和回答能否支撑客户关心的问题。","查看研究进展、待核事项和请求上限。点某一项回到对应分区。","请求次数记录调用量。顾问确认预算后才能按清单采集。","查看用量与记录","log"],
    create:[2,"建立研究委托","圈定要研究的对象和这次想解决的问题。","填品牌或服务名，再写明地域、用户需求和排除范围。资料可留空。点「建立委托」保存。","项目归集多次研究。每份委托有独立的问题、资料快照和证据。","保存后核对业务简述。建立委托不调用模型。"],
    scope:[2,"梳理业务与资料","让模型知道业务范围，把未知事项留给研究。","上传资料后核对解析预览，勾选并保存本次要用的资料。可直接写简述，或运行「开始业务发现」再修改。","项目资料是文件库。委托快照只保存选用文本，开始执行后固定。不要向提问模型透露具名竞品和预期结论。","确认简述后去「问题仿真」。"],
    pool:[3,"了解顾客可能怎么问","先模拟自然需求，再从问句中归纳意图。","确认每家题数，选择原版生成或提问研究。研究版多 3 次请求，可查看需求假设、复核依据和诊断题建议。点意图看题目，到原始题单核对问法和来源。","点名题包含目标品牌。未点名指未写目标品牌全名，仍可能有其他品牌提示。意图占比描述模拟样本，不能代表真实搜索量。","前往事实采集","sample"],
    sample:[4,"控制样本和采集成本","选出一组能比较、可回查的问题。","核对公开联想，排除偏题项，设置基准和诊断题数。先预演，核对题目和模型后再授权。","基准样本描述选定题库，诊断样本聚焦疑点。重合题只采一次。预演不发请求。","查看原始记录","answer"],
    answer:[5,"区分提及与推荐","看 AI 对品牌到底说了什么。","先评审，再点开回答核对原文、主体和检索轨迹。有疑问的标为待核。","首答是原问的第一次回答。提及只表示说到了它，明确推荐还要有针对需求的选择建议。追问与复测另计。","检查首报研究空白","report"],
    evidence:[5,"复核一份原答","确认文中的品牌、地点和服务对得上。","对照原文和引用，修改判断时保留连续摘录。需要时可单独授权追问或复测。","追问沿用回答里的信息。复测原样再问一次。网页被引用不表示它支持每个说法。","返回原始记录","answer"],
    special:[7,"追加专项研究","把首报留下的疑问变成可验证的问题。","新建专项，填品类、地域和企业期望。先预演清单，再核对盲审、复测和查页的总请求数。","专项沿用本委托的证据。只分析已有回答时，也要检查评审是否产生费用。","结果足够时整理报告","editions"],
    "special.find":[7,"复测与追问","检验同一问题换个时间再问是否一致。","先核实模型、原问、检索状态，再看前后回答和评审分歧。","同题复测强调条件可比。追问则继承了上文。","回查原答后决定是否需要更多样本。"],
    "special.mind":[7,"核对品牌定位","对照企业期望和回答实际表述。","先筛主体相符的回答，再查定位词及近义表达，按检索状态分组。","原词缺失无法直接证明顾客不认可该定位。","回到原答，核对例外。"],
    "special.market":[7,"看推荐与同行","找出与品牌一起出现、被建议选择的对象。","逐条核实商家名称、地域与业务，排除同名异业。","一家商家出现多次，可能来自同一份回答。线索数不等于回答数。","核对这些推荐依据的来源。"],
    "special.source":[7,"核对证据链","检验原页是否真的支持回答里的主张。","从具体说法追到引用和原页，核对主体、时间与适用条件。","地址页面可证明位置，未必证明服务可用。","标记支持程度，保留仍待核实的问题。"],
    "special.pair":[8,"单因素配对实验","检查只改一个条件时，建议方向是否改变。","先看模板和变量，再逐对核对两轮的可比性。","不可比的回答应单列。只在有效配对内看变化。","按可比对数和覆盖模型描述结论。"],
    "special.list":[5,"检查原答","核对专项中的每份观测。","点编号查看原文、评审和引用证据，记录分歧。","观测是一条实际回答，评审意见不增加回答数。","确认归属后再写入报告。"],
    "special.reports":[9,"交付专项结果","根据研究问题决定交付范围。","查看已有版本与证据是否变化，检查数据和引文。","单项报告聚焦一个问题，综合版可以合并多个方向。","整理综合报告","editions"],
    report:[6,"交付第一份提问洞察","回答用户如何问、品牌何时缺席或被误认。","先检查研究空白和实际分母。可选模型研判或仅用已有数据。","首报可以独立交付。数据版不追加模型请求，复用研判需依据没有变化。","有关键缺口时做专项","special"],
    editions:[9,"组织分阶段交付","把已核实的证据组织成客户能读懂的报告。","完整标准研究请进入采集清单，确认 40 道模拟题后生成洞察与策略双册。已有证据也可单独编制简报。","简报回答单个问题。综合诊断按证据决定章节和图表。生成时不会自动补采。","审阅每章的结论与局限，再冻结交付版。"],
    "editions.edit":[9,"审阅交付版本","逐章确认标题、数字与原文是否匹配。","点章节查看引用，按需编辑、锁定。预览全文，处理重要意见，确认后冻结。","冻结是保存可回查的版本，不会直接发给客户。","检查授权范围后再对外交付。"],
    "editions.history":[10,"看版本差异","区分新采集、复核修改与文字调整。","打开历史版本，对比改变过的章节和证据。要修改冻结版，请复制为新版。","同一份回答可被多份报告引用，分母不能相加。","确认报告版本和交付范围。"],
    "editions.more":[7,"复测与补证","只补会改变判断的证据。","核对原问与选页，分别检查请求上限并单独授权。","复测产生新回答。原页核验检查引用能否支持具体说法。","返回新建报告，勾选需要并入的批次。"],
    content:[11,"从资料到内容","填写产品和目标，按需追加镜头、节奏、叙事等要求。可从标杆拆解提取，也可自填。","在工作台发送要求后打开草稿卡，核对出处、画面和参数，按单项预估费用确认生成。","分镜可选三张参考图，逐镜确认首帧、可选尾帧和视频。本地抽帧免费，模型对照检查另行确认。简单成片可选配音和字幕。","回看报告与交付","editions"],
    methods:[11,"验证研究方法","检验新方法能否稳定解决重复发生的问题。","选择已有版本，或新建候选，核对权限和试验范围，比较基线与候选表现。","试用只在方法区执行，正式采集与报告配置保持不变。","检查评测集","cases"],
    "methods.notes":[11,"管理可复用经验","把可靠判断留给后续研究。","查看经验依据、适用范围和版本，确认后启用，失效时停用。","经验是按需检索的背景，不能代替本次证据。","查看方法库","methods"],
    "methods.cases":[11,"维护评测集","用已知答案的难例检查方法改动。","选择候选判例，核实原答和预期判断，仍有分歧的保留待核。","未确认的判例不能充当正确答案。","查看方法库","methods"],
    "methods.history":[11,"核对试验记录","看新方法在哪些问题上改进或退步。","展开结果，逐题对比原答、预期和基线。","一次答对不足以证明方法长期可靠。","回到方法库","methods"],
    log:[12,"核对运行与费用","检查正式研究的执行情况。","查看已发请求、失败项和操作记录。关页不会取消已派发的工作，结果未知先对账。","这里统计委托任务。对话中的模型协作见对应回复，费用以供应商账单为准。","查看研究计划","plan"],
    login:[11,"进入团队空间","团队任务与客户委托分别授权。","使用管理员签发的一次性登录码。若无权限，仍可单独使用项目研究。","团队会话限制可以访问的项目与操作。","核对登录身份后再进入团队工作。"],
    team:[11,"管理行业课题","跟踪独立于客户委托的行业研究。","核对研究对象、状态和授权，按需暂停、调整或创建新课题。","行业课题使用独立预算，不自动使用客户资料。","审核后再将公开依据收入行业库。"],
    add:[11,"拟定行业课题","明确行业、地域和希望检验的问题。","填入公开信息，确认研究范围和请求上限。","提案和执行授权相互独立。","回到行业课题检查状态。"],
    library:[11,"复用行业依据","为客户研究找到可以公开核查的背景。","检查对象、来源及适用范围，再挂接到有权限的委托。","同行结论不能直接推断为本品牌事实。","在项目中核对引用。"],
    leads:[11,"跟进商机","把研究发现与销售记录分别管理。","查看公开线索，记录进展，成交确认后检查交接内容。","销售备注不进入研究。系统不代为报价或联系客户。","核实授权后再创建委托。"],
    budget:[12,"管理团队授权","约束行业课题的成本和期限。","核对授权上限、可用余额和暂停状态。","预留额度和实际账单可能不同。","核对在途请求与费用后再调整。"]
  };

  const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const dlg=document.createElement('dialog');
  dlg.id='guide-reader';
  dlg.setAttribute('aria-labelledby','guide-label');
  document.body.append(dlg);
  let key='lobby';
  const lookup=k=>pages[k]||pages[k.split('.')[0]]||pages.chat;
  const button=(op,title,id='')=>'<button type="button" data-gd="'+op+'" data-id="'+esc(id)+'">'+esc(title)+'</button>';
  function layout(kind,title){
    dlg.className=kind;
    dlg.innerHTML='<header><strong id="guide-label">'+esc(title)+'</strong>'+button('close','关闭')+'</header><div class="guide-body"></div>';
    if(!dlg.open)dlg.showModal();
    dlg.querySelector('header button').focus({preventScroll:true});
    return dlg.querySelector('.guide-body');
  }
  function tip(){
    const [chapter,name,why,how,term,next,dest]=lookup(key);
    const s=window.Study?.progress();
    let target=dest,text=next;
    if(key==='chat'&&!s){target='create';text='建立第一份委托';}
    if(key==='scope'&&s?.brief){target='pool';text='查看问题仿真';}
    if(key==='pool'&&!s?.brief){target='scope';text='先确认业务简述';}
    if(key==='pool'&&s?.brief&&!s.pool){target='';text='先生成并检查题单，再去「采集与证据」。';}
    if(key==='sample'&&!s?.pool){target='pool';text='先准备候选题';}
    if(key==='sample'&&s?.pool&&!s.answers){target='';text='核对本轮清单，再决定是否启动采集。';}
    if(['answer','special','report','editions'].includes(key)&&!s?.answers){target='sample';text='先查看采集清单';}
    if(key==='content'&&!s?.delivered){target=s?'scope':'create';text='查看业务与资料';}
    const body=layout('guide-tip','本页指引');
    body.innerHTML='<h2>'+esc(name)+'</h2><p>'+esc(why)+'</p><h3>怎么操作</h3><p>'+esc(how)+'</p><h3>关键概念</h3><p>'+esc(term)+'</p><h3>下一步</h3>'+
      (target?button('go',text+' →',target):'<p>'+esc(text)+'</p>')+
      '<footer>'+button('read','阅读手册　'+chapters[chapter].title,chapter)+button('toc','全部章节')+'</footer>';
  }
  function toc(){
    const body=layout('guide-toc','使用手册');
    body.innerHTML='<input type="search" placeholder="搜索操作或概念，例如“未点名”" aria-label="搜索手册"><div class="guide-results"></div>';
    const input=body.querySelector('input');
    input.oninput=()=>{
      const query=input.value.trim().toLowerCase();
      body.querySelector('.guide-results').innerHTML=chapters.map((ch,i)=>{
        const all=ch.body.map(b=>b[1]).flat(3).join(' ');
        const offset=all.toLowerCase().indexOf(query);
        if(query&&!ch.title.toLowerCase().includes(query)&&offset<0)return '';
        const snippet=query&&offset>=0?'<small>'+esc(all.slice(Math.max(0,offset-15),offset+43))+'</small>':'';
        return '<button type="button" data-gd="read" data-id="'+i+'"><span>'+String(i).padStart(2,'0')+'</span><div>'+esc(ch.title)+snippet+'</div></button>';
      }).join('')||'<p>没有找到相关章节，试试“首答”“复测”或“报告”。</p>';
    };
    input.oninput();
  }
  function read(i){
    const ch=chapters[i];
    const body=layout('guide-chapter','使用手册');
    body.innerHTML='<nav>'+button('toc','目录与搜索')+(key!=='manual'?button('tip','本页指引'):'')+'</nav><article><small>'+(i?'第 '+i+' 章 / 共 '+(chapters.length-1)+' 章':'导读')+'</small><h2>'+esc(ch.title)+'</h2>'+
      ch.body.map(([type,v])=>type==='table'?'<table>'+v.map((r,j)=>'<tr>'+r.map(c=>j?'<td>'+esc(c)+'</td>':'<th>'+esc(c)+'</th>').join('')+'</tr>').join('')+'</table>':type==='h'?'<h3>'+esc(v)+'</h3>':'<p>'+esc(v)+'</p>').join('')+
      (i===0?'<a href="https://arxiv.org/abs/2311.09735" rel="noopener noreferrer" target="_blank">GEO 概念原始论文 ↗</a>':'')+'</article>'+
      '<footer>'+(i?button('read','← 上一章',i-1):'')+(i<chapters.length-1?button('read','下一章 →',i+1):button('toc','全部章节'))+'</footer>';
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-guide]');
    if(!b)return;
    key=b.dataset.guide;
    if(key==='manual'||key==='lobby')toc();else tip();
  });
  dlg.addEventListener('click',e=>{
    if(e.target===dlg){dlg.close();return;}
    const b=e.target.closest('[data-gd]');if(!b)return;
    const {gd,id}=b.dataset;
    if(gd==='close')dlg.close();
    if(gd==='go'){dlg.close();Study.open(id);}
    if(gd==='tip')tip();
    if(gd==='toc')toc();
    if(gd==='read')read(Number(id));
  });
  window.addEventListener('hashchange',()=>dlg.close());
  window.Guide={title:k=>lookup(k)[1],read(i){key='manual';read(i);}};
})();
