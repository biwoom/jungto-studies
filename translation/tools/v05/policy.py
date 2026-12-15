"""적용판에 따라 인계 기록을 검증하고 기획안·시행 규칙·공개 근거를 대조한다."""
from . import ROOT, T, NS, load, digest, stamp, need, fingerprint

# 종전 v05 도구의 상수와 무인수 binding()은 미전환 원고를 계속 처리한다.
RULE = '0.9'
LEGACY = '0.5'
PRIOR = '0.6'
SUPPORTED_RULES = (LEGACY, PRIOR, '0.7', '0.8', RULE)
PROMPT_VERSION = '0.5'
FIELDSET_VERSION = '0.5'
D2_PROTOCOL = '0.8'

CURRENT_RULE = TEXT = '0.10'
PREVIOUS = RULE
D3_PROMPT_VERSION = '0.10'
PREVIOUS_VERSIONS_SHA256 = '5837791c2fefa19713f413573f9e95ddb623de7e350a5d9959c899ac5aebe5e7'
CURRENT_VERSIONS_SHA256 = '2ee15179ae8826149df186dcf0f50df86a6c553ce97bb829eb7da95111017c2f'
ORIGINAL_RECEIPT_SHA256 = '60a45b2227fcd19ab6460fa30656c3c2bb9ddd1bde39c426ea6ec09b4d78dac9'
CATALOG = T/'editorial'/('v'+CURRENT_RULE)/'규칙판.json'
PREVIOUS_CATALOG = T/'editorial'/('v'+PREVIOUS)/'규칙판.json'
PLAN = '정토십요_학술역경과_연구자료공개_기획안_v{}.md'


def local_name(name):
    if name.startswith('schema/'):
        return name.replace('schema/', 'publication/contract/', 1)
    if name.startswith('docs/학술역경_기획안_v'):
        return name.replace('docs/학술역경_기획안_v','docs/정토십요_학술역경과_연구자료공개_기획안_v',1)
    return name


def public_install():
    """전용 표지 없는 내부 작업실은 자료가 빠져도 공개판으로 전환하지 않는다."""
    marker=T/'tools/PUBLIC.md'
    if not marker.exists():
        return False
    need(marker.is_file() and not marker.is_symlink() and marker.resolve().is_relative_to(ROOT)
         and marker.read_text().strip(),'공개 도구 설치 표지 확인')
    need(not any((T/'editorial').glob('v*/규칙판.json')) and not (ROOT/'publication/data').exists(),
         '공개 도구와 내부 작업실을 분리하세요')
    return True


def public_map():
    """공개 상대 경로별 출처를 돌려준다. 내부 등록부와 작업 자료는 포함하지 않는다."""
    need(not public_install(),'공개 파일 목록은 내부 원본에서 생성합니다')
    verify()
    names=load(ROOT/'docs/versions.json')['files']
    return {**{name:local_name(name) for name in names},
            'docs/versions.json':'docs/versions.json',
            'tools/check_versions.py':'translation/tools/check_versions.py'}


def verify():
    previous=ROOT/'docs/versions-v0.9.json'
    current=ROOT/'docs/versions.json'
    need(digest(previous)==PREVIOUS_VERSIONS_SHA256,'직전 대장 해시 불일치')
    need(digest(current)==CURRENT_VERSIONS_SHA256,'현행 대장 해시 불일치')
    prev=load(previous)
    text=load(current)
    if public_install():
        # 두 대장의 해시를 위에서 고정했다. 경로는 공개 대장의 허용 목록만 쓴다.
        for name,h in text['files'].items():
            path=ROOT/name
            need(not path.is_symlink() and path.resolve().is_relative_to(ROOT) and digest(path)==h,
                 '공개 버전 근거 파일 해시 불일치 '+name)
        from .independent import INSTRUCTION, SOURCE
        need(fingerprint(dict(instruction=INSTRUCTION,source=SOURCE))==
             '06b1fb8aa25d4f7686fc3f0ece8b72d9a82ef3dd4c9a8a9b7a1d93d4f3054fde',
             'D2 선독 요청문 또는 원문 허용 필드 변경')
        return {**text,'previous_rule_sha256':prev['rule_sha256']}
    need(digest(PREVIOUS_CATALOG)==prev['rule_sha256'],'직전 규칙판 변경')
    need(digest(CATALOG)==text['rule_sha256'],'현행 규칙판 변경')
    reg=load(CATALOG)
    prior=load(PREVIOUS_CATALOG)
    need(prev['rule']==prev['plan']==reg['previous']==PREVIOUS and
         reg['previous_rule_sha256']==prev['rule_sha256'] and
         digest(T/'editorial/v0.8/규칙판.json')==prior['previous_rule_sha256'],'직전 규칙판 연결')
    need(reg['plan']==reg['rule']==CURRENT_RULE and
         reg['prompt']==D3_PROMPT_VERSION and reg['fields']==FIELDSET_VERSION and reg['form']=='0.5'
         and reg['d2_protocol']==D2_PROTOCOL,'기획안·규칙판·검토 절차 확인')
    from .independent import INSTRUCTION, SOURCE
    need(fingerprint(dict(instruction=INSTRUCTION,source=SOURCE))==reg['d2_input_sha256']==prior['d2_input_sha256'],
         'D2 선독 요청문 또는 원문 허용 필드 변경')
    need(reg['release_contract']=='1.0.0' and reg['candidate_contract']=='1.4.0-rc.1' and
         reg['candidate_max_rule']==PREVIOUS and reg['current_rule_contract']=='1.5.0' and
         reg['current_rule_release_approved'] is False,'발행 규격 확인')
    shared=('plan','rule','previous','effective','form','fields','prompt','d2_protocol',
            'release_contract','candidate_contract','candidate_max_rule','current_rule_contract',
            'current_rule_release_approved','public_exception')
    need(all(text[k]==reg[k] for k in shared) and text['previous_plan']==PREVIOUS
         and text['guide_sha256']==reg['guides'][TEXT],'기획안·운영 규칙과 버전 대장 확인')
    need(text['catalog_sha256']==prev['catalog_sha256'],'기발행 목록 해시 변경')
    for key in ('plans','guides'):
        need(reg[key]=={**prior[key],TEXT:reg[key][TEXT]},'기존 판 보존 '+key)
    for v in reg['plans']:
        need(digest(ROOT/'docs'/PLAN.format(v))==reg['plans'][v],'기획안 해시 불일치 '+v)
        need(digest(T/'editorial'/('v'+v)/'운영안내.md')==reg['guides'][v],'운영 안내 해시 불일치 '+v)
    need(reg['contracts']=={**prior['contracts'],'v1.5':reg['contracts']['v1.5']},'규격 목록 불일치')
    expected={**prev['files'],'docs/versions-v0.9.json':PREVIOUS_VERSIONS_SHA256,
              'docs/'+PLAN.format(PREVIOUS):reg['plans'][PREVIOUS],
              'docs/학술역경_기획안_v0.10.md':reg['plans'][TEXT],
              'docs/번역_운영규칙_v0.10.md':reg['rule_doc_sha256'],
              'docs/역경시스템_버전관리_v0.10.md':reg['version_policy'],
              'schema/v1.5/bundle.schema.json':reg['contracts']['v1.5'],
              'schema/v1.5/reader.mjs':reg['reader_sha256'],
              'schema/v1.5/verify.mjs':reg['verifier_sha256'],
              'schema/v1.5/README.md':reg['contract_guide_sha256']}
    need(text['files']==expected,'직전 대장과 신규 파일 목록 불일치')
    for name,h in expected.items():
        path=ROOT/local_name(name)
        need(not path.is_symlink() and path.resolve().is_relative_to(ROOT) and digest(path)==h,
             '버전 근거 파일 해시 불일치 '+name)
    return {**reg,'rule_sha256':text['rule_sha256']}


