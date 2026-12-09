import os
import json
import requests
from bs4 import BeautifulSoup
from datetime import datetime

TOKEN = '9291465534:AAFP5s2ZX-HGLL06OE0_3Zc9PA5Gjz3-4xY'
CHAT_ID = '7708452863'

TG_URL = "https://" + "api" + ".telegram" + ".org/bot" + TOKEN.strip()
NV_HOST = "finance" + ".naver" + ".com"
DB_FILE = "portfolio.json"

GOOD_WORDS = ['수주', '계약', '흑자', '특허', '임상', '인수', '합병', '급등', '상한가', '자사주', '배당', '신고가', '호실적', '개발', '승인']
BAD_WORDS = ['유상증자', '전환사채', '적자', '횡령', '배임', '거래정지', '관리종목', '감사의견', '해지', '급락', '하한가', '불성실', '압수수색', '상장폐지']

def send_telegram(msg):
    res = requests.post(f"{TG_URL}/sendMessage", data={'chat_id': CHAT_ID.strip(), 'text': msg})
    print("텔레그램 전송 결과:", res.status_code, res.text)

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

# [기능 1] 원래 있던 1~2천원대 낙폭과대 자동 추천 기능
def get_recommend_stocks():
    headers = {'User-Agent': 'Mozilla/5.0'}
    picks = []
    for sosok in range(2):
        for page in range(1, 5):
            url = f"https://{NV_HOST}/sise/sise_quant.naver?sosok={sosok}&page={page}"
            soup = BeautifulSoup(requests.get(url, headers=headers).text, 'html.parser')
            for row in soup.select('table.type_2 tr'):
                cols = row.select('td')
                if len(cols) < 10 or not cols[1].select_one('a'):
                    continue
                name = cols[1].select_one('a').text.strip()
                code = cols[1].select_one('a')['href'].split('code=')[-1]
                try:
                    price = int(cols[2].text.replace(',', '').strip())
                    rate = float(cols[4].text.replace('%', '').replace('+', '').strip())
                    vol = int(cols[5].text.replace(',', '').strip())
                except:
                    continue
                if 1000 <= price <= 2000 and vol >= 50000 and -12.0 <= rate <= -2.5:
                    picks.append(
                        f"📌 {name} ({code})\n"
                        f"• 현재가: {price:,}원 (전일대비 {rate:+.2f}%)\n"
                        f"• 참고 익절(+8%): {int(price*1.08):,}원 / 손절(-5%): {int(price*0.95):,}원"
                    )
    today = datetime.now().strftime('%Y-%m-%d')
    if picks:
        return f"📊 [{today}] 1~2천원대 낙폭과대 추천\n\n" + "\n\n".join(picks[:6])
    return f"📊 [{today}] 오늘은 조건(-2.5%~-12% 눌림목)에 맞는 1~2천원대 종목이 없습니다."

# [기능 2] 보유 종목 뉴스 + 차트 분석 기능
def analyze_stock(code):
    headers = {'User-Agent': 'Mozilla/5.0'}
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

    for title in data['news']:
        if any(w in title for w in BAD_WORDS):
            bad_news.append(title)
        elif any(w in title for w in GOOD_WORDS):
            good_news.append(title)

    if bad_news:
        sell_reasons.append(f"악재 뉴스 포착: '{bad_news[0]}'")
    if max_price > buy_price * 1.03 and drop_from_peak <= -3.5:
        sell_reasons.append(f"고점({max_price:,}원) 찍고 {drop_from_peak:.1f}% 꺾임")
    if today_high > data['open'] * 1.03 and drop_from_today_high <= -3.0:
        sell_reasons.append(f"장중 고점({today_high:,}원) 대비 윗꼬리 하락")
    if now_price < ma5 * 0.985 and profit_rate < 0:
        sell_reasons.append(f"5일 이동평균선({int(ma5):,}원) 이탈")
    if data['prev_avg_vol'] > 0 and data['vol'] >= data['prev_avg_vol'] * 2.5 and now_price < data['open']:
        sell_reasons.append("거래량 2.5배 급증하며 하락 전환")

    return sell_reasons, good_news, profit_rate

def handle_commands(db):
    res = requests.get(f"{TG_URL}/getUpdates").json()
    updates = res.get('result', [])
    had_command = False
    if not updates:
        return db, had_command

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

        if cmd == '/buy' and len(parts) == 3:
            had_command = True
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
                    f"✅ [감시 등록 완료] {data['name']} ({code})\n"
                    f"• 매수가: {buy_price:,}원 (현재 {data['price']:,}원){latest_news}"
                )
            else:
                send_telegram(f"❌ 종목코드({code})를 찾을 수 없습니다.")

        elif cmd == '/sell' and len(parts) == 2:
            had_command = True
            code = parts[1]
            if code in db:
                name = db.pop(code)['name']
                send_telegram(f"🗑️ [매도 완료] {name} ({code}) 목록에서 삭제했습니다.")
            else:
                send_telegram(f"⚠️ 목록에 없는 코드({code})입니다.")

        elif cmd == '/list':
            had_command = True
            if not db:
                send_telegram("📭 감시 중인 종목이 없습니다.\n등록 예시: /buy 089150 1280")
            else:
                lines = ["🧠 [내 보유종목 뉴스 + 차트 진단]\n"]
                for code, info in db.items():
                    data = analyze_stock(code)
                    if not data:
                        continue
                    sell_reasons, good_news, rate = judge_stock(info, data)
                    if sell_reasons:
                        status = f"🚨 매도 검토 ({sell_reasons[0]})"
                    elif good_news:
                        status = f"🟢 확실한 보유 유지! (호재: '{good_news[0]}')"
                    else:
                        status = "⏳ 추세 양호 (악재 없음, 보유 관망)"
                    lines.append(f"• {info['name']}({code}): {data['price']:,}원 ({rate:+.1f}%)\n  └ {status}")
                send_telegram("\n".join(lines))

        elif cmd == '/recommend':
            had_command = True
            send_telegram(get_recommend_stocks())

    return db, had_command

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
    db, had_command = handle_commands(db)
    check_auto_alerts(db)
    # 별도 명령어를 안 눌렀을 때는 원래처럼 추천 종목 브리핑 전송!
    if not had_command:
        send_telegram(get_recommend_stocks())
    save_db(db)

if __name__ == "__main__":
    run()
