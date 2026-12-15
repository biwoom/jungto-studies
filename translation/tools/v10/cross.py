"""D3. 승인용 내부 기록과 전달용 최소 입력을 구분한다. 네트워크 호출은 없다."""
import re
from v05 import tasks, need, index, fingerprint, load, js, put, stamp, sha
from v05.external import clock, known, money, grant_key
from v05.handoff import clean, subset, safe_notes, response
from v05.headings import headings
from v05.independent import work_of, filled, exact

PROMPT = '0.10'
PHASES = ('D3-read', 'D3-A', 'D3-B')
ROLES = {'D3-read': 'D3-A', 'D3-A': 'D3-A', 'D3-B': 'D3-B', 'D3-C': 'D3-C',
         'D4-B': 'D4-check', 'D4-C': 'D4-consult', 'D5-B': 'D5-check', 'D5-C': 'D5-consult'}


def proof(root, phase, process, archive=False):
    d = root['d2']
    job = tasks.job(work_of(d), d['cycle'], ROLES[phase])
    checked = tasks.check(process, job, archive=archive)
    request = load(tasks.home(process) / 'request.json')
    need(request['targets'] is None, '전편으로 확인한 모델과 범위 필요')
    if phase in PHASES:
        need(checked['environment'] in ('Anthropic', 'Claude Code') and request['jobs'] == [job]
             and checked['values']['family'] == 'Anthropic', 'Claude 해당 회차 확인 필요')
    else:
        need(checked['environment'] == 'Codex' and checked['values']['family'] == 'OpenAI',
             '주모델 실행 확인 필요')
    return checked


def packet(root, phase, completed, basis):
    """A에서는 선독 기록을 먼저 고정한다. D1과 이전 판단은 B에서 선별해 제공한다."""
    d = root['d2']
    rows = [subset(r, 'id address layer parent original') for r in d['rows']]
    req = dict(prompt_version=PROMPT, phase=phase.split('-')[1], cycle=d['cycle'],
               unit=d['unit'], source=d['source'], parent=stamp(d), rows=rows, notes=[])
    if phase == 'D3-read':
        req['instruction'] = ('이 원문만 전편 선독한다. 모든 구절·소자를 id별로 읽고 reading에 잠정 독법을, '
                              'basis에 근거와 난구를 기록한다. 이전 대화와 다른 자료를 보지 않는다.')
    else:
        for row, original in zip(rows, d['rows']):
            row['ko'] = original['ko']
            if original['layer'] == '본문':
                row['headings'] = headings(original)
        req['notes'] = safe_notes(d)
        req['instruction'] = ('전편의 한문과 D2를 대조한다. 누락·첨가·부정·수량·조건·교학·화자와 소자 귀속, '
                              '각주 부착점·소제목을 확인한다. 본문을 고치지 말고 지적과 근거를 제출한다.')
        if phase == 'D3-A':
            req['reading'] = completed['D3-read']['report']['reading']
        else:
            req['prior'] = completed['D3-A']['report']['items']
            need(isinstance(basis, list) and basis, 'B 추가 전거와 주모델 반론 필요')
            prior_ids = set(index(req['prior']))
            refs = set()
            for item in basis:
                exact(item, ('id', 'segment', 'ref', 'quote', 'reference', 'counter', 'external_allowed'))
                need(item['segment'] in index(rows) and item['external_allowed'] is True
                     and (item['ref'] in prior_ids or item['ref'] == '')
                     and all(filled(item[k]) for k in ('id', 'quote', 'reference', 'counter')),
                     'B 추가 근거·반증·대상·제공권 확인')
                refs.add(item['ref'])
            index(basis)
            need(prior_ids <= refs, 'A 지적별 반론 또는 대조 근거 누락')
            req['evidence'] = basis
            req['instruction'] += (' A의 각 지적에 relation으로 유지·변경·철회를 답하고 replies에 이유와 '
                                   '추가 전거를 기록한다. 새 지적은 B-로 구분한다.')
    need(phase == 'D3-B' or basis is None, '선독·독립 검토 전에 추가 자료 제공 금지')
    req['targets'] = sorted(set(index(rows)) | set(index(req['notes'])))
    req['response_guide'] = ('응답은 JSON 한 개. phase, request_sha256(전달자가 알려 준 값), complete, '
                             'family, model, version, time(시간대 포함), raw(검토 요지)를 명시한다. ')
    if phase == 'D3-read':
        req['response_guide'] += 'independent와 reading(구절 ID별 reading, basis)을 적는다.'
    else:
        req['response_guide'] += ('coverage에는 모든 대상 ID별 지적 없음·지적·판정 불가·미검토를, '
            'items에는 지적별 id(단계-번호), target, address, zh, ko, issue, basis, alternative, uncertainty, '
            'reference를 적는다. 소제목은 heading_index(0부터)를 더한다. 원문과 해당 번역을 정확히 인용한다.')
    clean(js(req))
    return req


