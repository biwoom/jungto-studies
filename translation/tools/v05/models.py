"""판별 AI 모델 근거. 원고·기존 발행판의 바이트와 분리한다."""
import argparse
import re
from datetime import date, datetime
from pathlib import Path
from . import T, NS, digest, fingerprint, load, need, now, put, seed, stamp

HOME=T/'runs'
FIELDS={'family':'제공사·계열','model':'모델 표시명','version':'표시 버전','effort':'추론 강도'}
OPTIONAL=('tool','model_id','prompt_version','executed_at')
STAGES=('D1','D2','D4-A','D4-B','D4-C')
ARCHIVE='FRONT-C01-p001'

def scope(work,cycle,stage):
    need('TEST01' not in work and re.fullmatch(r'[A-Z][A-Za-z0-9_-]*',work) and re.fullmatch(r'C[0-9]{2,}',cycle)
         and int(cycle[1:])>0 and stage in STAGES,'문헌·주기·단계 확인')
    return dict(work=work,cycle=cycle,stage=stage)

def unit(work):
    return work[6:] if work.startswith('FRONT-') else work

def folder(key):
    return HOME/key['work']/key['cycle']/key['stage']

def text_ok(v):
    return (isinstance(v,str) and 0<len(v)<=160 and v==v.strip()
            and not re.search(r'[\x00-\x1f<>|@]|/Users/|/private/|https?://|ghp_|sk-[\w-]{10,}|TEST01|서명원고|감수 메모',v,re.I))

def metadata(obj):
    need(isinstance(obj,dict) and set(obj)<=set(FIELDS)|set(OPTIONAL),'모델 정보에 허용되지 않은 필드')
    out={}
    for k,v in obj.items():
        if v is None or (isinstance(v,str) and v.strip().casefold() in
                ('','미확인','모름','unknown','미기록','확인 불가','n/a','미상','미측정')):
            continue
        need(text_ok(v),'표시값 형식 확인 '+k)
        if k=='executed_at':
            need(datetime.fromisoformat(v).tzinfo is not None,'실제 호출 시각에 시간대 필요')
        if k=='model' and v.casefold() in ('codex','chatgpt','gpt','claude','동일 ai','동일 주모델','주모델','openai','anthropic'):
            continue
        out[k]=v
    return out

def missing_question(key,values):
    missing=[v for k,v in FIELDS.items() if k not in values]
    if not missing:
        return ''
    known=' · '.join(label+' '+values[k] for k,label in FIELDS.items() if k in values)
    already='확인된 값은 '+known+'입니다. ' if known else ''
    return (f"연구책임자 확인 요청 · {key['work']} {key['cycle']} {key['stage']}\n"
            f"{already}이 단계에서 실제로 사용한 {' · '.join(missing)} 정보를 알려 주시겠습니까? "
            '실행 기록에서 확인되지 않아 연구 이력에 필요합니다. 확인할 수 없는 항목은 그 사유를 알려 주세요.')

def confirm(confirmation,work_date):
    need(confirmation and confirmation['role']=='연구책임자' and confirmation['confirmed'] is True,
         '연구책임자의 실제 답변 필요')
    day=date.fromisoformat(confirmation['date'])
    need(date.fromisoformat(work_date)<=day<=date.fromisoformat(now()[:10]),'확인일과 작업일 대조')

def _check_correction(prior,correction,proposed=None):
    if prior is None:
        need(correction is None,'최초 등록에 정정 사유를 사용할 수 없습니다')
    else:
        need(text_ok(correction),'이미 등록됨. 정정 시 --correction 사유 필요')
        if proposed is not None:
            need(proposed==prior['target'],'모델 정정으로 대상 판을 변경할 수 없습니다')

def _needs_terms(key):
    return key['stage']=='D1' and not (key['cycle']=='C01' and unit(key['work']) in NS)

