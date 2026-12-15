"""D1 and D2 editorial audit. Standard library only. Never writes to an input edition."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

VERSION='1.0'
SIGNALS={
    '부정·한정':r'不|毋|莫|非|無|惟|唯|皆|獨|未|但|除',
    '수량·조건':r'若|倘|儻|則|乃至|七日|十念|[一二三四五六七八九十百千萬]+[卷種要人日年]',
    '발언·인용':r'曰|云|問|答|引|謂|頌|譯|序|疏',
    '명칭·귀속':r'禪師|法師|大師|尊者|寺|院|居士|撰|述|重刻',
}
STOP={'','-','…','...','미검토','미작성','todo','검토 필요'}
def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def checksum(data):
    return sha(json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False))

def indexed(rows):
    out={r['id']:r for r in rows}
    require(len(rows)==len(out),'ID 중복')
    return out

def ensure(t):
    return isinstance(t,str) and t.strip().lower() not in STOP

def note_map(edition,rows):
    annotations=indexed(edition['notes'])
    seen=set()
    for key,note in annotations.items():
        require(note['segment'] in rows and ensure(note['body']) and ensure(note['source'])
                and note['points'],key+' 귀속·본문·출처 누락')
        for p in note['points']:
            s=p['segment']
            require(s in rows,key+' 부착 대상 누락')
            ko=rows[s]['ko']
            a,b=p['start'],p['end']
            require(sha(ko)==p['text_sha256'] and type(b) is int and 0<b<=len(ko)
                    and ((a is None and not p['anchor']) or
                         (type(a) is int and 0<=a<b and ko[a:b]==p['anchor'])),key+' 역문 부착 범위 불일치')
            coord=(s,b,p['order'])
            require(coord not in seen,key+' 부착 순번 중복')
            seen.add(coord)
        if key in rows:
            require(rows[key]['ko']==note['body'] and note['segment']==key and
                    all(p['segment']==rows[key].get('parent') for p in note['points']),key+' 원서주 연결 오류')
    return annotations

def audit(d1,d2,review,base=None):
    """Compare every row, including unchanged ones. A finding is a prompt to inspect."""
    require(d1['stage']=='D1' and d2['stage']=='D2','판 구분')
    require(base is None or base['stage'] in ('D1','D2'),'비교판 구분')
    base=d1 if base is None else base
    units=(d1,base,d2)
    require(all((e['unit'],e['cycle'],e['source'])==(d1['unit'],d1['cycle'],d1['source']) for e in units),'전사판·주기 혼합')
    a,b,c=maps=[indexed(e['rows']) for e in units]
    require(c and list(a)==list(b)==list(c) and review.keys()==c.keys(),'전편 구절·순서·검토 누락')
    old,previous,new=[note_map(e,m) for e,m in zip(units,maps)]
    notes={}
    for k in sorted(old.keys()|previous.keys()|new.keys()):
        before,after=previous.get(k),new.get(k)
        if not before: kind='추가' if after else '이전 삭제'
        elif not after: kind='삭제'
        elif before['body']!=after['body']: kind='본문 수정'
        elif before['points']!=after['points']: kind='위치 재대조'
        else: kind='유지'
        notes[k]=dict(kind=kind,segment=(after or before or old[k])['segment'],from_d1=old.get(k)!=after)
    findings,assets,signals={},[],{}
    for k,r in c.items():
        entry=review[k]
        require(all(ensure(r.get(x)) for x in ('id','original','address','layer')),k+' 원전 필드 누락')
        require(isinstance(entry.get('terms',[]),list),k+' 검토 어휘 배열 필요')
        for name in ('original','address','layer','parent','anchor','offset'):
            require(a[k].get(name)==b[k].get(name)==r.get(name),k+' 원전·좌표 변경 '+name)
        require(all(ensure(z[k]['ko']) for z in maps) and ensure(entry['basis']) and ensure(entry['source']),k+' 미검토')
        for v in (r['ko'],r['original']):
            require('\ufffd' not in v and not any(unicodedata.category(ch)=='Cc' and ch not in '\t\n' for ch in v),k+' 글자 손상')
        events=[name for name,pat in SIGNALS.items() if re.search(pat,r['original'])]
        if r['layer'] in ('소자','협주'): events.append('주석 귀속')
        if entry.get('hold'): events.append('판단 유보')
        if a[k]['ko']==b[k]['ko']!=r['ko']: events.append('초역과 구판의 공통 독법 변경')
        if a[k]['ko']!=b[k]['ko'] and a[k]['ko']==r['ko']: events.append('초역 회복')
        if re.findall(r'\d+',b[k]['ko'])!=re.findall(r'\d+',r['ko']): events.append('국역 숫자 변경')
        if any(r['ko'].count(x)!=r['ko'].count(y) for x,y in ('()','『』','「」','“”','‘’')):
            events.append('짝부호 문맥 확인')
        findings[k]=dict(flags=events,from_d1=a[k]['ko']!=r['ko'],changed=b[k]['ko']!=r['ko'],
            affected=[u for u,z in notes.items() if z['segment']==k and z['kind']!='유지'])
        for word in dict.fromkeys(entry.get('terms',[])):
            raw=''.join(ch for ch in r['original'] if ch not in '·。')
            require(ensure(word) and word in raw,k+' 어휘 원형 불일치 '+str(word))
            signals.setdefault(word,[]).append(k)
        assets.append(dict(segment=k,layer=r['layer'],address=r['address'],original=r['original'],
            original_sha256=sha(r['original']),d1=a[k]['ko'],prior=b[k]['ko'],d2=r['ko'],
            basis=entry['basis'],source=entry['source'],alternative=entry.get('alternative',''),
            pending=entry.get('hold',''),terms=list(dict.fromkeys(entry.get('terms',[]))),
            commentary=entry.get('comment',''),first_reading=entry.get('first_reading',''),
            doubt=entry.get('doubt',''),flags=events,status='미결' if entry.get('hold') else 'AI 검토 · 인간 확정 전'))
    # A prior rendering is only a reason to recheck the same source.
    # Never generalize an editorial change to an obligatory replacement.
    rules=[]
    for item in assets:
        if item['pending']:
            rules.append(dict(segment=item['segment'],test='미결 구절 재출현'))
        if item['prior']!=item['d2']:
            rules.append(dict(segment=item['segment'],test='이전 역문 재출현'))
        if findings[item['segment']]['affected']:
            rules.append(dict(segment=item['segment'],test='주석 부착·귀속 재확인'))
    return dict(version=VERSION,unit=d1['unit'],cycle=d1['cycle'],inputs=[checksum(x) for x in (*units,review)],
                rows=findings,notes=notes,assets=assets,watch=signals,rules=rules,auto_adopt=False)

def recall(report,original,translation=None):
    """Exact Chinese phrase or term matches, kept separate from suggested readings."""
    require(report['version']==VERSION and report['auto_adopt'] is False,'검토 전용 자료 형식')
    q=''.join(c for c in original if c not in '·。').strip()
    require(q,'빈 검색어')
    for item in report['assets']:
        s=''.join(c for c in item['original'] if c not in '·。')
        hits=[w for w in item['terms'] if w in q and (len(w)>1 or q==s)]
        if q==s or hits:
            warnings=[r['test'] for r in report['rules'] if q==s and r['segment']==item['segment']
                      and (r['test']!='이전 역문 재출현' or translation==item['prior'])]
            if q!=s and item['pending']:
                warnings.append('다른 문맥의 미결 어휘')
            yield dict(match='동일 검색형' if q==s else '어휘 중첩',terms=hits,warnings=warnings,case=item)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('d1','d2','review','base'):
        ap.add_argument('--'+name,type=Path,required=name!='base')
    args=ap.parse_args()
    report=audit(**{k:json.loads(p.read_bytes()) if p else None for k,p in vars(args).items()})
    print(json.dumps(report,ensure_ascii=False,indent=2))
