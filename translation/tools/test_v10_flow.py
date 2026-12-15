"""v0.10 사본에서 실제와 같은 기록 형식과 검증기를 사용한다. 네트워크·실제 회신 없음."""
import unittest
import tempfile
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from v05 import tasks, models, now, stamp, fingerprint, data, load, sha
from v10 import flow, cross, edit

WORK = 'UNIT-10'
RID = WORK+'-001'
CYCLE = 'C01'
NOTE = 'N01'


def fixture():
    row = dict(id=RID, address='1.01', original='念佛', ko='부처를 생각함', layer='본문', title='염불')
    note = dict(id=NOTE, kind='역주', segment=RID, source='근거 문헌', body='칭명으로 보기도 한다.',
                points=[dict(segment=RID, end=3, order=0, anchor='부처를', start=0, text_sha256=sha(row['ko']))])
    d1 = dict(unit=WORK, cycle=CYCLE, stage='D1', schema='v1', rule='0.10', rule_sha256='0'*64,
              source='B-001', rows=[row], notes=[note])
    d2 = dict(d1, stage='D2', parent=stamp(d1), pending={'source/'+RID:'문맥 재대조'})
    return d1, d2, {RID:'대조'}, {'checked':True}


def permit(*roles):
    ext = roles[0] in ('D3-A','D3-B')
    roles = [tasks.job(WORK, CYCLE, role) for role in roles]
    req = tasks.request(roles, '격리된 절차 시험', '모의 전편', 'Claude Code' if ext else 'Codex')
    info = dict(family='Anthropic' if ext else 'OpenAI', model='Claude-모의' if ext else 'GPT-모의',
                version='1', effort='시험')
    pid = req['process']
    tasks.approve(pid, dict(request_sha256=fingerprint(req), role='연구책임자', confirmed=True,
         response_id=pid, response='모의 확인', received_at=now(), values=info))
    return pid


class FlowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = patch.object(models, 'HOME', self.tmp/'isolated-runs')
        self.home.start()
        self.addCleanup(self.home.stop)
        self.desk = flow.prepare(*fixture(), desk=self.tmp/'desk', trial=True)
        self.a = permit('D3-A')
        self.b = permit('D3-B')
        self.main = permit('D3-C','D4-check','D4-consult','D5-check','D5-consult')
        self.basis = [dict(id='B1', segment=RID, ref='A-1', quote='念佛', counter='근거 대조',
                           reference='근거 문헌', external_allowed=True)]

    def grant(self, pid, ident, basis=None):
        form = flow.form(self.desk, process=pid, basis=basis)
        form['grant'].update(approved=True, rights_confirmed=True, currency='USD', cost_limit='2',
                            approval_id=ident, approved_at=now(), approval_basis='모의 승인',
                            sender='담당자', recipient='검토자', route='격리', rights='제공 허가',
                            retention='보존 없음', training='학습 없음')
        return form

    def receive(self, phase, complete=True):
        req = flow.replay(self.desk)['start']['request']
        msg = dict(phase=phase, request_sha256=fingerprint(req), complete=True, family='Anthropic',
                   model='Claude-모의', version='1', raw='모의 응답', time=now())
        if phase == 'read':
            msg.update(independent=True, reading={RID:dict(reading='염불', basis='문맥')})
        else:
            msg.update(coverage={RID:'지적 없음', NOTE:'지적 없음'}, items=[])
            if phase == 'A':
                msg['coverage'][RID] = '지적'
                msg['items'] = [dict(id='A-1', target=RID, address='1.01', zh='念', ko='생각함',
                       issue='독법', basis='문맥', alternative='염불함', uncertainty='두 독법', reference='원전')]
            else:
                msg.update(relation={'A-1':'유지'}, replies={'A-1':'추가 근거 확인'})
        raw = data(msg) if complete else b'{"truncated"'
        form = flow.form(self.desk, response=raw)
        form['execution'].update(status='complete' if complete else 'partial', reason='' if complete else '잘림',
               cost='1', started_at=msg['time'], ended_at=now(), provided=req['targets'],
               reviewed=req['targets'] if complete else [], flagged=[RID] if phase == 'A' else [])
        return form,raw

    def crosscheck(self):
        for phase, pid, basis in (('read',self.a,None),('A',self.a,None),('B',self.b,self.basis)):
            flow.submit(self.desk, self.grant(pid, phase, basis))
            form,raw = self.receive(phase)
            flow.submit(self.desk, form, raw)
        self.assertFalse((self.desk/'work').exists())
        form = self.main_form()
        form.update(source_checked=True, summary='검토')
        form['topics']['A-1'].update(argument='독법 A', counter='반론', evidence='전거', alternative='독법 B',
                                     impact='문맥', question='재심')
        flow.submit(self.desk, form)

    def main_form(self):
        form = flow.form(self.desk, process=self.main)
        form.update(cost='0', run_at=now())
        return form

    def human_form(self):
        form = self.main_form() if flow.replay(self.desk)['next'].endswith('-C') else flow.form(self.desk)
        human = form['human']
        human.update(name='모의 감수자', read_all=True, notes_checked=True, read_korean=True, source_checked=True)
        for key in ('reasons','note_sources'):
            human[key] = {k:'전거 재대조' for k in human[key]}
        return form

    def verify(self, meaning=False):
        form = self.main_form()
        form.update(read_all=True, source_checked=True, summary='전편 대조', independent=True,
                    meaning_changed=meaning, reopen='조건 재심' if meaning else '')
        for x in form['checks'].values():
            x.update(evidence='문맥', effect='어조')
        flow.submit(self.desk, form)

    def consult(self):
        state = flow.replay(self.desk)
        form = self.human_form()
        form.update(consulted=True, final_human=True, discussion='원문 대조', meaning_changed=False,
                    reopened_basis='영향 검토')
        record = edit.read(flow.manuscript(state), state['parent'], state['next'][:2])
        for x in form['decisions'].values():
            x.update(verdict='부분수용', accepted='독법', excluded='문체', unresolved='없음', reason='문맥', evidence='원전', final=edit.contents(record)[x['target']],
                     severity='일반', resolved=True, impact='문맥', dissent=False)
            if x['id'] == 'A-1':
                x.update(dissent=True, dissent_id=NOTE, dissent_basis='용례')
        for x in form['rechecked'].values():
            x.update(evidence='출전', effect='문장')
        return form

    def edit(self, stage, drift=False):
        p = flow.open_edit(self.desk)
        original = p.read_text()
        self.assertIn(stage+' 인간', original)
        self.assertNotIn('D3 이후', original)
        text = original.replace('생각함','생각한다') if stage == 'D4' else original.replace('생각한다','생각합니다')
        if stage == 'D5':
            text = text.replace('## 염불','## 염불의 의미').replace('칭명으로 보기도 한다.', '칭명으로 보기도 합니다.')
        p.write_text(text)
        flow.submit(self.desk, self.human_form())
        self.verify(drift)
        if not drift:
            flow.submit(self.desk, self.consult())
        return p

    def test_full(self):
        self.crosscheck()
        self.edit('D4')
        self.assertTrue(flow.issue(self.desk,'D4')['trial'])
        self.edit('D5')
        form = flow.form(self.desk)
        form.update(name='모의 책임자', confirmed=True, serious_resolved=True, checked_both=True)
        with self.assertRaises(ValueError):
            flow.submit(self.desk, form)
        for value in form['remaining'].values():
            value.update(decision='학술적 유보', basis='문헌 대조', reference='원전', impact='두 독법', reopen='신 자료')
        self.assertRaises(ValueError, flow.submit, self.desk, form)
        for value in form['remaining'].values():
            value.update(notice_id=NOTE)
        path = flow.submit(self.desk, form)
        out = flow.issue(self.desk, 'R1')
        self.assertEqual(out['record']['rows'], out['d5']['rows'])
        self.assertIn('생각합니다', out['record']['rows'][0]['ko'])
        self.assertIn('합니다', out['record']['notes'][0]['body'])
        self.assertIn('염불의 의미', (path/'읽기본.md').read_text())
        self.assertEqual(len(out['steps']), 9)
        self.assertEqual(out['evidence']['D5'], out['steps'][-1]['sha256'])
        self.assertTrue(any(x['dissent'] for x in out['decisions']))
        self.assertRaises(ValueError, flow.issue, self.desk, 'D5')
        self.assertRaises(ValueError, flow.issue, self.desk, 'R2')
        (path/'인계.json').write_text('{}')
        self.assertRaises(ValueError, flow.issue, self.desk,'R1')

    def test_failures(self):
        self.assertRaises(ValueError, flow.open_edit, self.desk)
        self.assertRaises(ValueError, self.grant, self.b, 'B')
        self.assertRaises(ValueError, self.grant, self.a, 'A', self.basis)
        start = self.grant(self.a,'선독1')
        blocked = deepcopy(start)
        blocked['grant']['rights_confirmed'] = False
        self.assertRaises(ValueError, flow.submit, self.desk, blocked)
        path = flow.submit(self.desk, start)
        self.assertNotIn('ko', load(path/'요청.json')['rows'][0])
        self.assertNotIn('생각함', (path/'요청.json').read_text())
        form,raw = self.receive('read', False)
        form['execution']['status'] = 'complete'
        self.assertRaises(ValueError, flow.submit, self.desk, form, raw)
        form['execution']['status'] = 'partial'
        flow.submit(self.desk, form, raw)
        self.assertRaises(ValueError, flow.submit, self.desk, self.grant(self.a,'선독1'))
        flow.submit(self.desk, self.grant(self.a,'선독2'))
        form,raw = self.receive('read')
        self.assertRaises(ValueError, flow.submit, self.desk, form, raw+b' ')
        flow.submit(self.desk, form, raw)
        flow.submit(self.desk, self.grant(self.a,'독립1'))
        form,raw = self.receive('A')
        for key, value in [('ko','없는 인용'), ('zh','法')]:
            wrong = raw.replace(('"' + key + '": "' + ('생각함' if key == 'ko' else '念')+'"').encode(),
                                ('"'+key+'": "'+value+'"').encode())
            bad = deepcopy(form)
            bad['execution']['response_sha256'] = sha(wrong)
            self.assertRaises(ValueError, flow.submit, self.desk, bad, wrong)
        flow.submit(self.desk, form, raw)
        self.assertRaises(ValueError, self.grant, self.a,'B',self.basis)

    def test_signature(self):
        self.crosscheck()
        p = flow.open_edit(self.desk)
        form = self.human_form()
        form['human']['read_all'] = False
        self.assertRaises(ValueError, flow.submit, self.desk, form)
        form['human']['read_all'] = True
        original = p.read_text()
        p.write_text(original.replace('念佛','念仏'))
        self.assertRaises(ValueError, flow.submit, self.desk, form)
        p.write_text(original.replace('생각함','생각한다'))
        self.assertRaises(ValueError, flow.submit, self.desk, form)
        p.write_text(original)
        flow.submit(self.desk, form)
        self.assertRaises(ValueError, flow.issue, self.desk,'D4')
        self.verify()
        form = self.consult()
        item = form['decisions']['A-1']
        item['severity'] = '중대'
        item['resolved'] = False
        self.assertRaises(ValueError, flow.submit, self.desk, form)
        item['resolved'] = True
        item['dissent_id'] = '없는 주'
        self.assertRaises(ValueError, flow.submit, self.desk, form)
        del form['decisions']['A-1']
        self.assertRaises(ValueError, flow.submit, self.desk, form)

    def test_obsidian_roundtrip(self):
        self.crosscheck()
        p = flow.open_edit(self.desk)
        docs=p.parent
        self.assertIn('잠정 독법', (docs/'00-감수안내.md').read_text())
        self.assertIn('추가 근거 확인',(docs/'근거.md').read_text())
        self.assertIn('반론',(docs/'근거.md').read_text())
        self.assertNotIn('모의 응답',(docs/'근거.md').read_text())
        self.assertIn('](근거.md#'+RID+')',p.read_text())
        p.write_text(p.read_text().replace('## 염불','## 수행과 염불').replace('생각함','생각한다'))
        raw = p.read_bytes()
        self.assertEqual(flow.open_edit(self.desk).read_bytes(),raw)
        first=flow.preview(self.desk)
        self.assertIn('수행과 염불',first.read_text())
        self.assertIn('생각한다',(first.parent/'읽기본.md').read_text())
        self.assertIn('念佛',(first.parent/'대역본.md').read_text())
        self.assertIn('칭명',(first.parent/'각주모음.md').read_text())
        self.assertIn('생각함',(first.parent/'변경표.md').read_text())
        self.assertIn('각주 재대조',(first.parent/'변경표.md').read_text())
        self.assertNotIn('<a id=',(first.parent/'읽기본.md').read_text())
        self.assertEqual(p.read_bytes(),raw)
        self.assertEqual(flow.preview(self.desk),first)
        p.write_bytes(raw.replace(b'[^N01]:',b'[^missing]:'))
        self.assertRaises(ValueError,flow.preview,self.desk)
        self.assertIn(b'[^missing]:',p.read_bytes())
        p.write_bytes(raw)
        flow.submit(self.desk,self.human_form())
        self.verify()
        self.assertEqual(flow.open_edit(self.desk).read_bytes(),raw)
        self.assertIn('전편 대조',(docs/'협의.md').read_text())
        consult = self.consult()
        rejected = deepcopy(consult)
        rejected['decisions']['A-1']['excluded']='독법'
        self.assertRaises(ValueError,flow.submit,self.desk,rejected)
        flow.submit(self.desk,consult)
        p5=flow.open_edit(self.desk)
        reading=(p5.parent/'D4-C-한국어.md').read_text()
        self.assertIn('생각한다',reading)
        self.assertNotIn('念佛',reading)
        self.assertNotIn('[^',reading)
        self.assertIn('부분수용',(p5.parent/'근거.md').read_text())
        self.assertEqual(flow.replay(self.desk)['next'],'D5-A')

    def test_unresolved_portion_requires_followup(self):
        self.crosscheck()
        flow.open_edit(self.desk)
        flow.submit(self.desk,self.human_form())
        self.verify()
        form=self.consult()
        item=form['decisions']['A-1']
        item.update(unresolved='이본 판독')
        self.assertRaises(ValueError,flow.submit,self.desk,form)
        item.update(resolved=False)
        self.assertRaises(ValueError,flow.submit,self.desk,form)
        item.update(reopen='이본 확인',owner='담당자',severity='중대')
        self.assertRaises(ValueError,flow.submit,self.desk,form)
        item.update(severity='일반')
        flow.submit(self.desk,form)
        self.edit('D5')
        held=[x['origin'] for k,x in flow.form(self.desk)['remaining'].items() if k.startswith('D4/')]
        self.assertEqual([x['unresolved'] for x in held],['이본 판독'])

    def test_origin_link_and_old_form(self):
        _,parent,_,_=fixture()
        parent['rows'][0]['link']='[합본 1](../../../../sources/a.pdf#page=1)'
        raw=edit.render(parent,'D4')
        self.assertIn('](../../../../../../sources/a.pdf#page=1)',raw)
        self.assertRaises(ValueError,edit.read,raw.replace('a.pdf','b.pdf').encode(),parent,'D4')
        old=edit.legacy(parent,'D4').encode()
        self.assertEqual(edit.read(old,parent,'D4')['rows'],edit.read(raw.encode(),parent,'D4')['rows'])

    def test_reopen(self):
        self.crosscheck()
        old = self.edit('D4')
        old_text = old.read_bytes()
        self.edit('D5', True)
        self.assertRaises(ValueError, flow.issue, self.desk,'D4')
        self.assertRaises(ValueError, flow.issue, self.desk,'R1')
        self.assertEqual(flow.replay(self.desk)['next'], 'D4-A')
        new = self.edit('D4')
        self.assertNotEqual(old, new)
        self.assertEqual(old.read_bytes(), old_text)
        self.edit('D5')
        self.assertEqual(flow.replay(self.desk)['next'], 'R')


if __name__ == '__main__':
    unittest.main()