def current(key,required=True):
    previous=None
    for i,file in enumerate(sorted(folder(key).glob('*.json')),1):
        row=load(file)
        need(file.name==f'{i:04}.json' and row['revision']==i and row['scope']==key and
             row['previous']==(fingerprint(previous) if previous else None),'모델 이력 순서·연결 오류')
        need(row['checksum']==fingerprint({k:v for k,v in row.items() if k!='checksum'}),'모델 대장 해시 오류')
        need(isinstance(row['target'],dict),'모델 등록 대상 판 누락')
        _check_correction(previous,row['correction'],row['target'])
        if _needs_terms(key):
            need(isinstance(row.get('term_receipt'),str) and re.fullmatch('[0-9a-f]{64}',row['term_receipt']) and
                 (not previous or row['term_receipt']==previous['term_receipt']),'D1 어휘 조사 영수증 누락 또는 변경')
        info=metadata(row['values'])
        need(info==row['values'] and set(row['sources'])==set(info),'모델 정보 출처 불일치')
        need(set(row['sources'].values())<={'runtime','principal','principal_retrospective','derived_label','editorial'},'근거 종류 확인')
        need(not missing_question(key,info) or text_ok(row.get('unavailable_reason')),'미확인 사유 누락')
        need(row['display']==display(info),'모델 표시 불일치')
        if row.get('request_sha256'):
            need(row['confirmation']==confirmed(row['evidence']),'착수 증빙 불일치')
        elif row['confirmation'] or missing_question(key,info) or any(v!='runtime' for v in row['sources'].values()):
            confirm(row['confirmation'],row['work_date'])
        if not row['request_sha256']:
            need(i==1 and key['work'] in {'FRONT-'+n for n in NS} and key['cycle']=='C01'
                 and key['stage'] in ('D1','D2') and row['evidence'] and row['evidence'].get('release')==ARCHIVE
                 and 'principal_retrospective' in row['sources'].values()
                 and row['evidence']['supplied_label']==row['display'],'기존판 사후 확인 근거 누락')
        if row.get('request_sha256'):
            req=load(folder(key)/'requests'/file.name)
            need(fingerprint(req)==row['request_sha256'] and req['scope']==key and
                 req['revision']==i and req['previous']==row['previous'] and req['correction']==row['correction']
                 and row['evidence']==proof(req,archive=True) and info==row['evidence']['values'] and
                 {k:v for k,v in info.items() if row['sources'][k]=='runtime'}==req['observed'],'모델 확인 요청서 불일치')
        previous=row
    if required:
        if not previous:
            pending=folder(key)/'requests/0001.json'
            if pending.is_file():
                req=load(pending)
                raise ValueError((req['question'] or '실행 근거 수집 완료')+'\nmodel register로 판을 연결하세요')
            raise ValueError('모델 근거 미등록 · project.py model start '+key['work']+' '+key['stage']+
                             ' --cycle '+key['cycle']+' 실행 후 누락 항목을 연구책임자에게 질문하세요.')
        need(not (folder(key)/'requests'/f"{previous['revision']+1:04}.json").exists(),
             '모델 정정 확인 대기 · '+str(key))
    return previous

def display(info):
    return info.get('model','모델 미확인')+(' '+info['effort'] if info.get('effort') else '')

def target(key,rec):
    need(rec.get('mode') not in ('simulation','test') and not rec.get('rehearsal')
         and not any(s in str(rec.get(k,'')) for k in ('model','main_model','unit','cycle','stage') for s in ('모의','TEST01')),
         '모의 자료 등록 금지')
    if key['stage'] in ('D1','D2'):
        need(rec['stage']==key['stage'] and rec['unit']==unit(key['work']) and rec['cycle']==key['cycle']
             and rec['parent'] and rec['rows'],'등록 대상 판·주기·단계 확인')
        if key['stage']=='D2':
            from .policy import is_original
            if rec['cycle']=='C01' and rec['unit'] in NS:
                need(is_original(rec),'기발행 권두 D2 부모 또는 인계 해시 불일치')
            else:
                from .independent import verify_d2
                try:
                    verify_d2(rec)
                except (KeyError,TypeError,ValueError,OSError) as exc:
                    raise ValueError('D2 독립독해·대조 기록 검증 실패 · '+str(exc)) from exc
        return dict(stamp=stamp(rec),parent=rec['parent'],segments=len(rec['rows']))
    # 원 응답이나 협의 내용 자체는 대장에 복사하지 않는다.
    if key['stage']=='D4-C':
        need(rec.get('main_model') and rec.get('confirmed') is True,'실제 D4-C 협의 확인 필요')
        return dict(stamp=fingerprint({k:rec[k] for k in ('human','main_model','confirmed','reports','items')}))
    need(rec.get('phase')==key['stage'][-1] and rec.get('request_sha256') and rec.get('complete') is True,
         'D4 단계·대상 확인')
    # response()는 원 응답에 D3 부모를 덧붙일 수 있다. 요청서 해시로 D3를 대조한다.
    return dict(stamp=fingerprint({k:v for k,v in rec.items() if k!='parent'}))

