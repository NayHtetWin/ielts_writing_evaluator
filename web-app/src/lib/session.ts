import type { AppUser, AuthSession } from '../types'

const STORAGE_KEY = 'writing-eval.session'

type Listener = (session: AuthSession | null) => void

const listeners = new Set<Listener>()
let current: AuthSession | null = loadFromStorage()

function loadFromStorage(): AuthSession | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as AuthSession
    if (!parsed?.token || !parsed?.user?.id) return null
    const role = parsed.user.role ?? 'learner'
    return { token: parsed.token, user: { ...parsed.user, role } }
  } catch {
    return null
  }
}

function persist(session: AuthSession | null): void {
  if (typeof window === 'undefined') return
  if (session) {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
  } else {
    window.localStorage.removeItem(STORAGE_KEY)
  }
}

function notify(): void {
  for (const listener of listeners) listener(current)
}

export const sessionStore = {
  get(): AuthSession | null {
    return current
  },
  getToken(): string | null {
    return current?.token ?? null
  },
  set(session: AuthSession | null): void {
    current = session
    persist(session)
    notify()
  },
  update(user: AppUser): void {
    if (!current) return
    current = { ...current, user }
    persist(current)
    notify()
  },
  clear(): void {
    this.set(null)
  },
  subscribe(listener: Listener): () => void {
    listeners.add(listener)
    return () => listeners.delete(listener)
  },
}
