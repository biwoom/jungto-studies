"""허용 필드만 추출하는 로컬 조립기. 네트워크·Git 전송 기능 없음."""
from .handoff import *
from . import models, policy
from datetime import date

LABEL={'D1':'AI 초역','D2':'동일 계열 AI 재검토본',**REVIEW_LABEL}
NOTICE='D1부터 R까지 모두 연구본입니다. 문헌별 감수 단계와 판을 확인하여 인용하세요. D1·D2는 인간 감수자가 한 편 전체를 검토하기 전의 자료입니다.'
FIELDS={'translation.jsonl':'id ko sha256','notes.jsonl':'id kind segment body source author points lemma responsibility basis status',
        'alignments.jsonl':'source target relation reason','variants.jsonl':'segment witness cells',
        'tokens.jsonl':'id segment span physical text surface headword source_sha256 dictionary match characters status layer',
        'senses.jsonl':'id level segment tokens surface korean reason status alternatives',
        'changes.jsonl':'id before after reason','reviews.jsonl':'id target issue basis alternative uncertainty reference',
        'decisions.jsonl':'id target decision reason verification accepted excluded impact reopen',
        'runs.jsonl':'stage family model version time prompt_version','uses.jsonl':'segment tokens ko_spans mode stage reason'}
# schema/v1/fields.json은 이미 발행된 공통 사전이다. 새 선택 필드는 1.1 규격에서 검증한다.
OPTIONAL={'translation.jsonl':'headings','changes.jsonl':'field',
          'reviews.jsonl':'heading_index','decisions.jsonl':'heading_index'}
def export_columns(filename):
    return (FIELDS[filename]+' '+OPTIONAL.get(filename,'')).strip()

SRC='id title original layer address parent offset anchor'
def variants(n):
    result=[]
    ref='C'
    for line in (T/'releases'/f'FRONT-{n}-v0.1/판본대조.md').read_text().splitlines():
        if line.startswith('## B와 '):
            ref=line[6]
        if line.startswith('## 작은'):
            ref='소자 대조'
        if re.match(r'^\|\s*FRONT-',line):
            cells=[x.strip() for x in line.strip('|').split('|')]
            result.append(dict(segment=cells[0],witness=ref,cells=cells[1:]))
    return result

def metadata(n):
    ed=load(T/'works/FRONT'/n/'edition.json')
    b=next(x for x in load(ROOT/'manifests/원천파일_출처와_권리.json')['files'] if 'NLC416-07jh007012-96333' in x['path'])
    return dict(unit=n,**subset(ed,'title author genre'),source=subset(b,'title rights catalog sha256'),
                restriction='영인·외부 대조본·선행역·사전 원파일 제외. 원 소장처의 이용 조건 확인',
                sigla={'B':'민국기 합본','A':'성시본','C':'타이중연사 전자본문'})

def alignment(src,tgt,mapping):
    seen=set()
    linked=set()
    for r in mapping:
        a,b=r['source'],r['target']
        need((a or b) and r['reason'].strip() and set(a)<=set(src) and set(b)<=set(tgt),'대응 근거·ID')
        need(not seen.intersection(a) and not linked.intersection(b),'중복 대응')
        seen.update(a)
        linked.update(b)
    need(seen==set(src) and linked==set(tgt),'미연결 ID')
    return mapping

def fields(filename,rows):
    return jl([subset(r,export_columns(filename)) for r in rows])

