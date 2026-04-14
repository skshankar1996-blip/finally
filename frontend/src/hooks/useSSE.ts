'use client'

import { useEffect, useRef, useState, useCallback } from 'react'
import type { ConnectionStatus, PriceData, PriceHistory } from '@/lib/types'

const MAX_HISTORY = 60

export interface SSEState {
  prices: Record<string, PriceData>
  priceHistory: PriceHistory
  flashTicker: Record<string, 'up' | 'down' | null>
  connectionStatus: ConnectionStatus
}

export function useSSE(): SSEState {
  const [prices, setPrices] = useState<Record<string, PriceData>>({})
  const [priceHistory, setPriceHistory] = useState<PriceHistory>({})
  const [flashTicker, setFlashTicker] = useState<Record<string, 'up' | 'down' | null>>({})
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('disconnected')
  const esRef = useRef<EventSource | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const prevPricesRef = useRef<Record<string, number>>({})

  const connect = useCallback(() => {
    if (esRef.current) {
      esRef.current.close()
    }

    setConnectionStatus('reconnecting')
    const es = new EventSource('/api/stream/prices')
    esRef.current = es

    es.onopen = () => {
      setConnectionStatus('connected')
    }

    es.onmessage = (event) => {
      try {
        const data: Record<string, PriceData> = JSON.parse(event.data)

        setPrices(data)

        // Track price changes for flash animation
        const flashes: Record<string, 'up' | 'down' | null> = {}
        for (const [ticker, update] of Object.entries(data)) {
          const prev = prevPricesRef.current[ticker]
          if (prev !== undefined && prev !== update.price) {
            flashes[ticker] = update.price > prev ? 'up' : 'down'
          }
          prevPricesRef.current[ticker] = update.price
        }

        if (Object.keys(flashes).length > 0) {
          setFlashTicker((f) => ({ ...f, ...flashes }))
          // Clear flash after animation completes
          setTimeout(() => {
            setFlashTicker((f) => {
              const next = { ...f }
              for (const k of Object.keys(flashes)) next[k] = null
              return next
            })
          }, 700)
        }

        // Accumulate price history per ticker
        setPriceHistory((hist) => {
          const next = { ...hist }
          for (const [ticker, update] of Object.entries(data)) {
            const existing = next[ticker] || []
            next[ticker] = [...existing.slice(-MAX_HISTORY + 1), update.price]
          }
          return next
        })
      } catch {
        // Ignore parse errors
      }
    }

    es.onerror = () => {
      setConnectionStatus('reconnecting')
      es.close()
      esRef.current = null
      reconnectTimer.current = setTimeout(connect, 2000)
    }
  }, [])

  useEffect(() => {
    connect()
    return () => {
      esRef.current?.close()
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
    }
  }, [connect])

  return { prices, priceHistory, flashTicker, connectionStatus }
}
