import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useTaskStore } from '../taskStore'
import type { Task } from '@/types'

const mockUpdateTask = vi.fn()
const mockMoveTask = vi.fn()
const mockDeleteTask = vi.fn()

vi.mock('../../utils/api', () => ({
  updateTask: (...args: unknown[]) => mockUpdateTask(...args),
  moveTask: (...args: unknown[]) => mockMoveTask(...args),
  deleteTask: (...args: unknown[]) => mockDeleteTask(...args),
}))

function makeTask(overrides: Partial<Task> = {}): Task {
  return {
    id: 'task-1',
    title: 'Implement auth',
    description: 'Add auth guard flow',
    status: 'todo',
    priority: 'high',
    storyPoints: 5,
    assignedModel: 'sonnet',
    assignee: 'user-1',
    sprintId: 'sprint-1',
    progress: 10,
    subtaskTotal: 2,
    subtaskDone: 1,
    tags: ['auth'],
    createdAt: '2026-01-01T00:00:00Z',
    updatedAt: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  useTaskStore.setState({
    tasks: [],
    filters: {},
    isLoading: false,
    error: null,
    lastMoveError: null,
  })
})

describe('taskStore', () => {
  it('moveTask updates status when API succeeds', async () => {
    mockMoveTask.mockResolvedValue({})

    useTaskStore.setState({
      tasks: [makeTask({ status: 'todo' })],
    })

    await useTaskStore.getState().moveTask('task-1', 'in_progress')

    const task = useTaskStore.getState().tasks[0]
    expect(task.status).toBe('in_progress')
    expect(mockMoveTask).toHaveBeenCalledWith('task-1', 'in_progress')
  })

  it('moveTask rolls back and stores error when API fails', async () => {
    mockMoveTask.mockRejectedValue(new Error('Move failed'))

    useTaskStore.setState({
      tasks: [makeTask({ status: 'todo' })],
    })

    await useTaskStore.getState().moveTask('task-1', 'done')

    const state = useTaskStore.getState()
    expect(state.tasks[0].status).toBe('todo')
    expect(state.lastMoveError).toBe('Move failed')
  })

  it('updateTask rolls back local changes when API fails', async () => {
    mockUpdateTask.mockRejectedValue(new Error('Update failed'))

    useTaskStore.setState({
      tasks: [makeTask({ title: 'Original title' })],
    })

    await useTaskStore.getState().updateTask('task-1', { title: 'New title' })

    const state = useTaskStore.getState()
    expect(state.tasks[0].title).toBe('Original title')
    expect(state.error).toBe('Update failed')
  })

  it('deleteTask rolls back removal when API fails', async () => {
    mockDeleteTask.mockRejectedValue(new Error('Delete failed'))

    useTaskStore.setState({
      tasks: [makeTask()],
    })

    await useTaskStore.getState().deleteTask('task-1')

    const state = useTaskStore.getState()
    expect(state.tasks).toHaveLength(1)
    expect(state.tasks[0].id).toBe('task-1')
    expect(state.error).toBe('Delete failed')
  })
})
