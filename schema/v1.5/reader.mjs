// BIWOOM v1 server-side adapter. No browser, raw HTML, publication or network access.
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import { isDeepStrictEqual as equal } from 'node:util';

const schemaBytes = fs.readFileSync(new URL('./bundle.schema.json', import.meta.url));
const schema = JSON.parse(schemaBytes);
const hash = value => createHash('sha256').update(value).digest('hex');
export const contract = { version: '1.5.0', schemaHash: hash(schemaBytes) };
// FRONT-C01-p001에 실제로 발행된 열 판만 기존 공동 공개의 예외다.
const historic = {
  "01": [
    "9b7abb45a5f69482dd5b80221ef8ac1eb476dccf8e3fa6858c21b7e6c23f2622",
    "0870503f2af678bb0ae64e72513b1677b21b4b59eb52d7431b8341466abe91b8"
  ],
  "02": [
    "c0483104ae2cda75b09ecff29ba8f6e7b105ac28e7edd56f3b2dedb4375f60ed",
    "3e6ed2e91248c06d3ac765ca5855fb46af058ed0be45ff286233e5e71ba86f07"
  ],
  "03": [
    "b7733c487c3a029dd43be8b2a0c0ec6c6574f2b64d9fbdf9cecc80a0548359c4",
    "a6b48b673429f2359be1296ac71b0d57eb1333e1996734c701073e84db71ec6d"
  ],
  "04": [
    "943c7746a5f64df6a6a2a2259b7a8db4025f12142709613e045e331eb95c3bc9",
    "525441962a8128d9ba906d8ee08c241febcbd133d49f88062d461d04d22f1ff2"
  ],
  "05": [
    "d5910f2d24658b7bbf0737f5c4bff8db9721495cf7fd5b1ba7907954ad7c142e",
    "a9285de529bd362f64dd636bca72663ee5b1694de8e266b268d522bca57357d9"
  ]
};
const frozenManifests = {
  "01": [
    "737dbf39c15fd877996ce634186174e49acf9eed5a6913289f4c9f05c8da255e",
    "76d913102d67e57d1b29fc7a3aae7ea11b5e52668f329dbbea43ac3d10900e05"
  ],
  "02": [
    "ba8ef6c789f48e17b47c8649be9b687587706c688314aea463f604cf1cf05bae",
    "a5aa21f31f65684536a673f0951bc551d91bc7d717b001367f51681e23e04974"
  ],
  "03": [
    "78ee1ae6ef440f79def99367a9fabdb059f756816609f28595b0eb58c76dc4c1",
    "b506024f26e332bcacce2b343959e0f04b47104423769ec2925c17981f4934e3"
  ],
  "04": [
    "7c161176ed4b228a8204c65e59617eb46705e5647b763a59b491b3f19f57a943",
    "7ac11e808fceadeba8d17e72141f508318ca52b834cb75beb7f30e53ba9d7e2d"
  ],
  "05": [
    "f811b59ba8f70650ca700d4679dd625cadef364ea2f556de9d756b82c8c41328",
    "a96e6d7b46f3155aea0fc341ac83332c3e21478035d786a524bd67f7d296da46"
  ]
};
export function latestResearch(keys) {
  const rank = key => {
    const match = /^C([0-9]{2,})\/(D[1-5]|R[1-9][0-9]*)\/p([0-9]{3,})$/.exec(key);
    requireValid(match && Number(match[1])>0 && Number(match[3])>0,'연구본 키 '+key);
    return [Number(match[1]), match[2][0]==='R'?6:Number(match[2][1]), Number(match[3])];
  };
  return [...keys].sort((a,b)=>{
    const x=rank(a),y=rank(b);
    return x[0]-y[0] || x[1]-y[1] || x[2]-y[2];
  }).at(-1);
}
const jsonl = Object.keys(schema.definitions.manifest.properties.files.properties)
  .filter(name => name.endsWith('.jsonl'));