def export(rec,prior=None,reports=(),*,collation=None,model_logs=()):
    n=rec['unit']
    stage=rec['stage']
    by=index(rec['rows'])
    for row in by.values():
        if 'headings' in row:
            validate_headings(row)
            need(rec['cycle']!='C01' or stage not in ('D1','D2'),'기존 D1·D2 제목 변경 금지')
    notes=index(rec['notes'])
    for k,a in notes.items():
        if k in by:
            need(a['body']==by[k]['ko'],k+' 소자 불일치')
        need(a['segment'] in by and a['points'],k)
        for p in a['points']:
            ko=by[p['segment']]['ko']
            need(set(p)=={'segment','start','end','anchor','order','text_sha256'} and
                 p['text_sha256']==sha(ko) and 0<p['end']<=len(ko) and
                 (p['start'] is None or ko[p['start']:p['end']]==p['anchor']),k+' 부착점')
    folder=T/'analysis/FRONT'/n/'S001'
    vm=validate(folder)
    tokens=lines(folder/'tokens.jsonl')
    compatible=all(x['segment'] in by and sha(by[x['segment']]['original'])==x['source_sha256'] for x in tokens)
    research={'variants.jsonl':(collation or variants)(n) if rec['source']=='B-001' else [],
              'tokens.jsonl':tokens if compatible else [],
              'senses.jsonl':lines(folder/'senses.jsonl') if compatible else [],
              'uses.jsonl':lines(folder/'alignments.jsonl') if compatible else [],
              'runs.jsonl':[], 'changes.jsonl':[], 'reviews.jsonl':[], 'decisions.jsonl':[]}
    if stage=='D2' and rec['cycle']=='C01':
        for a in lines(T/'works/FRONT'/n/'review.jsonl'):
            k=a['id']
            research['changes.jsonl'].append(dict(id=k,before=index(prior['rows'])[k]['ko'],after=by[k]['ko'],reason=a['decision']))
    elif prior:
        for d in diff(prior,rec):
            for key in ['before','after']:
                if isinstance(d[key],dict):
                    d[key]=subset(d[key],'body kind points')
            research['changes.jsonl'].append(d)
    if stage=='D4':
        need(len(reports)==2 and [fingerprint(v) for v in reports]==rec['reports'],'D4 출처')
        for rep in reports:
            research['reviews.jsonl']+=rep['items']
            research['runs.jsonl'].append(dict(rep,stage=rep['phase'],prompt_version=policy.PROMPT_VERSION))
        research['decisions.jsonl']=rec['items']
    if model_logs:
        # 실제 D4의 A/B는 원 검토서의 시각을 보존한다. C 주모델은 판 안내에서 구분한다.
        if stage=='D4':
            research['runs.jsonl']=[dict(models.public_run(row),time=raw['time'],prompt_version=policy.PROMPT_VERSION)
                                    for row,raw in zip(model_logs,reports)]
        else:
            research['runs.jsonl']=[models.public_run(row) for row in model_logs]
    out={k:fields(k,v) for k,v in research.items()}
    out['translation.jsonl']=jl([dict(id=k,ko=x['ko'],sha256=sha(x['ko']),**subset(x,'headings')) for k,x in by.items()])
    out['notes.jsonl']=fields('notes.jsonl',safe_notes(rec))
    out['alignments.jsonl']=jl(alignment(by,by,[dict(source=[k],target=[k],relation='일대일',reason='동일 구절 ID') for k in by]))
    out['checks.json']=dict(rows=len(by),notes=len(notes),vocabulary='B-001/S001 · C01/D2 용례' if compatible else '재검토 대기',
                            scope='기록된 구조와 연결 검사. 어의·번역 품질 점수 없음',missing={k:'미생성 또는 해당 없음' for k,v in research.items() if not v})
    out['README.md']=f"# 『정토십요』 FRONT-{n} · {rec['cycle']} · {stage}\n\n{NOTICE}\n\n인용할 때 전사판, 번역판, 공개 번호와 구절 ID를 함께 적습니다.\n"
    if model_logs:
        out['README.md']+='\n## 사용 모델과 확인 근거\n\n'+''.join('- '+models.public_summary(row)+'\n' for row in model_logs)
    clean(js(out))
    return out

def fileset(folder):
    paths=list(folder.rglob('*'))
    need(not any(x.is_symlink() for x in paths),'심볼릭 링크 금지')
    return {p.relative_to(folder).as_posix():dict(sha256=digest(p),bytes=p.stat().st_size)
            for p in sorted(paths) if p.is_file() and p.name!='.DS_Store' and p!=folder/'catalog.json'}

def latest_key(keys):
    """편별 최신연구본. 구단계 정정이 다음 단계의 우선순위를 바꾸지 않는다."""
    def rank(key):
        match=re.fullmatch(r'C([0-9]{2,})/(D[1-5]|R[1-9][0-9]*)/p([0-9]{3,})',key)
        need(match,'판 번호 '+key)
        cycle,stage,number=match.groups()
        need(int(cycle)>0 and int(number)>0,'주기·공개 번호 '+key)
        if stage.startswith('R'):
            need(int(stage[1:])==int(cycle),'완료 차수 '+key)
        return (int(cycle),6 if stage.startswith('R') else int(stage[1:]),int(number))
    need(keys,'편별 공개판 누락')
    return max(keys,key=rank)

