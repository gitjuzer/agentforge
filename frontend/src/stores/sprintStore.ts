import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import * as api from '../utils/api'

interface SprintStore {
  sprints: api.Sprint[]
  isLoading: boolean
  error: string | null
  fetchSprints: () => Promise<void>
  createSprint: (data: api.SprintData) => Promise<api.Sprint | null>
  updateSprint: (id: string, data: Partial<api.SprintData>) => Promise<api.Sprint | null>
  deleteSprint: (id: string) => Promise<void>
  startSprint: (id: string) => Promise<void>
  completeSprint: (id: string) => Promise<void>
}

export const useSprintStore = create<SprintStore>()(
  devtools(
    (set) => ({
      sprints: [],
      isLoading: false,
      error: null,

      fetchSprints: async () => {
        set({ isLoading: true, error: null })
        try {
          const sprints = await api.fetchSprints()
          set({ sprints, isLoading: false })
        } catch (err) {
          set({
            isLoading: false,
            error: err instanceof Error ? err.message : 'Failed to fetch sprints',
          })
        }
      },

      createSprint: async (data: api.SprintData) => {
        try {
          const sprint = await api.createSprint(data);
          set((s) => ({ sprints: [...s.sprints, sprint] }));
          return sprint;
        } catch (err) {
          set({ error: err instanceof Error ? err.message : 'Failed to create sprint' });
          return null;
        }
      },

      updateSprint: async (id: string, data: Partial<api.SprintData>) => {
        try {
          const updated = await api.updateSprint(id, data);
          set((s) => ({ sprints: s.sprints.map((sp) => sp.id === id ? updated : sp) }));
          return updated;
        } catch (err) {
          set({ error: err instanceof Error ? err.message : 'Failed to update sprint' });
          return null;
        }
      },

      deleteSprint: async (id: string) => {
        try {
          await api.deleteSprint(id);
          set((s) => ({ sprints: s.sprints.filter((sp) => sp.id !== id) }));
        } catch (err) {
          set({ error: err instanceof Error ? err.message : 'Failed to delete sprint' });
        }
      },

      startSprint: async (id: string) => {
        try {
          const updated = await api.startSprint(id);
          set((s) => ({ sprints: s.sprints.map((sp) => sp.id === id ? updated : sp) }));
        } catch (err) {
          set({ error: err instanceof Error ? err.message : 'Failed to start sprint' });
        }
      },

      completeSprint: async (id: string) => {
        try {
          const updated = await api.completeSprint(id);
          set((s) => ({ sprints: s.sprints.map((sp) => sp.id === id ? updated : sp) }));
        } catch (err) {
          set({ error: err instanceof Error ? err.message : 'Failed to complete sprint' });
        }
      },
    }),
    { name: 'SprintStore' }
  )
)
