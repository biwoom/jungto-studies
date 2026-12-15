"""공개 규칙과 합성 자료를 검증한다. 내부 검증은 격리 사본을 사용한다."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from v05 import ROOT, policy, need, models, tasks, js, fingerprint, now, load, digest


def roles():
    from unittest.mock import patch
    with TemporaryDirectory() as folder, patch.object(models, 'HOME', Path(folder)):
        def job(stage):
            return tasks.job('BOOK-07', 'C01', stage)

        def denied(fn, *args):
            try:
                fn(*args)
            except ValueError:
                return
            raise AssertionError('허용할 수 없는 회차 ' + str(args))

        for stage in tasks.REVIEW10:
            denied(tasks.request, [job(stage)], '모의', '전편',
                   'Codex' if stage in ('D3-A','D3-B') else 'Claude Code')
        denied(tasks.request, [job('D3-A'),job('D3-B')], '모의', '전편', 'Claude Code')
        req = tasks.request([job('D3-A')], '모의', '전편', 'Claude Code')
        pid = req['process']
        denied(tasks.check, pid, job('D3-A'))
        tasks.approve(pid, dict(role='연구책임자', confirmed=True, response_id='trial'+pid,
            response='합성 기록', received_at=now(), request_sha256=fingerprint(req),
            values=dict(family='Anthropic', model='Claude 모의', version='모의판', effort='모의 설정')))
        tasks.check(pid, job('D3-A'))
        denied(tasks.check, pid, job('D3-B'))
        denied(tasks.check, pid, job('D4-A'))
        denied(tasks.check, pid, dict(job('D3-A'),cycle='C02'))
        denied(tasks.begin, pid, job('D3-A'), '모의', ['0'*64], ['01'])
        print('D3-A/B 별건 확인 및 주모델 범위 분리 · 종전 승인 재사용과 외부 자동 실행 거부')


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='내부 작업실의 구판 회귀시험도 함께 실행')
    options = parser.parse_args(argv)
    public = policy.public_install()
    need(not (public and options.full), '내부 회귀시험에는 별도 작업실과 자료가 필요합니다')
    policy.version_check()
    need(policy.current_binding()['rule']=='0.10', '신규 D1의 운영 규칙')
    roles()
    if not public:
        subprocess.run([sys.executable,'-B','translation/tools/check_restored_versions.py'], cwd=ROOT,check=True)
        if options.full:
            from v05.acceptance import run
            run()
        else:
            from v05.independent_checks import run
            with TemporaryDirectory() as folder:
                run(Path(folder))
    suite=unittest.defaultTestLoader.loadTestsFromNames(['test_v10_flow','test_v10_public','test_isolation','test_sequence'])
    results=unittest.TextTestRunner(verbosity=2).run(suite)
    need(results.wasSuccessful() and results.testsRun and not results.skipped, '격리 시험 실패 또는 누락')
    print('v0.10 검증 완료 · 실제 외부 요청·인간 서명·연구본 발행 없음')
