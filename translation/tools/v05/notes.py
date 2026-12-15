"""보호 영역은 원문과 비교하고 역문 및 문서 끝에서만 각주를 인식한다."""
from . import *
from copy import deepcopy
import unicodedata
from .headings import (GUIDE, OLD_GUIDE, assign, format_heading, heading, heading_block,
                       headings, parse_frame, replace_toc, toc, validate_headings)

FIELD=re.compile(r'<!-- 입력 ([-\w]+) -->\n(.*?)\n<!-- 입력 끝 -->',re.S)
REF=re.compile(r'\[\^([^\[\]\s]+)\]')
DEF=re.compile(REF.pattern+r':[ \t]*(.*)')
KIND=re.compile(r'【(원서주|역주|교감주|[^】]+의 [주평])】\s*([\s\S]+)')
TRAIL='<!-- 본문 끝 -->'
def key(s):
    return unicodedata.normalize('NFC',s).casefold()

def field(k,v):
    return f'<!-- 입력 {k} -->\n{v}\n<!-- 입력 끝 -->'

def layout(rec):
    refs={}
    for a in rec['notes']:
        for p in a['points']:
            refs.setdefault(p['segment'],[]).append((p['end'],p['order'],a))
    return refs

def marked(r,refs,done,*,draft=True):
    s=r['ko']
    attached=sorted(refs.get(r['id'],[]),key=lambda t:t[:2])
    inserts=[(end,'[^'+a['id']+']') for end,_,a in attached]
    for i,h in enumerate(headings(r)):
        if h['offset']:
            inserts.append((h['offset'],format_heading(r,i,draft)+'\n\n'))
    for end,value in reversed(sorted(inserts,key=lambda pair:pair[0])):
        s=s[:end]+value+s[end:]
    out=[]
    for para in s.split('\n\n'):
        out.append(para)
        for _,_,a in attached:
            k=a['id']
            if k not in done and '[^'+k+']' in para:
                done.add(k)
                out.append(f"[^{k}]: 【{a['kind']}】 "+a['body'].replace('\n','\n    '))
    return '\n\n'.join(out)

def source_link(rec,r):
    link=r.get('link',r['address'])
    if rec.get('independent') and rec['unit'] in NS:
        link=link.replace('](../../../../sources/','](../../../../../sources/')
    return link

def render(rec,stage,memos=None):
    n=rec['unit']
    memos=memos or {}
    rows=rec['rows']
    notes=index(rec['notes'])
    refs=layout(rec)
    out=[f"# {rows[0]['original']} · {stage} {REVIEW_LABEL[stage]} · {rec['cycle']}",
         f"『정토십요』 제1책 · 민국기 합본 {rows[0]['address']}부터 · {rec['source']} · 양식 v0.5",
         GUIDE+' 새 주는 `[^이름]`과 `[^이름]: 【역주】 설명`을 한 쌍으로 적습니다. 일반 저장으로 이어서 작업합니다.',
         '[감수 안내](../../../human/README.md) · [용어집](../../../../glossary/용어집.md) · [편집기록](../../../works/FRONT/'+n+'/편집기록.md)',
         '<!-- 부모 '+stamp(rec)+' -->']
    if rec.get('independent') or rec.get('internal_revision'):
        if rec.get('independent'):
            out[1]=f"『정토십요』 · {rows[0]['address']}부터 · {rec['source']} · 양식 v0.5"
            out[3]='[감수 안내](../../../README.md)'
        out[3]+=' · [개정 연구본](D2-개정연구본.md) · [교정 근거](D2-변경내역.md) · [전편 리뷰](D1-D2-전체리뷰.md)'
    if stage=='D5':
        out.append('[D3 이후 변경표](D4/변경표.md) · [협의 기록](D4/인계.json)')
    out+=['## 목차',toc(rows)]
    done=set()
    for r in rows:
        k=r['id']
        out.extend([heading_block(r), '> '+r['original'], source_link(rec,r)])
        if k in notes:
            out.append(f"원서주 {k}의 역문은 [해당 문단](#{notes[k]['points'][0]['segment'].lower()}) 아래의 각주 정의에서 수정합니다.")
        else:
            out.append('**역문**\n\n'+field(k,marked(r,refs,done)))
        out.append('**감수 메모**\n\n'+field(k+'-memo',memos.get(k,'')))
    need(done==set(notes),'부착되지 않은 각주')
    return '\n\n'.join(out+[TRAIL])+'\n'

