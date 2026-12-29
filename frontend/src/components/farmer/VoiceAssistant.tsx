import { useMutation } from '@tanstack/react-query'
import { ArrowRight, Mic, MicOff, Send, Volume2, VolumeX } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/disclosure'
import { Badge, Notice } from '@/components/ui/feedback'
import { Input } from '@/components/ui/form'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { Language, VoiceAnswer } from '@/types/api'
import { shortDate } from '@/utils/format'

interface SpeechRecognitionLike {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((event: { error: string }) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike

function getSpeechCtor(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor
    webkitSpeechRecognition?: SpeechRecognitionCtor
  }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

const LANG_TAGS: Record<Language, string> = {
  en: 'en-IN',
  kn: 'kn-IN',
  hi: 'hi-IN',
}

const EXAMPLES: Record<Language, string[]> = {
  en: ['Tomato price in Kolar', 'Onion price in Gadag', 'Potato price in Bengaluru'],
  kn: ['ಕೋಲಾರ ಟೊಮೇಟೊ ಬೆಲೆ', 'ಬೆಂಗಳೂರು ಈರುಳ್ಳಿ ಬೆಲೆ', 'ಮೈಸೂರು ಆಲೂಗಡ್ಡೆ ಬೆಲೆ'],
  hi: ['कोलार टमाटर भाव', 'बेंगलुरु प्याज भाव', 'गदग प्याज भाव'],
}

export function VoiceAssistant() {
  const { t, i18n } = useTranslation()
  const lang = (['en', 'kn', 'hi'].includes(i18n.language) ? i18n.language : 'en') as Language

  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [listening, setListening] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [speechError, setSpeechError] = useState<string | null>(null)
  const [answer, setAnswer] = useState<VoiceAnswer | null>(null)

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const speechSupported = getSpeechCtor() !== null
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window

  const mutation = useMutation({
    mutationFn: (query: string) => endpoints.voiceQuery(query, lang),
    onSuccess: (data) => {
      setAnswer(data)
      setSpeechError(null)
    },
  })

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop()
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel()
      }
    }
  }, [])

  const stopSpeaking = () => {
    if (ttsSupported) window.speechSynthesis.cancel()
    setSpeaking(false)
  }

  const speak = (message: string, messageLang: string) => {
    if (!ttsSupported) return
    stopSpeaking()
    const utterance = new SpeechSynthesisUtterance(message)
    utterance.lang =
      LANG_TAGS[(messageLang as Language) in LANG_TAGS ? (messageLang as Language) : lang]
    utterance.rate = 0.95
    utterance.onend = () => setSpeaking(false)
    utterance.onerror = () => setSpeaking(false)
    setSpeaking(true)
    window.speechSynthesis.speak(utterance)
  }

  const submitQuery = (raw: string) => {
    const cleaned = raw.trim()
    if (cleaned.length < 2) return
    stopSpeaking()
    setText(cleaned)
    mutation.mutate(cleaned)
  }

  const toggleListening = () => {
    if (listening) {
      recognitionRef.current?.stop()
      setListening(false)
      return
    }
    const Ctor = getSpeechCtor()
    if (!Ctor) {
      setSpeechError(t('voice.notSupported'))
      return
    }
    stopSpeaking()
    setSpeechError(null)
    const recognition = new Ctor()
    recognition.lang = LANG_TAGS[lang]
    recognition.interimResults = false
    recognition.maxAlternatives = 1
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript?.trim()
      if (transcript) {
        setText(transcript)
        submitQuery(transcript)
      }
    }
    recognition.onerror = (event) => {
      setListening(false)
      if (event.error !== 'aborted') setSpeechError(t('voice.micError'))
    }
    recognition.onend = () => setListening(false)
    recognitionRef.current = recognition
    try {
      recognition.start()
      setListening(true)
    } catch {
      setListening(false)
      setSpeechError(t('voice.micError'))
    }
  }

  const handleOpenChange = (next: boolean) => {
    setOpen(next)
    if (!next) {
      recognitionRef.current?.stop()
      setListening(false)
      stopSpeaking()
    }
  }

  const historyHref =
    answer?.market_id && answer?.commodity_id
      ? `/history?market_id=${answer.market_id}&commodity_id=${answer.commodity_id}`
      : answer?.commodity_id
        ? `/prices?commodity_id=${answer.commodity_id}`
        : null

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={t('voice.button')}
        className="fixed right-4 bottom-4 z-30 flex items-center gap-2 rounded-full bg-leaf px-4 py-3 font-semibold text-white shadow-lg transition-colors hover:bg-leaf-dark focus-visible:ring-2 focus-visible:ring-turmeric focus-visible:outline-none sm:right-6 sm:bottom-6"
      >
        <Mic aria-hidden className="size-5 shrink-0" />
        <span className="hidden sm:inline">{t('voice.button')}</span>
      </button>

      <Dialog open={open} onOpenChange={handleOpenChange} title={t('voice.title')}>
        <div className="space-y-4">
          <p className="text-sm text-ink-muted">{t('voice.hint')}</p>

          <div className="flex flex-col items-center gap-2 py-2">
            <button
              type="button"
              onClick={toggleListening}
              aria-label={listening ? t('voice.stopListening') : t('voice.startListening')}
              className={cn(
                'flex size-16 items-center justify-center rounded-full border-4 transition-colors focus-visible:ring-2 focus-visible:ring-turmeric focus-visible:outline-none',
                listening
                  ? 'animate-pulse border-turmeric bg-alert text-white'
                  : 'border-leaf-light bg-leaf text-white hover:bg-leaf-dark',
              )}
            >
              {listening ? <MicOff className="size-7" /> : <Mic className="size-7" />}
            </button>
            <span className="text-sm font-medium text-ink-muted">
              {listening
                ? t('voice.listening')
                : speechSupported
                  ? t('voice.tapToSpeak')
                  : t('voice.notSupported')}
            </span>
          </div>

          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              submitQuery(text)
            }}
          >
            <label htmlFor="voice-query-input" className="sr-only">
              {t('voice.placeholder')}
            </label>
            <Input
              id="voice-query-input"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={t('voice.placeholder')}
            />
            <Button
              type="submit"
              size="icon"
              disabled={mutation.isPending || text.trim().length < 2}
              aria-label={t('voice.ask')}
              className="shrink-0"
            >
              <Send />
            </Button>
          </form>

          <div className="flex flex-wrap gap-1.5">
            {EXAMPLES[lang].map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => submitQuery(example)}
                className="rounded-full border border-rule bg-paper px-3 py-1 text-xs font-medium text-ink hover:border-leaf hover:bg-leaf-light"
              >
                {example}
              </button>
            ))}
          </div>

          {speechError && <Notice tone="warning">{speechError}</Notice>}
          {mutation.isError && <Notice tone="error">{errorMessage(mutation.error)}</Notice>}
          {mutation.isPending && (
            <p className="text-center text-sm text-ink-muted">{t('common.loading')}</p>
          )}

          {answer && !mutation.isPending && (
            <div className="space-y-3 rounded-md border border-leaf/30 bg-leaf-light/40 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Badge tone={answer.grounded ? 'good' : 'neutral'}>
                  {answer.grounded ? t('voice.grounded') : t('voice.helpReply')}
                </Badge>
                {answer.price_date && (
                  <time dateTime={answer.price_date} className="text-xs text-ink-muted figures">
                    {shortDate(answer.price_date, lang)}
                  </time>
                )}
              </div>
              <p className="text-base font-medium text-ink">{answer.answer}</p>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                {ttsSupported && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      speaking ? stopSpeaking() : speak(answer.answer, answer.language)
                    }
                  >
                    {speaking ? <VolumeX /> : <Volume2 />}
                    {speaking ? t('voice.stopAudio') : t('voice.listen')}
                  </Button>
                )}
                {historyHref && (
                  <Link
                    to={historyHref}
                    onClick={() => handleOpenChange(false)}
                    className="inline-flex items-center gap-1 text-sm font-semibold text-leaf hover:underline"
                  >
                    {t('voice.viewDetails')} <ArrowRight aria-hidden className="size-4" />
                  </Link>
                )}
              </div>
            </div>
          )}
        </div>
      </Dialog>
    </>
  )
}
