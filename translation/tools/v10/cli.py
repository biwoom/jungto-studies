"""v0.10 D2 인계 후 검토부터 R까지. 네트워크 발신과 기명 대행은 없다."""
from argparse import ArgumentParser
from pathlib import Path
from v05 import load, put, digest, need, js
from . import flow, cross


def main(argv):
    p = ArgumentParser(prog='project.py review10', description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    for name, help_text in (
        ('status','현재 단계·작업 기록 해시·원고 경로 확인'),
        ('form','다음 단계 전용 내부 확인서를 만든다'),
        ('record','확인서와 실제 실행·원고를 대조해 새 기록으로 고정'),
        ('open','D3-C 이후 인간 감수 원고를 준비하거나 편집 중 파일 경로 확인'),
        ('preview','현재 저장본 검사 및 최신 목차·읽기본·대역본·각주·변경표 확인'),
        ('copy','사전 승인을 받은 해당 요청 하나만 빈 로컬 폴더에 복사'),
        ('check','기록 전체와 지정한 발행 기준판의 내용·인계 범위 검증')):
        parser = sub.add_parser(name, help=help_text)
        parser.add_argument('desk', type=Path, help='translation/review10/편ID/주기')
        if name in ('form','copy'):
            parser.add_argument('--out', type=Path, required=True)
        if name in ('record','form'):
            parser.add_argument('--response', type=Path, help='D3에서 받은 응답 원본')
        if name == 'form':
            parser.add_argument('--process', help='task confirm으로 확인한 실행 과정')
            parser.add_argument('--basis', type=Path, help='D3-B 제공용 추가 전거만 담은 JSON 목록')
        if name == 'record':
            parser.add_argument('--input', type=Path, required=True)
        if name == 'check':
            parser.add_argument('--stage', help='D4 또는 R1 등')
    args = p.parse_args(argv)
    desk = args.desk
    if args.action == 'open':
        path = flow.open_edit(desk)
        for label in ('00-감수안내.md','D4-C-한국어.md','협의.md'):
            if (path.parent/label).is_file():
                print(path.parent/label)
        print(path)
        return
    if args.action == 'preview':
        print(flow.preview(desk))
        return
    if args.action in ('form','record'):
        raw = args.response.read_bytes() if args.response else None
        if args.action == 'form':
            obj = flow.form(desk, process=args.process, basis=load(args.basis) if args.basis else None, response=raw)
            put(args.out, obj)
            print(args.out)
        else:
            print(flow.submit(desk, load(args.input), response=raw))
        return
    s = flow.replay(desk)
    if args.action == 'copy':
        folder = args.out
        need('start' in s and not s['root']['trial'], '운영 자료·해당 실행의 사전 승인 필요')
        need(not folder.resolve().is_relative_to(flow.ROOT) and not folder.is_symlink()
             and (not folder.exists() or not any(folder.iterdir())), '작업실 밖 빈 경로 필요')
        grant = s['start']['grant']
        need(cross.proof(s['root'], grant['phase'], grant['model']['process']) == grant['model'],
             '승인 모델 확인 필요')
        put(folder/'request.json', s['start']['request'])
        print(folder/'request.json', '요청 식별값', grant['request_sha256'])
        return
    if args.action == 'check' and args.stage:
        item = flow.issue(desk, args.stage)
        print(js(item['steps']))
        return
    print('모의' if s['root']['trial'] else '운영', '다음 단계', s['next'], '이력', s['number'], s['head'])
    if s['next'].startswith(('D4-', 'D5-')):
        path = flow.workpath(s)
        print(path, digest(path) if path.is_file() else 'open으로 원고 준비')
