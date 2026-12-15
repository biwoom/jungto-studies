"""D4-A·B의 별건 제공 승인과 실행 대장. 외부 요청을 보내지 않는다."""
import argparse
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import json
import re
import unicodedata

from . import fingerprint, index, js, load, need, now, put
from . import handoff, models as m, policy, tasks


def clock(value):
    need(isinstance(value,str),'실행 시각 누락')
    dt=datetime.fromisoformat(value)
    need(dt.tzinfo,'시간대가 있는 시각 필요')
    return dt


def known(value):
    return m.text_ok(value) and value.casefold() not in {
        '-', '…', '미확인', '미정', '미입력', '미측정', '미상', '모름', '확인 필요',
        'unknown', 'n/a', 'todo', 'tbd', 'null'}


def money(value):
    need(isinstance(value,str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',value),'금액은 0 이상 십진 문자열')
    return Decimal(value)


def form(proof,request,*,archive=False):
    """연구책임자 확인란은 비워 둔다. D4 검토 요청과 내부 모델 확인을 분리한다."""
    pid=proof['process']
    need(proof['environment']=='Anthropic' and tasks.check(pid,archive=archive)==proof,
         'D4 모델 확인 또는 서비스 불일치')
    req=load(tasks.home(pid)/'request.json')
    phase=request['phase']
    key=req['jobs'][0]
    need(len(req['jobs'])==1 and phase in ('A','B') and key['stage']=='D4-'+phase
         and key['cycle']==request['cycle'] and m.unit(key['work'])==request['unit'],
         'D4 승인 대상·주기·단계 불일치')
    need(request['external_allowed'] is True and request['prompt_version']==policy.PROMPT_VERSION
         and all(request.get(k)==v for k,v in policy.binding().items()),'허용되지 않은 검토 요청')
    if phase=='A':
        need('prior' not in request and 'evidence' not in request,'독립 검토 입력 범위')
    else:
        need('prior' in request and request.get('evidence') and
             all(e.get('external_allowed') is True for e in request['evidence']),'B 자료 제공 권한')
    handoff.clean(js(request))
    targets=sorted(set(index(request['rows'])) | set(index(request['notes'])))
    need(targets and re.fullmatch('[a-f0-9]{64}',request['parent']),'D3 판과 대상 확인')
    return dict(process=pid,phase=phase,service=proof['environment'],values=proof['values'],
                purpose=req['purpose'],scope=proof['scope'],targets=targets,request_sha256=fingerprint(request),
                role='연구책임자',approval_id='',approved_at='',approval_basis='',approved=False,
                recipient='',sender='',route='',rights='',retention='',training='',rights_confirmed=False,
                currency='',cost_limit='')


def grant_key(grant):
    approval=unicodedata.normalize('NFC',grant['approval_id']).casefold()
    return m.HOME/'external-grants'/(fingerprint(approval)+'.json')


def validate_start(proof,start,previous,*,archive=False):
    req=start['request']
    g=start['grant']
    empty=form(proof,req,archive=archive)
    need(set(g)==set(empty) and all(g[k]==v for k,v in empty.items() if v not in ('',False)),
         '외부 승인과 입력·범위·모델 불일치')
    need(g['approved'] is True and g['rights_confirmed'] is True and all(known(g[k]) for k in
         ('approval_id','approval_basis','sender','recipient','route','rights','retention','training')),
         '건별 사전 승인과 전달·보존·학습 권리 확인 필요')
    reply=load(tasks.home(proof['process'])/'approval.json')['reply']
    need(g['approval_id'].casefold() not in (reply['response_id'].casefold(),proof['approval_id']),
         '모델 회신과 별건 승인 구분')
    need(isinstance(g['currency'],str) and re.fullmatch('[A-Z]{3}',g['currency']),'비용 통화 확인')
    money(g['cost_limit'])
    earliest=proof['confirmed_at']
    if previous:
        need(previous['record']['status'] in ('partial','failed'),'완료된 외부 실행 반복 금지')
        earliest=previous['recorded_at']
    need(start['proof']==proof and start['previous']==(fingerprint(previous) if previous else None)
         and clock(earliest)<=clock(g['approved_at'])<=clock(start['recorded_at'])<=clock(now()),
         '승인·재시도·실행 근거 시점 불일치')


def output_hash(report):
    # 접수 시 내부에서 추가하는 D3 부모값은 별도로 대조한다.
    return fingerprint({k:v for k,v in report.items() if k!='parent'}) if report is not None else None


def result_form(start,report=None):
    grant=start['grant']
    fixed=('process','phase','approval_id','service','values','request_sha256','currency')
    return dict({k:grant[k] for k in fixed},status='',started_at='',ended_at='',cost='',reason='',
                provided=[],reviewed=[],flagged=[],output_sha256=output_hash(report))


def validate_result(start,row):
    g=start['grant']
    report=row['report']
    record=row['record']
    expected=result_form(start,report)
    need(row['start']==fingerprint(start) and set(record)==set(expected) and
         all(record[k]==v for k,v in expected.items() if v not in ('',[])),
         '외부 실행 모델·승인·입력 또는 출력 해시 불일치')
    need(clock(start['recorded_at'])<=clock(record['started_at'])<=clock(record['ended_at'])
         <=clock(row['recorded_at'])<=clock(now()),'사전 승인·실행·기록 시간 순서')
    last=set(g['targets'])
    for field in ('provided','reviewed','flagged'):
        ids=record[field]
        need(isinstance(ids,list) and all(isinstance(k,str) for k in ids)
             and len(ids)==len(set(ids)) and set(ids)<=last,field+' 범위 초과 또는 중복')
        last=set(ids)
    if record['status'] in ('failed','partial'):
        need(known(record['reason']),'실패·부분 응답의 사유 누락')
        if record['cost'] is not None:
            money(record['cost'])
        return
    need(record['status']=='complete' and report and money(record['cost'])<=money(g['cost_limit']),
         '미완료·비용 한도 초과 또는 응답 누락')
    need(all(report[k]==g['values'][k] for k in ('family','model','version')),
         '승인 모델과 검토 응답 불일치')
    need(clock(record['started_at'])<=clock(report['time'])<=clock(record['ended_at']),
         '검토 응답 시각이 승인된 실행 범위 밖')
    checked=handoff.response(start['request'],report)
    coverage=checked['coverage']
    need(set(record['provided'])==set(record['reviewed'])==set(coverage)==set(g['targets'])
         and set(coverage.values())<={'지적 없음','지적'}
         and last=={k for k,v in coverage.items() if v=='지적'},'제공·검토·지적 또는 미결 범위 확인')


def history(proof,*,archive=False):
    base=tasks.home(proof['process'])/'external'
    previous=None
    for number,folder in enumerate(sorted(base.glob('*')),1):
        need(folder.name==f'{number:04}' and folder.is_dir() and not folder.is_symlink(),
             '외부 실행 이력 누락 또는 경로 확인')
        start=load(folder/'start.json')
        validate_start(proof,start,previous,archive=archive)
        ledger=grant_key(start['grant'])
        need(start['attempt']==number and ledger.is_file() and
             load(ledger)==dict(start=fingerprint(start)),'별건 승인 근거 변경')
        path=folder/'result.json'
        if path.is_file():
            previous=load(path)
            validate_result(start,previous)
            seal=ledger.with_suffix('.result.json')
            need(seal.is_file() and load(seal)==dict(result=fingerprint(previous)),'외부 실행 결과 변경')
        else:
            need(not ledger.with_suffix('.result.json').exists(),'외부 실행 결과 누락')
            previous=None
        yield folder,start,previous


def authorize(proof,request,grant):
    """한 승인은 한 시도만 허용한다. 실패 뒤에는 같은 모델 근거에 새 승인을 연결한다."""
    prior=list(history(proof))
    need(all(r is not None for _,_,r in prior),'미종료 외부 실행')
    if prior:
        need(prior[-1][1]['request']==request,'다른 입력에는 별도 범위 확인 필요')
    previous=prior[-1][2] if prior else None
    attempt=len(prior)+1
    start=dict(attempt=attempt,proof=proof,request=request,grant=grant,recorded_at=now(),
               previous=fingerprint(previous) if previous else None)
    validate_start(proof,start,previous)
    ledger=grant_key(grant)
    need(not ledger.exists(),'별건 승인 ID 재사용 금지')
    put(ledger,dict(start=fingerprint(start)))
    put(tasks.home(proof['process'])/'external'/f'{attempt:04}'/'start.json',start)
    return start


def latest(proof,*,archive=False):
    records=list(history(proof,archive=archive))
    need(records and all(r for _,_,r in records[:-1]),'D4 별건 승인 또는 앞선 실행 결과 없음')
    return records[-1]


def result(proof,record,report=None):
    folder,start,prior=latest(proof)
    need(prior is None,'이미 종료한 외부 실행')
    row=dict(start=fingerprint(start),record=record,report=report,recorded_at=now())
    validate_result(start,row)
    put(folder/'result.json',row)
    put(grant_key(start['grant']).with_suffix('.result.json'),dict(result=fingerprint(row)))
    return row


def verify(proof,report):
    _,start,row=latest(proof,archive=True)
    need(row and row['record']['status']=='complete','실패·부분·미완료 실행 등록 금지')
    need(row['record']['output_sha256']==output_hash(report)
         and report.get('parent',start['request']['parent'])==start['request']['parent'],
         '검토 응답 또는 부모판 변경')
    return row['record']


def read_report(path):
    if not path:
        return None
    raw=path.read_bytes()
    try:
        value=json.loads(raw)
    except (UnicodeError,ValueError):
        value=None
    # 잘린 응답도 실패 근거로 남긴다. 정상 검토서로는 접수할 수 없다.
    return value if isinstance(value,dict) else {'invalid_json_hex':raw.hex()}


def main(args):
    parser=argparse.ArgumentParser(prog='project.py external',description=__doc__)
    parser.add_argument('op',choices=['form','result-form','result','check'])
    parser.add_argument('--process',required=True)
    parser.add_argument('--request',type=Path)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--report',type=Path)
    a=parser.parse_args(args)
    proof=tasks.check(a.process,archive=a.op=='check')
    if a.op=='form':
        need(a.request,'검토 요청서 필요')
        print(js(form(proof,load(a.request))))
        return
    report=read_report(a.report)
    if a.op=='result-form':
        _,start,prior=latest(proof)
        need(prior is None,'이미 종료한 외부 실행')
        print(js(result_form(start,report)))
    elif a.op=='result':
        need(a.input,'실행기록 파일 필요')
        print(fingerprint(result(proof,load(a.input),report)))
    else:
        need(report,'응답 파일 필요')
        print(fingerprint(verify(proof,report)))
