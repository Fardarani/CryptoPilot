
import asyncio
import httpx

from indicators import calculate_indicators


async def main():
    url = "http://127.0.0.1:8000/api/market/klines"

    params = {
        "symbol": "SOLUSDT",
        "interval": "4h",
        "limit": 500
    }

    async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
        response = await client.get(url, params=params)
        print("HTTP Status:", response.status_code)
        print("Response:", response.text[:1000])
        response.raise_for_status()
        result = response.json()

    candles = result["data"]

    # Remove the last candle if it has not closed yet.
    from datetime import datetime, timezone

    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    candles = [
        candle for candle in candles
        if candle["close_time"] < now_ms
    ]

    df = calculate_indicators(candles)

    latest = df.iloc[-1]

    print("\nCryptoPilot - Indicator Test")
    print("----------------------------")
    print("Symbol:", result["symbol"])
    print("Interval:", result["interval"])
    print("Closed candles:", len(df))
    print("Close:", latest["close"])
    print("EMA 20:", latest["EMA_20"])
    print("EMA 50:", latest["EMA_50"])
    print("EMA 200:", latest["EMA_200"])
    print("RSI 14:", latest["RSI_14"])
    print("MACD:", latest["MACD"])
    print("MACD Signal:", latest["MACD_SIGNAL"])
    print("MACD Histogram:", latest["MACD_HIST"])
    print("ATR 14:", latest["ATR_14"])


if __name__ == "__main__":
    asyncio.run(main())