def research_view(unit,key=None):
    # default는 1.x 전송 호환용으로만 유지한다. 표시 상태는 매번 공개된 판에서 계산한다.
    latest=latest_key(unit['versions'])
    need(unit['default']==latest,'최신연구본 불일치')
    key=latest if key is None else key
    need(key in unit['versions'],'해당 연구본 없음')
    return dict(key=key,kind='최신연구본' if key==latest else '연구본',
                label=LABEL.get(key.split('/')[1],'역경완료-'+key.split('/')[1][1:]+'차본'))

def check_opening(versions):
    for cycle in {m['cycle'] for m,_ in versions.values()}:
        seq=['D1','D2','D3','D4','D5','R'+str(int(cycle[1:]))]
        group={m['stage']:m for m,_ in versions.values() if m['cycle']==cycle and m['number']=='p001'}
        historical=cycle=='C01' and group.get('D1',{}).get('unit') in NS
        required=seq[:2 if historical else 3]
        need(set(group)==set(seq[:len(group)]) and set(required)<=set(group),'D3 완료 후 D1·D2·D3 공동 발행 필요')
        need(len({group[s]['date'] for s in required})==1,'첫 연구본 공동 발행일 불일치')
        for i,stage in enumerate(seq[1:len(group)],1):
            need(group[stage]['parent']==group[seq[i-1]]['stamp'],'발행 단계 부모 해시')
        for m,_ in versions.values():
            if m['cycle']==cycle:
                need(m['stage'] in group and m['stamp']==group[m['stage']]['stamp'],'연구본 원판 또는 정정 해시')
                if not historical:
                    need(m['rule']==policy.RULE,'신규 주기 운영 규칙')
                    if m['stage']=='D2':
                        need(m['label']==LABEL['D2'],'D2 연구본 명칭 오류')

def verify_d3(rec,parent,mode):
    need(rec.get('closed') and rec.get('parent')==stamp(parent) and rec.get('manuscript_sha256'),
         'D3 마감 인계판 필요')
    attested(rec.get('confirmation',{}),rec['manuscript_sha256'])
    if mode!='simulation':
        folder=LIVE/rec['unit']
        if rec['cycle']!='C01':
            folder=folder/rec['cycle']
        need(snapshot(folder,parent,'D3')==rec,'D3 서명 고정판 불일치')

