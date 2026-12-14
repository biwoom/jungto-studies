// BIWOOM v1 server-side adapter. No browser, raw HTML, publication or network access.
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import { isDeepStrictEqual as equal } from 'node:util';

const schemaBytes = fs.readFileSync(new URL('./bundle.schema.json', import.meta.url));
const schema = JSON.parse(schemaBytes);
const hash = value => createHash('sha256').update(value).digest('hex');
export const contract = { version: '1.2.0-rc.1', schemaHash: hash(schemaBytes) };
const jsonl = Object.keys(schema.definitions.manifest.properties.files.properties)
  .filter(name => name.endsWith('.jsonl'));
function requireValid(ok, what) {
  if (!ok) throw new Error('BIWOOM v1 · ' + what);
}
function validators(Ajv) {
  const ajv = new Ajv({ strict: true, allErrors: false, ownProperties: true });
  ajv.addSchema(schema);
  return (name, value, location) => {
    const fn = ajv.getSchema(schema.$id + '#/definitions/' + name);
    requireValid(fn && fn(value), location + ' ' + (fn?.errors ?
      ajv.errorsText(fn.errors, { dataVar: name }) : name));
    return value;
  };
}
function keyed(list, label) {
  const map = new Map(list.map(r => [r.id, r]));
  requireValid(map.size === list.length, label + ' ID 중복');
  return map;
}
function actualFiles(root, mode) {
  const files = new Set();
  function walk(dir) {
    for (const item of fs.readdirSync(dir, {withFileTypes:true})) {
      const file = path.join(dir,item.name);
      requireValid(!item.isSymbolicLink(), '심볼릭 링크 금지');
      if (item.isDirectory()) walk(file);
      else {
        requireValid(item.isFile(), '일반 파일만 허용');
        // Finder metadata is never part of a catalog. Keep candidate directories strict.
        if (item.name === '.DS_Store' && mode !== 'candidate') continue;
        files.add(path.relative(root,file).split(path.sep).join('/'));
      }
    }
  }
  walk(root);
  return files;
}
const safeText = text => !/(?:\/Users\/|\/home\/|\/Volumes\/|\/private\/|file:\/\/|<script\b|<!--|TEST01|서명원고|감수 메모|\bBearer\s+|gh[pousr]_|sk-[\w-]{10,})/iu.test(text);
const validDay = s => !Number.isNaN(Date.parse(s)) && new Date(s).toISOString().slice(0,10) === s;
const points = text => Array.from(text);
const slice = (str, a, b) => points(str).slice(a,b).join('');
function assertSpan(text, [a,b], location) {
  requireValid(a >= 0 && a < b && b <= points(text).length, '문자 범위 ' + location);
}
function mappings(left, right, rows) {
  const used = [new Set(),new Set()];
  for (const {source,target,reason} of rows) {
    requireValid((source.length || target.length) && reason.trim(), '빈 대응');
    for (const [side,ids] of [source,target].entries()) {
      for (const id of ids) {
        requireValid((side ? right : left).has(id) && !used[side].has(id), '대응 ID ' + id);
        used[side].add(id);
      }
    }
  }
  requireValid(used[0].size === left.size && used[1].size === right.size, '대응 범위 누락');
}

// Input strings are immutable. Render each returned piece as text, never as HTML.
export function splitText(text, markers) {
  const chars = points(text), parts = [];
  let cursor=0, order=0;
  for (const marker of [...markers].sort((a,b)=>a.point.end-b.point.end || a.point.order-b.point.order)) {
    const p=marker.point;
    if (cursor !== p.end) order=0;
    requireValid(p.order === order++ && p.end > 0 && p.end <= chars.length &&
      p.text_sha256 === hash(text), '부착점·순서·본문 해시 ' + marker.id);
    if (p.start === null) requireValid(p.anchor === null, '미확정 범위 ' + marker.id);
    else {
      assertSpan(text,[p.start,p.end],marker.id);
      requireValid(slice(text,p.start,p.end) === p.anchor, '부착 어구 ' + marker.id);
    }
    if (p.end > cursor) parts.push({text:chars.slice(cursor,p.end).join('')});
    parts.push({noteId:marker.id, at:p.end, order:p.order});
    cursor=p.end;
  }
  if (cursor<chars.length) parts.push({text:chars.slice(cursor).join('')});
  return parts;
}

