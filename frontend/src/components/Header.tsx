'use client'

import type { ConnectionStatus } from '@/lib/types'

interface HeaderProps {
  totalValue: number
  cashBalance: number
  connectionStatus: ConnectionStatus
}

const statusColors: Record<ConnectionStatus, string> = {
  connected: '#3fb950',
  reconnecting: '#ecad0a',
  disconnected: '#f85149',
}

const statusLabels: Record<ConnectionStatus, string> = {
  connected: 'LIVE',
  reconnecting: 'RECONNECTING',
  disconnected: 'OFFLINE',
}

export default function Header({ totalValue, cashBalance, connectionStatus }: HeaderProps) {
  const fmt = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

  return (
    <header
      style={{
        background: '#161b22',
        borderBottom: '1px solid #30363d',
        padding: '0 16px',
        height: '42px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexShrink: 0,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
        <span style={{ color: '#ecad0a', fontWeight: 700, fontSize: '15px', letterSpacing: '0.05em' }}>
          FIN<span style={{ color: '#209dd7' }}>ALLY</span>
        </span>
        <span style={{ color: '#8b949e', fontSize: '10px' }}>AI TRADING WORKSTATION</span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '9px', color: '#8b949e', letterSpacing: '0.08em' }}>PORTFOLIO VALUE</div>
          <div style={{ fontSize: '16px', fontWeight: 600, color: '#e6edf3' }}>
            ${fmt(totalValue)}
          </div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '9px', color: '#8b949e', letterSpacing: '0.08em' }}>CASH</div>
          <div style={{ fontSize: '14px', color: '#ecad0a' }}>${fmt(cashBalance)}</div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <div
            style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              backgroundColor: statusColors[connectionStatus],
              boxShadow: `0 0 6px ${statusColors[connectionStatus]}`,
            }}
          />
          <span style={{ fontSize: '10px', color: statusColors[connectionStatus], letterSpacing: '0.06em' }}>
            {statusLabels[connectionStatus]}
          </span>
        </div>
      </div>
    </header>
  )
}
