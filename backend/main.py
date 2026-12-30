
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import httpx

app = FastAPI(
    title="CryptoPilot API",
    description="Personal cryptocurrency analysis platform",
    version="0.2.0"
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

SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]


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
