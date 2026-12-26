"""Single dispatch table. Routing keys are server constants, never user tool names."""
from dataclasses import asdict
from types import MappingProxyType

from . import catalog
from .contracts import Binding, compile_catalog, reference


def bindings():
    for kind, (step, *_) in catalog.QUESTION_STEPS.items():
        yield Binding(kind, 'questions', 'questions.' + step)
    for kind, (role, *_) in catalog.REPORT_STEPS.items():
        if role == 'engine':
            yield Binding(kind, 'flow', category='tool')
        else:
            yield Binding(kind, 'flow', 'reports.' + role)
    for executor, role, kinds in (
        ('commission', 'desk.pairs', 'fieldPairs'),
        ('commission', 'capture.audit', 'fieldAudit'),
        ('commission', 'capture.rescue', 'fieldRole'),
        ('press', 'strategy.editor', 'pressPlan pressEdit'),
        ('press', 'strategy.writer', 'pressRead'),
        ('press', 'strategy.review', 'pressProof pressPolish'),
        ('board', 'research.board', 'boardRead'),
        ('board', 'research.strategy', 'strategyDesign'),
        ('source', 'research.source', 'sourceJudge'),
        ('competition', 'research.competition', 'competeRead'),
        ('recall', 'research.recall', 'recallRead recallExplain'),
        ('demand', 'research.demand', 'demandMap'),
        ('demand', 'research.demand_audit', 'demandAudit'),
        ('brand', 'research.brand', 'brandRead'),
        ('monitor', 'monitor.read', 'snapshotRead'),
        ('methods', 'research.method', 'methodDesign'),
        ('methods', 'research.assessor', 'methodJudge'),
        ('flow', 'research.judge', 'geoJudge'),
        ('flow', 'research.plan', 'geoPlan'),
        ('flow', 'research.analyse', 'geoAnalyse'),
        ('flow', 'research.synthesis', 'geoSynthesis'),
        ('standard', 'standard.questions', 'stdQuestions'),
        ('standard', 'standard.writer', 'stdChapter stdSynthesis'),
        ('standard', 'standard.audit', 'stdAudit'),
        ('standard', 'standard.design', 'stdDesign'),
        ('graphics', 'edition.graphics', 'edGraphics'),
        ('cover', 'edition.cover', 'edCover'),
        ('feature', 'feature.writer', 'edRead edDemand edCases edFinish'),
        ('edition', 'edition.editor', 'edPlan edWeave'),
        ('edition', 'edition.writer', 'edWrite edSection edRevise'),
        ('edition', 'edition.review', 'edReview'),
        ('lab', 'lab.vote', 'labVote'),
        ('lab', 'lab.verify', 'labVerify'),
        ('lab', 'lab.interpret', 'labMind labMarket'),
        ('lab', 'lab.next', 'labNext'),
        ('colors', 'design.colors', 'recommendColors'),
        ('discover', 'desk.discover', 'discover'),
        ('review', 'capture.review', 'review'),
        ('summary', 'publication.summary', 'report'),
    ):
        for kind in kinds.split():
            yield Binding(kind, executor, role)
    for executor, kinds in (
        ('commission', 'fieldPage'), ('press', 'pressPrint'), ('source', 'sourceRead'),
        ('competition', 'competePage'), ('brand', 'brandSearch brandPage'),
        ('methods', 'methodTest'), ('retrieval', 'geoIndex geoVector geoRerank'),
        ('standard', 'stdPublish'), ('lab', 'labPage'), ('check', 'pageCheck'), ('signal', 'signal'),
    ):
        for kind in kinds.split():
            yield Binding(kind, executor, category='tool')
    for executor, kinds in (('answer', 'collect follow repeat'), ('flow', 'geoProbe'), ('lab', 'labAsk labReply')):
        for kind in kinds.split():
            yield Binding(kind, executor, category='observation')


AGENTS, JOBS = compile_catalog(catalog.definitions(), bindings())
REFERENCES = MappingProxyType({k: MappingProxyType(reference(s)) for k, s in AGENTS.items()})


def identity(role):
    return dict(REFERENCES[role])


def research_max(kind):
    binding=JOBS.get(kind)
    role=binding.role if binding else ''
    return bool(role and (role.startswith('research.') or role in ('lab.interpret','lab.next','lab.verify')))


def begin(job, log):
    """Bind an attempt without changing the queued job, its grant or any signed input."""
    binding = JOBS.get(job['kind'])
    if binding is None:
        raise ValueError('未知任务')
    if binding.role:
        ref = identity(binding.role)
        if job.get('model'):
            log['agentModel'] = job['model']
        if job['kind'] in ('geoPlan', 'geoAnalyse', 'geoSynthesis'):
            ref['directions'] = [identity('direction.' + key) for key in job.get('keys', ())
                                 if key in catalog.DIRECTIONS]
        log['agent'] = ref
    return binding.executor


def chat_tools(reads, peers, manual, planner, creative):
    """Intersect registered capabilities with those enabled for this turn, preserving order."""
    allowed = AGENTS['desk.primary'].tools + (AGENTS['studio.draft'].tools if creative else ())
    return [t for group in (reads, peers, manual, planner, creative)
            for t in group if t['function']['name'] in allowed]


def catalog_data():
    """Export static definitions only. No prompts assembled from project data."""
    return dict(schema=1,
                agents=[dict(asdict(s), revision=REFERENCES[key]['revision'])
                        for key, s in AGENTS.items()],
                jobs=[asdict(b) for b in JOBS.values()])


def directory():
    """Minimal signed-in view. Raw prompts and tool configuration stay server-side."""
    return [dict(identity(k), output=s.output, evaluation=s.evaluation,
                 jobs=[b.kind for b in JOBS.values() if b.role == k])
            for k, s in AGENTS.items()]
