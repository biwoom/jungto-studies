# 『정토십요』 공개판과 약어표 이용 안내

2026년 12월 15일 · [기획안 v0.10](학술역경_기획안_v0.10.md) · [운영 규칙](번역_운영규칙_v0.10.md) · [버전 관리](역경시스템_버전관리_v0.10.md) · [검증 정보](versions.json)

## 지금 읽을 수 있는 권두

**권두 5편의 D1·D2 열 판은 시범본으로 예외 공개한다. 두 단계 모두 인간 전편 감수 전이다.** 2026년 12월 13일 공개한 네 서문과 총목에는 당시 규칙을 적용한다. D1은 AI 초역이고 D2는 동일 계열 AI 재검토본이다. 당시 D2의 선독 환경은 확인되지 않았다. 일반 주소에서는 현재 D2가 열리며 D1과 같은 구절을 대조할 수 있다. 새 절차의 인간 감수 완료를 뜻하지 않는다.

[최초 발행 확인서](https://github.com/biwoom/jungto-studies/blob/680f3a8f2e37daefb58dfdf65ae6c953fdb4a197/releases/FRONT-C01-p001.json) · [권두 자료 읽기와 인용](https://github.com/biwoom/jungto-studies/blob/main/docs/guide-v0.10.md) · [저본과 대조 범위](https://github.com/biwoom/jungto-studies/blob/main/docs/sources.md) · [D1·D2 전편 검토 도구와 결과](https://github.com/biwoom/jungto-studies/blob/main/docs/edition-review.md)

## 원 발행 파일과 공통 파일

2026년 12월 17일 안내 갱신 · [비움 문헌정보](https://biwoom.github.io/text/library/f921223a9d8139/) · [역경안내](https://biwoom.github.io/translation/)

[권두 공통 목록](../standard/jungto-front/catalog.json)의 `unit`과 `key`로 판을 찾는다. 판 명세 `manifest.json`의 `source_sha256`은 1.0.0 원 발행판 명세와 대조한다. `files`는 공통 역문과 주석 `edition.json`, 모델 근거 `checks.json`의 길이와 지문을 확인할 때 쓴다. 공개 뒤 확인한 모델 정보와 당시 원 발행 파일을 구분한다.

[첫 확인서](../releases/FRONT-C01-p001.json)에 기록된 루트 안내와 초기 인용 안내의 단계명은 발행 당시의 표현이다. 1.5.0은 후속판 호환 시험 규격이다. 새로 등록하는 문헌의 `biwoom.publication` 4.0.0 자료는 승인 후 `publication/catalog.json`에서 찾는다. 권두 10판을 새 규격이나 현재 감수 단계로 환산하지 않는다.

## 새 편과 새 주기의 감수·발행

| 단계 | 검토하는 내용 | 일반 열람용 번역판 |
|---|---|---|
| D0 | 영인·전사·표제·소자·원문 위치를 확인한다. | 원문 대조에 사용 |
| D1·D2 | AI 초역 뒤 같은 계열 AI가 한문부터 독립적으로 읽고 초역·전거와 대조한다. | 신규 열람판 없음 |
| D3 | 다른 계열 AI가 원문과 D2를 독립 대조하고 추가 전거와 주모델의 반론을 검토한다. | 신규 열람판 없음 |
| D4 | 인간이 정합성을 전편 감수하고 주모델과 재검증·협의를 거쳐 인간이 결정한다. | 필요하면 D4-C까지 마친 판을 한국어 윤문 전으로 표시해 별도 승인 후 공개 |
| D5 | 인간이 일상 한국어로 전편을 다듬고 주모델이 의미를 재검증한다. 협의 후 인간이 확정한다. | 신규 열람판 없음 |
| R | 두 차례 감수·협의·미결과 D5-C의 내용 일치를 확인한다. | 별도 승인한 첫 완료본 R1, 다음 개정 완료본 R2 등 |

**한 주기의 일반 열람용 번역판은 최대 두 단계다.** D4 공개를 생략하면 R만 발행한다. D4만 발행했을 때는 D4가 최신연구본이다. 해당 주기의 R을 발행하면 R이 열리고 이전 판의 주소는 유지된다. 다음 주기에 중간 공개가 없으면 이전 R을 계속 연다. 내부 마감과 공개일은 별도다.

공개할 수 있는 판정 이유와 이설은 해당 구절에서 찾아볼 수 있다. 인간의 채택 여부와 이설 병기를 구분한다. 연구에 사용할 때에는 구절 ID 및 `C01/D2/p001`과 같은 판 키와 발행일을 함께 인용한다. 이전의 README와 발행 자료는 당시 문구로 보존한다.

[시범본의 감수이력과 구절별 검토 안내](https://github.com/biwoom/jungto-studies/blob/main/docs/front-review-guide.md)에서 빈 이력 파일, 실제 변경 내역, 다음 감수에서 확인할 사항을 구분한다.

## 약어의 뜻을 찾는 법

[권두 약어표 제3판](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/FRONT-C01-p001.md)은 7분류 35항목에 한국어 명칭과 풀이, 실제 용례, 출처와 적용 편을 담았다. 예를 들어 판본 기호 **C**와 역경 주기 **C01**의 쓰임을 구별한다. 약어표에 D3·D4·D5·R 설명이 있어도 실제 발행 여부는 [발행 확인서](https://github.com/biwoom/jungto-studies/blob/680f3a8f2e37daefb58dfdf65ae6c953fdb4a197/releases/FRONT-C01-p001.json)와 편별 목록에서 확인한다.

## 판마다 달라지는 소제목

한국어 편집 소제목은 원전의 표제와 구별한다. D4와 D5에서 편집자가 소제목을 다듬거나 문단 앞에 추가하면 그 번역판의 목차도 함께 바뀐다. 이전 판의 제목과 원문 구절 ID는 그대로 유지한다.

[소제목 연동 규격 1.1.0 시안과 판독 예제](https://github.com/biwoom/jungto-studies/blob/main/schema/v1.1/README.md)를 공개했다. 현재 발행된 권두 다섯 편은 계속 1.0.0 규격을 사용한다.

## 리더기 연동 기준

1. 발행 확인서와 대조한 일반 열람용 공개판만 대상으로 주기, 해당 규칙의 단계, 같은 단계의 공개 번호 순으로 편별 최신연구본을 정한다. 새 규격에서는 같은 주기의 D4보다 R을 우선한다. 단계 완료일이나 연구자료로 새 번역판을 만들지 않는다.
2. [약어 JSON](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/FRONT-C01-p001.json)과 [스키마](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/schema.v1.json)는 번역판과 별도로 커밋과 SHA-256을 고정한다. `target`이 가리키는 번역판과 실제 등록한 번역판이 일치해야 한다. [제작·검증 규칙과 편별 추출 예제](https://github.com/biwoom/jungto-studies/blob/030f2c369a867a7920cc496aca3799494b821c61/abbreviations/README.md)는 최초 약어표 제작 당시의 예시다. 신규 편은 [현행 약어 제작 규칙](https://github.com/biwoom/jungto-studies/blob/main/abbreviations/README.md)을 따른다.
3. 약어 JSON의 `groups[].entries[]`에서 `units`에 현재 편 번호가 있는 항목을 직접 읽는다. `metadata.json`의 `sigla`와 판본 기호를 대조하고 중복을 제거한다. 단계 도움말은 D0과 해당 편의 공개 단계만 표시한다. R1·R2는 풀이를 찾을 때만 R로 묶는다.
4. 새 번역판에는 발행 ID에 맞춘 새 약어표를 연결한다. 약어 설명만 정정하면 약어표 개정 번호와 고정 정보만 갱신한다. 최신연구본은 바뀌지 않는다. 등록된 표가 검증에 실패하면 새 배포를 멈추고 기존 정상본을 보존한다.
