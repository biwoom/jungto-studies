"""읽기 전용 대조와 인간 감수 원고. 기존 본문·각주·목차 검사기를 이용한다."""
from v05 import notes, index, diff, sha, need, stamp
from . import desk
from v05.headings import headings, heading_block, toc
from v05.independent import filled, exact

VERDICTS = ('전면수용', '부분수용', '불수용', '판단보류', '제3안 채택')
NAMES = {'D4': '인간 1차 전편 감수 · 원문 정합성', 'D5': '인간 2차 전편 감수 · 한국어 윤문'}


def legacy(parent, stage):
    # v0.5의 보호 영역을 유지하되 단계명, 이전 작업대 전용 링크만 바꾼다.
    frame = notes.render(parent, stage)
    title, info, guide, rest = frame.split('\n\n', 3)
    title = title.replace(stage+' '+notes.REVIEW_LABEL[stage]+' · ', stage+' '+NAMES[stage]+' · ')
    clean = rest[rest.index('<!-- 부모 '):]
    marker, body = clean.split('## 목차\n\n', 1)
    marker = marker.split('\n\n', 1)[0]
    info = f"『정토십요』 · {parent['rows'][0]['address']}부터 · {parent['source']} · 양식 v0.5"
    return '\n\n'.join([title, info, guide, '[감수 근거](근거.md)', marker.rstrip(),
                        '## 목차\n\n'+body])


def render(parent, stage):
    cover, body = legacy(parent, stage).split('## 목차\n\n',1)
    cover = cover.replace('[감수 근거](근거.md)', '[단계 안내](00-감수안내.md) · [감수 근거](근거.md)'+
                          (' · [먼저 한국어 통독](D4-C-한국어.md)' if stage=='D5' else ''))
    return cover+'## 목차\n\n'+_navigation(body, parent)


def _navigation(body, parent, restore=False):
    """옵시디언 블록 ID와 원문 링크만 변환하고 보호 영역 검사는 원래 파서에 맡긴다."""
    toc_text, sep, main=body.partition('\n\n<a id="')
    need(sep,'원고의 목차와 구절 경계를 확인하세요')
    children={}
    for r in parent['rows']:
        if r.get('parent'):
            children.setdefault(r['parent'],[]).append(r)
    for row in parent['rows']:
        rid=row['id']
        old='](#'+rid.lower()+')'
        new='](#^'+desk.block(rid)+')'
        toc_text=toc_text.replace(new,old) if restore else toc_text.replace(old,new)
        prefix='> '+row['original']+'\n\n'
        original=prefix+notes.source_link(parent,row)+'\n\n'
        extra=''.join('> 소자 '+r['id']+'　'+r['original']+'\n\n' for r in children.get(rid,[]))
        current=prefix+extra+desk.point(row,parent)+'\n\n'
        if restore:
            need(main.count(current)==1,rid+' 원문·소자·면열·근거 링크 확인')
            main=main.replace(current,original,1)
        else:
            main=main.replace(original,current,1)
        if rid in children:
            for child in children[rid]:
                oldref=f"원서주 {child['id']}의 역문은 [해당 문단](#{rid.lower()})"
                newref=f"원서주 {child['id']}의 역문은 [해당 문단](#^{desk.block(rid)})"
                main=main.replace(newref,oldref) if restore else main.replace(oldref,newref)
    return toc_text+sep+main


def read(raw, parent, stage):
    text = raw.decode().replace('\r\n', '\n')
    public, sep, body = text.partition('## 목차\n\n')
    need(sep, '원고 목차 확인')
    if '](00-감수안내.md)' in public:
        need(public == render(parent,stage).partition(sep)[0], '원고 표지·단계·부모판 확인')
        body=_navigation(body,parent,restore=True)
    else:
        need(public == legacy(parent,stage).partition(sep)[0], '원고 표지·단계·부모판 확인')
    original = notes.render(parent, stage).partition(sep)[0]
    rec = notes.read((original + sep + body).encode(), parent, stage)
    rec['manuscript_sha256'] = sha(raw)
    return rec


def extracts(rec, *, old=False):
    refs, done = notes.layout(rec), set()
    original_notes = index(rec['notes'])
    rows = [r for r in rec['rows'] if old or r['id'] not in original_notes]
    contents = toc(rows, draft=False)
    if not old:
        from urllib.parse import quote
        from collections import Counter
        from v05.headings import anchor
        names = Counter(h['text'].casefold() for row in rows for h in headings(row))
        for row in rows:
            for i,h in enumerate(headings(row)):
                key = anchor(row,i)
                dest = (quote(h['text']) if names[h['text'].casefold()]==1
                        else '^'+desk.block(key))
                contents=contents.replace('](#'+key+')','](#'+dest+')')
    reading = ['# '+rec['stage']+' 읽기본', '## 차례', contents]
    parallel = ['# '+rec['stage']+' 대역본', '## 차례', contents]
    for r in rec['rows']:
        if r['id'] in original_notes:
            continue
        title = heading_block(r, draft=False)
        text = notes.marked(r, refs, done, draft=False)
        if not old:
            for i,h in enumerate(headings(r)):
                key = anchor(r,i)
                marker = '<a id="'+key+'"></a>\n\n'
                if names[h['text'].casefold()]==1:
                    title,text=title.replace(marker,''),text.replace(marker,'')
                else:
                    heading = '#' * h['level']+' '+h['text']
                    target = heading+' ^'+desk.block(key)
                    title=title.replace(marker+heading,target)
                    text=text.replace(marker+heading,target)
            if not headings(r):
                title=''
        reading.extend((title, text))
        parallel.extend((title, '> '+r['original']+' · '+r['address']))
        parallel.extend('> '+x['original']+' · '+x['id'] for x in rec['rows']
                        if x.get('parent') == r['id'] and x['id'] in original_notes)
        parallel.append(text)
    need(done == set(original_notes), '읽기본 각주 누락')
    note_list = ['# '+rec['stage']+' 각주 모음']
    for x in rec['notes']:
        note_list.append('## '+x['id']+' · '+x['kind']+'\n\n'+x['body']+'\n\n'+x['source'])
    return {name+'.md': '\n\n'.join(blocks)+'\n' for name, blocks in
            (('읽기본', reading), ('대역본', parallel), ('각주모음', note_list))}


