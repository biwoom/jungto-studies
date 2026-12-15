"""읽기 전용 대조와 인간 감수 원고. 기존 본문·각주·목차 검사기를 이용한다."""
from v05 import notes, index, diff, sha, need, fingerprint, plain, stamp, js
from v05.headings import headings, heading_block, toc
from v05.independent import filled, exact

VERDICTS = ('전면수용', '부분수용', '불수용', '판단보류', '제3안 채택')
NAMES = {'D4': '인간 1차 전편 감수 · 원문 정합성', 'D5': '인간 2차 전편 감수 · 한국어 윤문'}


def render(parent, stage):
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


def read(raw, parent, stage):
    text = raw.decode().replace('\r\n', '\n')
    public, sep, body = text.partition('## 목차\n\n')
    need(sep and public == render(parent, stage).partition(sep)[0], '원고 표지·단계·부모판 확인')
    original = notes.render(parent, stage).partition(sep)[0]
    rec = notes.read((original + sep + body).encode(), parent, stage)
    rec['manuscript_sha256'] = sha(raw)
    return rec


def extracts(rec):
    refs, done = notes.layout(rec), set()
    original_notes = index(rec['notes'])
    reading = ['# '+rec['stage']+' 읽기본', '## 차례', toc(rec['rows'], draft=False)]
    parallel = ['# '+rec['stage']+' 대역본', '## 차례', toc(rec['rows'], draft=False)]
    for r in rec['rows']:
        if r['id'] in original_notes:
            continue
        title = heading_block(r, draft=False)
        text = notes.marked(r, refs, done, draft=False)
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


def evidence_text(state, stage):
    root = state['root']
    out = ['# '+stage+' 감수 근거', '내부 대조 자료 · 수정은 해당 원고에서만 진행한다.']
    for rid, row in index(root['d2']['rows']).items():
        d1 = index(root['d1']['rows'])[rid]
        out.extend(['## '+rid+' · '+row['address'], '> '+row['original'],
                    '**D1**　'+d1['ko'], '**D2**　'+row['ko']])
        for label in ('d1', 'd2'):
            for n in root[label]['notes']:
                if n['segment'] == rid:
                    out.append(label.upper()+' · '+n['id']+'　'+n['body']+'　'+n['source'])
        if rid in root['review']:
            out.append('검토 근거　'+js(root['review'][rid]))
    out.append('## D3 교차감수와 토론')
    for key in ('D3-A', 'D3-B', 'D3-C'):
        entry = state['completed'][key]
        if key == 'D3-C':
            out.extend('**'+k+'**　'+js(v) for k,v in entry['input']['topics'].items())
        else:
            out.extend(js(x) for x in entry['report']['items'])
            out.extend(k+'　'+v for k,v in entry['report'].get('replies', {}).items())
    out.append('## 관련 판단과 재심')
    out.extend(js(x) for x in state['decisions'])
    if state.get('reopen'):
        out.append(js(state['reopen']))
    return '\n\n'.join(out)+'\n'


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
                reopen='', owner='', impact='')


def contents(rec):
    return {**{x['id']: x['ko'] for x in rec['rows']}, **{x['id']: x['body'] for x in rec['notes']},
            **{x['id']+'/headings': '\n'.join(h['text'] for h in headings(x)) for x in rec['rows']}}


def decisions(template, given, rec, stage):
    exact(given, template)
    result = []
    actual = contents(rec)
    old = index(rec['notes'])
    for key, spec in template.items():
        row = given[key]
        exact(row, spec)
        target = spec['target']
        need(all(row[k] == spec[k] for k in ('id','target','stage')) and row['verdict'] in VERDICTS,
             key+' 제안·처분 확인')
        need(filled(row['reason']) and filled(row['evidence']) and filled(row['impact'])
             and type(row['resolved']) is bool and type(row['dissent']) is bool
             and row['severity'] in ('중대','일반'), key+' 판정·근거·영향 및 이설 여부 확인')
        need(row['final'] == actual.get(target, ''), key+' 적용된 최종 문안과 처분 대조')
        if row['verdict'] == '판단보류' or not row['resolved']:
            need(row['severity'] != '중대' and row['resolved'] is False and row['verdict'] == '판단보류'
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
