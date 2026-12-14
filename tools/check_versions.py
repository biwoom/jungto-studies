"""공개 저장소 루트에서 실행한다. 외부 접속이나 내부 원고가 필요 없다."""
from pathlib import Path
from hashlib import sha256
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
    reg = obj('docs/versions.json')
    check(reg['plan'] == '0.6.2' and reg['previous_plan'] == '0.6.1' and reg['rule'] == '0.6' and reg['previous'] == '0.5', '기획 및 운영 규칙')
    expected = {'docs/학술역경_기획안_v0.5.md', 'docs/학술역경_기획안_v0.6.md',
                'docs/학술역경_기획안_v0.6.1.md', 'docs/번역_운영규칙_v0.6.1.md',
                'docs/역경시스템_버전관리_v0.6.1.md',
                'docs/학술역경_기획안_v0.6.2.md', 'docs/번역_운영규칙_v0.6.2.md',
                'docs/역경시스템_버전관리_v0.6.2.md',
                'docs/역경시스템_버전관리.md', 'docs/번역_운영규칙_v0.6.md',
                'schema/v1/bundle.schema.json', 'schema/v1.1/bundle.schema.json',
                'schema/v1.2/bundle.schema.json', 'schema/v1.2/reader.mjs'}
    check(set(reg['files']) == expected, '근거 파일 목록')
    for name, digest in reg['files'].items():
        check(sha256(read(name)).hexdigest() == digest, name)
    receipt = obj('releases/FRONT-C01-p001.json')
    check(receipt['status'] == 'approved' and receipt['catalog_sha256'] == reg['catalog_sha256'],
          '최초 발행 확인서')
    for name, digest in receipt['files'].items():
        check(sha256(read(name)).hexdigest() == digest, name)
    cat = obj('data/catalog.json')
    check(set(cat['units']) == {'01','02','03','04','05'}, '권두 범위')
    for n, unit in cat['units'].items():
        check(set(unit['versions']) == {'C01/D1/p001','C01/D2/p001'}, n)
        for key, folder in unit['versions'].items():
            m = obj('data/'+folder+'/manifest.json')
            check(m['unit'] == n and m['stage'] == key.split('/')[1] and m['rule'] == '0.5', folder)
    print('기획안 0.6.2, 운영 0.6, 직전 운영 0.5, 규격 3종, 최초 발행 확인서와 권두 10판 일치')

if __name__ == '__main__':
    main()