def binding(rule=RULE):
    """0.9의 기존 연결은 보존한다. 새 입력에는 버전을 명시한다."""
    need(rule in (RULE,CURRENT_RULE),'미지원 운영 규칙판')
    reg=verify()
    return dict(rule=rule,rule_sha256=reg['rule_sha256'] if rule==CURRENT_RULE else reg['previous_rule_sha256'])


def current_binding():
    return binding(CURRENT_RULE)


def is_original(rec):
    if rec.get('cycle')!='C01' or rec.get('unit') not in NS or rec.get('stage') not in ('D1','D2'):
        return False
    base=ROOT if public_install() else ROOT/'publication'
    path=base/'data/FRONT'/rec['unit']/'cycles/C01'/rec['stage']/'p001/manifest.json'
    receipt=base/'releases/FRONT-C01-p001.json'
    need(digest(receipt)==ORIGINAL_RECEIPT_SHA256 and
         digest(path)==load(receipt)['files'][path.relative_to(base).as_posix()],
         '권두 첫 발행 근거 변경')
    fixed=load(path)
    return fixed['rule']==LEGACY and fixed['stamp']==stamp(rec)

def rule_for(rec):
    if is_original(rec):
        return LEGACY
    need(not (rec.get('cycle')=='C01' and rec.get('unit') in NS and rec.get('stage') in ('D1','D2')),
         '권두 D1·D2의 운영 규칙 변경 금지')
    expected=binding(rec.get('rule'))
    need(all(rec.get(k)==v for k,v in expected.items()),'운영 규칙 또는 규칙판 해시 불일치')
    return expected['rule']


def _check_internal():
    from .cli import first
    from . import seed
    from .models import front_pair
    for n in NS:
        pair=front_pair(n)
        for rec,entry in zip((first(n),seed(n)),pair):
            need(rule_for(rec)==LEGACY and entry['target']['stamp']==stamp(rec),'구판 모델 연결')


def version_check():
    reg=verify()
    if public_install():
        receipt=ROOT/'releases/FRONT-C01-p001.json'
        need(not receipt.is_symlink() and receipt.resolve().is_relative_to(ROOT)
             and digest(receipt)==ORIGINAL_RECEIPT_SHA256,'권두 시범본 최초 발행 확인서 해시')
        release=load(receipt)
        need(release['status']=='approved' and release['catalog_sha256']==reg['catalog_sha256'],
             '권두 시범본 최초 승인 내역')
        for name,h in release['files'].items():
            path=ROOT/name
            need(not path.is_symlink() and path.resolve().is_relative_to(ROOT) and digest(path)==h,
                 '시범본 복원 파일 해시 불일치 '+name)
        print('공개 배포본 · 기발행 확인서와',len(release['files']),'개 대조 · 내부 원고·모델 대장은 별도 확인 필요')
    else:
        _check_internal()
    print('기획안 v'+TEXT,'· 운영 v'+CURRENT_RULE,'규칙판 SHA-256',reg['rule_sha256'])
    print('권두 D1·D2 10판 시범본 · 예외 공개 · 인간 전편 감수 전 · D3 요청문',D3_PROMPT_VERSION,
          '· D2 독립독해',D2_PROTOCOL)
    print('권두 발행 규격',reg['release_contract'],'· 종전 운영',PREVIOUS,
          '· 새 수신 규격',reg['current_rule_contract'],'· 실제 신규 발행 승인 전')
