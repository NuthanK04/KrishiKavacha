import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'
import '@/lib/i18n'
import i18n from '@/lib/i18n'

// Recharts' ResponsiveContainer needs ResizeObserver, which jsdom lacks.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
} as unknown as typeof ResizeObserver

void i18n.changeLanguage('en')
afterEach(() => {
  cleanup()
  localStorage.clear()
  void i18n.changeLanguage('en')
})
