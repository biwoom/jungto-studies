"""한 번의 선독에 한 개의 macOS 샌드박스와 새 Codex CLI 대화를 쓴다."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

from v05 import ROOT, need, sha

SANDBOX = '/usr/bin/sandbox-exec'
DISABLED = ('shell_tool', 'unified_exec', 'shell_snapshot', 'apps', 'plugins',
            'hooks', 'memories', 'multi_agent', 'multi_agent_v2', 'browser_use',
            'computer_use', 'image_generation', 'js_repl', 'skill_search', 'goals')
LIMIT = 16 * 1024 * 1024


def native():
    need(sys.platform == 'darwin' and Path(SANDBOX).is_file(),
         '이 실행기는 macOS sandbox-exec가 필요합니다. 일반 실행으로 전환하지 않습니다.')
    exe = Path(shutil.which('codex') or '').resolve()
    if exe.name == 'codex.js':
        arch = {'arm64': 'arm64', 'x86_64': 'x64'}[platform.machine()]
        exe = (exe.parents[1] / 'node_modules/@openai' / ('codex-darwin-' + arch)
               / 'vendor' / (platform.machine().replace('arm64', 'aarch64') + '-apple-darwin')
               / 'bin/codex').resolve()
    need(exe.is_file() and exe.name == 'codex' and os.access(exe, os.X_OK)
         and not exe.is_relative_to(ROOT), '작업실 밖의 네이티브 Codex CLI 설치 확인')
    return exe


def profile(box, exe, auth=None, *, network=''):
    # 사용자 폴더, 전체 /tmp, 홈 설정, 검색 인덱스, 자식 프로세스에는 권한을 주지 않는다.
    def quoted(path):
        path = str(path)
        need(not re.search(r'["\\\x00-\x1f]', path), '격리 경로 확인')
        return '"' + path + '"'
    login = f'(allow file-read* (literal {quoted(auth)}))(allow file-read-metadata (path-ancestors {quoted(auth)}))' if auth else ''
    return f'''(version 1)
(deny default)
(import "dyld-support.sb")
(allow file-map-executable (literal {quoted(exe)}) (literal "/bin/cat") (subpath "/System/Library") (subpath "/usr/lib"))
(allow process-exec (literal {quoted(exe)}) (literal "/bin/cat"))
(allow file-read* (literal {quoted(exe)}) (literal "/bin/cat")
    (subpath "/System/Library") (subpath "/usr/lib") (subpath "/usr/share")
    (subpath "/private/etc/ssl") (literal "/private/etc/resolv.conf")
    (literal "/private/etc/hosts") (literal "/dev/random") (literal "/dev/urandom"))
(allow file-read-metadata file-test-existence (path-ancestors {quoted(box)})
    (literal "/etc") (literal "/private/etc") (literal "/var") (literal "/tmp"))
(allow file-read* (subpath "/private/etc/codex") (literal "/private/etc/passwd"))
(allow file-read* file-write* (subpath {quoted(box)}) (literal "/dev/null"))
(allow sysctl-read)
(allow mach-lookup (global-name "com.apple.system.logger")
    (global-name "com.apple.cfprefsd.daemon") (global-name "com.apple.cfprefsd.agent")
    (global-name "com.apple.system.notification_center")
    (global-name "com.apple.trustd.agent") (global-name "com.apple.trustd")
    (global-name "com.apple.dnssd.service") (global-name "com.apple.SystemConfiguration.configd")
    (global-name "com.apple.networkd") (global-name "com.apple.SystemConfiguration.SCNetworkReachability"))
(allow ipc-posix-shm-read* (ipc-posix-name "apple.shm.notification_center")
    (ipc-posix-name-prefix "apple.cfprefs."))
{login}
{network}'''


def execute(command, box, env, payload=b'', timeout=30):
    with subprocess.Popen(command, cwd=box, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, env=env, close_fds=True,
                          start_new_session=True) as child:
        try:
            output, error = child.communicate(payload, timeout=timeout)
        except BaseException:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            child.communicate()
            raise
    need(len(output) <= LIMIT and len(error) <= LIMIT, '실행 출력 한도 초과')
    return child.returncode, output, error


def setup(base, exe, auth=None, *, network=''):
    box = base / 'empty'
    box.mkdir(mode=0o700)
    home = box / 'cli'
    home.mkdir(mode=0o700)
    env = dict(HOME=str(box), CODEX_HOME=str(home), TMPDIR=str(box), PATH='/usr/bin:/bin',
               LANG='en_US.UTF-8', TERM='dumb')
    if auth:
        # 인증은 CLI가 직접 처리한다. 로그인 파일을 복사하거나 내용을 읽어 기록하지 않는다.
        need(auth.is_file() and not auth.is_symlink() and not auth.is_relative_to(ROOT),
             'Codex CLI의 파일 로그인 확인 필요')
        (home / 'auth.json').symlink_to(auth)
    command = [SANDBOX, '-p', profile(box, exe, auth, network=network)]
    inside, outside = box / 'probe', base / 'denied'
    inside.write_bytes(b'allowed')
    outside.write_bytes(os.urandom(32))
    symlink = box / 'link'
    symlink.symlink_to(outside)
    code, out, _ = execute(command + ['/bin/cat', str(inside)], box, env)
    need(code == 0 and out == b'allowed', 'macOS 격리 시작 실패. 원문 전달 중단')
    for file in (outside, symlink, Path(__file__).resolve()):
        code, out, err = execute(command + ['/bin/cat', str(file)], box, env)
        need(code != 0 and not out and (b'Operation not permitted' in err or b'Permission denied' in err),
             '접근 차단 시험 실패. 원문 전달 중단')
    symlink.unlink()
    inside.unlink()
    code, out, _ = execute(command + [str(exe), '--version'], box, env)
    need(code == 0 and re.fullmatch(rb'codex-cli [0-9.]+', out.strip()), '격리된 Codex 실행 실패')
    return command + [str(exe)], box, env, out.strip().decode()


def arguments(values):
    model, effort = values.get('model_id', ''), values['effort']
    need(values['family'] == 'OpenAI' and re.fullmatch(r'(gpt-|codex-|o[1-9])[A-Za-z0-9_.-]+', model)
         and re.fullmatch('[a-z]+', effort), '최초 회신에 CLI model_id와 추론 설정의 실제 값이 필요합니다')
    args = ['exec', '--ephemeral', '--json', '--ignore-user-config', '--skip-git-repo-check',
            '--sandbox', 'read-only', '--model', model,
            '-c', 'model_reasoning_effort=' + json.dumps(effort),
            '-c', 'web_search="disabled"', '-c', 'approval_policy="never"',
            '-c', 'project_doc_max_bytes=0', '-c', 'history.persistence="none"',
            '-c', 'mcp_servers={}', '-c', 'analytics.enabled=false']
    for feature in DISABLED:
        args.extend(['--disable', feature])
    return args


def argument_hash(values):
    return sha(json.dumps(arguments(values)))


def strict_json(raw):
    def unique(pairs):
        obj = dict(pairs)
        need(len(pairs) == len(obj), '중복 JSON 키')
        return obj
    return json.loads(raw, object_pairs_hook=unique)


def response(raw):
    events = [strict_json(line) for line in raw.splitlines() if line]
    names = [e['type'] for e in events]
    need(names[:2] == ['thread.started','turn.started'] and names[-1:] == ['turn.completed'],
         '새 실행·완료 확인 실패')
    messages = []
    for event in events[2:-1]:
        need(event['type'] in ('item.started','item.completed') and
             event['item']['type'] in ('agent_message','reasoning'), '도구 사용 또는 예기치 않은 실행')
        if event['type'] == 'item.completed' and event['item']['type'] == 'agent_message':
            messages.append(event['item']['text'])
    thread = events[0]['thread_id']
    need(re.fullmatch(r'[a-zA-Z0-9_-]{12,100}', thread) and len(messages) == 1, '단일 신규 응답 필요')
    return strict_json(messages[0]), thread


@contextmanager
def session(values):
    """새 대화만 허용한다. 호출 대상, 명령, 환경, 사용자 설정을 원고에서 받지 않는다."""
    exe, args = native(), arguments(values)
    auth = Path(os.environ.get('CODEX_HOME', Path.home()/'.codex')).resolve() / 'auth.json'
    with TemporaryDirectory(dir='/private/tmp', prefix='reading-') as temp:
        command, box, env, version = setup(Path(temp), exe, auth, network='(allow network-outbound (remote tcp "*:443"))')
        yield command, box, env, version, args


def invoke(payload, prepared):
    command, box, env, version, args = prepared
    try:
        code, raw, _ = execute(command + args + ['-'], box, env, payload, timeout=1800)
    except subprocess.TimeoutExpired as exc:
        raise ValueError('격리 실행 시간 초과. 자동 재시도 없음') from exc
    need(code == 0, 'Codex 격리 실행 실패. 로그인과 모델 설정 확인 필요')
    answer, thread = response(raw)
    return answer, dict(thread=thread, version=version, events_sha256=sha(raw),
                        policy_sha256=sha(command[2]), args_sha256=sha(json.dumps(args)))
