"""독립독해·대조·판 등록 이후 전편 검사 → 재사용 가능한 선례 → 작업대 인계."""
from collections import defaultdict,Counter
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote
from tempfile import TemporaryDirectory
import os
import re
import edition_review as engine
from . import (ROOT, T, LIVE, NS, FILES, need, sha, digest, load, put, stamp, index, plain, data,
               validate, bundle, fingerprint, js, diff, now)
from . import independent as d, models
from .notes import render,read,position,source_link
from .headings import headings


MEMORY=T/'memory'
AID='D1-D2-한문대조본.md'
D3=FILES['D3']
D2='D2-개정연구본.md'
DELTA='D2-변경내역.md'
REVIEW='D1-D2-전체리뷰.md'
AUDIT='검사.json'
LEARN='재사용.json'
def title(row):
    hs=headings(row)
    return hs[0]['text'] if hs else row['id']

def anchor(text):
    return quote(text,safe='·')

def groups(rec):
    result=defaultdict(list)
    for a in rec['notes']:
        for k in dict.fromkeys([p['segment'] for p in a['points']]):
            result[k].append(a)
    return result

def doc(d1,old,final,details,report,live,kind):
    by=index(d1['rows'])
    before=index(old['rows'])
    edited=index(live['rows'])
    oldnotes=index(old['notes'])
    now_notes=index(final['notes'])
    scope=groups(final)
    scope_old=groups(old)
    rev=final.get('internal_revision',final['cycle'])
    n=final['unit']
    name={AID:'한문과 D1·D2 대조본',D2:'D2 동일 계열 AI 재검토본 · 연구본',DELTA:'D2 변경 내역과 교정 근거',REVIEW:'D1·D2 전편 작업 리뷰'}[kind]
    rows=report['rows']
    count=sum(x['changed'] for x in rows.values())
    counts=Counter(x['kind'] for x in report['notes'].values())
    base='기존 D2' if old['stage']=='D2' else 'D1'
    out=['# '+final['rows'][0]['original']+' · '+name,
        f"내부 연구본 · {rev} · 인간 감수 전 · {final['source']} · {len(rows)}구절",
        ' · '.join('['+label+']('+file+')' for label,file in [('한문 대조',AID),('D2 연구본',D2),('교정 근거',DELTA),
             ('전체 리뷰',REVIEW),('인간 감수 원고',D3)] if file!=kind),
        f"{base} 대비 역문 {count}곳 변경 · 주석 본문 {counts['본문 수정']}건 수정 · {counts['추가']}건 추가 · {counts['위치 재대조']}건 위치 재대조"]
    if kind==REVIEW:
        types=Counter(e for x in rows.values() for e in x['flags'])
        out += ['## 이번 검사의 적용 범위',
            '표제와 소자까지 D1·D2의 원문, 역문, 귀속과 주석 부착점을 대조했다. 아래 표지는 판정 근거를 다시 찾아갈 단서다. 사람의 전편 감수나 오류 건수를 뜻하지 않는다.',
            ' · '.join(f'{k} {v}곳' for k,v in types.items()) or '추가 경보 없음',
            '## 적용한 개선과 다음 대조',
            f"이번 판의 검색형 {len(report['watch'])}종과 구절별 근거를 기록했다. 다음 판의 독립독해와 초역 대조 후 겹치는 용례만 꺼낸다. 미결·반대 독법과 판 정보를 유지하며 번역을 자동 치환하지 않는다.",
            '원문이나 순서가 바뀌거나, 근거가 비거나, 옮긴 주석의 단어가 맞지 않으면 인계를 중단한다. 기존 편집과 겹치는 곳은 감수 원고의 편집을 우선한다.',
            '다음 대조부터 적용하는 재점검 규칙은 다음과 같다. 같은 원문에서 구역이 되풀이되는지 검사하고 주석 위치와 미결 사항을 다시 알린다.',
            ' · '.join(f'{k} {v}건' for k,v in Counter(x['test'] for x in report['rules']).items()) or '추가 재점검 규칙 없음']
    if kind==AID:
        out+=['읽기 전용입니다. 편집은 인간 감수 원고에만 합니다. 아래 차이는 연동한 시점 기준입니다.']
    def affected(k):
        return rows[k]['changed'] or rows[k]['affected'] or details[k].get('hold') or any(a!=now_notes.get(a['id']) for a in scope_old[k])
    shown=[r for r in final['rows'] if kind!=DELTA or affected(r['id'])]
    out+=['## 목차','\n'.join(('  ' if r.get('parent') else '')+
          f"- [{r['id'].split('-')[-1]} · {title(r)}](#{anchor(title(r))})" for r in shown) or '변경 없음']
    for r in shown:
        k=r['id']
        own=details[k]
        target=title(edited[k]) if headings(edited[k]) else k.lower()
        href=f"[D3 같은 구절]({D3}#{anchor(target)})"
        out.extend([f'<a id="{k.lower()}"></a>\n\n## {title(r)}',
                    '> '+r['original'], source_link(final,r)+f' · {k} · '+href])
        if kind==AID:
            out+=['**D1 AI 초역**',by[k]['ko']]
        if kind==DELTA or (kind in (AID,REVIEW) and rows[k]['changed'] and base!='D1'):
            out+=['**'+base+'**',before[k]['ko']]
        if kind==REVIEW:
            out+=[' · '.join(rows[k]['flags']) or '전편 대조', '**D1**　'+by[k]['ko']]
        out+=['**D2 동일 계열 AI 재검토본**',r['ko']]
        if kind in (AID,DELTA) and r['ko']!=edited[k]['ko']:
            out+=['**기존 인간 편집 유지 · 원고에서 재심**　'+edited[k]['ko']]
        if kind!=D2:
            if kind in (REVIEW,AID):
                for label,field in [('독립독해','first_reading'),('경쟁 독법','alternative'),('선독 의문','doubt')]:
                    if own.get(field):
                        out.append('**'+label+'**　'+own[field])
            out+=['**대조 판단**　'+own['basis'],'**근거**　'+own['source']]
            if kind==REVIEW:
                out+=['**기존 검토 질문**　'+s for s in own.get('prior_questions',[])]
                out+=['**다음 대조에서 확인**　'+v['test'] for v in report['rules'] if v['segment']==k]
                if own.get('terms'):
                    out+=['**다음 번역에서 검색할 말**　'+' · '.join(dict.fromkeys(own['terms']))]
        if own.get('comment'):
            out+=['**상세 해설**　'+own['comment']]
        if own.get('hold'):
            out+=['**인간 감수에서 재심**　'+own['hold']]
        if kind!=REVIEW:
            for a in scope[k]:
                label=a['id']
                prev=oldnotes.get(label)
                if kind==DELTA and prev==a:
                    continue
                tag=report['notes'][label]['kind']
                if prev and prev['body']!=a['body'] and kind in (AID,DELTA):
                    out+=['**이전 '+prev['kind']+'**　'+prev['body']]
                if kind in (AID,DELTA) and a['id'] in details and a['segment']!=k:
                    out+=['**원서주 대조 근거**　'+details[a['segment']]['basis']]
                out+=[f"**{a['kind']} · {a.get('lemma','')} · {label} · {tag}**　{a['body']}",
                      f"근거　{a['source']} · 대상 {a['segment']}"]
            for a in scope_old[k]:
                if a['id'] not in now_notes:
                    out+=['**이전 주석 삭제**　'+a['body']]
    return '\n\n'.join(out)+'\n'

