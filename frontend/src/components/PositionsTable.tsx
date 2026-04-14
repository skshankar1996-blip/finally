'use client'

import type { Position } from '@/lib/types'

interface PositionsTableProps {
  positions: Position[]
  onSelectTicker?: (ticker: string) => void
}

export default function PositionsTable({ positions, onSelectTicker }: PositionsTableProps) {
  const sorted = [...positions].sort(
    (a, b) => b.quantity * b.current_price - a.quantity * a.current_price
  )

  if (sorted.length === 0) {
    return (
      <div style={{ padding: '16px', color: '#8b949e', fontSize: '11px', textAlign: 'center' }}>
        No positions yet
      </div>
    )
  }

  const col = (n: number) =>
    `${n >= 0 ? '+' : ''}${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

  return (
    <div style={{ overflowX: 'auto', height: '100%' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '480px' }}>
        <thead>
          <tr style={{ borderBottom: '1px solid #30363d' }}>
            {['TICKER', 'QTY', 'AVG COST', 'CURRENT', 'UNREAL P&L', 'CHG%'].map((h) => (
              <th
                key={h}
                style={{
                  padding: '4px 8px',
                  textAlign: h === 'TICKER' ? 'left' : 'right',
                  fontSize: '9px',
                  color: '#8b949e',
                  fontWeight: 400,
                  letterSpacing: '0.06em',
                  whiteSpace: 'nowrap',
                }}
              >
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((p) => (
            <tr
              key={p.ticker}
              onClick={() => onSelectTicker?.(p.ticker)}
              style={{
                borderBottom: '1px solid #21262d',
                cursor: onSelectTicker ? 'pointer' : 'default',
              }}
            >
              <td style={{ padding: '5px 8px', color: '#ecad0a', fontWeight: 600, fontSize: '12px' }}>
                {p.ticker}
              </td>
              <td style={{ padding: '5px 8px', textAlign: 'right', fontSize: '12px', color: '#e6edf3' }}>
                {p.quantity.toLocaleString('en-US', { maximumFractionDigits: 4 })}
              </td>
              <td style={{ padding: '5px 8px', textAlign: 'right', fontSize: '12px', color: '#8b949e' }}>
                ${p.avg_cost.toFixed(2)}
              </td>
              <td style={{ padding: '5px 8px', textAlign: 'right', fontSize: '12px', color: '#e6edf3' }}>
                ${p.current_price.toFixed(2)}
              </td>
              <td
                style={{
                  padding: '5px 8px',
                  textAlign: 'right',
                  fontSize: '12px',
                  color: p.unrealized_pnl >= 0 ? '#3fb950' : '#f85149',
                }}
              >
                {col(p.unrealized_pnl)}
              </td>
              <td
                style={{
                  padding: '5px 8px',
                  textAlign: 'right',
                  fontSize: '12px',
                  color: p.pnl_percent >= 0 ? '#3fb950' : '#f85149',
                }}
              >
                {p.pnl_percent >= 0 ? '+' : ''}{p.pnl_percent.toFixed(2)}%
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
