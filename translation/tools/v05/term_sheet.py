"""내부 연구용 성시 조사표. 공개 파일은 발행 확인서로 대조한 뒤 읽기만 한다."""
from collections import defaultdict
import csv
from pathlib import Path
import json
from . import ROOT, T, digest, index, load, need, put, sha
from . import lexicon as lex, term_guard as guard, independent as d, recheck
from .vocabulary import han

PUB = ROOT/'publication'
BASE = T/'editorial/v0.9'
UNITS=('02','03','04','05')

def snapshot():
    receipt=PUB/'releases/FRONT-C01-p001.json'
    need(digest(receipt)==lex.RECEIPT,'권두 발행 확인서 변경')
    locked=load(receipt)['files']
    def read(rel):
        raw=(PUB/rel).read_bytes()
        need(sha(raw)==locked[rel],rel+' 발행판 변경')
        return [json.loads(line) for line in raw.splitlines()]
    rows, notes, uses, senses, sources, tours={},{},defaultdict(list),defaultdict(list),{},{}
    for n in UNITS:
        src=index(read('data/FRONT/'+n+'/source/B-001/p001/segments.jsonl'))
        rows.update(src)
        for k,r in src.items():
            r.update(issues=[],marks=[],cases=[])
        for stage in ('D1','D2'):
            base=f'data/FRONT/{n}/cycles/C01/{stage}/p001/'
            ko=index(read(base+'translation.jsonl'))
            need(ko.keys()==src.keys(),'판별 구절 확인')
            for k,r in ko.items():
                need(sha(r['ko'])==r['sha256'],'고정 역문 변경')
                rows[k][stage]=r['ko']
            # D1 폴더에도 stage=D2인 공유 대응 자료가 있다. 판을 확인하고 표시한다.
            for item in read(base+'uses.jsonl'):
                if item['stage']!=stage:
                    continue
                for tok in item['tokens']:
                    for a,b in item['ko_spans']:
                        need(0<=a<b<=len(ko[item['segment']]['ko']),'국역 범위 확인')
                        uses[tok].append([stage,a,b,item['mode']])
            if stage=='D2':
                for sense in read(base+'senses.jsonl'):
                    for tok in sense['tokens']:
                        senses[tok].append([sense['id'],sense['reason'],sense['status']])
                for note in read(base+'notes.jsonl'):
                    target=note['segment']
                    notes[note['id']]=note
                    for p in note['points']:
                        text=ko[p['segment']]['ko']
                        need(p['text_sha256']==sha(text) and (p['start'] is None or
                             text[p['start']:p['end']]==p['anchor']),'주석 위치 불일치')
                        for k in {p['segment'],target}:
                            if note['id'] not in rows[k]['marks']:
                                rows[k]['marks'].append(note['id'])
        for key,msg in recheck.baseline(n).items():
            kind,k=key.split('/',1)
            rows[k]['issues'].append([kind,msg])
        sources[n]=dict(source='B-001',rows=d.source_rows(src.values()))
    path=BASE/'권두재심'
    edits=path/'재심안.tsv'
    for edit in csv.DictReader(edits.read_text().splitlines(),delimiter='\t'):
        k='FRONT-'+edit['대상']
        if k in rows:
            rows[k]['cases'].append(edit)
    p30=load(path/'대조표.json')['markers']['FRONT-02-P30']
    target=rows[p30['display']]
    need(sha(target['D2'])==p30['candidate_sha256'] and
         [target['D2'][a:b] for a,b in p30['meaning_spans']]==['오로지','부르되'],'P30 판·범위 확인')
    target['additional']=p30['meaning_spans']
    for suffix,a,b in [('02-051',19,54),('02-052',0,15),('03-008',4,54)]:
        k='FRONT-'+suffix
        tours[k]=rows[k]['original'][a:b]
    need(han(''.join(list(tours.values())[:2])).replace('弘','洪')==han(tours['FRONT-03-008'])
         and '芬利' not in ''.join(tours.values()),'인용 경계 확인')
    return dict(rows=rows,notes=notes,uses=uses,senses=senses,tours=tours,receipt=lex.RECEIPT,
                review=digest(edits)),sources

def info():
    data,source=snapshot()
    tokens=[x for x in lex.inventory() if x['segment'] in data['rows']]
    tokenmap=index(tokens)
    groups=list(lex.candidates(tokens))
    pack=lex.lookup([g['surface'] for g in groups],limit=3)
    proofs=pack.pop('results')
    data.update(catalog=pack,items=[],forms={},baseline={},surveys={})
    for n in UNITS:
        survey=guard.scan(source[n])
        data['surveys'][n]={k:len(v) if k in ('items','cues') else v for k,v in survey.items()}
        for group in ('items','cues'):
            for x in survey[group].values():
                data['rows'][x['segment']].setdefault(group,[]).append(x)
    for g in groups:
        word,parts=g['surface'],g['tokens']
        p=proofs[word]
        if g['joined'] and not (p['moe_head'] or p['ding_head'] or p['cc_head']
                              or any(h['marker'] for h in p['ding_def'])):
            continue
        first=tokenmap[parts[0]]
        item=dict(id='+'.join(parts),segment=g['segment'],span=g['span'],word=word,text=g['text'],
            physical=[point for t in parts for point in tokenmap[t]['physical']],
            direct=first['dictionary'] if not g['joined'] else None)
        data['items'].append(item)
        data['forms'][word]=p
    # 기존 도구는 별도로 복원할 수 있다. 정복보 역검색이 이미 있었는지 보존한다.
    from .vocabulary_review import report
    old=report('02',surface='芬利')
    need(old['forms']['芬利']['reverse_searched'] and any(str(h['ref']).endswith('29938')
         for h in old['forms']['芬利']['reverse']),'기존 조사 경로 확인')
    data['baseline']['芬利']='기존 S001 직접 연결 없음 · 기존 어휘 재심에서도 丁#29938 역조회 가능'
    need(len(tokens)==2585 and len(index(data['items']))==len(data['items']),'대상 출현 범위')
    need(all(k in tokenmap for k in set(data['uses'])|set(data['senses'])),'어휘 위치 불일치')
    return data

def build(out):
    need(out.suffix=='.html' and not any(out.resolve().is_relative_to(p.resolve()) for p in
         (PUB,ROOT/'sources',T/'human',T/'works',T/'runs',T/'independent')),'내부용 HTML 경로만 허용')
    data=info()
    tpl=Path(__file__).with_suffix('.html').read_text()
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    need(tpl.count('@@SURVEY@@')==1,'조사 화면 데이터 위치 확인')
    put(out,tpl.replace('@@SURVEY@@',raw))
    print('내부 조사표',out,len(data['rows']),'구절',len(data['items']),'개별·결합 후보')
    print(data['surveys'])
