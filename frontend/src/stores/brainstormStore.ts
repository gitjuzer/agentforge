import { create } from 'zustand'
import type { BrainstormSession, BrainstormSessionDetail } from '@/utils/api'
import {
  fetchBrainstormSessions,
  getBrainstormSession,
  createBrainstormSession,
  addBrainstormIdea,
  generateBrainstormIdeas,
  groupBrainstormIdea,
  updateBrainstormSession,
  deleteBrainstormSession,
  frameSession,
  autoClusterSession,
  critiqueSession,
  evaluateIdea,
  aiEvaluateSession,
  synthesizeSession,
  convertIdeasToTasks,
} from '@/utils/api'
import type { ConvertResult } from '@/utils/api'

const PHASE_ORDER = ['frame', 'diverge', 'cluster', 'critique', 'evaluate', 'synthesize', 'done']

interface BrainstormState {
  sessions: BrainstormSession[]
  activeSession: BrainstormSessionDetail | null
  isLoading: boolean
  isGenerating: boolean
  error: string | null

  fetchSessions: () => Promise<void>
  loadSession: (id: string) => Promise<void>
  createSession: (data: { title: string; topic: string; context?: string; size?: string }) => Promise<BrainstormSession>
  addIdea: (content: string, authorId?: string, authorNickname?: string, ideaType?: string, parentIdeaId?: string) => Promise<void>
  runAIRound: (models?: string[], focus?: string) => Promise<void>
  groupIdea: (ideaId: string, groupLabel: string) => Promise<void>
  advancePhase: () => Promise<void>
  deleteSession: (id: string) => Promise<void>
  clearActive: () => void
  frameSession: () => Promise<string[]>
  autoCluster: () => Promise<void>
  critiqueIdeas: () => Promise<void>
  evaluateIdea: (ideaId: string, scores: { impact: number; feasibility: number; novelty: number }) => Promise<void>
  aiEvaluate: () => Promise<void>
  synthesize: () => Promise<void>
  convertIdeas: (ideaIds: string[], sprintId?: string, defaultPriority?: number) => Promise<ConvertResult | null>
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

  addIdea: async (content: string, authorId?: string, authorNickname?: string, ideaType?: string, parentIdeaId?: string) => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const idea = await addBrainstormIdea(activeSession.id, content, authorId, authorNickname, ideaType, parentIdeaId)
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

  frameSession: async () => {
    const { activeSession } = get()
    if (!activeSession) return []
    set({ isGenerating: true, error: null })
    try {
      const result = await frameSession(activeSession.id)
      set({ isGenerating: false })
      return result.questions
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
      return []
    }
  },

  autoCluster: async () => {
    const { activeSession } = get()
    if (!activeSession) return
    set({ isGenerating: true, error: null })
    try {
      const updatedIdeas = await autoClusterSession(activeSession.id)
      set((s) => ({
        isGenerating: false,
        activeSession: s.activeSession
          ? {
              ...s.activeSession,
              ideas: s.activeSession.ideas.map((idea) => {
                const updated = updatedIdeas.find((u) => u.id === idea.id)
                return updated ?? idea
              }),
            }
          : null,
      }))
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
    }
  },

  critiqueIdeas: async () => {
    const { activeSession } = get()
    if (!activeSession) return
    set({ isGenerating: true, error: null })
    try {
      await critiqueSession(activeSession.id)
      // Reload session to get updated critique flags on ideas
      const session = await getBrainstormSession(activeSession.id)
      set({ isGenerating: false, activeSession: session })
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
    }
  },

  evaluateIdea: async (ideaId: string, scores: { impact: number; feasibility: number; novelty: number }) => {
    const { activeSession } = get()
    if (!activeSession) return
    try {
      const updated = await evaluateIdea(activeSession.id, ideaId, scores)
      set((s) => ({
        activeSession: s.activeSession
          ? { ...s.activeSession, ideas: s.activeSession.ideas.map((i) => (i.id === ideaId ? updated : i)) }
          : null,
      }))
    } catch (e) {
      set({ error: String(e) })
    }
  },

  aiEvaluate: async () => {
    const { activeSession } = get()
    if (!activeSession) return
    set({ isGenerating: true, error: null })
    try {
      const updatedIdeas = await aiEvaluateSession(activeSession.id)
      set((s) => ({
        isGenerating: false,
        activeSession: s.activeSession
          ? {
              ...s.activeSession,
              ideas: s.activeSession.ideas.map((idea) => {
                const updated = updatedIdeas.find((u) => u.id === idea.id)
                return updated ?? idea
              }),
            }
          : null,
      }))
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
    }
  },

  synthesize: async () => {
    const { activeSession } = get()
    if (!activeSession) return
    set({ isGenerating: true, error: null })
    try {
      const proposals = await synthesizeSession(activeSession.id)
      set((s) => ({
        isGenerating: false,
        activeSession: s.activeSession
          ? {
              ...s.activeSession,
              ideas: [...s.activeSession.ideas, ...proposals],
              ideaCount: s.activeSession.ideaCount + proposals.length,
            }
          : null,
      }))
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
    }
  },

  convertIdeas: async (ideaIds: string[], sprintId?: string, defaultPriority?: number) => {
    const { activeSession } = get()
    if (!activeSession) return null
    set({ isGenerating: true, error: null })
    try {
      const result = await convertIdeasToTasks(activeSession.id, ideaIds, sprintId, defaultPriority)
      set({ isGenerating: false })
      return result
    } catch (e) {
      set({ isGenerating: false, error: String(e) })
      return null
    }
  },
}))
