"""B 물리 열과 구절의 양방향 좌표. 영인용 〔 〕와 연속 표지는 물리 좌표에 포함."""
from . import *
from collections import defaultdict

def han(s):
    return ''.join(c for c in s if '\u3400'<=c<='\u9fff' or '\U00020000'<=c<='\U000323af' or '\uf900'<=c<='\ufaff')

def columns(n,rows,*,source_columns=None):
    if source_columns is None:
        text=(T/'works/FRONT'/n/'B-열별전사.txt').read_text()
        source_columns=dict(l.split('\t') for l in text.splitlines())
    cols=source_columns
    main=[]
    small=[]
    for addr,line in cols.items():
        pos=0
        def take(i,j):
            return [(line[z],addr,z) for z in range(i,j)]
        for m in re.finditer('〔([^〕]+)〕',line):
            main.extend(take(pos,m.start()))
            if m[1].startswith('+'):
                small[-1][1].extend(take(m.start()+2,m.end()-1))
            else:
                small.append((len(main),take(m.start()+1,m.end()-1)))
            pos=m.end()
        main.extend(take(pos,len(line)))
    i=0
    coords={}
    for r in rows:
        if 'parent' in r:
            offset,part=small.pop(0)
            need(r['offset']==offset,r['id'])
        else:
            part=main[i:i+len(r['original'])]
            i+=len(part)
        need(''.join(x[0] for x in part)==r['original'],r['id'])
        coords[r['id']]=part
    need(not small and i==len(main),'전사 잔여')
    return cols,coords

def ranges(items):
    out=[]
    for _,col,x in items:
        if out and out[-1][0]==col and out[-1][2]==x:
            out[-1][2]+=1
        else:
            out.append([col,x,x+1])
    return out

def lookup(links,ids=(),segment=None,ko_pos=None):
    return [r for r in links if (not ids or set(ids)&set(r['tokens']))
            and (not segment or r['segment']==segment)
            and (ko_pos is None or any(a<=ko_pos<b for a,b in r['ko_spans']))]

def migrate(n):
    folder=T/'analysis/FRONT'/n
    rec=seed(n)
    by=index(rec['rows'])
    cols,coords=columns(n,rec['rows'])
    forms={x['form']:x for x in lines(ROOT/'glossary/TEST01/사전검증.jsonl')}
    ids=[]
    tokens=[]
    selected=[]
    links=[]
    seen=defaultdict(list)
    spans=defaultdict(list)
    for r in lines(folder/'TEST01/tokens.jsonl'):
        k=r['segment']
        row=by[k]
        i,j=r['original_span']
        original=row['original'][i:j]
        need(sha(row['original'])==r['original_sha'] and sha(row['ko'])==r['d2_sha'] and han(original)==r['surface'],r['id'])
        form=forms[r['surface']]
        need(any(u['id']==r['id'] and u['gloss']==r['gloss'] for u in form['uses']),r['id'])
        val=k+f'-S001-{len(seen[k])+1:03}'
        ids.append(dict(previous=r['id'],current=[val],relation='위치 일치 · 분석 후보'))
        seen[k].append(r['surface'])
        need(not spans[k] or i>=spans[k][-1][1],k)
        spans[k].append((i,j,val))
        tokens.append(dict(id=val,segment=k,layer=row['layer'],span=[i,j],physical=ranges(coords[k][i:j]),
                     text=original,surface=r['surface'],headword=form['headword'],source_sha256=r['original_sha'],
                     dictionary=form['refs'],match=form['status'],characters=form['characters'],candidate=r['gloss'],
                     ko_candidate=r['literal_candidate'],ko_sha256=r['d2_sha'],status='자동 조회 · 어의 미확정'))
    for k,row in by.items():
        need(''.join(seen[k])==han(row['original']),k)
    for r in lines(folder/'tokens.jsonl'):
        k=r['segment']
        row=by[k]
        i,j=r['span']
        if n=='01':
            addr=r['source'].split()[1]
            need(cols[addr][i:j]==r['surface'],r['id'])
            i=coords[k].index((r['surface'][0],addr,i))
            j=i+len(r['surface'])
        need(row['original'][i:j]==r['surface'],r['id'])
        overlaps=[(a,b,z) for a,b,z in spans[k] if a<j and b>i]
        new=[z for a,b,z in overlaps]
        need(new,r['id'])
        relation='분할' if len(new)>1 else ('일치' if overlaps[0][:2]==(i,j) else '병합·부분 대응')
        ids.append(dict(previous=r['id'],current=new,relation=relation,old_span=r['span'],span=[i,j]))
        selected.append(dict(id=r['id'],level=2,segment=k,tokens=new,surface=r['surface'],korean=r['korean'],
                             reason=r['role'],status='전문가 어의 확인 대기',historical=r['status']))
        word=r['korean']
        pos=row['ko'].find(word)
        ko=[r['korean_span']] if 'korean_span' in r else ([[pos,pos+len(word)]] if pos>=0 else [])
        links.append(dict(segment=k,tokens=new,ko_spans=ko,mode='직접 대응 후보' if ko else '미확인',stage='D2',reason=r['role']))
    if n=='01':
        k='FRONT-01-010'
        ko=by[k]['ko']
        parts=[x['tokens'][0] for x in selected]
        for subset,word,mode in [(parts[1:3],'온 세상에','합역'),(parts[:1],'려 했다','문법 기능'),(parts[3:],'널리 펴','분역 검토')]:
            p=ko.index(word)
            links.append(dict(segment=k,tokens=subset,ko_spans=[[p,p+len(word)]],mode=mode,stage='D2',
                              reason='B 4.03 欲偏界流通 · 어순 이동과 徧 이문을 포함한 검토 후보'))
        selected.append(dict(id=k+'-ALT01',level=3,segment=k,tokens=parts[1:3],surface='偏界',alternatives=['偏 + 界','偏界','徧界 (대조문)'],
                             korean='온 세상에',reason='합본 자형과 대조문 독법을 분리. 廣布와 함께 검토',status='미결'))
    files={'tokens.jsonl':jl(tokens),'senses.jsonl':jl(selected),'alignments.jsonl':jl(links),'id-map.jsonl':jl(ids),
           'coordinates.jsonl':jl([dict(id=k,physical=ranges(v)) for k,v in coords.items()])}
    out=folder/'S001'
    if not out.exists():
        bundle(out,files,dict(schema=SCHEMA,source='B-001',edition='C01/D2',unit=n,
              dictionary_sha=digest(ROOT/'glossary/TEST01/사전자료.json'),stage=stamp(rec),
              count=len(tokens),legacy=len(ids)-len(tokens),coordinates='Unicode 코드포인트 · 0부터 끝 제외 · 권점 포함'))
    validate(out)
    need(all((out/k).read_bytes()==data(v) for k,v in files.items()),n)
    print(n,len(cols),sum(map(len,(''.join(v) for v in seen.values()))),len(tokens),len(ids)-len(tokens))


def review_vocabulary(n, segment=None, surface=None):
    """고정된 C01의 어휘를 대조한다. 어의·대응·원고를 수정하지 않는다."""
    from .vocabulary_review import report
    return report(n, segment, surface)
