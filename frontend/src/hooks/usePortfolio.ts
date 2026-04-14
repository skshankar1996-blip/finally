'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import type { Portfolio, PortfolioSnapshot } from '@/lib/types'

interface TradePayload {
  ticker: string
  quantity: number
  side: 'buy' | 'sell'
}

interface TradeResult {
  status: string
  message?: string
  ticker?: string
  side?: string
  quantity?: number
  price?: number
  total_cost?: number
}

export function usePortfolio() {
  const [portfolio, setPortfolio] = useState<Portfolio>({
    cash_balance: 10000,
    total_value: 10000,
    positions: [],
  })
  const [history, setHistory] = useState<PortfolioSnapshot[]>([])
  const [loading, setLoading] = useState(false)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const fetchPortfolio = useCallback(async () => {
    try {
      const res = await fetch('/api/portfolio')
      if (res.ok) {
        const data = await res.json()
        setPortfolio(data)
      }
    } catch {
      // ignore network errors
    }
  }, [])

  const fetchHistory = useCallback(async () => {
    try {
      const res = await fetch('/api/portfolio/history')
      if (res.ok) {
        const data = await res.json()
        setHistory(data.snapshots || [])
      }
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    fetchPortfolio()
    fetchHistory()
    pollRef.current = setInterval(() => {
      fetchHistory()
    }, 30000)
    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [fetchPortfolio, fetchHistory])

  const executeTrade = useCallback(
    async (payload: TradePayload): Promise<TradeResult> => {
      setLoading(true)
      try {
        const res = await fetch('/api/portfolio/trade', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
        const data = await res.json()
        if (res.ok) {
          await fetchPortfolio()
          await fetchHistory()
        }
        return data
      } catch {
        return { status: 'error', message: 'Network error' }
      } finally {
        setLoading(false)
      }
    },
    [fetchPortfolio, fetchHistory]
  )

  return { portfolio, history, loading, executeTrade, refresh: fetchPortfolio }
}