def grant_form(root, phase, completed, process, basis=None, archive=False):
    model = proof(root, phase, process, archive)
    req = packet(root, phase, completed, basis)
    grant = dict(model=model, phase=phase, request_sha256=fingerprint(req), targets=req['targets'],
                 role='연구책임자', approval_id='', approved_at='', approval_basis='', approved=False,
                 sender='', recipient='', route='', rights='', retention='', training='',
                 rights_confirmed=False, currency='', cost_limit='')
    return req, grant


def approve(state, grant, basis, when, archive):
    checked = grant['model']
    process = checked['process']
    phase = state['next']
    req, tmpl = grant_form(state['root'], phase, state['completed'], process, basis, archive)
    exact(grant, tmpl)
    need(all(grant[k] == v for k, v in tmpl.items() if v not in ('', False)), '승인 모델·자료·범위 불일치')
    need(grant['approved'] is True and grant['rights_confirmed'] is True and
         all(known(grant[k]) for k in ('approval_id', 'approval_basis', 'sender', 'recipient',
                                        'route', 'rights', 'retention', 'training')),
         '실제 사전 승인과 전달·보존·학습·자료 권리 확인 필요')
    reply = load(tasks.home(process) / 'approval.json')['reply']
    need(grant['approval_id'].casefold() not in (reply['response_id'].casefold(), checked['approval_id']),
         '모델 회신과 외부 제공 승인 분리')
    need(re.fullmatch('[A-Z]{3}', grant['currency']), '비용 통화 확인')
    money(grant['cost_limit'])
    need(max(clock(checked['confirmed_at']), clock(state['at'])) <= clock(grant['approved_at']) <= clock(when),
         '실행·사전 승인·재시도 시점 불일치')
    # 다른 편, 회차, 재시도 또는 구 D4에서 사용한 제공 승인을 다시 사용할 수 없다.
    key = grant_key(grant)
    value = dict(previous=state['head'], grant=fingerprint(grant))
    if archive:
        need(load(key) == value, '외부 제공 승인 대장 불일치')
    else:
        put(key, value)
    return req


def receipt_template(start, raw):
    grant = start['grant']
    return dict(approval_id=grant['approval_id'], values=grant['model']['values'],
                phase=grant['phase'], request_sha256=grant['request_sha256'],
                response_sha256=sha(raw), currency=grant['currency'], cost='', started_at='',
                ended_at='', provided=[], reviewed=[], flagged=[], status='', reason='')


def receive(start, execution, raw, when, archive):
    import json
    template = receipt_template(start, raw)
    exact(execution, template)
    need(all(execution[k] == v for k, v in template.items() if v not in ('', [])),
         '요청·승인·모델·응답 해시 불일치')
    need(clock(start['at']) <= clock(execution['started_at']) <= clock(execution['ended_at']) <= clock(when),
         '실행·접수 시각 불일치')
    req = start['request']
    previous = set(req['targets'])
    for k in ('provided', 'reviewed', 'flagged'):
        ids = execution[k]
        need(isinstance(ids, list) and len(ids) == len(set(ids)) and set(ids) <= previous,
             k+' 대상 중복 또는 범위 초과')
        previous = set(ids)
    if execution['status'] in ('failed', 'partial'):
        need(known(execution['reason']), '실패·부분 검토 사유 필요')
        if execution['cost'] is not None:
            money(execution['cost'])
        return None
    need(execution['status'] == 'complete' and money(execution['cost']) <= money(start['grant']['cost_limit'])
         and set(execution['reviewed']) == set(req['targets']), '비용 상한·검토 범위 확인')
    report = json.loads(raw)
    need(report['complete'] is True and report['phase'] == req['phase']
         and report['request_sha256'] == fingerprint(req) and filled(report['raw'])
         and all(report[k] == execution['values'][k] for k in ('family', 'model', 'version'))
         and clock(execution['started_at']) <= clock(report['time']) <= clock(execution['ended_at']),
         '응답 모델·시각·완결성 또는 요청 불일치')
    if req['phase'] == 'read':
        need(report['independent'] is True and not previous and set(report['reading']) == set(req['targets'])
             and all(filled(x['reading']) and filled(x['basis']) for x in report['reading'].values()),
             '독립 선독·대상·독법·근거 누락')
    else:
        response(req, report)
        need(set(report['coverage'].values()) <= {'지적 없음', '지적'}
             and previous == {k for k, v in report['coverage'].items() if v == '지적'},
             '판정 불가·미검토·지적 대상 누락')
        if req['phase'] == 'B':
            need(set(report['replies']) == set(report['relation']) and
                 all(filled(v) for v in report['replies'].values()), 'A에 대한 B 답변 근거 누락')
    return report