def scan(s,start,definitions,tail=False,sections=None):
    """줄 단위 블록 상태와 인라인 코드·이스케이프를 분리한다."""
    out=[]
    refs=[]
    buf=s.split('\n')
    i=0
    fence=None
    pending=[]
    while i<len(buf):
        x=buf[i]
        lineno=start+i
        i+=1
        if sections is not None and not fence:
            if re.match(r'^ {0,3}#{1,6}(?:\s|$)',x):
                need(x.startswith(('## ','### ')),f'{lineno}행 소제목은 ## 또는 ###로 시작하세요')
                pending.append(x)
                continue
            if pending:
                if not x.strip():
                    continue
                need(not DEF.fullmatch(x) and x==x.lstrip(),f'{lineno}행 새 소제목 뒤에 역문이 필요합니다')
                while out and not out[-1].strip():
                    out.pop()
                if out:
                    out.append('')
                offset=len('\n'.join(out+['']).lstrip())
                sections.extend(heading(line,offset) for line in pending)
                pending=[]
        if fence:
            if re.fullmatch(r' {0,3}'+re.escape(fence[0])+r'{'+str(len(fence))+r',}\s*',x):
                fence=None
            out.append(x)
            continue
        m=re.match(r' {0,3}(`{3,}|~{3,})',x)
        if m:
            fence=m[1]
            out.append(x)
            continue
        m=DEF.fullmatch(x)
        if m:
            alias=m[1]
            desc=[m[2]]
            while i<len(buf):
                if buf[i].startswith('    '):
                    desc.append(buf[i][4:])
                elif not buf[i] and i+1<len(buf) and buf[i+1].startswith('    '):
                    desc.append('')
                else:
                    break
                i+=1
            kind=KIND.fullmatch('\n'.join(desc).strip())
            need(kind and kind[2].strip(),f'{lineno}행 {alias} 유형·설명 확인')
            need(key(alias) not in definitions,f'{lineno}행 {alias} 중복 정의')
            need(not re.search(r'(?<!\\)\[\^',kind[2]),f'{lineno}행 중첩 참조 대신 본문에 나란히 표시')
            definitions[key(alias)]=(alias,kind[1],kind[2].strip(),lineno)
            if out and out[-1]=='':
                out.pop()
            continue
        need(not tail or not x.strip(),f'{lineno}행 문서 끝에는 각주 정의만 허용')
        if x.startswith(('    ','\t')) or x.lstrip().startswith('>'):
            out.append(x)
            continue
        y=''
        j=0
        while j<len(x):
            if x[j]=='\\':
                y+=x[j:j+2]
                j+=2
                continue
            if x[j]=='`':
                tick=re.match('`+',x[j:])[0]
                pos=x.find(tick,j+len(tick))
                if pos>=0:
                    y+=x[j:pos+len(tick)]
                    j=pos+len(tick)
                    continue
            if x.startswith('[^',j):
                m=REF.match(x,j)
                need(m,f'{lineno}행 각주 표지 문법')
                refs.append((m[1],len('\n'.join(out+[y])),lineno))
                j=m.end()
            else:
                y+=x[j]
                j+=1
        out.append(y)
    need(not pending,'새 소제목 뒤에 이어지는 역문이 필요합니다')
    need(not fence,f'{start}행부터 코드 블록 닫기 확인')
    raw='\n'.join(out)
    leading=len(raw)-len(raw.lstrip())
    return raw.strip(),[(a,j-leading,l) for a,j,l in refs]

