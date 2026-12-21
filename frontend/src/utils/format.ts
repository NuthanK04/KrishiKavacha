/** Formatting helpers. Prices are always shown with their real report date. */

const LOCALES: Record<string, string> = { en: 'en-IN', kn: 'kn-IN', hi: 'hi-IN' }

export function locale(lang: string | undefined): string {
  return LOCALES[(lang ?? 'en').slice(0, 2)] ?? 'en-IN'
}

/** ₹ amounts, Indian digit grouping (1,23,456). */
export function rupees(value: number | null | undefined, lang?: string, fraction = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return new Intl.NumberFormat(locale(lang), {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: Number.isInteger(value) ? 0 : Math.min(fraction, 2),
    maximumFractionDigits: fraction,
    numberingSystem: 'latn',
  }).format(value)
}

/** Per-kg price without currency symbol, e.g. "22" or "18.50". */
export function kgPrice(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(2)
}

export function percent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return '—'
  return `${Math.abs(value).toFixed(digits)}%`
}

/** Dates arrive as ISO "YYYY-MM-DD"; display without timezone drift. */
export function shortDate(iso: string | null | undefined, lang?: string): string {
  if (!iso) return '—'
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  const date = new Date(Date.UTC(y ?? 1970, (m ?? 1) - 1, d ?? 1))
  return new Intl.DateTimeFormat(locale(lang), {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
    numberingSystem: 'latn',
  }).format(date)
}

export function dateTime(iso: string | null | undefined, lang?: string): string {
  if (!iso) return '—'
  return new Intl.DateTimeFormat(locale(lang), {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Kolkata',
    numberingSystem: 'latn',
  }).format(new Date(iso))
}

export function commodityLabel(
  item: {
    name?: string
    commodity_name?: string
    kannada_name?: string | null
    hindi_name?: string | null
    commodity_kannada_name?: string | null
    commodity_hindi_name?: string | null
  },
  lang?: string,
): string {
  const name = item.commodity_name ?? item.name ?? ''
  const kn = item.commodity_kannada_name ?? item.kannada_name
  const hi = item.commodity_hindi_name ?? item.hindi_name
  if (lang?.startsWith('kn') && kn) return kn
  if (lang?.startsWith('hi') && hi) return hi
  return name
}