function requireValid(ok, what) {
  if (!ok) throw new Error('BIWOOM v1 · ' + what);
}
function validators(Ajv) {
  const ajv = new Ajv({ strict: true, allErrors: false, ownProperties: true });
  ajv.addSchema(schema);
  return (name, value, location) => {
    requireValid(allowedText(JSON.stringify(value)), '비공개 정보 ' + location);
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
// A published rule number never certifies a private review or a model-use approval.
// Reject known private artefacts in free text too, including decoded JSON escapes.
const internal = /(?:translation[\\/](?:execution|runs|independent|human|reviews)[\\/]|(?:독법|착수확인|추가승인|요청|회신|응답)\.json\b|\b(?:request_sha256|runtime_sha256|approval_sha256|approval_id|confirmed_at|question_id|response_id|session_id|conversation_id|raw_prompt|raw_response|execution_log|launch_id|preflight_id|model_approval|additional_model_approval|start_confirmation)\b|\b(?:evidence|grant)\b\s*["\x27\\]*\s*[:=]|\bscope\s*[:=])/iu;
const allowedText = text => safeText(text) && !internal.test(text) &&
  !/(?:\/(?:tmp|var\/folders)\/|[A-Z]:\\\\|\\(?:Users|AppData)\\|(?:^|\W)\.env\b|[a-z0-9.+_-]+@[a-z0-9.-]+\.[a-z]{2,}|승인 회신|서명 원본|개인 메모|대화 원문)/iu.test(text);
const validDay = s => /^(?!0000)\d{4}-\d{2}-\d{2}$/.test(s) &&
  !Number.isNaN(Date.parse(s)) && new Date(s).toISOString().slice(0,10) === s;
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

// D3 is a review of D2. Only D4-C and R can become public editions.
// The catalog and pinned receipt bind these public attestations. Private
// signatures, conversations and unissued manuscripts stay with the publisher.
const ten=m=>m.rule==='0.10';
const reviewSteps=['D3-A','D3-B','D3-C','D4-A','D4-B','D4-C','D5-A','D5-B','D5-C'];
function verifyScope(v,files) {
  const m=v.manifest, proof=m.review;
  if (!ten(m)) {
    requireValid(!proof && m.parent!==null && !('history' in v.checks || 'models' in v.checks),'구판 절차 변경 금지');
    return;
  }
  const end=m.stage==='D4'?6:9, final=end===9;
  const title=final?'역경완료-'+m.stage.slice(1)+'차본':'인간 1차 전편 감수';
  requireValid((!final || m.stage==='R'+Number(m.cycle.slice(1))) && m.label===title && proof &&
    proof.basis===reviewSteps[end-1] && proof.steps.length===end,'신규 절차의 발행 단계 또는 협의 증빙 '+v.key);
  const seen=new Set();
  for (const [i,step] of proof.steps.entries()) {
    requireValid(step.stage===reviewSteps[i] && validDay(step.date) && step.date<=m.date &&
      (!i || proof.steps[i-1].date<=step.date) && !seen.has(step.sha256),'완료 범위·순서·날짜·증빙 '+v.key);
    seen.add(step.sha256);
  }
  // D4-C closes D4. R is separately closed after D5-C, possibly on another day.
  const last=proof.steps.at(-1).date;
  requireValid(validDay(m.closed) && m.closed<=m.date && (final ? last<=m.closed : last===m.closed),
    '협의 완료일·마감일·발행일 순서 '+v.key);
  requireValid(proof.content.translation===m.files['translation.jsonl'] &&
    proof.content.notes===m.files['notes.jsonl'] && proof.content.source===files[m.assets.source].sha256,
    proof.basis+' 원문·역문·소제목·각주 불일치');
  requireValid(!v.reviews.length && !v.decisions.length && !v.runs.length &&
    Array.isArray(v.checks.history),'내부 기록 대신 공개 감수이력만 허용');
  const src=keyed(v.source,'원문'), tr=keyed(v.translation,'역문'), notes=keyed(v.notes,'각주');
  const history=keyed(v.checks.history,'공개 감수이력');
  for (const item of history.values()) {
    const k=item.segment, has=key=>Object.hasOwn(item,key);
    requireValid(src.has(k) && (final || item.stage!=='D5'),'감수이력 대상 '+item.id);
    if (has('note')) requireValid(notes.get(item.note)?.segment===k,'감수이력 각주 '+item.id);
    if (has('heading_index')) requireValid(src.get(k).layer==='본문' &&
      item.heading_index<(tr.get(k).headings?.length??1),'감수이력 소제목 '+item.id);
    requireValid(has('before')===has('after') && has('alternative')===has('reference'),'전후 문안·이설 근거 '+item.id);
    if (has('alternative')) {
      requireValid(has('decision'),'이설의 인간 판정 누락 '+item.id);
      requireValid(has('note'),'이설의 각주 ID 누락 '+item.id);
      requireValid(['역주','교감주'].includes(notes.get(item.note).kind),'이설은 역주·교감주에 연결 '+item.id);
    }
    if (has('decision')) {
      requireValid(['D4','D5'].includes(item.stage) && has('reason'),'인간 최종 판정 근거 '+item.id);
      if (item.decision==='제3안 채택') requireValid(has('applied'),'제3안 채택 문안');
      if (item.decision==='판단보류') requireValid(has('reopen'),'보류 재개 조건');
    } else requireValid(!['reason','reopen','applied'].some(has),'처분 없는 결정 근거');
    const partial=['accepted','excluded','unresolved'];
    if (item.decision==='부분수용') {
      requireValid(partial.every(has),'부분수용 수용·기각·미결 범위 누락');
      const scopes=partial.map(k=>item[k].replace(/\s/gu,''));
      requireValid(new Set(scopes).size===3 && !scopes.slice(0,2).includes('없음') &&
        scopes.every(s=>!/^(-|…|\.\.\.|todo|미작성|미검토|입력필요)$/iu.test(s)),'부분수용 범위 구분');
    } else requireValid(!partial.some(has),'부분수용 외 범위 기재');
  }
  for (const row of v.checks.models??[]) {
    requireValid((final || !row.role.startsWith('D5')) &&
      !/[\x00-\x1f<>{}@]|https?:/iu.test(row.model+row.version),'감수 모델 범위');
  }
}

// Public changes are a direct comparison of actual public texts.
// No comparison is made against an invisible predecessor.
function publicDelta(prior,v) {
  if (!prior || !equal(prior.source,v.source)) return [];
  const contents=view=>{
    const map=new Map(view.translation.map(r=>[r.id,r.ko]));
    for (const n of view.notes) map.set(n.id,{body:n.body,kind:n.kind,points:n.points});
    return map;
  };
  const a=contents(prior), b=contents(v), delta=[];
  for (const id of [...new Set([...a.keys(),...b.keys()])].sort()) {
    if (!equal(a.get(id),b.get(id))) delta.push({id,before:a.get(id)??null,after:b.get(id)??null});
  }
  const old=keyed(prior.translation,'선행판');
  for (const [i,row] of v.translation.entries()) {
    const source=v.source[i];
    if (source.layer!=='본문') continue;
    const before=old.get(row.id).headings??defaults(source), after=row.headings??defaults(source);
    if (!equal(before,after)) delta.push({id:row.id,field:'headings',before,after});
  }
  return delta;
}

function verifyTenGroup(group,revisions,stages,byKey) {
  const [cycle,stage]=group.split('/'), i=Number(cycle.slice(1));
  requireValid(Number.isSafeInteger(i) && i>0 && cycle==='C'+String(i).padStart(2,'0') &&
    (stage==='D4' || stage==='R'+i) && revisions.every(v=>ten(v.manifest)),'허용되지 않은 단계·주기 '+group);
  const old=cycle==='C01' && stages.has('C01/D2');
  requireValid(!stages.has(cycle+'/D3') && !stages.has(cycle+'/D5') &&
    (old || (!stages.has(cycle+'/D1') && !stages.has(cycle+'/D2'))),'같은 주기에 다른 절차 혼입');
  const prevCycle='C'+String(i-1).padStart(2,'0')+'/R'+(i-1);
  requireValid(i===1 || stages.has(prevCycle),'직전 주기 완료판 누락');
  const parent=stage!=='D4' && stages.has(cycle+'/D4')? cycle+'/D4' : old?'C01/D2':i>1?prevCycle:null;
  revisions.sort((a,b)=>Number(a.manifest.number.slice(1))-Number(b.manifest.number.slice(1)));
  for (const [pos,v] of revisions.entries()) {
    const m=v.manifest, first=revisions[0], link=m.review.previous;
    requireValid(m.number==='p'+String(pos+1).padStart(3,'0'),'공개판 번호 '+group);
    const prior=link && byKey.get(link);
    if (pos) {
      requireValid(link===revisions[pos-1].key && m.stamp===first.manifest.stamp && m.correction.trim() &&
        m.closed===first.manifest.closed &&
        equal(m.review.steps,first.manifest.review.steps) && equal(m.review.content,first.manifest.review.content) &&
        ['translation','notes','source'].every(f=>equal(v[f],first[f])),'정정판 범위 '+group);
    } else if (parent) {
      requireValid(prior && link.startsWith(parent+'/') && !m.correction,'직전 공개판 '+group);
      // Never rewrite the historic link if a display correction was issued later.
      requireValid(stages.get(parent).every(p=>p.manifest.date>=m.date ||
        Number(p.manifest.number.slice(1))<=Number(prior.manifest.number.slice(1))),'직전 공개 번호 '+group);
      if (parent===cycle+'/D4') requireValid(ten(prior.manifest) &&
        equal(m.review.steps.slice(0,3),prior.manifest.review.steps.slice(0,3)),'D3 교차검토 인계');
    } else requireValid(link===null && !m.correction,'첫 발행 선행판 '+group);
    requireValid((prior?.manifest.stamp??null)===m.parent &&
      (!prior || prior.manifest.date<=m.date),'공개 선행판 해시·날짜 '+group);
    requireValid(equal(publicDelta(prior,v),v.changes),'공개판 직접 차이 '+group);
  }
}

function checkView(v) {
  const src=keyed(v.source,'전사'), ko=keyed(v.translation,'역문'), notes=keyed(v.notes,'각주');
  const {unit,cycle,stage}=v.manifest;
  requireValid(v.metadata.unit===unit && v.checks.rows===ko.size && v.checks.notes===notes.size, '편·구절·주석 집계');
  const work=v.manifest.review?.work??'FRONT-'+unit;
  requireValid(src.size > 0 && [...src.keys()].every(k=>k.startsWith(work+'-')), '다른 편 구절');
  mappings(src,ko,v.alignments);
  // The optional crosswalk between transcriptions is separate from this same-edition mapping.
  requireValid(v.alignments.every(a=>a.source.length===1 && equal(a.source,a.target)), '동일 구절 ID 일대일 대응');
  requireValid(equal([...src.keys()],[...ko.keys()]), '구절 순서');
  requireValid(Object.keys(v.checks.missing).every(name=>jsonl.includes(name)), '검사표의 비공개 항목');
  for (const r of v.runs) {
    const validStage=stage==='D4' ? ['A','B','D4'].includes(r.stage)
      : ['D1','D2','D3','D5'].includes(stage) && r.stage===stage;
    requireValid(validStage && Object.values(r).every(value=>value.trim() && !/[\x00-\x1f{}<>"\\]|\b(?:scope|evidence|grant)\b/iu.test(value)),
      '모델 공개 정보의 단계 또는 형식');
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
    if (!row.parent || v.manifest.source!=='B-001' || work!=='FRONT-'+unit) continue;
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
  if (a.manifest.source===b.manifest.source) {
    requireValid(equal(a.source,b.source) && (!mapping || mapping.every(row=>
      row.source.length===1 && equal(row.source,row.target))), '동일 전사판의 원문·구절 대응 불일치');
  }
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
  requireValid(allowedText(utf8(raw)) && physical.size===Object.keys(latest.files).length,'목록 외 파일 또는 비공개 정보');
  const cache=new Map();
  for (const [file,meta] of Object.entries(latest.files)) {
    requireValid(physical.has(file) && /^[a-zA-Z0-9_./-]+$/.test(file) && !file.includes('..'), '목록 경로 '+file);
    const buf=fs.readFileSync(path.join(root,file));
    requireValid(buf.length===meta.bytes && hash(buf)===meta.sha256,'파일 크기·해시 '+file);
    const text=utf8(buf);
    requireValid(allowedText(text),'비공개 정보 '+file);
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
      const m=take(dir+'/manifest.json','manifest');
      const work=m.review?.work??'FRONT-'+n;
      const prefix=(work==='FRONT-'+n?'FRONT':work)+'/'+n+'/';
      requireValid(dir===prefix+where && (!work.startsWith('FRONT') || work==='FRONT-'+n),'판 경로 '+key);
      if (ten(m) && mode==='candidate' && historic[n]) {
        requireValid(work==='FRONT-'+n && ['D1','D2'].every(s=>u.versions['C01/'+s+'/p001']),
          '기발행 권두 시범본 보존 '+n);
      }
      if (m.cycle==='C01' && ['D1','D2'].includes(m.stage))
        requireValid(m.rule==='0.5' && historic[n]?.[m.stage==='D1'?0:1]===m.stamp,'권두 최초 두 단계의 운영 규칙과 인계 해시를 보존하세요');
      const pilot=cycle==='C01' && ['D1','D2'].includes(stage) && mode==='candidate' && number==='p001';
      if (pilot) requireValid(!!frozenManifests[n] &&
        cat.files[dir+'/manifest.json']?.sha256===frozenManifests[n][stage==='D1'?0:1],'권두 최초 명세 해시');
      if (!ten(m) && cycle==='C01' && !['D1','D2'].includes(stage) && mode!=='simulation')
        requireValid(['0.6','0.7','0.8','0.9'].includes(m.rule),'권두 후속판 운영 규칙');
      if (!ten(m) && m.cycle!=='C01') requireValid(['0.7','0.8','0.9'].includes(m.rule),'신규 주기 운영 규칙');
      if (m.stage==='D2' && ['0.7','0.8','0.9'].includes(m.rule)) requireValid(m.label==='동일 계열 AI 재검토본','D2 연구본 표기');
      requireValid(m.schema===cat.schema && m.rights===cat.rights && m.unit===n && m.mode===mode &&
        m.cycle===cycle && m.stage===stage && m.number===number && m.citation===dir && validDay(m.date),'판 식별·용도 '+key);
      if (mode==='candidate') requireValid(!/모의|미발행|배포 금지|검토 전|내부용/.test(m.rights+m.warning),'공개용 권리·안내');
      if (mode==='simulation') requireValid(m.warning.includes('모의') && m.rights.includes('모의'),'모의 표시');
      const asset=m.assets;
      requireValid(asset.source===prefix+'source/'+m.source+'/p001/segments.jsonl' &&
        asset.metadata.startsWith(prefix+'metadata/') && /\/M\d{3,}\/metadata\.json$/.test(asset.metadata) &&
        /^glossary\/G\d{3,}\/glossary\.json$/.test(asset.glossary),'공통 자산 '+key);
      const v={key,pilot,manifest:m,source:take(asset.source,'segments',true),metadata:take(asset.metadata,'metadata'),
        glossary:take(asset.glossary,'glossary')};
      if (asset.crosswalk) v.crosswalk=take(asset.crosswalk,'crosswalk',true);
      for (const [file,sha] of Object.entries(m.files)) {
        const k=dir+'/'+file;
        requireValid(cat.files[k]?.sha256===sha,'판 해시 '+k);
        allowed.add(k);
        if (file!=='README.md') v[file.split('.')[0]]=take(k,file.split('.')[0],file.endsWith('.jsonl'));
      }
      verifyScope(v,cat.files);
      byKey.set(key,checkView(v));
      const group=cycle+'/'+stage;
      if (!stages.has(group)) stages.set(group,[]);
      stages.get(group).push(v);
    }
    // default는 1.x 전송용 호환 키다. 누가 열람해도 같은 최신연구본을 계산한다.
    requireValid(new Set([...byKey.values()].map(v=>v.manifest.review?.work??'FRONT-'+n)).size===1,'한 편의 작품 식별값 불일치');
    const latestKey=latestResearch(byKey.keys());
    requireValid(byKey.has(latestKey) && u.default===latestKey,'최신연구본 불일치 '+n);
    for (const [key,v] of byKey) {
      v.researchType=key===latestKey?'최신연구본':'연구본';
      v.stageLabel=v.manifest.stage==='D2'?'동일 계열 AI 재검토본':v.manifest.label;
    }
    for (const [group,revisions] of stages) {
      const [cycle,stage]=group.split('/');
      const i=Number(cycle.slice(1));
      if (revisions.some(v=>ten(v.manifest))) {
        verifyTenGroup(group,revisions,stages,byKey);
        continue;
      }
      const seq=['D1','D2','D3','D4','D5','R'+i];
      const j=seq.indexOf(stage);
      requireValid(i>0 && j>=0 && stages.has(cycle+'/D1') && stages.has(cycle+'/D2'),'D1·D2 공동 제공 또는 주기 누락');
      if (cycle!=='C01') {
        const first=['D1','D2','D3'].map(s=>byKey.get(cycle+'/'+s+'/p001')?.manifest);
        requireValid(first.every(m=>m && m.date===first[0].date),'D3 완료 후 D1·D2·D3 공동 발행 필요');
      }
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
