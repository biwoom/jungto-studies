"""내부 감수자의 구절별 대조와 협의. 기록 전체를 직렬화하지 않고 읽을 항목만 골라 쓴다."""
from collections import defaultdict
import re

from v05 import index
from v05.headings import headings
from . import edit
from .desk import block, describe


def _text(value):
    """인용문을 한 줄의 평문으로 둔다. 외부 회신의 링크·임베드·주석도 실행하지 않는다."""
    if not isinstance(value, str):
        return ''
    line = ' '.join(value.split())
    return re.sub(r'[&<>\\\x60*_{}\[\]()#!|~^=%$]', lambda m: f'&#{ord(m[0])};', line).replace('://', '&#58;//')


def _fields(out, row, **labels):
    lines = [f'- **{label}**　{_text(row[key])}' for key, label in labels.items() if _text(row.get(key))]
    if lines:
        out.append('\n'.join(lines))


def _segments(note):
    return dict.fromkeys([note['segment'], *(p['segment'] for p in note['points'])])


def _targets(records):
    result = defaultdict(dict)
    for rec in records:
        for row in rec['rows']:
            result[row['id']][row['id']] = None
        for note in rec['notes']:
            result[note['id']].update(_segments(note))
    return result


def _edition(out, label, row, notes):
    out.append('### '+label)
    for h in headings(row):
        out.append(f"**소제목**　{_text(h['text'])} · {h['level']}단계 · {h['offset']}자 뒤")
    out.append(_text(row['ko']))
    for n in notes:
        points = ' / '.join(f"{_text(p['segment'])} · {p['end']}자 뒤" for p in n['points'])
        out.append(f"**{_text(n['kind'])} {_text(n['id'])}**　{_text(n['body'])}")
        _fields(out, n, source='출전')
        out.append('부착점　'+points)


def _review(out, root, rid, targets, assets):
    record = root['report']
    material = root['d1'].get('materials', {})
    out.append('### D1·D2 검토 근거')
    for key, label in [('decisions','독법'), ('terms','용어'), ('supplements','보충'), ('pending','미결')]:
        _fields(out, material.get(key, {}), **{rid:'D1 '+label})
        _fields(out, record.get('d1_review', {}), **{key+'/'+rid:'D2의 '+label+' 검토'})
    detail = root['review'][rid]
    if isinstance(detail, dict):
        _fields(out, detail, first_reading='D2 독립 독해', doubt='선독 의문', alternative='경쟁 독법',
                basis='대조 판단', source='출전', comment='어휘 근거', hold='미결')
        for question in detail.get('prior_questions', []):
            out.append('앞선 대조의 질문　'+_text(question))
    else:
        out.append(_text(detail))
    _fields(out, record.get('independent_questions', {}).get(rid, {}), decision='의문 판정', basis='판정 근거')
    for x in assets.get(rid, {}).get('evidence', []):
        _fields(out, x['location'], text='대조어')
        _fields(out, x, reading='독법', alternative='다른 독법', basis='근거', decision='판단', reopen='재개 조건')
        for quote in x.get('quotes', []):
            _fields(out, quote, source='전거', locator='위치', quote='인용', judgment='검토')
    for k in targets:
        item = record.get('notes_review', {}).get(k)
        if item:
            _fields(out, item, verdict='각주 '+_text(k), basis='근거', source='출전', pending='미결')
    for flag in record.get('rows', {}).get(rid, {}).get('flags', []):
        out.append('전편 검사　'+_text(flag))


def _cross(out, completed, rid, targets):
    a = completed['D3-A']['report']
    b = completed['D3-B']['report']
    topics = completed['D3-C']['input']['topics']
    out.append('### D3 독립 선독과 교차검토')
    _fields(out, completed['D3-read']['report']['reading'][rid], reading='독립 선독', basis='선독 근거')
    for k in targets:
        if k in a['coverage']:
            out.append(f"{_text(k)} · A {_text(a['coverage'][k])} · B {_text(b['coverage'][k])}")
    for x in completed['D3-B'].get('basis', []):
        if x['segment'] == rid:
            _fields(out, x, ref='대상 지적', quote='추가 인용', reference='전거', counter='주모델 반론')
    for label, report in [('D3-A 지적', a), ('D3-B 추가 제안', b)]:
        for item in report['items']:
            if item['target'] not in targets:
                continue
            key = item['id']
            title = f"#### {label} · {_text(key)} · {_text(item['target'])}"
            if 'heading_index' in item:
                title += f" · 소제목 {int(item['heading_index'])+1}"
            out.append(title)
            _fields(out, item, zh='원문', ko='대조 문안', issue='논점', basis='근거', reference='전거',
                    alternative='제안', uncertainty='불확실성')
            if key in b['relation']:
                out.append('**D3-B 답변 · '+_text(b['relation'][key])+'**　'+_text(b['replies'][key]))
            out.append('**D3-C 토론**')
            _fields(out, topics[key], argument='주장', counter='반론', evidence='검토 근거',
                    alternative='수정 후보', impact='영향', question='남은 질문')


