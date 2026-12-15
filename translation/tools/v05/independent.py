"""비공개 D2 독립 독해. 준비자가 가진 D1과 선독자에게 건네는 원문 파일을 분리한다."""
import argparse
import re
import secrets
from pathlib import Path
from . import (ROOT, T, NS, SCHEMA, bundle, validate, load, need, fingerprint, sha,
               js, stamp, index, now, put, plain, data, models, policy)
from .notes import read, render

HOME = T/'independent'
SOURCE = ('id','original','address','layer','parent','offset','anchor')
INSTRUCTION = (
    '새 대화에서 이 파일의 한문 전편을 순서대로 독해한다. 원 작업실·다른 대화·검색·외부 자료 접근 금지. '
    '표제와 소자도 빠짐없이 다룬다. reading에 독법, syntax에 주체·술어와 수식, '
    'scope에 부정·조건·수량과 적용 대상, voice에 인용 경계·발언 층과 귀속을 쓴다. '
    '여러 독법은 alternative, 남은 의문은 doubt에 적는다. 해당하지 않는 항목은 사유를 짧게 적는다. '
    '다 읽은 뒤 논지와 편의 경계를 summary에, 이번 작업 문맥의 식별값을 context에 적고 '
    '실제 독립 환경과 입력 범위, 전편 확인만 표시한다. reply만 반환한다.'
)

def filled(v):
    return isinstance(v,str) and v.strip() and v.strip().casefold() not in {'-','…','...','todo','미작성','미검토','입력 필요'}

def exact(obj,keys):
    need(isinstance(obj,dict) and set(obj)==set(keys),'필드 누락 또는 추가 · '+str(keys))

def directory(run):
    need(re.fullmatch('[0-9a-f]{32}',run or ''),'독립 독해 작업 번호')
    return HOME/run

def work_of(rec):
    unit=rec['unit']
    return 'FRONT-'+unit if unit in NS else unit

def source_rows(rows):
    out=[{k:r[k] for k in SOURCE if k in r} for r in rows]
    by=index(out)
    need(out,'원문 없음')
    body_length=0
    positions={}
    for r in out:
        k=r['id']
        need(re.fullmatch('[a-zA-Z0-9_-]+',k) and re.fullmatch(r'[0-9.·,–—\-]+',r['address'])
             and r['layer'] in ('표제','본문','소자','협주','게송','간기','서명','주석','목차'),
             '원문 위치·층 확인 '+k)
        need(filled(r['original']) and not re.search('[가-힣A-Za-zＡ-Ｚａ-ｚ]',r['original']),
             '한문 전용 입력 · 혼입 문자 또는 별도 문자층 검토 '+k)
        if 'parent' in r:
            need(r['parent'] in positions,'소자 모구절 '+k)
            anchor=r.get('anchor')
            if anchor:
                parent=by[r['parent']]['original']
                need(anchor in parent or anchor in re.sub('[·。]','',parent),'소자 원문 부착어 '+k)
            if 'offset' in r:
                lo,hi=positions[r['parent']]
                need(type(r['offset']) is int and lo<=r['offset']<=hi,'소자 원문 위치 '+k)
        else:
            need('anchor' not in r and 'offset' not in r,'모구절 누락 '+k)
            positions[k]=(body_length,body_length+len(r['original']))
            body_length+=len(r['original'])
    return out

def source_record(rec):
    need(re.fullmatch('B-[0-9]{3}',rec['source']),'저본 식별값 확인')
    return dict(source=rec['source'],rows=source_rows(rec['rows']))

def initial_draft(work,source,manuscript,materials):
    """새 편. 기존 정토십요 권두를 새 자료로 편입해 소급하는 용도로 쓰지 않는다."""
    models.preflight(models.scope(work,'C01','D1'))
    need(not work.startswith('FRONT-') and manuscript['unit']==work and manuscript['cycle']=='C01',
         '신규 본편 작업 식별값·주기 확인')
    need(all(x['id'].startswith(work+'-') for x in manuscript['rows']),'다른 편의 구절 ID')
    record=dict(plain(manuscript),schema=SCHEMA,stage='D1',source_sha256=fingerprint(source),
                parent=fingerprint(source),materials=materials,**policy.current_binding())
    check_start(dict(d1=record,source=source))
    check_result(record,plain(record))
    return record

