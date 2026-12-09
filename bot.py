import os
import json
import requests
from bs4 import BeautifulSoup

TOKEN = '9291465534:AAFP5s2ZX-HGLL06OE0_3Zc9PA5Gjz3-4xY'
CHAT_ID = '7708452863'

TG_URL = "https://" + "api" + ".telegram" + ".org/bot" + TOKEN.strip()
NV_HOST = "finance" + ".naver" + ".com"
DB_FILE = "portfolio.json"

GOOD_WORDS = ['수주', '계약', '흑자', '특허', '임상', '인수', '합병', '급등', '상한가', '자사주', '배당', '신고가', '호실적', '개발', '승인']
BAD_WORDS = ['유상증자', '전환사채', '적자', '횡령', '배임', '거래정지', '관리종목', '감사의견', '해지', '급락', '하한가', '불성실', '압수수색', '상장폐지']

def send_telegram(msg):
    requests.post(f"{TG_URL}/sendMessage", data={'chat_id': CHAT_ID.strip(), 'text': msg})

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def analyze_stock(code):
    headers = {'User-Agent': 'Mozilla/5.0'}
    
    # 1. 종목명 및 메인 페이지 최신 뉴스 헤드라인 수집
    main_url = f"https://{NV_HOST}/item/main.naver?code={code}"
    main_soup = BeautifulSoup(requests.get(main_url, headers=headers).text, 'html.parser')
    name_tag = main_soup.select_one('div.wrap_company h2 a')
    if not name_tag:
        return None
    name = name_tag.text.strip()

    news_titles = []
    for a in main_soup.select('div.news_section ul li a'):
        title = a.get('title') or a.text.strip()
        if title and len(title) > 4:
            news_titles.append(title.strip())
    news_titles = list(dict.fromkeys(news_titles))[:5]

    # 2. 최근 일별 시세(시가/고가/저가/종가/거래량) 수집
    day_url = f"https://{NV_HOST}/item/sise_day.naver?code={code}&page=1"
    day_soup = BeautifulSoup(requests.get(day_url, headers=headers).text, 'html.parser')
    days = []
    for row in day_soup.select('table.type2 tr'):
        cols = row.select('td')
        if len(cols) == 7 and '.' in cols[0].text:
            try:
                days.append({
                    'close': int(cols[1].text.replace(',', '').strip()),
                    'open': int(cols[3].text.replace(',', '').strip()),
                    'high': int(cols[4].text.replace(',', '').strip()),
                    'low': int(cols[5].text.replace(',', '').strip()),
                    'vol': int(cols[6].text.replace(',', '').strip())
                })
            except:
                continue

    if len(days) < 5:
        return None

    today = days[0]
    ma5 = sum(d['close'] for d in days[:5]) / 5
    prev_avg_vol = sum(d['vol'] for d in days[1:6]) / 5 if len(days) >= 6 else today['vol']

    return {
        'name': name,
        'price': today['close'],
        'high': today['high'],
        'open': today['open'],
        'vol': today['vol'],
        'ma5': ma5,
        'prev_avg_vol': prev_avg_vol,
        'news': news_titles
    }

def judge_stock(info, data):
    buy_price = info['buy_price']
    now_price = data['price']
    today_high = data['high']
    ma5 = data['ma5']

    max_price = max(info.get('max_price', buy_price), now_price, today_high)
    info['max_price'] = max_price

    profit_rate = (now_price - buy_price) / buy_price * 100
    drop_from_peak = (now_price - max_price) / max_price * 100
    drop_from_today_high = (now_price - today_high) / today_high * 100

    sell_reasons = []
    good_news = []
    bad_news = []

    # 뉴스 호재/악재 판별
    for title in data['news']:
        if any(w in title for w in BAD_WORDS):
            bad_news.append(title)
        elif any(w in title for w in GOOD_WORDS):
            good_news.append(title)

    if bad_news:
        sell_reasons.append(f"악재성 뉴스 포착: '{bad_news[0]}'")

    # 차트 매도 신호 판별
    if max_price > buy_price * 1.03 and drop_from_peak <= -3.5:
        sell_reasons.append(f"고점({max_price:,}원) 찍고 {drop_from_peak:.1f}% 꺾이며 탄력 둔화")

    if today_high > data['open'] * 1.03 and drop_from_today_high <= -3.0:
        sell_reasons.append(f"장중 고점({today_high:,}원) 대비 매물 출회(윗꼬리 하락)")

    if now_price < ma5 * 0.985 and profit_rate < 0:
        sell_reasons.append(f"단기 생명선(5일 평균 {int(ma5):,}원) 이탈")

    if data['prev_avg_vol'] > 0 and data['vol'] >= data['prev_avg_vol'] * 2.5 and now_price < data['open']:
        sell_reasons.append("거래량 2.5배 급증하며 하락 전환 (단기 고점 징후)")

    return sell_reasons, good_news, profit_rate

