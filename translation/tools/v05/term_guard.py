"""원문 확정 직후 준비자 전용 조사. 독립 독해 묶음에는 전달하지 않는다."""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re

from . import NS, digest, fingerprint, index, js, load, models, need, put
from . import independent as d, lexicon as lex
from .vocabulary import han

VERSION = '원문어휘-1'
# 표기는 경보의 단서일 뿐이다. 치환 규칙이나 정답이 아니다.
WATCH = {
    '음역·이명': '芬利 分利 芬陀利 分陀利 分陁利 芬陁利 奔荼利 奔茶 牟尼 摩尼 阿彌陀 彌陀 舍利 涅槃 菩提 三昧',
    '교학·수행': '淨土持名之法 持名 十念 七日 三不退 一心不亂 正報 依報 勝觀 法會 現身說法 無生 一生補處 惡逆 記數',
    '고유명·서명': '紫閣 鄞江 弘名 洪名 靈峯 幽谿 淨土十要 成始成終 徐蔚如 李圓淨 常慚愧僧 古崑 曹魯川 西齋詩 觀經初門 彌陀行儀',
    '통사·관용': '存亡 寧可 不盡 毋 不求 何以故 梨棗 倏爾 筌蹄 皓齒 子等 吾弟 天懷 嚗嚗 苦舌',
}
CLUES = {
    '이명 표지': r'(?:舊言|亦作|又名|亦名|梵語|此云|譯曰|具云|略稱|號曰).{1,6}',
    '인명·지명·서명 경계': r'.{1,4}(?:大師|法師|居士|禪師|和尚|道人|比丘|菩薩|禪院|道場|寺|庵|經疏|論疏|經云|論曰)',
    '부정·수량 범위': r'(?:無不|不得|不可|不能|莫非|非不|未必|若不|乃至|唯除|皆不|不皆|一生|一念|十方)',
}
# 丁의 분류어도 단지 재검토 신호다. 현대 사전 일치로 이 경로를 끄지 않는다.
ENTITY = re.compile('人名|地名|佛名|菩薩名|寺名|書名|經名|神名|國名|山名|梵語|譯名')
MARKS = '·。'
OLD_FORMS = ('舊言','古譯','舊譯','新譯','音譯','異譯','梵語','具云','略云')

def spans(text):
    """한 구절 안의 연속 한자와 권점이 끼인 별도 후보. 부호 양쪽의 원주소를 유지한다."""
    group = []
    for i, c in enumerate(text):
        if han(c):
            group.append(i)
        elif c not in MARKS:
            group = []
        if i+1 < len(text) and (han(text[i+1]) or text[i+1] in MARKS):
            continue
        if group:
            yield ''.join(text[j] for j in group), group
        group = []

def candidates(rows):
    locations = defaultdict(set)
    watch = [(kind, word) for kind, words in WATCH.items() for word in words.split()]
    clues = {kind:re.compile(pattern) for kind,pattern in CLUES.items()}
    for row in rows:
        text = row['original']
        for s, pos in spans(text):
            for i in range(len(s)):
                def record(n, reason):
                    a, b = pos[i], pos[i+n-1]+1
                    word = s[i:i+n]
                    key = row['id'], a, b, word
                    labels = locations[key]
                    if reason:
                        labels.add(reason)
                for n in range(2, min(4, len(s)-i)+1):
                    record(n, None)
                for kind,word in watch:
                    if s.startswith(word,i):
                        record(len(word),kind)
                for kind, pattern in clues.items():
                    m = pattern.match(s, i)
                    prev = pattern.match(s,i-1) if i else None
                    if m and (not prev or prev.end() != m.end()):
                        record(m.end()-i, kind)
            if row['layer'] in ('표제','서명','간기','목차'):
                locations[row['id'],pos[0],pos[-1]+1,s].add('서지·귀속')
            # 원문자 사이에 외부 경계가 있으면 음절이 길어도 한 덩어리로 별도 검토한다.
            if 2 <= len(s) <= 10 and re.search('陀|陁|彌|迦|釋|毘|婆|羅|梵|耶|曇|薩|尼|伽|僧|阿',s):
                locations[row['id'],pos[0],pos[-1]+1,s].add('음역 가능성')
    return locations