def evidence(s):
    root, completed = s['root'], s['completed']
    records = {'D1': root['d1'], 'D2': root['d2']}
    if 'D4-C' in completed:
        records['D4-C'] = completed['D4-C']['record']
    rows = {label:index(rec['rows']) for label, rec in records.items()}
    notes = defaultdict(list)
    for label, rec in records.items():
        for n in rec['notes']:
            for k in _segments(n):
                notes[label, k].append(n)
    assets = {x['segment']:x for x in root['report'].get('assets', [])}
    owners = _targets(records.values())
    out = ['# 구절별 감수 근거', '[단계 안내](00-감수안내.md) · [원고](원고.md) · 읽기 전용',
           '독법과 제안은 원전과 대조합니다. 최종 문안은 인간 감수자가 결정합니다.']
    _fields(out, completed['D3-C']['input'], summary='D3-C 전편 토론 요지')
    _fields(out, completed.get('D4-C', {}).get('input', {}), discussion='D4-C 협의 요지', reopened_basis='재심 결과')
    _fields(out, s.get('reopen', {}), reopen='D5에서 돌려보낸 D4 재심 대상과 근거')
    pending = defaultdict(list)
    for key, text in root['d2'].get('pending', {}).items():
        ids = owners.get(key.rsplit('/', 1)[-1].partition('@')[0], {})
        for rid in ids or [None]:
            pending[rid].append('D2 미결 · '+_text(key)+'　'+_text(text))
    out.extend(pending[None])
    for rid, row in rows['D2'].items():
        out.extend(['## '+rid, f"[원고로](원고.md#^{block(rid)}) · [단계 안내](00-감수안내.md)",
                    _text(row['address'])+' · '+_text(row['layer'])+'　'+_text(row['original'])])
        targets = dict.fromkeys([rid, *(n['id'] for label in records for n in notes[label, rid])])
        for label in records:
            _edition(out, label, rows[label][rid], notes[label, rid])
        _review(out, root, rid, targets, assets)
        out.extend(pending[rid])
        _cross(out, completed, rid, targets)
        for item in s['decisions']:
            if item['target'].split('/')[0] in targets:
                out.append('### '+_text(item['stage'])+' 판정 · '+_text(item['id'])+' · '+_text(item['verdict']))
                _fields(out, item, target='대상', reason='판정 이유', evidence='근거', final='적용 문안',
                        impact='영향', accepted='수용 범위', excluded='기각 범위', unresolved='미결 범위',
                        dissent_id='이설 각주', dissent_basis='이설 근거', reopen='재심 조건')
    return '\n\n'.join(out)+'\n'


def consultation(s):
    stage, completed = s['next'][:2], s['completed']
    a, b = completed[stage+'-A'], completed[stage+'-B']['input']
    human = a['input']['human']
    owners = _targets([s['root']['d2'], s['parent'], a['record']])

    def links(target):
        return ' · '.join(f'[{rid} 근거](근거.md#{rid})' for rid in owners[target.split('/')[0]])

    out = ['# '+stage+'-C · 인간 감수자와 주모델의 협의',
           '[단계 안내](00-감수안내.md) · [원고](원고.md) · [구절별 근거](근거.md) · 읽기 전용',
           'A에서 인간 감수자가 원전·전편·각주를 확인했고 B에서 주모델이 전편을 독립적으로 다시 대조했습니다.']
    _fields(out, b, summary='B 전편 대조 요지', reopen='재심 사유')
    _fields(out, s.get('reopen', {}), reopen='앞선 D5의 재심 요청')
    changes = edit.delta(s['parent'], a['record'])
    out.append('## A의 변경과 B의 재검증')
    if not changes:
        out.append('A의 변경 없음')
    for key, change in changes.items():
        out.extend(['### '+stage+'-A-'+_text(key), links(key), describe(change)])
        _fields(out, human['reasons'], **{key:'A 변경 이유'})
        _fields(out, human['note_sources'], **{key:'각주 출전'})
        _fields(out, b['checks'][key], evidence='B 대조 근거', effect='영향')
    out.append('## B의 제안')
    if not b['items']:
        out.append('추가 제안 없음')
    for item in b['items']:
        out.extend(['### '+_text(item['id'])+' · '+_text(item['target']), links(item['target'])])
        _fields(out, item, issue='논점', basis='근거', alternative='제안', uncertainty='불확실성', impact='영향')
    if stage == 'D4':
        out.append('## D3에서 인계한 쟁점')
        topics = completed['D3-C']['input']['topics']
        if not topics:
            out.append('인계한 쟁점 없음')
        for key, topic in topics.items():
            out.extend(['### '+_text(key)+' · '+_text(topic['target']), links(topic['target'])])
            _fields(out, topic, alternative='수정 후보', question='남은 질문')
    out.extend(['## 인간 감수자가 결정할 사항',
        '1. 각 쟁점과 변경을 전면수용·부분수용·불수용·판단보류·제3안 채택 중 하나로 판정합니다. 부분수용은 수용·기각·미결 범위를 구분하고 미결이 없으면 ‘없음’으로 적습니다.',
        '2. 협의 결과를 원고에 반영한 뒤 C에서 새로 바꾼 곳과 각주 출전을 다시 대조합니다. 최종 문안과 판정 이유·전거·영향·중대성·해결 여부를 기록합니다.',
        '3. 남길 이설은 해당 구절의 역주 또는 교감주와 전거에 연결합니다. 판단보류는 재개 조건과 담당자를 적습니다. 부분수용에도 미결이 남으면 같은 방식으로 기록합니다. 중대한 미결은 먼저 해결합니다.',
        '4. D5에서 의미가 달라지면 D4로 돌려보냅니다. 재심을 거쳤으면 근거와 후속 대조 결과도 기록합니다.'])
    return '\n\n'.join(out)+'\n'
