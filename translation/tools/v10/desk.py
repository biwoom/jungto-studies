"""옵시디언의 읽기 전용 문서. 편집 원고나 확인 이력을 자동으로 바꾸지 않는다."""
import re
from v05 import notes, sha, stamp, index, put, need
from v05.headings import headings, md


def block(rid):
    return 's-'+sha(rid)[:16]


def point(row, parent):
    link = notes.source_link(parent, row)
    # translation/review10/<편>/<주기>/work/<차례-단계>에서 원전까지의 깊이
    link = re.sub(r'\]\((?:\.\./)+sources/', '](../../../../../../sources/', link)
    rid = row['id']
    return f'{link} · [{rid} 근거](근거.md#{rid}) ^{block(rid)}'


def cover(state):
    from .edit import NAMES
    stage = state['next'][:2]
    parent = state['parent']
    d5 = stage == 'D5'
    return '\n\n'.join([
        f"# {stage} · {NAMES[stage]}",
        f"{parent['unit']} · {parent['cycle']} · {parent['source']} · {len(parent['rows'])}구절 · 각주 {len(parent['notes'])}건",
        ('**모의 연습 · 실제 판정에 사용하지 않습니다.**　' if state['root']['trial'] else '**내부 감수 자료**　')+'수정은 [원고](원고.md) 한 파일에서 합니다. 다른 문서는 대조용입니다.',
        '## A · 전편 읽기',
        '1. [D4-C 한국어 통독본](D4-C-한국어.md)에서 문장 호흡과 어순, 주어와 지시어를 먼저 살핍니다. 이어 원문과 소자, 주석, D4의 미결까지 전편을 다시 대조합니다.'
        if d5 else '1. 한문과 D2 역문·주석을 대조합니다. 난구는 다음 문서를 열기 전에 자신의 잠정 독법과 의문을 해당 구절의 감수 메모에 적습니다.',
        '2. [구절별 근거](근거.md)에서 앞선 독법과 토론을 확인하고 [원고](원고.md)에 반영합니다. 고치지 않은 구절과 원서주도 빠짐없이 확인합니다.',
        '3. 원고에서 역문과 문단 아래 각주 정의, 편집 소제목, 감수 메모만 고칩니다. 원문과 면·열, 구절 ID와 입력 표지는 유지합니다.',
        '4. 저장한 뒤 담당자에게 미리보기를 요청해 최신 목차·역문·각주 위치와 변경표를 대조합니다. 저장만으로 인계되지는 않습니다.',
        '## B · 주모델 재검증',
        '기명 확인한 A 원고를 주모델이 독립적으로 전편 대조합니다. 협의 전까지 A 원고를 보존합니다.',
        '## C · 협의와 인간 최종 결정',
        'B 등록 뒤 작업대를 다시 열면 같은 폴더에 협의.md가 생깁니다. 제안별 반론과 근거를 대조하고 사람이 최종 결정합니다. 채택한 문안은 같은 원고에 반영하고 검증한 이설은 역주 또는 교감주에 연결합니다.',
        '뜻이나 수행 조건이 바뀌면 D4 재심으로 돌아가고 관련 구절도 D5에서 재검토합니다.' if d5 else
        '본문과 원서주의 뜻, 부정·조건·수량, 화자와 인용, 교학적 용어와 판본 차이를 다시 확인합니다.',
        '전편·각주·원전 확인과 변경 이유, 각주 출전 및 최종 판정은 감수자가 직접 확인합니다. 담당자가 기록 양식을 준비하며 서명과 메모는 공개하지 않습니다.',
        '기초 판　'+parent['stage']+' · '+stamp(parent),
    ])+'\n'


def reading(parent):
    """통독 첫 순서에서는 한문과 각주를 분리한다. 원고를 대조할 때 함께 읽는다."""
    out = ['# D4-C 한국어 통독본', '읽기 전용 · 본문을 먼저 읽고 [원고](원고.md)에서 각주까지 대조합니다.']
    skip = set(index(parent['notes']))
    for row in parent['rows']:
        if row['id'] in skip:
            continue
        start = 0
        for h in headings(row):
            if h['offset']>start:
                out.append(row['ko'][start:h['offset']].strip())
            out.append(md(h))
            start = h['offset']
        out.append(row['ko'][start:])
    return '\n\n'.join(out)+'\n'


def describe(change):
    def show(x):
        if x is None:
            return '없음'
        if isinstance(x,dict):
            points = ', '.join(p['segment']+' '+str(p['end'])+'자 뒤 · '+str(p.get('anchor') or '범위 재확인')
                               for p in x['points'])
            return f"{x['kind']} · {x['body']} ({points})"
        if isinstance(x,list):
            return ' / '.join(f"{v['text']} ({v['level']}단계, {v['offset']}자)" for v in x)
        return x
    before, after = show(change['before']), show(change['after'])
    if before==after and isinstance(change['before'],dict):
        return '**각주 재대조**　'+before+'\n\n각주 문구와 표시 위치는 같습니다. 연결된 역문의 변경과 각주 출전·부착 정보를 확인합니다.'
    return '**이전**　'+before+'\n\n**이후**　'+after


def changes(parent, rec):
    from .edit import delta
    rows = ['# 본문·소제목·각주 변경표','기초 판　'+stamp(parent)]
    for key,c in delta(parent, rec).items():
        rows.extend(['## '+key,describe(c)])
    if len(rows)==2:
        rows.append('변경 없음')
    return '\n\n'.join(rows)+'\n'


def save(folder, files):
    for name,value in files.items():
        target=folder/name
        need(not target.is_symlink(), '감수 자료의 링크 경로 확인')
        put(target,value)


def preview(path, parent, stage, raw):
    from . import edit
    rec = edit.read(raw, parent, stage)
    linked = '](00-감수안내.md)' in raw.decode().partition('## 목차\n')[0]
    root = path.parent/'미리보기'
    dst = root/sha(raw)[:20]
    need(not root.is_symlink() and not dst.is_symlink(), '미리보기 경로 확인')
    toc = ['# 최신 목차 · '+stage,'','[편집 원고](../../원고.md) · [읽기본](읽기본.md) · [대역본](대역본.md) · [각주 모음](각주모음.md) · [변경표](변경표.md)','',
           '저장 당시의 검토용 사본 · 원고 SHA-256 '+sha(raw), '']
    skip = set(index(rec['notes']))
    for r in rec['rows']:
        if r['id'] not in skip:
            for h in headings(r):
                target='#^'+block(r['id']) if linked else '#'+r['id'].lower()
                toc.append(('  ' if h['level']==3 else '')+f"- [{h['text']}](../../원고.md{target})")
    need(path.read_bytes()==raw, '확인 중 원고가 바뀌었습니다. 다시 실행하세요')
    save(dst, {**edit.extracts(rec), '변경표.md':changes(parent,rec), '최신목차.md':'\n'.join(toc)+'\n'})
    need(path.read_bytes()==raw, '미리보기 이후 원고가 바뀌었습니다. 다시 실행하세요')
    return dst/'최신목차.md'