def linked(key,rec):
    row=current(key)
    if key['stage']=='D1':
        first=load(folder(key)/'0001.json')
        if 'plan_sha256' in (first.get('evidence') or {}):
            from v10.isolation import verify_first
            need(verify_first(first['evidence']['process'],rec)==first.get('isolation_sha256'),
                 'D1 격리 증빙 불일치')
    if key['stage'] in ('D4-A','D4-B'):
        from .external import verify
        verify(row['evidence'],rec)
    need(row['target']==target(key,rec),'모델 기록과 작업판 불일치 · '+str(key))
    if key['stage'] in ('D1','D2'):
        from .policy import rule_for
        rule_for(rec)
        if row['request_sha256'] is None:
            from .policy import is_original
            need(is_original(rec),'기존판 이외의 사후 등록 금지')
    if key['stage']=='D2':
        same_family(row)
    return row

def same_family(row):
    d1=current(dict(row['scope'],stage='D1'))
    need(row['target']['parent']==d1['target']['stamp'],'다른 D1을 참조한 D2')
    need(row['values'].get('family') and row['values']['family']==d1['values'].get('family'),
         'D1·D2 동일 계열 확인 필요')

def write_record(key,rec,work_date,values,sources,*,reason=None,request=None,confirmation=None,
                 evidence=None,previous=None,correction=None):
    prior=current(key,False)
    need((fingerprint(prior) if prior else None)==previous,'이전 등록 또는 동시 수정 확인')
    _check_correction(prior,correction)
    need(date.fromisoformat(work_date)<=date.fromisoformat(now()[:10]),'미래 작업일')
    values=metadata(values)
    need(set(values)==set(sources),'미확인 값을 확인된 정보로 기록할 수 없습니다')
    need(request or (evidence and evidence.get('supplied_label')==display(values)
         and 'principal_retrospective' in sources.values()),'요청 식별값 또는 사후 확인 근거 필요')
    gap=missing_question(key,values)
    need(not gap or (confirmation and text_ok(reason)),gap+' 미확인 사유 필요')
    if not request and (confirmation or any(v!='runtime' for v in sources.values()) or gap):
        confirm(confirmation,work_date)
    if request:
        pending_req=load(folder(key)/'requests'/f"{(prior['revision']+1 if prior else 1):04}.json")
        need(pending_req['correction']==correction and fingerprint(pending_req)==request
             and evidence==proof(pending_req) and confirmed(evidence)==confirmation and
             values==evidence['values'],'착수 증빙 불일치')
    else:
        from .policy import is_original
        need(key['stage'] in ('D1','D2') and key['cycle']=='C01' and unit(key['work']) in NS and is_original(rec),
             '새 작업 사후 등록 금지')
    t=target(key,rec)
    _check_correction(prior,correction,t)
    if key['stage']=='D2':
        d1=current(dict(key,stage='D1'))
        need(d1['target']['stamp']==t['parent'],'D1 인계판과 D2 부모 불일치')
        f=values.get('family')
        need(not f or not d1['values'].get('family') or f==d1['values']['family'],'D2 모델 계열 불일치')
    elif key['stage'] in ('D4-A','D4-B'):
        from .external import verify
        verify(evidence,rec)
        need(rec['family']=='Anthropic' and 'claude' in rec['model'].lower()
             and values.get('family')==rec['family'] and values.get('model')==rec['model']
             and values.get('version','미확인')==rec['version'],'검토서와 모델 근거 불일치')
    elif key['stage']=='D4-C':
        need(rec['main_model'] in (values.get('model'),display(values)),'협의 주모델과 기록 불일치')
    if key['stage'] in ('D1','D2'):
        from .policy import rule_for
        rule_for(rec)
    rev=prior['revision']+1 if prior else 1
    row=dict(scope=key,revision=rev,previous=previous,correction=correction,target=t,
             work_date=work_date,registered_at=now(),values=values,display=display(values),
             sources=sources,unavailable_reason=reason,confirmation=confirmation,
             request_sha256=request,evidence=evidence)
    if _needs_terms(key):
        from .term_guard import checked
        receipt=fingerprint(checked(rec))
        need(not prior or prior['term_receipt']==receipt,'모델 정정으로 어휘 조사 영수증을 변경할 수 없습니다')
        row['term_receipt']=prior['term_receipt'] if prior else receipt
    if key['stage']=='D1' and not prior and 'plan_sha256' in (evidence or {}):
        from v10.isolation import verify_first
        row['isolation_sha256']=verify_first(evidence['process'],rec)
    row['checksum']=fingerprint(row)
    put(folder(key)/f'{rev:04}.json',row)
    return current(key)

