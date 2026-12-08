import os
import requests
import FinanceDataReader as fdr
import pandas as pd
from datetime import datetime, timedelta

TOKEN = os.environ[9291465534:AAFP5s2ZX-HGLL06OE0_3Zc9PA5Gjz3-4xY
]
CHAT_ID = os.environ[7708452863]

def send_telegram(msg):
    url = f"https://telegram.org{TOKEN}/sendMessage"
    requests.post(url, data={'chat_id': CHAT_ID, 'text': msg})

def analyze_stocks():
    # 코스피, 코스닥 전체 종목 리스트 가져오기
    df_krx = fdr.StockListing('KRX')
    
    # 조건 1: 현재가 1,000원 ~ 2,000원 사이 (거래정지/관리종목 1차 필터링: 거래량 1만주 이상)
    targets = df_krx[
        (df_krx['Close'] >= 1000) & 
        (df_krx['Close'] <= 2000) & 
        (df_krx['Volume'] >= 10000)
    ]
    
    # 거래대금 상위 80개만 추려서 최근 5일 하락 추세 확인 (속도 최적화)
    targets = targets.sort_values(by='Amount', ascending=False).head(80)
    
    start_date = (datetime.now() - timedelta(days=14)).strftime('%Y-%m-%d')
    picks = []
    
    for idx, row in targets.iterrows():
        code = row['Code']
        name = row['Name']
        try:
            df = fdr.DataReader(code, start_date)
            if len(df) < 5:
                continue
            
            recent = df.tail(5)
            # 최근 5일 중 4일 이상 하락했거나, 5일 전 대비 -5% ~ -15% 눌린 낙폭과대 종목 포착
            change_5d = (recent['Close'].iloc[-1] - recent['Close'].iloc[0]) / recent['Close'].iloc[0] * 100
            
            if -15.0 <= change_5d <= -5.0:
                price = int(recent['Close'].iloc[-1])
                sell_target = int(price * 1.08) # +8% 익절가
                stop_loss = int(price * 0.95)   # -5% 손절가
                picks.append(
                    f"📌 {name} ({code})\n"
                    f"• 현재가: {price:,}원 (5일간 {change_5d:.1f}% 조정)\n"
                    f"• 목표 익절(+8%): {sell_target:,}원 / 손절(-5%): {stop_loss:,}원"
                )
        except:
            continue
            
        if len(picks) >= 5:
            break

    today = datetime.now().strftime('%Y-%m-%d')
    if picks:
        message = f"📊 [{today}] 1~2천원대 낙폭과대 시뮬레이션 브리핑\n\n" + "\n\n".join(picks)
    else:
        message = f"📊 [{today}] 오늘은 조건(5일간 -5%~-15% 조정)에 딱 맞는 1~2천원대 종목이 없습니다."
        
    send_telegram(message)

if __name__ == "__main__":
    analyze_stocks()
