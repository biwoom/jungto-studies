"""격리 모의 자료. 실제 원고·서명·모델 실행을 사용하지 않는다."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from v05 import need, put, sha
from v05.public import SRC, FIELDS
from v10_public import STEPS, _append, _write_catalog, verify

RIGHTS='모의 검증 전용 · 발행 금지'


def sample(unit='06', stage='D4', cycle='C01', *, middle=True, correction=''):
    work = 'BOOK-'+unit
    seg = work+'-001'
    complete = stage.startswith('R')
    ko = ('마음을 고요히 한다.' if cycle=='C01' else '마음을 고요히 가다듬는다.') if complete else '그 마음을 고요히 하라.'
    rows = [
        dict(id=seg, title='고요한 마음', layer='본문', address='1.01', original='靜心。', ko=ko,
             headings=[dict(level=2,text='마음을 고요히 하다' if complete else '마음을 고요히',offset=0)]),
        dict(id=work+'-002', title='다음 대목', layer='본문', address='1.02',
             original='聞法。', ko='법을 듣는다.')]
    day = '2027-01-01' if cycle=='C01' else '2027-05-01'
    idx = ko.index('마음')
    note = dict(id=work+'-N1', kind='역주', segment=seg, body='문맥에 따라 명령형으로도 읽을 수 있다.',
                source='모의 대조문 1.01', author=None, status='모의 검토',
                points=[dict(segment=seg,start=idx,end=idx+2,anchor='마음',order=0,text_sha256=sha(ko))])
    record = dict(unit=work,cycle=cycle,source='B-002',stage=stage,rows=rows,notes=[note],rule='0.10',
                  closed=day+'T10:00:00+09:00')
    steps = [dict(stage=s,date=day,sha256=sha(work+cycle+s)) for s in STEPS[:9 if complete else 6]]
    history = [
        dict(id='Q1',segment=seg,stage='D3',summary='서술인지 명령인지 의견이 갈렸다.',basis='모의 문맥',proposer='타 계열 AI'),
        dict(id='P1',segment=seg,stage='D4',summary='서술형과 명령형을 대조했다.',basis='모의 전거',
             decision='부분수용',reason='두 독법을 검토했다.',accepted='뜻',excluded='문체',unresolved='없음',
             note=note['id'],proposer='주모델',alternative='다른 독법도 성립할 수 있다.',reference=note['source'])]
    decisions = [dict(id='P1',stage='D4',target=seg,verdict='부분수용',dissent=True,dissent_id=note['id'],
                      accepted='뜻',excluded='문체',unresolved='없음')]
    packet = dict(record=record,steps=steps,decisions=decisions,trial=True,
                  evidence={s['stage'][:2]:s['sha256'] for s in steps if s['stage'].endswith('-C')})
    if complete:
        packet['d5']=dict(deepcopy(record),stage='D5')
        if unit=='07' and cycle=='C01':
            record['closed']='2027-01-02T09:00:00+09:00'
            day='2027-01-04'
        history.append(dict(id='P2',segment=seg,stage='D5',summary='표현을 다시 다듬었다.',basis='모의 정합성 재심',
                            decision='제3안 채택',reason='읽기와 뜻을 함께 고려했다.',applied=ko))
        decisions.append(dict(id='P2',stage='D5',target=seg,verdict='제3안 채택',dissent=False,final=ko))
    metadata=dict(unit=unit,title='모의 대조문 '+unit,author='시연',genre='예문',
                  source=dict(title='모의 전사판',rights=RIGHTS,catalog='https://example.invalid/',sha256=sha(work)),
                  restriction=RIGHTS,sigla={'B':'모의 전사판'})
    disclosure=dict(unit=unit,date=day,metadata=metadata,glossary=[],glossary_id='G001',
                    history=history,models=[],correction=correction,middle_publication=middle,
                    skip_reason='' if middle else '중간 공개의 실익이 작음')
    return packet,disclosure


def generate(output: Path):
    need(not output.exists(), '새 모의 폴더 필요')
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        folder=Path(temp)/'data'
        put(folder/'schema/v1/fields.json',dict(files=FIELDS,source=SRC,
                                               offsets='Unicode 0-based half-open',version='0.5'))
        catalog=dict(schema='v1',units={},special=[],rights=RIGHTS)
        for packet,disclosure in [
            sample('06'), sample('07','R1',middle=False), sample('08'), sample('08','R1'),
            sample('08',correction='공개 표시 정정'), sample('09','R1',middle=False),
            sample('09','R2','C02',middle=False), sample('10','R1',middle=False),
            sample('10','D4','C02'), sample('10','R2','C02')]:
            _append(folder,catalog,packet,disclosure,simulation=True)
        _write_catalog(folder,catalog)
        verify(folder,True)
        folder.rename(output)
