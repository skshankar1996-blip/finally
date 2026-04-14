'use client'

/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useRef } from 'react'

interface MainChartProps {
  ticker: string
  priceHistory: number[]
  currentPrice: number | null
}

export default function MainChart({ ticker, priceHistory, currentPrice }: MainChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<any>(null)
  const seriesRef = useRef<any>(null)

  useEffect(() => {
    if (!containerRef.current) return

    let chart: any

    import('lightweight-charts').then(({ createChart, ColorType }) => {
      if (!containerRef.current) return
      if (chartRef.current) {
        chartRef.current.remove()
        chartRef.current = null
      }

      chart = createChart(containerRef.current, {
        layout: {
          background: { type: ColorType.Solid, color: '#0d1117' },
          textColor: '#8b949e',
        },
        grid: {
          vertLines: { color: '#21262d' },
          horzLines: { color: '#21262d' },
        },
        crosshair: { mode: 1 },
        rightPriceScale: {
          borderColor: '#30363d',
          textColor: '#8b949e',
        },
        timeScale: {
          borderColor: '#30363d',
          timeVisible: true,
          secondsVisible: false,
        },
        width: containerRef.current.clientWidth,
        height: containerRef.current.clientHeight,
      })

      const series = chart.addAreaSeries({
        lineColor: '#209dd7',
        topColor: 'rgba(32, 157, 215, 0.2)',
        bottomColor: 'rgba(32, 157, 215, 0.01)',
        lineWidth: 2,
        crosshairMarkerRadius: 4,
        priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
      })

      chartRef.current = chart
      seriesRef.current = series

      // Populate with existing history
      if (priceHistory.length > 0) {
        const now = Math.floor(Date.now() / 1000)
        const data = priceHistory.map((price, i) => ({
          time: now - (priceHistory.length - 1 - i),
          value: price,
        }))
        series.setData(data)
        chart.timeScale().fitContent()
      }

      // Resize observer
      const ro = new ResizeObserver(() => {
        if (containerRef.current && chart) {
          chart.applyOptions({
            width: containerRef.current.clientWidth,
            height: containerRef.current.clientHeight,
          })
        }
      })
      ro.observe(containerRef.current)
    })

    return () => {
      if (chartRef.current) {
        chartRef.current.remove()
        chartRef.current = null
        seriesRef.current = null
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker])

  // Update with new price point
  useEffect(() => {
    if (!seriesRef.current || priceHistory.length === 0) return
    const lastPrice = priceHistory[priceHistory.length - 1]
    const time = Math.floor(Date.now() / 1000)
    try {
      seriesRef.current.update({ time, value: lastPrice })
    } catch {
      // ignore duplicate time errors
    }
  }, [priceHistory])

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', background: '#0d1117' }}>
      <div
        style={{
          padding: '6px 10px',
          borderBottom: '1px solid #30363d',
          display: 'flex',
          alignItems: 'center',
          gap: '12px',
        }}
      >
        <span style={{ color: '#ecad0a', fontWeight: 600, fontSize: '14px' }}>{ticker}</span>
        {currentPrice != null && (
          <span style={{ color: '#e6edf3', fontSize: '16px', fontWeight: 600 }}>
            ${currentPrice.toFixed(2)}
          </span>
        )}
        <span style={{ color: '#8b949e', fontSize: '9px', marginLeft: 'auto', letterSpacing: '0.08em' }}>
          PRICE CHART · SINCE SESSION START
        </span>
      </div>
      <div ref={containerRef} style={{ flex: 1 }} />
    </div>
  )
}
