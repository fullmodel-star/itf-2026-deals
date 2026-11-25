"""2026-11-20 優惠狀態整理；官方查核與原資料推算分開記載。"""
import csv
import re
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASOF = '2026-11-20'
FIELDS = ['販售狀態', '販售截止日', '狀態整理日', '官方查核日', '查核說明', '查核來源']
TABLES = [
    ('lodging', '01_國內住宿/國內住宿優惠.csv', '販售期間/通路'),
    ('dining', '02_餐飲/餐飲優惠.csv', '限量/販售時段'),
    ('flight', '03_國外機票/國外機票優惠.csv', '開票/購買期間'),
    ('tour', '04_跟團/跟團優惠.csv', ''),
    ('hotspring', '05_溫泉票券/溫泉票券優惠.csv', '販售期間'),
    ('flash', '00_官方總覽/限時搶購時程表.csv', ''),
    ('card', '00_官方總覽/刷卡回饋.csv', '期限'),
]
SOURCES = {
    'eva': 'https://www.evaair.com/zh-tw/plan-and-book/special-offers/promotions/flight/26ITF.html',
    'ci': 'https://www.china-airlines.com/tw/zh/about-china-airlines/media/news/20261019-tw',
    'jx': 'https://www.starlux-airlines.com/flights/zh-tw/international-travel-fair-2026',
    'spring': 'https://www.springresort.com.tw/news/ins.php/ins.php?index_id=747',
    'gaia': 'https://www.thegaiahotel.com/news-detail/itf-taipei-hot-spring-festival/',
    'mayfull': 'https://www.grandmayfull.com/posts/1603?locale=tw',
    'lalu': 'https://www.thelalu.com.tw/zh-tw/News/335',
    'tainan': 'https://sltn.fareasternhotel.com.tw/tc/news-detail/online_travel_fair26/',
    'cozzi': 'https://cozzi.cathayhotel.com.tw/cozzi/zhongshan/news-content/2026ITF',
    'evergreen': 'https://www.evergreen-hotels.com/chain2/offer/index.jsp?lang=zh-TW',
    'sheraton': 'https://www.sheratongrandtaipei.com/websev?id=784&lang=zh-tw&ref=pages',
    'lealea': 'https://www.lealeahotel.com/力麗觀光2026-itf旅展雙券優惠登場．住宿券買七送一・/',
    'vakangan': 'https://www.vakangan.com/2026itf/',
}


def read_table(rel):
    with (ROOT / rel).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames), list(reader)


def write_table(rel, headers, rows):
    with (ROOT / rel).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def infer_end(text):
    # 只讀販售欄；分號之後常為展場時間，括號內可能有出票／寄送日期。
    text = re.split('[；;（(]', text)[0]
    dates = re.findall(r'(?:(20\d{2})/)?(\d{1,2})/(\d{1,2})', text)
    if len(dates) < 2 and not re.search(r'至|到|截止', text):
        return ''
    if not dates:
        return ''
    year, month, day = dates[-1]
    try:
        return date(int(year or dates[0][0] or 2026), int(month), int(day)).isoformat()
    except ValueError:
        return ''


def verified(row, end, source, note):
    row.update({'販售截止日': end, '官方查核日': ASOF, '查核來源': source,
                '查核說明': note + '；查核活動公告，未確認即時庫存／機位，原價格保留為公告起價。',
                '販售狀態': '公告期間內' if end >= ASOF else '已截止（官方公告）'})


