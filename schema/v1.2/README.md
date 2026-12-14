# 번역판별 운영 규칙 호환 시안 1.2.0-rc.1

2026년 12월 14일 · [JSON 스키마](bundle.schema.json) · [Node.js 판독기](reader.mjs) · [소제목 시안](../v1.1/README.md)

이 시안은 번역판을 만든 운영 규칙과 수신 측의 데이터 규격을 구분한다. 권두 5편의 정식 발행에는 계속 1.0.0을 사용한다. 이 시안은 사이트에 아직 적용하지 않았다.

| 자료 | 판독 기준 |
|---|---|
| `schema/v1/fields.json` | 기본 필드 사전 버전 0.5를 유지한다. |
| 각 판의 `manifest.json` | `rule`은 문자열 0.5 또는 0.6이다. 권두 C01 D1·D2에는 0.5만 허용한다. |
| 후속 판 | 같은 편의 D2가 0.5이고 D3가 0.6일 수 있다. 판마다 명세를 읽고 부모 연결과 내용 해시를 검사한다. |
| 편집 소제목 | 1.1.0의 제목 배열·위치·변경표·협의 대상 규칙을 그대로 따른다. |
| 실행 정보 | 최초 발행의 빈 실행 파일을 보존한다. 모델의 회신 원문과 서명은 제공하지 않는다. |

## 확인 절차

Node.js와 Ajv 8이 설치된 공개 저장소 루트에서 승인된 기존 10판을 읽는 예다. `candidate`는 승인 시 고정한 명세 값이다. 실제 승인은 발행 확인서와 대조한다.

~~~js
import { readFileSync } from 'node:fs';
import { openBundle, outline } from './schema/v1.2/reader.mjs';

const receipt = JSON.parse(readFileSync('releases/FRONT-C01-p001.json', 'utf8'));
const library = openBundle('data', {mode:'candidate',catalogHash:receipt.catalog_sha256});
console.log(outline(library.get('02','C01/D2/p001')).toc.length);
~~~

운영 전환 전에는 현재 발행판, 종전 소제목 시험판, 운영 규칙이 섞인 후속 시험판을 모두 대조한다. 권두 D2의 규칙을 0.6으로 바꾼 사례와 등록하지 않은 버전은 각각 거부한다. 수신자가 검증을 끝낸 뒤 별도 승인으로 정식 발행한다.
