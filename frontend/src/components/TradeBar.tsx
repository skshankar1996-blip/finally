'use client'

import { useState } from 'react'

interface TradeBarProps {
  selectedTicker: string
  onTrade: (ticker: string, quantity: number, side: 'buy' | 'sell') => Promise<{ status: string; message?: string; price?: number; total_cost?: number }>
  loading: boolean
}

export default function TradeBar({ selectedTicker, onTrade, loading }: TradeBarProps) {
  const [ticker, setTicker] = useState('')
  const [quantity, setQuantity] = useState('')
  const [result, setResult] = useState<{ ok: boolean; msg: string } | null>(null)

  const activeTicker = ticker.trim().toUpperCase() || selectedTicker

  const handleTrade = async (side: 'buy' | 'sell') => {
    const qty = parseFloat(quantity)
    if (!activeTicker || isNaN(qty) || qty <= 0) {
      setResult({ ok: false, msg: 'Enter a valid ticker and quantity' })
      return
    }
    const res = await onTrade(activeTicker, qty, side)
    if (res.status === 'ok') {
      const verb = side === 'buy' ? 'Bought' : 'Sold'
      setResult({ ok: true, msg: `${verb} ${qty} ${activeTicker} @ $${res.price?.toFixed(2)}` })
      setQuantity('')
    } else {
      setResult({ ok: false, msg: res.message || 'Trade failed' })
    }
    setTimeout(() => setResult(null), 4000)
  }

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        padding: '8px 12px',
        background: '#161b22',
        borderTop: '1px solid #30363d',
        flexWrap: 'wrap',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
        <span style={{ color: '#8b949e', fontSize: '10px', marginRight: '2px' }}>TICKER</span>
        <input
          className="terminal-input"
          style={{ width: '70px', textTransform: 'uppercase' }}
          placeholder={selectedTicker || 'AAPL'}
          value={ticker}
          onChange={(e) => setTicker(e.target.value)}
          maxLength={10}
        />
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
        <span style={{ color: '#8b949e', fontSize: '10px', marginRight: '2px' }}>QTY</span>
        <input
          className="terminal-input"
          style={{ width: '80px' }}
          placeholder="10"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          type="number"
          min="0"
          step="1"
        />
      </div>
      <button
        className="btn-buy"
        disabled={loading}
        onClick={() => handleTrade('buy')}
      >
        BUY
      </button>
      <button
        className="btn-sell"
        disabled={loading}
        onClick={() => handleTrade('sell')}
      >
        SELL
      </button>
      {loading && (
        <span style={{ color: '#8b949e', fontSize: '11px' }}>executing…</span>
      )}
      {result && !loading && (
        <span
          style={{
            color: result.ok ? '#3fb950' : '#f85149',
            fontSize: '11px',
            marginLeft: '8px',
          }}
        >
          {result.ok ? '✓' : '✗'} {result.msg}
        </span>
      )}
    </div>
  )
}
