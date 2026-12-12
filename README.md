# 비움 『정토십요』 학술역경 연구

민국기 『원본정토십요』 5책 합본을 중심으로 한문 원전에서 한국어로 옮기며, 판본별 출처·번역의 근거·감수 범위를 기록하는 연구 프로젝트다. 현재 인광의 〈정토십요원문발간서〉가 전문가 1차감수 대기 단계에 있다.

[학술역경·연구자료 공개 기획안 v0.4](docs/학술역경_기획안_v0.4.md)

## 공개한 자료

- [용어 용례 11건](glossary/terms.json)과 [읽기용 용어집](glossary/용어집.md). 구절 ID와 해시는 내부 기준판의 특정 번역에 연결된다.
- [인광 서문의 용어주 초안](translation/annotations/FRONT/01/각주모음.md)과 [각주 데이터](translation/annotations/FRONT/01/notes.jsonl). 연구용 AI 초안이며 전문가 검토 대기 상태다.
- [출현어 분석 예시](translation/analysis/FRONT/01/README.md)와 [4개 출현 데이터](translation/analysis/FRONT/01/tokens.jsonl).
- [평가 전 기준선](translation/quality/FRONT/01/품질보고서.md). 공개 데이터와 Python 표준 라이브러리만으로 다시 집계할 수 있다.

~~~sh
python3 translation/quality/report.py translation/quality/FRONT/01/evaluation.json
~~~

번역은 D0 원자료, D1 AI 초역, D2 동일 계열 AI 학술감수, D3 전문가 1차감수, D4 타 계열 모델 검토 및 인간·주모델 협의, D5 전문가 2차감수를 거쳐 ‘R 역경완료-1차본’으로 고정한다. 실제 전문가 감수는 아직 진행 전이다. 자체 제작 연구자료의 초기 공개이며 원천 파일·비공개 검토 기록·완성 번역판은 이 배포에 포함되지 않는다. 인용 시 저장소 커밋과 구절 ID 및 감수 상태를 함께 명시한다.
