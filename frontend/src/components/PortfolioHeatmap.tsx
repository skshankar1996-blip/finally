'use client'

import { Treemap, ResponsiveContainer, Tooltip } from 'recharts'
import type { Position } from '@/lib/types'

interface PortfolioHeatmapProps {
  positions: Position[]
  totalValue: number
}

function pnlColor(pct: number): string {
  const clamped = Math.max(-15, Math.min(15, pct))
  if (clamped >= 0) {
    const intensity = Math.min(1, clamped / 10)
    const r = Math.round(15 + (63 - 15) * intensity)
    const g = Math.round(50 + (185 - 50) * intensity)
    const b = Math.round(30 + (80 - 30) * intensity)
    return `rgb(${r}, ${g}, ${b})`
  } else {
    const intensity = Math.min(1, -clamped / 10)
    const r = Math.round(80 + (248 - 80) * intensity)
    const g = Math.round(30 + (81 - 30) * intensity)
    const b = Math.round(30 + (73 - 30) * intensity)
    return `rgb(${r}, ${g}, ${b})`
  }
}

const CustomContent = (props: {
  x?: number; y?: number; width?: number; height?: number;
  ticker?: string; pnl_percent?: number; value?: number
}) => {
  const { x = 0, y = 0, width = 0, height = 0, ticker = '', pnl_percent = 0 } = props
  if (width < 20 || height < 20) return null
  const bg = pnlColor(pnl_percent)
  const sign = pnl_percent >= 0 ? '+' : ''
  return (
    <g>
      <rect x={x + 1} y={y + 1} width={width - 2} height={height - 2} fill={bg} rx={2} />
      <text
        x={x + width / 2}
        y={y + height / 2 - (height > 40 ? 8 : 0)}
        textAnchor="middle"
        dominantBaseline="middle"
        fill="rgba(255,255,255,0.9)"
        fontSize={Math.min(14, Math.max(9, width / 6))}
        fontWeight={600}
      >
        {ticker}
      </text>
      {height > 40 && (
        <text
          x={x + width / 2}
          y={y + height / 2 + 10}
          textAnchor="middle"
          dominantBaseline="middle"
          fill="rgba(255,255,255,0.7)"
          fontSize={Math.min(11, Math.max(8, width / 8))}
        >
          {sign}{pnl_percent.toFixed(1)}%
        </text>
      )}
    </g>
  )
}

const HeatmapTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload: Position & { size: number } }> }) => {
  if (active && payload?.[0]) {
    const d = payload[0].payload
    return (
      <div style={{ background: '#1f2937', border: '1px solid #30363d', padding: '8px 12px', fontSize: '11px', borderRadius: '3px' }}>
        <div style={{ color: '#ecad0a', fontWeight: 600, marginBottom: '4px' }}>{d.ticker}</div>
        <div style={{ color: '#8b949e' }}>{d.quantity} shares @ ${d.avg_cost.toFixed(2)}</div>
        <div style={{ color: '#8b949e' }}>Current: ${d.current_price.toFixed(2)}</div>
        <div style={{ color: d.pnl_percent >= 0 ? '#3fb950' : '#f85149' }}>
          P&L: ${d.unrealized_pnl.toFixed(2)} ({d.pnl_percent >= 0 ? '+' : ''}{d.pnl_percent.toFixed(2)}%)
        </div>
      </div>
    )
  }
  return null
}

export default function PortfolioHeatmap({ positions, totalValue }: PortfolioHeatmapProps) {
  if (positions.length === 0) {
    return (
      <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#8b949e', fontSize: '11px' }}>
        No positions
      </div>
    )
  }

  const data = positions.map((p) => ({
    ...p,
    name: p.ticker,
    size: p.quantity * p.current_price,
  }))

  return (
    <ResponsiveContainer width="100%" height="100%">
      <Treemap
        data={data}
        dataKey="size"
        content={<CustomContent />}
      >
        <Tooltip content={<HeatmapTooltip />} />
      </Treemap>
    </ResponsiveContainer>
  )
}
