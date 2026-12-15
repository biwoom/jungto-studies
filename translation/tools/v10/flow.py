"""v0.10 편·주기별 인계. 각 입력, 실행, 서명 파일과 그 선행 해시를 다시 검증한다."""
from unicodedata import normalize
from pathlib import Path
from v05 import (T, ROOT, models, policy, need, data, now, index, load, fingerprint, digest,
                 bundle, validate, plain, changes, stamp, sha, js, jl)
from v05.independent import work_of, verify_d2, source_record, filled, exact
from v05.external import clock, money
from . import cross, edit, desk as workspace, evidence

PREP = 'D2'
ROOT_FILES = ('D1.json', 'D2.json', '검토근거.json', '전편검사.json')
SHA = 'sha256'


def check_seed(root):
    a, d = root['d1'], root['d2']
    key = models.scope(work_of(d), d['cycle'], PREP)
    need(a['unit'] == d['unit'] and a['cycle'] == d['cycle'] and a['stage'] == 'D1'
         and d['stage'] == PREP and d['parent'] == stamp(a)
         and source_record(a) == source_record(d), 'D1·D2 부모판·범위·전사 대조 실패')
    need(type(root['trial']) is bool, '모의 자료 구분 필요')
    if not root['trial']:
        binding = policy.current_binding()
        need(all(d[k] == v for k,v in binding.items()) and a == verify_d2(d),
             'v0.10 D2 독립독해·주기별 등록 필요')
        models.linked(key, d)
        models.linked(dict(key, stage='D1'), a)
    need(root['report'] and set(root['review']) == set(index(d['rows'])),
         '전편 대조와 후속 검토 필요')


def prepare(d1, final, review, report, desk=None, *, trial=False):
    """D2 등록 후 전편검사 자료만 고정한다. 외부 제공·인간 감수 작업을 시작하지 않는다."""
    root = dict(d1=d1, d2=final, review=review, report=report, trial=trial)
    check_seed(root)
    desk = Path(desk) if desk else T/'review10'/work_of(final)/final['cycle']
    if trial:
        need(not desk.resolve().is_relative_to(ROOT), '모의 자료는 작업실 밖 별도 경로 필요')
    history = desk/'history'
    if desk.exists() and any(desk.iterdir()):
        need((history/'000001').is_dir(), '기존 작업대 보존')
        prior = replay(desk)
        need(prior['root'] == root, 'D2·검토 근거 충돌. 편집분 보존 후 별도 이관 필요')
        return desk
    files = dict(zip(ROOT_FILES, (d1, final, review, report)))
    bundle(history/'000001', files, dict(stage=PREP, trial=trial, at=now(), seed=fingerprint(root), layout=2))
    return desk


def _event_path(s, n):
    return s['desk']/'history'/f'{n:06d}'


def _entry(s, step, when, branch):
    s['completed'][step] = branch
    s['steps'][step] = dict(stage=step, date=when[:10], sha256=s['head'])


