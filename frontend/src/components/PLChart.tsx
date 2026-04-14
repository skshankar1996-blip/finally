'use client'

import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts'
import type { PortfolioSnapshot } from '@/lib/types'

interface PLChartProps {
  snapshots: PortfolioSnapshot[]
}

function fmt(ts: string) {
  try {
    const d = new Date(ts)
    return d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ts
  }
}

const CustomTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ value: number }> }) => {
  if (active && payload && payload.length) {
    return (
      <div
        style={{
          background: '#1f2937',
          border: '1px solid #30363d',
          padding: '6px 10px',
          fontSize: '11px',
          color: '#e6edf3',
          borderRadius: '3px',
        }}
      >
        ${payload[0].value.toLocaleString('en-US', { minimumFractionDigits: 2 })}
      </div>
    )
  }
  return null
}

export default function PLChart({ snapshots }: PLChartProps) {
  if (snapshots.length < 2) {
    return (
      <div
        style={{
          height: '100%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#8b949e',
          fontSize: '11px',
        }}
      >
        Awaiting data…
      </div>
    )
  }

  const data = snapshots.map((s) => ({ time: fmt(s.timestamp), value: s.total_value }))
  const baseline = snapshots[0].total_value
  const min = Math.min(...snapshots.map((s) => s.total_value))
  const max = Math.max(...snapshots.map((s) => s.total_value))
  const padding = (max - min) * 0.1 || 100

  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid strokeDasharray="2 4" stroke="#21262d" />
        <XAxis
          dataKey="time"
          tick={{ fill: '#8b949e', fontSize: 9 }}
          tickLine={false}
          axisLine={{ stroke: '#30363d' }}
          interval="preserveStartEnd"
        />
        <YAxis
          domain={[min - padding, max + padding]}
          tick={{ fill: '#8b949e', fontSize: 9 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v) => `$${(v / 1000).toFixed(1)}k`}
          width={44}
        />
        <Tooltip content={<CustomTooltip />} />
        <ReferenceLine y={baseline} stroke="#30363d" strokeDasharray="3 3" />
        <Line
          type="monotone"
          dataKey="value"
          stroke="#209dd7"
          strokeWidth={1.5}
          dot={false}
          activeDot={{ r: 3, fill: '#209dd7' }}
        />
      </LineChart>
    </ResponsiveContainer>
  )
}