def merge(old,new,raw):
    """3자 대조. 기존 사람이 편집한 각 단위와 메모를 우선한다."""
    human=read(raw,old,'D3')
    before=index(old['rows'])
    final=deepcopy(new)
    rows=index(final['rows'])
    changed=[]
    for h in human['rows']:
        k=h['id']
        if h!=before[k]:
            if h!=rows[k]:
                changed.append(k)
            rows[k].clear()
            rows[k].update(deepcopy(h))
    prev,indexed=index(old['notes']),index(human['notes'])
    annotations=index(final['notes'])
    for k in prev.keys()-indexed.keys():
        annotations.pop(k,None)
        changed.append(k)
    for k,ann in indexed.items():
        if prev.get(k)!=ann:
            annotations[k]=deepcopy(ann)
            changed.append(k)
    for k,ann in annotations.items():
        for p in ann['points']:
            ko=rows[p['segment']]['ko']
            if p['text_sha256']!=sha(ko):
                x=p['anchor']
                need(x and ko.count(x)==1,'자동 병합 중지 · 주석과 사람 편집 충돌 '+k)
                p.update(start=ko.index(x),end=ko.index(x)+len(x),text_sha256=sha(ko))
        if k in rows:
            need(rows[k]['ko']==ann['body'],'소자 병합 충돌 '+k)
    order={k:i for i,k in enumerate(rows)}
    final['notes']=sorted(annotations.values(),key=lambda x:position(x,order))
    # 부모는 검증한 D2로 고정하고 편집분만 입력 칸에 이식한다.
    draft=render(final,'D3',human['memos']).replace('<!-- 부모 '+stamp(final)+' -->','<!-- 부모 '+stamp(new)+' -->',1)
    checked=read(draft.encode(),new,'D3')
    need(plain(checked)==plain(final) and checked['memos']==human['memos'],'감수 편집 보존 실패')
    return draft,checked,changed

