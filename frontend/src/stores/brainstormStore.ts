import { create } from 'zustand'
import type { BrainstormSession, BrainstormSessionDetail, BrainstormIdea } from '@/utils/api'
import {
  fetchBrainstormSessions,
  getBrainstormSession,
  createBrainstormSession,
  addBrainstormIdea,
  generateBrainstormIdeas,
  updateBrainstormSession,
  deleteBrainstormSession,
} from '@/utils/api'

interface BrainstormState {
  sessions: BrainstormSession[]
  activeSession: BrainstormSessionDetail | null
  isLoading: boolean
  isGenerating: boolean
  error: string | null

  fetchSessions: () => Promise<void>
  loadSession: (id: string) => Promise<void>
  createSession: (data: { title: string; topic: string; context?: string; size?: string }) => Promise<BrainstormSession>
  addIdea: (content: string) => Promise<void>
  runAIRound: (models?: string[], focus?: string) => Promise<void>
  completeSession: () => Promise<void>
  deleteSession: (id: string) => Promise<void>
  clearActive: () => void
}

export const useBrainstormStore = create<BrainstormState>((set, get) => ({
  sessions: [],
  activeSession: null,
  isLoading: false,
  isGenerating: false,
  error: null,

  fetchSessions: async () => {
    set({ isLoading: true, error: null })
    try {
      const sessions = await fetchBrainstormSessions()
      set({ sessions, isLoading: false })
    } catch (e) {
      set({ error: String(e), isLoading: false })
    }
  },

  loadSession: async (id: string) => {
    set({ isLoading: true, error: null })
    try {
      const session = await getBrainstormSession(id)
      set({ activeSession: session, isLoading: false })
    } catch (e) {
      set({ error: String(e), isLoading: false })
    }
  },

  createSession: async (data) => {
    const session = await createBrainstormSession(data)
    set((s) => ({ sessions: [session, ...s.sessions] }))
    return session
  },

  addIdea: async (content: string) => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const idea = await addBrainstormIdea(activeSession.id, content)
      set((s) => ({
        activeSession: s.activeSession
          ? { ...s.activeSession, ideas: [...s.activeSession.ideas, idea], ideaCount: s.activeSession.ideaCount + 1 }
          : null,
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  runAIRound: async (models?: string[], focus?: string) => {
    const { activeSession } = get()
    if (!activeSession) return
    set({ isGenerating: true, error: null })
    try {
      const result = await generateBrainstormIdeas(activeSession.id, models, focus)
      set((s) => ({
        isGenerating: false,
        activeSession: s.activeSession
          ? {
              ...s.activeSession,
              ideas: [...s.activeSession.ideas, ...result.ideas],
              currentRound: result.round,
              ideaCount: s.activeSession.ideaCount + result.ideasGenerated,
            }
          : null,
      }))
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
    }
  },

  completeSession: async () => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const updated = await updateBrainstormSession(activeSession.id, { status: 'completed' })
      set((s) => ({
        activeSession: s.activeSession ? { ...s.activeSession, ...updated } : null,
        sessions: s.sessions.map((sess) => (sess.id === updated.id ? { ...sess, ...updated } : sess)),
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  deleteSession: async (id: string) => {
    try {
      await deleteBrainstormSession(id)
      set((s) => ({
        sessions: s.sessions.filter((sess) => sess.id !== id),
        activeSession: s.activeSession?.id === id ? null : s.activeSession,
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  clearActive: () => set({ activeSession: null }),
}))