def _move(s, step, record, folder, when, archive):
    """검증과 전환은 최초 저장과 복원 양쪽에서 같은 함수로 처리한다."""
    nxt = s['next']
    need(nxt != '완료' and step == nxt and record['head'] == s['head'], '절차·이전 기록 불일치')
    need(clock(s['at']) <= clock(when) <= clock(now()), '작업 마감 시각 확인')
    entry = dict(input=record, at=when)
    files = {'입력.json': record}
    result = None
    accepted = True
    if nxt in cross.PHASES:
        req = cross.approve(s, record['grant'], record['basis'], when, archive)
        files['요청.json'] = req
        s['start'] = dict(request=req, grant=record['grant'], at=when)
        s['next'] = nxt+'-result'
        accepted = False
    elif nxt.endswith('-result'):
        raw = folder['response']
        files['응답.bin'] = raw
        start = s.pop('start')
        result = cross.receive(start, record['execution'], raw, when, archive)
        step = start['grant']['phase']
        if result is None:
            s['next'] = step
            accepted = False
        else:
            files['접수.json'] = result
            entry['report'] = result
            entry['basis'] = start['request'].get('evidence', [])
            s['next'] = {'D3-read':'D3-A', 'D3-A':'D3-B', 'D3-B':'D3-C'}[step]
    elif nxt == 'D3-C':
        _model(s, record, when, archive)
        need(record['source_checked'] is True and filled(record['summary']), '토론 근거 및 원전 대조 필요')
        topics = record['topics']
        exact(topics, _topics(s))
        for key, spec in _topics(s).items():
            t = topics[key]
            exact(t, spec)
            need(t['target'] == spec['target'] and all(filled(t[k]) for k in
                 ('argument','counter','evidence','alternative','impact','question')),
                 key+' 양측 논거·전거·수정 후보·영향·남은 질문 누락')
        s['next'] = 'D4-A'
    elif nxt == 'R':
        d5 = s['completed']['D5-C']['record']
        need(record['confirmed'] is True and filled(record['name']) and record['content'] == fingerprint(plain(d5))
             and record['d5'] == stamp(d5) and record['serious_resolved'] is True
             and record['checked_both'] is True, '책임 편집자·두 협의·중대 쟁점 및 D5-C 대조 확인')
        _check_remaining(s, record['remaining'], d5)
        name = 'R'+str(int(d5['cycle'][1:]))
        entry['record'] = close = dict(plain(d5), schema=d5['schema'], rule=d5['rule'],
            rule_sha256=d5['rule_sha256'], stage=name, parent=stamp(d5), closed=when)
        need(plain(close) == plain(d5), 'D5-C 본문·각주·소제목·전사판 변경')
        files.update(_fixed(close,s['old_layout']))
        s['next'] = '완료'
    else:
        stage, part = nxt.split('-')
        parent = s['parent']
        if part in ('A','C'):
            raw = folder['manuscript']
            files['확인원고.md'] = raw
            rec = edit.signed(record, parent, stage, raw)
            files['메모.json'] = edit.read(raw, parent, stage)['memos']
            rec.update(rule='0.10', rule_sha256=s['root']['d2']['rule_sha256'], closed=when)
            entry['record'] = rec
            files['변경표.md'] = (changes if s['old_layout'] else workspace.changes)(parent, rec)
            files['인계.json'] = rec
        if part == 'A':
            s['next'] = stage+'-B'
        else:
            _model(s, record, when, archive)
            a = s['completed'][stage+'-A']
            if part == 'B':
                need(record['independent'] is True and record['source_checked'] is True
                     and filled(record['summary']) and record['read_all'] is True,
                     '주모델 독립 전편 재검증과 원문 대조 필요')
                _checks(edit.delta(parent, a['record']), record['checks'])
                targets = edit.contents(parent) | edit.contents(a['record'])
                for item in index(record['items']).values():
                    need(item['id'].startswith(nxt+'-') and item['target'] in targets
                         and all(filled(item[k]) for k in ('issue','basis','alternative','uncertainty','impact')),
                         '주모델 지적 대상·반증·불확실성 누락')
                need(type(record['meaning_changed']) is bool, '의미 변동 여부 확인')
                if stage == 'D5' and record['meaning_changed']:
                    need(filled(record['reopen']), 'D4 재심 대상·근거 필요')
                    s['reopen'] = record
                    s['next'] = 'D4-A'
                else:
                    s['next'] = stage+'-C'
            else:
                need(record['consulted'] is True and record['final_human'] is True
                     and filled(record['discussion']) and record['human']['name'] == a['input']['human']['name'],
                     '협의 및 해당 감수자의 최종 결정 필요')
                need(type(record['meaning_changed']) is bool, '협의 중 의미 변동 여부 확인')
                _checks(edit.delta(a['record'], rec) | record['human']['note_sources'], record['rechecked'])
                if stage == 'D5' and record['meaning_changed']:
                    need(filled(record['reopen']), 'D4 재심 대상·근거 필요')
                    s['reopen'] = record
                    s['next'] = 'D4-A'
                    accepted = False
                else:
                    if s.get('reopen'):
                        need(filled(record['reopened_basis']), 'D4 재심 결과·후속 재대조 필요')
                    rows = edit.decisions(_choices(s, stage, rec), record['decisions'], rec, stage, legacy=archive and s['old_layout'])
                    s['decisions'].extend(rows)
                    files.update(_fixed(rec,s['old_layout']))
                    s['next'] = 'D5-A' if stage == 'D4' else 'R'
                    if stage == 'D5':
                        s.pop('reopen', None)
    # 입력과 산출물의 실제 바이트를 단계별 해시에 포함한다.
    meta = dict(stage=nxt, previous=s['head'], at=when, accepted=accepted)
    s['head'] = fingerprint(dict(meta, files={k:sha(data(v)) for k,v in files.items()}))
    s['at'] = when
    s['number'] += 1
    if accepted:
        _entry(s, step, when, entry)
    if s['next'] in ('D4-A','D5-A'):
        s['edit_number'] = s['number']
        s['parent'] = s['completed'].get('D4-C', {}).get('record', s['root']['d2'])
    return files, dict(meta, head=s['head'])


