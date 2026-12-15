"""감수와 마감. 사용자가 확인한 원고의 해시를 함께 받아 재저장 경합을 검출한다."""
from .notes import *
from . import changes, policy, recheck

def doc(rec,mode):
    refs=layout(rec)
    notes=index(rec['notes'])
    done=set()
    out=[f"# {rec['rows'][0]['original']} · {rec['stage']} · {mode}"]
    meta=load(T/'works/FRONT'/rec['unit']/'edition.json')
    out.append(f"{meta['title']} · {meta['author']} · {rec['source']} · {rec['cycle']} · {rec.get('closed','')}")
    if mode!='각주모음':
        out+=['## 차례',toc([r for r in rec['rows'] if r['id'] not in notes],draft=False)]
    if mode=='각주모음':
        for a in rec['notes']:
            out.append(f"## {a['id']} · {a['kind']}\n\n{a['body']}\n\n{a['source']} · "+', '.join(p['segment']+'@'+str(p['end']) for p in a['points']))
    else:
        for r in rec['rows']:
            if r['id'] in notes:
                continue
            out.append(heading_block(r,draft=False))
            if mode=='대역본':
                out.append('> '+r['original']+' · '+r['address'])
                out.extend('> '+s['id']+' '+s['original'] for s in rec['rows'] if s.get('parent')==r['id'] and s['id'] in notes)
            out.append(marked(r,refs,done,draft=False))
    return '\n\n'.join(out)+'\n'

def artifacts(rec):
    out={'인계.json':rec,'translation.jsonl':jl(rec['rows']),'notes.jsonl':jl(rec['notes'])}
    for mode in ['읽기본','대역본','각주모음']:
        out[mode+'.md']=doc(rec,mode)
    return out

def snapshot(path,parent,stage):
    p=path/stage
    manifest=validate(p)
    r=load(p/'인계.json')
    need(manifest['stage']==r['stage']==stage and r['parent']==stamp(parent) and
         r['unit']==parent['unit'] and r['cycle']==parent['cycle'] and manifest['stamp']==stamp(r),'부모판 또는 단계 불일치')
    need(manifest['rule']==policy.rule_for(r) and manifest['rule_sha256']==r['rule_sha256'],'인계판 규칙 불일치')
    for k,v in artifacts(r).items():
        need((p/k).read_bytes()==data(v),k+' 불일치')
    if stage in FILES:
        raw=(p/'서명원고.md').read_bytes()
        need(sha(raw)==r['manuscript_sha256'] and plain(read(raw,parent,stage))==plain(r),'서명 원고 불일치')
        attested(r['confirmation'],sha(raw))
        if stage=='D5':
            recheck.verify_changes(parent,r,r['confirmation'])
    return r

def attested(confirm,checksum):
    need(confirm.get('name','').strip() and confirm.get('read_all') is True and
         confirm.get('sha256')==checksum,'당사자 전편 독해 및 원고 해시 확인 필요')
    need(confirm.get('notes_checked') is True,'주석 확인 필요')

