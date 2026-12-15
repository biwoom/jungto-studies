"""비공개 프로세스별 최초 질문과 실행별 근거. 원고를 입력받기 전에 확인한다."""
import argparse, re, secrets
from datetime import datetime
from pathlib import Path
from . import models as m, load, need, put, now, fingerprint, js

REVIEW10=('D3-A','D3-B','D3-C','D4-check','D4-consult','D5-check','D5-consult')
EXTERNAL=('D3-A','D3-B','D4-A','D4-B')  # D4-A·B는 종전 승인 대장에만 사용한다.
STAGES=(*m.STAGES,*REVIEW10,'D0','D2-read','notes','review','genre','trial-A','trial-meaning','trial-B','trial-reconstruct','trial-C')
def home(pid):
    need(isinstance(pid,str) and re.fullmatch('[0-9a-f]{32}',pid),'프로세스 번호 오류')
    return m.HOME/'processes'/pid

def job(work,cycle,stage):
    need(stage in STAGES,'AI 착수 대상이 아닌 단계')
    return dict(m.scope(work,cycle,'D1'),stage=stage)

def question(req):
    scopes=', '.join(' '.join(x[k] for k in ('work','cycle','stage')) for x in req['jobs'])
    observed=' · '.join(m.FIELDS[k]+' '+v for k,v in req['observed'].items() if k in m.FIELDS)
    extra=''
    if 'plan' in req:
        from v10.sequence import verify_plan
        verify_plan(req['jobs'],req['plan'])
        extra=' / 격리된 Codex CLI에서 각 편의 D1·D2 선독을 승인 원문만으로 각각 1회 실행 · CLI model_id 및 소문자 추론 설정 필요 · 순서와 전사판 목록 '+fingerprint(req['plan'])
    return (scopes+' / '+req['purpose']+' / '+req['scope']+' / '+req['environment']+extra+
            (' · 실행 표시값 '+observed if observed else '')+
            '\n연구책임자께서는 이번 프로세스에 사용할 제공사·계열, 모델 표시명, 버전, 추론 강도를 입력하거나 제시한 값 전체를 확인해 주세요. 최초 확인 전에는 작업을 시작하지 않습니다.')

def request(jobs,purpose,scope,environment='Codex',observed=None,targets=None,plan=None):
    need(jobs and len({fingerprint(job(**k)) for k in jobs})==len(jobs),'빈 작업 또는 중복 범위')
    need(all(m.text_ok(v) for v in (purpose,scope,environment)),'목적·범위·환경을 명시하세요')
    external=environment!='Codex'
    need(all((k['stage'] in EXTERNAL)==external for k in jobs),'추가 모델은 새 D3-A·B 또는 종전 D4-A·B 별건 심사만 허용')
    need(not external or len(jobs)==1,'외부 호출은 한 건씩 확인')
    values=m.metadata(observed or {})
    need('executed_at' not in values,'착수 전 호출 기록 금지')
    if targets is not None:
        need(isinstance(targets,list) and targets and len(set(targets))==len(targets)
             and all(m.text_ok(i) for i in targets),'승인 대상 ID 목록')
        need(all(x['stage'] not in (*m.STAGES,*REVIEW10,'D2-read') for x in jobs),'단계 등록은 전편만 가능')
    req=dict(process=secrets.token_hex(16),created_at=now(),jobs=jobs,purpose=purpose,scope=scope,targets=targets,
             environment=environment,observed=values)
    if plan is not None:
        need(not external and targets is None, '주모델 전편 실행 범위 확인')
        req['plan']=plan
    req['question']=question(req)
    put(home(req['process'])/'request.json',req)
    return req

def resolve(req,reply):
    need(req['question']==question(req) and reply.get('request_sha256')==fingerprint(req),'질문·회신 해시 불일치')
    need(reply.get('role')=='연구책임자' and reply.get('confirmed') is True and
         m.text_ok(reply.get('response_id')) and m.text_ok(reply.get('response')),'연구책임자의 실제 답변과 근거 필요')
    need(reply['response'].casefold() not in ('미상','미확인','모름','나중에','거부','아니요','unknown','no','pending'),
         '회신으로 모델 미확정')
    clock=datetime.fromisoformat(reply['received_at'])
    need(clock.tzinfo and datetime.fromisoformat(req['created_at'])<=clock<=datetime.fromisoformat(now()),'질문·회신 순서 확인')
    values=m.metadata(reply['values'])
    need(set(m.FIELDS)<=values.keys() and 'executed_at' not in values,'모델 미확정 또는 사후 입력')
    need(all(values.get(k)==v for k,v in req['observed'].items()),'실행값과 회신 불일치')
    need(values.get('tool',req['environment'])==req['environment'],'서비스 불일치')
    need(all(values[k].casefold() not in ('미지원','지원하지 않음','자동','auto','default','미확정','알 수 없음')
             for k in ('family','model','version')) and values['effort'].casefold() not in ('미확정','자동','auto','default','알 수 없음'),
         '모델 미확정')
    if values['effort'] in ('미지원','지원하지 않음'):
        need(m.text_ok(reply.get('basis')),'미지원 근거 필요')
    if req['environment']=='Codex':
        need(values['family']=='OpenAI' and values['model'].lower().startswith(('gpt-','o1','o3','o4','codex-')),
             '기본 모델 제공사·계열 불일치')
        if 'plan' in req:
            from v10.worker import arguments
            arguments(values)
    else:
        need(values['family']=='Anthropic' and 'claude' in values['model'].lower(),'외부 검토 계열 불일치')
    for key in req['jobs']:
        if key['stage'] in ('D2','D2-read') and dict(key,stage='D1') not in req['jobs']:
            first=m.current(dict(key,stage='D1'))
            need(first['values']['family']==values['family'],'D2 모델 계열 불일치')
    return values