def _fixed(rec,old):
    return {'인계.json': rec, 'translation.jsonl': jl(rec['rows']), 'notes.jsonl': jl(rec['notes']),
            **edit.extracts(rec,old=old)}


def _model(s, record, when, archive):
    model = record['model']
    proof = cross.proof(s['root'], s['next'], model['process'], archive)
    need(proof == model and record['prompt_version'] == cross.PROMPT and
         max(clock(s['at']), clock(proof['confirmed_at'])) <= clock(record['run_at']) <= clock(when),
         '실행 시각·요청문·모델 근거 확인')
    money(record['cost'])


def _checks(wanted, given):
    exact(given, wanted)
    for k, v in given.items():
        need(filled(v['evidence']) and filled(v['effect']), k+' 변경별 출전과 영향 확인 필요')


def _topics(s):
    targets = {}
    for step in ('D3-A','D3-B'):
        for item in s['completed'][step]['report']['items']:
            targets[item['id']] = item['target']+('/headings' if 'heading_index' in item else '')
    return {k:dict(target=t, argument='', counter='', evidence='', alternative='', impact='', question='')
            for k,t in targets.items()}


def _choices(s, stage, current):
    a = s['completed'][stage+'-A']['record']
    targets = {stage+'-A-'+k:k for k in edit.delta(s['parent'], a)}
    for target in edit.delta(s['parent'], current):
        if target not in targets.values():
            targets[stage+'-C-'+target] = target
    if stage == 'D4':
        targets.update({k:v['target'] for k,v in _topics(s).items()})
    targets.update({x['id']:x['target'] for x in s['completed'][stage+'-B']['input']['items']})
    return {k:edit.decision_form(k, t, stage) for k,t in targets.items()}


def _remaining(s):
    source = {'D1/'+k:v for k,v in s['root']['d1'].get('materials', {}).get('pending', {}).items()}
    source.update({'D2/'+k:v for k,v in s['root']['d2'].get('pending', {}).items()})
    source.update({v['stage']+'/'+str(i)+'/'+v['id']:v for i,v in enumerate(s['decisions'])
                   if not v['resolved']})
    return {k:dict(origin=v, decision='', basis='', reference='', impact='', notice_id='', reopen='')
            for k,v in source.items()}