def finish(path,parent,stage,confirm):
    need(parent.get('rule')!='0.10','새 절차는 review10에서 처리하세요')
    need((parent['stage'],stage) in [('D2','D3'),('D4','D5')],'단계 순서')
    if stage=='D3' and parent.get('internal_revision'):
        from . import models,front_revision as rev
        need(parent==rev.active(parent['unit'],deep=True),'등록된 전편 리뷰 필요')
        models.front_pair(parent['unit'])
    elif stage=='D3' and not policy.is_original(parent):
        from .independent import verify_d2,work_of
        from . import models
        verify_d2(parent)
        models.linked(models.scope(work_of(parent),parent['cycle'],'D2'),parent)
        from .after_d2 import link_new
        link_new(parent)
    file=path/FILES[stage]
    raw=file.read_bytes()
    rec=read(raw,parent,stage)
    attested(confirm,sha(raw))
    if path==LIVE/'01' and stage=='D3':
        need(confirm.get('resume') is True,'인광 보류 해제 확인 필요')
    old,new=index(parent['notes']),index(rec['notes'])
    reasons=confirm.get('reasons',{})
    for k in old.keys()-new.keys():
        need(reasons.get(k,'').strip(),k+' 삭제 사유 필요')
    for a in new.values():
        k=a['id']
        if k not in old or any(p['start'] is None for p in a['points']) or a['points']!=old[k]['points']:
            need(reasons.get(k,'').strip(),k+' 부착 범위·이동·추가 근거 확인 필요')
    if stage=='D5':
        recheck.verify_changes(parent,rec,confirm)
    private=rec.pop('memos')
    rec.update(confirmation=confirm,closed=now(),**policy.binding())
    files=artifacts(rec)
    files.update({'서명원고.md':raw,'메모.json':private,'변경표.md':changes(parent,rec)})
    bundle(path/stage,files,dict(schema=SCHEMA,stage=stage,stamp=stamp(rec),**policy.binding()),
           lambda:need(digest(file)==sha(raw),'확인 후 원고 변경'))
    return snapshot(path,parent,stage)

def clean(s):
    need(not re.search(r'(?i)TEST01|/Users/|/private/|/Volumes/|/home/|(?<!/)file:|(?:^|[\s"\x27])(?:\.\./|[A-Z]:\\)|sk-[\w-]{10,}|gh[pousr]_|bearer\s+|감수 메모|서명원고|<script|<!--',s),'사적·시험·경로·키 또는 마크업 확인')

def subset(r,fields):
    return {k:r[k] for k in fields.split() if k in r}

def safe_notes(rec):
    return [subset(a,'id kind segment body source author points lemma responsibility basis status') for a in rec['notes']]

def review_request(rec,phase,permitted,evidence=None,prior=None):
    need(rec.get('rule')!='0.10','새 절차에서 외부 검토는 D3에서만 허용합니다')
    need(rec['stage']=='D3' and phase in ('A','B') and permitted is True,'D3 또는 외부 제공 범위 확인 필요')
    if phase=='A':
        need(not evidence and not prior,'독립 검토 전 근거 노출')
    else:
        need(prior and prior['phase']=='A' and prior['parent']==stamp(rec) and evidence,'A 고정·B 자료 필요')
    out=dict(schema=SCHEMA,phase=phase,unit=rec['unit'],cycle=rec['cycle'],source=rec['source'],parent=stamp(rec),
         instruction='독립 원문 대조. 누락·첨가, 주체와 술어, 부정·조건·수량, 교학과 인용·소자 귀속을 확인한다.' if phase=='A' else '제공 근거에 따라 A 항목별 유지·변경·철회와 추가 지적을 구분한다.',
         source_title='민국기 『원본정토십요』 합본 제1책',prompt_version=policy.PROMPT_VERSION,external_allowed=True,**policy.binding(),
         rows=[subset(r,'id title address layer parent original ko') for r in rec['rows']],notes=safe_notes(rec))
    out['instruction']+=' 본문 편집 소제목의 풀이·귀속·위치도 검토한다. 소제목 지적은 target에 구절 ID, heading_index에 0부터 센 순번, ko에 해당 소제목의 실제 문구를 적는다.'
    for row,sent in zip(rec['rows'],out['rows']):
        if row['layer']=='본문':
            sent['headings']=headings(row)
            if sent['headings']:
                sent['title']=sent['headings'][0]['text']
    if phase=='B':
        out['prior']=prior['items']
        out['evidence']=[]
        for item in evidence:
            need(set(item)=={'segment','source','text','external_allowed'} and item['external_allowed'] is True
                 and item['segment'] in index(rec['rows']),'B 제공 범위')
            out['evidence'].append(item)
    clean(js(out))
    return out

