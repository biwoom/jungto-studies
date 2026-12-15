"""권두 S001의 검토용 사전 근거. 사전 원본과 고정판은 읽기만 한다."""
from collections import defaultdict
from functools import lru_cache
from io import BytesIO
import gzip
import json
import re
from xml.etree import ElementTree
from zipfile import ZipFile

from . import ROOT, T, NS, digest, index, lines, load, need, seed, sha, stamp, validate
from .vocabulary import columns, han, ranges

BASE = T / 'analysis/FRONT'
CATALOG = ROOT / 'glossary/TEST01/사전자료.json'
ARCHIVES = BASE / 'TEST01/dictionaries'
MARKERS = re.compile(r'(舊言|古云|舊云|又作|亦作|一作|或作|又名|亦名|一名|別名|又稱|略稱|或云|此云|譯曰|又曰|亦云|正云|梵語)$')
LIMIT = 5


def _text(element):
    # Do not join text across a missing glyph, an editorial note or alternative readings.
    return (element.text or '') + ''.join('\ufffc' + (c.tail or '') for c in element)


def _verified(path, expected):
    raw = path.read_bytes()
    need(sha(raw) == expected, '사전 해시 불일치 ' + path.name)
    return raw


@lru_cache(maxsize=1)
def _tables(ding, cedict, unihan):
    """Cache by already verified bytes, never by path or timestamp."""
    with ZipFile(BytesIO(ding)) as archive:
        xml = ElementTree.fromstring(archive.read('dingfubao.dila.tei.p5.xml/dingfubao.xml'))
    entries = {}
    for i, entry in enumerate(xml.findall('.//{*}entry'), 1):
        form = _text(entry.find('{*}form')).strip()
        senses = [(s.findtext('{*}usg', ''), _text(s.find('{*}def')))
                  for s in entry.findall('{*}sense')]
        entries['丁#' + str(i)] = (form, senses)
    del xml
    cc = {i: row.split(' ', 1)[0]
          for i, row in enumerate(gzip.decompress(cedict).decode().splitlines(), 1)
          if row.strip() and not row.startswith('#')}
    registered, defined, readings = set(), set(), {}
    with ZipFile(BytesIO(unihan)) as archive:
        for name in archive.namelist():
            if not name.endswith('.txt'):
                continue
            with archive.open(name) as stream:
                for row in stream:
                    if not row.startswith(b'U+'):
                        continue
                    code, key, value = row.split(b'\t', 2)
                    registered.add(code)
                    if key == b'kDefinition':
                        defined.add(code)
                    if key == b'kHangul':
                        readings[chr(int(code[2:], 16))] = {v.split(':')[0] for v in value.decode().split()}
    return entries, cc, registered, defined, readings


def _direct(ref, headword, entries, cc):
    # Resolve the recorded 1-based positions again. Do not replace a missing reference.
    if ref.startswith('丁#'):
        form, senses = entries[ref]
        need(form == headword, '정복보 표제 불일치 ' + ref)
        return dict(ref=ref, headword=form, senses=len(senses),
                    domains=[u for u, _ in senses if u], first_sense_excerpt=senses[0][1][:32])
    need(ref.startswith('CC#') and cc[int(ref[3:])] == headword, 'CC-CEDICT 표제 불일치 ' + ref)
    return dict(ref=ref, headword=headword)


def _reverse(word, entries):
    """One verifiable excerpt per entry. Prefer adjacent markers over incidental mentions."""
    hits = []
    for ref, (form, senses) in entries.items():
        best = None
        for no, (domain, text) in enumerate(senses, 1):
            pos = text.find(word)
            while pos >= 0:
                marker = MARKERS.search(text[:pos])
                if best is None or marker:
                    end = pos + len(word)
                    best = dict(ref=ref, headword=form, sense=no, domain=domain,
                                marker=marker[0] if marker else None, span=[pos, end],
                                excerpt=text[max(0, pos - 16):end + 16])
                if marker:
                    break
                pos = text.find(word, pos + 1)
            if best and best['marker']:
                break
        if best:
            hits.append(best)
    return sorted(hits, key=lambda item: not item['marker'])