def delta(parent, rec):
    return {x['id']+('/headings' if x.get('field') else ''): x for x in diff(parent, rec)}


def human_form(parent, stage, raw):
    rec = read(raw, parent, stage)
    changes = delta(parent, rec)
    prior = index(parent['notes'])
    return dict(name='', read_all=False, source_checked=False, notes_checked=False,
                read_korean=False, targets=list(dict.fromkeys([r['id'] for r in rec['rows']+rec['notes']])),
                sha256=sha(raw), parent=stamp(parent),
                reasons={k: '' for k in changes},
                note_sources={n['id']: '' for n in rec['notes']
                              if n['id'] not in prior or prior[n['id']]['body'] != n['body']})


def signed(entry, parent, stage, raw):
    template = human_form(parent, stage, raw)
    signed = entry['human']
    exact(signed, template)
    for field in ('sha256', 'parent', 'targets'):
        need(signed[field] == template[field], '확인 원고 해시·부모·범위 불일치')
    need(filled(signed['name']) and all(signed[k] is True for k in ('read_all','source_checked','notes_checked'))
         and (stage != 'D5' or signed['read_korean'] is True), '당사자의 전편·각주·원전·윤문 확인 필요')
    for field in ('reasons','note_sources'):
        exact(signed[field], template[field])
        need(all(filled(v) for v in signed[field].values()), '변경 사유 및 각주 출전 확인')
    rec = read(raw, parent, stage)
    for n in rec['notes']:
        if n['id'] in signed['note_sources']:
            n.update(source=signed['note_sources'][n['id']], status='확인')
    rec.pop('memos')
    return rec


def decision_form(key, target, stage):
    return dict(id=key, target=target, stage=stage, verdict='', reason='', evidence='', final='',
                dissent=None, dissent_id='', dissent_basis='', severity='', resolved=None,
                reopen='', owner='', impact='', accepted='', excluded='', unresolved='')


def contents(rec):
    return {**{x['id']: x['ko'] for x in rec['rows']}, **{x['id']: x['body'] for x in rec['notes']},
            **{x['id']+'/headings': '\n'.join(h['text'] for h in headings(x)) for x in rec['rows']}}


def decisions(template, given, rec, stage, *, legacy=False):
    exact(given, template)
    result = []
    actual = contents(rec)
    old = index(rec['notes'])
    for key, spec in template.items():
        row = given[key]
        fields=('accepted','excluded','unresolved')
        if legacy and all(f not in row for f in fields):
            spec={k:v for k,v in spec.items() if k not in fields}
        exact(row, spec)
        if 'accepted' in spec:
            if row['verdict']=='부분수용':
                need(all(filled(row[k]) for k in fields)
                     and '없음' not in (row['accepted'].strip(), row['excluded'].strip())
                     and len({''.join(row[k].split()) for k in fields})==3,
                     key+' 부분수용의 수용·기각·미결 범위를 구분하세요. 미결이 없으면 없음')
            else:
                need(all(row[k]=='' for k in fields), key+' 부분수용에만 범위를 입력하세요')
        target = spec['target']
        need(all(row[k] == spec[k] for k in ('id','target','stage')) and row['verdict'] in VERDICTS,
             key+' 제안·처분 확인')
        need(filled(row['reason']) and filled(row['evidence']) and filled(row['impact'])
             and type(row['resolved']) is bool and type(row['dissent']) is bool
             and row['severity'] in ('중대','일반'), key+' 판정·근거·영향 및 이설 여부 확인')
        need(row['final'] == actual.get(target, ''), key+' 적용된 최종 문안과 처분 대조')
        held = row['verdict'] == '판단보류' or (row['verdict']=='부분수용'
                and row.get('unresolved','없음').strip()!='없음')
        if held or not row['resolved']:
            need(row['severity'] != '중대' and row['resolved'] is False and held
                 and filled(row['reopen']) and filled(row['owner']), key+' 중대 미결 차단·보류 재개 조건 확인')
        if row['dissent']:
            ref = old.get(row['dissent_id'])
            segment = target.split('/')[0]
            if segment in old:
                segment = old[segment]['segment']
            need(ref and ref['kind'] in ('역주','교감주') and filled(row['dissent_basis'])
                 and segment in {ref['segment'], *(p['segment'] for p in ref['points'])},
                 key+' 해당 구절의 역주·교감주에 이설과 전거 연결 필요')
        else:
            need(not row['dissent_id'], key+' 이설 표지 불일치')
        result.append(row)
    return result