def response(request,report):
    phase=request['phase']
    need('parent' not in report or report['parent']==request['parent'],'검토 부모 불일치')
    need(report['request_sha256']==fingerprint(request) and report['phase']==phase and
         report['complete'] is True and report['family']=='Anthropic' and 'claude' in report['model'].lower() and
         report['version'] and report['time'] and report['raw'],'모델·입력·완결 확인')
    rows=index(request['rows'])
    notes=index(request['notes'])
    coverage=report['coverage']
    need(set(coverage)==set(rows)|set(notes) and set(coverage.values())<={'지적 없음','지적','판정 불가','미검토'},'검토 범위 대조')
    items=index(report['items'])
    reported=set()
    for k,a in items.items():
        target=a['target']
        need(k.startswith(phase+'-') and target in coverage and coverage[target]=='지적',k+' 대상')
        reported.add(target)
        obj=notes.get(target) or rows[target]
        r=rows[obj.get('segment',target)]
        quoted=obj['body'] if target in notes else r['ko']
        if 'heading_index' in a:
            i=a['heading_index']
            need(target not in notes and type(i) is int and 0<=i<len(r.get('headings',[])),k+' 소제목 대상')
            quoted=r['headings'][i]['text']
        need(a['address']==r['address'] and a['zh'].strip() and a['zh'] in r['original']
             and a['ko'].strip() and a['ko'] in quoted,k+' 인용 오류')
        need(all(a.get(x,'').strip() for x in ['issue','basis','alternative','uncertainty','reference']),k+' 근거 누락')
    need(reported=={k for k,v in coverage.items() if v=='지적'},'지적 누락')
    if phase=='B':
        need(set(report['relation'])==set(index(request['prior'])) and set(report['relation'].values())<={'유지','변경','철회'},'A 검토 연결')
    return dict(report,parent=request['parent'])

