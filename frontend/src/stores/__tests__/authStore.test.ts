import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../authStore'

const mockLogin = vi.fn()
const mockRegister = vi.fn()
const mockGetMe = vi.fn()

vi.mock('@/utils/api', () => ({
  login: (...args: unknown[]) => mockLogin(...args),
  register: (...args: unknown[]) => mockRegister(...args),
  getMe: (...args: unknown[]) => mockGetMe(...args),
}))

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  useAuthStore.setState({
    user: null,
    token: null,
    isAuthenticated: false,
    isLoading: false,
    error: null,
  })
})

describe('authStore', () => {
  it('login stores token and authenticates user', async () => {
    mockLogin.mockResolvedValue({
      access_token: 'token-123',
      refresh_token: 'refresh-123',
      token_type: 'bearer',
      user: {
        id: 'user-1',
        email: 'dev@agentforge.ai',
        display_name: 'Dev User',
        nickname: 'dev',
        role: 'developer',
        is_active: true,
        created_at: '2026-01-01T00:00:00Z',
      },
    })

    await useAuthStore.getState().login('dev@agentforge.ai', 'password')

    const state = useAuthStore.getState()
    expect(state.isAuthenticated).toBe(true)
    expect(state.token).toBe('token-123')
    expect(state.user?.displayName).toBe('Dev User')
    expect(localStorage.getItem('agentforge-auth-token')).toBe('token-123')
  })

  it('checkAuth loads profile when token exists', async () => {
    localStorage.setItem('agentforge-auth-token', 'stored-token')
    mockGetMe.mockResolvedValue({
      id: 'user-2',
      email: 'admin@agentforge.ai',
      display_name: 'Admin',
      nickname: 'root',
      role: 'admin',
      is_active: true,
      created_at: '2026-01-01T00:00:00Z',
    })

    await useAuthStore.getState().checkAuth()

    const state = useAuthStore.getState()
    expect(state.isAuthenticated).toBe(true)
    expect(state.user?.role).toBe('admin')
    expect(state.isLoading).toBe(false)
  })

  it('checkAuth clears invalid token when getMe fails', async () => {
    localStorage.setItem('agentforge-auth-token', 'bad-token')
    mockGetMe.mockRejectedValue(new Error('Unauthorized'))

    await useAuthStore.getState().checkAuth()

    const state = useAuthStore.getState()
    expect(state.isAuthenticated).toBe(false)
    expect(state.user).toBeNull()
    expect(localStorage.getItem('agentforge-auth-token')).toBeNull()
  })

  it('logout clears auth state and localStorage token', () => {
    useAuthStore.setState({
      user: {
        id: 'u1',
        email: 'dev@agentforge.ai',
        displayName: 'Dev',
        role: 'developer',
        isActive: true,
      },
      token: 'token-abc',
      isAuthenticated: true,
      isLoading: false,
      error: null,
    })
    localStorage.setItem('agentforge-auth-token', 'token-abc')

    useAuthStore.getState().logout()

    const state = useAuthStore.getState()
    expect(state.user).toBeNull()
    expect(state.token).toBeNull()
    expect(state.isAuthenticated).toBe(false)
    expect(localStorage.getItem('agentforge-auth-token')).toBeNull()
  })
})