def prior_cases(src):
    hits={}
    for root in sorted(MEMORY.glob('*/*/*/manifest.json')):
        path=root.parent
        validate(path)
        store=load(path/LEARN)
        for r in src['rows']:
            for item in engine.recall(store,r['original'],r.get('ko')):
                hits.setdefault(r['id'],[]).append(dict(edition=path.name,**item))
    return hits

def recall_for_review(run,create=True):
    d1,reply,head=d.opened(run)
    dest=d.directory(run)/'대조후연구'
    if not dest.exists():
        need(create,'고정된 자료 대조 기록 없음')
        d.permission(d1)
        cases=prior_cases(d1)
        out=['# 선독 고정 후 확인할 과거 용례','인간 확정 전의 검토 자료다. 출전과 문맥을 다시 확인하고 이번 대조표에 판단 근거를 적는다.']
        for k,hits in cases.items():
            out.append('## '+k)
            for hit in hits:
                a=hit['case']
                out.extend(['### '+a['segment']+' · '+hit['edition']+' · '+hit['match'],
                  ' · '.join(hit['terms']+hit['warnings']) or '원문 대조',a['original'],a['d2'],a['basis'],
                  a['source'],'경쟁 독법　'+(a['alternative'] or '별도 기록 없음'),
                  '재심　'+(a['pending'] or '별도 기록 없음')])
        bundle(dest,{'출현.json':cases,'선례.md':'\n\n'.join(out)+'\n'},dict(comparison=head,stage='D1 대조 후',auto_adopt=False))
    m=validate(dest)
    need(m['comparison']==head and m['auto_adopt'] is False,'독립 대조 범위 불일치')
    return dest/'출현.json'

def inspect(d1,old,final,details):
    report=engine.audit(d1,final,details,old)
    need(report['auto_adopt'] is False and len(report['assets'])==len(final['rows']),'리뷰 범위 확인')
    # 모든 원문을 재입력해 새로 얻은 어휘와 근거의 재검색을 검사한다.
    previous=index(old['rows'])
    for r in final['rows']:
        prior=previous[r['id']]['ko']
        hits=engine.recall(report,r['original'],prior)
        expected=[x['test'] for x in report['rules'] if x['segment']==r['id']]
        need(any(x['case']['segment']==r['id'] and x['match']=='동일 검색형' and x['warnings']==expected for x in hits),
             '자산 재검색 실패 '+r['id'])
    return report

def save_memory(final,report):
    require=final.get('internal_revision',stamp(final))
    directory=MEMORY/d.work_of(final)/final['cycle']/require
    if not directory.exists():
        bundle(directory,{LEARN:report},dict(stage='검토 전용',created=now(),parent=stamp(final),auto_adopt=False))
    m=validate(directory)
    need(m['parent']==stamp(final) and load(directory/LEARN)==report,'전편 검토 이력 불일치')
    return directory


def outputs(d1,old,final,details,report,desk=None):
    # 구조·주석·출현 검사를 마친 뒤에만 D3 원고를 만든다.
    if desk is None:
        draft=render(final,'D3')
        live=read(draft.encode(),final,'D3')
        preserved=[]
    else:
        draft,live,preserved=merge(old,final,desk)
    files={f:doc(d1,old,final,details,report,live,f) for f in [AID,DELTA,REVIEW,D2]}
    files[D3]=draft
    need(files[AID].count('**D2 동일 계열 AI 재검토본**')==len(final['rows']),'대조본 누락')
    return {name:data(value) for name,value in files.items()},preserved

def commit_batch(edits,backup):
    """검사 후 쓰기. 중간 경합 시 같은 실행의 미편집 파일만 복원한다."""
    from .migrate import replace_checked
    paths=[path for path,_,_ in edits]
    need(len(paths)==len(set(paths)),'중복 대상')
    def same(p,raw):
        return not p.is_symlink() and (not p.exists() if raw is None else p.is_file() and p.read_bytes()==raw)
    for p,old,new in edits:
        need(same(p,old),'갱신 전 파일 변경 '+p.name)
    done=[]
    try:
        for i,(p,old,new) in enumerate(edits):
            if old==new:
                continue
            if old is None:
                p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('xb') as f:
                    f.write(new)
            else:
                replace_checked(p,sha(old),new,backup/(str(i)+'.before'))
            done.append((p,old,new))
        need(all(same(p,new) for p,old,new in edits),'저장 경합 · 파일 재확인')
    except BaseException:
        for i,(p,old,new) in enumerate(reversed(done)):
            if same(p,new):
                if old is None:
                    p.unlink()
                else:
                    replace_checked(p,sha(new),old,backup/(str(i)+'.reverted'))
        raise

