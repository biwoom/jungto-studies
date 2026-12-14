# 『정토십요』 공개판과 약어표 이용 안내

2026년 12월 15일 · [학술역경 기획안 v0.6.2](https://github.com/biwoom/jungto-studies/blob/main/docs/학술역경_기획안_v0.6.2.md) · [권두 자료 읽기와 인용](https://github.com/biwoom/jungto-studies/blob/680f3a8f2e37daefb58dfdf65ae6c953fdb4a197/docs/guide.md) · [저본과 대조 범위](https://github.com/biwoom/jungto-studies/blob/680f3a8f2e37daefb58dfdf65ae6c953fdb4a197/docs/sources.md)

[운영 규칙의 버전 관리](역경시스템_버전관리_v0.6.2.md) · [v0.5 최종본](https://github.com/biwoom/jungto-studies/blob/8a8f6c471fa19ac7919834c655306d819a2f0559/docs/학술역경_기획안_v0.5.md) · [판별 규칙 호환 시안 1.2](https://github.com/biwoom/jungto-studies/blob/main/schema/v1.2/README.md)

**2026년 12월 15일**　[직전 기획안 v0.6.1](https://github.com/biwoom/jungto-studies/blob/e3e7e4520df3b75d4e7001e35463fcfbe951c2eb/docs/학술역경_기획안_v0.6.1.md)의 단계명과 담당자 표기를 정정했다. 새 문안은 v0.6.2, 운영 규칙은 0.6이다. 첫 발행의 README와 이용 안내, 판별 명세는 발행 당시의 표기를 보존한다.

| 단계 | 작업 주체 | 확인하는 범위 |
|---|---|---|
| D3 인간 1차 전편 감수 | 인간 감수자 | 한 편 전체의 원문·역문·주석을 직접 대조하고 수정 근거와 미결 사항을 기록한다. |
| D4 AI 협업감수 | AI와 인간 감수자 | 타 계열 AI의 검토 후 인간 감수자가 주모델과 협의하여 제안별로 결정한다. |
| D5 인간 2차 전편 감수 | 인간 감수자 | 협의 결과를 반영한 원고를 변경하지 않은 대목까지 다시 대조한다. |

D1의 초역과 D2의 학술감수는 AI가 수행한다. 인간 감수자의 첫 전편 감수는 D3에서 이루어진다. 한 사람이 두 차례 감수할 수 있다. 부분 검토나 분야별 자문은 실제 확인한 범위를 따로 밝힌다.

**2026년 12월 14일**　기획안과 운영 규칙을 v0.6으로 개정했다. 권두 C01 D1·D2의 `rule`은 0.5를 유지한다. 새 규칙은 이후 마감하는 판부터 적용한다. 현재 발행판은 그대로다. 기획안 §2.3에서 권두 열 판의 모델명과 연구책임자 확인 경위를 볼 수 있다.

[번역 파이프라인 운영 규칙 v0.6 문안 정정판](번역_운영규칙_v0.6.2.md) · [판별 검증 정보](versions.json) · [공개 자료 검사 도구](https://github.com/biwoom/jungto-studies/blob/main/tools/check_versions.py)

GitHub에서 받은 저장소 루트에서 `python3 -B tools/check_versions.py`로 기획안·운영 규칙·스키마와 권두 최초 발행 10판의 해시를 확인할 수 있다. 적용 시점과 원자료를 추적하는 검사다. 전편 감수와 번역의 적합성은 이 명령으로 판정하지 않는다.

## 어느 판이 처음 열리는가

**각 편의 최신 공개판**이 기본이다. 현재 [권두 네 서문과 총목](https://github.com/biwoom/jungto-studies/blob/680f3a8f2e37daefb58dfdf65ae6c953fdb4a197/data/catalog.json)은 모두 D2로 열린다. D2는 동일 계열 AI 학술감수본이다. D1 AI 초역과 대조할 수 있으며 두 판 모두 인간 전편 감수 전의 자료다.

| 공개 상황 | 일반 주소에서 열리는 판 |
|---|---|
| D1·D2 공동 공개 | D2 |
| 성시 중각서의 D3만 공개한 경우 | 성시 중각서는 D3, 다른 네 편은 D2 |
| 그 편의 D4·D5·R1 순차 공개 | 공개할 때마다 D4 → D5 → R1 |
| 다음 주기의 D1·D2 공동 공개 | 새 주기의 D2. 그전까지는 R1 |

후속 단계는 적용 예시다. 감수자가 저장하거나 마감한 원고는 독자의 기본판을 바꾸지 않는다. 연구에서 동일한 문구를 다시 확인하려면 문헌·구절 ID와 함께 `C01/D2/p001`처럼 주기·단계·공개 번호를 갖춘 판 키와 발행 커밋을 인용한다. 고정 주소는 지정한 판을 열고 연도별 특별 발행본은 그때의 구성과 약어를 보존한다.

## 약어의 뜻을 찾는 법

[권두 약어표 제3판](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/FRONT-C01-p001.md)은 7분류 35항목에 한국어 명칭과 풀이, 실제 용례, 출처와 적용 편을 담았다. 예를 들어 판본 기호 **C**와 역경 주기 **C01**의 쓰임을 구별한다. 약어표에 D3·D4·D5·R 설명이 있어도 실제 발행 여부는 [발행 확인서](https://github.com/biwoom/jungto-studies/blob/680f3a8f2e37daefb58dfdf65ae6c953fdb4a197/releases/FRONT-C01-p001.json)와 편별 목록에서 확인한다.

## 판마다 달라지는 소제목

한국어 편집 소제목은 원전의 표제와 구별한다. D3와 D5에서 편집자가 소제목을 다듬거나 문단 앞에 추가하면 그 번역판의 목차도 함께 바뀐다. 이전 판의 제목과 원문 구절 ID는 그대로 유지한다.

[소제목 연동 규격 1.1.0 시안과 판독 예제](https://github.com/biwoom/jungto-studies/blob/main/schema/v1.1/README.md)를 공개했다. 현재 발행된 권두 다섯 편은 계속 1.0.0 규격을 사용한다.

## 리더기 연동 기준

1. 발행 확인서와 대조한 `catalog.units[편].versions`에서 주기 번호, 단계(D1 < D2 < D3 < D4 < D5 < R), 같은 단계의 공개 번호 순으로 가장 높은 판을 구한다. 번호는 정수로 비교한다. 예를 들어 D3/p001은 D2/p002보다 우선한다. 목록의 `default`와 확인서의 공통 또는 편별 기본판이 계산 결과와 다르면 새 배포를 중단한다.
2. [약어 JSON](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/FRONT-C01-p001.json)과 [스키마](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/schema.v1.json)는 번역판과 별도로 커밋과 SHA-256을 고정한다. `target`이 가리키는 번역판과 실제 등록한 번역판이 일치해야 한다. [제작·검증 규칙과 편별 추출 예제](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/README.md)를 따른다.
3. 약어 JSON의 `groups[].entries[]`에서 `units`에 현재 편 번호가 있는 항목을 직접 읽는다. `metadata.json`의 `sigla`와 판본 기호를 대조하고 중복을 제거한다. 단계 도움말은 D0과 해당 편의 공개 단계만 표시한다. R1·R2는 풀이를 찾을 때만 R로 묶는다.
4. 새 번역판에는 발행 ID에 맞춘 새 약어표를 연결한다. 약어 설명만 정정하면 약어표 개정 번호와 고정 정보만 갱신한다. 기본판은 바뀌지 않는다. 등록된 표가 검증에 실패하면 새 배포를 멈추고 기존 정상본을 보존한다.