def approve(pid,reply):
    path=home(pid)
    req=load(path/'request.json')
    need(req['process']==pid and not (path/'closed.json').exists(),'다른 과정 또는 종료됨')
    values=resolve(req,reply)
    # 같은 회신 ID를 다른 과정의 회신으로 다시 쓰지 않는다.
    put(path.parent/'replies'/(fingerprint(reply['response_id'])+'.json'),dict(process=pid,reply=fingerprint(reply)))
    app=path/'approval.json'
    if app.exists():
        need(load(app)['reply']==reply,'기존 확인 기록 변경 금지')
    else:
        put(app,dict(reply=reply,recorded_at=now(),values=values))
    return check(pid)

def check(pid,key=None,observed=None,*,archive=False):
    path=home(pid)
    need((path/'approval.json').is_file(),'착수 전 실제 답변을 먼저 등록하세요')
    req=load(path/'request.json')
    app=load(path/'approval.json')
    reply=app['reply']
    values=resolve(req,reply)
    need(req['process']==pid and app['values']==values and
         load(path.parent/'replies'/(fingerprint(reply['response_id'])+'.json'))==dict(process=pid,reply=fingerprint(reply)),
         '프로세스 또는 회신 근거 변경')
    need(archive or not (path/'closed.json').exists(),'종료한 프로세스')
    need(key is None or key in req['jobs'],'프로세스 승인 범위 밖')
    need(all(values.get(k)==v for k,v in m.metadata(observed or {}).items()),'모델·설정 충돌, 재확인 필요')
    return dict(process=pid,approval_id=fingerprint(app),request_sha256=fingerprint(req),values=values,
                confirmed_at=app['recorded_at'],scope=req['scope'],environment=req['environment'],
                **({'plan_sha256':fingerprint(req['plan'])} if 'plan' in req else {}))

def begin(pid,key,context,inputs,targets):
    proof=check(pid,key)
    need(proof['environment']=='Codex','외부 호출은 별건 승인 필요')
    approved=load(home(pid)/'request.json')['targets']
    need(approved is None or set(targets)<=set(approved),'승인 대상 초과')
    need(m.text_ok(context) and inputs and all(isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) for v in inputs)
         and targets and len(targets)==len(set(targets)) and all(m.text_ok(t) for t in targets),'실행 문맥·입력 해시·대상 확인')
    run=secrets.token_hex(16)
    row=dict(run=run,proof=proof,key=key,context=context,inputs=inputs,targets=targets,started_at=now())
    put(home(pid)/'contexts'/(fingerprint([key,context])+'.json'),dict(start=fingerprint(row)))
    put(home(pid)/'jobs'/run/'start.json',row)
    return row

def active(pid,run,archive=False):
    need(re.fullmatch('[0-9a-f]{32}',run),'실행 번호 오류')
    path=home(pid)/'jobs'/run
    row=load(path/'start.json')
    need(row['run']==run and check(pid,row['key'],archive=archive)==row['proof'] and
         load(home(pid)/'contexts'/(fingerprint([row['key'],row['context']])+'.json'))==dict(start=fingerprint(row)),'실행 근거 변경')
    need(archive or not (path/'result.json').exists(),'이미 종료한 실행')
    return row

def result(pid,run,record):
    row=active(pid,run)
    state=record['status']
    need(state in ('failed','partial','complete') and record['values']==row['proof']['values'],'실행 상태 또는 모델 충돌')
    need(record['inputs']==row['inputs'] and record['context']==row['context'],'승인 입력 또는 문맥 변경')
    last=set(row['targets'])
    for field in ('provided','reviewed','flagged','adopted'):
        ids=record[field]
        need(isinstance(ids,list) and len(set(ids))==len(ids) and set(ids)<=last,field+' 범위 초과')
        last=set(ids)
    if state=='complete':
        need(set(record['reviewed'])==set(row['targets']) and re.fullmatch('[a-f0-9]{64}',record['output_sha256']),
             '미검토 또는 출력 해시 누락')
    else:
        need(not record['adopted'] and m.text_ok(record.get('reason')),'실패·부분 응답 채택 금지 및 사유 필요')
    need(m.text_ok(record.get('cost')) and m.text_ok(record.get('prompt_version')),'비용·요청문 판 필요')
    put(home(pid)/'jobs'/run/'result.json',dict(start=fingerprint(row),result=record,ended_at=now()))

def main(args):
    p=argparse.ArgumentParser(prog='project.py task',description=__doc__)
    p.add_argument('op',choices=['request','confirm','check','begin','result','close'])
    p.add_argument('--process')
    p.add_argument('--input',type=Path)
    p.add_argument('--run')
    a=p.parse_args(args)
    pid=a.process
    if a.op=='request':
        req=request(**load(a.input))
        print(req['question'],req['process'],fingerprint(req),sep='\n')
        return
    if a.op=='confirm':
        print(js(approve(pid,load(a.input))))
        return
    proof=check(pid)
    if a.op=='check':
        print(js(proof))
    elif a.op=='begin':
        print(js(begin(pid,**load(a.input))))
    elif a.op=='result':
        result(pid,a.run,load(a.input))
    else:
        need(all((f.parent/'result.json').exists() for f in home(pid).glob('*/*/start.json')),'미종료 실행')
        put(home(pid)/'closed.json',dict(closed_at=now(),approval=proof['approval_id']))
