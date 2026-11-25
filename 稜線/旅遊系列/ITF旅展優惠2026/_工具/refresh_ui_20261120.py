"""Apply the November 20 status presentation to the existing template."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = ROOT / '_工具/template.html'
t = p.read_text(encoding='utf-8')
assert 'function saleStatus(' not in t, 'Already applied'
t = t.replace('data-ver="v21"', 'data-ver="v22"')
t = t.replace('以下優惠保留作為參考，旅展價格、限量名額與限時搶購都已不適用；已買的票券請依券面期限與商家公告使用。明年旅展開跑後再更新。',
              '2026/11/20 更新：部分線上優惠仍在公告期間內，延長活動見下方清單；展場限定活動已結束。各筆標示販售狀態與查核依據，庫存及最終價格以商家為準。已購票券依券面期限使用。')
t = t.replace('住宿、餐券、機票、跟團 2,605 筆，每人每晚、每天多少錢都幫你算好。',
              '住宿、餐券、機票、跟團與溫泉優惠，更新販售期限與查核狀態；歷史起價供比較。')
t = t.replace('<section class="entry" aria-label="四大分類">',
              '<section class="panel sale-updates" id="sale-updates" aria-label="展後優惠更新"></section>\n  <section class="entry" aria-label="四大分類">')
t = t.replace('</style>', '''
.sale-updates{margin-block:22px;padding:20px;min-width:0}
.sale-updates h2{font-size:23px;margin:0 0 8px}
.sale-update-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:10px;margin-top:14px}
.sale-update-item{display:flex;flex-direction:column;align-items:flex-start;gap:6px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);padding:14px;text-align:left;cursor:pointer;min-width:0}
.sale-update-item small,.sale-state-note{color:var(--muted);font-size:13px;line-height:1.55}
.sale-state{display:block;font-family:var(--f-body, sans-serif);font-size:12px;font-weight:500;line-height:1.5;color:var(--muted);margin:5px 0;overflow-wrap:anywhere}
.sale-state.live{color:var(--ink);font-weight:700}
</style>''', 1)
needle = '// Markdown 轉 HTML 渲染器'
helper = '''// 販售狀態與票券使用效期分開；日期以台灣當日判斷。
const saleToday = () => new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Taipei'}).format(new Date());
function saleStatus(d, r){
  const i = d.headers.indexOf('販售狀態'), e = d.headers.indexOf('販售截止日');
  const status = i >= 0 ? r[i] : '';
  return status === '公告期間內' && e >= 0 && r[e] && r[e] < saleToday() ? '已截止（官方公告）' : status;
}
function saleBadge(d, r){
  const s = saleStatus(d, r); if(!s) return '';
  const e = d.headers.indexOf('販售截止日'), end = e >= 0 ? r[e] : '';
  return `<span class="sale-state${s === '公告期間內' ? ' live' : ''}">${esc(s)}${end ? ' · 截止 ' + esc(end) : ''}</span>`;
}

'''
t = t.replace(needle, helper + needle, 1)
t = t.replace("['lodging','dining','hotspring','flight','tour'].forEach(k => { CFG[k].booth", "['lodging','dining','hotspring','flight','tour','flash','card'].forEach(k => CFG[k].filters.push('販售狀態'));\n['lodging','dining','hotspring','flight','tour'].forEach(k => { CFG[k].booth", 1)
t = t.replace("const vals = [...new Set(d.rows.map(r => r[i].trim()).filter(Boolean))];", "const vals = [...new Set(d.rows.map(r => h[i] === '販售狀態' ? saleStatus(d, r) : r[i].trim()).filter(Boolean))];")
# Status filtering needs the date-aware value as well.
t = t.replace("r[i].trim() !== st.f[i]", "(h[i] === '販售狀態' ? saleStatus(d, r) : r[i].trim()) !== st.f[i]")
t = t.replace("r[i].trim() !== v", "(h[i] === '販售狀態' ? saleStatus(d, r) : r[i].trim()) !== v")
t = t.replace("2026 ITF 台灣泡湯優惠，11/6 查核。", "2026/11/20 整理販售狀態，官方查核日見各筆資料。")
t = t.replace("共 ${d.rows.length.toLocaleString()} 筆（編號", "2026/11/20 狀態整理；活動查核與即時庫存分開。共 ${d.rows.length.toLocaleString()} 筆（編號")
t = t.replace("${esc(sub)}</span>\n      <span class=\"gi-price\">", "${esc(sub)}${saleBadge(d, r)}</span>\n      <span class=\"gi-price\">")
# All specialized card variants and the generic card have one reasonHtml slot.
a = t.index('function card(')
t = t[:a] + t[a:].replace('${reasonHtml}', '${reasonHtml}${saleBadge(d, r)}')
home = '''
(function renderSaleUpdates(){
  const campaigns = new Map();
  ['flight','lodging','dining','hotspring'].forEach(k => {
    const d = D[k], mi = d.headers.indexOf('商家編號'), ei = d.headers.indexOf('販售截止日');
    d.rows.forEach(r => {
      if(saleStatus(d, r) !== '公告期間內') return;
      const id = r[mi], group = `${k}|${id}`, m = MER[id];
      if(!campaigns.has(group)) campaigns.set(group, {k, id, name:m ? m['商家名稱'] : r[1], end:r[ei], count:0});
      campaigns.get(group).count++;
    });
  });
  const list = [...campaigns.values()].sort((a,b) => a.end.localeCompare(b.end) || a.name.localeCompare(b.name, 'zh-Hant'));
  document.getElementById('sale-updates').innerHTML = `<h2>展後仍在公告期間內的優惠</h2><p class="sale-state-note">2026/11/20 官方活動查核。以下為活動期限，未確認即時庫存、機位或登錄名額；點選查看方案。已超過截止日的活動會自動移出。其他分類可用「販售狀態」篩選，待確認方案仍保留原始資料。</p><div class="sale-update-list">${list.map(x => `<button type="button" class="sale-update-item" data-active-k="${x.k}" data-active-m="${esc(x.id)}"><b>${esc(x.name)}</b><span>${esc(D[x.k].name)} · 至 ${esc(x.end)}</span><small>${x.count} 個方案 · 查看優惠 ›</small></button>`).join('') || '<p>本次查核活動皆已超過公告截止日，請至商家官網查詢新檔期。</p>'}</div>`;
  document.getElementById('sale-updates').addEventListener('click', e => {
    const b = e.target.closest('[data-active-k]'); if(!b) return;
    jump(b.dataset.activeK, `${MER[b.dataset.activeM]?.['商家名稱'] || ''} 公告期間內`);
  });
})();
'''
marker = "const today = new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Taipei'}).format(new Date());"
t = t.replace(marker, marker + '\n' + home, 1)
t = t.replace('搶票前請先點擊「複製代碼」備用！', '舊折扣碼請先確認有效期、名額與通路，再於結帳確認實際折抵。')
t = t.replace('記得現場比價！', '展場活動已結束，現行報價請向旅行社確認。')
p.write_text(t, encoding='utf-8')
sw = ROOT / 'sw.js'
sw.write_text(sw.read_text(encoding='utf-8').replace('itf-2026-v21', 'itf-2026-v22'), encoding='utf-8')
print('Updated template and service worker v22')