def check(folder,catalog=None,exact=True):
    cat=catalog or load(folder/'catalog.json')
    need(cat['schema']==SCHEMA and cat['files'],'공개 목록')
    clean(js(cat))
    actual=fileset(folder)
    if exact:
        need(actual==cat['files'],'공개 파일 누락 또는 추가')
    for name,info in cat['files'].items():
        need(actual.get(name)==info,'내용 또는 권리 목록 불일치 '+name)
        p=folder/name
        clean(name+'\n'+p.read_text())
        if p.name in FIELDS:
            for item in lines(p):
                need(set(item)<=set(export_columns(p.name).split()),'허용 외 필드')
    allowed={'schema/v1/fields.json'}|{x['manifest'] for x in cat['special']}
    for unit_id,unit in cat['units'].items():
        keys=unit['versions']
        versions={}
        for k,path in keys.items():
            need(re.fullmatch(r'FRONT/0[1-5]/(?:cycles/C[0-9]{2}/D[1-5]|releases/R[0-9]+)/p[0-9]{3}',path),'판 경로')
            m=validate(folder/path)
            need(m['unit']==unit_id and path.startswith('FRONT/'+unit_id+'/'),'편별 경로 불일치')
            need(m['rule'] in policy.SUPPORTED_RULES,'미등록 운영 규칙')
            if m['cycle']=='C01' and m['stage'] in ('D1','D2'):
                ref=load(ROOT/'publication/data/FRONT'/m['unit']/'cycles/C01'/m['stage']/'p001/manifest.json')
                need(m['rule']==ref['rule'] and m['stamp']==ref['stamp'],'권두 구판의 규칙 또는 해시 변경')
                if m['mode']=='candidate' and m['number']=='p001':
                    fixed=load(ROOT/'publication/releases/FRONT-C01-p001.json')
                    need(digest(folder/path/'manifest.json')==fixed['files']['data/'+path+'/manifest.json'],'권두 최초 명세 해시')
            elif m['mode']!='simulation':
                need(m['rule'] in policy.SUPPORTED_RULES[1:],'신규 인계판의 규칙 불일치')
            need(set(m['files'])==set(FIELDS)|{'checks.json','README.md'},'명세 파일 필드')
            allowed.update(path+'/'+item for item in set(m['files'])|{'manifest.json'})
            need(set(m['assets']) in ({'source','metadata','glossary'},{'source','metadata','glossary','crosswalk'}),'공통 자료 종류')
            allowed.update(m['assets'].values())
            need('/'.join((m['cycle'],m['stage'],m['number']))==k and m['rights']==cat['rights'],'판·권리 불일치')
            for asset in m['assets'].values():
                need(asset in cat['files'],'공통 자료 누락')
            current=lines(folder/path/'translation.jsonl')
            source=lines(folder/m['assets']['source'])
            need(list(index(source))==list(index(current)),'전사·역문 순서')
            effective={}
            for original,row in zip(source,current):
                need(row['sha256']==sha(row['ko']),'역문 해시 오류')
                merged={**original,**row}
                if 'headings' in row:
                    validate_headings(merged)
                    need(m['cycle']!='C01' or m['stage'] not in ('D1','D2'),'구판 소제목')
                if original['layer']=='본문':
                    effective[row['id']]=headings(merged)
            versions[k]=(m,effective)
        check_opening(versions)
        for key,(m,current) in versions.items():
            directory=folder/keys[key]
            if m['number']!='p001':
                need(current==versions[key.rsplit('/',1)[0]+'/p001'][1],'표시 정정에서 소제목 변경')
            if m['stage'] in ('D1','D2'):
                continue
            previous=next((values for info,values in versions.values() if info['stamp']==m['parent']),None)
            need(previous is not None,'소제목 부모판 누락')
            delta=[dict(id=i,field='headings',before=previous[i],after=v)
                   for i,v in current.items() if i in previous and previous[i]!=v]
            log=[x for x in lines(directory/'changes.jsonl') if 'field' in x]
            need(log==delta,'편집 소제목 변경 기록 불일치')
            if m['stage'].startswith('R'):
                need(current==previous,'D5·R 소제목 차이')
            if m['stage']=='D4':
                reviews=index(lines(directory/'reviews.jsonl'))
                accepted=set()
                for decision in lines(directory/'decisions.jsonl'):
                    item=reviews[decision['id']]
                    pos=item.get('heading_index')
                    target=item['target']
                    need(pos==decision.get('heading_index') and target==decision['target'],'협의 소제목 대상')
                    if 'heading_index' in item:
                        need(type(pos) is int and 0<=pos<len(previous.get(target,[])),'협의 소제목 순번')
                    if decision['decision'] in ('전면수용','부분수용'):
                        accepted.add((target,pos))
                for d in delta:
                    need(len(d['before'])==len(d['after']),'D4 소제목 개수')
                    for i,(old,new) in enumerate(zip(d['before'],d['after'])):
                        need(old['level']==new['level'] and (old['text']==new['text'] or
                             (d['id'],i) in accepted) and (old['offset']==new['offset'] or
                             (d['id'],None) in accepted),'협의 외 소제목 변경')
        research_view(unit)
    need(set(cat['files'])==allowed,'공개 범위를 벗어난 파일')
    return cat

def read_version(folder,cat,n,key):
    path=folder/cat['units'][n]['versions'][key]
    m=validate(path)
    src=lines(folder/m['assets']['source'])
    rows=lines(path/'translation.jsonl')
    notes=lines(path/'notes.jsonl')
    by=index(rows)
    need(list(index(src))==list(by) and all(sha(x['ko'])==x['sha256'] for x in rows),'리더기 순서·본문')
    alignment(index(src),by,lines(path/'alignments.jsonl'))
    return dict(manifest=m,source=src,rows=rows,notes=notes,glossary=load(folder/m['assets']['glossary']),
                metadata=load(folder/m['assets']['metadata']),research={k:lines(path/k) for k in FIELDS})

