# D1 초역과 D2 선독을 분리해 실행하는 법

2026년 12월 15일 · 운영 v0.10 · 요청문 isolate-1 · [운영 규칙](../../docs/번역_운영규칙_v0.10.md)

한 번의 모델 확인으로 여러 편을 순서대로 진행할 수 있다. 각 편의 D1 초역과 D2 원문 선독은 각각 새 Codex CLI 프로세스와 새 대화에서 실행한다. D2가 전편을 읽고 독법을 고정하면 주 작업 환경에서 초역과 대조한다. D2 통독·재독과 판정은 직접 수행하고 기록한다. 도구는 D3 교차감수를 준비하는 데서 멈춘다.

## 먼저 확인할 사항

- 실행 대상은 macOS의 네이티브 Codex CLI와 Python 3.11 이상이다. 실제 작업에는 CLI 파일 로그인, 승인된 서비스와 원문 입력 권리, 내부 전사판과 어휘 조사 자료가 필요하다. 지원하지 않는 환경에서 자동으로 다른 실행기로 전환하지 않는다.
- 각 실행에서 임시 홈과 작업 폴더를 만들고 사용자 설정·기억·셸·검색·플러그인·다른 에이전트를 끈다. 환경 변수를 새로 구성하고 승인 입력을 표준입력으로 전달한다. 이전 대화나 작업실을 열 수 없도록 macOS 접근 정책을 적용한다. 일반 경로, 심볼릭 링크, 작업실의 파일을 읽지 못하는지 실행 전에 검사한다.
- CLI는 실행에 필요한 시스템 파일과 기존 로그인 파일을 읽을 수 있다. 인증 파일은 복사하지 않는다. 실제 서비스용 CLI에는 TCP 443 통신이 허용된다. 네트워크 목적지를 특정 호스트로 제한하는 기능은 없다. 사용한 CLI 버전과 요청 설정, 대화 식별자, 입력과 결과 해시를 기록한다. 서버 내부에서 적용한 모델이나 저장 정책, CLI 내부의 전송 재시도 횟수까지 증명하지는 않는다.
- 기존 구판, 별도로 격리된 수동 작업, 종전 확인 기록은 그대로 유지한다. 새 실행을 쓸 때는 최초 요청에 아래 `plan`을 포함한다. 같은 대화에서 ‘앞의 내용을 무시하라’고 지시하는 방법은 독립독해로 인정하지 않는다.

## 1. 실행 순서와 모델 확인

작업실 루트에서 다음 명령을 사용한다. 범위 파일과 회신 파일은 비공개로 관리한다.

~~~sh
tool=translation/tools/project.py
python3 -B "$tool" versions
python3 -B "$tool" task request --input 범위.json
~~~

아래는 한 편의 범위 예시다. 여러 편이면 `jobs`에 편마다 네 단계를 순서대로 이어 쓰고 `plan`에도 같은 순서로 한 행씩 더한다. 짧은 글과 장편의 독해 단위는 별도 ID로 관리한다.

~~~json
{
  "purpose": "합본 순서에 따른 초역과 독립 재검토",
  "scope": "해당 편의 표제·소자·주석을 포함한 전편",
  "environment": "Codex",
  "jobs": [
    {"work":"BOOK-A","cycle":"C01","stage":"D0"},
    {"work":"BOOK-A","cycle":"C01","stage":"D1"},
    {"work":"BOOK-A","cycle":"C01","stage":"D2-read"},
    {"work":"BOOK-A","cycle":"C01","stage":"D2"}
  ],
  "plan": [{"work":"BOOK-A","cycle":"C01","source_sha256":"D0"}]
}
~~~

출력한 과정 번호를 `pid`로 사용한다. 연구책임자의 실제 회신에 요청 해시, 회신 식별 근거와 수신 시각을 연결한다. `values`에 제공사 계열 `family`, 모델 표시명 `model`, 버전 `version`, CLI의 실제 모델 식별값 `model_id`와 소문자 추론 설정 `effort`를 기록한다. 화면 표시명으로 실행 식별값을 추정하지 않는다. 최초 확인과 원고의 서비스 입력 허용 범위를 확인한 뒤에만 진행한다.

~~~sh
python3 -B "$tool" task confirm --process "$pid" --input 회신.json
python3 -B "$tool" isolate status --process "$pid"
~~~