def materials_check(materials,rows):
    exact(materials,('context','decisions','pending','terms','supplements'))
    need(filled(materials['context']),'D1 문맥 식별값 누락')
    ids=index(rows)
    exact(materials['decisions'],ids)
    need(all(filled(x) for x in materials['decisions'].values()),'D1 구절별 독법 근거 누락')
    for name in ('pending','terms','supplements'):
        items=materials[name]
        need(isinstance(items,dict) and set(items)<=ids.keys() and all(filled(x) for x in items.values()),'D1 '+name+'의 대상·근거')

def check_start(start):
    draft=start['d1']
    need(draft['stage']=='D1' and draft['schema']==SCHEMA and filled(draft['parent'])
         and policy.rule_for(draft) in (policy.RULE, policy.CURRENT_RULE),'신규 D1 고정판 필요')
    need(not (draft['unit'] in NS and draft['cycle']=='C01'),'권두 구판을 소급 재작성하지 않음')
    models.scope(work_of(draft),draft['cycle'],'D1')
    if draft['cycle']=='C01':
        need(draft['parent']==draft['source_sha256'] and
             all(x['id'].startswith(draft['unit']+'-') for x in draft['rows']),'최초 D1과 원전의 연결 불일치')
    materials_check(draft['materials'],draft['rows'])
    need(source_record(draft)==start['source'] and
         fingerprint(start['source'])==draft['source_sha256'],'고정 원전과 D1의 전편·소자·순서 불일치')
    need(all(filled(r['ko']) for r in draft['rows']),'D1 미완역')
    from .term_guard import checked
    checked(draft)
    return draft

def packet(run,source):
    req=dict(run=run,source=source,instruction=INSTRUCTION)
    reply=dict(request=fingerprint(req),context='',fresh_context=False,only_request=False,read_all=False,
               summary='',rows=[dict(id=r['id'],reading='',syntax='',scope='',voice='',alternative='',doubt='')
                                for r in source['rows']])
    return dict(request=req,reply=reply)

def store(run,phase,files,previous):
    path=directory(run)/phase
    bundle(path,files,dict(run=run,phase=phase,previous=previous,created=now()))
    return fingerprint(validate(path))

def replay(run,phase,previous,names):
    path=directory(run)/phase
    m=validate(path)
    need(m['run']==run and m['phase']==phase and m['previous']==previous
         and set(m['files'])==set(names),'독해 단계 또는 선행 기록 불일치 '+phase)
    return [load(path/k) for k in names],fingerprint(m)

def permission(d1,reading=False):
    from .tasks import check
    k=models.scope(work_of(d1),d1['cycle'],'D2')
    proof=models.preflight(k)
    if reading:
        check(proof['process'],dict(k,stage='D2-read'))
    return proof

def prepare(d1,source,out):
    proof=permission(d1,True)
    start=dict(d1=d1,source=source)
    check_start(start)
    check_result(d1,plain(d1))
    first=models.linked(models.scope(work_of(d1),d1['cycle'],'D1'),d1)
    original=load(models.folder(first['scope'])/'0001.json')['evidence']
    if 'plan_sha256' in proof or 'plan_sha256' in (original or {}):
        need(proof==first['evidence']==original,'격리된 초역과 같은 과정에서 선독해야 합니다')
    # 이 파일만 분리된 독해 환경에 전달한다. 보관 폴더 자체를 열어 주지 않는다.
    need(out.parent.is_dir() and not out.exists() and not out.is_symlink()
         and not out.resolve().is_relative_to(ROOT.resolve())
         and not any(p.name!='.DS_Store' for p in out.parent.iterdir()),
         '작업실 밖의 빈 전달 폴더에 새 파일을 지정하세요')
    run=secrets.token_hex(16)
    sent=packet(run,source)
    store(run,'01',{'준비.json':start,'원문.json':sent,'착수.json':proof},None)
    put(out,sent)
    return run

def opening(run):
    (start,sent,proof),head=replay(run,'01',None,['준비.json','원문.json','착수.json'])
    d1=check_start(start)
    from .tasks import check
    need(check(proof['process'],dict(work=work_of(d1),cycle=d1['cycle'],stage='D2-read'),archive=True)==proof,
         '독해 승인 근거 변경')
    need(sent==packet(run,start['source']),'선독 입력 변동')
    return d1,sent,head

