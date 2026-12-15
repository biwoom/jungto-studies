"""내부 조사 전용. 사전 원본·고정 분절·국역을 고치지 않고 후보 위치만 돌려준다."""
import argparse
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
import gzip
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from . import ROOT, NS, index, load, need, sha
from .vocabulary import han
from .vocabulary_review import ARCHIVES, CATALOG, _text

VERSION = 'jungto-lookup-1'
MOE = 'dict_revised_2015_20260929'
MOE_DIR = ROOT/'translation/analysis/dictionaries/moe-2015_20260929'
RECEIPT = '60a45b2227fcd19ab6460fa30656c3c2bb9ddd1bde39c426ea6ec09b4d78dac9'
XLSX = 'bbbac6a820cac000cabf789d81b88338d94aa14f1d7eea6e16b495cf5c8dfa80'
PDF = '0854656a196d3f2583f1e931c3cb4f2d0d7821dacb2d6b80ee5fc9d0563b86b9'
LOCK = {
    'ding': ('Ding.zip', 'c2566776f2ee03cc2c4a9eb3b13b157bcd4c236e9267be374552c83c6c311112'),
    'cc': ('cedict.gz', '9ae19d23c0e0012c3657218236d2cad0486a46f5a4b76b23934b0a8cf4402755'),
    'unihan': ('Unihan.zip', 'f7a48b2b545acfaa77b2d607ae28747404ce02baefee16396c5d2d7a8ef34b5e'),
    'moe': (MOE+'.zip', '65a24fff76d0fbfa078541f39761bb9f302bdf7ad6bb48be4ce1052d1b49f609'),
}
# 단서가 용어의 왼쪽에 실제로 붙은 경우만 표시한다. 동의·음역의 증명이 아니다.
MARKER = re.compile(r'(舊言|古云|古譯|舊云|舊譯|新譯|又作|亦作|一作|或作|又名|亦名|一名|別名|又稱|略稱|或云|此云|譯曰|譯言|又曰|亦云|正云|梵語|音譯|異譯|略云|亦曰|具云)$')
ROUTES = ('ding_head', 'ding_def', 'cc_head', 'moe_head', 'moe_def', 'derived')
PREFIX = dict(ding='丁#', moe='MOE#', cc='CC#')
EDITIONS = dict(ding='TEI P5 · revisionDesc 2020-02-19', cc='MDBG 1.0 · 2026-12-11T09:06:54Z',
                unihan='Unicode 17.0.0')


def _pinned(path, checksum):
    raw = path.read_bytes()
    need(sha(raw) == checksum, '사전 또는 자료판 해시 불일치 '+path.name)
    return raw


def _archives(moe_dir, strict):
    catalog = load(CATALOG)
    blocks, sources, warnings = {}, {}, []
    for source, (name, checksum) in LOCK.items():
        if source == 'moe':
            base = Path(moe_dir) if moe_dir is not None else MOE_DIR
            info = dict(name='中華民國教育部《重編國語辭典修訂本》', edition='2015_20260929',
                        license='CC BY-ND 3.0 TW', reference='https://dict.revised.moe.edu.tw/',
                        download='https://language.moe.gov.tw/001/Upload/Files/site_content/M0001/respub/dict_reviseddict_download.html',
                        sha256=checksum, manual='reviseddict_10312.pdf', manual_sha256=PDF,
                        sheet='1150929辭典匯出', xlsx_sha256=XLSX, columns=['A', 'P'])
        else:
            base = ARCHIVES
            info = dict(catalog[name], edition=EDITIONS[source])
            need(info['sha256'] == checksum, '사전 대장과 고정판 불일치 '+name)
        try:
            if source == 'moe':
                _pinned(base/info['manual'], PDF)
            blocks[source] = _pinned(base/name, checksum)
            status = 'verified'
        except (OSError, ValueError) as e:
            if strict:
                raise ValueError('사전 준비 중지 · '+source+' · '+(getattr(e, 'filename', None) or name).split('/')[-1]) from e
            status = 'unavailable'
            warnings.append(source+' 원본·설명서 누락 또는 해시 불일치로 미검사')
        sources[source] = dict(info, file=name, status=status)
    need(blocks, '조회 가능한 사전 없음')
    return blocks, sources, warnings