`source_sha256`이 `D0`이면 같은 과정에서 해당 편의 D0 전편을 대조하고 `task begin`과 `task result`에 한 건의 완료 기록을 남긴다. D0의 `output_sha256`은 전사 원문 JSON의 `v05.fingerprint` 값이다. UTF-8, `ensure_ascii=False, sort_keys=True, allow_nan=False`인 Python 기본 JSON 직렬화 결과의 SHA-256을 사용한다. 이미 승인·고정된 D0이 있으면 범위 파일에 이 해시를 직접 지정하고 D0 작업을 생략할 수 있다.

## 2. 한 편의 독립 실행

~~~sh
python3 -B "$tool" isolate advance --process "$pid" --source 원전.json
~~~

원전에는 `source`와 순서대로 배열한 `rows`만 둔다. 행에는 `id, original, address, layer`와 필요할 때만 `parent, offset, anchor`를 둔다. 새 개정 주기에는 `--revision 개정근거.json`에 직전 완료판 객체 `parent`, 구절 대응표 `mapping`, 개정 이유 `reason`을 지정한다. 개정 근거는 주 작업 환경에만 남긴다.

1. 다음 편의 순서와 원전 해시를 확인하고 준비자용 어휘 조사를 실행한다. D1에는 전사 원문만 전달한다.
2. D1의 전편·어휘 점검·유보·원서주 부착점을 확인하고 모델을 등록한다.
3. D2에는 `d2 prepare`의 한문·좌표·소자와 빈 응답란만 전달한다. 별도 문맥과 대화 ID, 입력 해시, 전체 독법을 확인한다. 누락·도구 사용·대화 재사용·실행 기록 불일치가 있으면 고정하지 않는다.
4. `freeze`로 독법을 고정하고 `compare`로 처음 D1을 연결한다. 출력된 작업 번호를 `run`으로 사용한다.

## 3. 대조 기록과 다음 편

`translation/independent/<작업번호>/03`의 대조 자료와 수정용 사본을 쓴다. 고정 폴더 밖에서 D2 원고를 작성하고 최종 문안에 맞춰 대조 양식을 생성한다.

~~~sh
python3 -B "$tool" d2 form --run "$run" --manuscript D2원고.json --out 대조판정.json
~~~

주모델이 구절·주석별 유지와 변경, 어휘·선례·전거, 미결을 검토하고 본문 통독과 주석 포함 재독을 마친 뒤 양식을 채운다. 다음 편의 D0도 고정했다면 아래처럼 연결한다. 마지막 편이거나 다음 편의 전사를 더 확인해야 할 때는 `--next-source`를 생략한다. 다음 편이 개정 주기면 `--next-revision`을 함께 지정한다.

~~~sh
python3 -B "$tool" isolate complete --process "$pid" --manuscript D2원고.json --form 대조판정.json --next-source 다음원전.json
python3 -B "$tool" isolate status --process "$pid"
~~~

D2 등록, 전편 검토, 선례 갱신과 D3 준비 자료를 재검사한 뒤에만 다음 편을 연다. 여기에서 외부 교차감수 요청, 사람의 판정이나 발행은 수행하지 않는다.

## 실패와 재개

- 격리 사전 점검에 실패하면 원문을 보내지 않는다. 환경을 바로잡고 같은 명령으로 재개할 수 있다.
- 이미 검증·저장된 결과는 해시를 확인한 후 재사용한다. 호출을 시작했지만 결과를 확인하지 못한 경우 자동 재요청하지 않는다. 시작 표지와 실패 기록을 보존하고 승인 범위와 실제 제공 여부를 확인한다. 표지를 삭제해 다시 실행하지 않는다.
- D2 등록 뒤 인계가 중단되면 원인을 고치고 `project.py learning retry --help`에 따라 같은 판으로 복구한다. D3 준비 기록을 임의로 복사하지 않는다.
- 비공개 경로에는 `translation/runs`, `translation/independent`, `translation/memory`, `translation/review10`이 포함된다. 승인 회신, 실행별 원문과 응답, 확인 대장 및 임시 작업 파일을 공개 저장소로 전송하지 않는다.

## 검증

~~~sh
(cd translation/tools && python3 -B -m unittest test_isolation test_sequence)
python3 -B translation/tools/check_isolation.py
~~~

첫 명령은 합성 자료로 순서·입력·실패·복구·변조를 시험한다. 둘째 명령은 macOS에서 임시 모의 로그인 파일과 루프백 서버로 실제 CLI 네 번을 실행한다. 두 편의 요청과 대화 분리, 작업실 읽기 차단, 원서주 왕복과 D3 준비까지 확인한다. 모의 서버의 빈 모델 목록 경고만 시험에서 구분한다. 실사용 경로는 실행 오류를 거부한다. 이 시험은 실제 원고 독해나 서비스 계정의 모델 이용 가능성을 확인하지 않는다.
