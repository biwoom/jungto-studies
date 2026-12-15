"""모의 원전과 임시 대장만 사용한다. 실사용 서비스·사전·원고는 열지 않는다."""
from contextlib import nullcontext
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from v05 import (after_d2, fingerprint, independent as d, js, load, models, now,
                 plain, put, tasks, term_guard)
from v10 import isolation as iso, sequence, worker


def source(work):
    return dict(source='B-001', rows=[
        dict(id=work+'-1', layer='표제', original='甲題', address='1.01'),
        dict(id=work+'-2', layer='본문', original='乙丙', address='1.02'),
        dict(id=work+'-3', layer='소자', original='丁', address='1.02',parent=work+'-2',anchor='乙')])


def synthetic(payload):
    intro, raw = payload.decode().split('\n',1)
    doc = json.loads(raw)
    if 'request' not in doc:
        return dict(read_all=True,rows=[
            dict(id=r['id'],ko='모의 역문 '+r['id'],decision='비공개 초역 근거',terms='검토 어휘',
                 pending='',supplement='',anchor='모의' if 'parent' in r else '') for r in doc['rows']])
    ctx = re.search(r'실행 번호 ([a-f0-9]{32})',intro)[1]
    answer = dict(doc['reply'],context=ctx,only_request=True,read_all=True,fresh_context=True,summary='합성 논지')
    for row in answer['rows']:
        row.update(reading='선독 판단',syntax='통사 확인',scope='범위 확인',voice='귀속 확인')
    return answer


class IsolationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tmp = Path(self.enterContext(TemporaryDirectory()))
        for target, name, value in [(models,'HOME',tmp/'runs'),(d,'HOME',tmp/'independent'),
                                    (after_d2,'MEMORY',tmp/'memory'),(after_d2,'T',tmp)]:
            self.enterContext(patch.object(target,name,value))
        self.enterContext(patch.object(term_guard,'scan',side_effect=lambda src:
            dict(source=fingerprint(src),items={},cues={},dictionary='준비자 비공개 조사')))
        self.session = self.enterContext(patch.object(worker,'session',side_effect=nullcontext))
        self.worker = self.enterContext(patch.object(worker,'invoke',side_effect=self.invoke))
        self.inputs = []
        self.plan = [dict(work=w,cycle='C01',source_sha256=fingerprint(source(w))) for w in ('UNIT-A','UNIT-B')]
        self.keys = [tasks.job(item['work'],'C01',s) for item in self.plan for s in sequence.STAGES]
        self.key = self.keys[0]
        self.src = source('UNIT-A')
        self.req = tasks.request(self.keys,'합성','합성 두 편',plan=self.plan)
        self.pid = self.req['process']
        self.base = iso.path(self.pid,self.key)
        self.approval = dict(request_sha256=fingerprint(self.req),confirmed=True,response_id=self.pid,
            received_at=now(),role='연구책임자',response='모의 절차 확인',
            values=dict(family='OpenAI',model='GPT-모의',version='모의판',effort='high',model_id='gpt-synthetic'))

    def approve(self):
        tasks.approve(self.pid,self.approval)

    def invoke(self,payload,values):
        self.inputs.append(payload.decode())
        return synthetic(payload),dict(thread='thread-synthetic-'+str(len(self.inputs)),
            version='synthetic',events_sha256='1'*64,policy_sha256='2'*64,args_sha256=worker.argument_hash(values))

    def start(self):
        self.approve()
        return iso.advance(self.pid,self.key,self.src)

    def finish(self,run,more):
        first, reply, head = d.opened(run)
        manuscript = plain(first)
        form = d.comparison_form(first,reply,head,manuscript,run)
        for item in form['earlier']['rows'].values():
            item['basis']='합성 대조'
        for group in ('rows','notes'):
            for item in form[group].values():
                item.update(verdict='유지',source='합성 위치',basis='합성 검토')
        for item in form['terms']['coverage'].values():
            item['checked']=True
        form.update(read_main=True,read_with_notes=True,rechecked=True,reference_limit='사전 제외 시험')
        form['materials']={k:'합성 대조' for k in form['materials']}
        a,b=self.tmp/(run+'.json'),self.tmp/(run+'-form.json')
        put(a,manuscript)
        put(b,form)
        cmd=['complete','--process',self.pid,'--form',str(b),'--manuscript',str(a)]
        if more:
            put(self.tmp/'second.json',source('UNIT-B'))
            cmd+=['--next-source',str(self.tmp/'second.json')]
        iso.main(cmd)

    def test_two_units_and_no_resend(self):
        run=self.start()
        first,reply,_=d.opened(run)
        self.assertEqual(len(first['notes']),1)
        from v10 import edit
        self.assertEqual(plain(edit.read(edit.render(first,'D4').encode(),first,'D4')),plain(first))
        self.assertNotEqual(first['materials']['context'],reply['context'])
        self.assertEqual(iso.advance(self.pid,self.key,self.src),run)
        self.assertEqual(len(self.inputs),2)
        self.assertNotIn('비공개', ''.join(self.inputs))
        self.assertNotIn('모의 역문', self.inputs[1])
        self.assertEqual(json.loads(self.inputs[1].split('\n',1)[1]),d.packet(run,self.src))
        self.assertRaises(ValueError,iso.advance,self.pid,self.keys[3],source('UNIT-B'))
        self.finish(run,True)
        self.assertEqual(sequence.status(self.pid)['completed'],1)
        second=load(iso.path(self.pid,self.keys[3])/'read.json')['run']
        self.finish(second,False)
        self.assertEqual(sequence.status(self.pid),dict(total=2,completed=2,next=None))
        self.assertEqual(len(self.inputs),4)
        self.assertFalse(any('UNIT-A' in x for x in self.inputs[2:]))
        self.assertEqual(len(list((tasks.home(self.pid)/'threads').iterdir())),4)

    def test_permission_and_input(self):
        self.assertRaises(ValueError,iso.advance,self.pid,self.key,self.src)
        self.assertRaises(ValueError,tasks.approve,self.pid,dict(self.approval,
            values=dict(self.approval['values'],model_id='--config')))
        self.approve()
        self.assertRaises(ValueError,iso.advance,self.pid,self.key,dict(self.src,notes=[]))
        self.assertRaises(ValueError,iso.strict_source,self.key,dict(self.src,ko='혼입'))
        self.assertRaises(ValueError,iso.advance,self.pid,self.keys[3],source('UNIT-B'))
        self.worker.assert_not_called()

    def test_process_from_d0(self):
        key=tasks.job('UNIT-A','C01','D0')
        req=tasks.request([key]+self.keys[:3],'합성','D0부터 확인',
                          plan=[dict(self.plan[0],source_sha256='D0')])
        pid=req['process']
        proof=tasks.approve(pid,dict(self.approval,request_sha256=fingerprint(req),response_id=pid,received_at=now()))
        self.assertRaises(ValueError,iso.advance,pid,self.key,self.src)
        ids=[r['id'] for r in self.src['rows']]
        start=tasks.begin(pid,key,'D0-context',['a'*64],ids)
        tasks.result(pid,start['run'],dict(inputs=start['inputs'],context=start['context'],values=proof['values'],
            provided=ids,reviewed=ids,flagged=[],adopted=[],cost='모의',prompt_version='시험',status='complete',
            output_sha256=fingerprint(self.src)))
        self.assertRaises(ValueError,iso.advance,pid,self.key,dict(self.src,source='B-002'))
        self.worker.assert_not_called()
        d.opened(iso.advance(pid,self.key,self.src))

    def test_preflight_and_recover(self):
        self.approve()
        self.session.side_effect=ValueError('격리 환경 미지원')
        self.assertRaises(ValueError,iso.advance,self.pid,self.key,self.src)
        self.worker.assert_not_called()
        self.assertFalse((self.base/'D1.started').exists())
        self.session.side_effect=nullcontext
        with patch.object(d,'freeze',side_effect=OSError('고정 전 중단')):
            self.assertRaises(OSError,iso.advance,self.pid,self.key,self.src)
        self.assertEqual(len(self.inputs),2)
        d.opened(iso.advance(self.pid,self.key,self.src))
        self.assertEqual(len(self.inputs),2)

    def test_d1_failure_without_fallback(self):
        self.approve()
        self.worker.side_effect=ValueError('격리 불가')
        for _ in range(2):
            self.assertRaises(ValueError,iso.advance,self.pid,self.key,self.src)
        self.worker.assert_called_once()
        self.assertFalse((self.base/'D1.json').exists())
        self.assertIsNone(models.current(self.key,False))
        result=next((tasks.home(self.pid)/'jobs').glob('*/result.json'))
        self.assertEqual(load(result)['result']['status'],'failed')

    def test_incomplete_read_cannot_be_frozen_manually(self):
        def broken(payload,values):
            answer,meta=self.invoke(payload,values)
            if 'context' in answer:
                answer['rows'].pop()
            return answer,meta
        self.worker.side_effect=broken
        self.assertRaises(ValueError,self.start)
        run=load(self.base/'read.json')['run']
        self.assertRaises((ValueError,FileNotFoundError),d.freeze,run,synthetic(self.inputs[-1].encode()))
        self.assertFalse((d.directory(run)/'02').exists())
        self.assertFalse((d.directory(run)/'03').exists())
        self.assertRaises(ValueError,iso.advance,self.pid,self.key,self.src)
        self.assertEqual(self.worker.call_count,2)

    def test_reused_thread(self):
        def repeated(payload,values):
            answer,meta=self.invoke(payload,values)
            return answer,dict(meta,thread='thread-synthetic-repeated')
        self.worker.side_effect=repeated
        self.assertRaises(ValueError,self.start)
        run=load(self.base/'read.json')['run']
        self.assertFalse((d.directory(run)/'02').exists())

    def test_tampered_receipt(self):
        run=self.start()
        for name in ('D1','D2-read'):
            p=self.base/name/'receipt.json'
            original=p.read_bytes()
            p.write_text(js(dict(load(p),artifact='0'*64)))
            self.assertRaises(ValueError,d.opened,run)
            p.write_bytes(original)
        d.opened(run)

    def test_bad_draft(self):
        answer=synthetic(iso.prompt('D1',self.src,'x'))
        answer['rows'][-1]['anchor']='존재하지 않음'
        self.assertRaises(ValueError,iso.make_draft,self.key,self.src,answer,'x')
        answer['rows'].reverse()
        self.assertRaises(ValueError,iso.make_draft,self.key,self.src,answer,'x')

    def test_revision_parent_not_sent(self):
        req=tasks.request([dict(k,cycle='C02') for k in self.keys[:3]],'합성','개정',
                          plan=[dict(self.plan[0],cycle='C02')])
        pid=req['process']
        tasks.approve(pid,dict(self.approval,request_sha256=fingerprint(req),response_id=pid,received_at=now()))
        parent=dict(self.src,stage='R1',unit=self.key['work'],cycle='C01',notes=[],
                    rows=[dict(row,ko='이전 완료판') for row in self.src['rows']])
        revision=dict(parent=parent,reason='새 주기',mapping=[
            dict(source=[r['id']],target=[r['id']],reason='동일') for r in parent['rows']])
        run=iso.advance(pid,dict(self.key,cycle='C02'),self.src,revision)
        self.assertNotIn('이전 완료판',''.join(self.inputs))
        self.assertEqual(d.opened(run)[0]['parent'],fingerprint(parent))

    def test_runtime_and_events(self):
        self.assertRaises(ValueError,worker.strict_json,'{"a":1,"a":2}')
        events=[dict(type='thread.started',thread_id='synthetic-12345'),dict(type='turn.started'),
                dict(type='item.completed',item=dict(type='agent_message',text='{}')),dict(type='turn.completed')]
        def event_bytes(items):
            return '\n'.join(map(js,items)).encode()
        self.assertEqual(worker.response(event_bytes(events)),({},'synthetic-12345'))
        for kind in ('mcp_tool_call','command_execution','web_search','error','agent_message'):
            bad=events[:2]+[dict(type='item.completed',item=dict(type=kind,text='{}'))]+events[2:]
            self.assertRaises(ValueError,worker.response,event_bytes(bad))
        self.assertRaises(ValueError,worker.response,event_bytes(events[:-1]))
        self.assertRaises(ValueError,worker.response,event_bytes(events*2))


if __name__ == '__main__':
    unittest.main()
