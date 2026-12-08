import os
import requests
from bs4 import BeautifulSoup
from datetime import datetime

TOKEN = os.environ.get('TELEGRAM_TOKEN', '9291465534:AAFP5s2ZX-HGLL06OE0_3Zc9PA5Gjz3-4xY
').strip()
CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', '7708452863').strip()

def send_telegram(msg):
    if not TOKEN or not CHAT_ID:
        print("에러: TELEGRAM_TOKEN 또는 TELEGRAM_CHAT_ID가 비어있습니다!")
        return
    url = f"https://telegram.org{TOKEN}/sendMessage"
    res = requests.post(url, data={'chat_id': CHAT_ID, 'text': msg})
    print("텔레그램 전송 결과:", res.status_code, res.text)

def get_naver_stocks(sosok):
    # sosok=0: 코스피, sosok=1: 코스닥 (거래대금 상위 페이지 조회)
    headers = {'User-Agent': 'Mozilla/5.0'}
    picks = []
    
    for page in range(1, 5):  # 각 시장 상위 200종목씩 탐색
        url = f"https://naver.com{sosok}&page={page}"
        res = requests.get(url, headers=headers)
        soup = BeautifulSoup(res.text, 'html.parser')
        rows = soup.select('table.type_2 tr')
        
        for row in rows:
            cols = row.select('td')
            if len(cols) < 10:
                continue
            
            name_tag = cols[1].select_one('a')
            if not name_tag:
                continue
                
            name = name_tag.text.strip()
            code = name_tag['href'].split('code=')[-1]
            
            try:
                price = int(cols[2].text.replace(',', '').strip())
                change_rate = float(cols[4].text.replace('%', '').replace('+', '').strip())
                volume = int(cols[5].text.replace(',', '').strip())
            except:
                continue
            
            # 조건: 1,000원 ~ 2,000원 사이 + 거래량 5만주 이상(정상거래) + 오늘 -2.5% ~ -12% 눌림목
            if 1000 <= price <= 2000 and volume >= 50000 and -12.0 <= change_rate <= -2.5:
                sell_target = int(price * 1.08)
                stop_loss = int(price * 0.95)
                picks.append(
                    f"📌 {name} ({code})\n"
                    f"• 현재가: {price:,}원 (전일대비 {change_rate:+.2f}%)\n"
                    f"• 익절(+8%): {sell_target:,}원 / 손절(-5%): {stop_loss:,}원"
                )
    return picks

def run():
    today = datetime.now().strftime('%Y-%m-%d')
    kospi_picks = get_naver_stocks(0)
    kosdaq_picks = get_naver_stocks(1)
    all_picks = (kospi_picks + kosdaq_picks)[:6]  # 최대 6종목 추출
    
    if all_picks:
        message = f"📊 [{today}] 1~2천원대 낙폭과대 시뮬레이션 브리핑\n\n" + "\n\n".join(all_picks)
    else:
        message = f"📊 [{today}] 오늘은 조건(-2.5%~-12% 눌림목)에 맞는 1~2천원대 종목이 없습니다."
        
    send_telegram(message)

if __name__ == "__main__":
    run()
