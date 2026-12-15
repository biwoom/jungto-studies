# 『정토십요』 v0.10 감수와 발행 검증 도구

[운영 규칙](../../docs/번역_운영규칙_v0.10.md) · [D1·D2 독립 실행](isolation.md) · [감수 명령](감수도구.md) · [공개 자료 준비](v10_public.md) · [수신 규격](../../schema/v1.5/README.md)

이 공개 배포본은 실제 감수·발행 절차의 코드와 별도로 만든 시험 자료를 포함한다. 비공개 모델 대장, 승인 회신·서명, 편집 중인 원고와 사전 원본은 포함하지 않는다. 기존 권두 5편의 D1·D2는 **시범본으로 예외 공개**한 실제 연구자료다. 시험용 가상 사례는 공개판 목록에서 제외한다.

## 검증해 보기

저장소 루트에서 Python 3.11 이상과 Node.js 22, Ajv 8을 사용한다. 이미 Ajv가 설치된 디렉터리는 환경 변수 `BIWOOM_NODE_ROOT`로 지정할 수 있다. 아래 시험에는 외부 AI나 별도 사용료가 필요하지 않다.

~~~sh
python3 -IB tools/check_versions.py
python3 -B translation/tools/project.py versions
npm install --no-save --package-lock=false ajv@8.20.0
python3 -B translation/tools/project.py verify10
~~~

`verify10`은 실제 권두의 불변 파일과 시범본 표시를 확인한 뒤, 임시 폴더에서 승인 분리와 재시도·재심·이설·기명 확인, 허용된 공개 경로와 잘못된 인계를 시험한다. 실제 외부 요청이나 발행은 하지 않는다. `verify10 --full`은 내부 작업실의 원전과 과거 검토 사본까지 필요한 회귀시험이다.

`review10`은 D2 등록 뒤 고정된 입력과 실제 승인·응답을 처리한다. `publish10`은 공개 선별표와 인계 증빙을 대조한다. 독립독해를 포함한 실제 원고 작업에는 해당 편의 전사판, 사전 근거와 승인 대장이 별도로 필요하다. 공개 저장소에 작업자의 사적 기록을 저장하지 않는다. 이 파일은 공개 배포 표지로 사용한다.

## 내부 작업실의 감수 원고

`project.py model list` 등 기존 모델 조회 명령은 비공개 모델 대장이 있어야 실행된다. 새 작업은 [프로세스 확인과 단계별 입력](감수도구.md)에 따라 `task request`·`task confirm`으로 시작한다. 대조할 [권두 시범본의 이력과 검토 메모](../../docs/front-review-guide.md)는 공개 자료다.

D3 토론을 마치면 내부 작업실에서 다음 순서로 작업한다. `desk`에는 해당 편과 주기의 작업대 경로를 지정한다.

~~~sh
python3 -B translation/tools/project.py review10 status "$desk"
python3 -B translation/tools/project.py review10 open "$desk"
# 옵시디언에서 00-감수안내.md를 읽고 원고.md를 편집해 저장한다.
python3 -B translation/tools/project.py review10 preview "$desk"
~~~

D5에서는 D4-C 한국어 통독본부터 읽는다. 미리보기는 저장본마다 목차와 읽기본·대역본·각주모음·변경표를 따로 만든다. B 재검증을 기록한 다음 다시 열면 협의 자료가 생성된다. 기명 확인과 최종 결정은 감수자가 직접 한다.
