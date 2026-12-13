"""비움 v1 자료 단독 열람 예제. Python 표준 라이브러리만 필요하다."""
from pathlib import Path
from hashlib import sha256
import json
import argparse

def load(path):
    return json.loads(path.read_bytes())

def rows(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s]

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def browse(root,unit,edition=None,as_of=None):
    cat=load(root/'catalog.json')
    if as_of:
        path=next(x['manifest'] for x in cat['special'] if x['date']==as_of)
        hist=verified(root,cat,path)
        cat=load(hist)
    group=cat['units'][unit]
    key=edition or group['default']
    path=group['versions'][key]
    manifest=load(verified(root,cat,path+'/manifest.json'))
    assets={k:verified(root,cat,v) for k,v in manifest['assets'].items()}
    data={}
    for name,checksum in manifest['files'].items():
        file=verified(root,cat,path+'/'+name)
        require(sha256(file.read_bytes()).hexdigest()==checksum,name)
        if name.endswith('.jsonl'):
            data[name[:-6]]=rows(file)
    source=rows(assets['source'])
    translations={x['id']:x for x in data['translation']}
    require(list(translations)==[s['id'] for s in source] and len(translations)==len(data['translation']),'구절 순서')
    notes={}
    for a in data['notes']:
        for pt in a['points']:
            k=pt['segment']
            text=translations[k]['ko']
            require(sha256(text.encode()).hexdigest()==pt['text_sha256'] and 0<pt['end']<=len(text),a['id'])
            notes.setdefault(k,[]).append(a)
    return dict(edition=key,manifest=manifest,metadata=load(assets['metadata']),glossary=load(assets['glossary']),
                research=data,segments={x['id']:dict(source=x,ko=translations[x['id']]['ko'],notes=notes.get(x['id'],[])) for x in source})

def verified(root,cat,key):
    p=root/key
    require(key in cat['files'] and not Path(key).is_absolute() and p.resolve().is_relative_to(root.resolve()),key)
    require(sha256(p.read_bytes()).hexdigest()==cat['files'][key]['sha256'],key)
    return p

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('unit')
    parser.add_argument('--edition')
    parser.add_argument('--compare')
    parser.add_argument('--date')
    parser.add_argument('--id')
    args=parser.parse_args()
    for key in ([args.edition,args.compare] if args.compare else [args.edition]):
        v=browse(args.directory,args.unit,key,args.date)
        print(v['metadata']['title'],v['edition'],v['manifest']['label'],v['manifest']['warning'])
        for k,r in v['segments'].items():
            if not args.id or k==args.id:
                print(k,r['source']['address'],r['source']['original'],r['ko'],sep='\n')
                for a in r['notes']:
                    print(a['id'],a['kind'],a['body'])
        if args.id:
            require(args.id in v['segments'],'해당 판에 없는 구절 ID')
