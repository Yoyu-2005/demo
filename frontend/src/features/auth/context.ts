import { createContext, useContext } from 'react'

import type { User } from '@/api/types'

export interface AuthState {
  user: User | null
  loading: boolean
  error: Error | null
  login: (email: string, password: string) => Promise<User>
  logout: () => void
  retry: () => void
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const state = useContext(AuthContext)
  if (!state) throw new Error('useAuth must be used inside AuthProvider')
  return state
}

export const homePath = (role: string) => (role === 'adjuster' ? '/adjuster' : '/')