// The shared transcription and its legacy title never change when reviewing a translation.
const defaults = source => [{level:2,text:source.title,offset:0}];
function validateTitles(source,row,manifest) {
  if (!row.headings) return;
  requireValid(source?.layer==='본문' &&
    !(manifest.cycle==='C01' && ['D1','D2'].includes(manifest.stage)), '소제목 대상 '+row.id);
  const letters=points(row.ko);
  let last=0;
  for (const [i,h] of row.headings.entries()) {
    requireValid(h.text.trim()===h.text && !/[\[\]<>*_\x60\\\p{Cc}\p{Cf}\p{Zl}\p{Zp}]|^#| #+$|(?:https?|file):\/\//iu.test(h.text),'소제목 평문 '+row.id);
    requireValid((i || (h.level===2 && !h.offset)) && h.offset>=last && h.offset<letters.length &&
      (!h.offset || (letters[h.offset-1]==='\n' && letters[h.offset-2]==='\n' && !/\s/u.test(letters[h.offset]))),
      '소제목 문단 시작 '+row.id);
    last=h.offset;
  }
}

// Source IDs continue to identify passages. Extra anchors are scoped to the selected edition.
export function outline(view) {
  const toc=[],paragraphs=[];
  for (const segment of view.body) {
    const {source,role,translations}=segment;
    const main=translations[0];
    const titles=(main?.headings??defaults(source)).map((h,index)=>({
      ...h,id:source.id+(index?'-h'+(index+1):''),segment:source.id,
    }));
    if (role==='main') toc.push(...titles);
    const parts=[];
    const additional=titles.slice(1);
    let offset=0;
    for (const tr of translations) {
      for (const piece of tr.parts) {
        if (piece.noteId) { parts.push(piece); continue; }
        const letters=points(piece.text);
        const stop=offset+letters.length;
        let at=0;
        while (additional.length && additional[0].offset<stop) {
          const heading=additional.shift(),next=heading.offset-offset;
          if (next>at) parts.push({text:letters.slice(at,next).join('')});
          parts.push({heading});
          at=next;
        }
        if (at<letters.length) parts.push({text:letters.slice(at).join('')});
        offset=stop;
      }
    }
    requireValid(!additional.length,'소제목 위치 '+source.id);
    paragraphs.push({id:source.id,title:titles[0].text,headings:titles,parts});
  }
  return {toc,paragraphs};
}

function checkTitleLog(v,prior) {
  const parent=keyed(prior.translation,'이전 판'),src=keyed(v.source,'전사');
  const recorded=keyed(v.changes.filter(c=>c.field==='headings'),'소제목 변경');
  for (const row of v.translation) {
    const original=src.get(row.id);
    if (original?.layer!=='본문') continue;
    const before=parent.get(row.id)?.headings??defaults(original);
    const after=row.headings??defaults(original);
    if (equal(before,after)) continue;
    const log=recorded.get(row.id);
    requireValid(log && equal(log.before,before) && equal(log.after,after),'소제목 변경 기록 '+row.id);
    recorded.delete(row.id);
    if (v.manifest.stage==='D4') {
      const approved = i => v.decisions.some(d=>d.target===row.id && d.heading_index===i &&
        ['전면수용','부분수용'].includes(d.decision));
      requireValid(before.length===after.length && before.every((h,i)=>
        h.level===after[i].level && (h.text===after[i].text || approved(i)) &&
        (h.offset===after[i].offset || approved(undefined))),'협의 외 소제목 변경 '+row.id);
    }
  }
  requireValid(!recorded.size,'근거 없는 소제목 변경');
}

function checkView(v) {
  const src=keyed(v.source,'전사'), ko=keyed(v.translation,'역문'), notes=keyed(v.notes,'각주');
  const {unit,cycle,stage}=v.manifest;
  requireValid(v.metadata.unit===unit && v.checks.rows===ko.size && v.checks.notes===notes.size, '편·구절·주석 집계');
  requireValid(src.size > 0 && [...src.keys()].every(k=>k.startsWith('FRONT-'+unit+'-')), '다른 편 구절');
  mappings(src,ko,v.alignments);
  if (v.alignments.every(a=>a.source.length===1 && equal(a.source,a.target))) {
    requireValid(equal([...src.keys()],[...ko.keys()]), '구절 순서');
  }
  for (const r of src.values()) {
    requireValid(r.parent ? src.has(r.parent) && !src.get(r.parent).parent &&
      r.anchor && Number.isInteger(r.offset) : r.offset===undefined && r.anchor===undefined, '소자 귀속 '+r.id);
  }
  const attached=new Map([...ko.keys()].map(k=>[k,[]]));
  for (const a of notes.values()) {
    requireValid(src.has(a.segment),'원문 대상 '+a.id);
    if (src.has(a.id)) {
      const p=src.get(a.id);
      requireValid(a.id===a.segment && p.parent && a.points.length===1 && a.points[0].segment===p.parent &&
        ko.get(a.id)?.ko===a.body,'원서주 중복·탈락 '+a.id);
    }
    for (const p of a.points) {
      requireValid(attached.has(p.segment) && !notes.has(p.segment),'역문 부착 대상 '+a.id);
      attached.get(p.segment).push({id:a.id,point:p});
    }
  }
  for (const row of src.values()) {
    if (!row.parent || v.manifest.source!=='B-001') continue;
    if (['02','04'].includes(unit)) {
      const standAlone=['FRONT-02-P01','FRONT-02-P46'].includes(row.id);
      requireValid(notes.has(row.id)!==standAlone,'소자 표시·원서주 누락 '+row.id);
    }
  }
  const pieces=new Map();
  for (const r of ko.values()) {
    requireValid(r.ko.trim() && hash(r.ko)===r.sha256,'역문 해시 '+r.id);
    validateTitles(src.get(r.id),r,v.manifest);
    if (r.headings) requireValid(v.alignments.some(a=>a.source.length===1 && a.target.length===1 &&
      a.source[0]===r.id && a.target[0]===r.id),'소제목 일대일 대응 '+r.id);
    pieces.set(r.id,splitText(r.ko,attached.get(r.id)));
  }
  const tokens=keyed(v.tokens,'출현');
  const cursors=new Map();
  for (const t of tokens.values()) {
    const orig=src.get(t.segment);
    requireValid(orig && orig.layer===t.layer && hash(orig.original)===t.source_sha256,'출현 출처 '+t.id);
    assertSpan(orig.original,t.span,t.id);
    requireValid(slice(orig.original,...t.span)===t.text && (cursors.get(t.segment)??0)<=t.span[0] &&
      t.physical.every(([,a,b])=>a<b),'출현 좌표 '+t.id);
    cursors.set(t.segment,t.span[1]);
  }
  for (const r of [...v.senses,...v.uses]) {
    requireValid(r.tokens.every(id=>tokens.get(id)?.segment===r.segment),'어휘 참조 '+r.segment);
    if (cycle==='C01' && r.stage===stage) {
      for (const span of r.ko_spans) assertSpan(ko.get(r.segment).ko,span,r.segment);
    }
  }
  for (const r of v.variants) requireValid(src.has(r.segment),'이문 대상 '+r.segment);
  for (const c of v.changes) {
    requireValid((c.field==='headings')===(Array.isArray(c.before) && Array.isArray(c.after)) &&
      Array.isArray(c.before)===Array.isArray(c.after),'소제목 변경 종류');
  }
  const proposals=keyed(v.reviews,'검토'), dispositions=keyed(v.decisions,'처분');
  requireValid(proposals.size===dispositions.size,'검토·처분 수');
  for (const d of dispositions.values()) {
    requireValid(proposals.get(d.id)?.target===d.target && (ko.has(d.target)||notes.has(d.target)), '처분 연결 '+d.id);
    requireValid(proposals.get(d.id).heading_index===d.heading_index,'소제목 처분 불일치');
    if (d.heading_index!==undefined) {
      requireValid(src.get(d.target)?.layer==='본문' && d.heading_index<(ko.get(d.target)?.headings?.length??1),'소제목 처분 순번');
    }
    if (d.decision==='부분수용') requireValid(d.accepted && d.excluded,'부분수용 범위');
    if (d.decision==='판단보류') requireValid(d.reopen && d.impact,'보류 근거');
  }
  // Keep all 203 IDs accessible. Do not render an original note as a second translated paragraph.
  v.segments=v.source.map(s=>{
    const linked=v.alignments.find(a=>a.source.includes(s.id));
    return {source:s,role:notes.has(s.id)?'note':s.parent?'inline':'main',
      alignment:linked,translations:linked.target.map(id=>({...ko.get(id),parts:pieces.get(id)}))};
  });
  v.body=v.segments.filter(x=>x.role!=='note');
  return v;
}

export function compareVersions(a,b,mapping) {
  requireValid(a.manifest.unit===b.manifest.unit,'서로 다른 문헌');
  const left=new Map(a.segments.map(x=>[x.source.id,x]));
  const right=new Map(b.segments.map(x=>[x.source.id,x]));
  if (!mapping) {
    requireValid(a.manifest.source===b.manifest.source && equal([...left.keys()],[...right.keys()]),'신구 ID 대응표 필요');
    mapping=[...left.keys()].map(id=>({source:[id],target:[id],relation:'일대일',reason:'같은 전사판의 구절 ID'}));
  }
  mappings(left,right,mapping);
  return mapping.map(row=>({...row,left:row.source.map(k=>left.get(k)),right:row.target.map(k=>right.get(k))}));
}

/** Explicitly opt into exactly one non-public purpose. No production publishing API. */
export function openBundle(directory,{mode,Ajv,catalogHash,asOf}={}) {
  requireValid(['simulation','preview','candidate'].includes(mode),'mode를 명시하세요. 공개 빌드 입력 금지');
  const check=validators(Ajv??createRequire(import.meta.url)('ajv'));
  const root=path.resolve(directory);
  requireValid(!fs.lstatSync(root).isSymbolicLink(),'루트 링크');
  const physical=actualFiles(root,mode);
  requireValid(physical.delete('catalog.json'),'목록 없음');
  const raw=fs.readFileSync(path.join(root,'catalog.json'));
  if (catalogHash) requireValid(hash(raw)===catalogHash,'목록 해시 불일치');
  const utf8=buf=>new TextDecoder('utf-8',{fatal:true}).decode(buf);
  const latest=check('catalog',JSON.parse(utf8(raw)),'catalog.json');
  requireValid(safeText(utf8(raw)) && physical.size===Object.keys(latest.files).length,'목록 외 파일 또는 비공개 정보');
  const cache=new Map();
  for (const [file,meta] of Object.entries(latest.files)) {
    requireValid(physical.has(file) && /^[a-zA-Z0-9_./-]+$/.test(file) && !file.includes('..'), '목록 경로 '+file);
    const buf=fs.readFileSync(path.join(root,file));
    requireValid(buf.length===meta.bytes && hash(buf)===meta.sha256,'파일 크기·해시 '+file);
    const text=utf8(buf);
    requireValid(safeText(text),'비공개 정보 '+file);
    cache.set(file,text);
  }
  let cat=latest;
  const allowed=new Set();
  const take=(file,name,rows=false)=>{
    requireValid(cache.has(file) && Object.hasOwn(cat.files,file), '참조 파일 누락 '+file);
    allowed.add(file);
    const text=cache.get(file);
    const parse=(s,i)=>check(name,JSON.parse(s),file+':'+i);
    if (!rows) return parse(text,1);
    const arr=text.split(/\r?\n/);
    if (!arr.at(-1)) arr.pop();
    return arr.map((s,i)=>parse(s,i+1));
  };
  for (const special of latest.special) {
    requireValid(validDay(special.date) && /^editions\/\d{4}\/\d{2,}\/manifest\.json$/.test(special.manifest),'특별 발행 주소');
    const past=take(special.manifest,'catalog');
    requireValid(past.as_of===special.date && Object.entries(past.files).every(([f,m])=>equal(latest.files[f],m)),'특별 발행 해시');
    if (asOf===special.date) cat=past;
  }
  requireValid(!asOf || cat.as_of===asOf,'지정된 특별 발행일 없음');
  const fields=take('schema/v1/fields.json','fields');
  requireValid(equal(Object.keys(fields.files).sort(),[...jsonl].sort()),'파일 사전');
  for (const file of [...jsonl,'segments.jsonl']) {
    const columns=file==='segments.jsonl'?fields.source:fields.files[file];
    const def=schema.definitions[file.split('.')[0]];
    // v1/fields.json is the immutable 1.0 base dictionary shared by historical catalogs.
    const extension={translation:'headings',changes:'field',reviews:'heading_index',decisions:'heading_index'};
    const extra=extension[file.split('.')[0]];
    requireValid(equal(columns.split(' ').sort(),Object.keys(def.properties).filter(k=>k!==extra).sort()),'필드 사전 '+file);
  }
  const views=new Map();
  for (const [n,u] of Object.entries(cat.units)) {
    const byKey=new Map();
    views.set(n,byKey);
    const stages=new Map();
    for (const [key,dir] of Object.entries(u.versions)) {
      const [cycle,stage,number]=key.split('/');
      const where=stage.startsWith('R')?'releases/'+stage+'/'+number:'cycles/'+key;
      requireValid(dir==='FRONT/'+n+'/'+where,'판 경로 '+key);
      const m=take(dir+'/manifest.json','manifest');
      if (m.cycle==='C01' && ['D1','D2'].includes(m.stage))
        requireValid(m.rule==='0.5','권두 최초 두 단계의 운영 규칙을 보존하세요');
      requireValid(m.schema===cat.schema && m.rights===cat.rights && m.unit===n && m.mode===mode &&
        m.cycle===cycle && m.stage===stage && m.number===number && m.citation===dir && validDay(m.date),'판 식별·용도 '+key);
      if (mode==='simulation') requireValid(m.warning.includes('모의') && m.rights.includes('모의'),'모의 표시');
      const asset=m.assets;
      requireValid(asset.source==='FRONT/'+n+'/source/'+m.source+'/p001/segments.jsonl' &&
        asset.metadata.startsWith('FRONT/'+n+'/metadata/') && /\/M\d{3,}\/metadata\.json$/.test(asset.metadata) &&
        /^glossary\/G\d{3,}\/glossary\.json$/.test(asset.glossary),'공통 자산 '+key);
      const v={key,manifest:m,source:take(asset.source,'segments',true),metadata:take(asset.metadata,'metadata'),
        glossary:take(asset.glossary,'glossary')};
      if (asset.crosswalk) v.crosswalk=take(asset.crosswalk,'crosswalk',true);
      for (const [file,sha] of Object.entries(m.files)) {
        const k=dir+'/'+file;
        requireValid(cat.files[k]?.sha256===sha,'판 해시 '+k);
        allowed.add(k);
        if (file!=='README.md') v[file.split('.')[0]]=take(k,file.split('.')[0],file.endsWith('.jsonl'));
      }
      byKey.set(key,checkView(v));
      const group=cycle+'/'+stage;
      if (!stages.has(group)) stages.set(group,[]);
      stages.get(group).push(v);
    }
    requireValid(byKey.has(u.default),'기본판 '+n);
    for (const [group,revisions] of stages) {
      const [cycle,stage]=group.split('/');
      const i=Number(cycle.slice(1));
      const seq=['D1','D2','D3','D4','D5','R'+i];
      const j=seq.indexOf(stage);
      requireValid(i>0 && j>=0 && stages.has(cycle+'/D1') && stages.has(cycle+'/D2'),'D1·D2 공동 제공 또는 주기 누락');
      const parent=j?stages.get(cycle+'/'+seq[j-1]):i>1?stages.get('C'+String(i-1).padStart(2,'0')+'/R'+(i-1)):null;
      revisions.sort((a,b)=>a.manifest.number.localeCompare(b.manifest.number));
      for (const [pos,v] of revisions.entries()) {
        const m=v.manifest;
        requireValid(m.number==='p'+String(pos+1).padStart(3,'0') && m.stamp===revisions[0].manifest.stamp,'공개판 번호·내용 '+group);
        if (pos>0) requireValid(['translation','notes','source'].every(f=>equal(v[f],revisions[0][f])) && m.correction.trim(),'공개 정정판 내용 또는 사유 '+group);
        if (j||i>1) {
          const prior=parent?.find(p=>p.manifest.stamp===m.parent);
          requireValid(prior && prior.manifest.date<=m.date,'부모판 또는 순서 '+group);
          if (stage==='D2' && pos===0) requireValid(prior.manifest.date===m.date,'D1·D2 공동 발행일');
          if (j>=2) checkTitleLog(v,prior);
          if (stage==='D4') {
            const changed = new Set(v.changes.filter(c=>!c.field && !equal(c.before,c.after)).map(c=>c.id));
            const accepted = new Set(v.decisions.filter(d=>d.heading_index===undefined && ['전면수용','부분수용'].includes(d.decision)).map(d=>d.target));
            for (const id of changed) {
              const note=v.notes.find(a=>a.id===id);
              const prev=prior.notes.find(a=>a.id===id);
              requireValid(accepted.has(id) || (note && prev && note.body===prev.body &&
                note.points.some(p=>accepted.has(p.segment))),'협의 외 변경 '+id);
            }
          }
          if (stage.startsWith('R')) requireValid(equal(v.translation,prior.translation) &&
            equal(v.notes,prior.notes) && equal(v.source,prior.source),'D5와 완료판 불일치');
        }
      }
    }
  }
  requireValid(Object.keys(cat.files).every(k=>allowed.has(k)),'허용 범위 밖 자료');
  return {catalog:cat,catalogHash:hash(raw),mode,units:[...views.keys()],get(unit,key) {
    const v=views.get(unit)?.get(key??cat.units[unit]?.default);
    requireValid(v,'문헌 또는 판 없음');
    return v;
  }};
}