def link_new(final):
    """통상 D2 등록 후 자동 실행. 새 편은 주기별 작업대를 분리한다."""
    d1=d.verify_d2(final)
    k=models.scope(d.work_of(final),final['cycle'],'D2')
    models.linked(k,final)
    models.linked(dict(k,stage='D1'),d1)
    run=final['independent']['run']
    prior=load(recall_for_review(run,create=False))
    initial=index(d.opened(run)[1]['rows'])
    form=load(d.directory(run)/'04/대조판정.json')
    choices=form['terms']['entries']
    by=defaultdict(list)
    for ident,x in choices.items():
        by[x['location']['segment']].append((ident,x))
    review={}
    for rid,x in form['rows'].items():
        terms=by[rid]
        precedent=form['earlier']['rows'].get(rid)
        reason=x['basis']+(' 과거 용례 대조　'+precedent['basis'] if precedent else '')
        review[rid]=dict(basis=reason,source=x['source'],
            terms=[z['location']['search'] for _,z in terms],
            first_reading=initial[rid]['reading'],doubt=initial[rid]['doubt'],
            prior_questions=[h['case']['segment']+' · '+w for h in prior.get(rid,[]) for w in h['warnings']],
            alternative=' / '.join(filter(None,[initial[rid]['alternative']]+[z['alternative'] for _,z in terms])),
            hold=' / '.join(v for label,v in final['pending'].items()
                      if label.split('/')[-1].partition('@')[0]==rid or
                         label in ['terms/'+i for i,_ in terms] or
                         (label.startswith('notes/') and any(a['id']==label[6:] and a['segment']==rid
                                for a in d1['notes']+final['notes']))),
            comment=' '.join(z['location']['text']+' · '+z['basis'] for _,z in terms))
    report=inspect(d1,d1,final,review)
    for item in report['assets']:
        item['evidence']=[dict(z,quotes=[form['references'][i-1] for i in z['evidence']])
                          for _,z in by[item['segment']]]
    report['precedents']=form['earlier']
    report['notes_review']=form['notes']
    report['d1_review']=form['materials']
    report['independent_questions']=form['questions']
    # 새로 축적된 근거도 등록 전 다시 읽을 수 있어야 한다.
    save_memory(final,report)
    if final.get('rule') == '0.10':
        from v10.flow import prepare
        return prepare(d1,final,review,report,desk=T/'review10'/d.work_of(final)/final['cycle'])
    from . import policy
    need(policy.rule_for(final)==policy.RULE, '지원하지 않는 작업대 규칙')
    desk=T/'human'/('FRONT' if final['unit'] in NS else 'WORK')/final['unit']/final['cycle']
    marker=desk/'동기화.json'
    if marker.is_file():
        record=load(marker)
        need(record['parent']==stamp(final) and record['audit']==fingerprint(report) and
             set(record['generated'])=={AID,D2,DELTA,REVIEW} and all(digest(desk/x)==h for x,h in record['generated'].items()),
             '사람 편집 또는 부모판 충돌 · 기존 작업대 보존')
        read((desk/D3).read_bytes(),final,'D3')
        return desk
    files,_=outputs(d1,d1,final,review,report)
    files['동기화.json']=data(dict(parent=stamp(final),audit=fingerprint(report),
                            generated={k:sha(v) for k,v in files.items() if k!=D3},d3_initial=sha(files[D3])))
    commit_batch([(desk/k,None,v) for k,v in files.items()],ROOT/'backups'/'link'/run)
    return desk

def find_cases(query):
    need(isinstance(query,str) and query.strip(),'어휘·구절·전거 입력')
    for m in sorted(MEMORY.glob('*/*/*/manifest.json')):
        meta=validate(m.parent)
        store=load(m.parent/LEARN)
        for item in store['assets']:
            if query in js(item) or query in item['original'].replace('·','').replace('。',''):
                yield dict(unit=store['unit'],cycle=store['cycle'],edition=m.parent.name,
                           parent=meta['parent'],case=item,auto_adopt=False)

def main(argv):
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('search').add_argument('query')
    sub.add_parser('retry').add_argument('record',type=Path)
    sub.add_parser('recall').add_argument('run')
    a=p.parse_args(argv)
    if a.action=='search':
        print(data(list(find_cases(a.query))).decode(),end='')
    elif a.action=='retry':
        print(link_new(load(a.record)))
    else:
        print(recall_for_review(a.run))
