"""Check task coverage, execution boundaries and immutable agent records offline."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from .. import workspace as w, study
from ..agents import catalog, routes
from ..agents.contracts import Binding, compile_catalog
from ..research import research_agents
from ..reports import report_pipeline as pipe
from ..workbench import consult
from . import test_v6, test_question_skill


class Contracts(TestCase):
    def test_exact_coverage(self):
        # Independent of the new dispatch table, using existing module contracts.
        declared = {
            'commission': w.ps.planner.commission.JOBS, 'press': w.press.JOBS, 'board': w.board.JOBS,
            'source': w.source_study.JOBS, 'competition': w.competition.JOBS,
            'recall': w.recall.JOBS, 'demand': w.demand.JOBS, 'brand': w.br.JOBS,
            'monitor': (w.monitor.JOB,), 'methods': w.methods.JOBS, 'retrieval': w.vl.JOBS,
            'flow': set(w.rf.JOBS) - set(w.vl.JOBS), 'standard': w.standard.JOBS,
            'graphics': (w.graphics.JOB,), 'cover': (w.cover.JOB,), 'feature': w.feature.STEPS,
            'edition': w.ed.JOBS, 'lab': w.lab.TYPES, 'answer': w.OBS,
            'questions': ('qScope','generate','classify','qAudit','qReview'),
            'review': ('review',), 'discover': ('discover',), 'summary': ('report',),
            'signal': ('signal',), 'colors': ('recommendColors',), 'check': ('pageCheck',),
        }
        expected = {kind: key for key, kinds in declared.items() for kind in kinds}
        self.assertEqual(sum(map(len,declared.values())), len(expected))
        self.assertEqual({k:b.executor for k,b in routes.JOBS.items()}, expected)
        self.assertEqual(set(pipe.AGENTS), set(pipe.ROLES))
        self.assertEqual(w.qs.STEPS, ('scope','generate','classify','audit','review'))
        self.assertEqual(set(research_agents.ROLES), set(catalog.DIRECTIONS))
        self.assertEqual(consult.ROLES, ('证据复核','反例检查','需求分析','独立研判'))

    def test_immutable_and_validated(self):
        spec = routes.AGENTS['reports.design']
        task = routes.JOBS['geoArt']
        with self.assertRaises(FrozenInstanceError):
            spec.name = 'other'
        with self.assertRaises(TypeError):
            routes.JOBS['geoArt'] = task
        for specs, jobs in [([spec,spec], []), ([spec], [task,task]), ([], [task]),
                            ([replace(spec, output='')], []), ([spec], [replace(task,category='tool')]),
                            ([], [Binding('oops','flow',category='invalid')])]:
            with self.assertRaises(ValueError):
                compile_catalog(specs, jobs)
        self.assertNotEqual(spec.revision, replace(spec, version=2).revision)
        with self.assertRaisesRegex(ValueError,'未知任务'):
            w.execute({}, {'kind':'unknown','role':'design'}, {})

    def test_programs_and_observations_never_claim_agent_identity(self):
        for kind in ('collect','follow','repeat','geoProbe','labAsk','labReply','geoPrint',
                     'fieldPage','brandSearch','methodTest','geoVector','pressPrint'):
            log={}
            routes.begin(dict(kind=kind,role='editor'),log)
            self.assertNotIn('agent',log)
        self.assertEqual(routes.JOBS['geoPrint'].category, 'tool')
        self.assertEqual(routes.JOBS['collect'].category, 'observation')

    def test_registered_adapters_call_once_and_preserve_results(self):
        for kind, item in routes.JOBS.items():
            module = w._MODEL_HANDLERS.get(item.executor) or w._WORKSPACE_HANDLERS.get(item.executor)
            if not module:
                continue
            state, log, job = {}, {}, dict(kind=kind, role='spoof', model='frozen')
            with self.subTest(kind=kind), patch.object(module,'execute',return_value='ok') as execute:
                self.assertEqual(w.execute(state, job, log), 'ok')
                execute.assert_called_once_with(w.G if item.executor in w._MODEL_HANDLERS else w,
                                                state, job, log)
                self.assertEqual(log.get('agent',{}).get('id',''),item.role)
                self.assertNotIn('agent',job)

    def test_compound_research_is_one_request_per_stage(self):
        s, log = {}, {}
        job = dict(kind='geoAnalyse',keys=['behavior','evidence'],model='chosen')
        with patch.object(w.rf,'execute',return_value={}) as run:
            w.execute(s,job,log)
            run.assert_called_once()
        self.assertEqual([d['id'] for d in log['agent']['directions']],
                         ['direction.behavior','direction.evidence'])
        self.assertEqual(log['agentModel'],'chosen')
        self.assertEqual(job,dict(kind='geoAnalyse',keys=['behavior','evidence'],model='chosen'))

    def test_parallel_attempts_are_isolated(self):
        def run(kind):
            log={}
            routes.begin(dict(kind=kind),log)
            return log['agent']
        kinds=['geoRevise','geoCompare','geoTaste','geoProof']*10
        with ThreadPoolExecutor(max_workers=5) as pool:
            refs=list(pool.map(run,kinds))
        self.assertEqual([r['id'] for r in refs], (['reports.design']*2+['reports.review']*2)*10)
        refs[0]['version']=999
        self.assertNotEqual(refs[1]['version'],999)
        self.assertNotEqual(routes.identity('reports.design')['version'],999)

    def test_tool_intersection_never_expands_scope(self):
        def tools(*names):
            return [dict(function=dict(name=n)) for n in names]
        read=tools('list_md','read_md','unsupported')
        original=tools('consult_model','read_manual','research_status','plan_project')
        self.assertEqual(routes.chat_tools(read,[],[],[],[]),read[:2])
        self.assertEqual(routes.chat_tools(read,original[:1],original[1:2],original[2:],[]),
                         read[:2]+original)
        self.assertEqual(routes.chat_tools([],[],[],[],tools('content_draft')),tools('content_draft'))

    def test_identity_does_not_change_provider_input(self):
        g=SimpleNamespace(model_route=lambda m:dict(model='chosen',key='fixture',base='local'),
                          provider_post=Mock(return_value={'choices':[{'message':{'content':'{}'}}]}))
        logs=[{},{}]
        routes.begin(dict(kind='qScope',model='planned'),logs[1])
        for log in logs:
            study.ask(g,'qwen/mock','test',300,.2,log)
        self.assertEqual(*g.provider_post.call_args_list)
        self.assertEqual(logs[1]['agentModel'],'qwen/mock')
        self.assertEqual(logs[1]['agentPromptHash'],study.digest(g.provider_post.call_args.args[2]['messages']))
        self.assertNotIn('fixture',json.dumps(logs[1]['agent']))

    def test_export_is_repeatable_and_detached(self):
        data=routes.catalog_data()
        self.assertEqual(data,routes.catalog_data())
        data['agents'][0]['name']='modified'
        self.assertNotEqual(data,routes.catalog_data())
        self.assertEqual(len(routes.directory()),len(routes.AGENTS))
        for key in ('prompt','context','tools','memory'):
            self.assertFalse(any(key in row for row in routes.directory()))


class DurableIdentity(TestCase):
    setUp = test_v6.Project.setUp
    create = test_v6.Project.create
    read = test_v6.Project.read
    cmd = test_v6.Project.cmd
    start = test_v6.Project.start
    one = test_v6.Project.one

    def test_v6_skill_snapshot_and_budget(self):
        self.sid=self.p.name
        self.load=self.read
        self.cmd('questions',count=5,calls=7)
        state=test_question_skill.QuestionStudy.work(self)
        self.assertEqual(len(state['cells']),7)
        self.assertEqual([x['agent']['id'] for x in state['cells']],
                         ['questions.scope']+['questions.generate']*3+
                         ['questions.classify','questions.audit','questions.review'])
        view=w.view(self.p,'')['workspace']
        self.assertEqual(view['cells'][0]['agent'],state['cells'][0]['agent'])
        self.assertNotIn('prompts',view['questionSkill'])
        with w.db() as c:
            records=[json.loads(row[0]) for row in c.execute(
                'SELECT detail FROM attempts WHERE project_id=?',(self.sid,))]
        self.assertEqual(len(records),7)
        self.assertEqual({r['skillHash'] for r in records},{state['questionSkill']['hash']})

    def test_existing_answers_unchanged(self):
        self.one()
        s=self.read()
        self.assertEqual(len(s['answers']),1)
        self.assertNotIn('agent',s['cells'][0])
        self.assertNotIn('agent',next(iter(s['answers'].values())))
        self.assertEqual(len(self.sent),1)
