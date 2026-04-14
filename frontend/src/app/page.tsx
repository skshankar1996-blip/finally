'use client'

import { useState } from 'react'
import dynamic from 'next/dynamic'
import Header from '@/components/Header'
import Watchlist from '@/components/Watchlist'
import PLChart from '@/components/PLChart'
import PositionsTable from '@/components/PositionsTable'
import TradeBar from '@/components/TradeBar'
import ChatPanel from '@/components/ChatPanel'
import PortfolioHeatmap from '@/components/PortfolioHeatmap'
import { useSSE } from '@/hooks/useSSE'
import { usePortfolio } from '@/hooks/usePortfolio'
import { useWatchlist } from '@/hooks/useWatchlist'

// MainChart uses TradingView which is canvas-based — disable SSR
const MainChart = dynamic(() => import('@/components/MainChart'), { ssr: false })

export default function TradingWorkstation() {
  const [selectedTicker, setSelectedTicker] = useState('AAPL')
  const [chatOpen, setChatOpen] = useState(true)

  const { prices, priceHistory, flashTicker, connectionStatus } = useSSE()
  const { portfolio, history, loading: tradeLoading, executeTrade, refresh: refreshPortfolio } = usePortfolio()
  const { watchlist, addTicker, removeTicker } = useWatchlist()

  const handleTrade = async (ticker: string, quantity: number, side: 'buy' | 'sell') => {
    const result = await executeTrade({ ticker, quantity, side })
    return result
  }

  const selectedHistory = priceHistory[selectedTicker] || []
  const selectedPrice = prices[selectedTicker]?.price ?? null

  const CHAT_WIDTH = 280

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden', background: '#0d1117' }}>
      {/* Header */}
      <Header
        totalValue={portfolio.total_value}
        cashBalance={portfolio.cash_balance}
        connectionStatus={connectionStatus}
      />

      {/* Main layout */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden', minHeight: 0 }}>
        {/* Left: Watchlist */}
        <div style={{ width: '260px', flexShrink: 0, overflow: 'hidden' }}>
          <Watchlist
            items={watchlist}
            prices={prices}
            priceHistory={priceHistory}
            flashTicker={flashTicker}
            selectedTicker={selectedTicker}
            onSelect={setSelectedTicker}
            onRemove={removeTicker}
            onAdd={addTicker}
          />
        </div>

        {/* Center: Chart + Heatmap + Bottom bar */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
          {/* Top half: Chart + Heatmap side by side */}
          <div style={{ flex: 1, display: 'flex', overflow: 'hidden', minHeight: 0 }}>
            {/* Main chart */}
            <div style={{ flex: 2, borderRight: '1px solid #30363d', overflow: 'hidden' }}>
              <MainChart
                ticker={selectedTicker}
                priceHistory={selectedHistory}
                currentPrice={selectedPrice}
              />
            </div>

            {/* Portfolio heatmap */}
            <div style={{ width: '220px', flexShrink: 0, overflow: 'hidden', background: '#0d1117' }}>
              <div className="panel-header" style={{ borderBottom: '1px solid #30363d' }}>PORTFOLIO HEATMAP</div>
              <div style={{ height: 'calc(100% - 29px)' }}>
                <PortfolioHeatmap
                  positions={portfolio.positions}
                  totalValue={portfolio.total_value}
                />
              </div>
            </div>
          </div>

          {/* Bottom half: Positions + P&L Chart */}
          <div style={{ height: '180px', flexShrink: 0, display: 'flex', borderTop: '1px solid #30363d' }}>
            {/* Positions table */}
            <div style={{ flex: 1, overflow: 'hidden', borderRight: '1px solid #30363d' }}>
              <div className="panel-header">POSITIONS</div>
              <div style={{ height: 'calc(100% - 29px)', overflowY: 'auto' }}>
                <PositionsTable
                  positions={portfolio.positions}
                  onSelectTicker={setSelectedTicker}
                />
              </div>
            </div>

            {/* P&L chart */}
            <div style={{ width: '280px', flexShrink: 0, overflow: 'hidden' }}>
              <div className="panel-header">PORTFOLIO P&L</div>
              <div style={{ height: 'calc(100% - 29px)' }}>
                <PLChart snapshots={history} />
              </div>
            </div>
          </div>

          {/* Trade bar */}
          <TradeBar
            selectedTicker={selectedTicker}
            onTrade={handleTrade}
            loading={tradeLoading}
          />
        </div>

        {/* Right: Chat panel */}
        {chatOpen && (
          <div style={{ width: `${CHAT_WIDTH}px`, flexShrink: 0, overflow: 'hidden' }}>
            <ChatPanel isOpen={chatOpen} onToggle={() => setChatOpen(false)} />
          </div>
        )}
      </div>

      {/* Chat toggle button when closed */}
      {!chatOpen && (
        <ChatPanel isOpen={false} onToggle={() => setChatOpen(true)} />
      )}
    </div>
  )
}
