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
assert(!/localStorage|indexedDB|createWritable/.test(source));
(async()=>{
  const result = await api.connect();
  assert.equal(result.rows.length,1);
  assert.equal(pickerOptions.mode,'read');
  assert.deepEqual(opened,['99_정리관리','PC웹연결_자료목록.local.json']);
  assert.equal(result.rows[0].project_applicability_approved,false);
  api.disconnect();
  console.log('PC folder reader: read-only permission, bounded catalog paths, no uploads/storage, explicit connect/disconnect passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
