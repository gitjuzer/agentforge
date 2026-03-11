import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import * as api from '../utils/api'
import type { UserRole } from '@/types'

interface AuthUser {
  id: string
  email: string
  displayName: string
  nickname?: string
  role: UserRole
  isActive: boolean
}

interface AuthStore {
  user: AuthUser | null
  token: string | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null

  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, displayName: string) => Promise<void>
  logout: () => void
  checkAuth: () => Promise<void>
  clearError: () => void
  hasRole: (...roles: UserRole[]) => boolean
  canEditTask: (taskAssignee?: string) => boolean
}

function mapUser(u: api.AuthUser): AuthUser {
  return {
    id: u.id,
    email: u.email,
    displayName: u.display_name,
    nickname: u.nickname,
    role: u.role as UserRole,
    isActive: u.is_active,
  }
}

export const useAuthStore = create<AuthStore>()(
  devtools(
    (set, get) => ({
      user: null,
      token: localStorage.getItem('agentforge-auth-token'),
      isAuthenticated: false,
      isLoading: !!localStorage.getItem('agentforge-auth-token'),
      error: null,

      login: async (email, password) => {
        set({ isLoading: true, error: null })
        try {
          const resp = await api.login({ email, password })
          localStorage.setItem('agentforge-auth-token', resp.access_token)
          set({
            user: mapUser(resp.user),
            token: resp.access_token,
            isAuthenticated: true,
            isLoading: false,
          })
        } catch (err) {
          set({
            isLoading: false,
            error: err instanceof Error ? err.message : 'Login failed',
          })
          throw err
        }
      },

      register: async (email, password, displayName) => {
        set({ isLoading: true, error: null })
        try {
          const resp = await api.register({ email, password, display_name: displayName })
          localStorage.setItem('agentforge-auth-token', resp.access_token)
          set({
            user: mapUser(resp.user),
            token: resp.access_token,
            isAuthenticated: true,
            isLoading: false,
          })
        } catch (err) {
          set({
            isLoading: false,
            error: err instanceof Error ? err.message : 'Registration failed',
          })
          throw err
        }
      },

      logout: () => {
        localStorage.removeItem('agentforge-auth-token')
        set({
          user: null,
          token: null,
          isAuthenticated: false,
          isLoading: false,
          error: null,
        })
      },

      checkAuth: async () => {
        const token = localStorage.getItem('agentforge-auth-token')
        if (!token) {
          set({ isLoading: false, isAuthenticated: false })
          return
        }
        set({ isLoading: true })
        try {
          const me = await api.getMe()
          set({
            user: mapUser(me),
            token,
            isAuthenticated: true,
            isLoading: false,
          })
        } catch {
          localStorage.removeItem('agentforge-auth-token')
          set({
            user: null,
            token: null,
            isAuthenticated: false,
            isLoading: false,
          })
        }
      },

      clearError: () => set({ error: null }),

      hasRole: (...roles) => {
        const user = get().user
        return user !== null && roles.includes(user.role)
      },

      canEditTask: (taskAssignee) => {
        const user = get().user
        if (!user) return false
        if (user.role === 'admin') return true
        if (user.role === 'viewer') return false
        // developer: can edit unassigned, model-assigned, or own tasks
        if (!taskAssignee) return true
        if (['auto', 'opus', 'sonnet', 'haiku'].includes(taskAssignee)) return true
        return taskAssignee === user.id || taskAssignee === user.email
      },
    }),
    { name: 'AuthStore' }
  )
)
