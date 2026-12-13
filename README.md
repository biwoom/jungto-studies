# 비움 『정토십요』 학술역경 연구자료

민국기 『원본정토십요』 합본 제1책 3–14면을 옮긴 권두 네 서문과 총목이다. 원문·역문·주석을 구절 ID로 연결했다.

**기본판 D2는 동일 계열 AI 학술감수본이다.** D1은 원문에 충실하게 옮긴 AI 초역이다. 두 판 모두 전문가 전편 감수 전의 연구자료다. 인용할 때에는 저본과 판을 확인하고 [편별 미결 사항](docs/sources.md)을 함께 살펴보기 바란다.

|편|저본 면|한문|AI 초역|AI 학술감수|
|---|---|---|---|---|
|01 인광 발간서|3–4|[전사](data/FRONT/01/source/B-001/p001/segments.jsonl)|[D1](data/FRONT/01/cycles/C01/D1/p001/translation.jsonl)|[D2](data/FRONT/01/cycles/C01/D2/p001/translation.jsonl)|
|02 성시 중각서|5–11|[전사](data/FRONT/02/source/B-001/p001/segments.jsonl)|[D1](data/FRONT/02/cycles/C01/D1/p001/translation.jsonl)|[D2](data/FRONT/02/cycles/C01/D2/p001/translation.jsonl)|
|03 고곤의 항주 중각서|11–12|[전사](data/FRONT/03/source/B-001/p001/segments.jsonl)|[D1](data/FRONT/03/cycles/C01/D1/p001/translation.jsonl)|[D2](data/FRONT/03/cycles/C01/D2/p001/translation.jsonl)|
|04 관여의 양주 중각서|12–13|[전사](data/FRONT/04/source/B-001/p001/segments.jsonl)|[D1](data/FRONT/04/cycles/C01/D1/p001/translation.jsonl)|[D2](data/FRONT/04/cycles/C01/D2/p001/translation.jsonl)|
|05 총목|14|[전사](data/FRONT/05/source/B-001/p001/segments.jsonl)|[D1](data/FRONT/05/cycles/C01/D1/p001/translation.jsonl)|[D2](data/FRONT/05/cycles/C01/D2/p001/translation.jsonl)|

[전체 목록](data/catalog.json) · [용어 용례](data/glossary/G001/glossary.json) · [발행 확인서](releases/FRONT-C01-p001.json) · [자료 구조와 인용법](docs/guide.md) · [이용 조건](RIGHTS.md) · [발행 이력](CHANGELOG.md)

저장소를 내려받은 뒤 루트에서 Python 3으로 실행하면 인광의 偏界 대목을 두 판으로 읽을 수 있다.

~~~sh
python3 -IB tools/reader.py data 01 --id FRONT-01-010 --compare C01/D1/p001
~~~

기존 [v0.4 기획안](docs/학술역경_기획안_v0.4.md), 루트의 glossary와 translation은 초기 연구 표본이다. 이번 발행 자료는 data에서 읽는다.
