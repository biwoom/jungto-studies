"""승인된 순서와 전사판으로 한 편씩 진행한다. 조회 중 인계·재시도·모델 호출을 하지 않는다."""
import re
from unicodedata import normalize

from v05 import NS, after_d2, fingerprint, load, models, need, stamp, tasks, validate
from . import flow


STAGES = ('D1', 'D2-read', 'D2')


def verify_plan(jobs, plan):
    """최초 확인 때 작업 순서와 각 편의 D0 해시를 함께 고정한다."""
    need(isinstance(plan, list) and plan, '독립 실행 대상 편과 원전 해시 필요')
    expected = []
    seen = set()
    for item in plan:
        need(isinstance(item, dict) and set(item) == {'work', 'cycle', 'source_sha256'}
             and all(isinstance(v, str) for v in item.values())
             and re.fullmatch('[0-9a-f]{64}|D0', item['source_sha256']), '독립 실행 편·주기·원전 해시 확인')
        work, cycle = item['work'], item['cycle']
        if item['source_sha256']=='D0':
            need(tasks.job(work,cycle,'D0') in jobs, '같은 과정에 D0 승인 필요')
        expected.extend(tasks.job(work, cycle, stage) for stage in STAGES)
        need(not (cycle == 'C01' and models.unit(work) in NS), '기발행 권두 등록 금지')
        key = work.casefold(), cycle
        need(key not in seen, '독립 실행 편·주기 중복')
        seen.add(key)
    need([k for k in jobs if k['stage'] in STAGES] == expected,
         '승인 순서대로 편별 D1·D2-read·D2를 모두 지정하세요')


def _resolve_source(pid, item):
    """D0부터 진행한 과정에서는 실제로 마친 D0의 출력만 원전으로 삼는다."""
    if item['source_sha256']!='D0':
        return item
    key = tasks.job(item['work'],item['cycle'],'D0')
    matches = []
    for f in (tasks.home(pid)/'jobs').glob('*/start.json'):
        if load(f)['key']!=key:
            continue
        first = tasks.active(pid,f.parent.name,archive=True)
        end = load(f.with_name('result.json'))
        record = end['result']
        need(end['start']==fingerprint(first) and record['values']==first['proof']['values']
             and record['context']==first['context'] and record['inputs']==first['inputs'],
             'D0 실행 기록 변경')
        if record['status']=='complete':
            need(record['reviewed']==first['targets'], 'D0 전편 대조 확인')
            matches.append(record['output_sha256'])
    need(len(matches)<=1,'D0 고정판 중복')
    return dict(item,source_sha256=matches[0]) if matches else item


def _ready(pid, item, proof):
    """등록까지 성공해도 전편 검토 또는 D3 준비가 실패했다면 다음 편을 열지 않는다."""
    work, cycle = item['work'], item['cycle']
    key = models.scope(work, cycle, 'D2')
    row = models.current(key, required=False)
    if row is None:
        return False
    need(row['evidence'] == proof and models.current(dict(key, stage='D1'))['evidence'] == proof,
         '다른 과정에서 등록한 판입니다')

    # 이후 단계의 승인·메모·편집분은 조회할 필요가 없다. 최초 인계만 재현한다.
    seed = after_d2.T/'review10'/work/cycle/'history'/'000001'
    need(seed.is_dir() and not seed.is_symlink(), 'D3 준비 미완료 · learning retry로 인계를 확인하세요')
    meta = validate(seed)
    need(meta['stage'] == flow.PREP and meta['trial'] is False
         and {normalize('NFC', k) for k in meta['files']} == set(flow.ROOT_FILES),
         '실사용 D3 준비 자료 확인')
    root = dict(zip(('d1', 'd2', 'review', 'report'), (load(seed/f) for f in flow.ROOT_FILES)), trial=False)
    need(meta['seed'] == fingerprint(root), '전편 검토 자료 변경')
    location = tasks.home(pid)/'isolation'/work/cycle
    a, b = root['d1'], root['d2']
    need(a['unit'] == models.unit(work) and a['cycle'] == cycle
         and a['source_sha256'] == b['source_sha256'] == item['source_sha256']
         and a == load(location/'D1.json') and load(location/'read.json') == {'run': b['independent']['run']},
         '승인 원전과 독립 실행 결과 불일치')
    # 독립독해, D2 판정, D1·D2 모델 등록을 각각 다시 대조한다.
    flow.check_seed(root)
    memory = after_d2.MEMORY/work/cycle/stamp(b)
    saved = validate(memory)
    need(saved['parent'] == stamp(b) and saved['auto_adopt'] is False
         and load(memory/after_d2.LEARN) == root['report'], '전편 검토와 선례 대조 실패')
    return True


def _position(pid, key=None):
    proof = tasks.check(pid, key)
    req = load(tasks.home(pid)/'request.json')
    need(fingerprint(req) == proof['request_sha256'], '실행 순서 확인 중 요청 변경')
    plan = req.get('plan')
    verify_plan(req['jobs'], plan)
    for n, item in enumerate(plan):
        item = _resolve_source(pid,item)
        if not _ready(pid, item, proof):
            return len(plan), n, item
    return len(plan), len(plan), None


def status(pid):
    """완료 수와 다음 편 식별자만 반환한다. 모델 대장이나 원문은 노출하지 않는다."""
    total, completed, item = _position(pid)
    return dict(total=total, completed=completed,
                next=None if item is None else dict(work=item['work'], cycle=item['cycle']))


def check_turn(pid, key, source_sha256):
    need(key['stage'] in STAGES, '독립 실행 대상 단계 확인')
    _, _, item = _position(pid, key)
    need(re.fullmatch('[a-f0-9]{64}',source_sha256) and
         item == dict(work=key['work'], cycle=key['cycle'], source_sha256=source_sha256),
         '선행 편의 D3 준비, 승인된 작업 순서와 D0 해시를 확인하세요')