def _check_remaining(s, given, d5):
    expected = _remaining(s)
    exact(given, expected)
    notes = index(d5['notes'])
    for k, spec in expected.items():
        item = given[k]
        exact(item, spec)
        need(item['origin'] == spec['origin'] and item['decision'] in ('해결','학술적 유보')
             and all(filled(item[f]) for f in ('basis','reference','impact'))
             and item['impact'] not in ('미확인','미상','영향 미상','불명'), k+' 원천·영향·해결·전거 확인')
        if item['decision'] == '학술적 유보':
            target = (spec['origin']['target'].split('/')[0] if k.startswith(('D4/', 'D5/'))
                      else k.split('/')[-1].split('@')[0])
            target = notes.get(target, {}).get('segment', target)
            n = notes.get(item['notice_id'])
            need(n and n['kind'] in ('역주','교감주') and filled(item['reopen'])
                 and target in {n['segment'], *(p['segment'] for p in n['points'])},
                 k+' 학술적 유보의 재검토 조건·독자 안내 주석 필요')


def replay(desk):
    desk = Path(desk)
    paths = sorted(p for p in (desk/'history').iterdir() if not p.name.startswith('.'))
    need(paths and all(p.name == f'{i:06d}' and p.is_dir() and not p.is_symlink()
                       for i,p in enumerate(paths, 1)), '인계 이력 누락·경로 확인')
    p = paths[0]
    meta = validate(p)
    root = dict(zip(('d1','d2','review','report'), (load(p/k) for k in ROOT_FILES)), trial=meta['trial'])
    need(meta['seed'] == fingerprint(root) and meta['stage'] == PREP
         and {normalize('NFC', n) for n in meta['files']} == set(ROOT_FILES),
         'D2 근거와 인계 해시 불일치')
    check_seed(root)
    s = dict(root=root, desk=desk, number=1, next='D3-read', head=fingerprint(meta), at=meta['at'],
             completed={}, steps={}, decisions=[], old_layout='layout' not in meta)
    for folder in paths[1:]:
        saved = validate(folder)
        data_files = {normalize('NFC', f.name):f.read_bytes() for f in folder.iterdir()
                      if f.name!='manifest.json' and f.is_file()
                      and f.name != '.DS_Store'}
        source = dict(manuscript=data_files.get('확인원고.md'), response=data_files.get('응답.bin'))
        files, meta = _move(s, saved['stage'], load(folder/'입력.json'), source, saved['at'], True)
        need(meta == {k:v for k,v in saved.items() if k != 'files'}
             and {k:data(v) for k,v in files.items()} == data_files, '단계별 입력·결과 재현 실패 '+folder.name)
    return s


def workpath(s):
    step = s['next']
    need(step[:2] in edit.NAMES, '현재 인간 편집 단계가 아닙니다')
    root=s['desk']/'work'
    folder=root/(f"{s['edit_number']:06d}-"+step[:2])
    need(not root.is_symlink() and not folder.is_symlink(), '작업대 링크 경로 확인')
    return folder/'원고.md'


def manuscript(s):
    path = workpath(s)
    need(path.is_file() and not path.is_symlink(), '먼저 review10 open으로 원고를 준비하세요')
    return path.read_bytes()


def open_edit(desk):
    from v05 import put
    s = replay(desk)
    path = workpath(s)
    stage,part=s['next'].split('-')
    need(not path.is_symlink(), '편집 경로 확인')
    fresh = not path.exists()
    need((fresh and part=='A') or path.is_file(), '기존 원고 복구 필요. 작업 중 재생성 금지')
    if fresh or not s['old_layout']:
        files = {'근거.md':evidence.evidence(s), '00-감수안내.md':workspace.cover(s)}
        if stage=='D5':
            files['D4-C-한국어.md']=workspace.reading(s['parent'])
        workspace.save(path.parent,files)
    if fresh:
        put(path, edit.render(s['parent'], stage))
    if part=='C':
        workspace.save(path.parent, {'협의.md':evidence.consultation(s)})
    return path


def preview(desk):
    s = replay(desk)
    path = workpath(s)
    return workspace.preview(path,s['parent'],s['next'][:2],manuscript(s))


