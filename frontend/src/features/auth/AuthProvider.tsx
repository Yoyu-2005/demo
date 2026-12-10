import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useState, type ReactNode } from 'react'

import { api, tokenStore } from '@/api/client'
import type { Token, User } from '@/api/types'

import { AuthContext } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  const [token, setToken] = useState(tokenStore.get)

  const me = useQuery({
    queryKey: ['me', token],
    queryFn: () => api.get<User>('/auth/me'),
    enabled: token !== null,
    staleTime: Infinity,
  })

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api.post<Token>('/auth/login', { email, password })
      client.clear()
      tokenStore.set(result.access_token)
      client.setQueryData(['me', result.access_token], result.user)
      setToken(result.access_token)
      return result.user
    },
    [client],
  )

  const logout = useCallback(() => {
    tokenStore.clear()
    setToken(null)
    client.clear()
  }, [client])

  return (
    <AuthContext.Provider
      value={{
        user: token ? (me.data ?? null) : null,
        loading: token !== null && me.isPending,
        error: token ? me.error : null,
        login,
        logout,
        retry: () => void me.refetch(),
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
