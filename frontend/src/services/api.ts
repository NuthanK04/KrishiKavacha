import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import type { ApiError, Tokens } from '@/types/api'

const TOKENS_KEY = 'kk.tokens'

export const tokenStore = {
  get(): Tokens | null {
    try {
      const raw = localStorage.getItem(TOKENS_KEY)
      return raw ? (JSON.parse(raw) as Tokens) : null
    } catch {
      return null
    }
  },
  set(tokens: Tokens | null) {
    try {
      if (tokens) localStorage.setItem(TOKENS_KEY, JSON.stringify(tokens))
      else localStorage.removeItem(TOKENS_KEY)
    } catch {
      /* storage unavailable (private mode): session-only login */
    }
    window.dispatchEvent(new Event('kk:auth'))
  },
}

export const api = axios.create({
  baseURL: `${import.meta.env.VITE_API_BASE_URL ?? ''}/api/v1`,
  timeout: 20_000,
})

api.interceptors.request.use((config) => {
  const tokens = tokenStore.get()
  if (tokens) config.headers.Authorization = `Bearer ${tokens.access_token}`
  return config
})

// Refresh once on 401, sharing one in-flight refresh between concurrent requests.
let refreshing: Promise<Tokens | null> | null = null

async function refreshTokens(): Promise<Tokens | null> {
  const current = tokenStore.get()
  if (!current) return null
  try {
    const { data } = await axios.post<Tokens>(
      `${import.meta.env.VITE_API_BASE_URL ?? ''}/api/v1/auth/refresh`,
      { refresh_token: current.refresh_token },
    )
    tokenStore.set(data)
    return data
  } catch {
    tokenStore.set(null)
    return null
  }
}

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const original = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
  const isAuthCall = original?.url?.startsWith('/auth/')
  if (error.response?.status === 401 && original && !original._retried && !isAuthCall) {
    original._retried = true
    refreshing ??= refreshTokens().finally(() => (refreshing = null))
    const tokens = await refreshing
    if (tokens) {
      original.headers.Authorization = `Bearer ${tokens.access_token}`
      return api(original)
    }
  }
  return Promise.reject(error)
})

/** A user-facing message for any failed request. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const body = error.response?.data as ApiError | undefined
    if (body?.error) {
      const details = body.error.details
      if (Array.isArray(details) && details[0]?.message) {
        const field = (details[0].location as string[] | undefined)?.at(-1)
        return field ? `${field}: ${details[0].message}` : String(details[0].message)
      }
      return body.error.message
    }
    if (error.code === 'ECONNABORTED') return 'The server took too long to answer. Try again.'
    if (!error.response) return 'Cannot reach the KrishiKavach server. Check your connection.'
  }
  return 'Something went wrong. Try again.'
}
