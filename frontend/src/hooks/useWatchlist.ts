'use client'

import { useCallback, useEffect, useState } from 'react'
import type { WatchlistTicker } from '@/lib/types'

export function useWatchlist() {
  const [watchlist, setWatchlist] = useState<WatchlistTicker[]>([])
  const [loading, setLoading] = useState(false)

  const fetchWatchlist = useCallback(async () => {
    try {
      const res = await fetch('/api/watchlist')
      if (res.ok) {
        const data = await res.json()
        setWatchlist(data.tickers || [])
      }
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    fetchWatchlist()
  }, [fetchWatchlist])

  const addTicker = useCallback(
    async (ticker: string): Promise<{ status: string; message?: string }> => {
      setLoading(true)
      try {
        const res = await fetch('/api/watchlist', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ticker }),
        })
        const data = await res.json()
        if (res.ok) await fetchWatchlist()
        return data
      } catch {
        return { status: 'error', message: 'Network error' }
      } finally {
        setLoading(false)
      }
    },
    [fetchWatchlist]
  )

  const removeTicker = useCallback(
    async (ticker: string): Promise<void> => {
      try {
        await fetch(`/api/watchlist/${ticker}`, { method: 'DELETE' })
        await fetchWatchlist()
      } catch {
        // ignore
      }
    },
    [fetchWatchlist]
  )

  return { watchlist, loading, addTicker, removeTicker, refresh: fetchWatchlist }
}
