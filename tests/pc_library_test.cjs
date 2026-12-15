const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../assets/pc-library.js'), 'utf8');
const fixture = {format:'cheongma-pc-library', version:1, rows:[{id:'a'.repeat(18), relativePath:'02_참고보관/검사/합성자료.pdf', ext:'PDF'}]};
let pickerOptions;
let opened = [];
const context = vm.createContext({
  console, DOMException,
  document:{addEventListener(){}},
  window:{addEventListener(){}, showDirectoryPicker:async options => {
    pickerOptions=options;
    return {getDirectoryHandle:async name=>{
      opened.push(name);
      return {getFileHandle:async name=>{
        opened.push(name);
        return {getFile:async()=>({size:200,text:async()=>JSON.stringify(fixture)})};
      }};
    }};
  }}
});
vm.runInContext(source, context);
const api = context.window.PCLibrary;
assert.equal(api.validate(fixture).length,1);
for(const relativePath of ['../secret.pdf','/secret.pdf','C:/secret.pdf','\\\\nas\\secret.pdf','02_참고보관/../secret.pdf','02_참고보관/검사/install.exe','90_분류확인대기/검사/a.pdf']){
  assert.throws(()=>api.validate({...fixture,rows:[{id:'a'.repeat(18),relativePath}]}));
}
assert.throws(()=>api.validate({...fixture,rows:[fixture.rows[0],fixture.rows[0]]}));
assert(!/\b(?:fetch|sendBeacon|XMLHttpRequest|WebSocket)\s*\(/.test(source));
assert(!/localStorage|createWritable/.test(source));
(async()=>{
  const result = await api.connect();
  assert.equal(result.rows.length,1);
  assert.equal(pickerOptions.mode,'read');
  assert.deepEqual(opened,['99_정리관리','PC웹연결_자료목록.local.json']);
  assert.equal(result.rows[0].project_applicability_approved,false);
  await api.disconnect();
  // Deterministic handle/permission lifecycle; real IndexedDB page-close coverage
  // runs separately in portal_live_smoke.py using synthetic documents.
  const saved = new Map();
  let permission = 'granted', prompts = 0, picks = 0;
  const handle = {
    queryPermission:async options=>{assert.equal(options.mode,'read'); return permission;},
    requestPermission:async options=>{assert.equal(options.mode,'read'); prompts++;permission='granted';return permission;},
    getDirectoryHandle:async()=>({getFileHandle:async()=>({getFile:async()=>({size:200,text:async()=>JSON.stringify(fixture)})})})
  };
  const indexedDB = {open(){
    const req = {};
    queueMicrotask(()=>{req.result={createObjectStore(){},close(){},transaction(){
      const tx={};
      function request(operation){const r={};queueMicrotask(()=>{r.result=operation();r.onsuccess?.();tx.oncomplete?.();});return r;}
      tx.objectStore=()=>({get:key=>request(()=>saved.get(key)),put:(v,key)=>request(()=>saved.set(key,v)),delete:key=>request(()=>saved.delete(key))});
      return tx;
    }};req.onsuccess?.();});
    return req;
  }};
  function fresh(){const c=vm.createContext({console,DOMException,document:{addEventListener(){}},window:{indexedDB,addEventListener(){},showDirectoryPicker:async()=>{picks++;return handle;}}});vm.runInContext(source,c);return c.window.PCLibrary;}
  let remembered = fresh();
  assert.equal((await remembered.connect()).remembered,true);
  assert.equal(picks,1);
  remembered=fresh();
  assert.equal((await remembered.restore()).readable,true);
  assert.equal(picks,1);
  permission='prompt';remembered=fresh();
  const cached=await remembered.restore();
  assert.equal(cached.rows.length,1);assert.equal(cached.readable,false);assert.equal(cached.needsPermission,true);assert.equal(prompts,0);
  assert.equal((await remembered.connect()).readable,true);assert.equal(prompts,1);assert.equal(picks,1);
  await remembered.disconnect();assert.equal(await fresh().restore(),null);
  console.log('PC folder reader: read-only permission, bounded catalog paths, no uploads/file-byte storage, explicit connect/disconnect passed');
  console.log('Folder persistence: granted auto-restore, prompt preserves catalog, user-triggered read permission, explicit forget passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
