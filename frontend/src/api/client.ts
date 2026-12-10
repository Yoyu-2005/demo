// Accepts the server origin with or without the `/api/v1` prefix.
const BASE: string = import.meta.env.VITE_API_URL || 'http://localhost:8000'
export const API_URL = `${BASE.replace(/\/+$/, '').replace(/\/api\/v1$/, '')}/api/v1`

const TOKEN_KEY = 'claimclear.token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly details: unknown

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'We could not reach the server. Check your connection and try again.')
  }
  if (response.ok) return response

  const body = (await response.json().catch(() => null)) as {
    error?: { code?: string; message?: string; details?: unknown }
  } | null
  // A failed login is also a 401, but must stay on the form.
  if (response.status === 401 && path !== '/auth/login') {
    tokenStore.clear()
    window.location.assign('/login')
  }
  throw new ApiError(
    response.status,
    body?.error?.code ?? 'UNKNOWN_ERROR',
    body?.error?.message ?? 'Something went wrong. Please try again.',
    body?.error?.details,
  )
}

type Query = Record<string, string | number | undefined>

function withQuery(path: string, query?: Query): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  const text = params.toString()
  return text ? `${path}?${text}` : path
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) }
}

export const api = {
  get: async <T>(path: string, query?: Query, signal?: AbortSignal) =>
    (await (await send(withQuery(path, query), { signal })).json()) as T,
  post: async <T>(path: string, body?: unknown) => (await (await send(path, json('POST', body))).json()) as T,
  patch: async <T>(path: string, body: unknown) => (await (await send(path, json('PATCH', body))).json()) as T,
  upload: async <T>(path: string, form: FormData) =>
    (await (await send(path, { method: 'POST', body: form })).json()) as T,
  blob: async (path: string) => (await send(path, {})).blob(),
}
