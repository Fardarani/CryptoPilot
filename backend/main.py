
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import httpx
import time

from indicators import calculate_indicators
from strategy import evaluate_signal
from paper_trading import list_trades, record_signal


app = FastAPI(
    title="CryptoPilot API",
    description="Personal cryptocurrency analysis platform",
    version="0.3.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BINANCE_API = "https://api.binance.com/api/v3"

SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "BNBUSDT",
    "SOLUSDT",
    "XRPUSDT"
]

TRADING_SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT"
]


@app.get("/")
def home():
    return {
        "project": "CryptoPilot",
        "status": "running",
        "message": "Welcome to CryptoPilot API"
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy"
    }


@app.get("/api/paper-trading/trades")
def paper_trading_trades(limit: int = Query(default=100, ge=1, le=500)):
    return {"data": list_trades(limit)}


@app.post("/api/paper-trading/signals")
def paper_trading_signal(signal: dict):
    """Record a strategy-produced signal; this endpoint never creates one."""
    try:
        return record_signal(signal)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/market/prices")
async def market_prices():
    results = []

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            for symbol in SYMBOLS:
                response = await client.get(
                    f"{BINANCE_API}/ticker/24hr",
                    params={"symbol": symbol}
                )

                response.raise_for_status()
                data = response.json()

                results.append({
                    "symbol": symbol,
                    "price": float(data["lastPrice"]),
                    "change_24h": float(data["priceChangePercent"]),
                    "volume_24h": float(data["quoteVolume"])
                })

        return {
            "source": "Binance",
            "count": len(results),
            "data": results
        }

    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Market data provider error: {str(error)}"
        )


@app.get("/api/market/klines")
async def market_klines(
    symbol: str = Query(
        default="BTCUSDT",
        pattern="^(BTCUSDT|ETHUSDT|SOLUSDT)$"
    ),
    interval: str = Query(
        default="4h",
        pattern="^(4h|1d)$"
    ),
    limit: int = Query(
        default=200,
        ge=1,
        le=1000
    )
):
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{BINANCE_API}/klines",
                params={
                    "symbol": symbol,
                    "interval": interval,
                    "limit": limit
                }
            )

            response.raise_for_status()
            raw_data = response.json()

        candles = []

        for item in raw_data:
            candles.append({
                "open_time": item[0],
                "open": float(item[1]),
                "high": float(item[2]),
                "low": float(item[3]),
                "close": float(item[4]),
                "volume": float(item[5]),
                "close_time": item[6],
                "quote_volume": float(item[7])
            })

        return {
            "source": "Binance",
            "symbol": symbol,
            "interval": interval,
            "count": len(candles),
            "data": candles
        }

    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Market data provider error: {str(error)}"
        )


@app.get("/api/analysis/indicators")
async def analysis_indicators(
    symbol: str = Query(
        default="BTCUSDT",
        pattern="^(BTCUSDT|ETHUSDT|SOLUSDT)$"
    ),
    interval: str = Query(
        default="4h",
        pattern="^(4h|1d)$"
    )
):
    try:
        async with httpx.AsyncClient(
            timeout=20.0
        ) as client:

            response = await client.get(
                f"{BINANCE_API}/klines",
                params={
                    "symbol": symbol,
                    "interval": interval,
                    "limit": 500
                }
            )

            response.raise_for_status()
            raw_data = response.json()

        candles = []

        now_ms = int(time.time() * 1000)

        for item in raw_data:
            if item[6] < now_ms:
                candles.append({
                    "open_time": item[0],
                    "open": float(item[1]),
                    "high": float(item[2]),
                    "low": float(item[3]),
                    "close": float(item[4]),
                    "volume": float(item[5]),
                    "close_time": item[6],
                    "quote_volume": float(item[7])
                })

        if len(candles) < 200:
            raise HTTPException(
                status_code=422,
                detail="Not enough closed candles for analysis."
            )

        df = calculate_indicators(candles)

        latest = df.iloc[-1]
        previous = df.iloc[-2]

        previous_macd_histogram = float(
            previous["MACD_HIST"]
        )

        average_volume_20 = float(
            df["volume"].iloc[-21:-1].mean()
        )

        return {
            "source": "Binance",
            "symbol": symbol,
            "interval": interval,
            "closed_candles": len(candles),
            "last_candle": {
                "open_time": int(latest["open_time"]),
                "close_time": int(latest["close_time"]),
                "close": float(latest["close"]),
                "volume": float(latest["volume"])
            },
            "previous_macd_histogram": previous_macd_histogram,
            "average_volume_20": average_volume_20,
            "indicators": {
                "EMA_20": float(latest["EMA_20"]),
                "EMA_50": float(latest["EMA_50"]),
                "EMA_200": float(latest["EMA_200"]),
                "RSI_14": float(latest["RSI_14"]),
                "MACD": float(latest["MACD"]),
                "MACD_SIGNAL": float(latest["MACD_SIGNAL"]),
                "MACD_HIST": float(latest["MACD_HIST"]),
                "ATR_14": float(latest["ATR_14"])
            }
        }

    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Market data provider error: {str(error)}"
        )


@app.get("/api/analysis/signal")
async def analysis_signal(
    symbol: str = Query(
        default="BTCUSDT",
        pattern="^(BTCUSDT|ETHUSDT|SOLUSDT)$"
    )
):
    daily_data = await analysis_indicators(
        symbol=symbol,
        interval="1d"
    )

    four_hour_data = await analysis_indicators(
        symbol=symbol,
        interval="4h"
    )

    signal = evaluate_signal(
        daily_data=daily_data,
        four_hour_data=four_hour_data,
        previous_macd_histogram=four_hour_data[
            "previous_macd_histogram"
        ],
        average_volume_20=four_hour_data[
            "average_volume_20"
        ]
    )

    return {
        "source": "CryptoPilot Strategy Engine",
        "symbol": symbol,
        "timeframes": ["1d", "4h"],
        "signal": signal
    }
