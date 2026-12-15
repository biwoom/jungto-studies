"""macOS 네이티브 Codex와 로컬 모의 서버를 사용한다. 실제 로그인·모델 호출은 없다."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from v05 import js, need, sha
from v10 import worker
from codex_fixture import serve
from test_isolation import IsolationTest


def check():
    exe = worker.native()
    threads = set()
    case = IsolationTest('test_two_units_and_no_resend')

    def dispatch(payload, values):
        # 실제 모델이나 사용자 인증으로 전환되는 경로가 없다.
        reply, meta = case.invoke(payload,values)
        with serve(js(reply)) as (url,requests), TemporaryDirectory(dir='/private/tmp') as folder:
            port = urlsplit(url).port
            link = f'(allow network-outbound (remote tcp "localhost:{port}"))'
            opts = ['-c','model_provider="fixture"', '-c','model_providers.fixture='
                    + '{name="Fixture",base_url="' + url + '",wire_api="responses",'
                    'request_max_retries=0,stream_max_retries=0}']
            root = Path(folder)
            fake = root/'auth.json'
            fake.write_text('{}')
            cmd, box, env, version = worker.setup(root,exe,fake,network=link)
            args = worker.arguments(values)
            code, raw, _ = worker.execute(cmd + args + opts + ['-'],box,env,payload,45)
            need(not code and len(requests)==1,'모의 Codex 요청 횟수·종료 확인')
            # 빈 모의 모델 목록 경고만 시험에서 분리한다. 실제 실행은 모든 오류를 거부한다.
            events = [line for line in raw.splitlines()
                      if b'Model metadata for `gpt-synthetic` not found.' not in line]
            result, thread = worker.response(b'\n'.join(events))
            need(result==reply and thread not in threads,'새 실행 또는 응답 분리 실패')
            threads.add(thread)
            request = requests[0]
            inputs = [part.get('text') for item in request['input'] if item.get('role')=='user'
                      for part in item['content'] if part.get('type')=='input_text']
            need(payload.decode() in inputs and not request.get('previous_response_id')
                 and all(x not in js(request) for x in
                         ('비공개 초역 근거','모의 역문','준비자 비공개 조사','모의 절차 확인')),
                 '승인 입력과 요청 본문 대조 실패')
            need(not ({t.get('name',t['type']) for t in request['tools']}
                      - {'request_user_input','view_image'}), '예기치 않은 도구 제공')
            print(version,'모의 서버 격리 실행',len(threads))
            return result,dict(meta,thread=thread,version=version,events_sha256=sha(raw),
                               policy_sha256=sha(cmd[2]))
    try:
        case.setUp()
        case.worker.side_effect=dispatch
        case.test_two_units_and_no_resend()
    finally:
        case.doCleanups()
    need(len(threads)==4,'모의 두 편의 실행 횟수 확인')
    print('모의 두 편 · 대화 4건 · 직접 경로와 심볼릭 링크 및 작업실 읽기 차단 · 외부 모델 요청 없음')


if __name__ == '__main__':
    check()
