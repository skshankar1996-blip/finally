'use client'

import { useEffect, useRef, useState } from 'react'
import type { PriceData, PriceHistory } from '@/lib/types'

interface WatchlistItem {
  ticker: string
  price: number | null
  direction: string | null
}

interface WatchlistProps {
  items: WatchlistItem[]
  prices: Record<string, PriceData>
  priceHistory: PriceHistory
  flashTicker: Record<string, 'up' | 'down' | null>
  selectedTicker: string
  onSelect: (ticker: string) => void
  onRemove: (ticker: string) => void
  onAdd: (ticker: string) => Promise<{ status: string; message?: string }>
}

function Sparkline({ data }: { data: number[] }) {
  if (data.length < 2) {
    return <svg width="60" height="24" />
  }
  const min = Math.min(...data)
  const max = Math.max(...data)
  const range = max - min || 1
  const w = 60
  const h = 24
  const pts = data.map((v, i) => {
    const x = (i / (data.length - 1)) * w
    const y = h - ((v - min) / range) * (h - 4) - 2
    return `${x},${y}`
  })
  const isUp = data[data.length - 1] >= data[0]
  const color = isUp ? '#3fb950' : '#f85149'
  return (
    <svg width={w} height={h} style={{ overflow: 'visible' }}>
      <polyline points={pts.join(' ')} fill="none" stroke={color} strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  )
}

export default function Watchlist({
  items,
  prices,
  priceHistory,
  flashTicker,
  selectedTicker,
  onSelect,
  onRemove,
  onAdd,
}: WatchlistProps) {
  const [addInput, setAddInput] = useState('')
  const [addError, setAddError] = useState('')

  const handleAdd = async () => {
    const t = addInput.trim().toUpperCase()
    if (!t) return
    const result = await onAdd(t)
    if (result.status === 'ok') {
      setAddInput('')
      setAddError('')
    } else {
      setAddError(result.message || 'Failed to add ticker')
      setTimeout(() => setAddError(''), 3000)
    }
  }

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        background: '#161b22',
        borderRight: '1px solid #30363d',
      }}
    >
      <div className="panel-header">WATCHLIST</div>

      <div style={{ flex: 1, overflowY: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid #30363d' }}>
              <th style={{ padding: '4px 8px', textAlign: 'left', fontSize: '9px', color: '#8b949e', fontWeight: 400 }}>TICKER</th>
              <th style={{ padding: '4px 8px', textAlign: 'right', fontSize: '9px', color: '#8b949e', fontWeight: 400 }}>PRICE</th>
              <th style={{ padding: '4px 8px', textAlign: 'right', fontSize: '9px', color: '#8b949e', fontWeight: 400 }}>CHG%</th>
              <th style={{ padding: '4px 4px', textAlign: 'center', fontSize: '9px', color: '#8b949e', fontWeight: 400 }}>CHART</th>
              <th style={{ width: '20px' }} />
            </tr>
          </thead>
          <tbody>
            {items.map((item) => {
              const live = prices[item.ticker]
              const price = live?.price ?? item.price
              const pct = live?.change_percent ?? null
              const dir = live?.direction ?? item.direction
              const flash = flashTicker[item.ticker]
              const history = priceHistory[item.ticker] || []
              const isSelected = item.ticker === selectedTicker

              let flashClass = ''
              if (flash === 'up') flashClass = 'flash-green'
              else if (flash === 'down') flashClass = 'flash-red'

              return (
                <tr
                  key={item.ticker}
                  className={flashClass}
                  onClick={() => onSelect(item.ticker)}
                  style={{
                    cursor: 'pointer',
                    borderBottom: '1px solid #21262d',
                    background: isSelected ? '#1f2937' : 'transparent',
                  }}
                >
                  <td style={{ padding: '5px 8px' }}>
                    <span
                      style={{
                        color: isSelected ? '#ecad0a' : '#e6edf3',
                        fontWeight: isSelected ? 600 : 400,
                        fontSize: '12px',
                      }}
                    >
                      {item.ticker}
                    </span>
                  </td>
                  <td style={{ padding: '5px 8px', textAlign: 'right', fontSize: '12px' }}>
                    {price != null ? (
                      <span style={{ color: dir === 'up' ? '#3fb950' : dir === 'down' ? '#f85149' : '#e6edf3' }}>
                        ${price.toFixed(2)}
                      </span>
                    ) : (
                      <span style={{ color: '#8b949e' }}>--</span>
                    )}
                  </td>
                  <td style={{ padding: '5px 8px', textAlign: 'right', fontSize: '11px' }}>
                    {pct != null ? (
                      <span style={{ color: pct >= 0 ? '#3fb950' : '#f85149' }}>
                        {pct >= 0 ? '+' : ''}{pct.toFixed(2)}%
                      </span>
                    ) : (
                      <span style={{ color: '#8b949e' }}>--</span>
                    )}
                  </td>
                  <td style={{ padding: '2px 4px', textAlign: 'center' }}>
                    <Sparkline data={history} />
                  </td>
                  <td style={{ padding: '0 6px 0 2px', textAlign: 'center' }}>
                    <button
                      onClick={(e) => { e.stopPropagation(); onRemove(item.ticker) }}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: '#8b949e',
                        cursor: 'pointer',
                        fontSize: '12px',
                        padding: '2px 4px',
                        lineHeight: 1,
                      }}
                      title="Remove"
                    >
                      ×
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Add ticker */}
      <div style={{ padding: '8px', borderTop: '1px solid #30363d' }}>
        <div style={{ display: 'flex', gap: '4px' }}>
          <input
            className="terminal-input"
            style={{ flex: 1, textTransform: 'uppercase' }}
            placeholder="Add ticker…"
            value={addInput}
            onChange={(e) => setAddInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleAdd()}
            maxLength={10}
          />
          <button className="btn-ghost" onClick={handleAdd}>+</button>
        </div>
        {addError && (
          <div style={{ color: '#f85149', fontSize: '10px', marginTop: '4px' }}>{addError}</div>
        )}
      </div>
    </div>
  )
}
