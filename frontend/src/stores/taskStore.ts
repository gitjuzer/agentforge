import { create } from 'zustand'
import { devtools, persist } from 'zustand/middleware'
import type { Task, TaskStatus, TaskPriority, FilterState } from '@/types'
import * as api from '../utils/api'

// Backend sends priority as integer; map to frontend string
// Backend: 1=critical (highest), 2=high, 3=medium, 4=low, 5=low
function mapPriority(p: string | number | undefined): TaskPriority {
  if (typeof p === 'string') {
    if (['low', 'medium', 'high', 'critical'].includes(p)) return p as TaskPriority
  }
  const n = typeof p === 'number' ? p : 3
  if (n <= 1) return 'critical'
  if (n <= 2) return 'high'
  if (n <= 3) return 'medium'
  if (n <= 4) return 'low'
  return 'low'
}

// ─── Store Interface ──────────────────────────────────────────────────────────

interface TaskStore {
  tasks: Task[]
  filters: FilterState
  isLoading: boolean
  error: string | null
  lastMoveError: string | null

  // Actions
  setTasks: (tasks: Task[]) => void
  addTask: (task: Task) => void
  createTask: (data: api.TaskData) => Promise<void>
  updateTask: (id: string, updates: Partial<Task>) => Promise<void>
  moveTask: (id: string, newStatus: TaskStatus) => Promise<void>
  deleteTask: (id: string) => Promise<void>
  clearMoveError: () => void
  removeTaskLocally: (id: string) => void
  patchTaskFromServer: (id: string) => Promise<void>
  setFilters: (filters: Partial<FilterState>) => void
  clearFilters: () => void
  fetchTasks: () => Promise<void>

  // Selectors (computed via getter pattern)
  getTasksByStatus: (status: TaskStatus) => Task[]
  getFilteredTasks: () => Task[]
}

// ─── Store Implementation ─────────────────────────────────────────────────────