def _homophones(word, other_forms, readings):
    """Only attest alternatives in S001. Shared modern readings do not prove identity."""
    if len(word) < 2:
        return []
    matches = []
    for other, ids in other_forms.items():
        if other == word or len(other) != len(word):
            continue
        common = [readings.get(a, set()) & readings.get(b, set()) for a, b in zip(word, other)]
        if all(common):
            matches.append(dict(surface=other, possible_reading=''.join(min(c) for c in common), tokens=ids))
    return matches


def _evidence(token, other_forms, tables):
    entries, cc, registered, defined, readings = tables
    word, headword = token['surface'], token['headword']
    refs = [_direct(ref, headword, entries, cc) for ref in token['dictionary']]
    need(bool(refs) == bool(headword), '표제·참조 불일치 ' + token['id'])
    characters = []
    warnings = []
    for c in word:
        code = f'U+{ord(c):04X}'
        present, gloss = code.encode() in registered, code.encode() in defined
        characters.append(dict(character=c, codepoint=code, in_unihan=present, kDefinition=gloss))
        if not present:
            warnings.append(c + ' · Unihan 속성 미검출')
        elif not gloss:
            warnings.append(c + ' · Unihan kDefinition 없음')
    if not refs:
        warnings.append('표제 미검출 · 문맥상 독법 확인')
    elif headword != word:
        warnings.append('이체 후보 · 저본 자형 확인')
    search = not refs and len(word) >= 2
    hits = _reverse(word, entries) if search else []
    if hits:
        warnings.append('다른 표제의 풀이 일치 · 문맥과 대구 대조')
    if any(h['marker'] for h in hits):
        warnings.append('이명·음역 가능성 · 한 글자씩 풀이하기 전 재검토')
    if any('佛名' in h['domain'] for h in hits) or any('佛名' in h.get('domains', []) for h in refs):
        warnings.append('불명(佛名) 포함 · 문맥의 인명·술어와 구별')
    homophones = _homophones(word, other_forms, readings)
    if homophones:
        warnings.append('한자음 동음 가능성 · 원문 표기와 인용 범위 확인')
    return dict(headword=headword, direct=refs, characters=characters, homophones=homophones,
                reverse_searched=search, reverse_count=len(hits), reverse=hits[:LIMIT],
                omitted=max(0, len(hits) - LIMIT), warnings=warnings)


def _validate_tokens(tokens, rows, coords):
    groups, positions, collisions = defaultdict(list), defaultdict(int), defaultdict(list)
    index(tokens)
    for t in tokens:
        k = t['segment']
        row = rows[k]
        start, end = t['span']
        text = row['original'][start:end]
        need(t['id'] == k + f'-S001-{len(groups[k])+1:03}' and t['layer'] == row['layer'] and
             positions[k] <= start < end <= len(row['original']) and text == t['text'] and
             han(text) == t['surface'] and t['physical'] == ranges(coords[k][start:end]) and
             t['source_sha256'] == sha(row['original']) and t['ko_sha256'] == sha(row['ko']),
             '원문·역문·출현 위치 불일치 ' + t['id'])
        positions[k] = end
        groups[k].append(t['surface'])
        if t['ko_candidate'] is not None:
            a, b = t['ko_candidate']
            need(0 <= a < b <= len(row['ko']) and row['ko'][a:b] == t['candidate'],
                 '한국어 후보 범위 불일치 ' + t['id'])
            collisions[k, a, b].append(t['id'])
    for k, row in rows.items():
        need(''.join(groups[k]) == han(row['original']), '원문 분절 누락 ' + k)
    return {key: ids for key, ids in collisions.items() if len(ids) > 1}