def handle_commands(db):
    res = requests.get(f"{TG_URL}/getUpdates").json()
    updates = res.get('result', [])
    if not updates:
        return db

    last_id = updates[-1]['update_id']
    requests.get(f"{TG_URL}/getUpdates?offset={last_id + 1}")

    for u in updates:
        msg = u.get('message', {})
        if str(msg.get('chat', {}).get('id')) != CHAT_ID.strip():
            continue
        parts = msg.get('text', '').strip().split()
        if not parts:
            continue
        cmd = parts[0].lower()

        # /buy 089150 1280
        if cmd == '/buy' and len(parts) == 3:
            code, buy_price = parts[1], int(parts[2])
            data = analyze_stock(code)
            if data:
                db[code] = {
                    'name': data['name'],
                    'buy_price': buy_price,
                    'max_price': max(buy_price, data['price']),
                    'alerted': False
                }
                latest_news = f"\n• 최신 뉴스: {data['news'][0]}" if data['news'] else ""
                send_telegram(
                    f"✅ [감시 등록] {data['name']} ({code})\n"
                    f"• 매수가: {buy_price:,}원 (현재 {data['price']:,}원){latest_news}\n"
                    f"• 뉴스 호재·악재와 차트 흐름을 실시간으로 지켜볼게요!"
                )
            else:
                send_telegram(f"❌ 종목코드({code})를 찾을 수 없습니다.")

        # /sell 089150
        elif cmd == '/sell' and len(parts) == 2:
            code = parts[1]
            if code in db:
                name = db.pop(code)['name']
                send_telegram(f"🗑️ [매도 완료] {name} ({code}) 감시 목록에서 삭제했습니다.")
            else:
                send_telegram(f"⚠️ 목록에 없는 코드({code})입니다.")

        # /list
        elif cmd == '/list':
            if not db:
                send_telegram("📭 감시 중인 종목이 없습니다.\n등록 예시: /buy 089150 1280")
            else:
                lines = ["🧠 [AI 뉴스 + 차트 종합 진단]\n"]
                for code, info in db.items():
                    data = analyze_stock(code)
                    if not data:
                        continue
                    sell_reasons, good_news, rate = judge_stock(info, data)
                    if sell_reasons:
                        status = f"🚨 매도 검토 ({sell_reasons[0]})"
                    elif good_news:
                        status = f"🟢 확실한 보유 유지! (호재 뉴스: '{good_news[0]}')"
                    else:
                        status = "⏳ 추세 양호 (특이 악재 없음, 보유 관망)"
                    lines.append(f"• {info['name']}({code}): {data['price']:,}원 ({rate:+.1f}%)\n  └ {status}")
                send_telegram("\n".join(lines))

    return db

def check_auto_alerts(db):
    for code, info in db.items():
        if info.get('alerted'):
            continue
        data = analyze_stock(code)
        if not data:
            continue
        sell_reasons, good_news, rate = judge_stock(info, data)
        if sell_reasons:
            reason_text = "\n".join(f"- {r}" for r in sell_reasons)
            send_telegram(
                f"🔔 [매도 타이밍 포착!] {info['name']} ({code})\n"
                f"• 매수가 {info['buy_price']:,}원 → 현재가 {data['price']:,}원 ({rate:+.1f}%)\n\n"
                f"📌 판단 근거:\n{reason_text}\n\n"
                f"👉 파셨다면 '/sell {code}' 를 입력해 주세요!"
            )
            info['alerted'] = True

def run():
    db = load_db()
    db = handle_commands(db)
    check_auto_alerts(db)
    save_db(db)

if __name__ == "__main__":
    run()
