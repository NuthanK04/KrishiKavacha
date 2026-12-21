import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'
import { tokenStore } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { Me, Tokens } from '@/types/api'

interface AuthState {
  user: Me | null
  isLoading: boolean
  isAuthenticated: boolean
  signIn: (tokens: Tokens) => void
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [hasTokens, setHasTokens] = useState(() => tokenStore.get() !== null)

  useEffect(() => {
    const sync = () => setHasTokens(tokenStore.get() !== null)
    window.addEventListener('kk:auth', sync)
    window.addEventListener('storage', sync)
    return () => {
      window.removeEventListener('kk:auth', sync)
      window.removeEventListener('storage', sync)
    }
  }, [])

  const me = useQuery({
    queryKey: ['me'],
    queryFn: endpoints.me,
    enabled: hasTokens,
    retry: false,
    staleTime: 5 * 60_000,
  })

  const signIn = useCallback(
    (tokens: Tokens) => {
      tokenStore.set(tokens)
      void queryClient.invalidateQueries({ queryKey: ['me'] })
    },
    [queryClient],
  )

  const signOut = useCallback(async () => {
    const tokens = tokenStore.get()
    tokenStore.set(null)
    queryClient.clear()
    if (tokens) await endpoints.logout(tokens.refresh_token).catch(() => undefined)
  }, [queryClient])

  const value = useMemo<AuthState>(
    () => ({
      user: hasTokens ? (me.data ?? null) : null,
      isLoading: hasTokens && me.isLoading,
      isAuthenticated: hasTokens && !!me.data,
      signIn,
      signOut,
    }),
    [hasTokens, me.data, me.isLoading, signIn, signOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