def check_reading(d1,sent,reply):
    form=sent['reply']
    exact(reply,form)
    need(reply['request']==form['request'] and filled(reply['context'])
         and reply['context'].strip()!=d1['materials']['context'].strip()
         and all(reply[k] is True for k in ('fresh_context','only_request','read_all')),
         '별도 문맥·입력 제한·전편 독해 확인 필요')
    need(filled(reply['summary']) and [x['id'] for x in reply['rows']]==[x['id'] for x in form['rows']],
         '전편 논지 또는 표제·소자 포함 구절 순서 누락')
    for row in reply['rows']:
        exact(row,form['rows'][0])
        need(all(filled(row[k]) for k in ('reading','syntax','scope','voice'))
             and all(isinstance(row[k],str) for k in ('alternative','doubt')),row['id']+' 독법·통사·범위·귀속 확인')
        need(not row['doubt'].strip() or filled(row['alternative']),row['id']+' 난구 대안 또는 판정 유보 사유 필요')

def freeze(run,reply):
    d1,sent,prev=opening(run)
    proof=permission(d1,True)
    need(proof==load(directory(run)/'01/착수.json'),'다른 프로세스')
    check_reading(d1,sent,reply)
    return store(run,'02',reading_files(proof,run,d1,sent,reply),prev)

def reading_files(proof,run,d1,sent,reply):
    files={'독법.json':reply}
    if 'plan_sha256' in proof:
        from v10.isolation import verify_read
        files['isolation.json']={'receipt':verify_read(proof['process'],d1,run,sent,reply)}
    return files

def frozen(run):
    d1,sent,prev=opening(run)
    proof=load(directory(run)/'01/착수.json')
    names=['독법.json']+(['isolation.json'] if 'plan_sha256' in proof else [])
    items,head=replay(run,'02',prev,names)
    reply=items[0]
    check_reading(d1,sent,reply)
    need(dict(zip(names,items))==reading_files(proof,run,d1,sent,reply),'격리 실행 증빙 변경')
    return d1,reply,head

def compare(run):
    d1,reply,head=frozen(run)
    need(permission(d1)==load(directory(run)/'01/착수.json'),'다른 프로세스')
    # 독법 고정 뒤에만 초역 전체·주석과 부속 자료를 한 묶음으로 연다.
    view=dict(frozen=head,reading=reply,draft=d1)
    opened_head=store(run,'03',{'대조.json':view,'수정용.json':plain(d1)},head)
    from .after_d2 import recall_for_review
    recall_for_review(run)
    return opened_head

def opened(run):
    d1,reply,prev=frozen(run)
    (view,template),head=replay(run,'03',prev,['대조.json','수정용.json'])
    need(view==dict(frozen=prev,reading=reply,draft=d1) and template==plain(d1),'독법·D1 대조 기록 변경')
    return d1,reply,head

def check_result(d1,draft):
    exact(draft,plain(d1))
    need((draft['unit'],draft['cycle'],draft['source'])==(d1['unit'],d1['cycle'],d1['source']),'D2 편·주기·전사판')
    # D2에서 전사·주소·편집 구조를 조용히 바꾸지 않는다.
    def protected(rec):
        return [{k:v for k,v in r.items() if k not in ('ko','headings')} for r in rec['rows']]
    need(protected(draft)==protected(d1) and all(filled(r['ko']) for r in draft['rows']),'D2 원문·배열 또는 역문 누락')
    by=index(draft['rows'])
    for a in index(draft['notes']).values():
        need(filled(a['body']) and a['segment'] in by and filled(a['source']) and a['points'],'주석 본문·출전 누락')
        if a['id'] in by:
            need(a['body']==by[a['id']]['ko'] and by[a['id']]['layer']=='소자','원서주 본문 불일치')
        for p in a['points']:
            text=by[p['segment']]['ko']
            need(p['text_sha256']==sha(text) and 0<p['end']<=len(text)
                 and (p['start'] is None or (0<=p['start']<p['end'] and text[p['start']:p['end']]==p['anchor'])),
                 '각주 부착 위치 재검토 '+a['id'])
    if d1['unit'] in NS:
        need(plain(read(render(draft,'D3').encode(),draft,'D3'))==draft,'D3 주석·소제목 왕복 대조 실패')

def earlier(run):
    from .after_d2 import recall_for_review
    cases=load(recall_for_review(run,create=False))
    return dict(sha256=fingerprint(cases),rows={
        k:dict(matches=len(hits),alerts=sorted({w for h in hits for w in h['warnings']}),basis='')
        for k,hits in cases.items()})

