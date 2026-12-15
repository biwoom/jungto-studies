"""이전 판의 실제 문안과 다음 판의 변경·유보 판정을 연결한다. 정답 판정은 사람이 한다."""
from . import T, NS, load, need, index, stamp, fingerprint, diff, seed, policy, sha
from .independent import filled, exact, verify_d2
from .notes import read

# 최초 감사의 추가 재심 항목. 당시 D2 26건의 숫자에 더하지 않는다.
AUDIT={
    '01':{'002':'제각기 표기 재확인. 보류된 원고를 재개할 때 검토'},
    '02':{'025':'시간·수량과 해설의 층위','043':'存亡의 대구와 보충','P30':'원서주의 생략과 설명 대상'},
    '03':{k:'B-001 12면 권점·인용 범위 및 좌표 재대조' for k in ('015','016','017','018')},
}

def baseline(n):
    """C01 당시 파일에서 질문을 읽는다. 삭제된 원천을 빈 목록으로 대체하지 않는다."""
    need(n in NS,'권두 편 번호')
    seed(n)
    path=T/'works/FRONT'/n
    issues={}
    if n=='01':
        origin,=[r for r in load(T/'editorial/handoffs.json') if r['edition']=='FRONT-01-v0.1']
        for end,phrase in [('010','偏界'),('013','序述'),('015','還臨')]:
            need(phrase in origin['open_question'],'인광 인계 원천 누락 '+end)
            issues['D2/FRONT-01-'+end]=phrase+' · '+origin['open_question']
    else:
        for phase in ('D1','D2'):
            for row in index(load(path/(phase+'-보류.json'))).values():
                need(filled(row[phase]),'기존 보류 근거 누락')
                issues[phase+'/'+row['id']]=row[phase]
    for k,v in AUDIT.get(n,{}).items():
        issues['감사/FRONT-'+n+'-'+k]=v
    if n=='02':
        text=(T/'editorial/권두_02-05_종합검토.md').read_text()
        line,=[s for s in text.splitlines() if '淨土持名之法' in s and '정토에서' in s]
        issues['종합검토/FRONT-02-051']=line.split('|')[-2]
    return issues

def source_issues(initial):
    if initial.get('internal_revision'):
        from .front_revision import active
        n=initial['unit']
        need(active(n)==initial,'미검증 내부 개정판')
        return {**baseline(n),**{'개정/'+k:v for k,v in initial['pending'].items()}}
    if policy.is_original(initial):
        return baseline(initial['unit'])
    d1=verify_d2(initial)
    issues={'D1/'+k:v for k,v in d1['materials']['pending'].items()}
    issues.update({'D2/'+k:v for k,v in initial['pending'].items()})
    return issues

def change_form(parent,result):
    out={}
    rows=index(parent['rows'])
    old=index(parent['notes'])
    new=index(result['notes'])
    for delta in diff(parent,result):
        k=delta['id']
        is_note=k in old or k in new
        kind='소제목' if delta.get('field')=='headings' else '주석' if is_note else '본문'
        target=(new.get(k) or old.get(k) or {}).get('segment',k)
        r=rows[target]
        out[k+'/'+kind]=dict(change=fingerprint(delta),address=r['address'],original=r['original'],
                            before=delta['before'],after=delta['after'],basis='',reference='',impact='',
                            source_checked=False,context_checked=False,status='')
    return out

def verify_changes(parent,result,confirm):
    expected=change_form(parent,result)
    reviews=confirm.get('change_reviews',{})
    exact(reviews,expected)
    for k,base in expected.items():
        item=reviews[k]
        exact(item,base)
        need(all(item[x]==base[x] for x in ('change','address','original','before','after')),k+' 변경 전후·원천 불일치')
        need(all(filled(item[x]) for x in ('basis','reference','impact')) and
             item['source_checked'] is True and item['context_checked'] is True and
             item['status'] in ('확인','재심'),k+' 원전·문맥 재대조 근거·영향·판정 필요')
    need(confirm.get('reread_ko') is True and confirm.get('rechecked_changes') is True,'D5 통독과 변경 재검토')
    for item in parent['items']:
        if item['decision']=='판단보류':
            need(filled(confirm.get('pending',{}).get(item['id'])),'협의 유보 영향 미확인 '+item['id'])

def d5_form(parent,raw):
    result=read(raw,parent,'D5')
    old=index(parent['notes'])
    new=index(result['notes'])
    reasons={k:'' for k in sorted(old.keys()|new.keys()) if k not in old or k not in new or
             new[k]['points']!=old[k]['points'] or any(p['start'] is None for p in new[k]['points'])}
    return dict(name='',sha256=sha(raw),read_all=False,notes_checked=False,reasons=reasons,
                reread_ko=False,rechecked_changes=False,change_reviews=change_form(parent,result),
                pending={item['id']:'' for item in parent['items'] if item['decision']=='판단보류'})

def issue_form(initial,d3,d4,d5):
    issues=source_issues(initial)
    for k,v in d3['confirmation'].get('pending',{}).items():
        need(filled(v),'D3 별도 미결 근거 누락')
        issues['D3/'+k]=v
    for item in d4['items']:
        if item['decision']=='판단보류':
            issues['D4/'+item['id']]=dict(target=item['target'],reason=item['reason'],impact=item['impact'],
                                          reopen=item['reopen'],d5=d5['confirmation']['pending'][item['id']])
    for k,item in d5['confirmation'].get('change_reviews',{}).items():
        if item['status']=='재심':
            issues['D5/'+k]=dict(change=item['change'],basis=item['basis'],impact=item['impact'])
    return {k:dict(origin=v,decision='',basis='',impact='',reference='',notice_id='',reopen='') for k,v in issues.items()}

def r_form(initial,d3,d4,d5):
    return dict(approved_by='',d5=stamp(d5),critical_open=None,impact='',issues=issue_form(initial,d3,d4,d5))

def verify_close(initial,d3,d4,d5,confirm):
    expected=issue_form(initial,d3,d4,d5)
    issues=confirm.get('issues',{})
    missing=sorted(set(expected)-set(issues))
    need(not missing,'원천 미결 판정 누락 · '+', '.join(missing))
    exact(issues,expected)
    notes=index(d5['notes'])
    for k,base in expected.items():
        item=issues[k]
        exact(item,base)
        need(item['origin']==base['origin'] and all(filled(item[x]) for x in ('basis','impact','reference')),
             k+' 원천 또는 근거·영향·출전 누락')
        need(item['decision'] in ('해결','학술적 유보') and item['impact'].strip() not in ('미상','불명','영향 미상','미확인'),
             k+' 미해결·영향 미상은 R 마감 불가')
        if item['decision']=='학술적 유보':
            note=notes.get(item['notice_id'])
            need(note and note['kind'] in ('역주','교감주') and filled(note['body']) and filled(item['reopen']),
                 k+' 독자 안내 주석과 재검토 조건 필요')
            target=base['origin']['target'] if k.startswith('D4/') else k.split('/')[1 if k.startswith('D5/') else -1]
            # 심의 식별값은 출현별로 보존하고, 독자 주석의 부착 대상만 구절로 찾는다.
            if k.startswith('D2/terms/'):
                target=target.partition('@')[0]
            if target in notes:
                target=notes[target]['segment']
            need(target in {note['segment'],*(p['segment'] for p in note['points'])},k+' 독자 안내 주석의 대상 불일치')
    need(filled(confirm.get('approved_by')) and confirm.get('d5')==stamp(d5) and
         type(confirm.get('critical_open')) is int and confirm['critical_open']==0 and filled(confirm.get('impact')),
         'R 미결·영향·승인 확인')