def read(raw,rec,stage):
    s=raw.decode().replace('\r\n','\n')
    expected=render(rec,stage)
    need(s.count(TRAIL)==1,'본문 끝 표지를 확인하세요')
    first,tail=s.split(TRAIL)
    text=first+TRAIL+'\n'
    skeleton=lambda t:FIELD.sub(lambda m:m[1],t)
    frame=skeleton(text)
    if any(line.startswith(OLD_GUIDE) for line in frame.splitlines()[4:5]):
        frame=frame.replace(OLD_GUIDE,GUIDE,1)
    # 기존 양식의 제목 한 줄만 허용한다. 원문·단계·주기 검사는 유지한다.
    title=expected.split('\n',1)[0]
    legacy=title.replace(' · '+stage+' '+REVIEW_LABEL[stage]+' · ', ' · '+stage+' 전문가 감수 · ')
    if frame.startswith(legacy+'\n'):
        frame=title+frame[len(legacy):]
    sections=parse_frame(frame,skeleton(expected),rec['rows'])
    rows=deepcopy(rec['rows'])
    byid=index(rows)
    old=index(rec['notes'])
    memos={}
    definitions={}
    refs={}
    for m in FIELD.finditer(text):
        k=m[1]
        line=text.count('\n',0,m.start(2))+1
        need('<!-- 입력' not in m[2],f'{line}행 표지 중복')
        if k.endswith('-memo'):
            memos[k[:-5]]=m[2]
            continue
        titles=sections.get(k,[])
        ko,positions=scan(m[2],line,definitions,sections=titles)
        need(ko,f'{line}행 {k} 빈 역문')
        byid[k]['ko']=ko
        if titles:
            assign(byid[k],titles)
        order={}
        for label,j,l in positions:
            need(0<j<=len(ko),f'{l}행 {label} 부착점 확인')
            refs.setdefault(key(label),[]).append((k,j,order.get(j,0),l))
            order[j]=order.get(j,0)+1
    scan(tail,text.count('\n') ,definitions,True)
    for label,v in refs.items():
        need(label in definitions,f'{v[0][-1]}행 {label} 정의 누락')
    notes=[]
    aliases={}
    for label,(alias,kind,body,line) in definitions.items():
        need(label in refs,f'{line}행 {alias} 사용하지 않은 정의')
        k=alias
        if k not in old:
            need(not label.startswith('front-') and kind in ['역주','교감주'],f'{line}행 새 주는 임시 이름과 역주·교감주 사용')
            k=f"FRONT-{rec['unit']}-{rec['cycle']}-{stage}-N"+sha(label)[:12]
            aliases[alias]=k
        a=deepcopy(old.get(k,dict(id=k,segment=refs[label][0][0],source='감수 중 추가',author=None,status='근거 확인 필요')))
        need(kind==a.get('kind',kind),f'{line}행 {k} 기존 귀속·유형 변경은 별도 검토')
        points=[]
        for seg,end,order,l in refs[label]:
            prior=a.get('points',[])
            ko=byid[seg]['ko']
            anchor=next((p['anchor'] for p in prior if p['anchor'] and ko[:end].endswith(p['anchor'])),None)
            points.append(dict(segment=seg,end=end,order=order,anchor=anchor,
                               start=end-len(anchor) if anchor else None,text_sha256=sha(ko)))
        a.update(kind=kind,body=body,points=points)
        if k in byid:
            need(len(points)==1 and points[0]['segment']==byid[k]['parent'],f'{line}행 {k} 원서주 귀속 확인')
            byid[k]['ko']=body
        notes.append(a)
    new=index(notes)
    for k in old.keys()&byid.keys():
        need(k in new,k+' 원서주 삭제 불가')
    order={k:i for i,k in enumerate(byid)}
    notes.sort(key=lambda a:position(a,order))
    return dict(schema=SCHEMA,unit=rec['unit'],cycle=rec['cycle'],source=rec['source'],
                stage=stage,parent=stamp(rec),rows=rows,notes=notes,aliases=aliases,memos=memos,manuscript_sha256=sha(raw))

def position(a,order):
    p=a['points'][0]
    return order[p['segment']],p['end'],p['order']
