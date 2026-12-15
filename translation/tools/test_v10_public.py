"""Offline v1.5 acceptance and refusal checks. No external calls or real attestations."""
from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from v05 import data,digest,load,lines,jl,put
from v05.public import fileset,FIELDS,SRC
from v10_public import BASE,_copy_base,_write_catalog,_append,_approval_day,prepare,verify
from v10_public_demo import generate,sample


class TestPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sandbox=TemporaryDirectory()
        cls.output=Path(cls.sandbox.name)/'sample'
        generate(cls.output)

    @classmethod
    def tearDownClass(cls):
        cls.sandbox.cleanup()

    def test_historical_pilot(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'data'
            catalog=_copy_base(BASE,folder)
            self.assertEqual(_write_catalog(folder,catalog),digest(BASE/'catalog.json'))
            info=verify(folder)
            pilot=[row for row in info['versions'] if row['pilot']]
            self.assertEqual(len(pilot),10)
            self.assertEqual(sum(row['segments'] for row in pilot if row['stage']=='D2'),203)
            # An isolated later correction carries the same stage, but is not a pilot.
            unit=catalog['units']['01']
            old=folder/unit['versions']['C01/D2/p001']
            new=old.with_name('p002')
            shutil.copytree(old,new)
            m=load(new/'manifest.json')
            citation=new.relative_to(folder).as_posix()
            m.update(citation=citation,number='p002',correction='표기 정정')
            (new/'manifest.json').write_bytes(data(m))
            unit['default']='C01/D2/p002'
            unit['versions'][unit['default']]=citation
            catalog['files']=fileset(folder)
            (folder/'catalog.json').write_bytes(data(catalog))
            versions=verify(folder)['versions']
            self.assertEqual(len(versions),11)
            self.assertEqual(sum(row['pilot'] for row in versions),10)

    def test_five_paths(self):
        info=verify(self.output,True)
        self.assertEqual(len(info['versions']),10)
        cat=load(self.output/'catalog.json')
        self.assertEqual({unit:u['default'] for unit,u in cat['units'].items()}, {
            '06':'C01/D4/p001','07':'C01/R1/p001','08':'C01/R1/p001',
            '09':'C02/R2/p001','10':'C02/R2/p001'})
        for unit,expected in [('06',None),('07',None),('08','C01/D4/p001'),
                              ('09','C01/R1/p001'),('10','C02/D4/p001')]:
            u=cat['units'][unit]
            path=self.output/u['versions'][u['default']]
            manifest=load(path/'manifest.json')
            self.assertEqual(manifest['review']['previous'],expected)
            if unit=='07':
                self.assertEqual(manifest['review']['steps'][-1]['date'],'2027-01-01')
                self.assertEqual(manifest['closed'],'2027-01-02')
                self.assertEqual(manifest['date'],'2027-01-04')
                self.assertEqual(load(path/'checks.json')['history'][1]['unresolved'],'없음')
            if unit=='08':
                changes=lines(path/'changes.jsonl')
                self.assertTrue(any(row.get('field')=='headings' for row in changes))
                self.assertTrue(any(isinstance(row['before'],str) for row in changes))
            if not expected:
                self.assertEqual(lines(path/'changes.jsonl'),[])

    def test_public_approval_date(self):
        catalog=load(self.output/'catalog.json')
        folder=self.output/catalog['units']['07']['versions']['C01/R1/p001']
        m=load(folder/'manifest.json')
        def approved(date):
            return _approval_day({'approved_on':date} if date else {},m['date'],[m])
        for date in ['2027-01-02','2027-01-03','2027-01-04']:
            self.assertEqual(approved(date),date)
        for date in [None,'2027-01-01','2027-01-05','20270103','2027-01-03T11:00:00','2026-02-30']:
            with self.subTest(date=date),self.assertRaises(ValueError):
                approved(date)

    def test_simulation_never_issues(self):
        with self.assertRaises(ValueError):
            verify(self.output)
        packet,disclosure=sample()
        with patch('v10.flow.issue',return_value=packet):
            with self.assertRaisesRegex(ValueError,'실제 고정판'):
                prepare(self.output,'D4',disclosure,self.output.parent/'bad')
            self.assertFalse((self.output.parent/'bad').exists())

    def test_review_handoff(self):
        """Read the actual review tool's isolated output, including its edited heading."""
        from test_v10_flow import FlowTest
        from v10 import flow
        test=FlowTest()
        self.addCleanup(test.doCleanups)
        test.setUp()
        test.crosscheck()
        test.edit('D4')
        test.edit('D5')
        form=flow.form(test.desk)
        form.update(name='모의 책임자',confirmed=True,serious_resolved=True,checked_both=True)
        for entry in form['remaining'].values():
            entry.update(decision='해결',basis='문맥 대조',reference='모의 전사판',impact='의미 유지')
        flow.submit(test.desk,form)
        folder=test.tmp/'simulation'
        put(folder/'schema/v1/fields.json',dict(files=FIELDS,source=SRC,
                                              offsets='Unicode 0-based half-open',version='0.5'))
        cat=dict(schema='v1',units={},special=[],rights='모의 검증 전용 · 발행 금지')
        for stage in ['D4','R1']:
            packet=flow.issue(test.desk,stage)
            fields=sample('06',stage)[1]
            fields['date']=packet['steps'][-1]['date']
            fields['history']=[]
            _append(folder,cat,packet,fields,simulation=True)
        _write_catalog(folder,cat)
        self.assertEqual([x['stage'] for x in verify(folder,True)['versions']],['D4','R1'])

    def test_producer_refusals(self):
        packet,public=sample('07','R1',middle=False)
        for test in ['stage','trial','handshake','headings','middle','reason','verdict','dissent','applied','private',
                     'accepted','excluded','unresolved','duplicate','missing','early','late','d5-date','empty']:
            with self.subTest(test=test),TemporaryDirectory() as tmp:
                x,y=deepcopy(packet),deepcopy(public)
                if test=='stage': x['record']['stage']='D5'
                if test=='trial': x['trial']=False
                if test=='handshake': del x['evidence']['D5']
                if test=='headings': x['d5']['rows'][0]['headings'][0]['text']='다른 제목'
                if test=='middle': y['middle_publication']=True
                if test=='reason': y['skip_reason']=''
                if test=='verdict': y['history'][1]['decision']='불수용'
                if test=='dissent': x['decisions'][0]['dissent']=False
                if test=='applied': y['history'][2]['applied']='잘못된 문안'
                if test=='private': y['history'][0]['raw_response']='혼입'
                if test in ['accepted','excluded','unresolved']: y['history'][1][test]='다른 범위'
                if test=='duplicate': y['history'][1]['unresolved']=x['decisions'][0]['unresolved']='문 체'
                if test=='missing': del y['history'][1]['unresolved']
                if test=='empty': y['history'][1]['accepted']=x['decisions'][0]['accepted']='없음'
                if test=='early': x['record']['closed']='2026-12-31T12:00:00+09:00'
                if test=='late': x['record']['closed']='2027-01-05T12:00:00+09:00'
                if test=='d5-date': x['d5']['closed']='2027-01-02T12:00:00+09:00'
                with self.assertRaises(ValueError):
                    _append(Path(tmp),dict(units={},rights='모의 시험'),x,y,simulation=True)

    def test_receiver_refusals(self):
        # Rehash the modified file, manifest and catalog. Every failure below is semantic.
        for test in ['stage','omission','order','human','critical','parent','heading','latest','delta',
                     'private','alternative','decision','cycle','orphan','stepdate','note','verdict','unresolved',
                     'duplicate','nonpartial','early','late','calendar']:
            with self.subTest(test=test),TemporaryDirectory() as tmp:
                root=Path(tmp)/'sample'
                shutil.copytree(self.output,root)
                cat=load(root/'catalog.json')
                u=cat['units']['08']
                folder=root/u['versions']['C01/R1/p001']
                m=load(folder/'manifest.json')
                proof=m['review']
                checks=load(folder/'checks.json')
                if test=='stage': m['rule']='0.9'
                if test=='omission': proof['steps'].pop()
                if test=='order': proof['steps'].reverse()
                if test=='human': proof['human_confirmed']=False
                if test=='critical': proof['critical']=1
                if test=='parent': proof['previous']=None; m['parent']=None
                if test=='heading':
                    rows=lines(folder/'translation.jsonl')
                    rows[0]['headings'][0]['text']='소제목만 변경'
                    (folder/'translation.jsonl').write_text(jl(rows))
                if test=='latest': u['default']='C01/D4/p002'
                if test=='delta': (folder/'changes.jsonl').write_text('')
                if test=='private': checks['history'][0]['raw_response']='추가 항목'
                if test=='alternative': del checks['history'][1]['reference']
                if test=='note': del checks['history'][1]['note']
                if test=='verdict':
                    for field in ('decision','reason','accepted','excluded','unresolved'):
                        del checks['history'][1][field]
                if test=='unresolved': del checks['history'][1]['unresolved']
                if test=='duplicate': checks['history'][1]['unresolved']='문 체'
                if test=='nonpartial': checks['history'][2]['unresolved']='없음'
                if test=='early': m['closed']='2026-12-31'
                if test=='late': m['closed']='2027-01-02'
                if test=='calendar': m['closed']='2027-02-30'; m['date']='2027-03-05'
                if test=='decision': del checks['history'][2]['applied']
                if test=='cycle': m['stage']='R2'
                if test=='orphan': (folder/'orphan.json').write_text('{}')
                if test=='stepdate': proof['steps'][0]['date']='2028-01-01'
                (folder/'checks.json').write_bytes(data(checks))
                for name in m['files']:
                    m['files'][name]=digest(folder/name)
                (folder/'manifest.json').write_bytes(data(m))
                cat['files']=fileset(root)
                (root/'catalog.json').write_bytes(data(cat))
                with self.assertRaisesRegex(ValueError,'자료 검증 실패'):
                    verify(root,True)


if __name__=='__main__':
    unittest.main()
