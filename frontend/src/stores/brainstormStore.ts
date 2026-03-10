import { create } from 'zustand'
import type { BrainstormSession, BrainstormSessionDetail, BrainstormIdea } from '@/utils/api'
import {
  fetchBrainstormSessions,
  getBrainstormSession,
  createBrainstormSession,
  addBrainstormIdea,
  generateBrainstormIdeas,
  voteBrainstormIdea,
  groupBrainstormIdea,
  combineBrainstormIdeas,
  updateBrainstormSession,
  deleteBrainstormSession,
} from '@/utils/api'

const PHASE_ORDER = ['diverge', 'cluster', 'vote', 'combine', 'done']

interface BrainstormState {
  sessions: BrainstormSession[]
  activeSession: BrainstormSessionDetail | null
  isLoading: boolean
  isGenerating: boolean
  error: string | null

  fetchSessions: () => Promise<void>
  loadSession: (id: string) => Promise<void>
  createSession: (data: { title: string; topic: string; context?: string; size?: string }) => Promise<BrainstormSession>
  addIdea: (content: string, authorId?: string, authorNickname?: string) => Promise<void>
  runAIRound: (models?: string[], focus?: string) => Promise<void>
  voteIdea: (ideaId: string, direction: 'up' | 'down') => Promise<void>
  groupIdea: (ideaId: string, groupLabel: string) => Promise<void>
  combineIdeas: (ideaIds: string[], combinedContent: string) => Promise<void>
  advancePhase: () => Promise<void>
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

  addIdea: async (content: string, authorId?: string, authorNickname?: string) => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const idea = await addBrainstormIdea(activeSession.id, content, authorId, authorNickname)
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

  voteIdea: async (ideaId: string, direction: 'up' | 'down') => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const updated = await voteBrainstormIdea(activeSession.id, ideaId, direction)
      set((s) => ({
        activeSession: s.activeSession
          ? { ...s.activeSession, ideas: s.activeSession.ideas.map((i) => (i.id === ideaId ? updated : i)) }
          : null,
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  groupIdea: async (ideaId: string, groupLabel: string) => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const updated = await groupBrainstormIdea(activeSession.id, ideaId, groupLabel)
      set((s) => ({
        activeSession: s.activeSession
          ? { ...s.activeSession, ideas: s.activeSession.ideas.map((i) => (i.id === ideaId ? updated : i)) }
          : null,
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  combineIdeas: async (ideaIds: string[], combinedContent: string) => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const combined = await combineBrainstormIdeas(activeSession.id, ideaIds, combinedContent)
      set((s) => ({
        activeSession: s.activeSession
          ? { ...s.activeSession, ideas: [...s.activeSession.ideas, combined], ideaCount: s.activeSession.ideaCount + 1 }
          : null,
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  advancePhase: async () => {
    const { activeSession } = get()
    if (!activeSession) return
    const currentIdx = PHASE_ORDER.indexOf(activeSession.phase)
    if (currentIdx < 0 || currentIdx >= PHASE_ORDER.length - 1) return
    const nextPhase = PHASE_ORDER[currentIdx + 1]
    try {
      const updated = await updateBrainstormSession(activeSession.id, { phase: nextPhase })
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
