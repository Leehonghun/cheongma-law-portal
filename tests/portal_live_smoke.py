"""Read-only checks against the deployed public shell; no private documents."""
import os
import json
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = os.environ.get('PUBLIC_SITE_URL', 'https://leehonghun.github.io/cheongma-law-portal/')
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='ko-KR')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    response = page.goto(URL, wait_until='networkidle')
    assert response.status == 200
    page.locator('[data-module="radar"]').click()
    page.locator('[data-radar-record]').first.click()
    assert page.locator('#radar-detail-title').is_visible()
    assert page.locator('#radar-detail-panel').evaluate('(el)=>getComputedStyle(el).position') == 'sticky'
    assert page.locator('.radar-main').bounding_box()['x'] + page.locator('.radar-main').bounding_box()['width'] <= page.locator('#radar-detail-panel').bounding_box()['x'] + 1
    page.locator('[data-module="archive"]').click()
    assert page.locator('#home-search').is_visible()
    assert page.locator('.home-service').count() == 13
    assert page.evaluate('Boolean(window.PCLibrary)')
    page.locator('#home-search').fill('없는자료-검사')
    assert page.locator('#home-results-caption').inner_text().startswith('0건')
    # Exercise actual folder selection fallback with synthetic files only.
    # No user catalog or company files are present on the CI runner.
    with tempfile.TemporaryDirectory() as tmp:
        library = Path(tmp) / 'PC-connection-test'
        (library / '99_정리관리').mkdir(parents=True)
        folder = library / '02_참고보관/13_지능형건축물인증/사업별샘플/연결검사'
        folder.mkdir(parents=True)
        (folder / '합성자료.hwp').write_bytes(b'PC-only synthetic test document')
        catalog = dict(format='cheongma-pc-library', version=1, library_label='합성 검사 폴더', rows=[
            dict(id='a' * 18, service='13_지능형건축물인증', title='PC 연결 검사 합성자료',
                 original='합성자료.hwp', ext='HWP', category='프로젝트 자료',
                 edition='판본 미정', usage='공통', access='PC_ONLY',
                 folderPath='연결검사', relativePath='02_참고보관/13_지능형건축물인증/사업별샘플/연결검사/합성자료.hwp')])
        (library / '99_정리관리/PC웹연결_자료목록.local.json').write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
        page.evaluate('window.showDirectoryPicker = undefined')
        requests = []
        page.on('request', lambda request: requests.append((request.method, request.url)))
        with page.expect_file_chooser() as chosen:
            page.locator('#btn-connect-pc').click()
        chosen.value.set_files(str(library))
        page.wait_for_function("document.getElementById('data-source-badge').textContent.includes('PC 폴더 연결')")
        page.locator('#home-search').fill('합성자료')
        assert page.locator('#home-recent tr').count() == 1
        page.locator('#home-recent tr').click()
        assert '연결검사' in page.locator('#inspector-content').inner_text()
        with page.expect_download() as download:
            page.locator('#inspector-content #btn-inspector-open').click()
        assert download.value.suggested_filename == '합성자료.hwp'
        assert Path(download.value.path()).read_bytes() == b'PC-only synthetic test document'
        assert not [(method, url) for method, url in requests if method != 'GET' or '합성' in url or 'pc-file-' in url], requests
        # Close the page, retaining the same browser profile, then restore the list
        # from real IndexedDB without selecting the folder again.
        context = page.context
        page.close()
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(URL, wait_until='networkidle')
        page.wait_for_function("document.getElementById('data-source-badge').textContent.includes('PC 목록 복원')")
        page.locator('#home-search').fill('합성자료')
        assert page.locator('#home-recent tr').count() == 1
        assert page.locator('#btn-connect-pc').inner_text() == 'PC 폴더 재연결'
        page.locator('#btn-disconnect-pc').click()
        page.locator('#btn-disconnect-pc').wait_for(state='hidden')
        page.reload(wait_until='networkidle')
        page.wait_for_function("!document.getElementById('btn-connect-pc').disabled")
        assert 'PC 목록 복원' not in page.locator('#data-source-badge').inner_text()
    page.screenshot(path='live-portal.png', full_page=True)
    assert not errors, errors
    browser.close()
