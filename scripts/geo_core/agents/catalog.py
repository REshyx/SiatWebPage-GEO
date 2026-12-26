"""Authoritative role descriptions and bindings. No live data, provider keys or model calls."""
from types import MappingProxyType

from .contracts import AgentSpec

# These texts are used verbatim by research_agents and the workbench.
ROLES={
 'behavior':'结合业务范围与项目材料，说明哪类服务对象在什么场景遇到什么决策问题。按题号对照用户记录、任务、业务优先级和模拟覆盖。人群推断须标为假设。没有可比来源与样本分母时，将常见程度列为未知，不得用题单频次或模型重复作答代替用户需求。',
 'recall':'分开未点名选购、点名核实，检查同题跨模型差异。区分全名、提及、候选、明确推荐和不可判定。',
 'roles':'识别与品牌同题出现的替代对象、被比较的维度、事实误差和身份混淆。核对其他主体是否真的被建议。',
 'evidence':'追溯引用位置、来源集中与独立性，检查陈述和登记事实的关系。链接、原页可读和支持主张分开。',
 'special':'逐对检查首答和复测的条件、角色与来源，联系已有实验，区分问法效应和自然变化。条件不一致只能描述。',
 'strategy':'把已观察的障碍和可能原因分开，找可反驳假设，设计可落地的内容试点、业务验收与停止条件。'
}
EDITORS={'insight':'解释跨平台和跨情境的用户选择差异，提出最有解释力的假设并主动寻找推翻它的证据。',
         'strategy':'检验不同研究方向的矛盾，按证据强弱安排优先级和可逆试验。说明为何先做、如何验收、何时放弃。'}


QUESTION_SKILL = 'question-research'
QUESTION_STEPS = MappingProxyType({
    'qScope': ('scope', '需求推演', '从项目材料推演客群、情境与需求', '需求假设、反例和权重', '目标数、权重与维度摘录'),
    'generate': ('generate', '独立出题', '按平台独立模拟首问', '原问列表', '条数、问句长度与来源'),
    'classify': ('classify', '归纳去重', '合并同义问法，保留成员与原句', '候选题池', '题号、成员与原问对应'),
    'qAudit': ('audit', '查漏补题', '查找未覆盖的需求条件', '补充候选与依据', '新增题与已知题的边界'),
    'qReview': ('review', '选题复核', '复核优先级、覆盖与排除建议', '保留、排除、优先与核查项', '只引用有效候选和目标'),
})
REPORT_STEPS = MappingProxyType({
    'geoEditor': ('editor', 'plan', ()),
    'geoWrite': ('content', 'text', ('plan',)),
    'geoArt': ('design', 'art', ('plan',)),
    'geoProof': ('review', 'proof', ('text', 'art')),
    'geoRevise': ('design', 'revision', ('art', 'text', 'proof')),
    'geoCompare': ('design', 'selection', ('art', 'text', 'proof', 'revision')),
    'geoTaste': ('review', 'visualVerdict', ('proof', 'art', 'text')),
    'geoPrint': ('engine', 'output', ('plan', 'proof', 'art', 'text')),
})
CONSULT = ('证据复核', '反例检查', '需求分析', '独立研判')
DIRECTIONS = dict(behavior='提问洞察', recall='召回', roles='竞争', evidence='信源', special='稳定性', strategy='策略')
READ = ('evidence_store',)
CHAT = ('list_md', 'read_md', 'fetch_url', 'web_search', 'consult_model', 'read_manual', 'research_status', 'plan_project')
DEFAULT = '项目默认研究模型'



