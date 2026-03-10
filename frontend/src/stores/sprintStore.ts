import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import * as api from '../utils/api'

interface SprintStore {
  sprints: api.Sprint[]
  isLoading: boolean
  error: string | null
  fetchSprints: () => Promise<void>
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
    }),
    { name: 'SprintStore' }
  )
)