def compare(left,right,mapping=None):
    l,r=index(left),index(right)
    if mapping is None:
        need(list(l)==list(r),'구절 변경 대조표 필요')
        mapping=[dict(source=[k],target=[k],reason='동일 ID',relation='일대일') for k in l]
    return [( [l[k] for k in a['source']], [r[k] for k in a['target']],a['reason']) for a in alignment(l,r,mapping)]

def transaction(path,action,rights):
    need(rights and rights.strip(),'이용 조건')
    path.parent.mkdir(exist_ok=True,parents=True)
    old=None
    if path.exists():
        old=check(path)
        need(old['rights']==rights,'이용 조건 불일치')
    cat=deepcopy(old) if old else dict(schema=SCHEMA,units={},special=[],rights=rights)
    with TemporaryDirectory(dir=path.parent) as tmp:
        d=Path(tmp)/'data'
        if old:
            shutil.copytree(path,d)
        else:
            put(d/'schema/v1/fields.json',dict(files=FIELDS,source=SRC,offsets='Unicode 0-based half-open',version=policy.FIELDSET_VERSION))
        action(d,cat)
        cat['files']=fileset(d)
        check(d,cat)
        if old:
            need(check(path)==old,'다른 발행 작업 발생')
            # 기존 판은 불변. 중단되면 신규 파일만 격리하고 이전 목록을 유지한다.
            added=[]
            try:
                for k in cat['files'].keys()-old['files'].keys():
                    put(path/k,(d/k).read_bytes())
                    added.append(k)
                check(path,cat)
                put(Path(tmp)/'next',cat)
                os.replace(Path(tmp)/'next',path/'catalog.json')
            except BaseException:
                for k in added:
                    if digest(path/k)==cat['files'][k]['sha256']:
                        (path/k).unlink()
                raise
        else:
            put(d/'catalog.json',cat)
            d.rename(path)
    return cat

