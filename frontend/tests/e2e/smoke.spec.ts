import { expect, test } from '@playwright/test'

// Needs the backend on :8000 with demo data loaded (see playwright.config.ts).

test('home shows the rate board with dated, labelled prices', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  const board = page.locator('section[aria-labelledby="board-title"]')
  await expect(board.getByText(/APMC/)).toBeVisible()
  await expect(board.getByText(/₹/).first()).toBeVisible()
})

test('market prices page filters by search', async ({ page }) => {
  await page.goto('/prices?q=tomato')
  await expect(page.getByText(/prices$/)).toBeVisible()
})

test('language switch to Kannada', async ({ page, isMobile }) => {
  await page.goto('/')
  if (isMobile) await page.getByRole('button', { name: 'Menu' }).click()
  await page.getByRole('button', { name: 'ಕನ್ನಡ' }).first().click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'kn')
})

test('no horizontal scroll on mobile', async ({ page }) => {
  await page.goto('/')
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  expect(overflow).toBeLessThanOrEqual(1)
})