def report(n, segment=None, surface=None):
    """No new publication inputs. One optional filter per segment and attested spelling."""
    need(n in NS, '권두 편 번호 확인')
    rec = seed(n)
    rows = index(rec['rows'])
    need(segment is None or segment in rows, '해당 편의 구절이 아닙니다')
    folder = BASE / n / 'S001'
    manifest = validate(folder)
    need(manifest['unit'] == n and manifest['source'] == 'B-001' and
         manifest['edition'] == 'C01/D2' and manifest['stage'] == stamp(rec), '어휘 입력판 불일치')
    catalog = json.loads(_verified(CATALOG, manifest['dictionary_sha']))
    tokens = lines(folder / 'tokens.jsonl')
    need(len(tokens) == manifest['count'], '어휘 출현 수 불일치')
    _, coords = columns(n, rec['rows'])
    collisions = _validate_tokens(tokens, rows, coords)
    holds_file = T / 'works/FRONT' / n / 'D2-보류.json'
    holds = index(load(holds_file)) if n != '01' else {}
    need(set(holds) <= set(rows), '보류 구절 불일치')
    senses = defaultdict(list)
    for sense in lines(folder / 'senses.jsonl'):
        for token in sense['tokens']:
            senses[token].append(sense['id'])
    other_forms = defaultdict(list)
    analysis = {}
    for unit in NS:
        directory = BASE / unit / 'S001'
        other_manifest = validate(directory)
        analysis[unit] = digest(directory / 'manifest.json')
        need(other_manifest['unit'] == unit and other_manifest['dictionary_sha'] == manifest['dictionary_sha'],
             '권두 대조 어휘 자료 불일치 ' + unit)
        for t in lines(directory / 'tokens.jsonl'):
            other_forms[t['surface']].append(t['id'])

    selected = [t for t in tokens if (segment is None or t['segment'] == segment) and
                (surface is None or t['surface'] == surface)]
    need(selected, '해당 범위의 고정 어휘에 없는 표기입니다')
    tables = _tables(*(_verified(ARCHIVES / key, catalog[key]['sha256'])
                       for key in ('Ding.zip', 'cedict.gz', 'Unihan.zip')))
    examined, forms, occurrences, shared = {}, {}, [], {}
    for t in selected:
        k, word, ident = t['segment'], t['surface'], t['id']
        ko = t['ko_candidate']
        overlap = collisions.get((k, *ko)) if ko else None
        if word not in examined:
            examined[word] = _evidence(t, other_forms, tables)
        proof = examined[word]
        need(proof['headword'] == t['headword'] and
             [r['ref'] for r in proof['direct']] == t['dictionary'], '표제 근거 혼재 ' + ident)
        warnings = []
        if k in holds:
            warnings.append('같은 구절에 D2 보류 있음 · 논점 일치 여부 확인')
        if overlap:
            warnings.append('한국어 후보 범위 공유 · 합역·생략·분역·문법 기능 확인')
            shared[(k, *ko)] = dict(segment=k, span=ko, tokens=overlap)
        if t['text'] != word:
            warnings.append('분절 안의 원문 부호 확인')
        if not (segment or surface or warnings or proof['warnings']):
            continue
        forms[word] = proof
        occurrences.append(dict(id=ident, segment=k, surface=word, span=t['span'], physical=t['physical'],
                                ko_candidate=ko, ko_text=t['candidate'] if ko else None,
                                related_sense_ids=senses[ident], warnings=warnings))
    kept = {t['segment'] for t in occurrences}
    context = {k: dict(address=r['address'], layer=r['layer'], original=r['original'], ko=r['ko'],
                       original_sha256=sha(r['original']), ko_sha256=sha(r['ko']))
               for k, r in rows.items() if k in kept}
    return dict(unit=n, source=manifest['source'], edition=manifest['edition'], stage_sha256=manifest['stage'],
                analysis_manifests=analysis, dictionary_sha256=manifest['dictionary_sha'],
                dictionaries=catalog, scope=dict(segment=segment, surface=surface),
                status='검토 후보 · 어의 미확정 · 자동 채택 금지', auto_adopt=False,
                instructions='D2 선독 고정 뒤 대조한다. 사전 재인용은 원전 직접 확인과 구별한다.',
                checked=len(tokens), checked_references=sum(len(t['dictionary']) for t in selected),
                selected=len(occurrences), forms=forms, occurrences=occurrences,
                shared_ranges=list(shared.values()), segments=context,
                hold_sha256=digest(holds_file) if n != '01' else None,
                holds={k: v['D2'] for k, v in holds.items() if k in kept})
