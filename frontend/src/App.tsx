
import { useEffect, useState } from 'react'
import './App.css'

type Coin = {
  symbol: string
  price: number
  change_24h: number
  volume_24h: number
}

type MarketResponse = {
  source: string
  count: number
  data: Coin[]
}

function App() {
  const [marketData, setMarketData] = useState<Coin[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchMarketData = async () => {
    try {
      const response = await fetch(
        'http://127.0.0.1:8000/api/market/prices'
      )

      if (!response.ok) {
        throw new Error('Market data request failed')
      }

      const result: MarketResponse = await response.json()

      setMarketData(result.data)
      setError('')
    } catch (err) {
      setError('Unable to connect to the market data server.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchMarketData()

    const intervalId = window.setInterval(() => {
      fetchMarketData()
    }, 15000)

    return () => window.clearInterval(intervalId)
  }, [])

  const formatPrice = (price: number) => {
    return price.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 4,
    })
  }

 const getCoin = (symbol: string) => {
  return marketData.find(
    (coin) => coin.symbol === symbol + 'USDT'
  )
}

  const coinNames: Record<string, string> = {
  BTCUSDT: 'Bitcoin',
  ETHUSDT: 'Ethereum',
  BNBUSDT: 'BNB',
  SOLUSDT: 'Solana',
  XRPUSDT: 'XRP',
}

  const btc = getCoin('BTC')
  const eth = getCoin('ETH')

  const totalVolume = marketData.reduce(
    (sum, coin) => sum + coin.volume_24h,
    0
  )

  return (
    <div className="app-shell">

      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">C</div>
          <span>
            Crypto<span className="brand-accent">Pilot</span>
          </span>
        </div>

        <div className="menu-label">MAIN MENU</div>

        <nav className="navigation">
          <a className="nav-item active" href="#dashboard">
            <span>▦</span> Dashboard
          </a>
          <a className="nav-item" href="#markets">
            <span>◈</span> Markets
          </a>
          <a className="nav-item" href="#watchlist">
            <span>☆</span> Watchlist
          </a>
          <a className="nav-item" href="#analysis">
            <span>⌁</span> Technical Analysis
          </a>
          <a className="nav-item" href="#portfolio">
            <span>◫</span> Portfolio
          </a>
        </nav>

        <div className="menu-label tools-label">TOOLS</div>

        <nav className="navigation">
          <a className="nav-item" href="#news">
            <span>▤</span> Market News
          </a>
          <a className="nav-item" href="#ai">
            <span>✧</span> AI Assistant
          </a>
          <a className="nav-item" href="#risk">
            <span>◉</span> Risk Management
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="connection-status">
            <span className="status-dot"></span>
            Live Market Data
          </div>

          <div className="user-profile">
            <div className="avatar">U</div>
            <div>
              <strong>Personal Account</strong>
              <small>Local Workspace</small>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-content" id="dashboard">

        <header className="topbar">
          <div>
            <h1>Dashboard</h1>
            <p>Welcome to your crypto market overview.</p>
          </div>

          <div className="topbar-actions">
            <span className="demo-badge">BINANCE DATA</span>
            <button className="icon-button" aria-label="Notifications">
              ♧
            </button>
            <button className="profile-button">U</button>
          </div>
        </header>

        <section className="market-overview">
          <div className="section-heading">
            <div>
              <h2>Market Overview</h2>
              <p>Live cryptocurrency market data</p>
            </div>

            <span className="update-time">
              {loading
                ? 'Loading...'
                : error || 'Auto-refresh · 15 seconds'}
            </span>
          </div>

          <div className="stats-grid">

            <div className="stat-card">
              <span className="stat-label">BTC Price</span>
              <strong>
                {btc
                  ? formatPrice(btc.price) + ' USDT'
                  : loading ? 'Loading...' : 'Unavailable'}
              </strong>
              <span className="neutral">
                Binance reference price
              </span>
            </div>

            <div className="stat-card">
              <span className="stat-label">ETH Price</span>
              <strong>
                {eth
                  ? formatPrice(eth.price) + ' USDT'
                  : loading ? 'Loading...' : 'Unavailable'}
              </strong>
              <span className="neutral">
                Binance reference price
              </span>
            </div>

            <div className="stat-card">
              <span className="stat-label">24h Trading Volume</span>
              <strong>
                {marketData.length > 0
                  ? (totalVolume / 1000000000).toFixed(2) + 'B'
                  : loading ? 'Loading...' : 'Unavailable'}
              </strong>
              <span className="neutral">
                USDT · Selected coins
              </span>
            </div>

            <div className="stat-card">
              <span className="stat-label">Tracked Assets</span>
              <strong>{marketData.length} / 5</strong>
              <span className="neutral">Market watchlist</span>
            </div>

          </div>
        </section>

        <section className="dashboard-grid">

          <div className="panel chart-panel">
            <div className="panel-heading">
              <div>
                <h2>Bitcoin / USDT</h2>
                <p>BTC · Bitcoin</p>
              </div>

              <div className="chart-price">
                <strong>
                  {btc
                    ? formatPrice(btc.price) + ' USDT'
                    : loading ? 'Loading...' : 'Unavailable'}
                </strong>

                {btc && (
                  <span className={
                    btc.change_24h >= 0 ? 'positive' : 'negative'
                  }>
                    {btc.change_24h >= 0 ? '+' : ''}
                    {btc.change_24h.toFixed(2)}%
                  </span>
                )}
              </div>
            </div>

            <div className="chart-toolbar">
              <div className="chart-timeframes">
                <button>1H</button>
                <button className="selected">4H</button>
                <button>1D</button>
                <button>1W</button>
                <button>1M</button>
              </div>

              <span className="chart-indicator">Price Chart</span>
            </div>

            <div className="chart-placeholder">
              <div className="chart-y-labels">
                <span>90,000</span>
                <span>88,000</span>
                <span>86,000</span>
                <span>84,000</span>
                <span>82,000</span>
              </div>

              <svg
                viewBox="0 0 700 240"
                preserveAspectRatio="none"
                className="price-chart"
              >
                <defs>
                  <linearGradient
                    id="chartFill"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop
                      offset="0%"
                      stopColor="#20c997"
                      stopOpacity="0.25"
                    />
                    <stop
                      offset="100%"
                      stopColor="#20c997"
                      stopOpacity="0"
                    />
                  </linearGradient>
                </defs>

                <path
                  d="M0 190 L40 175 L80 185 L120 145 L160 160 L200 120 L240 135 L280 100 L320 125 L360 90 L400 110 L440 65 L480 85 L520 55 L560 75 L600 35 L640 50 L700 20 L700 240 L0 240 Z"
                  fill="url(#chartFill)"
                />

                <path
                  d="M0 190 L40 175 L80 185 L120 145 L160 160 L200 120 L240 135 L280 100 L320 125 L360 90 L400 110 L440 65 L480 85 L520 55 L560 75 L600 35 L640 50 L700 20"
                  fill="none"
                  stroke="#20c997"
                  strokeWidth="3"
                  vectorEffect="non-scaling-stroke"
                />
              </svg>
            </div>

            <div className="chart-footer">
              <span>Chart illustration · Not live</span>
              <span>USDT</span>
            </div>
          </div>

          <div className="panel watchlist-panel" id="watchlist">
            <div className="panel-heading">
              <div>
                <h2>Watchlist</h2>
                <p>Your selected cryptocurrencies</p>
              </div>

              <button className="text-button">View all →</button>
            </div>

            <div className="coin-list">

              {marketData.map((coin) => (
                <div className="coin-row" key={coin.symbol}>

                  <div className="coin-identity">
                    <div className={
                      'coin-icon ' + coin.symbol.toLowerCase()
                    }>
                      {coin.symbol.slice(0, 1)}
                    </div>

                    <div>
                      <strong>{coin.symbol}</strong>
                      <small>
                        {coinNames[coin.symbol] || coin.symbol}
                      </small>
                    </div>
                  </div>

                  <div className="coin-value">
                    <strong>
                      {formatPrice(coin.price)} USDT
                    </strong>

                    <span className={
                      coin.change_24h >= 0 ? 'positive' : 'negative'
                    }>
                      {coin.change_24h >= 0 ? '+' : ''}
                      {coin.change_24h.toFixed(2)}%
                    </span>
                  </div>

                </div>
              ))}

              {!loading && marketData.length === 0 && (
                <p>
                  {error || 'No market data available.'}
                </p>
              )}

            </div>
          </div>

        </section>

        <section className="panel analysis-panel" id="analysis">
          <div className="panel-heading">
            <div>
              <h2>Technical Analysis</h2>
              <p>Bitcoin technical indicators</p>
            </div>

            <span className="neutral-badge">
              Illustrative results
            </span>
          </div>

          <div className="indicators-grid">

            <div className="indicator">
              <span>RSI (14)</span>
              <strong>58.42</strong>
              <small className="neutral">Neutral</small>
            </div>

            <div className="indicator">
              <span>MACD</span>
              <strong>+124.5</strong>
              <small className="positive">Bullish</small>
            </div>

            <div className="indicator">
              <span>EMA (20)</span>
              <strong>Illustrative</strong>
              <small className="positive">Not calculated</small>
            </div>

            <div className="indicator">
              <span>ATR (14)</span>
              <strong>Illustrative</strong>
              <small className="neutral">Not calculated</small>
            </div>

          </div>
        </section>

        <footer className="dashboard-footer">
          <span>CryptoPilot · Personal Edition</span>
          <span>
            Market prices from Binance Public API · Quote currency: USDT
          </span>
        </footer>

      </main>
    </div>
  )
}

export default App
