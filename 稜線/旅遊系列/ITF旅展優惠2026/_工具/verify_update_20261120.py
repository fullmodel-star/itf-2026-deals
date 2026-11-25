"""Validate the November 20 build, status navigation and saved records locally."""
import csv
import functools
import http.server
import re
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def main():
    page_text = (ROOT / 'index.html').read_text(encoding='utf-8')
    with tempfile.TemporaryDirectory(prefix='itf-verify-') as tmp:
        script = Path(tmp) / 'page.js'
        blocks = re.findall(r'<script([^>]*)>(.*?)</script>', page_text, re.S)
        script.write_text('\n'.join(body for attrs, body in blocks if 'application/json' not in attrs), encoding='utf-8')
        result = subprocess.run(['node', '--check', str(script)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr[-2000:]
    total = checked = live = 0
    for p in ROOT.rglob('*.csv'):
        rows = list(csv.DictReader(p.open(encoding='utf-8-sig', newline='')))
        if not rows or '販售狀態' not in rows[0]:
            continue
        total += len(rows)
        for r in rows:
            assert r['販售狀態'] and r['狀態整理日'] == '2026-11-20'
            if r['官方查核日']:
                checked += 1
                assert r['查核來源'].startswith('https://')
            if r['販售狀態'] == '公告期間內':
                live += 1
                assert r['官方查核日'] and r['販售截止日'] >= '2026-11-20'
    assert (total, checked, live) == (2528, 189, 188), (total, checked, live)
    print(f'Data OK: {total} rows, {checked} source-checked, {live} in published period', flush=True)
    if '--data-only' in sys.argv:
        print('JavaScript syntax OK; browser checks not requested', flush=True)
        return

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome', headless=True, timeout=20000)
            page = browser.new_page(viewport={'width': 390, 'height': 844}, timezone_id='Asia/Taipei')
            page.clock.install(time=datetime(2026, 11, 20, 12, tzinfo=timezone.utc))
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{server.server_port}/', wait_until='networkidle')
            page.evaluate("go('home')")
            assert page.locator('.sale-update-item').count() > 10
            page.locator('[data-active-k="flight"][data-active-m="A02"]').click()
            assert page.evaluate('view') == 'flight'
            assert page.locator('.deal-flight').count() == 44
            assert '2026-11-30' in page.locator('.deal-flight .sale-state').first.inner_text()
            old_count = page.evaluate('saved.size')
            page.locator('.deal-flight .save-btn').first.click()
            assert page.evaluate('saved.size') == old_count + 1
            page.evaluate("go('saved')")
            assert page.locator('.sale-state').count() >= 1
            page.reload(wait_until='networkidle')
            assert page.evaluate('saved.size') == old_count + 1
            for k in ['lodging', 'dining', 'hotspring', 'tour', 'flash', 'card']:
                page.evaluate('(k) => go(k)', k)
                assert page.locator('.sale-state').count() > 0, k
            for width in [320, 390, 1440]:
                page.set_viewport_size({'width': width, 'height': 900})
                for k in ['home', 'flight', 'lodging']:
                    page.evaluate('(k) => go(k)', k)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, k)
            page.clock.set_fixed_time(datetime(2026, 12, 1, 12, tzinfo=timezone.utc))
            assert page.evaluate("D.flight.rows.filter(r => saleStatus(D.flight, r) === '公告期間內').length") == 0
            page.evaluate("go('flight')")
            assert '公告期間內' not in page.locator('select[data-i]').all_text_contents()[-1]
            assert not errors, errors
            browser.close()
        print('Browser OK: activity navigation, filters, saved records, 320/390/1440 layouts, expiry, no JS errors', flush=True)
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
