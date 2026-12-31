import { expect, test, type Page } from '@playwright/test'

async function openLab(page: Page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Explore the movement.' })).toBeVisible()
  await expect(page.getByLabel('Dance style')).toBeEnabled()
}

async function chooseDraft(page: Page, name: string) {
  const card = page.locator('.option-card').filter({ hasText: name }).first()
  await expect(card).toBeVisible()
  await card.getByRole('button', { name: /Explore draft/ }).click()
}

async function selectStyle(page: Page, name: string) {
  await page.getByRole('button', { name: new RegExp(name) }).first().click()
  await expect(page.getByLabel('Dance style')).toHaveValue(name === 'Argentine Tango' ? 'argentine-tango' : name === 'West Coast Swing' ? 'west-coast-swing' : 'salsa-on1')
  await expect(page.getByRole('heading', { name: name === 'Argentine Tango' ? 'Neutral embrace' : 'Closed position' })).toBeVisible()
}

test('tango: neutral through parallel walking to cruzada, then inspect its continuation', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'Argentine Tango')
  await chooseDraft(page, 'Weight change')
  await chooseDraft(page, 'Prepare salida')
  await chooseDraft(page, 'Side step')
  await chooseDraft(page, 'Parallel walk')
  await chooseDraft(page, 'Cruzada from parallel walk')
  await expect(page.getByRole('heading', { name: 'Cruzada from parallel system' })).toBeVisible()
  await expect(page.locator('.option-list')).toContainText('Walk out of cruzada')
})

test('WCS: complete a six-count pattern to anchor-ready and continue with another pattern', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'West Coast Swing')
  await chooseDraft(page, 'Starter step')
  await chooseDraft(page, 'Throwout to open connection')
  await chooseDraft(page, 'Sugar push')
  await chooseDraft(page, 'Complete anchor')
  await expect(page.getByRole('heading', { name: 'Anchor-ready state' })).toBeVisible()
  await expect(page.locator('.option-list')).toContainText('Sugar push from anchor')
})

test('Salsa On1: navigate through cross-body lead and inspect its continuations', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'Salsa On1')
  await chooseDraft(page, 'Open to single-hand hold')
  await chooseDraft(page, 'On1 basic step')
  await chooseDraft(page, 'Cross-body lead')
  await expect(page.getByRole('heading', { name: 'Cross-body lead complete' })).toBeVisible()
  await expect(page.locator('.option-list')).toContainText('Cross-body inside turn')
  await expect(page.locator('.option-list')).toContainText('Cross-body outside turn')
})

test('a handhold change cannot be chained from a single-hand state', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'Salsa On1')
  await chooseDraft(page, 'Open to single-hand hold')
  await expect(page.locator('.option-card')).not.toContainText('Hammerlock')
  await expect(page.locator('.option-card')).not.toContainText('Establish two-hand hold')
})

test('an eight-count whip is not offered from a six-count pattern state', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'West Coast Swing')
  await chooseDraft(page, 'Starter step')
  await chooseDraft(page, 'Throwout to open connection')
  await chooseDraft(page, 'Sugar push')
  await expect(page.locator('.option-list')).toContainText('Complete anchor')
  await expect(page.locator('.option-list')).not.toContainText('Basic whip')
})

test('draft material is marked and excluded from verified pathfinding', async ({ page }) => {
  await openLab(page)
  await expect(page.locator('.verification-badge').first()).toContainText('Draft')
  await chooseDraft(page, 'Weight change')
  await expect(page.getByText('Instructor review needed.')).toBeVisible()
  const response = await page.request.post(process.env.PLAYWRIGHT_API_URL ?? 'http://localhost:8001/graphql', { data: { query: `query Paths {
    verified: validPaths(fromStateId:"tango-neutral",toStateId:"tango-cruzada-parallel",onlyVerified:true) { paths { states { id } } }
    exploratory: validPaths(fromStateId:"tango-neutral",toStateId:"tango-cruzada-parallel",onlyVerified:false) { paths { states { id } } }
  }` } })
  const payload = await response.json()
  expect(payload.data.verified.paths).toHaveLength(0)
  expect(payload.data.exploratory.paths.length).toBeGreaterThan(0)
})

test('verified mode is visibly isolated and handles an empty verified curriculum', async ({ page }) => {
  await openLab(page)
  await expect(page.getByRole('button', { name: 'Draft exploration' })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('.option-card').first()).toBeVisible()
  await page.getByRole('button', { name: 'Verified mode' }).click()
  await expect(page.getByRole('button', { name: 'Verified mode' })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByText('No verified transitions are available')).toBeVisible()
  await expect(page.locator('.option-card')).toHaveCount(0)
  await expect(page.getByText(/65 transitions are Draft/)).toBeVisible()
})

test('selected movement details explain source, response, outcome and next options', async ({ page }) => {
  await openLab(page)
  await page.locator('.option-open').first().click()
  await expect(page.getByText('STARTING PHYSICAL STATE')).toBeVisible()
  await expect(page.getByText('EXPECTED FOLLOWER RESPONSE')).toBeVisible()
  await expect(page.getByText('RESULTING PHYSICAL STATE')).toBeVisible()
  await expect(page.getByText('COMPATIBILITY EXPLANATION')).toBeVisible()
  await expect(page.getByText('COMPATIBLE NEXT TRANSITIONS')).toBeVisible()
  await expect(page.getByText('Instructor review needed.')).toBeVisible()
})

test('undo, reset and dance switching preserve a consistent trail', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'Argentine Tango')
  await chooseDraft(page, 'Weight change')
  await chooseDraft(page, 'Prepare salida')
  await expect(page.locator('.trail-length')).toHaveText('3 states')
  await page.getByRole('button', { name: 'Undo last transition' }).click()
  await expect(page.locator('.trail-length')).toHaveText('2 states')
  await page.locator('.reset-button').click()
  await expect(page.locator('.trail-length')).toHaveText('1 state')
  await selectStyle(page, 'Salsa On1')
  await expect(page.getByRole('heading', { name: 'Closed position' })).toBeVisible()
  await expect(page.locator('.trail-length')).toHaveText('1 state')
})

test('main controls have accessible names and page has no browser errors', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
  await openLab(page)
  await expect(page.getByRole('main')).toBeVisible()
  const audit = await page.evaluate(() => ({
    unnamedButtons: [...document.querySelectorAll('button')]
      .filter((button) => !button.getAttribute('aria-label') && !button.innerText.trim())
      .map((button) => button.outerHTML),
    unlabeledInputs: [...document.querySelectorAll('input, select, textarea')]
      .filter((input) => !input.getAttribute('aria-label') && !input.closest('label') && !input.id)
      .map((input) => input.outerHTML),
    imagesWithoutAlt: [...document.querySelectorAll('img:not([alt])')].length,
  }))
  expect(audit.unnamedButtons).toEqual([])
  expect(audit.unlabeledInputs).toEqual([])
  expect(audit.imagesWithoutAlt).toBe(0)
  expect(errors).toEqual([])
})

test('reloading keeps the graph available and changing dance resets the combination', async ({ page }) => {
  await openLab(page)
  await selectStyle(page, 'Argentine Tango')
  await chooseDraft(page, 'Weight change')
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Explore the movement.' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Neutral embrace' })).toBeVisible()
  await selectStyle(page, 'West Coast Swing')
  await expect(page.getByRole('heading', { name: 'Closed position' })).toBeVisible()
  await expect(page.locator('.trail-length')).toHaveText('1 state')
})
