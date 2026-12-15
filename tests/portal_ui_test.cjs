const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, '../portal-shell.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
const slice = (start, end) => source.slice(source.indexOf(start), source.indexOf(end));
const context = vm.createContext({});
vm.runInContext(slice('    function esc(', '    let toastTimer') +
  slice('function normalizeArchiveRow', 'async function loadPortalData') +
  slice('    function renderLawInspector(', '    function renderInspector()'), context);
const local = {original: '[대외비]자료.pdf', access: 'PC_ONLY', url: './local-files/aaaaaaaaaaaaaaaaaaaaaaaa', local_read_allowed: true};
assert.equal(context.normalizeArchiveRow(local, true).url, local.url);
assert.equal(context.normalizeArchiveRow(local, false).url, '');
assert.equal(context.normalizeArchiveRow({...local, law_body_url: 'javascript:alert(1)'}, true).law_body_url, '');
const confirmed = context.renderLawInspector({title: '규칙', fileName: '본문.pdf', law_date_verified: true, law_effective_date: '2024-07-10', law_commencement_clauses: ['종전 규정에 따른다.']});
assert(confirmed.includes('2024-07-10') && confirmed.includes('종전 규정에 따른다.'));
assert(!confirmed.includes('소속 용역') && !confirmed.includes('적용 용도'));
const unknown = context.renderLawInspector({title: '규칙', fileName: '2026-12-15.pdf', date: '2026-12-15'});
assert(unknown.includes('<strong>미정</strong>'));
assert(!unknown.includes('<strong>2026-12-15</strong>'));
console.log('Law inspector and private-file/public-mode isolation passed');
