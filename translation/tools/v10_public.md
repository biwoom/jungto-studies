# 정토십요 v0.10 공개 후보와 검증

D4 인간 정합성 감수와 협의를 마친 판, D5 인간 윤문과 협의를 마치고 R로 확정한 판을 준비한다. 편마다 D4 중간 공개를 생략할 수 있다. 권두 01~05의 종전 D1·D2 열 판은 이미 발행한 시범본으로 보존한다. 시험용 합성 자료는 공개할 수 없다.

## 먼저 모의 자료로 확인하기

Python 3, Node.js, Ajv 8을 사용한다. 작업 디렉터리에서 Ajv를 찾지 못하면 환경변수 `BIWOOM_NODE_ROOT`에 Ajv를 설치한 npm 프로젝트의 루트 경로를 지정한다. 시험에는 빈 임시 디렉터리를 사용한다.

~~~sh
python3 -B translation/tools/test_v10_public.py -v
python3 -B translation/tools/project.py publish10 demo sample-data
python3 -B translation/tools/project.py publish10 verify sample-data --simulation
~~~

[모의 선별표 예시](v10_public_demo.py)의 `sample`이 반환하는 두 번째 객체가 선별표다. 06은 D4만, 07은 R1만, 08은 D4와 R1 및 D4의 표시 정정, 09는 R1과 R2, 10은 C02에서 D4를 먼저 발행한 사례다. 08의 최신연구본은 정정 번호가 더 큰 D4보다 R1이 우선한다.

## 검토용 후보 만들기

다음은 실사용 원고와 실제 발행 책임자의 확인이 있을 때만 사용하는 명령 형식이다. 감수자가 작업한 폴더와 공개 후보를 분리한다. `candidate-data`는 아직 없는 경로여야 한다. `--base`에는 현재 승인된 전체 공개 데이터의 디렉터리를 지정한다. 생략하면 이 설치본의 기존 공개 데이터를 읽는다.

~~~sh
python3 -B translation/tools/project.py publish10 prepare DESK R1 disclosure.json candidate-data
python3 -B translation/tools/project.py publish10 verify candidate-data
~~~

`DESK`에는 검토서부터 기명 협의까지 연결된 작업대를 지정한다. R1 대신 해당 주기의 R 번호 또는 D4를 쓸 수 있다. D5-C와 R의 일치, D3-A부터 각 협의까지의 순서·날짜·인계 해시, 권두 시범본의 원래 해시와 최신연구본을 검증한다. 새 판의 원문·주석·제목에는 해당 고정판을 사용한다. 별도 공개하지 않은 원고는 대조 자료에 넣지 않는다.

선별표에는 다음 항목을 모두 둔다.

| 항목 | 내용 |
|---|---|
| `unit`, `date` | 편 번호 문자열과 발행 예정일 YYYY-MM-DD. 권두 번호 01~05를 신규 작업에 재사용하지 않는다. |
| `metadata` | 공개 가능한 서지·저본·이용 조건·기호. 기존 편의 공통 서지를 재사용할 때는 기존 JSON을 정확히 읽는다. |
| `glossary_id`, `glossary` | G001 형식의 판 번호와 용어 목록 배열. 이전 용어집의 내용이 바뀌면 새 번호를 쓴다. |
| `history` | 공개를 검토한 구절별 요약 배열. 제공할 항목이 없으면 빈 배열을 둔다. |
| `models` | 승인된 역할·모델·버전만 role, model, version에 담은 배열. 별도 공개가 없으면 빈 배열을 둔다. |
| `correction` | 최초 판에는 빈 문자열. 같은 단계의 학술 내용이 동일한 정정판에는 정정 사유. |
| `middle_publication`, `skip_reason` | 해당 주기에 D4를 발행하면 true와 빈 문자열, R만 발행하면 false와 내부 생략 사유. |

감수이력 한 항목에는 고유 id, segment, stage, summary, basis를 적는다. D4·D5의 decision은 내부 결정의 단계·ID·대상·처분과 대조한다. 내부 ID에 소제목용 빗금이 있으면 공개용 영숫자 ID를 public_id로 따로 써서 원래 ID를 대체한다. 판정과 함께 reason을 기록하고 판단보류는 reopen, 제3안 채택은 applied를 추가한다. 이설을 공개할 때는 인간 판정과 이유, 관련 역주·교감주 ID인 note, 이설인 alternative, 전거인 reference를 함께 싣는다. 자유 문안의 실제 출전과 개인정보는 사람이 따로 점검한다.

부분수용을 공개할 때만 수용(`accepted`)·기각(`excluded`)·미결(`unresolved`) 범위를 모두 적는다. 미결이 없으면 ‘없음’이라고 쓴다. 세 문구는 해당 인간 판정과 각각 일치해야 한다. 공개를 승인받지 못한 범위가 있으면 그 판정의 공개를 보류한다. 도구가 비공개 판정에서 빠진 문구를 가져와 채우지 않는다.

판별 명세의 마감일(`closed`)은 고정판에서 가져온다. D4는 D4-C 완료일과 같고, R은 D5-C 완료일과 같거나 그 뒤인 실제 R 마감일이다. 발행일(`date`)은 선별표에서 지정한다. 표시 정정 시에도 원래 마감일을 유지한다.

## 발행 확인서

`receipt` 명령은 두 프로젝트에서 새 규격의 수신 검증과 정식 채택이 끝나고 별도 발행 승인이 있어야 성공한다. 승인한 목록과 파일별 해시, 기준판·판독기·권리 검토를 대조하고 원고에서 후보를 재구축해 해시를 비교한다. 발행 확인서의 이름은 지정한 release 값에 .json을 붙인다. 승인 회신 파일은 외부에 공개하지 않는다.

~~~sh
python3 -B translation/tools/project.py publish10 receipt DESK R1 disclosure.json candidate-data approval.json releases/RELEASE_ID.json
~~~

내부 승인표에는 새 release ID, responsible, approved_on, catalog_sha256, base_catalog_sha256, reader_sha256, terms를 둔다. rights에는 실제로 권리가 확인된 파일별 공개 상대 경로와 SHA-256을 기록한다. 검토 범위는 목록 자체와 목록에 든 모든 파일, 1.5 공개 JSON 스키마다. approved, reader_checked, privacy_checked, disclosure_checked, baseline_checked는 발행·리더기·개인정보·선별 내용·기준판을 각각 확인한 결과다.

승인표의 `approved_on`에는 묶음 전체의 실제 공개 승인일을 YYYY-MM-DD로 적는다. 1.5.0 확인서는 이 날짜와 묶음 발행일 `date`를 구분해 공개한다. 포함된 모든 0.10 판의 마감일 ≤ 공개 승인일 ≤ 묶음 발행일을 확인한다. 예를 들어 모의 07편의 D5-C 완료일은 1월 1일, R 마감일은 1월 2일, 발행일은 1월 4일이다. 이 경우 1월 2~4일 사이의 승인일만 날짜 검사를 통과한다.

이 명령들은 Git 전송이나 사이트 배포를 수행하지 않는다. 실제 발행에는 공개 확인서와 대조한 자료·고정 커밋을 사용한다. 검토 중인 원고, 승인표, 서명, 비용 자료, 요청과 응답 원본은 전달하지 않는다.
