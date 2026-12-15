"""Read-only checks against the deployed public shell; no private documents."""
import os
from playwright.sync_api import sync_playwright

URL = os.environ.get('PUBLIC_SITE_URL', 'https://leehonghun.github.io/cheongma-law-portal/')
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000}, locale='ko-KR')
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
    page.locator('#home-search').fill('없는자료-검사')
    assert page.locator('#home-results-caption').inner_text().startswith('0건')
    page.screenshot(path='live-portal.png', full_page=True)
    assert not errors, errors
    browser.close()
