"""공개 저장소 루트에서 실행한다. 외부 접속이나 내부 원고가 필요 없다."""
from pathlib import Path
from hashlib import sha256
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]

def read(name):
    path = ROOT / name
    if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
        raise SystemExit('검증 파일의 경로를 확인하세요 · ' + name)
    return path.read_bytes()

def obj(name):
    return json.loads(read(name))

def check(ok, item):
    if not ok:
        raise SystemExit('검증 실패 · ' + item)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rules-only',action='store_true',help='발행 자료는 읽지 않고 공개 규정만 확인')
    opts=parser.parse_args()
    reg = obj('docs/versions.json')
    check(reg['plan']==reg['rule']=='0.10' and reg['previous_plan']==reg['previous']=='0.9'
          and reg['d2_protocol']=='0.8' and reg['prompt']=='0.10' and reg['fields']==reg['form']=='0.5',
          '기획·운영 규칙과 D2·D3 절차')
    check(reg['candidate_contract']=='1.4.0-rc.1' and reg['candidate_max_rule']=='0.9'
          and reg['release_contract']=='1.0.0' and reg['current_rule_contract']=='1.5.0'
          and reg['current_rule_release_approved'] is False, '호환 범위')
    check(reg['public_exception']=={
        'release':'FRONT-C01-p001','units':['01','02','03','04','05'],'cycle':'C01',
        'stages':['D1','D2'],'number':'p001','label':'시범본 · 예외 공개 · 인간 전편 감수 전'},
        '시범본 예외 범위')
    old='docs/versions-v0.9.json'
    check(sha256(read(old)).hexdigest()=='5837791c2fefa19713f413573f9e95ddb623de7e350a5d9959c899ac5aebe5e7',
          '직전 버전 대장')
    prior=obj(old)
    check(reg['catalog_sha256']==prior['catalog_sha256'], '기발행 목록 해시')
    check(all(reg['files'].get(k)==v for k,v in prior['files'].items()),'이전판 보존')
    expected = set(prior['files']) | {old, 'docs/학술역경_기획안_v0.10.md',
              'docs/정토십요_학술역경과_연구자료공개_기획안_v0.9.md',
              'docs/번역_운영규칙_v0.10.md','docs/역경시스템_버전관리_v0.10.md',
              'schema/v1.5/bundle.schema.json','schema/v1.5/reader.mjs',
              'schema/v1.5/verify.mjs','schema/v1.5/README.md'}
    check(set(reg['files']) == expected, '근거 파일 목록')
    check(sha256(read('docs/versions.json')).hexdigest()=='e7c3de4fc4329bbaa910d714647d0ac0c69d9a630305a890afc2d728e303e9af',
          '현행 버전 대장')
    for name, digest in reg['files'].items():
        check(sha256(read(name)).hexdigest() == digest, name)
    if opts.rules_only:
        print('기획안·운영 규칙 0.10, 직전 운영 0.9, 규격 6종, 근거',len(expected),'개 확인 · 발행 자료 미검사')
        return
    check(sha256(read('releases/FRONT-C01-p001.json')).hexdigest()==
          '60a45b2227fcd19ab6460fa30656c3c2bb9ddd1bde39c426ea6ec09b4d78dac9','권두 최초 확인서 해시')
    receipt = obj('releases/FRONT-C01-p001.json')
    check(receipt['status'] == 'approved' and receipt['catalog_sha256'] == reg['catalog_sha256'],
          '최초 발행 확인서')
    for name, digest in receipt['files'].items():
        check(sha256(read(name)).hexdigest() == digest, name)
    cat = obj('data/catalog.json')
    check(sha256(read('data/catalog.json')).hexdigest()==reg['catalog_sha256'],'권두 목록 해시')
    check(set(cat['units']) == {'01','02','03','04','05'}, '권두 범위')
    for n, unit in cat['units'].items():
        check(set(unit['versions']) == {'C01/D1/p001','C01/D2/p001'}, n)
        for key, folder in unit['versions'].items():
            m = obj('data/'+folder+'/manifest.json')
            check(m['unit'] == n and m['stage'] == key.split('/')[1] and m['rule'] == '0.5', folder)
    print('기획안·운영 규칙 0.10, 직전 운영 0.9, 규격 6종, 최초 발행 확인서와 권두 시범본 10판 일치')

if __name__ == '__main__':
    main()