def comparison_form(d1,reply,head,draft,run=None):
    from .term_guard import template
    check_result(d1,draft)
    before,after=index(d1['notes']),index(draft['notes'])
    def entry(changed):
        return dict(changed=changed,verdict='',basis='',source='',pending='')
    form=dict(comparison=head,result=fingerprint(draft),reader=reply['context'],terms=template(d1),
                rows={x['id']:entry(x!=y) for x,y in zip(d1['rows'],draft['rows'])},
                notes={k:entry(before.get(k)!=after.get(k)) for k in sorted(before.keys()|after.keys())},
                materials={name+'/'+k:'' for name in ('pending','terms','supplements') for k in d1['materials'][name]},
                questions={r['id']:dict(doubt=r['doubt'],alternative=r['alternative'],decision='',basis='')
                           for r in reply['rows'] if r['doubt'].strip() or r['alternative'].strip()},
                references=[],reference_limit='',read_main=False,read_with_notes=False,rechecked=False)
    if run:
        form['earlier']=earlier(run)
    return form

def checked_form(d1,reply,head,draft,form,run=None):
    template=comparison_form(d1,reply,head,draft,run)
    exact(form,template)
    if run:
        expected=template['earlier']
        actual=form['earlier']
        exact(actual,expected)
        need(actual['sha256']==expected['sha256'],'선례 묶음 변경')
        exact(actual['rows'],expected['rows'])
        for k,x in actual['rows'].items():
            need(isinstance(x,dict) and dict(x,basis='')==expected['rows'][k] and filled(x.get('basis')),
                 k+' 과거 용례와 이번 문맥의 관계를 검토한 근거 필요')
    for k in ('comparison','result','reader'):
        need(form[k]==template[k],'독법·대조 대상·최종 원고 변경 '+k)
    need(all(form[k] is True for k in ('read_main','read_with_notes','rechecked')),
         '본문 통독·주석 포함 재독·변경 문맥 재대조 확인 필요')
    exact(form['materials'],template['materials'])
    need(all(filled(v) for v in form['materials'].values()),'D1의 보류·용어·보충에 대한 대조 근거 누락')
    exact(form['questions'],template['questions'])
    for k,question in form['questions'].items():
        expected=template['questions'][k]
        exact(question,expected)
        need(all(question[x]==expected[x] for x in ('doubt','alternative'))
             and question['decision'] in ('해결','유보') and filled(question['basis']),k+' 선독 난구의 판정·근거 누락')
        if question['decision']=='유보':
            need(filled(form['rows'][k]['pending']),k+' 독립 독해의 미결을 인계할 것')
    need(isinstance(form['references'],list) and (form['references'] or filled(form['reference_limit'])),
         '사전·이본·선행역 대조 또는 미열람 사유 누락')
    source_index=index(d1['rows'])
    for citation in form['references']:
        fields=('id','source','locator','quote','judgment')
        if 'occurrence' in citation:
            fields+=('occurrence','kind')
            point=template['terms']['entries'].get(citation['occurrence'])
            need(point and point['location']['segment']==citation['id'] and
                 citation['kind'] in ('저본 문맥','영인','직접 전거','평행문','이본','사전','재인용'),
                 '어휘 전거의 출현·근거 종류 확인')
        exact(citation,fields)
        need(citation['id'] in (form['rows'].keys()|form['notes'].keys())
             and all(filled(v) for v in citation.values()),'참고 자료의 대응문·위치·판정 누락')
        if citation.get('kind')=='저본 문맥':
            a,b=point['location']['span']
            original=source_index[citation['id']]['original']
            quote=citation['quote']
            need(any(original.startswith(quote,i) for i in range(max(0,b-len(quote)),a+1)),
                 '저본 문맥 인용에 해당 출현 원문이 없음')
    pending={}
    for group in ('rows','notes'):
        exact(form[group],template[group])
        for k,entry in form[group].items():
            expected=template[group][k]
            exact(entry,expected)
            changed=expected['changed']
            need(entry['changed'] is changed and filled(entry['source']) and filled(entry['basis']),
                 k+' 실제 변경·근거·출전 미확인')
            choices={'의미 교정','표현 조정','주석 변경','복합 수정'} if changed else {'유지'}
            if group=='rows':
                choices.discard('주석 변경')
            need(entry['verdict'] in choices and isinstance(entry['pending'],str),k+' 유지·교정 유형 불일치')
            if entry['pending'].strip():
                pending[group+'/'+k]=entry['pending']
    from .term_guard import adjudicate
    return adjudicate(form,template['terms'],pending)

