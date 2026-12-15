// Offline verifier. Pass the data directory, not an internal work folder.
import path from 'node:path';
import {createRequire} from 'node:module';
import {openBundle,contract} from './reader.mjs';

const [mode,directory,catalogHash]=process.argv.slice(2);
if (!directory || !['simulation','candidate'].includes(mode))
  throw new Error('node verify.mjs simulation|candidate data [catalog_sha256]');
const Ajv=createRequire(path.join(process.cwd(),'package.json'))('ajv');
const library=openBundle(directory,{mode,Ajv,catalogHash});
const versions=[];
for (const unit of library.units) {
  for (const key of Object.keys(library.catalog.units[unit].versions)) {
    const view=library.get(unit,key);
    versions.push({unit,key,rule:view.manifest.rule,stage:view.manifest.stage,
      pilot:view.pilot,segments:view.segments.length,history:view.checks.history?.length??0});
  }
}
for (const entry of library.catalog.special) {
  openBundle(directory,{mode,Ajv,catalogHash:library.catalogHash,asOf:entry.date});
}
console.log(JSON.stringify({contract:contract.version, mode, catalog:library.catalogHash, versions}));
