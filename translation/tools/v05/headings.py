"""편집 소제목은 전사판 title을 유지하고 번역판별로 겹쳐 읽는다."""
import re
import unicodedata
from . import need

OLD_GUIDE='역문과 각주 정의, 감수 메모의 입력 칸만 고칩니다.'
GUIDE='본문의 ## 소제목을 고치거나 ### 소제목을 추가할 수 있습니다. 역문·각주·메모는 입력 칸에서 편집합니다.'
TOC='## 목차\n\n'
LINK=re.compile(r'(?:  )?- \[([^\[\]\n]+)\]\(#([a-z0-9_-]+)\)')
BLOCK=re.compile(r'(?m)^<a id="([a-z0-9_-]+)"></a>\n\n((?:#{2,3} [^\n]*\n+)+)(?=> )')
LINE=re.compile(r'(#{2,3}) (.+)')

def title_text(value):
    need(isinstance(value,str) and value and value==value.strip() and
         not any(unicodedata.category(c) in {'Cc','Cf','Zl','Zp'} for c in value)
         and not re.search(r'[\[\]<>*_\x60\\]|^#| #+$|(?:https?|file)://|/Users/|/private/|감수 메모|서명원고|TEST01',value,re.I),
         '소제목은 비어 있지 않은 한 줄의 평문으로 작성하세요')
    return value

def base(row):
    return [dict(level=2,text=row['title'],offset=0)] if row.get('title') else []

def headings(row):
    return row.get('headings',base(row))

def heading(line,offset):
    match=LINE.fullmatch(line)
    need(match,'소제목은 ## 또는 ### 뒤에 한 칸을 두세요')
    return dict(level=len(match[1]),text=title_text(match[2]),offset=offset)

def validate_headings(row):
    seq=row['headings']
    k=row['id']
    need(row['layer']=='본문' and isinstance(seq,list) and seq,k+' 소제목 대상')
    last=0
    for i,h in enumerate(seq):
        need(isinstance(h,dict) and set(h)=={'level','text','offset'},k+' 소제목 필드')
        title_text(h['text'])
        n=h['offset']
        need(type(h['level']) is int and h['level'] in (2,3) and type(n) is int and
             last<=n<len(row['ko']) and (n==0 or (row['ko'][:n].endswith('\n\n') and
             not row['ko'][n].isspace())),k+' 소제목 문단 위치 확인')
        if not i:
            need(h['level']==2 and n==0,k+' 첫 소제목은 ## 로 시작합니다')
        last=n

def assign(row,seq):
    if seq==base(row):
        row.pop('headings',None)
    else:
        row['headings']=seq
        validate_headings(row)

def md(h):
    return '#'*h['level']+' '+h['text']

def anchor(row,i):
    return row['id'].lower()+(f'-h{i+1}' if i else '')

def toc(rows,draft=True):
    out=[]
    for row in rows:
        for i,h in enumerate(headings(row)):
            # 편집 중에는 기존 구절 앵커만 사용한다. 파생본에는 제목별 앵커를 만든다.
            indent='  ' if h['level']==3 else ''
            out.append(f"{indent}- [{h['text']}](#{anchor(row,0 if draft else i)})")
    return '\n'.join(out)

def format_heading(row,i,draft):
    h=headings(row)[i]
    prefix='' if draft or not i else f'<a id="{anchor(row,i)}"></a>\n\n'
    return prefix+md(h)

def heading_block(row,draft=True):
    sections=[f'<a id="{anchor(row,0)}"></a>']
    sections.extend(format_heading(row,i,draft) for i,h in enumerate(headings(row)) if not h['offset'])
    return '\n\n'.join(sections)

def replace_toc(text,rows):
    before,sep,rest=text.partition('\n\n'+TOC)
    need(sep,'목차 머리말 확인')
    old,sep2,body=rest.partition('\n\n<a id="')
    need(sep2,'목차와 구절 경계 확인')
    keys=[]
    for line in old.splitlines():
        m=LINK.fullmatch(line)
        need(m,'목차는 직접 편집하지 마세요')
        if not keys or keys[-1]!=m[2]:
            keys.append(m[2])
    # 최초부터 제목이 없던 구절은 새 소제목을 달기 전까지 목록에 없다.
    required={anchor(r,0) for r in rows if base(r)}
    need(required.issubset(keys) and keys==[anchor(r,0) for r in rows if anchor(r,0) in keys],
         '목차의 구절 ID 또는 순서 변경')
    return before+sep+toc(rows)+sep2+body

def parse_frame(frame,expected,rows):
    """입력 칸을 가린 상태에서 소제목과 파생 목차만 정규화한다."""
    parsed={}
    by={anchor(r,0):r for r in rows}
    def normalize(m):
        row=by.get(m[1])
        if not row or row['layer']!='본문':
            return m[0]
        need(row['id'] not in parsed,'중복 구절 '+row['id'])
        parsed[row['id']]=[heading(x,0) for x in m[2].splitlines() if x]
        return heading_block(row)+'\n\n'
    frame=replace_toc(frame,rows)
    frame=BLOCK.sub(normalize,frame)
    if frame!=expected:
        a,b=frame.splitlines(),expected.splitlines()
        j=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
        raise ValueError(f'부모판·ID·원문·영인·보호 표지 확인. 기대 행 {b[j:j+1]}')
    return parsed
