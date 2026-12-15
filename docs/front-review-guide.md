# 권두 시범본의 감수이력과 구절별 검토 메모

2026년 12월 15일 · [공개 목록](../data/catalog.json) · [판본과 인용](guide-v0.10.md) · [현행 역경 단계](https://biwoom.github.io/translation/#stage-guide)

**권두 5편의 D1·D2 열 판은 시범본 · 예외 공개 · 인간 전편 감수 전이다.** 2026년 12월 13일의 [발행 확인서](../releases/FRONT-C01-p001.json), 당시 규칙 0.5에 따른 명칭, 원문과 역문, 인용 주소를 보존한다. 이 안내는 최초 발행분 C01 p001을 읽는 데 필요한 설명이다.

## 감수이력에서 확인할 수 있는 것

- D1은 AI 초역이다. D2의 발행 명세에는 ‘동일 계열 AI 학술감수본’이라고 적혀 있다. 현재 화면의 ‘동일 계열 AI 재검토본’과 같은 판이다. 최초판의 모델명은 [발행 후 확인 기록](학술역경_기획안_v0.6.md#model-history)을 따른다.
- 각 판의 `checks.json`은 파일 구조와 구절·각주 연결을 검사한 기록이다. 역문의 정확도를 평가한 점수나 사람의 서명을 담지 않는다. `runs.jsonl`, `reviews.jsonl`, `decisions.jsonl`은 열 판 모두 비어 있다. 이 파일만으로 당시의 실행·토론·판정 내용을 복원할 수 없다.
- D1에는 선행판이 없어 변경표가 비어 있다. D2의 `changes.jsonl`은 전사 203구절에 대응한다. 공개 D1과 D2 사이에 문구가 달라진 곳은 189구절, 같은 곳은 14구절이다. [전편 검토서](edition-review.md)의 61건은 공개 D2와 그 뒤 내부에서 다시 검토한 D2를 비교한 수치다. 두 집계에는 문체 수정도 포함된다.
- 발행 당시에는 인간 감수를 D3에서 시작했다. **현행 v0.10**에서는 D3에서 다른 계열 AI가 교차감수하고 주모델과 쟁점을 토론한다. 인간 감수자는 D4에서 원문과의 정합성을, D5에서 일상 한국어 표현을 중심으로 각각 전편을 읽는다. 단계마다 주모델의 재검증과 협의를 거쳐 사람이 결정한다. 검증을 거친 이설은 근거와 함께 각주에 연결한다.
- 이 열 판에 이후 단계의 실적을 소급해 붙이지 않는다. 신규 편과 새 주기는 공개 승인을 받은 D4와 R 또는 R만 일반 열람용으로 발행한다. 신규 규격의 선별 감수이력은 `checks.history`에 담는다. [운영 규칙](번역_운영규칙_v0.10.md)과 [수신 규격](../schema/v1.5/README.md)을 참조한다.

## 13개 구절의 대조 결과

구절을 누르면 D2의 해당 대목이 열린다. 아래에는 개선된 표현과 변경표 보충 설명, 판독을 더 살필 곳이 함께 있다. 수정 후보는 다음 인간 감수의 검토 자료이며 최초 발행 역문과 구별한다.

| 구절 | 읽을 때 살필 점 |
| --- | --- |
| [FRONT-01-004](https://biwoom.github.io/text/read/93dc581ee7f757/editions/C01/D2/p001/#FRONT-01-004) | **표현 개선**　證悟를 옮긴 D1의 ‘증오한 이는’이 미워한다는 뜻으로도 읽혔다. D2의 ‘이미 깨달은 이는’에서 중의성이 풀린다. |
| [FRONT-01-010](https://biwoom.github.io/text/read/93dc581ee7f757/editions/C01/D2/p001/#FRONT-01-010) | **판독 유보**　저본의 偏界와 이본의 徧界를 구분한다. 잠정 독법을 유지하며 [판독 근거](sources.md)를 원서와 다시 대조한다. |
| [FRONT-02-024](https://biwoom.github.io/text/read/d1797f100a278f/editions/C01/D2/p001/#FRONT-02-024) | **역주 검토**　皓齒를 ‘젊은이’로 풀어 읽은 문맥과 용례를 확인해 독자가 따라갈 수 있도록 주석을 검토한다. |
| [FRONT-02-025](https://biwoom.github.io/text/read/d1797f100a278f/editions/C01/D2/p001/#FRONT-02-025) | **구문 확인**　변경표는 七日과 十念을 나란히 제시한다고 설명한다. 한국어에서 두 조건을 함께 충족해야 한다는 뜻으로만 읽히는지 원문 문맥과 대조한다. |
| [FRONT-02-041](https://biwoom.github.io/text/read/d1797f100a278f/editions/C01/D2/p001/#FRONT-02-041) | **판독 유보**　마지막 비유 苦舌之鳺를 ‘혀끝에서 알아듣기 힘든 새소리’로 이해한 대목은 잠정 해석이다. 이문과 비유의 근거를 함께 살핀다. |
| [FRONT-02-047](https://biwoom.github.io/text/read/d1797f100a278f/editions/C01/D2/p001/#FRONT-02-047) | **서명 확인**　『이문』이 [총목의 〈왕생정토결의행원이문〉](https://biwoom.github.io/text/read/fbd4201efbfab5/editions/C01/D2/p001/#FRONT-05-009)을 가리키는지 확인한 뒤 두 대목을 연결한다. |
| [FRONT-03-014](https://biwoom.github.io/text/read/bc0f6e79a5830d/editions/C01/D2/p001/#FRONT-03-014) | **표현 검토**　猶可奔逃에서 다쳤어도 달아날 수 있었다는 뜻과 ‘가까스로’가 더하는 절박함을 나누어 검토한다. |
| [FRONT-03-015](https://biwoom.github.io/text/read/bc0f6e79a5830d/editions/C01/D2/p001/#FRONT-03-015) | **시점 확인**　於夏月間은 D1에서 ‘여름에’, D2에서 ‘여름 어느 날’이다. 변경표에는 하루로 좁힌 근거가 없다. 추가 근거가 없으면 ‘여름에’로 옮기는 안을 검토한다. |
| [FRONT-03-016](https://biwoom.github.io/text/read/bc0f6e79a5830d/editions/C01/D2/p001/#FRONT-03-016) | **이설 대조**　十念記數의 풀이에는 이미 다른 독법이 제시돼 있다. 본문의 수를 세는 방식과 이설의 근거를 함께 읽는다. |
| [FRONT-04-001](https://biwoom.github.io/text/read/dbba7f7b3c3176/editions/C01/D2/p001/#FRONT-04-001) | **변경 이유 보충**　양주 표제는 D1·D2에서 같고 ‘다시 새기는 서문’으로 끝난다. [항주 표제](https://biwoom.github.io/text/read/bc0f6e79a5830d/editions/C01/D2/p001/#FRONT-03-001)는 ‘다시 새기며’로 끝난다. 형식을 맞추었다는 당시 설명은 종결형까지 통일했다는 뜻으로 읽지 않도록 유의한다. |
| [FRONT-04-008](https://biwoom.github.io/text/read/dbba7f7b3c3176/editions/C01/D2/p001/#FRONT-04-008) | **해석 확인**　位位第一를 저마다 자신의 수행법을 으뜸으로 꼽았다는 뜻으로 옮겼다. ‘자신의 수행법’으로 풀어 읽은 근거를 확인하고 설명을 역주에 둘지 검토한다. |
| [FRONT-05-026](https://biwoom.github.io/text/read/fbd4201efbfab5/editions/C01/D2/p001/#FRONT-05-026) | **인명 확인**　曹魯川은 D1 ‘조노천’, D2 ‘조로천’으로 독음이 다르다. 인명 전거를 확인하고 한자 병기를 검토한다. |
| [FRONT-05-045](https://biwoom.github.io/text/read/fbd4201efbfab5/editions/C01/D2/p001/#FRONT-05-045) | **자형 확인**　소자 并功德人名의 첫 글자를 원서에서 다시 확인한다. 시집 〈권수정토시〉의 제목과 공덕을 지은 이들의 명단을 구분해 읽는다. |

저장소 루트에서 아래 명령을 실행하면 두 역문과 각주, 발행 당시 변경 이유를 함께 읽을 수 있다.

~~~sh
python3 -IB tools/read-pilot.py data 03 --id FRONT-03-015
~~~