def issue(path,records,rights,day,*,reports=(),correction='',glossary='G001',terms=None,previous=None,mode='preview',collation=None,replay=False):
    """공개 검토용 로컬 데이터. 원격 전송/승인 처리는 별도."""
    date.fromisoformat(day)
    need(mode in ('preview','simulation','candidate') and records,'검토용 자료만 허용')
    need(all(rec.get('rule')!='0.10' for rec in records),'v0.10 자료는 publish10과 새 공개 규격을 사용하세요')
    first=records[0]
    n=first['unit']
    cycle=first['cycle']
    need(n in NS and re.fullmatch(r'C\d{2}',cycle) and re.fullmatch('G[0-9]{3}',glossary),'판 표기')
    def add(d,cat):
        item=cat['units'].setdefault(n,dict(versions={},default=None))
        versions=item['versions']
        seq=['D1','D2','D3','D4','D5','R'+str(int(cycle[1:]))]
        existing=[key.split('/')[1] for key in versions if key.startswith(cycle+'/')]
        stages=[v['stage'] for v in records]
        if correction:
            need(len(stages)==1 and stages[0] in existing,'정정 대상 오류')
        else:
            done=len(set(existing))
            archival_pair=cycle=='C01' and n in NS and (mode!='candidate' or replay)
            opening=seq[:2] if archival_pair else seq[:3]
            need(stages==(opening if not done else seq[done:done+1]),'단계 순서 · D3 완료 후 D1·D2·D3 공동 발행')
            if not done and archival_pair:
                need(all(policy.is_original(r) for r in records),'기발행 권두 10판만 예외')
        if cycle!='C01' and not existing:
            prior=f"C{int(cycle[1:])-1:02}/R{int(cycle[1:])-1}/"
            need(any(k.startswith(prior) for k in versions),'직전 R 미발행')
        if cycle!='C01' and not existing:
            last=next(v for k,v in reversed(list(versions.items())) if k.startswith(prior))
            need(load(d/last/'manifest.json')['stamp']==first['parent'],'개정판 부모 R')
        root=f'FRONT/{n}'
        source=first['source']
        need(re.fullmatch('B-[0-9]{3}',source),'전사판')
        assets=dict(source=f'{root}/source/{source}/p001/segments.jsonl',metadata=f'{root}/metadata/M001/metadata.json',
                    glossary=f'glossary/{glossary}/glossary.json')
        if first.get('crosswalk'):
            assets['crosswalk']=f'{root}/alignments/{cycle}/crosswalk.jsonl'
            put(d/assets['crosswalk'],fields('alignments.jsonl',first['crosswalk']))
        put(d/assets['source'],jl([subset(r,SRC) for r in first['rows']]))
        put(d/assets['metadata'],metadata(n))
        put(d/assets['glossary'],[subset(t,'lemma segment korean basis status') for t in (terms if terms is not None else load(ROOT/'glossary/terms.json'))])
        prev=previous
        for r in records:
            stage=r['stage']
            need((r['unit'],r['source'],r['cycle'])==(n,source,cycle),'동일 문헌·전사·주기 필요')
            if stage!='D1':
                need(prev and prev['stage']==seq[seq.index(stage)-1] and r['parent']==stamp(prev),'발행 부모')
                parent_key=cycle+'/'+prev['stage']+'/'
                need(any(k.startswith(parent_key) and load(d/p/'manifest.json')['stamp']==stamp(prev)
                         for k,p in versions.items()),'등록된 부모 불일치')
            if stage=='D2' and not policy.is_original(r):
                from .independent import verify_d2
                need(verify_d2(r)==prev,'D2 독립 독해와 발행 D1 불일치')
            if stage=='D3':
                verify_d3(r,prev,mode)
            if mode!='simulation' and (stage in ('D4','D5') or stage.startswith('R')):
                work=LIVE/n if cycle=='C01' else LIVE/n/cycle
                sealed=T/'releases/FRONT'/n/'ko' if stage.startswith('R') else work
                need(snapshot(sealed,prev,stage)==r,'고정 인계판과 제출 원고 불일치 '+stage)
                if stage=='D4':
                    need(r['reports']==[fingerprint(x) for x in reports],'D4 협의 검토서 불일치')
            if stage.startswith('R'):
                need(plain(prev)==plain(r),'D5와 R 불일치')
            siblings=[k for k in versions if k.startswith(cycle+'/'+stage+'/')]
            if siblings:
                need(load(d/versions[siblings[-1]]/'manifest.json')['stamp']==stamp(r),'내용 정정은 새 주기 필요')
            number=f'p{len(siblings)+1:03}'
            key=f'{cycle}/{stage}/{number}'
            rel=root+('/releases/' if stage.startswith('R') else '/cycles/'+cycle+'/')+stage+'/'+number
            label=LABEL.get(stage,'역경완료-'+stage[1:]+'차본')
            logs=[] if mode=='simulation' else models.records_for_issue(r,reports)
            if replay:
                need(mode=='candidate' and stage in ('D1','D2') and cycle=='C01' and number=='p001',
                     '권두 첫 발행판 재현만 허용')
                frozen=ROOT/'publication/data'/rel
                original=load(frozen/'manifest.json')
                need(original['stamp']==stamp(r) and original['date']==day and not (frozen/'runs.jsonl').read_bytes(),
                     '기존 발행 근거가 없는 재현')
                logs=[]
            files=export(r,prev,reports,collation=collation,model_logs=logs)
            warning='모의 자료 · 실제 발행 및 인용 금지' if mode=='simulation' else NOTICE
            if replay:
                label,warning=original['label'],original['warning']
                files['README.md']=files['README.md'].replace(NOTICE,warning)
            m=dict(schema=SCHEMA,unit=n,stage=stage,label=label,cycle=cycle,source=source,number=number,stamp=stamp(r),
                   parent=r['parent'],date=day,closed=r.get('closed','구판 일시 미확인'),mode=mode,assets=assets,rights=rights,
                   warning=warning,correction=correction,citation=rel,rule=policy.rule_for(r))
            bundle(d/rel,files,m)
            if replay:
                need(digest(d/rel/'manifest.json')==digest(frozen/'manifest.json'),'첫 발행판 재현 불일치')
            versions[key]=rel
            prev=r
        item['default']=latest_key(versions)
    return transaction(path,add,rights)