def _sheet(raw):
    """지정판 XLSX에서 원자료의 행번호와 A/P만 읽는다. 공백과 구두는 보존한다."""
    with ZipFile(BytesIO(raw)) as z:
        body = z.read(MOE+'.xlsx')
    need(sha(body) == XLSX, '교육부 문자판 내부 파일 불일치')
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with ZipFile(BytesIO(body)) as book:
        sheet = ET.fromstring(book.read('xl/workbook.xml')).find('.//'+ns+'sheet')
        need(sheet.get('name') == '1150929辭典匯出', '교육부 시트명 확인')
        shared = []
        with book.open('xl/sharedStrings.xml') as f:
            for _, e in ET.iterparse(f):
                if e.tag == ns+'si':
                    shared.append(''.join(s.text or '' for s in e.iter(ns+'t')))
                    e.clear()
        with book.open('xl/worksheets/sheet1.xml') as f:
            n = 0
            for _, e in ET.iterparse(f):
                if e.tag != ns+'row':
                    continue
                n += 1
                need(str(n) == e.get('r'), '교육부 행 번호 확인')
                row = {}
                for c in e:
                    col = c.get('r', '').rstrip('0123456789')
                    if col not in ('A', 'P'):
                        continue
                    need(c.get('t') in ('s', 'str', None) and col not in row, '교육부 셀 형식 오류')
                    val = c.findtext(ns+'v', '')
                    row[col] = shared[int(val)] if c.get('t') == 's' else val
                if n == 1:
                    need(row == {'A': '字詞名', 'P': '釋義'}, '교육부 표제·풀이 열 불일치')
                else:
                    yield n, row.get('A',''), row.get('P','')
                e.clear()
            need(n == 163910, '교육부 자료 행 수 불일치')


@lru_cache(maxsize=1)
def _moe(raw):
    return {n: (word, [(None, definition)], []) for n, word, definition in _sheet(raw)}


@lru_cache(maxsize=1)
def _ding(raw):
    with ZipFile(BytesIO(raw)) as z:
        xml = ET.fromstring(z.read('dingfubao.dila.tei.p5.xml/dingfubao.xml'))
    entries = {}
    for n, entry in enumerate(xml.findall('.//{*}entry'), 1):
        word = _text(entry.find('{*}form'))
        senses = []
        for s in entry.findall('{*}sense'):
            need(len(s.findall('{*}def')) == 1, '정복보 TEI 풀이 수 불일치')
            senses.append((s.findtext('{*}usg',''), _text(s.find('{*}def'))))
        related = [_text(x) for x in entry.findall('.//{*}xr') if _text(x)]
        entries[n] = word, senses, related
    need(len(entries) == 31366, '정복보 TEI 표제 수 불일치')
    return entries


@lru_cache(maxsize=1)
def _cc(raw):
    return {n: (row.partition(' ')[0], (), ()) for n, row in
            enumerate(gzip.decompress(raw).decode().splitlines(), 1)
            if row.strip() and not row.startswith('#')}


@lru_cache(maxsize=1)
def _variants(raw):
    # 한 글자씩만 바꿔 별도 후보를 만든다. 간번·동음 및 유사한 모양을 동일시하지 않는다.
    result = defaultdict(list)
    with ZipFile(BytesIO(raw)) as z:
        for line in z.read('Unihan_Variants.txt').decode().splitlines():
            if line.startswith('U+'):
                code, k, values = line.split('\t')
                if k in ('kSemanticVariant', 'kZVariant'):
                    for item in values.split():
                        cp = item.split('<')[0]
                        result[chr(int(code[2:], 16))].append((k, chr(int(cp[2:], 16))))
    return result


def _related(word, variants):
    for i, c in enumerate(word):
        for key, replacement in variants.get(c, ()):
            yield word[:i]+replacement+word[i+1:], dict(kind=key, at=i, original=c, candidate=replacement)


def _heads(source, entry, n):
    word, senses, related = entry
    hit = dict(ref=PREFIX[source]+str(n), headword=word)
    if source == 'ding':
        hit.update(domains=[u for u, _ in senses if u], related=related, senses=len(senses))
    if source == 'moe':
        hit.update(cells=['A'+str(n), 'P'+str(n)])
    return hit


def _trie(queries):
    root = {}
    for word in queries:
        if len(word) < 2:
            continue
        node = root
        for c in word:
            node = node.setdefault(c, {})
        node[None] = word
    return root


def _scan(text, trie):
    """어절 경계·권점을 삭제하지 않고 모든 겹침과 포함 관계를 허용한다."""
    for i, first in enumerate(text):
        node = trie.get(first)
        if node is None:
            continue
        j = i+1
        while node and j < len(text):
            node = node.get(text[j])
            j += 1
            if node and None in node:
                yield node[None], i, j