def form(desk, *, process=None, basis=None, response=None):
    s = replay(desk)
    step = s['next']
    result = dict(head=s['head'], stage=step)
    if step in cross.PHASES:
        _, grant = cross.grant_form(s['root'], step, s['completed'], process, basis)
        return dict(result, basis=basis, grant=grant)
    if step.endswith('-result'):
        need(isinstance(response, bytes), '응답 원본 필요')
        return dict(result, execution=cross.receipt_template(s['start'], response))
    if step == 'R':
        d5 = s['completed']['D5-C']['record']
        return dict(result, name='', confirmed=False, serious_resolved=False, checked_both=False,
                    content=fingerprint(plain(d5)), d5=stamp(d5), remaining=_remaining(s))
    need(step != '완료', '이미 마감했습니다')
    if step in cross.ROLES:
        result.update(model=cross.proof(s['root'], step, process), run_at='', cost='', prompt_version=cross.PROMPT)
    if step == 'D3-C':
        return dict(result, topics=_topics(s), source_checked=False, summary='')
    stage, part = step.split('-')
    if part in ('A','C'):
        raw = manuscript(s)
        result['human'] = edit.human_form(s['parent'], stage, raw)
        if part == 'A':
            return result
    a = s['completed'][stage+'-A']['record']
    def checks(x, y):
        return {k:dict(evidence='', effect='') for k in edit.delta(x, y)}
    if part == 'B':
        return dict(result, independent=False, source_checked=False, read_all=False,
                    summary='', meaning_changed=None, reopen='', items=[], checks=checks(s['parent'], a))
    current = edit.read(raw, s['parent'], stage)
    return dict(result, consulted=False, final_human=False, discussion='', meaning_changed=None,
                reopen='', reopened_basis='', decisions=_choices(s, stage, current),
                rechecked={k:dict(evidence='', effect='') for k in
                           edit.delta(a, current) | result['human']['note_sources']})


def submit(desk, record, response=None):
    s = replay(desk)
    step = s['next']
    need(step == record['stage'] and step != '완료', '요청 단계 확인')
    need((response is not None) == step.endswith('-result'), '응답 파일과 접수 단계 확인')
    path = workpath(s) if step in ('D4-A','D4-C','D5-A','D5-C') else None
    raw = manuscript(s) if path else None
    source = dict(response=response, manuscript=raw)
    files, meta = _move(s, step, record, source, now(), False)
    folder = _event_path(s, s['number'])
    def guard():
        if path:
            need(path.read_bytes() == raw, '인계 중 원고 저장 감지')
        need(replay(desk)['head'] == record['head'], '인계 중 기존 자료 변경')
    bundle(folder, files, meta, guard)
    return folder


def issue(desk, stage):
    """발행자 전용 내부 검증 결과. 반환값 자체는 공개 자료가 아니다."""
    s = replay(desk)
    need('D4-C' in s['completed'] and not (s.get('reopen') and s['next'] in ('D4-A','D4-B','D4-C')),
         '인간 1차 감수와 재심·협의 완료 필요')
    phases = ['D3','D4']
    out = dict(trial=s['root']['trial'])
    if stage == 'D4':
        rec = s['completed']['D4-C']['record']
    else:
        need(s['next'] == '완료', 'D5-C 및 R 마감 필요')
        phases.append('D5')
        rec = s['completed']['R']['record']
        out['d5'] = d5 = s['completed']['D5-C']['record']
        need(plain(rec) == plain(d5) and rec['parent'] == stamp(d5), '완료판 인계 불일치')
    need(rec['stage'] == stage and rec['rule'] == '0.10', '발행 단계·주기·규칙 불일치')
    steps = [s['steps'][p+'-'+x] for p in phases for x in 'ABC']
    evidence = {p:s['steps'][p+'-C']['sha256'] for p in phases}
    return dict(out, record=rec, evidence=evidence, steps=steps,
                decisions=[r for r in s['decisions'] if r['stage'] in phases])