def special(path,day,designated):
    need(designated is True and day,'연구책임자의 특별 발행일 지정 필요')
    y=str(date.fromisoformat(day).year)
    def add(d,c):
        need(not c['special'] or day>c['special'][-1]['date'],'발행일 중복·역순')
        need(all(load(d/p/'manifest.json')['date']<=day for u in c['units'].values() for p in u['versions'].values()),'미래 판 포함')
        seq=sum(x['date'].startswith(y) for x in c['special'])+1
        p=f'editions/{y}/{seq:02}/manifest.json'
        put(d/p,dict(c,as_of=day))
        c['special'].append(dict(date=day,manifest=p))
    return transaction(path,add,check(path)['rights'])

def revision_draft(done,updated,source,mapping,reason,materials,*,rule=None):
    """새 주기의 D1만 묶는다. 원전 전편과 대조할 독립 독해가 끝나기 전에는 D2를 만들지 않는다."""
    from .independent import source_record,materials_check
    need(done['stage']=='R'+str(int(done['cycle'][1:])) and reason.strip(),'개정 근거')
    cycle='C'+str(int(done['cycle'][1:])+1).zfill(2)
    before=index(done['rows'])
    after=index(updated['rows'])
    alignment(before,after,mapping)
    if [subset(r,SRC) for r in done['rows']]!=[subset(r,SRC) for r in updated['rows']]:
        need(source!=done['source'],'새 전사판 필요')
    materials_check(materials,updated['rows'])
    record=dict(deepcopy(plain(updated)),schema=SCHEMA,unit=done['unit'],cycle=cycle,source=source,stage='D1',
                parent=stamp(done),previous=done['stage'],reason=reason,crosswalk=mapping,materials=materials,**policy.binding(rule or policy.CURRENT_RULE))
    record['source_sha256']=fingerprint(source_record(record))
    need(plain(read(render(record,'D3').encode(),record,'D3'))==plain(record),'개정판 부착점')
    return record

def revision(done,updated,reviewed,source,mapping,reason):
    """등록 전 두 판의 계보와 독립 독해 기록을 함께 대조한다."""
    from .independent import verify_d2
    d1=verify_d2(reviewed)
    need(d1==revision_draft(done,updated,source,mapping,reason,d1['materials'],rule=d1['rule']),'개정 D1과 독립 독해의 부모판 불일치')
    return [d1,reviewed]

def publication_list(path,decision):
    """검토 묶음 해시별로 공개 준비를 허용한다. 실제 발행·전송·목록 갱신 기능 없음."""
    cat=check(path)
    need(decision.get('catalog_sha256')==digest(path/'catalog.json') and decision.get('responsible','').strip()
         and decision.get('approved') is True and decision.get('privacy_checked') is True
         and decision.get('reader_checked') is True,'연구책임자·목록·개인정보·리더기 검토 확인 필요')
    need(cat['rights']==decision['terms'] and all(x not in cat['rights'] for x in ('내부','금지','검토 전')),'공개 이용 조건')
    need(set(decision['rights'])==set(cat['files'])|{'catalog.json'} and
         all(z is True for z in decision['rights'].values()),'파일별 권리 미확인')
    for unit in cat['units'].values():
        for rel in unit['versions'].values():
            m=load(path/rel/'manifest.json')
            need(m['mode']=='candidate','제출용 후보만 허용')
            if m['rule'] in policy.SUPPORTED_RULES[1:]:
                need(decision.get('reader_rules_verified')==m['rule'],'운영 규칙 수신 측 검증 확인 필요')
                reg=policy.verify()
                need(reg['candidate_contract']==reg['release_contract'],'호환 시안 미채택 · 정식 발행 보류')
            fixed=ROOT/'publication/data'/rel/'manifest.json'
            if fixed.is_file() and digest(fixed)==digest(path/rel/'manifest.json'):
                continue
            if m['stage'] in ('D1','D2'):
                key=models.scope('FRONT-'+m['unit'],m['cycle'],m['stage'])
                entry=models.current(key)
                need(entry['target']['stamp']==m['stamp'] and entry['target']['parent']==m['parent']
                     and lines(path/rel/'runs.jsonl')==[models.public_run(entry)]
                     and models.public_summary(entry) in (path/rel/'README.md').read_text(),'후보의 모델 근거 불일치')
                if m['stage']=='D2':
                    models.same_family(entry)
    return {**cat['files'],'catalog.json':dict(sha256=digest(path/'catalog.json'),bytes=(path/'catalog.json').stat().st_size)}
