import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

vi.mock('axios', () => ({
  default: {
    defaults: { headers: { common: {} } },
    post: vi.fn(),
    get: vi.fn(),
  },
}))

const localStorageMock = {
  store: {},
  getItem: vi.fn((key) => localStorageMock.store[key] ?? null),
  setItem: vi.fn((key, value) => { localStorageMock.store[key] = value }),
  removeItem: vi.fn((key) => { delete localStorageMock.store[key] }),
}
Object.defineProperty(globalThis, 'localStorage', { value: localStorageMock })

import { useAuthStore } from '../stores/auth.js'

describe('useAuthStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorageMock.store = {}
    vi.clearAllMocks()
  })

  it('starts logged out when no token in storage', () => {
    const store = useAuthStore()
    expect(store.isLoggedIn).toBe(false)
    expect(store.user).toBeNull()
  })

  it('isAdmin is false when not logged in', () => {
    const store = useAuthStore()
    expect(store.isAdmin).toBe(false)
  })

  it('logout clears user and token', () => {
    const store = useAuthStore()
    store.user = { id: 1, username: 'admin', role: 'admin' }
    store.logout()
    expect(store.user).toBeNull()
    expect(store.isLoggedIn).toBe(false)
  })
})
