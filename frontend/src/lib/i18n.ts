import i18n from 'i18next'
import LanguageDetector from 'i18next-browser-languagedetector'
import { initReactI18next } from 'react-i18next'
import en from '@/locales/en.json'

export const LANGUAGES = [
  { code: 'kn', label: 'ಕನ್ನಡ' },
  { code: 'hi', label: 'हिंदी' },
  { code: 'en', label: 'English' },
] as const

// English ships in the main bundle as the fallback; Kannada and Hindi are
// fetched only when used, so each visitor downloads a single extra language.
const loaders: Record<string, () => Promise<{ default: Record<string, unknown> }>> = {
  kn: () => import('@/locales/kn.json'),
  hi: () => import('@/locales/hi.json'),
}

export async function ensureLanguage(lng: string): Promise<void> {
  const code = lng.slice(0, 2)
  if (code === 'en' || i18n.hasResourceBundle(code, 'translation')) return
  const load = loaders[code]
  if (!load) return
  const mod = await load()
  i18n.addResourceBundle(code, 'translation', mod.default, true, true)
}

/** Change language after its strings have loaded (no flash of English). */
export async function setLanguage(lng: string): Promise<void> {
  await ensureLanguage(lng)
  await i18n.changeLanguage(lng)
}

void i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: { en: { translation: en } },
    supportedLngs: ['en', 'kn', 'hi'],
    fallbackLng: 'en',
    nonExplicitSupportedLngs: true,
    partialBundledLanguages: true,
    interpolation: { escapeValue: false },
    returnObjects: true,
    detection: {
      order: ['localStorage', 'navigator'],
      lookupLocalStorage: 'kk.lang',
      caches: ['localStorage'],
    },
  })

const syncHtmlLang = (lng: string) => {
  document.documentElement.lang = lng.slice(0, 2)
}
const initial = (i18n.language || 'en').slice(0, 2)
syncHtmlLang(initial)
i18n.on('languageChanged', syncHtmlLang)
// Load the detected language and re-render once it arrives.
void ensureLanguage(initial).then(() => i18n.changeLanguage(initial))

export default i18n