def agree(path,parent,a,b,decisions):
    need(parent.get('rule')!='0.10','새 협의는 review10에서 진행하세요')
    need(a['phase']=='A' and b['phase']=='B' and parent['stage']=='D3' and
         a['parent']==b['parent']==stamp(parent),'협의 부모')
    for r in (a,b):
        blocked=[k for k,v in r['coverage'].items() if v not in ('지적 없음','지적')]
        need(not blocked,'미검토·판정 불가 재검토 필요 '+r['phase']+' '+', '.join(blocked))
        need(set(r['coverage'])==index(parent['rows']).keys()|index(parent['notes']).keys(),'검토 범위 누락')
    need(set(decisions)=={'human','confirmed','main_model','reports','items'},'협의표 필드')
    need(decisions['human'].strip() and decisions['confirmed'] is True and decisions['main_model'] and
         decisions['reports']==[fingerprint(a),fingerprint(b)],'협의자·검토판 확인')
    proposals=index(a['items']+b['items'])
    items=index(decisions['items'])
    need(set(items)==set(proposals),'처분 누락')
    rec=dict(deepcopy(plain(parent)),schema=SCHEMA,stage='D4',parent=stamp(parent),closed=now(),**policy.binding(),**decisions)
    rows=index(rec['rows'])
    notes=index(rec['notes'])
    allowed=set()
    edited=set()
    for k,i in items.items():
        mode=i['decision']
        target=proposals[k]['target']
        need(mode in ('전면수용','부분수용','불수용','판단보류') and i['target']==target and
             i['reason'].strip() and i['verification'].strip(),k+' 처분 근거')
        need(('heading_index' in i)==('heading_index' in proposals[k]) and
             ('heading_index' not in i or (type(i['heading_index']) is int and
              i['heading_index']==proposals[k]['heading_index'])),k+' 소제목 협의 대상 불일치')
        if mode in ('불수용','판단보류'):
            need('apply' not in i,k+' 무단 변경')
            if mode=='판단보류':
                need(i.get('reopen') and i.get('impact'),k+' 재개·영향')
            continue
        if mode=='부분수용':
            need(i.get('accepted') and i.get('excluded'),k+' 부분수용 범위')
        if 'apply' not in i:
            need(i.get('retain'),k+' 기존 문안 유지 근거')
            continue
        value=i['apply']
        need(isinstance(value,str) and value.strip() and '[^' not in value,k+' 적용문')
        current=(headings(rows[target])[i['heading_index']]['text'] if 'heading_index' in i
                 else notes[target]['body'] if target in notes else rows[target]['ko'])
        need(value!=current and 'retain' not in i,k+' 변경 없는 적용문 · 유지 근거로 재협의 필요')
        slot=(target,i.get('heading_index'))
        need(slot not in edited,'동일 대상은 실제 반영 문안 1건으로 통합하고 다른 항목에 연결')
        edited.add(slot)
        allowed.add((target,'headings' if 'heading_index' in i else None))
        if 'heading_index' in i:
            titles=deepcopy(headings(rows[target]))
            titles[i['heading_index']]['text']=value
            assign(rows[target],titles)
        elif target in notes:
            notes[target]['body']=value
            if target in rows:
                rows[target]['ko']=value
        else:
            row=rows[target]
            previous=row['ko']
            row['ko']=value
            if 'headings' in row:
                for h in row['headings']:
                    if h['offset']:
                        n=previous[:h['offset']].count('\n\n')
                        parts=value.split('\n\n')
                        need(len(parts)==len(previous.split('\n\n')),k+' 소제목 위치 재협의 필요')
                        h['offset']=len('\n\n'.join(parts[:n]))+2
                validate_headings(row)
                allowed.add((target,'headings'))
            for note in notes.values():
                for point in note['points']:
                    if point['segment']==target:
                        anchor=point['anchor']
                        need(anchor and value.count(anchor)==1,'본문 편집 후 부착점 재협의 필요')
                        p=value.index(anchor)
                        point.update(start=p,end=p+len(anchor),text_sha256=sha(value))
    need(all((x['id'],x.get('field')) in allowed or (x['id'] in notes and x['before']['body']==x['after']['body'])
             for x in diff(parent,rec)),'협의 외 수정')
    need(plain(read(render(rec,'D5').encode(),rec,'D5'))==plain(rec),'D5 준비 왕복')
    bundle(path/'D4',dict(artifacts(rec),**{'변경표.md':changes(parent,rec)}),
           dict(schema=SCHEMA,stage='D4',stamp=stamp(rec),**policy.binding()))
    return snapshot(path,parent,'D4')

def close(path,root,initial,confirmation):
    d3=snapshot(path,initial,'D3')
    d4=snapshot(path,d3,'D4')
    r=snapshot(path,d4,'D5')
    recheck.verify_close(initial,d3,d4,r,confirmation)
    label='R'+str(int(r['cycle'][1:]))
    rec=dict(deepcopy(plain(r)),stage=label,parent=stamp(r),schema=SCHEMA,closed=now(),confirmation=confirmation,**policy.binding())
    src=root/'source'/rec['source']
    originals=[subset(s,'id original address title layer parent anchor offset') for s in r['rows']]
    if not src.exists():
        bundle(src,{'원문.md':'\n\n'.join(f"## {x['id']} · {x['address']}\n\n{x['original']}" for x in originals)+'\n',
                    'segments.jsonl':jl(originals)},dict(schema=SCHEMA,source=r['source']))
    validate(src)
    need(lines(src/'segments.jsonl')==originals,'전사판 변경')
    files=artifacts(rec)
    files.update({'번역문.md':doc(rec,'읽기본'),'변경기록.md':changes(initial,r),
                  '대응표.tsv':'구절\t전사판\t번역판\n'+''.join(f"{x['id']}\t{r['source']}\t{label}\n" for x in originals),
                  '인용법.md':f"『정토십요』 FRONT-{r['unit']} · {r['source']} · {label} · 구절 ID\n"})
    bundle(root/'ko'/label,files,dict(schema=SCHEMA,stage=label,stamp=stamp(rec),**policy.binding()))
    out=snapshot(root/'ko',r,label)
    need(plain(out)==plain(r),'D5 불일치')
    return out
