"""권두 C01 최초 발행의 D1과 D2를 구절별로 대조한다."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reader import browse, require

FIRST = 'f16832203d31a93a59b681a5e9e535f361a034c7e0796fb068f2aab7723055a0'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('unit', choices=('01','02','03','04','05'))
    parser.add_argument('--id')
    args = parser.parse_args()
    require(sha256((args.directory/'catalog.json').read_bytes()).hexdigest() == FIRST,
            '권두 최초 발행 목록으로 실행하세요. 다른 발행분은 해당 판의 안내를 확인하세요.')
    first = browse(args.directory, args.unit, 'C01/D1/p001')
    second = browse(args.directory, args.unit, 'C01/D2/p001')
    entries = second['research']['changes']
    require(list(first['segments']) == list(second['segments']) == [x['id'] for x in entries], '구절 순서')
    require(not args.id or args.id in first['segments'], '해당 편에 없는 구절 ID')
    print(first['metadata']['title'], '· 시범본 · 예외 공개 · 인간 전편 감수 전')
    print('현재 D3는 타 계열 AI 교차감수와 토론, D4는 인간 정합성 감수, D5는 인간 한국어 윤문입니다.')
    for x in entries:
        rid = x['id']
        if args.id and rid != args.id:
            continue
        a, b = first['segments'][rid], second['segments'][rid]
        require((x['before'], x['after']) == (a['ko'], b['ko']), rid+' 변경표 불일치')
        print('\n'+rid, a['source']['address'], a['source']['original'])
        for v, name in ((first, 'AI 초역'), (second, '동일 계열 AI 재검토본')):
            row = v['segments'][rid]
            print(v['edition'], name, '·', row['ko'])
            for note in row['notes']:
                print('  ', note['id'], note['kind'], note['body'])
        print('당시 변경표 ·', x['reason'])
    print('\n구절별 검토 메모와 이력 안내 · docs/front-review-guide.md')


if __name__ == '__main__':
    main()