def _matches(text, trie):
    # 한 풀이에서 같은 단어가 여러 번 나오면 표지 직후를 우선하고 동순위는 처음을 택한다.
    selected = {}
    for word, i, j in _scan(text, trie):
        m = MARKER.search(text[max(0,i-4):i])
        if word not in selected or (m and not selected[word][2]):
            selected[word] = i, j, m[0] if m else None
    return selected


def _collect(source, entries, queries, variants, out, limit):
    trie = _trie(queries)
    derived = defaultdict(list)
    for word in queries:
        for other, change in _related(word, variants):
            derived[other].append((word, change))
    def add(q, k, hit):
        result = out[q]
        result['counts'][k] += 1
        items = result[k]
        if hit.get('marker'):
            insert = next((i for i, x in enumerate(items) if not x.get('marker')), len(items))
            if insert < limit:
                items.insert(insert, hit)
                del items[limit:]
        elif len(items) < limit:
            items.append(hit)
    for n, entry in entries.items():
        headword, senses, _ = entry
        if headword in queries:
            add(headword, source+'_head', _heads(source, entry, n))
        if headword in derived:
            for q, change in derived[headword]:
                add(q, 'derived', dict(_heads(source, entry, n), source=source, **change))
        if not trie:
            continue
        for no, (domain, definition) in enumerate(senses, 1):
            for q, (i, j, marker) in _matches(definition, trie).items():
                add(q, source+'_def', dict(_heads(source, entry, n), marker=marker,
                         domain=domain, sense=no, span=[i,j]))


def _validate(words, limit):
    need(isinstance(limit, int) and 1 <= limit <= 30, '경로별 표시 수 1~30')
    if isinstance(words, str):
        words = [words]
    words = list(dict.fromkeys(words))
    need(words and all(isinstance(q, str) and 1 <= len(q) <= 256 and
         not any(c in q for c in '\x00\x1f\ufffc\t\r\n') and q.strip() for q in words), '검색어 확인')
    return words


@lru_cache(maxsize=1)
def _ding_batch(raw, words, limit):
    routes = ('ding_head', 'ding_def')
    out = {q: {**{k: [] for k in routes}, 'counts': dict.fromkeys(routes, 0)} for q in words}
    _collect('ding', _ding(raw), set(words), {}, out, limit)
    for q, result in out.items():
        if len(q) < 2:
            result['counts']['ding_def'] = None
        result['omitted'] = {k: (None if n is None else n-len(result[k])) for k,n in result['counts'].items()}
    return out


def ding_only(words, limit=5):
    """고정판 정복보 단독 일괄 검색. 매번 원본을 검증하고 동일 입력의 색인·결과를 재사용한다."""
    words = _validate(words, limit)
    name, checksum = LOCK['ding']
    raw = _pinned(ARCHIVES/name, checksum)
    return deepcopy(_ding_batch(raw, tuple(words), limit))


def lookup(words, *, moe_dir=None, limit=5, strict=True):
    """판독 전 자동 점검은 strict=True를 사용한다. 본문·이전 번역·판단은 반환하지 않는다."""
    words = _validate(words, limit)
    blocks, sources, warnings = _archives(moe_dir, strict)
    variants = _variants(blocks['unihan']) if 'unihan' in blocks else {}
    out = {q: {**{k: [] for k in ROUTES}, 'counts': dict.fromkeys(ROUTES,0)} for q in words}
    queries = set(words)
    for source, reader in [('ding', _ding), ('cc', _cc), ('moe', _moe)]:
        if source in blocks:
            entries = reader(blocks[source])
            sources[source]['entries'] = len(entries)
            _collect(source, entries, queries, variants, out, limit)
    for q, result in out.items():
        for k in ROUTES:
            source = k.split('_')[0]
            if ((k == 'derived' and 'unihan' not in blocks)
                    or (k != 'derived' and source not in blocks)
                    or (k.endswith('_def') and len(q) < 2)):
                result['counts'][k] = None
        result['omitted'] = {k: (None if n is None else n-len(result[k])) for k,n in result['counts'].items()}
    return dict(version=VERSION, auto_adopt=False, sources=sources, complete=not warnings,
                warnings=warnings, limit=limit, results=out)