@lru_cache(maxsize=6)
def _scan(raw, version, ding_sha):
    source = json.loads(raw)
    rows = index(source['rows'])
    found = candidates(rows.values())
    queries = {word for _,_,_,word in found if 2 <= len(word) <= 256}
    results = lex.ding_only(sorted(queries)) if queries else {}
    items, cues = {}, {}
    for (k,a,b,word), signals in sorted(found.items()):
        hits = results.get(word, {})
        refs = []
        for x in hits.get('ding_def', []):
            if x['marker']:
                signals.add('풀이 이명·번역 표지')
                refs.append([x['ref'], x['headword'], x['sense'], x['marker'], x['span']])
        for x in hits.get('ding_head', []):
            if any(ENTITY.search(u) for u in x['domains']):
                signals.add('전문사전 명칭')
                refs.append([x['ref'], x['headword'], x['domains']])
        if not signals:
            continue
        row = rows[k]
        text = row['original'][a:b]
        # 단순 인접은 통독 때 함께 확인한다. 전문 표제와 별개인 구역·이역 표지는 개별 대조한다.
        strong = any(x.get('marker') in OLD_FORMS for x in hits.get('ding_def',[]))
        advisory = signals=={'풀이 이명·번역 표지'} and (not strong or bool(hits['ding_head']))
        if text != word:
            signals.add('권점 통과 · 분리 독법 대조')
        target = cues if advisory else items
        target[f'{k}@{a}-{b}'] = dict(segment=k, address=row['address'], layer=row['layer'],
            span=[a,b], text=text, search=word, signals=sorted(signals), hints=refs)
    return js(dict(version=version,source=fingerprint(source),dictionary=ding_sha,
        lookup=lex.VERSION,queries=len(queries),windows=len(found),items=items,cues=cues))

def scan(source):
    need(source==d.source_record(source),'원문 전용 파일만 사용하세요')
    name, checksum = lex.LOCK['ding']
    need(digest(lex.ARCHIVES/name)==checksum,'정복보 원본 변경 · 준비 중단')
    return json.loads(_scan(js(source),VERSION,checksum))

def private_path(key,source):
    return models.folder(key)/'terms'/(fingerprint(source)+'.json')

def survey_for_start(source):
    """이전 번역의 역문·판정·근거는 건네지 않고 재출현한 한문과 현재 좌표만 보탠다."""
    from . import after_d2 as post,validate
    survey=scan(source)
    words=defaultdict(set)
    for path in sorted(post.MEMORY.glob('*/*/*/manifest.json')):
        meta=validate(path.parent)
        need(meta['auto_adopt'] is False,'승인되지 않은 용례집')
        for word in load(path.parent/post.LEARN)['watch']:
            if len(word)>=2:
                words[word[0]].add(word)
    for row in source['rows']:
        for group,pos in spans(row['original']):
            for i,ch in enumerate(group):
                for word in sorted(words.get(ch,())):
                    if not group.startswith(word,i):
                        continue
                    a,b=pos[i],pos[i+len(word)-1]+1
                    k=row['id']
                    key=f'{k}@{a}-{b}'
                    text=row['original'][a:b]
                    prev=survey['cues'].pop(key,None)
                    loc=survey['items'].setdefault(key,prev or dict(segment=k,address=row['address'],
                        layer=row['layer'],span=[a,b],text=text,search=word,signals=[],hints=[]))
                    need(loc['search']==word,'재출현 어휘 범위 충돌')
                    loc['signals']=sorted(set(loc['signals']+['전편 검토 어휘 재출현']+
                        (['권점 통과 · 분리 독법 대조'] if text!=word else [])))
    return survey

def prepare(key, source):
    models.preflight(key)
    need(key['stage']=='D1' and not (key['cycle']=='C01' and models.unit(key['work']) in NS),
         '기공개판 재등록 금지')
    need(all(r['id'].startswith(key['work']+'-') for r in source['rows']),'다른 편의 원문')
    record = dict(scope=key, survey=survey_for_start(source))
    put(private_path(key,source),record)
    return fingerprint(record)

def before_draft(key,source):
    need(source==d.source_record(source),'D0 전편 원문 형식 확인')
    path=private_path(key,source)
    need(path.is_file(),'D1 전 원문 어휘 조사 필요 · project.py terms prepare')
    need(load(path)==dict(scope=key,survey=survey_for_start(source)),'착수 조사와 원문·사전·후보 불일치')

def checked(rec):
    key = models.scope(d.work_of(rec),rec['cycle'],'D1')
    source = d.source_record(rec)
    path = private_path(key,source)
    need(path.is_file(),'D1 전 원문 어휘 조사 필요 · project.py terms prepare')
    d.materials_check(rec['materials'],rec['rows'])
    need(set(rec['materials']['terms'])|set(rec['materials']['pending'])==index(rec['rows']).keys(),
         '신규 D1은 원문 전체의 구절별 어휘·분절 자가점검 또는 유보 필요')
    saved = load(path)
    prior=models.current(key,False)
    if prior and prior.get('term_receipt'):
        need(prior['term_receipt']==fingerprint(saved) and saved['scope']==key and
             saved['survey']['source']==fingerprint(source),'등록 후 착수 조사 변경')
        return saved
    need(saved==dict(scope=key,survey=survey_for_start(source)), '착수 조사와 원문·사전·후보 불일치')
    return saved

