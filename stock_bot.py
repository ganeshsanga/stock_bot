# stock_bot.py - Pre-Market Predictor Bot
# For Ganesh - Auto News + Candle + Claude + Telegram

import os
import yfinance as yf
import feedparser
import pandas as pd
from anthropic import Anthropic
from telegram import Bot
import asyncio

# --- 1. KEYS - GitHub Secrets nunchi vasthayi ---
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Nuvvu follow cheyalsina stocks - Ikkada marchukovachu
WATCHLIST = ["INFY", "TCS", "RELIANCE", "HDFCBANK", "BEL", "TITAN", "SBIN", "TATAMOTORS", "ITC", "LT"]

# --- 2. NEWS AUTO FETCH ---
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

# --- 3. CANDLE DATA AUTO FETCH ---
def get_candle_data(symbol):
    try:
        ticker = yf.Ticker(symbol + ".NS")
        data = ticker.history(period="20d")
        if len(data) < 10:
            return None
        
        yesterday = data.iloc[-1]
        prev_day = data.iloc[-2]
        
        # Support = Last 10 days lo lowest Low
        support = data['Low'].tail(10).min()
        # Resistance = Last 10 days lo highest High
        resistance = data['High'].tail(10).max()
        
        # RSI Calculation
        delta = data['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = round(float(rsi.iloc[-1]), 1)

        # Candle Pattern
        body = abs(yesterday['Close'] - yesterday['Open'])
        is_bullish_engulfing = yesterday['Close'] > yesterday['Open'] and yesterday['Close'] > prev_day['Open'] and yesterday['Open'] < prev_day['Close']
        
        pattern = "Normal"
        if is_bullish_engulfing:
            pattern = "Bullish Engulfing"
        elif yesterday['Close'] > yesterday['Open'] and (yesterday['Low'] < yesterday['Open'] -