def result_record(run,d1,reply,head,draft,form):
    pending=checked_form(d1,reply,head,draft,form,run)
    metadata={k:d1[k] for k in ('schema','rule','rule_sha256','previous','crosswalk','reason','source_sha256') if k in d1}
    return dict(draft,**metadata,stage='D2',parent=stamp(d1),pending=pending,
                independent=dict(run=run,comparison=head,form=fingerprint(form)))

def finish(run,draft,form):
    d1,reply,head=opened(run)
    need(permission(d1)==load(directory(run)/'01/착수.json'),'다른 프로세스')
    rec=result_record(run,d1,reply,head,draft,form)
    models.linked(models.scope(work_of(d1),d1['cycle'],'D1'),d1)
    store(run,'04',{'대조판정.json':form,'인계.json':rec},head)
    verify_d2(rec)
    return rec

def verify_d2(rec):
    """해시 한 칸을 믿지 않고 선독·대조·최종본 전체를 재구성한다."""
    need(rec.get('stage')=='D2' and isinstance(rec.get('independent'),dict),'D2 독립 독해 고정 기록 필요')
    run=rec['independent'].get('run')
    d1,reply,head=opened(run)
    (form,saved),_=replay(run,'04',head,['대조판정.json','인계.json'])
    need(saved==rec==result_record(run,d1,reply,head,plain(rec),form),'D2 인계·대조 근거 불일치')
    return d1

def main(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='op',required=True)
    for stage,options in [('initial','work manuscript source materials out'),('draft','parent manuscript source materials mapping out'),
                          ('prepare','d1 source out'),('freeze','run reply'),('compare','run'),
                          ('form','run manuscript out'),('finish','run manuscript form'),('check','record')]:
        child=sub.add_parser(stage)
        for key in options.split():
            child.add_argument('--'+key,type=str if key in ('run','work') else Path,required=True)
        if stage=='draft':
            child.add_argument('--reason',required=True)
        if stage in ('draft','prepare'):
            child.add_argument('--work',required=True)
            child.add_argument('--cycle',required=True)
    args=parser.parse_args(argv)
    if args.op=='initial':
        from .term_guard import before_draft
        key=models.scope(args.work,'C01','D1')
        models.preflight(key)
        src=load(args.source)
        before_draft(key,src)
        d1=initial_draft(args.work,src,load(args.manuscript),load(args.materials))
        put(args.out,d1)
        print('D1 최초 초안 · 모델 등록 필요',stamp(d1))
    elif args.op=='draft':
        from .public import revision_draft
        from .term_guard import before_draft
        models.preflight(models.scope(args.work,args.cycle,'D1'))
        src=load(args.source)
        before_draft(models.scope(args.work,args.cycle,'D1'),src)
        d1=revision_draft(load(args.parent),load(args.manuscript),src['source'],load(args.mapping),
                          args.reason,load(args.materials),rule=policy.CURRENT_RULE)
        check_start(dict(d1=d1,source=src))
        need((work_of(d1),d1['cycle'])==(args.work,args.cycle),'요청한 편·주기 불일치')
        put(args.out,d1)
        print('D1 개정 초안 · 독립된 D1 모델 등록 필요',stamp(d1))
    elif args.op=='prepare':
        permission(dict(unit=models.unit(args.work),cycle=args.cycle),True)
        d1=load(args.d1)
        need((work_of(d1),d1['cycle'])==(args.work,args.cycle),'요청한 편·주기 불일치')
        print(prepare(d1,load(args.source),args.out))
    elif args.op=='freeze':
        print('독법 고정',freeze(args.run,load(args.reply)))
    elif args.op=='compare':
        print('대조 개시',compare(args.run),directory(args.run)/'03')
    elif args.op=='form':
        permission(opened(args.run)[0])
        from .after_d2 import recall_for_review
        print('전편 검토에 쓸 과거 용례',recall_for_review(args.run).with_name('선례.md'))
        put(args.out,comparison_form(*opened(args.run),load(args.manuscript),args.run))
    elif args.op=='finish':
        rec=finish(args.run,load(args.manuscript),load(args.form))
        print('D2 독해 기록 고정 · 모델 연결 별도',stamp(rec),directory(args.run)/'04/인계.json')
    else:
        rec=load(args.record)
        d1=verify_d2(rec)
        for item in (d1,rec):
            models.linked(models.scope(work_of(item),item['cycle'],item['stage']),item)
        print('D1·D2 고정판과 모델 대조 완료',stamp(rec),len(rec['rows']),len(rec['notes']))