def template(d1):
    saved = checked(d1)
    cues = defaultdict(list)
    for signal in saved['survey']['cues'].values():
        cues[signal['segment']].append(signal)
    return dict(receipt=fingerprint(saved), entries={
        k:dict(location=v, category='', reading='', alternative='', basis='', decision='',
               evidence=[], reopen='') for k,v in saved['survey']['items'].items()},
        coverage={r['id']:dict(cues=cues[r['id']],checked=False,extra='') for r in d1['rows']})

def adjudicate(form, expected, pending):
    """근거의 실질과 정오 판정은 사람이 한다. 프로그램은 누락·위치·경쟁 독법·인계만 검사한다."""
    actual = form['terms']
    d.exact(actual,expected)
    need(actual['receipt']==expected['receipt'],'착수 조사 해시 변경')
    for group in ('entries','coverage'):
        need(isinstance(actual[group],dict) and actual[group].keys()==expected[group].keys(),
             '어휘 조사 출현 또는 구절 누락')
    for k,v in actual['coverage'].items():
        d.exact(v,expected['coverage'][k])
        need(v['cues']==expected['coverage'][k]['cues'], k+' 통독 단서 변경')
        need(v['checked'] is True and isinstance(v['extra'],str), k+' 미경보 어휘·고유명·분절 확인 필요')
        if v['extra'].strip():
            need(d.filled(v['extra']),k+' 추가 논점 확인')
            pending['terms/'+k]=v['extra']
    for ident,x in actual['entries'].items():
        base=expected['entries'][ident]
        d.exact(x,base)
        need(x['location']==base['location'],ident+' 원위치·단서 변동')
        k=x['location']['segment']
        need(x['category'] in ('음역','교학','고유명','서지','통사','일반어','분절','기타','미정')
             and all(d.filled(x[q]) for q in ('reading','alternative','basis'))
             and x['reading'].strip()!=x['alternative'].strip(),ident+' 독법·경쟁 독법·근거 확인 필요')
        refs=x['evidence']
        need(isinstance(refs,list) and all(type(i) is int and 1<=i<=len(form['references'])
             and form['references'][i-1]['id']==k and form['references'][i-1].get('occurrence')==ident
             for i in refs),ident+' 같은 출현에 연결한 전거 번호 필요')
        if x['decision']=='유보':
            need(d.filled(x['reopen']),ident+' 재개 조건 필요')
            pending['terms/'+ident]=' · '.join([x['location']['text'],x['reading'],x['alternative'],x['basis'],x['reopen']])
        else:
            need(x['decision'] in ('독법 제안','후보 배제') and x['category']!='미정'
                 and x['reopen']=='' and refs,ident+' 출전·위치·인용·판정 또는 유보 필요')
            sources=[form['references'][i-1]['kind'] for i in refs]
            alerts=[h[0] for h in x['location']['hints'] if len(h)>3 and h[3] in OLD_FORMS]
            if alerts:
                need(any(re.search(re.escape(ref)+r'(?!\d)',form['references'][i-1]['locator']) for ref in alerts for i in refs
                         if form['references'][i-1]['kind']=='사전'),ident+' 구역·이역 표지의 丁# 위치 대조 필요')
                need(any(kind in ('직접 전거','평행문','이본') for kind in sources),
                     ident+' 구역·이역 표지의 원전·평행문 또는 유보 필요')
            need(any(kind in ('저본 문맥','영인','직접 전거','평행문','이본') for kind in sources),
                 ident+' 사전·재인용 외 문맥 근거 또는 유보 필요')
            if x['decision']=='독법 제안' and x['category'] in ('음역','고유명','서지'):
                need(any(kind in ('영인','직접 전거','평행문','이본') for kind in sources),
                     ident+' 이름·음역 대응의 직접 근거 또는 유보 필요')
    return pending

def main(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_subparsers(dest='op',required=True)
    p=actions.add_parser('prepare')
    p.add_argument('--work',required=True)
    p.add_argument('--cycle',required=True)
    p.add_argument('--source',type=Path,required=True)
    p=actions.add_parser('sheet')
    p.add_argument('--out',type=Path,required=True)
    a=parser.parse_args(argv)
    if a.op=='prepare':
        key=models.scope(a.work,a.cycle,'D1')
        models.preflight(key)
        print('비공개 원문 조사 고정',prepare(key,load(a.source)))
    else:
        from .term_sheet import build
        build(a.out)
