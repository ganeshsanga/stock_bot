# stock_bot.py - Pre-Market Predictor Bot - GEMINI FREE VERSION - FIXED
import os
import yfinance as yf
import feedparser
import pandas as pd
from google import genai
from telegram import Bot
import asyncio

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

WATCHLIST = ["INFY", "TCS", "RELIANCE", "HDFCBANK", "BEL", "TITAN", "SBIN", "M&M", "ITC", "LT"]

def get_news():
    print("News fetching...")
    feeds = [
        "https://www.moneycontrol.com/rss/business.xml",
        "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        "https://www.moneycontrol.com/rss/marketedge.xml"
    ]
    news_list = []
    for url in feeds:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:15]:
                news_list.append(entry.title)
        except Exception as e:
            print(f"News error: {e}")
    return list(set(news_list))[:20]

def get_candle_data(symbol):
    try:
        ticker = yf.Ticker(symbol + ".NS")
        data = ticker.history(period="20d")
        if len(data) < 10:
            return None
        yesterday = data.iloc[-1]
        prev_day = data.iloc[-2]
        support = data['Low'].tail(10).min()
        resistance = data['High'].tail(10).max()
        delta = data['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = round(float(rsi.iloc[-1]), 1)
        body = abs(yesterday['Close'] - yesterday['Open'])
        is_bullish = yesterday['Close'] > yesterday['Open'] and yesterday['Close'] > prev_day['Open'] and yesterday['Open'] < prev_day['Close']
        pattern = "Normal"
        if is_bullish:
            pattern = "Bullish Engulfing"
        elif yesterday['Close'] > yesterday['Open'] and (yesterday['Low'] < yesterday['Open'] - body*1.5):
            pattern = "Hammer"
        elif yesterday['Close'] < yesterday['Open']:
            pattern = "Bearish"
        return {
            "symbol": symbol,
            "close": round(float(yesterday['Close']), 2),
            "open": round(float(yesterday['Open']), 2),
            "high": round(float(yesterday['High']), 2),
            "low": round(float(yesterday['Low']), 2),
            "volume": int(yesterday['Volume']),
            "support": round(float(support), 2),
            "resistance": round(float(resistance), 2),
            "rsi": current_rsi,
            "pattern": pattern
        }
    except Exception as e:
        print(f"Error for {symbol}: {e}")
        return None

def ask_gemini(news, stocks_data):
    import time
    client = genai.Client(api_key=GEMINI_API_KEY)
    stocks_text = ""
    for s in stocks_data:
        if s:
            stocks_text += f"\nStock: {s['symbol']}, Close: {s['close']}, Support: {s['support']}, Resistance: {s['resistance']}, RSI: {s['rsi']}, Pattern: {s['pattern']}\n"
    news_text = "\n".join([f"- {n}" for n in news])
    prompt = f"""
    You are a Pre-Market Stock Prediction Agent for Indian Stock Market (NSE).
    Predict TODAY'S potential top gainers BEFORE market opens.
    OVERNIGHT NEWS:
    {news_text}
    YESTERDAY CANDLE DATA:
    {stocks_text}
    RULES:
    1. Select ONLY if News Score >=7 AND Technical Score >=7
    2. Stock must be within 1.5% above SUPPORT price
    3. Avoid if RSI > 75 or already up 5%+ in last 2 days
    4. If no stock passes, say NO TRADE TODAY
    5. Stop-Loss = Support - 1%, Target = Entry + 2.5% to 3%
    OUTPUT TABLE:
    Stock | Entry Zone | Target | Stop-Loss | News Reason | Candle Pattern | Score
    Add 1 line reason in simple Telugu-English mix.
    """
    # Oka model busy ga unte, inko model try chestham
    models_to_try = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash"]
    
    for model_name in models_to_try:
        try:
            print(f"Trying model: {model_name}")
            response = client.models.generate_content(model=model_name, contents=prompt)
            print(f"Success with {model_name}")
            return response.text
        except Exception as e:
            print(f"Failed {model_name}: {e}")
            time.sleep(5)
            continue
    
    return "NO TRADE TODAY - All AI models busy, try again later."
async def send_telegram(text):
    bot = Bot(token=TELEGRAM_TOKEN)
    await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=text)

async def main():
    print(f"DEBUG TOKEN present: {bool(TELEGRAM_TOKEN)}")
    print("Bot Started")
    news = get_news()
    stocks_data = []
    for symbol in WATCHLIST:
        data = get_candle_data(symbol)
        if data:
            stocks_data.append(data)
            print(f"Fetched {symbol}: {data['close']} Support: {data['support']}")
    result = ask_gemini(news, stocks_data)
    print(result)
    final_msg = f"PRE-MARKET PREDICTION - TODAY\n\n{result}\n\nDisclaimer: Learning only, not financial advice."
    await send_telegram(final_msg)
    print("Sent to Telegram!")

# Direct ga run chey - name check lekunda
asyncio.run(main())
