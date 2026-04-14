'use client'

import { useEffect, useRef, useState } from 'react'
import type { ChatMessage, TradeExecution, WatchlistChange } from '@/lib/types'

interface ChatPanelProps {
  isOpen: boolean
  onToggle: () => void
}

let msgIdCounter = 0
const nextId = () => String(++msgIdCounter)

export default function ChatPanel({ isOpen, onToggle }: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: nextId(),
      role: 'assistant',
      content: "Hello! I'm FinAlly, your AI trading assistant. Ask me about your portfolio, get analysis, or tell me to execute trades.",
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages])

  const sendMessage = async () => {
    const text = input.trim()
    if (!text || loading) return
    setInput('')

    const userMsg: ChatMessage = { id: nextId(), role: 'user', content: text }
    setMessages((m) => [...m, userMsg])
    setLoading(true)

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      })
      const data = await res.json()
      const assistantMsg: ChatMessage = {
        id: nextId(),
        role: 'assistant',
        content: data.message,
        executed_trades: data.executed_trades,
        watchlist_changes: data.watchlist_changes?.filter(
          (c: WatchlistChange) => data.executed_trades?.length > 0 || c
        ),
        errors: data.errors,
      }
      setMessages((m) => [...m, assistantMsg])
    } catch {
      setMessages((m) => [
        ...m,
        { id: nextId(), role: 'assistant', content: 'Connection error. Please try again.' },
      ])
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) {
    return (
      <button
        onClick={onToggle}
        style={{
          position: 'fixed',
          right: '16px',
          bottom: '16px',
          background: '#753991',
          color: 'white',
          border: 'none',
          borderRadius: '50%',
          width: '44px',
          height: '44px',
          fontSize: '20px',
          cursor: 'pointer',
          boxShadow: '0 2px 12px rgba(117,57,145,0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
        title="Open AI Chat"
      >
        ✦
      </button>
    )
  }

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        background: '#161b22',
        borderLeft: '1px solid #30363d',
      }}
    >
      <div
        style={{
          padding: '6px 10px',
          borderBottom: '1px solid #30363d',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        <span style={{ fontSize: '10px', color: '#8b949e', fontWeight: 600, letterSpacing: '0.08em' }}>
          AI ASSISTANT
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '9px', color: '#753991' }}>✦ FINALLY</span>
          <button
            onClick={onToggle}
            style={{ background: 'none', border: 'none', color: '#8b949e', cursor: 'pointer', fontSize: '14px', padding: '0 2px' }}
          >
            ×
          </button>
        </div>
      </div>

      <div ref={scrollRef} style={{ flex: 1, overflowY: 'auto', padding: '8px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {messages.map((msg) => (
          <div key={msg.id}>
            <div
              style={{
                display: 'flex',
                justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start',
              }}
            >
              <div
                style={{
                  maxWidth: '90%',
                  padding: '7px 10px',
                  borderRadius: '6px',
                  fontSize: '12px',
                  lineHeight: '1.5',
                  background: msg.role === 'user' ? '#1f3a5f' : '#1a1f2a',
                  color: msg.role === 'user' ? '#a2c4e8' : '#e6edf3',
                  border: `1px solid ${msg.role === 'user' ? '#2d5a8e' : '#30363d'}`,
                }}
              >
                {msg.content}
              </div>
            </div>

            {/* Inline trade confirmations */}
            {msg.executed_trades && msg.executed_trades.length > 0 && (
              <div style={{ marginTop: '4px', marginLeft: '4px', display: 'flex', flexDirection: 'column', gap: '2px' }}>
                {msg.executed_trades.map((t: TradeExecution, i: number) => (
                  <div
                    key={i}
                    style={{
                      fontSize: '10px',
                      color: t.side === 'buy' ? '#3fb950' : '#f85149',
                      padding: '2px 6px',
                      background: 'rgba(63,185,80,0.08)',
                      borderLeft: `2px solid ${t.side === 'buy' ? '#3fb950' : '#f85149'}`,
                    }}
                  >
                    ✓ {t.side === 'buy' ? 'Bought' : 'Sold'} {t.quantity} {t.ticker} @ ${t.price.toFixed(2)}
                  </div>
                ))}
              </div>
            )}

            {/* Watchlist changes */}
            {msg.watchlist_changes && msg.watchlist_changes.length > 0 && (
              <div style={{ marginTop: '4px', marginLeft: '4px', display: 'flex', flexDirection: 'column', gap: '2px' }}>
                {msg.watchlist_changes.map((c: WatchlistChange, i: number) => (
                  <div
                    key={i}
                    style={{
                      fontSize: '10px',
                      color: '#8b949e',
                      padding: '2px 6px',
                      borderLeft: '2px solid #30363d',
                    }}
                  >
                    {c.action === 'add' ? '+ Added' : '- Removed'} {c.ticker} watchlist
                  </div>
                ))}
              </div>
            )}

            {/* Errors */}
            {msg.errors && msg.errors.length > 0 && (
              <div style={{ marginTop: '4px', marginLeft: '4px' }}>
                {msg.errors.map((e: string, i: number) => (
                  <div key={i} style={{ fontSize: '10px', color: '#f85149', padding: '2px 6px', borderLeft: '2px solid #f85149' }}>
                    ✗ {e}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div style={{ display: 'flex', justifyContent: 'flex-start' }}>
            <div
              style={{
                padding: '7px 12px',
                borderRadius: '6px',
                background: '#1a1f2a',
                border: '1px solid #30363d',
                fontSize: '12px',
                color: '#8b949e',
              }}
            >
              <span style={{ animation: 'pulse 1s infinite' }}>thinking…</span>
            </div>
          </div>
        )}
      </div>

      <div style={{ padding: '8px', borderTop: '1px solid #30363d' }}>
        <div style={{ display: 'flex', gap: '6px' }}>
          <input
            className="terminal-input"
            style={{ flex: 1 }}
            placeholder="Ask FinAlly…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && sendMessage()}
            disabled={loading}
          />
          <button
            className="btn-buy"
            onClick={sendMessage}
            disabled={loading || !input.trim()}
          >
            ↵
          </button>
        </div>
      </div>
    </div>
  )
}
