"""합성 두 편의 순서 및 인계 검증. 외부 호출과 실제 원고가 필요하지 않다."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v05 import after_d2, data, fingerprint, load, models, now, policy, put, stamp, tasks
from v10 import flow, sequence


class SequenceTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(models, 'HOME', root/'runs'))
        self.enterContext(patch.object(after_d2, 'T', root))
        self.enterContext(patch.object(after_d2, 'MEMORY', root/'memory'))
        self.jobs, self.plan, self.keys, self.sources = [], [], [], {}
        for work in ('BOOK-A', 'BOOK-B'):
            source = dict(source='B-001', rows=[dict(id=work+'-1', layer='본문', address='1.01', original='甲')])
            self.sources[work] = source
            self.plan.append(dict(work=work, cycle='C01', source_sha256=fingerprint(source)))
            self.keys.append(tasks.job(work, 'C01', 'D1'))
            self.jobs.extend(tasks.job(work, 'C01', stage) for stage in sequence.STAGES)

    def permit(self):
        req = tasks.request(self.jobs, '순서 확인', '합성 두 편', plan=self.plan)
        self.pid = pid = req['process']
        self.proof = tasks.approve(pid, dict(request_sha256=fingerprint(req), role='연구책임자',
            confirmed=True, response_id=pid, response='합성 시험', received_at=now(),
            values=dict(family='OpenAI', model='GPT-모의', version='1', effort='high', model_id='gpt-synthetic')))
        self.registered = {}
        self.enterContext(patch.object(models, 'current',
            side_effect=lambda key, required=True: self.registered.get(key['work'])))
        self.checked = self.enterContext(patch.object(models, 'linked'))
        self.replayed = self.enterContext(patch.object(flow, 'verify_d2',
            side_effect=lambda b: load(self.location(b['unit'])/'D1.json')))

    def location(self, work):
        return tasks.home(self.pid)/'isolation'/work/'C01'

    def ready(self, n, *, trial=False):
        item = self.plan[n]
        work = item['work']
        self.registered[work] = dict(evidence=self.proof)
        rid = work+'-1'
        src = self.sources[work]
        a = dict(unit=work, cycle='C01', stage='D1', source_sha256=item['source_sha256'],
                 source=src['source'], rows=[dict(src['rows'][0], ko='갑')], notes=[], **policy.current_binding())
        run = str(n+1)*32
        b = dict(a, stage='D2', parent=stamp(a), independent=dict(run=run))
        put(self.location(work)/'D1.json', a)
        put(self.location(work)/'read.json', dict(run=run))
        report = {'checked': True}
        memory = after_d2.save_memory(b, report)
        desk = after_d2.T/'review10'/work/'C01'
        flow.prepare(a, b, {rid: '전편'}, report, desk, trial=trial)
        return memory

    def turn(self, n):
        sequence.check_turn(self.pid, self.keys[n], self.plan[n]['source_sha256'])

    def test_plan(self):
        a, b = self.plan
        sequence.verify_plan(self.jobs, self.plan)
        for bad in ([], [a], [b, a], [a, a], [a, dict(b, source_sha256='미확인')], [a, dict(b, path='부속')]):
            self.assertRaises(ValueError, sequence.verify_plan, self.jobs, bad)
        self.assertRaises(ValueError, sequence.verify_plan, self.jobs[:-1], self.plan)

    def test_approval_source_and_order(self):
        self.permit()
        self.assertEqual(sequence.status(self.pid), dict(total=2, completed=0, next=dict(work='BOOK-A', cycle='C01')))
        self.turn(0)
        self.assertRaises(ValueError, self.turn, 1)
        self.assertRaises(ValueError, sequence.check_turn, self.pid, self.keys[0], '0'*64)
        self.ready(0)
        self.assertRaises(ValueError, self.turn, 0)
        self.checked.reset_mock()
        self.replayed.reset_mock()
        self.turn(1)
        self.assertEqual(self.checked.call_count, 2)
        self.replayed.assert_called_once()
        self.ready(1)
        self.assertEqual(sequence.status(self.pid), dict(total=2, completed=2, next=None))
        self.assertRaises(ValueError, self.turn, 1)

    def test_missing_approval(self):
        req = tasks.request(self.jobs, '순서 확인', '합성 두 편', plan=self.plan)
        self.pid = req['process']
        self.assertRaises(ValueError, self.turn, 0)
        self.assertRaises(ValueError, sequence.status, self.pid)

    def test_reject_failure_or_different_process(self):
        self.permit()
        self.registered['BOOK-A'] = dict(evidence=self.proof)
        self.assertRaisesRegex(ValueError, 'D3 준비 미완료', self.turn, 1)
        self.ready(0)
        self.registered['BOOK-A'] = dict(evidence=dict(self.proof, process='f'*32))
        self.assertRaisesRegex(ValueError, '다른 과정', self.turn, 1)

    def test_reject_trial_handoff(self):
        self.permit()
        self.ready(0, trial=True)
        self.assertRaises(ValueError, self.turn, 1)

    def test_reject_changed_run_or_memory(self):
        self.permit()
        memory = self.ready(0)
        record = self.location('BOOK-A')/'read.json'
        before = record.read_bytes()
        record.write_text('{"run":"changed"}')
        self.assertRaises(ValueError, self.turn, 1)
        record.write_bytes(before)
        (memory/after_d2.LEARN).write_text('{}')
        self.assertRaises(ValueError, self.turn, 1)

    def test_changed_plan_after_approval(self):
        self.permit()
        path = tasks.home(self.pid)/'request.json'
        self.plan.reverse()
        path.write_bytes(data(dict(load(path), plan=self.plan)))
        self.assertRaises(ValueError, self.turn, 1)


if __name__ == '__main__':
    unittest.main()
