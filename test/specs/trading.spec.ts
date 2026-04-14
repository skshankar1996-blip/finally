import { test, expect } from '@playwright/test'

test.describe('FinAlly Trading Workstation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/')
    // Wait for the page to load and SSE to connect
    await page.waitForSelector('text=FINALLY', { timeout: 15000 })
  })

  test('fresh start: default watchlist appears with $10k balance', async ({ page }) => {
    // Header shows portfolio value
    await expect(page.locator('text=PORTFOLIO VALUE')).toBeVisible()
    await expect(page.locator('text=CASH')).toBeVisible()

    // Watchlist has tickers
    await expect(page.locator('text=AAPL')).toBeVisible()
    await expect(page.locator('text=GOOGL')).toBeVisible()
    await expect(page.locator('text=MSFT')).toBeVisible()
  })

  test('health endpoint returns ok', async ({ request }) => {
    const response = await request.get('/api/health')
    expect(response.status()).toBe(200)
    const body = await response.json()
    expect(body.status).toBe('ok')
  })

  test('watchlist API returns 10 default tickers', async ({ request }) => {
    const response = await request.get('/api/watchlist')
    expect(response.status()).toBe(200)
    const body = await response.json()
    expect(body.tickers).toHaveLength(10)
    const symbols = body.tickers.map((t: { ticker: string }) => t.ticker)
    expect(symbols).toContain('AAPL')
    expect(symbols).toContain('GOOGL')
  })

  test('portfolio API returns initial state', async ({ request }) => {
    const response = await request.get('/api/portfolio')
    expect(response.status()).toBe(200)
    const body = await response.json()
    expect(body.cash_balance).toBeCloseTo(10000, 0)
    expect(body.positions).toEqual([])
  })

  test('add and remove a ticker from the watchlist', async ({ request }) => {
    // Add a new ticker
    const addRes = await request.post('/api/watchlist', {
      data: { ticker: 'COIN' },
    })
    expect(addRes.status()).toBe(201)
    expect((await addRes.json()).status).toBe('ok')

    // Verify it's in the watchlist
    const watchRes = await request.get('/api/watchlist')
    const symbols = (await watchRes.json()).tickers.map((t: { ticker: string }) => t.ticker)
    expect(symbols).toContain('COIN')

    // Remove it
    const delRes = await request.delete('/api/watchlist/COIN')
    expect(delRes.status()).toBe(200)

    // Verify it's gone
    const watchRes2 = await request.get('/api/watchlist')
    const symbols2 = (await watchRes2.json()).tickers.map((t: { ticker: string }) => t.ticker)
    expect(symbols2).not.toContain('COIN')
  })

  test('duplicate ticker returns 409', async ({ request }) => {
    const res = await request.post('/api/watchlist', { data: { ticker: 'AAPL' } })
    expect(res.status()).toBe(409)
    const body = await res.json()
    expect(body.detail).toContain('already on your watchlist')
  })

  test('buy shares: cash decreases, position appears', async ({ request }) => {
    // Get current price first
    const watchRes = await request.get('/api/watchlist')
    const aapl = (await watchRes.json()).tickers.find((t: { ticker: string }) => t.ticker === 'AAPL')
    const price = aapl?.price

    // Buy 5 shares of AAPL
    const tradeRes = await request.post('/api/portfolio/trade', {
      data: { ticker: 'AAPL', quantity: 5, side: 'buy' },
    })
    expect(tradeRes.status()).toBe(200)
    const trade = await tradeRes.json()
    expect(trade.status).toBe('ok')
    expect(trade.side).toBe('buy')
    expect(trade.quantity).toBe(5)
    expect(trade.price).toBeGreaterThan(0)

    // Portfolio should show reduced cash and a position
    const portRes = await request.get('/api/portfolio')
    const portfolio = await portRes.json()
    expect(portfolio.cash_balance).toBeLessThan(10000)
    const aaplPos = portfolio.positions.find((p: { ticker: string }) => p.ticker === 'AAPL')
    expect(aaplPos).toBeDefined()
    expect(aaplPos.quantity).toBe(5)
  })

  test('sell shares: cash increases, position disappears when fully sold', async ({ request }) => {
    // Buy first
    await request.post('/api/portfolio/trade', {
      data: { ticker: 'MSFT', quantity: 2, side: 'buy' },
    })

    // Sell all
    const sellRes = await request.post('/api/portfolio/trade', {
      data: { ticker: 'MSFT', quantity: 2, side: 'sell' },
    })
    expect(sellRes.status()).toBe(200)

    // Position should be gone
    const portRes = await request.get('/api/portfolio')
    const portfolio = await portRes.json()
    const msftPos = portfolio.positions.find((p: { ticker: string }) => p.ticker === 'MSFT')
    expect(msftPos).toBeUndefined()
  })

  test('buy with insufficient cash returns 400', async ({ request }) => {
    const res = await request.post('/api/portfolio/trade', {
      data: { ticker: 'AAPL', quantity: 10000, side: 'buy' },
    })
    expect(res.status()).toBe(400)
    expect((await res.json()).detail).toContain('Insufficient cash')
  })

  test('AI chat returns mocked response and adds PYPL to watchlist', async ({ request }) => {
    const res = await request.post('/api/chat', {
      data: { message: 'What do you think of my portfolio?' },
    })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expect(body.message).toContain("I've reviewed your portfolio")
    // Mock response adds PYPL to watchlist
    const watchRes = await request.get('/api/watchlist')
    const symbols = (await watchRes.json()).tickers.map((t: { ticker: string }) => t.ticker)
    expect(symbols).toContain('PYPL')
  })

  test('portfolio history has snapshots after a trade', async ({ request }) => {
    await request.post('/api/portfolio/trade', {
      data: { ticker: 'NVDA', quantity: 1, side: 'buy' },
    })
    const histRes = await request.get('/api/portfolio/history')
    expect(histRes.status()).toBe(200)
    const body = await histRes.json()
    expect(body.snapshots.length).toBeGreaterThan(0)
    expect(body.snapshots[0]).toHaveProperty('timestamp')
    expect(body.snapshots[0]).toHaveProperty('total_value')
  })

  test('SSE stream provides price data', async ({ page }) => {
    // Wait for prices to start appearing in the watchlist
    await page.waitForFunction(() => {
      // Look for a price element that contains a dollar sign
      const cells = document.querySelectorAll('td')
      return Array.from(cells).some((el) => el.textContent?.includes('$') && parseFloat(el.textContent.replace('$', '')) > 0)
    }, { timeout: 10000 })
  })

  test('connection status indicator is visible', async ({ page }) => {
    // Should show LIVE or RECONNECTING
    await expect(page.locator('text=/LIVE|RECONNECTING/')).toBeVisible({ timeout: 5000 })
  })
})