def main():
    summaries = []
    for key, rel, period in TABLES:
        headers, rows = read_table(rel)
        headers += [h for h in FIELDS if h not in headers]
        previous = ''
        previous_brand = ''
        for row in rows:
            text = row.get(period, '')
            brand = row.get('飯店/品牌', '')
            if text == '同上' and brand == previous_brand:
                text = previous
            elif text != '同上':
                previous, previous_brand = text, brand
            end = infer_end(text)
            row.update(dict.fromkeys(FIELDS, ''))
            row.update({'狀態整理日': ASOF, '販售截止日': end, '販售狀態': '待確認',
                        '查核說明': '尚未取得可確認本方案最新價格、庫存與販售期限的官方公告；原資料僅供參考。'})
            old = '2025' in row.get('資料年份', row.get('資料年度', '')) or '2025' in text
            if old:
                row['販售狀態'] = '2025參考'
                row['查核說明'] = '舊年度參考方案，不代表2026年仍可購買。'
            elif end:
                row['販售狀態'] = '原訂期間內（待查核）' if end >= ASOF else '原訂已截止（待確認延長）'
                row['查核說明'] = '依原資料販售日期整理，尚未重新確認是否延期或售罄；票券使用期限另列。'
            elif key == 'flash' or '展場' == text or '現場' in text and '11/9' in text or '展場' in text and '線上' not in text:
                row['販售狀態'] = '已結束（展場限定）'
                row['販售截止日'] = '2026-11-09'
                row['查核說明'] = '本屆實體展已結束；此狀態不代表已購票券失效。'
            elif '已截止' in text or '已結束' in text:
                row['販售狀態'] = '原訂已截止（待確認延長）'
            mid = row.get('商家編號', '')
            if old:
                continue
            if key == 'flight':
                airline = row['航空']
                if airline == '長榮航空' and ('10/21' in text or '11/15' in text) and '現場' not in text:
                    row[period] = '2026/10/21–2026/11/30（11/20官方購票專頁）'
                    verified(row, '2026-11-30', SOURCES['eva'], '最新購票專頁列11/30，原資料11/15；不同官方新聞稿／搜尋摘要另見11/21，實際結帳以購票專頁為準')
                elif airline == '中華航空' and text == '2026/10/16–2026/11/21':
                    verified(row, '2026-11-21', SOURCES['ci'], '機票促銷至11/21；登錄抽獎辦法另列至11/30，不將抽獎日當成票價促銷截止日')
                    if '搶票方式與時間' in row:
                        row['搶票方式與時間'] = row['搶票方式與時間'].replace('10/16–11/21', '10/16–11/30；依最新登錄辦法')
                elif airline == '星宇航空' and text == '2026/10/15–2026/11/23':
                    verified(row, '2026-11-23', SOURCES['jx'], '一般線上旅展至11/23；首五日玉山聯名卡限量碼已結束，不視為全期可用')
            if key in ('lodging', 'dining', 'hotspring'):
                if mid == 'H41' and not ('展場限定' in text):
                    row[period] = '線上2026/10/16–11/23；展場11/6–11/9（已結束）'
                    verified(row, '2026-11-23', SOURCES['gaia'], '官方活動頁期間更新至11/23；展場限定湯屋午茶2,999元不隨線上延期')
                elif mid == 'H22' and key == 'hotspring':
                    row[period] = '線上／傳真2026/10/15–11/30（延期）；台北溫泉季11/20–11/22；ITF展場11/6–11/9（已結束）'
                    row['優惠期限'] = '票券優惠期限一年；逾期依官方公告視同現金使用，實際依券面'
                    verified(row, '2026-11-30', SOURCES['spring'], '順應台北溫泉季延期，線上及傳真購票延至11/30；已核對430／629／1,099元三方案')
                elif mid == 'H14' and '線上' in text:
                    verified(row, '2026-11-26', SOURCES['mayfull'], '線上旅展10/16中午至11/26 23:59；展場1,600元晚餐快閃已結束')
                elif mid == 'H39':
                    verified(row, '2026-11-26', SOURCES['lalu'], '預購至11/26，12/15起陸續寄送；六款住宿券價格已與官方公告核對，效期自出售日起13個月')
                elif key == 'lodging' and row.get('飯店名稱') == '台南遠東香格里拉':
                    verified(row, '2026-11-24', SOURCES['tainan'], '官方住宿／餐券活動期間10/21至11/24')
                elif mid.split('-')[0] == 'H25' and '11/29' in text:
                    verified(row, '2026-11-29', SOURCES['cozzi'], '官方國泰飯店線上旅展期間10/12至11/29；展場買十送二時段已結束')
                elif mid == 'H06' and key == 'lodging' and '11/21' in text:
                    verified(row, '2026-11-21', SOURCES['evergreen'], '長榮酒店官方聯合住宿券活動10/12至11/21')
                elif mid.split('-')[0] == 'H17' and '11/27' in text:
                    verified(row, '2026-11-27', SOURCES['lealea'], '力麗官方雙券線上旅展10/27至11/27；住宿券買七送一、饗樂券買十送一依方案')
                elif key == 'dining' and '11/30' in text and any(x in brand for x in ['寒舍','喜來登']):
                    verified(row, '2026-11-30', SOURCES['sheraton'], '寒舍餐券線上旅展至11/30；住宿券至11/15，11/6會員800元快閃已結束')
                elif key == 'hotspring' and row.get('業者') == '紅葉谷綠能溫泉園區':
                    verified(row, '2026-11-09', SOURCES['vakangan'], '官方販售10/22至11/9；雙人泡湯999元票券優惠可使用至2027/6/30')
            if key == 'tour':
                row['查核說明'] = '保留旅展行程及起價；出發日期不是販售截止日。尚未逐團確認當日報價、可售名額及舊折扣碼，請向旅行社確認。'
            if key == 'card' and end and end >= ASOF:
                row['查核說明'] = '原公告活動期間尚未結束，登錄名額及最新回饋條件未確認；不保證尚有名額。'
        write_table(rel, headers, rows)
        summaries.append((key, len(rows), dict(Counter(r['販售狀態'] for r in rows))))
    for summary in summaries:
        print(summary)


if __name__ == '__main__':
    main()
