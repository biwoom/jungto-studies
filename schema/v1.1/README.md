# 번역판별 편집 소제목 · 데이터 규격 1.1.0 시안

2026년 12월 14일 · [학술역경 기획안](../../docs/학술역경_기획안_v0.5.md) · [JSON 스키마](bundle.schema.json) · [Node.js 판독기](reader.mjs)

**이 규격은 리더기 연동을 위한 시안이다.** 현재 권두 다섯 편의 D1·D2에는 [1.0.0 규격](../v1/bundle.schema.json)을 적용한다. 이 시안 공개로 후속 번역판이 발행되거나 비움사이트가 자동으로 바뀌지는 않는다.

## 제목과 판의 관계

편집 소제목은 번역판에 포함한다. 구절 ID와 한문 원문은 유지한다. D3와 D5에서는 제목을 수정하거나 추가할 수 있고 D4에서는 소제목에 관한 의견과 협의 결과를 기록한다. 완료판은 D5의 제목과 위치를 계승한다.

| 자료 | 해석 방법 |
|---|---|
| 전사판의 `segments.jsonl` | 기존 `title`은 별도 편집 소제목이 없는 판에서 사용한다. |
| 번역판의 `translation.jsonl` | 구절에 `headings`가 있으면 배열 전체가 그 판의 유효 제목이다. 첫 제목은 구절 대표 제목이며 뒤의 제목은 순서대로 추가한다. |
| `changes.jsonl` | `field="headings"`인 행의 `before`와 `after`는 제목 배열이다. 같은 구절의 역문 변경과 별개로 읽는다. |
| `reviews.jsonl`과 `decisions.jsonl` | 소제목을 검토할 때 `target`은 구절 ID이고 `heading_index`는 해당 구절 안에서 0부터 센 제목 순번이다. |

각 제목은 `level`(2 또는 3), `text`(한 줄 평문), `offset`(제목을 붙일 역문 문단의 시작점)을 갖는다. 위치는 각주 표지와 제목을 제외한 `ko`에서 유니코드 코드 포인트를 0부터 센다. 첫 항목은 층위 2, 위치 0이다. 위치가 같으면 배열 순서를 따른다.

## 리더기 구현

1. 선택한 판마다 따로 `outline(view)`를 호출한다. `toc`의 `id`·`text`·`level`을 목차 링크, 제목, 깊이에 사용한다. 원문 위치를 찾을 때는 `segment`를 쓴다.
2. `paragraphs`의 `title`을 대표 제목으로 한 번만 표시한다. `parts`에 있는 추가 제목, 본문, 각주 참조를 순서대로 표시한다. 각 제목은 평문으로 출력한다. 대조 화면에서 양쪽 판의 목차와 제목을 각각 계산하고 HTML 앵커 충돌을 방지한다.
3. 장기 인용에는 구절 ID와 판 키를 함께 쓴다. 추가 제목의 앵커는 해당 판 안에서 쓰는 이동 위치다.
4. 기존 `schema/v1/fields.json`은 1.0.0의 기본 필드 사전이다. 새 선택 필드는 1.1.0 스키마에서 검증한다. 기존 판독기는 새 필드를 거부하므로 정식 적용 전에 수신 측의 규격 검사와 표시 처리를 함께 갱신한다.

## 기존 발행판으로 호환성 확인하기

Node.js와 Ajv 8을 사용할 수 있는 환경에서 저장소 루트를 기준으로 실행한다. [발행 확인서](../../releases/FRONT-C01-p001.json)에 등록된 파일만 있는 깨끗한 사본을 사용한다. 첫 발행판은 승인 시 개별 명세의 `candidate` 값을 보존했다. 이 예제는 판독 확인용이며 실제 발행 여부는 [발행판 이용 안내](../../docs/guide.md)에 따라 별도로 검증한다.

~~~js
import { readFileSync } from 'node:fs';
import { openBundle, outline } from './schema/v1.1/reader.mjs';

const receipt = JSON.parse(readFileSync('releases/FRONT-C01-p001.json', 'utf8'));
const library = openBundle('data', {
  mode: 'candidate',
  catalogHash: receipt.catalog_sha256
});
const view = library.get('02', 'C01/D2/p001');
console.log(outline(view).toc.find(item => item.segment === 'FRONT-02-002').text);
~~~

성시 중각서 D2에서는 ‘법계와 눈앞의 한 생각’이 출력된다.