def runtime_values(key,observed):
    need(isinstance(observed,dict) and set(observed)=={'scope','values'} and observed['scope']==key,
         '다른 단계의 실행 정보 또는 허용 외 필드')
    return metadata(observed['values'])

def confirmed(evidence):
    return dict(role='연구책임자',confirmed=True,date=evidence['confirmed_at'][:10])

def proof(req,archive=False):
    from . import tasks
    pid=req['process']
    process=load(tasks.home(pid)/'request.json')
    need(req['question'] in (process['question'],'') and req['process_sha256']==fingerprint(process) and
         req['runtime_sha256']==fingerprint(dict(scope=req['scope'],values=req['observed'])),'실행 근거 또는 확인 요청 변경')
    return tasks.check(pid,req['scope'],req['observed'],archive=archive)

def preflight(key):
    prior=current(key,False)
    n=prior['revision']+1 if prior else 1
    path=folder(key)/'requests'/f'{n:04}.json'
    need(path.is_file(),'먼저 model start로 착수 확인이 필요합니다')
    req=load(path)
    need(req['scope']==key and req['revision']==n and req['previous']==(fingerprint(prior) if prior else None),'요청 대상 불일치')
    _check_correction(prior,req['correction'])
    return proof(req)

def start(key,observed=None,correction=None,process=None):
    """기계가 전달한 최소 메타데이터만 사용한다. 실제 메시지 전송은 작업자가 맡는다."""
    prior=current(key,False)
    _check_correction(prior,correction)
    if key['stage']=='D2':
        current(dict(key,stage='D1'))
    n=prior['revision']+1 if prior else 1
    path=folder(key)/'requests'/f'{n:04}.json'
    values=runtime_values(key,observed) if observed is not None else {}
    from . import tasks
    runtime_hash=fingerprint(dict(scope=key,values=values))
    if path.exists():
        req=load(path)
        need(req['scope']==key and req['correction']==correction and
             (not process or req['process']==process) and
             (observed is None or req['runtime_sha256']==runtime_hash),'진행 중 요청과 불일치')
        return req
    if process:
        tasks.check(process,key,values)
        pro=load(tasks.home(process)/'request.json')
    else:
        jobs=[key]
        if key['stage']=='D2':
            jobs.insert(0,dict(key,stage='D2-read'))
        pro=tasks.request(jobs,correction or '단계 전체 작업','전편과 소자·주석',
                          'Anthropic' if key['stage'] in ('D4-A','D4-B') else 'Codex',values)
    req=dict(scope=key,revision=n,created_at=now(),observed=values,runtime_sha256=runtime_hash,
             process=pro['process'],process_sha256=fingerprint(pro),question='' if process else pro['question'],
             previous=fingerprint(prior) if prior else None,correction=correction)
    put(path,req)
    return req