def inventory():
    """공개 C01 분절 대조 전용. 번역 착수 전의 입력은 독립 원문으로 lookup을 호출한다."""
    pub = ROOT/'publication'
    manifest = json.loads(_pinned(pub/'releases/FRONT-C01-p001.json', RECEIPT))
    need(tuple(manifest['units']) == NS, '고정판 범위 불일치')

    def read(rel):
        raw = _pinned(pub/rel, manifest['files'][rel])
        return [json.loads(line) for line in raw.splitlines()]

    result = []
    for n in manifest['units']:
        src = index(read(f'data/FRONT/{n}/source/B-001/p001/segments.jsonl'))
        rows = read(f'data/FRONT/{n}/cycles/C01/D2/p001/tokens.jsonl')
        seen = defaultdict(list)
        last = defaultdict(int)
        for row in rows:
            k = row['segment']
            s, e = row['span']
            original = src[k]['original']
            need(row['source_sha256'] == sha(original) and row['layer'] == src[k]['layer']
                 and last[k] <= s < e <= len(original) and row['text'] == original[s:e]
                 and row['surface'] and row['surface'] == han(row['text'])
                 and row['id'] == k+f'-S001-{len(seen[k])+1:03}', '분절 원문 불일치 '+row['id'])
            seen[k].append(row['surface'])
            last[k] = e
        for k, source in src.items():
            need(''.join(seen[k]) == han(source['original']), '분절 누락 '+k)
        result.extend(rows)
    index(result)
    return result


def candidates(rows, *, combine=True):
    """기존 단위와 인접 2~4분절. 원문 간격, 소자 경계, 다른 전사·구절을 넘지 않는다."""
    for i, first in enumerate(rows):
        for j in range(i, min(i+(4 if combine else 1), len(rows))):
            last = rows[j]
            if j > i and (last['segment'] != first['segment'] or last['layer'] != first['layer']
                          or last['source_sha256'] != first['source_sha256']
                          or last['span'][0] != rows[j-1]['span'][1]):
                break
            parts = rows[i:j+1]
            text = ''.join(t['text'] for t in parts)
            word = ''.join(t['surface'] for t in parts)
            yield dict(segment=first['segment'], layer=first['layer'],
                       span=[first['span'][0], last['span'][1]], source_sha256=first['source_sha256'],
                       tokens=[t['id'] for t in parts], surface=word, text=text,
                       joined=j > i, original_differs=text != word)


def main(argv=None):
    p = argparse.ArgumentParser(description='내부 사전 대조 · 위치와 후보만 제시 · 뜻과 분절 미확정')
    p.add_argument('words', nargs='*', help='원문 그대로 한 개 이상. --segment와 함께 쓰면 검색할 표면형만 지정')
    p.add_argument('--segment', action='append', help='공개 C01 구절 ID. 기존 분절과 인접 2~4분절을 함께 조회')
    p.add_argument('--single', action='store_true', help='--segment 범위에서 기존 분절만 조회')
    p.add_argument('--compact-spaces', action='store_true', help='입력 공백을 없앤 검색어도 별도 조회')
    p.add_argument('--moe-dir', type=Path, help='교육부 공식 배포 ZIP·설명서가 함께 있는 폴더')
    p.add_argument('--partial', action='store_true', help='탐색 전용. 누락·해시 불일치 자료를 미검사로 구별')
    p.add_argument('--limit', type=int, default=5, help='경로별 후보 위치 표시 수 1~30')
    args = p.parse_args(argv)
    if not (args.words or args.segment) or (args.single and not args.segment):
        p.error('검색어 또는 --segment 필요. --single은 --segment에만 적용')
    queries, extra = args.words, {}
    try:
        if args.segment:
            rows = inventory()
            ids = set(args.segment)
            need(ids <= {row['segment'] for row in rows}, '해당 구절 ID 없음')
            items = [item for item in candidates(rows, combine=not args.single)
                     if item['segment'] in ids and (not queries or item['surface'] in queries)]
            found = {item['surface'] for item in items}
            need(set(queries) <= found, '해당 구절 분절에 없는 검색어 '+', '.join(sorted(set(queries)-found)))
            queries = list(dict.fromkeys(item['surface'] for item in items))
            extra.update(inventory='FRONT-C01-p001 C01/D2 S001', receipt_sha256=RECEIPT, occurrences=items)
        if args.compact_spaces:
            links = {word: ''.join(word.split()) for word in queries if any(c.isspace() for c in word)}
            extra['query_without_spaces'] = links
            queries = [*queries, *links.values()]
        result = lookup(queries, moe_dir=args.moe_dir, strict=not args.partial, limit=args.limit)
    except (OSError, ValueError) as error:
        p.error(str(error))
    print(json.dumps(dict(result, **extra), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
