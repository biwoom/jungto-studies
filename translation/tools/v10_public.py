"""v0.10 D4/R 로컬 후보와 공개 확인서. 원격 전송과 운영 등록 기능 없음."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from v05 import (ROOT, NS, bundle, digest, fingerprint, index, jl, lines, load,
                 need, plain, put, sha, stamp)
from v05.handoff import subset, safe_notes
from v05.independent import filled
from v05.public import SRC, FIELDS, fileset, latest_key
from v05.policy import public_install, ORIGINAL_RECEIPT_SHA256

CONTRACT = '1.5.0'
SCHEMA = 'schema/v1.5/bundle.schema.json'
PUBLIC = public_install()
ARCHIVE = ROOT if PUBLIC else ROOT/'publication'
SPEC = (ROOT/'schema' if PUBLIC else ARCHIVE/'contract')/'v1.5'
BASE = ARCHIVE/'data'
PROJECT = 'biwoom/jungto-studies'
STEPS = [f'D{i}-{part}' for i in (3, 4, 5) for part in 'ABC']
PARTIAL = ('accepted', 'excluded', 'unresolved')
HISTORY = set('id segment stage summary basis before after note heading_index decision reason '
              'alternative reference proposer reopen applied'.split()).union(PARTIAL)


def _day(value, label):
    need(isinstance(value, str) and date.fromisoformat(value).isoformat() == value, label+' 확인')
    return value


def _closed(record):
    # Preserve the calendar date of the actual sign-off, without exporting its precise time.
    value = record.get('closed')
    need(isinstance(value, str) and value[:10] == datetime.fromisoformat(value).date().isoformat(),
         '고정판 마감일 확인')
    return value[:10]


def _approval_day(approval, published, manifests):
    day = _day(approval.get('approved_on'), '공개 승인일')
    need(day <= _day(published, '발행일') and
         all(m['closed'] <= day for m in manifests if m['rule'] == '0.10'),
         '마감일·공개 승인일·발행일 순서 확인')
    return day


def node_root():
    if os.environ.get('BIWOOM_NODE_ROOT'):
        return Path(os.environ['BIWOOM_NODE_ROOT']).resolve()
    for root in [Path.cwd(), ROOT] + ([] if PUBLIC else [ROOT.parent.parent/'biwoom']):
        if (root/'node_modules/ajv/package.json').is_file():
            return root
    return Path.cwd()


def verify(directory: Path, simulation=False, *, spec=SPEC):
    """같은 JS 판독기를 발행자·수신자가 사용한다. 해시가 달라졌으면 경합으로 간주한다."""
    before = digest(directory/'catalog.json')
    run = subprocess.run(['node', spec/'verify.mjs', 'simulation' if simulation else 'candidate',
                          directory.resolve(), before], cwd=node_root(), capture_output=True, text=True)
    if run.returncode:
        lines_ = [line.strip() for line in run.stderr.splitlines() if 'Error:' in line]
        raise ValueError('자료 검증 실패 · '+(' '.join(lines_) or run.stderr[:300]))
    result = json.loads(run.stdout)
    need(result['contract'] == CONTRACT and result['catalog'] == before == digest(directory/'catalog.json'),
         '규격 또는 검사 중 편집 발생')
    return result


def sources(record):
    rows = record['rows']
    index(rows)
    return jl([subset(row, SRC) for row in rows])


def contents(record):
    translations = [dict(id=x['id'], ko=x['ko'], sha256=sha(x['ko']), **subset(x, 'headings'))
                    for x in record['rows']]
    notes = safe_notes(record)
    for note in notes:
        # An unnamed gloss has no attributed author. The human coverage
        # confirmation was already verified in flow.issue().
        note.setdefault('author', None)
        note.setdefault('status', '전편 감수 확인')
    index(notes)
    return translations, notes


def hashes(record):
    translations, notes = contents(record)
    return dict(source=sha(sources(record)), translation=sha(jl(translations)), notes=sha(jl(notes)))


def comparisons(folder, prior, record):
    """비공개 인계판은 사용하지 않고 실제 직전 공개판만 대조한다."""
    if not prior or lines(folder/prior['assets']['source']) != [subset(r, SRC) for r in record['rows']]:
        return []
    previous = folder/prior['citation']
    left, right = lines(previous/'translation.jsonl'), lines(previous/'notes.jsonl')
    current, notes = contents(record)

    def parts(tr, ns):
        return {**{row['id']: row['ko'] for row in tr},
                **{note['id']: subset(note, 'body kind points') for note in ns}}
    a, b = parts(left, right), parts(current, notes)
    changes = [dict(id=k, before=a.get(k), after=b.get(k))
               for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    before = index(left)
    for row in record['rows']:
        if row['layer'] != '본문':
            continue
        default = [dict(level=2, text=row['title'], offset=0)]
        old = before[row['id']].get('headings', default)
        new = row.get('headings', default)
        if old != new:
            changes.append(dict(id=row['id'], field='headings', before=old, after=new))
    return changes


def public_history(disclosure, verified):
    """선별된 설명만 허용한다. 사적 의견의 평문은 자동으로 내보내지 않는다."""
    need(isinstance(disclosure['history'], list), '감수이력 형식')
    history = [dict(row) for row in disclosure['history']]
    index(history)
    decisions = {(item['stage'], item['id']):item for item in verified['decisions']}
    notes = index(verified['record']['notes'])
    for item in history:
        need(set(item) <= (HISTORY | ({'public_id'} if 'decision' in item else set()))
             and all(isinstance(v, str) and v.strip()
             for k,v in item.items() if k != 'heading_index'), '공개 이력 허용 필드 확인')
        if item.get('decision') != '부분수용':
            need(all(k not in item for k in PARTIAL), '부분수용에만 수용·기각·미결 범위를 공개합니다')
        if 'decision' in item:
            # An internal proposal may point to "/headings". Its private key
            # is never a public ID. Accept the separate public_id mapping.
            row = decisions.get((item['stage'], item['id']))
            if 'public_id' in item:
                item['id'] = item.pop('public_id')
            need(row and row['verdict'] == item['decision'], '인간 판정과 공개 기록 불일치')
            if item['decision'] == '부분수용':
                # Never fill in omitted disclosure fields from the private decision.
                need(all(filled(item.get(k)) and item[k] == row.get(k) for k in PARTIAL),
                     '부분수용의 수용·기각·미결 범위와 인간 판정 대조 필요')
                scopes = [''.join(item[k].split()) for k in PARTIAL]
                need(len(set(scopes)) == 3 and '없음' not in scopes[:2], '부분수용의 서로 다른 범위 필요')
            target = row['target'].split('/')[0]
            segment = notes.get(target, {}).get('segment', target)
            need(segment == item['segment'], '판정 구절 연결 오류')
            if 'applied' in item:
                need(item['applied'] == row['final'], '채택한 문안과 다름')
            if 'alternative' in item:
                need(row['dissent'] is True and item.get('note') == row['dissent_id'],
                     '검증한 이설의 각주 연결 필요')
        else:
            need('alternative' not in item, '이설은 인간 검증 이후에만 공개')
    index(history)
    return history


def path_for(record, unit):
    if record['unit'] in NS:
        need(unit == record['unit'], '권두 편 번호 불일치')
        return 'FRONT-'+unit, 'FRONT/'+unit
    work = record['unit']
    need(re.fullmatch('[A-Z][A-Za-z0-9_-]*', work) and not work.startswith('FRONT'),
         '신규 원고 식별값')
    need(unit not in NS, '권두 시범본 편 번호 예약')
    return work, work+'/'+unit


def _append(folder: Path, catalog: dict, verified: dict, disclosure: dict, *, simulation: bool):
    """격리된 사본 안에서만 조립한다. 실사용 호출은 prepare에서 확인된 인계만 허용한다."""
    need(verified['trial'] is simulation, '모의 자료와 실제 인계의 혼합 금지')
    need(set(disclosure) == {'unit','date','metadata','glossary','glossary_id','history','models',
                             'correction','middle_publication','skip_reason'},
         '편·발행일·서지·용어집·감수이력·모델·정정·중간 공개 여부와 생략 사유 확인')
    rec = verified['record']
    unit = disclosure['unit']
    cycle, stage = rec['cycle'], rec['stage']
    need(re.fullmatch('[0-9]{2,}', unit) and int(unit)>0 and re.fullmatch('C[0-9]{2,}', cycle)
         and int(cycle[1:])>0 and re.fullmatch('B-[0-9]{3,}',rec['source']), '편·주기·전사판')
    work, root = path_for(rec, unit)
    need(rec['rule'] == '0.10' and stage in ('D4', 'R'+str(int(cycle[1:]))), 'v0.10의 D4·R만 허용')
    end = 6 if stage == 'D4' else 9
    steps = verified['steps']
    need([x['stage'] for x in steps] == STEPS[:end] and
         {s['stage'][:2]: s['sha256'] for s in steps if s['stage'].endswith('-C')} == verified['evidence'],
         '인계 증빙의 순서·협의 확인')
    closed = _closed(rec)
    day = _day(disclosure['date'], '발행일')
    last = _day(steps[-1]['date'], '협의 완료일')
    need(last <= closed <= day, '협의 완료일·마감일·발행일 순서 확인')
    if stage == 'D4':
        need(last == closed, 'D4-C 협의 완료일과 마감일 불일치')
    else:
        need(verified['d5']['stage'] in ('D5','D5-C') and plain(verified['d5']) == plain(rec),
             'D5-C와 R의 전사·역문·각주·소제목 불일치')
        need(last == _closed(verified['d5']), 'D5-C 협의 완료일과 인계판 불일치')
    item = catalog['units'].setdefault(unit, dict(versions={}, default=None))
    versions = item['versions']
    group = cycle+'/'+stage+'/'
    siblings = [key for key in versions if key.startswith(group)]
    correction = disclosure['correction']
    need(bool(siblings) == bool(correction.strip()), '같은 단계에는 정정 사유와 동일 학술 내용 필요')
    need(type(disclosure['middle_publication']) is bool and
         disclosure['middle_publication'] == (stage == 'D4' or any(
             key.startswith(cycle+'/D4/') for key in versions)), 'D4 별도 발행 내역 확인')
    if not disclosure['middle_publication']:
        need(disclosure['skip_reason'].strip(), 'D4 별도 발행 생략 사유 필요')
    if stage == 'D4' and not siblings:
        need(not any(k.startswith(cycle+'/R') for k in versions), '완료판 뒤의 D4 신규 발행 금지')
    previous = latest_key(siblings or versions) if versions else None
    prior = load(folder/versions[previous]/'manifest.json') if previous else None
    if prior:
        need(prior['date'] <= day,'기발행판보다 앞선 발행일')
    number = f'p{len(siblings)+1:03}'
    key = group + number
    rel = root + ('/cycles/'+key if stage=='D4' else '/releases/'+stage+'/'+number)
    gid = disclosure['glossary_id']
    need(re.fullmatch('G[0-9]{3,}', gid),'용어집 판 번호')
    assets = dict(source=f"{root}/source/{rec['source']}/p001/segments.jsonl",
                  metadata=f'{root}/metadata/M001/metadata.json',glossary=f'glossary/{gid}/glossary.json')
    # Existing public assets must be exactly reproducible, including serialization.
    put(folder/assets['source'], sources(rec))
    put(folder/assets['metadata'], disclosure['metadata'])
    put(folder/assets['glossary'], disclosure['glossary'])
    title = '인간 1차 전편 감수' if stage=='D4' else '역경완료-'+stage[1:]+'차본'
    warning = ('모의 자료 · 실제 발행 및 인용 금지' if simulation else
               ('인간 1차 전편 감수와 협의 완료 · 한국어 윤문 전' if stage=='D4'
                else '인간 2차 전편 감수와 협의 완료 · '+title))
    translations, notes = contents(rec)
    changes = comparisons(folder, prior, rec)
    out = {name:'' for name in FIELDS}
    out.update({'translation.jsonl':jl(translations),'notes.jsonl':jl(notes),
                'changes.jsonl':jl(changes),'alignments.jsonl':jl([
                    dict(source=[r['id']],target=[r['id']],relation='일대일',reason='동일 구절 ID')
                    for r in translations])})
    out['checks.json'] = dict(rows=len(translations), notes=len(notes), vocabulary='선별 자료만 공개',
        scope='공개판의 전사와 본문·주석·감수 절차 대조',
        missing={k:'별도 공개 자료 없음' for k,v in out.items() if not v},
        history=public_history(disclosure, verified), models=disclosure['models'])
    out['README.md'] = f'# 『정토십요』 {work} · {key}\n\n{warning}\n\n인용 시 판과 구절 ID를 함께 적습니다.\n'
    proof = dict(work=work, procedure='D3-D4-D5', previous=previous, basis=STEPS[end-1], steps=steps,
                 complete=True, critical=0, unread=0, human_confirmed=True,
                 content=hashes(verified.get('d5',rec) if stage!='D4' else rec))
    manifest = dict(schema='v1', unit=unit, stage=stage, label=title, cycle=cycle, source=rec['source'],
                    number=number, stamp=stamp(rec), parent=prior['stamp'] if prior else None,
                    date=day, closed=closed, mode='simulation' if simulation else 'candidate',
                    assets=assets, rights=catalog['rights'], warning=warning, correction=correction,
                    citation=rel, rule='0.10', review=proof)
    bundle(folder/rel, out, manifest)
    versions[key] = rel
    item['default'] = latest_key(versions)
    return key


def _write_catalog(folder, catalog):
    catalog['files'] = fileset(folder)
    put(folder/'catalog.json', catalog)
    return digest(folder/'catalog.json')


def _copy_base(base, folder):
    """Copy only a verified catalog. The historical pilot release remains byte-for-byte intact."""
    need(base.is_dir() and not base.is_symlink() and not (base/'catalog.json').is_symlink(), '기존 공개 목록 경로')
    catalog = load(base/'catalog.json')
    need(fileset(base)==catalog['files'], '기존 공개판 해시·파일 대조')
    receipt_path = ARCHIVE/'releases/FRONT-C01-p001.json'
    need(digest(receipt_path)==ORIGINAL_RECEIPT_SHA256, '권두 시범본 확인서 해시')
    original = load(receipt_path)
    for path,checksum in original['files'].items():
        if path.startswith('data/') and path != 'data/catalog.json':
            need(catalog['files'][path[5:]]['sha256']==checksum, '권두 시범본 변경 금지')
    for path in catalog['files']:
        put(folder/path, (base/path).read_bytes())
    return catalog


def prepare(desk: Path, stage: str, public: dict, output: Path, base: Path=BASE):
    from v10.flow import issue
    need(not output.exists() and not output.is_symlink(), '기존 판·후보 덮어쓰기 금지')
    verified = issue(desk, stage)
    need(verified['record']['stage']==stage and verified['trial'] is False, '실제 고정판과 일치해야 함')
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp)/'data'
        catalog = _copy_base(base,folder)
        key = _append(folder,catalog,verified,public,simulation=False)
        checksum = _write_catalog(folder,catalog)
        result = verify(folder)
        need(checksum == result['catalog'] and issue(desk,stage) == verified, '검증 중 인계판 변경')
        need(not output.exists(), '동시 발행')
        folder.rename(output)
    return dict(key=key,catalog_sha256=checksum,files=len(catalog['files'])+1)


def package_files(folder):
    cat = load(folder/'catalog.json')
    need(fileset(folder)==cat['files'], '승인 목록 해시 불일치')
    return {'data/catalog.json': digest(folder/'catalog.json'), SCHEMA:digest(SPEC/'bundle.schema.json'),
            **{'data/'+k:v['sha256'] for k,v in cat['files'].items()}}


def receipt(desk,stage,public,folder,approval,output,base=BASE):
    """새로운 발행 확인서만 쓴다. 출판 권리·수신 검증·발행 책임자 확인은 사람이 한다."""
    from v05 import policy
    verify(folder)
    with TemporaryDirectory() as tmp:
        rebuilt=prepare(desk,stage,public,Path(tmp)/'data',base)
        need(digest(folder/'catalog.json') == approval['catalog_sha256'] == rebuilt['catalog_sha256'],
             '마감판·후보·공개 승인 대상 불일치')
    cat=load(folder/'catalog.json')
    files=package_files(folder)
    approved_on = _approval_day(approval, public['date'],
        (load(folder/path/'manifest.json') for u in cat['units'].values() for path in u['versions'].values()))
    release=approval['release']
    need(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]*',release) and '..' not in release and
         release!='FRONT-C01-p001' and not (ARCHIVE/'releases'/(release+'.json')).exists(),
         '신규 발행 ID 필요')
    need(approval['responsible'].strip() and all(approval.get(k) is True for k in
         ['approved','reader_checked','privacy_checked','disclosure_checked','baseline_checked'])
         and approval['terms']==cat['rights'] and approval['rights']==files
         and approval['reader_sha256']==digest(SPEC/'reader.mjs')
         and approval['base_catalog_sha256']==digest(base/'catalog.json'),
         '수신 검증·책임자·공개 범위·파일별 권리·이전 공개 목록 확인')
    reg=policy.verify()
    need(reg['current_rule_contract']==CONTRACT and reg['current_rule_release_approved'] is True,
         '양측 수신 규격 정식 채택 전에는 공개 확인서를 만들 수 없습니다')
    result=dict(project=PROJECT, release=release, date=public['date'], approved_on=approved_on, status='approved',
                contract=CONTRACT,catalog='data/catalog.json',catalog_sha256=approval['catalog_sha256'],
                package_sha256=fingerprint(files),files=files,terms=cat['rights'],
                units=sorted(cat['units']),versions=sorted({key for u in cat['units'].values() for key in u['versions']}),
                default={unit:u['default'] for unit,u in cat['units'].items()})
    need(not output.exists() and output.name==release+'.json', '확인서 경로와 발행 ID 확인')
    put(output,result)
    return dict(release=release,receipt_sha256=digest(output),package_sha256=result['package_sha256'])

def main(argv):
    cli=argparse.ArgumentParser(prog='project.py publish10', description='D4·R 발행 검토, 오프라인 전용')
    commands=cli.add_subparsers(dest='action',required=True)
    for action,title in [('prepare','고정판과 공개 선별표에서 후보 생성'),
                         ('receipt','재구축 대조와 별도 승인 후 확인서 작성')]:
        parser=commands.add_parser(action,help=title)
        parser.add_argument('desk',type=Path)
        parser.add_argument('stage',help='D4 또는 해당 주기의 R 번호')
        parser.add_argument('disclosure',type=Path,help='공개 선별표 JSON')
        parser.add_argument('data',type=Path,help='후보 data 디렉터리')
        parser.add_argument('--base',type=Path, default=BASE,help='기존 전체 공개판 목록 디렉터리')
        if action=='receipt':
            parser.add_argument('approval',type=Path,help='별도 공개 승인 JSON')
            parser.add_argument('output',type=Path,help='발행 ID와 같은 확인서 파일명')
    parser=commands.add_parser('verify',help='수신 규격·해시·증빙·판 관계 대조')
    parser.add_argument('data',type=Path)
    parser.add_argument('--simulation',action='store_true')
    demo=commands.add_parser('demo',help='공개할 수 없는 합성 예제 생성과 검증')
    demo.add_argument('data',type=Path,help='새 격리 디렉터리')
    args=cli.parse_args(argv)
    if args.action=='demo':
        from v10_public_demo import generate
        generate(args.data)
        result=verify(args.data,True)
    elif args.action=='verify':
        result=verify(args.data,args.simulation)
    else:
        inputs=(args.desk,args.stage,load(args.disclosure),args.data)
        if args.action=='prepare':
            result=prepare(*inputs,base=args.base)
        else:
            result=receipt(*inputs,load(args.approval),args.output,base=args.base)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    import sys
    main(sys.argv[1:])
