# 비움 『정토십요』 학술역경 연구자료

민국기 『원본정토십요』 합본 제1책 3–14면을 옮긴 권두 네 서문과 총목이다. 원문·역문·주석을 구절 ID로 연결했다.

**현재 권두 다섯 편의 최신연구본은 D2 동일 계열 AI 재검토본입니다.** D1은 AI 초역입니다. 두 판 모두 인간 전편 감수 전이며, 당시 D2가 초역을 가리고 원문부터 읽었는지는 확인되지 않았습니다. 인용할 때는 [미결 사항](https://github.com/biwoom/jungto-studies/blob/main/docs/sources.md)과 주기·판 번호를 확인해 주세요.

D1부터 R까지 모두 연구본입니다. 신규 편과 새 주기는 D3 인간 1차 전편 감수를 마치고 세 판을 함께 승인한 뒤 D1·D2·D3를 동시에 공개합니다. 2026년 12월 13일 기공개한 권두 C01 열 판은 보존합니다.

[권두 5편의 전편 검토 결과와 검사 도구](https://github.com/biwoom/jungto-studies/blob/main/docs/edition-review.md)를 공개했습니다. 이번에 검토한 개정 D2는 인간 감수 전의 내부 연구본입니다. 아래 링크는 인용할 수 있도록 보존한 첫 발행 자료입니다.

[연구본과 최신연구본](https://github.com/biwoom/jungto-studies/blob/main/docs/README.md) · [학술역경 기획안 v0.9](https://github.com/biwoom/jungto-studies/blob/main/docs/학술역경_기획안_v0.9.md) · [운영 규칙](https://github.com/biwoom/jungto-studies/blob/main/docs/번역_운영규칙_v0.9.md) · [판독 시안 1.4](https://github.com/biwoom/jungto-studies/blob/main/schema/v1.4/README.md)

|편|저본 면|한문|AI 초역|동일 계열 AI 재검토본|
|---|---|---|---|---|
|01 인광 발간서|3–4|[전사](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/01/source/B-001/p001/segments.jsonl)|[D1](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/01/cycles/C01/D1/p001/translation.jsonl)|[D2](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/01/cycles/C01/D2/p001/translation.jsonl)|
|02 성시 중각서|5–11|[전사](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/02/source/B-001/p001/segments.jsonl)|[D1](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/02/cycles/C01/D1/p001/translation.jsonl)|[D2](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/02/cycles/C01/D2/p001/translation.jsonl)|
|03 고곤의 항주 중각서|11–12|[전사](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/03/source/B-001/p001/segments.jsonl)|[D1](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/03/cycles/C01/D1/p001/translation.jsonl)|[D2](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/03/cycles/C01/D2/p001/translation.jsonl)|
|04 관여의 양주 중각서|12–13|[전사](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/04/source/B-001/p001/segments.jsonl)|[D1](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/04/cycles/C01/D1/p001/translation.jsonl)|[D2](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/04/cycles/C01/D2/p001/translation.jsonl)|
|05 총목|14|[전사](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/05/source/B-001/p001/segments.jsonl)|[D1](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/05/cycles/C01/D1/p001/translation.jsonl)|[D2](https://github.com/biwoom/jungto-studies/blob/main/data/FRONT/05/cycles/C01/D2/p001/translation.jsonl)|

[전체 목록](https://github.com/biwoom/jungto-studies/blob/main/data/catalog.json) · [용어 용례](https://github.com/biwoom/jungto-studies/blob/main/data/glossary/G001/glossary.json) · [발행 확인서](https://github.com/biwoom/jungto-studies/blob/main/releases/FRONT-C01-p001.json) · [자료 구조와 인용법](https://github.com/biwoom/jungto-studies/blob/main/docs/guide-v0.9.md) · [이용 조건](https://github.com/biwoom/jungto-studies/blob/main/RIGHTS.md) · [발행 이력](https://github.com/biwoom/jungto-studies/blob/main/docs/versions.json)

저장소를 내려받은 뒤 루트에서 Python 3으로 실행하면 인광의 偏界 대목을 두 판으로 읽을 수 있다.

~~~sh
python3 -IB tools/reader.py data 01 --id FRONT-01-010 --compare C01/D1/p001
~~~

기존 [v0.4 기획안](https://github.com/biwoom/jungto-studies/blob/main/docs/학술역경_기획안_v0.4.md), 루트의 glossary와 translation은 초기 연구 표본이다. 이번 발행 자료는 data에서 읽는다.