def definitions():
    yield AgentSpec('desk.primary', '工作台顾问', '理解指令，调用获准工具并汇总意见',
                    'geo-api.system_prompt + consult.Desk.instruction + planner.INSTRUCTION',
                    '会话、授权资料和选定研究范围', '回复或待确认的计划', '工具参数、项目归属、预算另行确认',
                    '用户所选主模型', tools=CHAT, memory='当前会话与项目已保存的记录')
    yield AgentSpec('studio.draft', '内容创作', '在工作台生成有依据的作品草稿',
                    'studio.content.INSTRUCTION', '授权资料、观测与本轮检索',
                    '文案、分镜、图片或视频提示词', 'content.audit 与草稿字段校验，生成媒体另行确认',
                    '沿用工作台主模型', tools=('content_draft',))
    yield AgentSpec('sources.caption', '资料识图', '描述上传图片并转录图中文字',
                    'geo-api.VISION_PROMPT', '本次上传的单张图片', '图片描述与文字转录',
                    '文件类型、大小和非空识别结果', '已配置的视觉模型')
    for code, name in zip(('evidence', 'counter', 'demand', 'independent'), CONSULT):
        yield AgentSpec('consult.' + code, name, '仅分析转交的材料，向工作台返回独立意见',
                        'workbench.consult.review', '本次精简子任务', '中文意见',
                        '可选模型、单轮去重与次数限制', '获准协作模型')
    for step, name, duty, output, check in QUESTION_STEPS.values():
        yield AgentSpec('questions.' + step, name, duty, 'question-research/SKILL.md#' + step,
                        '项目简述及该阶段获准的题池与上游结果', output, check,
                        '题单指定模型或该步骤默认模型', (QUESTION_SKILL,),
                        memory='使用题池建立时冻结的技能版本')
    for key, name in DIRECTIONS.items():
        yield AgentSpec('direction.' + key, name + '研究员', ROLES[key],
                        'research.research_agents.make_plan / analyse',
                        '研究范围内的索引、取证结果与反例', '取证计划或带编号的研究意见',
                        '必需方向、证据编号和逐字引用', 'DeepSeek Flash · Thinking Max', tools=READ)
    yield AgentSpec('reports.editor', '总编', '确定分册主线、章节与取证计划',
                    'reports.report_pipeline.Editor + research.research_agents.make_plan',
                    '冻结研究与编制需求', '章节计划与检索要求', '章节齐全、顺序、目标和页数',
                    '创作模型或主笔', tools=READ)
    yield AgentSpec('reports.content', '内容', '据总编计划与证据撰稿',
                    'reports.research_book', '总编计划与授权证据', '分册正文和证据引用',
                    '章节完整性、原文与编号', '主笔模型', tools=READ)
    yield AgentSpec('reports.design', '设计', '设计封面和图表，看样、修订并比较版本',
                    'design.vector_plate + design.design_loop', '总编简述、观测和校样',
                    '图层方案、修订或选择', '几何边界、数据标记、校样比较',
                    '创作模型或主笔', tools=('vector_plate', 'generative', 'proof'))
    yield AgentSpec('reports.review', '审核', '审校正文并独立检查实际样张',
                    'reports.book_review + design.visual_review', '原文、文稿、设计或样张',
                    '审校意见与视觉评价', '证据原句、审读覆盖、视觉不可用时如实记录',
                    '审校模型或可用视觉模型', tools=('proof',))
    for key, name, duty, prompt, context, output, check in SPECIALISTS:
        yield AgentSpec(key, name, duty, prompt, context, output, check,
                        'DeepSeek Flash · Thinking Max' if key.startswith('research.') or key in ('lab.interpret','lab.next','lab.verify') else
                        DEFAULT if key in ('desk.discover', 'capture.review') else '任务或业务模块指定模型',
                        skills=EXTRA_SKILLS.get(key, ()), tools=EXTRA_TOOLS.get(key, ()))


