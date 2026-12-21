import { Search } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { RateBoard } from '@/components/market/RateBoard'
import { Button } from '@/components/ui/button'
import { Accordion, AccordionItem } from '@/components/ui/disclosure'
import { Skeleton } from '@/components/ui/feedback'
import { Input } from '@/components/ui/form'
import { useSummary } from '@/hooks/useReference'

// The offer form (with its validation libraries) loads after the board, not before it.
const OfferForm = lazy(() =>
  import('@/components/market/OfferForm').then((m) => ({ default: m.OfferForm })),
)

type Item = { title: string; body: string }

export default function Home() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const summary = useSummary()
  const steps = t('home.steps', { returnObjects: true }) as Item[]
  const features = t('home.features', { returnObjects: true }) as Item[]
  const faq = t('home.faq', { returnObjects: true }) as { q: string; a: string }[]

  return (
    <>
      <section className="mx-auto grid max-w-6xl items-start gap-8 px-4 pt-8 pb-12 lg:grid-cols-[1fr_1.05fr] lg:gap-x-12 lg:gap-y-8 lg:pt-14">
        {/* DOM order (intro, board, offer check) is the mobile reading order. */}
        <div className="lg:col-start-1 lg:row-start-1">
          <h1 className="text-[2.35rem] leading-[1.1] font-bold text-leaf-dark sm:text-5xl">
            {t('home.title')}
          </h1>
          <p className="mt-4 measure text-lg text-ink-muted sm:text-xl">{t('home.lede')}</p>

          <form
            role="search"
            className="mt-6 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              navigate(`/prices${query ? `?q=${encodeURIComponent(query)}` : ''}`)
            }}
          >
            <label htmlFor="home-search" className="sr-only">
              {t('common.search')}
            </label>
            <Input
              id="home-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('common.searchPlaceholder')}
            />
            <Button type="submit" size="icon" aria-label={t('common.search')} className="shrink-0">
              <Search />
            </Button>
          </form>

          {summary.data && summary.data.markets_with_data > 0 && (
            <p className="mt-4 text-[0.95rem] text-ink-muted figures">
              <strong className="text-ink">{summary.data.markets_with_data}</strong>{' '}
              {t('home.statMarkets')},{' '}
              <strong className="text-ink">{summary.data.commodities_with_data}</strong>{' '}
              {t('home.statCrops')}
            </p>
          )}
        </div>

        <div className="lg:sticky lg:top-32 lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <RateBoard />
        </div>

        <div className="border-t-2 border-leaf-dark pt-6 lg:col-start-1 lg:row-start-2">
          <h2 className="text-2xl font-bold">{t('home.quickTitle')}</h2>
          <p className="mt-1 mb-4 text-ink-muted">{t('home.quickHint')}</p>
          <Suspense fallback={<Skeleton className="h-72" />}>
            <OfferForm compact />
          </Suspense>
        </div>
      </section>

      <section aria-labelledby="how" className="border-y border-rule bg-white">
        <div className="mx-auto max-w-6xl px-4 py-12">
          <h2 id="how" className="text-3xl font-bold text-leaf-dark">
            {t('home.howTitle')}
          </h2>
          <ol className="mt-8 grid gap-8 md:grid-cols-3">
            {steps.map((s, i) => (
              <li key={s.title} className="grid grid-cols-[auto_1fr] gap-4">
                <span
                  aria-hidden
                  className="flex size-11 items-center justify-center rounded-full border-2 border-leaf text-lg font-bold text-leaf figures"
                >
                  {i + 1}
                </span>
                <div>
                  <h3 className="text-xl font-bold">{s.title}</h3>
                  <p className="mt-1 text-ink-muted">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section aria-labelledby="features" className="mx-auto max-w-6xl px-4 py-12">
        <h2 id="features" className="text-3xl font-bold text-leaf-dark">
          {t('home.featuresTitle')}
        </h2>
        <dl className="mt-8 grid gap-x-12 gap-y-6 md:grid-cols-2">
          {features.map((f) => (
            <div key={f.title} className="border-l-4 border-turmeric pl-4">
              <dt className="text-xl font-bold">{f.title}</dt>
              <dd className="mt-1 text-ink-muted">{f.body}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="sms" className="bg-leaf-dark text-white">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 md:grid-cols-[1.2fr_1fr]">
          <div>
            <h2 id="sms" className="text-3xl font-bold">
              {t('home.smsTitle')}
            </h2>
            <p className="mt-3 measure text-lg text-leaf-light">{t('home.smsBody')}</p>
            <Button asChild variant="accent" size="lg" className="mt-6">
              <Link to="/register">{t('home.smsCta')}</Link>
            </Button>
            <h3 className="mt-8 font-bold text-turmeric">{t('home.smsCommands')}</h3>
            <ul className="mt-2 space-y-1 text-leaf-light figures">
              <li>
                <code className="font-bold text-white">PRICE TOMATO KOLAR</code>
              </li>
              <li>
                <code className="font-bold text-white">CHECK TOMATO KOLAR 8</code>
              </li>
              <li>
                <code className="font-bold text-white">HELP</code> ·{' '}
                <code className="font-bold text-white">STOP</code>
              </li>
            </ul>
          </div>
          <figure className="mx-auto w-full max-w-xs">
            <div
              lang="kn"
              className="rounded-[1.4rem] border-[10px] border-[#0b2414] bg-[#c9d3b8] p-4 text-[0.95rem] leading-snug text-[#1d2a14] shadow-2xl"
            >
              <p className="font-bold">ಕೃಷಿ ಕವಚ – ಮಾರುಕಟ್ಟೆ ದರ</p>
              <p className="mt-2">ಕೋಲಾರ APMC</p>
              <p>ದಿನಾಂಕ: 19-12-2026</p>
              <p className="mt-2">ಟೊಮೇಟೊ: ₹22/ಕೆಜಿ</p>
              <p>ಈರುಳ್ಳಿ: ₹28/ಕೆಜಿ</p>
              <p>ಆಲೂಗಡ್ಡೆ: ₹18/ಕೆಜಿ</p>
              <p className="mt-2">ಮೂಲ: AGMARKNET</p>
            </div>
            <figcaption className="mt-3 text-center text-sm text-leaf-light">
              {t('home.smsSample')}
            </figcaption>
          </figure>
        </div>
      </section>

      <section aria-labelledby="faq" className="mx-auto max-w-3xl px-4 py-12">
        <h2 id="faq" className="mb-4 text-3xl font-bold text-leaf-dark">
          {t('home.faqTitle')}
        </h2>
        <Accordion type="single" collapsible>
          {faq.map((f) => (
            <AccordionItem key={f.q} question={f.q}>
              {f.a}
            </AccordionItem>
          ))}
        </Accordion>
      </section>
    </>
  )
}