export const useTaskStore = create<TaskStore>()(
  devtools(
    persist(
      (set, get) => ({
        tasks: [],
        filters: {},
        isLoading: false,
        error: null,
        lastMoveError: null,

        setTasks: (tasks) => set({ tasks }),

        addTask: (task) =>
          set((state) => ({ tasks: [task, ...state.tasks] })),

        createTask: async (data) => {
          set({ isLoading: true, error: null })
          try {
            const created = await api.createTask(data)
            // Map api.Task to local Task shape
            const task: Task = {
              id: created.id,
              title: created.title,
              description: created.description,
              status: (created.status ?? 'backlog') as Task['status'],
              priority: mapPriority(created.priority),
              storyPoints: created.storyPoints ?? 1,
              assignedModel: created.assignee as Task['assignedModel'],
              assignee: created.assignee,
              sprintId: created.sprintId,
              progress: created.progress ?? 0,
              subtaskTotal: created.subtaskTotal ?? 0,
              subtaskDone: created.subtaskDone ?? 0,
              tags: [],
              createdAt: created.createdAt,
              updatedAt: created.updatedAt,
            }
            set((state) => ({ tasks: [task, ...state.tasks], isLoading: false }))
          } catch (err) {
            set({
              isLoading: false,
              error: err instanceof Error ? err.message : 'Failed to create task',
            })
          }
        },

        updateTask: async (id, updates) => {
          const previousTasks = get().tasks
          // Optimistically update local state
          set((state) => ({
            tasks: state.tasks.map((t) =>
              t.id === id
                ? { ...t, ...updates, updatedAt: new Date().toISOString() }
                : t
            ),
          }))
          try {
            const updated = await api.updateTask(id, {
              title: updates.title,
              description: updates.description,
              status: updates.status,
              priority: updates.priority,
              storyPoints: updates.storyPoints,
              assignee: updates.assignedModel,
              sprintId: updates.sprintId,
            })
            // Sync with server response
            set((state) => ({
              tasks: state.tasks.map((t) =>
                t.id === id
                  ? {
                      ...t,
                      updatedAt: updated.updatedAt,
                    }
                  : t
              ),
            }))
          } catch (err) {
            // Rollback on failure
            set({ tasks: previousTasks, error: err instanceof Error ? err.message : 'Failed to update task' })
          }
        },

        moveTask: async (id, newStatus) => {
          const previousTasks = get().tasks
          const now = new Date().toISOString()
          // Optimistically update local state
          set((state) => ({
            tasks: state.tasks.map((t) =>
              t.id === id
                ? {
                    ...t,
                    status: newStatus,
                    updatedAt: now,
                    completedAt: newStatus === 'done' ? now : t.completedAt,
                  }
                : t
            ),
          }))
          try {
            await api.moveTask(id, newStatus)
          } catch (err) {
            // Rollback on failure
            const message = err instanceof Error ? err.message : 'Failed to move task'
            set({ tasks: previousTasks, lastMoveError: message })
          }
        },

        clearMoveError: () => set({ lastMoveError: null }),

        deleteTask: async (id) => {
          const previousTasks = get().tasks
          // Optimistically remove from local state
          set((state) => ({ tasks: state.tasks.filter((t) => t.id !== id) }))
          try {
            await api.deleteTask(id)
          } catch (err) {
            // Rollback on failure
            set({ tasks: previousTasks, error: err instanceof Error ? err.message : 'Failed to delete task' })
          }
        },

        removeTaskLocally: (id) =>
          set((state) => ({ tasks: state.tasks.filter((t) => t.id !== id) })),

        patchTaskFromServer: async (id) => {
          try {
            const serverTask = await api.fetchTask(id)
            const mapped: Task = {
              id: serverTask.id,
              title: serverTask.title,
              description: serverTask.description,
              status: (serverTask.status ?? 'backlog') as Task['status'],
              priority: mapPriority(serverTask.priority),
              storyPoints: serverTask.storyPoints ?? 1,
              assignedModel: serverTask.assignee as Task['assignedModel'],
              assignee: serverTask.assignee,
              sprintId: serverTask.sprintId,
              progress: serverTask.progress ?? 0,
              subtaskTotal: serverTask.subtaskTotal ?? 0,
              subtaskDone: serverTask.subtaskDone ?? 0,
              tags: [],
              createdAt: serverTask.createdAt,
              updatedAt: serverTask.updatedAt,
            }
            set((state) => {
              const exists = state.tasks.some((t) => t.id === id)
              if (exists) {
                return { tasks: state.tasks.map((t) => t.id === id ? mapped : t) }
              } else {
                return { tasks: [mapped, ...state.tasks] }
              }
            })
          } catch {
            // Silently fail — next full sync will fix it
          }
        },

        setFilters: (filters) =>
          set((state) => ({ filters: { ...state.filters, ...filters } })),

        clearFilters: () => set({ filters: {} }),

        fetchTasks: async () => {
          set({ isLoading: true, error: null })
          try {
            const data = await api.fetchTasks()
            // Map api.Task[] to local Task[]
            const tasks: Task[] = data.map((t) => ({
              id: t.id,
              title: t.title,
              description: t.description,
              status: (t.status ?? 'backlog') as Task['status'],
              priority: mapPriority(t.priority),
              storyPoints: t.storyPoints ?? 1,
              assignedModel: t.assignee as Task['assignedModel'],
              assignee: t.assignee,
              sprintId: t.sprintId,
              progress: t.progress ?? 0,
              subtaskTotal: t.subtaskTotal ?? 0,
              subtaskDone: t.subtaskDone ?? 0,
              tags: [],
              createdAt: t.createdAt,
              updatedAt: t.updatedAt,
            }))
            set({ tasks, isLoading: false })
          } catch (err) {
            set({
              isLoading: false,
              error: err instanceof Error ? err.message : 'Failed to fetch tasks',
            })
          }
        },

        getTasksByStatus: (status) =>
          get().tasks.filter((t) => t.status === status),

        getFilteredTasks: () => {
          const { tasks, filters } = get()
          return tasks.filter((task) => {
            if (filters.status?.length && !filters.status.includes(task.status)) return false
            if (filters.priority?.length && !filters.priority.includes(task.priority)) return false
            if (filters.model?.length && task.assignedModel && !filters.model.includes(task.assignedModel)) return false
            if (filters.sprintId && task.sprintId !== filters.sprintId) return false
            if (filters.search) {
              const q = filters.search.toLowerCase()
              if (!task.title.toLowerCase().includes(q) && !task.description?.toLowerCase().includes(q)) return false
            }
            return true
          })
        },
      }),
      {
        name: 'agentforge-tasks',
        partialize: (state) => ({ filters: state.filters }),
      }
    ),
    { name: 'TaskStore' }
  )
)