def register(key,rec,day):
    evidence=preflight(key)
    prior=current(key,False)
    n=prior['revision']+1 if prior else 1
    req=load(folder(key)/'requests'/f'{n:04}.json')
    need(prior is not None or date.fromisoformat(day)>=date.fromisoformat(evidence['confirmed_at'][:10]),'사후 확인 금지')
    values=evidence['values']
    if key['stage']=='D2' and prior is None and rec.get('independent'):
        from .independent import directory
        need(load(directory(rec['independent']['run'])/'01/착수.json')==evidence,'다른 프로세스에서 생성한 D2')
    sources={k:('runtime' if k in req['observed'] else 'principal') for k in values}
    row=write_record(key,rec,day,values,sources,request=fingerprint(req),evidence=evidence,
                        confirmation=confirmed(evidence),previous=req['previous'],correction=req['correction'])
    if key['stage']=='D2' and rec.get('independent'):
        from .after_d2 import link_new
        print('D1·D2 전편 검토와', 'D3 교차감수 준비' if rec.get('rule')=='0.10' else '종전 감수 원고 갱신',link_new(rec))
    return row

def front_pair(n):
    d1=load(T/'annotations/FRONT'/n/'C01/초역.json')
    d2=seed(n)
    pair=[linked(scope('FRONT-'+n,'C01',r['stage']),r) for r in (d1,d2)]
    for row in pair:
        key=row['scope']
        first=load(folder(key)/'0001.json')
        ev=first.get('evidence')
        if ev and ev.get('release')==ARCHIVE:
            old=load(T/'releases'/('FRONT-'+n+'-v0.1')/'manifest.json')
            name={'D1':'D1-초역.md','D2':'D2-감수본.md'}[key['stage']]
            need(ev['legacy_manuscript']==name and ev['legacy_manuscript_sha256']==old['inputs'][name]
                 ==digest(T/'works/FRONT'/n/name),'사후 등록 원고 변경')
    return pair

def records_for_issue(rec,reports=()):
    key=scope('FRONT-'+rec['unit'],rec['cycle'],'D1')
    if rec['stage'] in ('D1','D2'):
        return [linked(dict(key,stage=rec['stage']),rec)]
    if rec['stage']=='D4':
        need(len(reports)==2,'D4 검토서 두 건 필요')
        return [linked(dict(key,stage='D4-'+phase),item)
                for phase,item in zip('ABC',(*reports,rec))]
    return []

def public_run(row):
    """v1의 여섯 공개 필드만 투영한다. 호출 시각·버전이 없으면 보충하지 않는다."""
    v=row['values']
    return dict(stage={'D4-A':'A','D4-B':'B','D4-C':'D4'}.get(row['scope']['stage'],row['scope']['stage']),
                family=v.get('family','미확인'),model=row['display'],version=v.get('version','미확인'),
                time=v.get('executed_at',row['work_date']+' (작업일 · 호출 시각 미확인)'),
                prompt_version=v.get('prompt_version','미확인'))

def public_summary(row):
    source={'runtime':'실행 메타데이터','derived_label':'표시명 해석','editorial':'편집 이력','principal':'연구책임자 확인','principal_retrospective':'연구책임자 사후 확인'}
    methods=' · '.join(source[k] for k in sorted(set(row['sources'].values()))) or '연구책임자 확인 불가 회신'
    if row['confirmation']:
        if '연구책임자' not in methods:
            methods+=' · 연구책임자 확인 불가 회신'
        methods+=' ('+row['confirmation']['date']+')'
    missing=[label for key,label in FIELDS.items() if key not in row['values']]
    return (row['scope']['stage']+' · '+row['display']+' · '+methods+
            (' · 미확인 항목 '+', '.join(missing) if missing else ''))

