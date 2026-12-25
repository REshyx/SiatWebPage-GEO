"""V3 offline contract checks. No project mutations or model calls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..evidence.observations import (AmbiguousObservation, inspect_projects, legacy_key,
                           new_observation_id, resolve_legacy)
from ..capture.planning import plan_batches


class ObservationTest(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id='same', platform=p, queryId='q1', query='demo',
                          model=p+'/demo', batchId='b', ok=True) for p in ('qwen', 'ark')]

    def test_old_id_never_chooses_first_silently(self):
        with self.assertRaises(AmbiguousObservation):
            resolve_legacy('proj', self.rows, 'same')
        self.assertEqual(resolve_legacy('proj', self.rows, 'same', 'ark')['model'], 'ark/demo')
        self.assertEqual(resolve_legacy('proj', self.rows[:1], 'same')['model'], 'qwen/demo')
        with self.assertRaises(KeyError):
            resolve_legacy('proj', self.rows, 'same', 'other')
        with self.assertRaises(AmbiguousObservation):
            resolve_legacy('proj', self.rows*2, 'same', 'ark')

    def test_keys(self):
        self.assertEqual(len({new_observation_id() for _ in range(500)}), 500)
        self.assertNotEqual(legacy_key('a','p','r'), legacy_key('b','p','r'))
        with self.assertRaises(ValueError):
            legacy_key('a','','r')

    def test_readonly_audit(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            p=root/'p'/'调研'
            p.mkdir(parents=True)
            def save(name, rows):
                (p/(name+'.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf8')
            for r in self.rows:
                folder=p/'answers'/r['platform']
                folder.mkdir(parents=True)
                (folder/'same.json').write_text(json.dumps(dict(r, answer='raw')),encoding='utf8')
            save('queries',[{'id':'q1'}])
            save('runs',self.rows)
            save('sources',[{'id':'same-s1','runId':'same','platform':'ark','queryId':'q1'}])
            save('recs',[{'platform':p+'/demo','runId':'same','queryId':'q1','supportedBy':['same-s1']}
                         for p in ('qwen','ark')])
            files={f:f.read_bytes() for f in root.rglob('*') if f.is_file()}
            result=inspect_projects(root)
            self.assertEqual(result['legacy_duplicates'],1)
            self.assertEqual(result['platform_duplicates'],0)
            self.assertEqual(result['unresolved_support'],1)
            self.assertEqual(result['alias_matches'],2)
            self.assertEqual(result['unresolved_links'],0)
            self.assertEqual(result['wrong_query_links'],0)
            self.assertEqual(result['bad_details'],0)
            self.assertEqual(files,{f:f.read_bytes() for f in root.rglob('*') if f.is_file()})
            save('runs',self.rows+[dict(self.rows[0],query='changed')])
            self.assertEqual(inspect_projects(root)['bad_details'],1)


class PlanTest(unittest.TestCase):
    ids=[f'q-{n}' for n in range(15)]
    models=['qwen','ark','deepseek']

    def plan(self, ids, models, **changes):
        kw=dict(known_queries=self.ids,allowed_models=self.models,max_runs=40,remaining_calls=45)
        return plan_batches(ids, models, **{**kw,**changes})

    def test_45_calls(self):
        batches=self.plan(self.ids,self.models)
        self.assertEqual([b.calls for b in batches],[39,6])
        self.assertEqual([q for b in batches for q in b.query_ids],self.ids)
        self.assertTrue(all(list(b.models)==self.models for b in batches))

    def test_unknown_empty_duplicate(self):
        for ids,models in [([],self.models),(self.ids,[]),(['bad'],self.models),
                           (self.ids,['bad']),(self.ids*2,self.models),(self.ids,self.models*2),
                           ('q-1',self.models)]:
            with self.subTest(ids=ids,models=models), self.assertRaises(ValueError):
                self.plan(ids,models)

    def test_limits(self):
        for kw in [dict(max_runs=2),dict(remaining_calls=44),dict(max_questions=0),dict(max_runs=True)]:
            with self.assertRaises(ValueError):
                self.plan(self.ids,self.models,**kw)
        self.assertEqual([b.calls for b in self.plan(self.ids,self.models,max_questions=5)],[15,15,15])


if __name__ == '__main__':
    unittest.main()
