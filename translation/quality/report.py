"""검토자가 판정한 오류를 지정한 평가 분모와 함께 집계한다."""
import json
import sys
from collections import Counter
from pathlib import Path

DOMAINS = ('원전·완전성','어휘·문법','의미·논리','교학','용어','문헌학·출전·주석','한국어 전달력','구조·정렬','검증·정책 표시')
WEIGHTS = {'경미':1,'중대':5,'치명':25}


def report(data):
    counts = Counter()
    seen = set()
    domains = set(data['evaluated_domains'])
    n = data['evaluated_tokens']
    if not domains.issubset(DOMAINS) or type(n) is not int or n < 0:
        raise ValueError('평가 범위 오류')
    for event in data['confirmed_errors']:
        ident, domain, grade = (event[k] for k in ('id','domain','severity'))
        if not n or ident in seen or domain not in domains or grade not in WEIGHTS or not all(event.get(k) for k in ('segment','evidence','evaluator')):
            raise ValueError('평가자·근거·범위·중복 확인 필요')
        counts[domain,grade] += 1
        seen.add(ident)
    lines = ['# BIWOOM-MQM 품질 보고서', '', data['edition']+' · '+data['scope'], '',
             '평가한 원문 출현 수 '+str(n)+' · 전문가 1차·2차 독해 '+data['human_coverage'], '',
             '|영역|경미|중대|치명|','|---|---:|---:|---:|']
    for d in DOMAINS:
        cells = [str(counts[d,g]) if d in domains and n else '미평가' for g in WEIGHTS]
        lines.append('|'+d+'|'+'|'.join(cells)+'|')
    weighted = sum(WEIGHTS[g]*v for (_,g),v in counts.items())
    lines.extend(['','1,000출현당 예비 가중 오류 밀도 · '+(str(round(1000*weighted/n,2)) if n else '분모 0 · 미산출'),
                  '',data['limitations']])
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    print(report(json.loads(Path(sys.argv[1]).read_text())),end='')