def report():
    out=['# 권두 5편 D1·D2 모델 등록부','',
         '2026년 12월 14일 연구책임자가 알려 준 최초 등록값은 인광 발간서가 **GPT-6.2 Astra Extra High**, '
         '나머지 네 편이 **GPT-6.3 Astra Extra High**다. 각 편에서 초역과 재검토에 같은 모델을 사용했다.','',
         '작업일과 도구명 Codex는 [편집 이력](../editorial/handoffs.json)에서 확인했다. 표시명에서 버전 번호를 읽고 '
         'Extra High를 추론 강도로 기록했다. API 식별자·서버 배포판·개별 호출 시각과 요청문 버전은 미확인이다.','',
         '아래 표는 작성 시점의 기록이다. 이후 정정은 [모델 확인 절차](README.md)에 따라 이력으로 추가하며 '
         '`python3 -B translation/tools/project.py model list`로 최신 상태를 확인한다.','',
         '| 문헌 | 단계 | 작업일 | 모델 표시명 | 추론 강도 | 등록 근거 |',
         '|---|---|---|---|---|---|']
    for n in NS:
        for r in front_pair(n):
            w='FRONT-'+n
            k=r['scope']['stage']
            v=r['values']
            file=f"{w}/C01/{k}/{r['revision']:04}.json"
            title=['인광 발간서','성시 중각서','항주 중각서','양주 중각서','총목'][int(n)-1]
            out.append(f"| {title} | {k} | {r['work_date']} | {v.get('model','미확인')} | {v.get('effort','미확인')} | [판별 근거]({file}) |")
    return '\n'.join(out)+'\n'

def pending():
    for file in sorted(HOME.glob('*/*/*/requests/*.json')):
        if not (file.parent.parent/file.name).exists():
            req=load(file)
            k=req['scope']
            need(file.parent==folder(scope(**k))/'requests' and req.get('process_sha256'),
                 '대기 요청 경로·내용 확인')
            yield req

def show(req):
    from . import tasks
    if (tasks.home(req['process'])/'approval.json').is_file():
        proof(req)
        print('같은 프로세스의 최초 확인 적용 · '+' '.join(req['scope'].values()))
    else:
        print(req['question'])
    print('process',req['process'],'request_sha256',req['process_sha256'])

def main(args):
    parser=argparse.ArgumentParser(prog='project.py model',description=__doc__)
    parser.add_argument('action',choices=['start','register','check','list','pending'])
    parser.add_argument('work',nargs='?')
    parser.add_argument('stage',nargs='?',choices=STAGES)
    parser.add_argument('--cycle',default='C01')
    parser.add_argument('--runtime',type=Path)
    parser.add_argument('--process')
    parser.add_argument('--input',type=Path)
    parser.add_argument('--work-date')
    parser.add_argument('--correction')
    opt=parser.parse_args(args)
    if opt.action=='pending':
        reqs=list(pending())
        print('단계 등록 대기',len(reqs))
        for req in reqs:
            show(req)
        return
    if opt.action=='list':
        print(report(),end='')
        return
    need(opt.work and opt.stage,'문헌과 단계를 지정하세요')
    key=scope(opt.work,opt.cycle,opt.stage)
    if opt.action=='start':
        req=start(key,load(opt.runtime) if opt.runtime else None,opt.correction,opt.process)
        show(req)
        return
    if opt.action=='register':
        preflight(key)
    if opt.input:
        rec=load(opt.input)
    else:
        n=unit(opt.work)
        need(n in NS and opt.cycle=='C01' and opt.stage in ('D1','D2'),'대상 작업판 JSON을 --input으로 지정하세요')
        rec=seed(n) if opt.stage=='D2' else load(T/'annotations/FRONT'/n/'C01/초역.json')
    if opt.action=='register':
        need(opt.work_date,'실제 작업일 --work-date 필요')
        row=register(key,rec,opt.work_date)
    else:
        row=linked(key,rec)
    print(opt.work,public_summary(row),row['target']['stamp'])
