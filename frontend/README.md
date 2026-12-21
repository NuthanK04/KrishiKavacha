# KrishiKavach frontend

React 19 + TypeScript + Vite 8 + Tailwind CSS 4, with shadcn-style components on Radix,
TanStack Query, React Hook Form + Zod, Recharts and i18next (Kannada, Hindi, English).

```powershell
npm install
npm run dev          # http://localhost:5173, proxies /api to http://127.0.0.1:8000
npm test             # Vitest + React Testing Library
npm run lint         # ESLint
npm run format       # Prettier
npm run typecheck
npm run build        # production build in dist/
npm run test:e2e     # Playwright smoke tests (needs backend + `npx playwright install chromium`)
```

Set `VITE_API_BASE_URL` (see `.env.example`) when the API is on another domain.

## Structure

| Folder                  | Contents                                                              |
| ----------------------- | --------------------------------------------------------------------- |
| `src/pages`             | One file per route; `admin/` for the admin console                    |
| `src/components/ui`     | Buttons, form controls, feedback states, tabs/dialog/switch/accordion |
| `src/components/market` | Rate board, price table, crop-market picker, offer form and result    |
| `src/components/layout` | Header, footer, language switcher                                     |
| `src/locales`           | `en.json`, `kn.json`, `hi.json`; Kannada and Hindi load on demand     |
| `src/services`          | Axios client (token refresh), typed endpoint functions                |

Design: brand greens and turmeric yellow from the brief, Atkinson Hyperlegible Next
for Latin text with Noto Sans Kannada/Devanagari, tabular figures for every price,
48 px minimum touch targets. The home page hero is styled as an APMC rate board.
Demo data and stale prices are always labelled.
