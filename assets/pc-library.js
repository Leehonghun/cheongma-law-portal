/* Browser-local folder reader. No uploads, fetch calls, storage, or write permission. */
(() => {
  'use strict';
  const MANIFEST = '99_정리관리/PC웹연결_자료목록.local.json';
  const ALLOWED = new Set(['pdf','hwp','hwpx','doc','docx','xls','xlsx','xlsm','ppt','pptx','csv','txt','dwg','dxf','jpg','jpeg','png','gif','bmp','tif','tiff','zip','psd']);
  let rootHandle = null;
  let chosenFiles = null;
  let records = new Map();
  const blobs = new Map();

  function safeParts(path) {
    if (typeof path !== 'string' || !path || /[\\:\x00-\x1f]/.test(path)) throw Error('잘못된 PC 상대경로입니다.');
    const parts = path.split('/');
    if (parts.some(p => !p || p === '.' || p === '..')) throw Error('자료실 밖의 경로는 열 수 없습니다.');
    return parts;
  }

  function validate(manifest) {
    if (manifest?.format !== 'cheongma-pc-library' || manifest.version !== 1 || !Array.isArray(manifest.rows) || manifest.rows.length > 50000) throw Error('청마 PC 자료목록을 찾을 수 없습니다.');
    const seen = new Set();
    return manifest.rows.map(row => {
      if (!/^[a-f0-9]{18,24}$/.test(row.id || '') || seen.has(row.id)) throw Error('자료목록 식별자가 잘못되었습니다.');
      seen.add(row.id);
      const parts = safeParts(row.relativePath);
      if (!['01_용역별자료', '02_참고보관'].includes(parts[0])) throw Error('보관대기·중복 폴더는 연결 대상이 아닙니다.');
      const ext = parts.at(-1).split('.').at(-1).toLowerCase();
      if (!ALLOWED.has(ext)) throw Error('지원하지 않는 파일 형식입니다.');
      return {...row, ext: ext.toUpperCase(), project_applicability_approved: false};
    });
  }

  async function selectedFile(relativePath) {
    const parts = safeParts(relativePath);
    if (chosenFiles) {
      const file = chosenFiles.get(relativePath);
      if (!file) throw Error('선택한 PC 폴더에 파일이 없습니다. 자료목록을 갱신해 주세요.');
      return file;
    }
    if (!rootHandle) throw Error('먼저 PC 자료 폴더를 연결해 주세요.');
    let folder = rootHandle;
    for (const part of parts.slice(0, -1)) folder = await folder.getDirectoryHandle(part);
    return (await folder.getFileHandle(parts.at(-1))).getFile();
  }

  async function install(manifestFile, handle, files) {
    if (manifestFile.size > 30 * 1024 * 1024) throw Error('자료목록 파일이 너무 큽니다.');
    const manifest = JSON.parse(await manifestFile.text());
    const rows = validate(manifest);
    disconnect();
    rootHandle = handle;
    chosenFiles = files;
    records = new Map(rows.map(r => [r.id, r]));
    return {rows, label: manifest.library_label || 'PC 업무자료실'};
  }

  function fallback() {
    return new Promise((resolve, reject) => {
      const input = document.createElement('input');
      input.type = 'file'; input.webkitdirectory = true; input.multiple = true;
      input.hidden = true; document.body.appendChild(input);
      input.oncancel = () => {input.remove(); reject(new DOMException('선택 취소', 'AbortError'));};
      input.onchange = async () => {
        try {
          const files = new Map();
          for (const file of input.files) {
            const path = file.webkitRelativePath.split('/').slice(1).join('/');
            if (path) files.set(path, file);
          }
          const manifest = files.get(MANIFEST);
          if (!manifest) throw Error('바탕화면의 「청마 업무자료실」 폴더를 선택해 주세요.');
          resolve(await install(manifest, null, files));
        } catch (e) {reject(e);} finally {input.remove();}
      };
      input.click();
    });
  }

  async function connect() {
    if (!window.showDirectoryPicker) return fallback();
    // The browser shows its own read-permission dialog in response to the user's click.
    const handle = await window.showDirectoryPicker({id: 'cheongma-pc-library', mode: 'read'});
    try {
      let dir = await handle.getDirectoryHandle('99_정리관리');
      const manifest = await (await dir.getFileHandle('PC웹연결_자료목록.local.json')).getFile();
      return await install(manifest, handle, null);
    } catch (e) {
      if (e.name === 'NotAllowedError') throw e;
      throw Error('바탕화면의 「청마 업무자료실」 폴더를 선택해 주세요. PC 자료목록이 필요합니다.');
    }
  }

  function isReference(url) {return /^#pc-file-[a-f0-9]{18,24}$/.test(url || '');}

  async function open(url) {
    if (!isReference(url)) throw Error('PC 파일 참조가 아닙니다.');
    const id = url.slice('#pc-file-'.length);
    const row = records.get(id);
    if (!row) throw Error('연결된 PC 자료목록에 파일이 없습니다.');
    const ext = row.ext.toLowerCase();
    const preview = ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'bmp'].includes(ext);
    const tab = preview ? window.open('about:blank', '_blank') : null;
    try {
      const file = await selectedFile(row.relativePath);
      if (!blobs.has(id)) {
        const types = {pdf:'application/pdf', png:'image/png', jpg:'image/jpeg', jpeg:'image/jpeg', gif:'image/gif', bmp:'image/bmp'};
        const blob = new Blob([file], {type: types[ext] || 'application/octet-stream'});
        blobs.set(id, URL.createObjectURL(blob));
      }
      const blobUrl = blobs.get(id);
      if (preview && tab) {tab.opener = null; tab.location.href = blobUrl;}
      else {
        const a = document.createElement('a'); a.href = blobUrl; a.download = file.name;
        document.body.appendChild(a); a.click(); a.remove();
      }
    } catch (e) {if (tab) tab.close(); throw e;}
  }

  function disconnect() {
    for (const url of blobs.values()) URL.revokeObjectURL(url);
    blobs.clear(); records.clear(); rootHandle = null; chosenFiles = null;
  }

  document.addEventListener('click', event => {
    const link = event.target.closest?.('a');
    const href = link?.getAttribute('href');
    if (!isReference(href)) return;
    event.preventDefault();
    open(href).catch(error => window.dispatchEvent(new CustomEvent('pc-library-error', {detail: error.message})));
  });
  window.addEventListener('pagehide', disconnect);
  window.PCLibrary = {connect, open, disconnect, isReference, validate};
})();