EXTRA_SKILLS = {
    'edition.cover': ('report-cover',), 'edition.graphics': ('report-graphics',),
    'feature.writer': ('report-longform',), 'standard.questions': (QUESTION_SKILL,),
}
EXTRA_TOOLS = {
    'research.plan': READ, 'research.analyse': READ,
    'strategy.editor': READ, 'strategy.writer': READ, 'edition.cover': ('cover',),
    'edition.graphics': ('marks',),
}
# The prompt column locates the actual builder. Its output is still validated by that module.
SPECIALISTS = (
    ('research.plan', '研究取证', '为选定研究方向制定取证计划', 'research.research_agents.make_plan', '冻结范围与方向索引', '逐方向取证计划', '职责键、查询方法与证据编号'),
    ('research.synthesis', '综合研判', '对照各方向的原答依据，处理冲突并给出决策条件', 'research.research_agents.synthesize', '全部独立方向、原答节选与程序统计', '跨方向结论、反证与试验', '方向齐全、证据归属、可追溯性'),
    ('research.analyse', '方向研判', '按选定方向解读取证结果', 'research.research_agents.analyse', '取证计划与授权原答', '方向发现、反证和缺口', '引用范围和逐字核对'),
    ('desk.discover', '业务梳理', '梳理业务与材料', 'study.discover', '项目档案与材料', '业务简述与建议', '字段和材料边界'),
    ('desk.pairs', '对照设计', '设计只改一个条件的提问', 'workbench.commission.design', '题池和计划', '配对问题', '配对数量与单因素约束'),
    ('capture.review', '回答判读', '标注主体、提及与推荐', 'study.review', '待判读原答', '逐答判读', '题号、枚举与原句'),
    ('capture.audit', '原页核验', '核对主张和原页摘录', 'evidence.source_audit', '选定原答与可访问原页', '核验结果', '原页编号、原句与主体'),
    ('capture.rescue', '主体复核', '复核遗漏的实体角色', 'evidence.source_audit.rescue', '待核主体和原答', '角色修订', '引用范围与角色值'),
    ('research.judge', '组合判读', '补齐研究所需的判读', 'research.inquiry.judge', '选中原答', '研究标签', '对应编号与标签范围'),
    ('research.brand', '品牌调查', '区分品牌存在与外部证据', 'research.brand_research.analyse', '项目和公开线索', '发现及反证建议', '引用必须来自给定页面'),
    ('research.demand', '需求分析', '归纳用户目标和决策条件', 'research.demand', '原问与样本', '需求分组', '原问归属和覆盖'),
    ('research.demand_audit', '需求复核', '检查分组依据', 'research.demand', '原问和需求分组', '核查建议', '逐项依据与修订边界'),
    ('research.recall', '召回判读', '按问法区分提及与推荐', 'research.recall', '抽取的原答', '召回标签和解释', '可判定范围与引用'),
    ('research.competition', '竞争判读', '识别同题候选及其角色', 'research.competition.read', '同题原答和目标', '竞争者及角色', '名称与原文核对'),
    ('research.source', '信源核对', '核对来源与主张的关系', 'research.source_study.execute', '读取的原页与主张', '信源判断', '逐字摘录与链接归属'),
    ('research.board', '黑板研判', '解读所选研究版本', 'research.blackboard', '采用的上游版本', '研判意见', '来源版本及引用'),
    ('research.strategy', '优化策略', '提出可验证的优化动作', 'research.strategy.design', '采用研究与目标', '策略试点', '输入版本与验收要求'),
    ('research.method', '方法设计', '提出实验方法', 'research.methods.execute', '目标与反馈', '候选方法', '方法规范和适用范围'),
    ('research.assessor', '方法评判', '比较候选和原有方法', 'research.methods.role_result', '冻结实验包', '判读结果', '试用权限、输入摘要与盲评'),
    ('lab.vote', '专项盲评', '核对实验对象', 'research.specialist.vote', '实验原答', '独立判定', '编号和枚举'),
    ('lab.verify', '专项核验', '核验原页证据', 'research.specialist.verify', '已读取原页', '核验意见', '原页与摘录'),
    ('lab.interpret', '专项解读', '分析主题和替代选择', 'research.insights', '实验原答与判读', '主题或竞品', '按证据编号回查'),
    ('lab.next', '追问规划', '判断继续追问或停止', 'research.insights.next_step', '本轮实验路径', '追问决策', '轮次、重复问题和主体'),
    ('monitor.read', '监测判读', '按快照指定口径解读', 'monitor.PROMPTS', '冻结快照中的题位', '逐条标注', '编号覆盖与原句'),
    ('team.suggest', '行业选题', '提出可比较的行业问题', 'office.execute', '团队课题简述', '问题与核验理由', '团队预算及字段长度'),
    ('design.colors', '配色建议', '按品牌推荐配色', 'design.report_colors.recommend', '品牌档案', '配色提案', '颜色格式和锁定规则'),
    ('strategy.editor', '策略总编', '组织总体策略与取证', 'reports.strategy_press', '选定研究与快照', '计划或合稿', '选题覆盖和取证状态'),
    ('strategy.writer', '策略主笔', '撰写策略分章', 'reports.strategy_press.chapter', '分章证据', '正文', '章节引用和字段完整性'),
    ('strategy.review', '策略校审', '审校与修订策略章节', 'reports.strategy_editor', '章节和证据', '审校与润色', '原文核对和章节验收'),
    ('edition.editor', '综合报告编辑', '规划与合并章节', 'reports.edition', '冻结的报告材料', '目录或摘要', '章节键和锁定状态'),
    ('edition.writer', '综合报告主笔', '写作和定向修订', 'reports.edition.write', '章节与证据', '章节草稿', '章节编号、引用和范围'),
    ('edition.review', '综合报告审读', '主持独立审读', 'reports.edition.review', '版本与原答', '修订建议', '版本签名与章节范围'),
    ('edition.cover', '长文封面', '为已冻结长文设计封面', 'design.cover', '长文快照', '封面方案', '图层参数和观测数量'),
    ('edition.graphics', '长文图形', '为长文设计图形', 'design.graphics', '长文与数据', '图形方案', '标记和数据边界'),
    ('feature.writer', '研究长文', '研读、分章写作和通稿', 'reports.feature', '冻结材料及前序章节', '长文与修改意见', '证据版本与章节要求'),
    ('standard.questions', '标准拟题', '为兼容流程生成分组原问', 'workbench.director.propose', '业务简述', '分组题单', '主题和题量'),
    ('standard.writer', '标准报告编写', '撰写标准研究章节和综合结论', 'capture.standard', '标准题单与观测', '章节或综合结论', '标准流程的章节与取证要求'),
    ('standard.audit', '标准报告审读', '检查分章内容', 'workbench.director', '章节与原答', '分章校审', '原文与章节对应'),
    ('standard.design', '标准报告设计', '设计双册插画', 'design.artdesk', '分册简述', '图形指令', '绘图参数与原答标记'),
    ('publication.summary', '报告摘要', '在已有事实基础上写摘要', 'reports.publication.compose', '观测与统计', '摘要', '事实数字与快照边界'),
)
