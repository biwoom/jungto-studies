"""정토십요 C01. 명시적으로 선택한 로컬 경로에만 기록한다."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone, timedelta
from tempfile import TemporaryDirectory
import json, os, re, shutil

ROOT = Path(__file__).resolve().parents[3]
T = ROOT/'translation'
ED = T/'editorial/v0.5'
DRAFT = T/'preview/FRONT'
LIVE = T/'human/FRONT'
BACK = ROOT/'backups/v05-20261213'
# 권두 C01의 D3 파일명은 기존 대조본과 편집 기록에 연결돼 있다.
FILES = {'D3':'D3-전문가1차감수.md', 'D5':'D5-인간2차전편감수.md'}
REVIEW_LABEL = {'D3':'인간 1차 전편 감수', 'D4':'AI 협업감수', 'D5':'인간 2차 전편 감수'}
NS = ('01','02','03','04','05')
MIGRATION_VERSION = '0.5'  # C01 사본 변환기 식별값
SCHEMA = 'v1'

def need(ok, message):
    if not ok:
        raise ValueError(str(message))

def now():
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')

def sha(data):
    return sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()

def digest(p):
    return sha(p.read_bytes())

def js(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False)

def fingerprint(obj):
    return sha(js(obj))

def load(p):
    return json.loads(p.read_bytes())

def lines(p):
    return [json.loads(s) for s in p.read_text().splitlines() if s]

def data(obj):
    if isinstance(obj, bytes):
        return obj
    if isinstance(obj, str):
        return obj.encode()
    return (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode()

def jl(rows):
    return ''.join(js(x)+'\n' for x in rows)

def put(p, obj):
    raw=data(obj)
    if p.exists():
        need(p.read_bytes()==raw, f'기존 파일과 충돌 {p}')
        return
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        f.write(raw)

def index(rows):
    result={r['id']:r for r in rows}
    need(len(result)==len(rows),'ID 중복')
    return result

def hashes(path):
    return {p.name:digest(p) for p in sorted(path.iterdir()) if p.is_file() and p.name not in ('manifest.json','.DS_Store')}

def bundle(path,files,meta,guard=lambda:None):
    need(not path.exists(), f'이미 고정된 경로 {path}')
    path.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=path.parent,prefix='.pending-') as d:
        tmp=Path(d)/'out'
        for k,v in files.items():
            need(Path(k).name==k and k!='manifest.json',k)
            put(tmp/k,v)
        put(tmp/'manifest.json',dict(meta, files=hashes(tmp)))
        guard()
        need(not path.exists(), '동시 마감')
        tmp.rename(path)

def validate(path):
    m=load(path/'manifest.json')
    need(hashes(path)==m['files'],f'{path} 명세 대조 실패')
    return m

def seed(n):
    need(n in NS,n)
    p=T/'annotations/FRONT'/n/'C01'
    m=validate(p)
    record=load(p/'기초판.json')
    need(record['unit']==n and record['stage']=='D2' and record['schema']==SCHEMA, n)
    for k,v in m['inputs'].items():
        need(digest(ROOT/k)==v,'기초 자료 변경 '+k)
    return record

def plain(rec):
    return {k:rec[k] for k in ('unit','cycle','source','rows','notes')}

def stamp(rec):
    return fingerprint({k:v for k,v in rec.items() if k!='memos'})

def modern(rec):
    return {a['id']:a for a in rec['notes'] if a['id']!=a['segment']}

def diff(a,b):
    def parts(r):
        return {**{s['id']:s['ko'] for s in r['rows'] if s['id'] not in index(r['notes'])},
                **index(r['notes'])}
    old,new=parts(a),parts(b)
    result=[dict(id=k,before=old.get(k),after=new.get(k)) for k in sorted(old.keys()|new.keys()) if old.get(k)!=new.get(k)]
    from .headings import headings
    prior=index(a['rows'])
    for row in b['rows']:
        k=row['id']
        if k in prior and row.get('layer')=='본문' and headings(prior[k])!=headings(row):
            result.append(dict(id=k,field='headings',before=headings(prior[k]),after=headings(row)))
    return result

def changes(a,b):
    return '# 본문·소제목·각주 변경표\n\n'+('\n\n'.join(
        f"## {x['id']}{' · 편집 소제목' if x.get('field') else ''}\n\n이전  {js(x['before'])}\n\n이후  {js(x['after'])}" for x in diff(a,b)) or '변경 없음')+'\n'
